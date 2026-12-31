#!/usr/bin/env python3
"""MMS ALPS test runner. No DUT implementation is supplied."""
import argparse, csv, datetime, hashlib, itertools, math, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIB = "/share/data/vlsi-a_f26/SMIC40NLL/models/hspice/l0040ll_v1p4_1r.lib"
CORNERS = dict(tt="tt", ff="ff", sf="snfp", fs="fnsp", ss="ss")
NAMES = dict(cmp="MMS_CMP", reg="MMS_REG_CTRL", top="MMS_26F")


def bus(x):
    return [x + str(i) for i in range(7, -1, -1)]


def bits(x):
    return [(x >> i) & 1 for i in range(7, -1, -1)]


D = bus("data")
Q = bus("max_q") + bus("min_q")
F = ["gt_max", "lt_min"]
CTRL = ["clk", "reset", "start", "valid"]
PORTS = {
    "cmp": (D + Q, F),
    "reg": (CTRL + D + F, Q),
    "top": (CTRL + D, bus("max") + bus("min")),
}


def save(p, rows):
    with p.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def cases(k, full):
    if k == "cmp":
        for d, h, l in [
            (0, 0, 0),
            (1, 0, 0),
            (0, 0, 0),
            (-128, 0, 0),
            (0, 0, 0),
            (-5, 0, 0),
            (-5, -5, -9),
            (-5, -6, -9),
            (-5, -1, -4),
            (-128, 127, -128),
            (127, 126, -128),
            (-128, 0, -127),
            (0, -1, -128),
            (0, 127, 1),
            (127, 127, -128),
        ]:
            yield dict(data=d, max_q=h, min_q=l), bits(d) + bits(h) + bits(l), [
                int(d > h),
                int(d < l),
            ]
        return
    # Raw inputs launch at the preceding rising edge. Insert a between-edge reset during row 5.
    rows = [
        (1, 0, 0),
        (0, 1, -5),
        (0, 1, 7),
        (0, 0, -128),
        (0, 1, -12),
        (0, 0, 0),
        (0, 1, 9),
        (1, 1, 127),
        (0, 1, 0),
        (0, 1, -128),
        (0, 1, 127),
        (0, 0, 0),
        (1, 0, 0),
        (0, 1, -1),
        (0, 0, 42),
    ]
    if full:
        for n in range(1, 33):
            rows.append((1, 0, 0))
            rows.extend((0, 1, (i * 73 + n) % 201 - 100) for i in range(n - 1))
            rows.extend([(0, 1, 127 if n % 2 else -128), (0, 0, 0)])
    h = l = 0
    seen = False
    for i, (st, v, d) in enumerate(rows):
        if i == 6:
            h = l = 0
            seen = False
        gt, lt = int(d > h), int(d < l)
        if st:
            h = l = 0
            seen = False
        elif v:
            if not seen:
                h = l = d
            else:
                h, l = max(h, d), min(l, d)
            seen = True
        yield dict(
            start=st,
            valid=v,
            data=d,
            gt_ref=gt,
            lt_ref=lt,
            reset_before=int(i == 6),
            max_expected=h,
            min_expected=l,
        ), [st, v] + bits(d) + ([gt, lt] if k == "reg" else []), bits(h) + bits(l)


def num(x):
    m = re.fullmatch(
        r"([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)(meg|[tgkmunpfa]?)", x.lower()
    )
    if not m:
        raise ValueError(x)
    z = (
        float(m[1])
        * 10
        ** dict(
            zip(
                ["t", "g", "meg", "k", "", "m", "u", "n", "p", "f", "a"],
                range(12, -19, -3),
            )
        )[m[2]]
    )
    if not math.isfinite(z):
        raise ValueError(x)
    return z


def inspect(path, k):
    text = re.sub(
        r"\n[ \t]*\+", " ", path.read_text(encoding="utf8", errors="replace").lower()
    )
    defs = {}
    cur = None
    for line in text.splitlines():
        t = line.split("$")[0].split()
        if not t or t[0].startswith("*"):
            continue
        if t[0] in (".global", ".end", ".tran", ".lib"):
            raise ValueError("DUT contains " + t[0])
        if t[0] == ".subckt":
            cur = t[1]
            defs[cur] = (t[2:], [])
        elif t[0] == ".ends":
            cur = None
        elif cur:
            defs[cur][1].append(line.split("$")[0].strip())
    name = NAMES[k].lower()
    pins = defs[name][0]
    want = sum(PORTS[k], [])
    if [x if x != "vaild" else "valid" for x in pins] != want:
        raise ValueError("pin mismatch " + str(pins))

    def size(n, stack):
        if n in stack:
            raise ValueError("recursive subckt")
        count = area = 0
        for line in defs[n][1]:
            t = re.sub(r"\s*=\s*", "=", line).split()
            p = dict(x.split("=", 1) for x in t if "=" in x)
            mult = num(p.get("m", "1"))
            if line[0] == "m":
                if "nf" in p or "fingers" in p:
                    raise ValueError("finger convention")
                count += mult
                area += num(p["w"]) * num(p["l"]) * mult * 1e12
            elif line[0] == "x":
                child = [x for x in t[1:] if "=" not in x and x != "params:"][-1]
                if set(p) - {"m"}:
                    raise ValueError("instance parameters")
                c, a = size(child, stack + [n])
                count += mult * c
                area += mult * a
            elif line[0] not in "rc.":
                raise ValueError("unsupported device")
        return count, area

    try:
        c, a = size(name, [])
        if not c:
            raise ValueError("empty")
    except (ValueError, KeyError, IndexError):
        c = a = "NA"
    return (
        c,
        a,
        ("valid differs from template" if k == "top" and pins[3] != "vaild" else ""),
    )


def deck(k, rows, T, V, corner, opt, edges=None):
    ins, outs = PORTS[k]
    seq = k != "cmp"
    n = len(rows)
    stop = (n + 4.5) * T
    lines = [
        "* MMS verification " + k,
        ".lib '%s' %s" % (opt.lib, CORNERS[corner]),
        ".temp 25",
        ".option post=binary",
        ".global vdd! gnd!",
        ".include 'dut.sp'",
        "VSS gnd! 0 0",
        "VVDD vdd! 0 %.10g" % V,
        "VDRV drv 0 %.10g" % V,
    ]
    add = lines.append
    # Course tutorial inverter, isolated supply. Only the prescribed fixture is instantiated.
    for x in ins:
        for j, (a, b) in enumerate([("raw_" + x, "mid_" + x), ("mid_" + x, x)]):
            for ch, rail, width in [("n", "gnd!", opt.wn), ("p", "drv", opt.wp)]:
                add(
                    "M%s%d%s %s %s %s %s %s11ll_ckt w=%gn l=%gn"
                    % (ch, j, x, b, a, rail, rail, ch, width * 4**j, opt.length)
                )
    for x in outs:
        add("CL%s %s 0 20f" % (x, x))
    add("XDUT " + " ".join(ins + outs) + " " + NAMES[k])

    def pwl(x, initial, events):
        add("V%s raw_%s 0 DC %.10g PWL(0 %.10g" % (x, x, initial * V, initial * V))
        last = initial
        for t, b in events:
            if last != b:
                add("+ %.9fp %.10g %.9fp %.10g" % (t, last * V, t + 10, b * V))
                last = b
        add("+ %.9fp %.10g)" % (stop, last * V))

    if seq:
        add(
            "Vclk raw_clk 0 DC 0 PULSE(0 %.10g %gp 10p 10p %gp %gp)"
            % (V, T, T / 2 - 10, T)
        )
        r = int(opt.reset == "high")
        pwl("reset", r, [(1.5 * T, 1 - r), (8.32 * T, r), (8.74 * T, 1 - r)])
    for j, x in enumerate(ins[2:] if seq else ins):
        pwl(x, 0, [((i + 2) * T, row[1][j]) for i, row in enumerate(rows)])
    add(".tran %gp %gp 0 %gp" % (min(2, T / 200), stop, min(2, T / 200)))
    checks = []
    if seq:
        for i in range(n + 4):
            add(".meas tran ck%d WHEN V(clk)=%.10g RISE=%d" % (i, V / 2, i + 1))
        if edges is None:
            return "\n".join(lines + [".end", ""]), checks

    def check(label, lo, hi, expected):
        for x, b in zip(outs, expected):
            name = "q%d" % len(checks)
            checks.append(
                dict(id=name, cycle=label, pin=x, expected=b, from_ps=lo, to_ps=hi)
            )
            add(
                ".meas tran %s %s V(%s) FROM=%.9fp TO=%.9fp"
                % (name, "MIN" if b else "MAX", x, lo, hi)
            )

    for i, (_, _, out) in enumerate(rows):
        if seq:
            a, b = edges[i + 2], edges[i + 3]
            if i == 5:
                check("5_async", 8.67 * T, 8.73 * T, [0] * 16)
                out = [0] * 16
            check(str(i), b - 0.1 * T, b, out)
        else:
            check(str(i), (i + 2.9) * T, (i + 3) * T, out)
    # Four isolated bit transitions; each target must occur within its vector.
    if not seq:
        for j, (pin, out, edge) in enumerate(
            [
                ("data0", "gt_max", "RISE"),
                ("data0", "gt_max", "FALL"),
                ("data7", "lt_min", "RISE"),
                ("data7", "lt_min", "FALL"),
            ]
        ):
            td = (3 + j) * T
            for label, node in [("ti", pin), ("to", out)]:
                add(
                    ".meas tran %s%d WHEN V(%s)=%.10g %s=1 TD=%gp"
                    % (label, j, node, V / 2, edge, td)
                )
    start = edges[2] if seq else 2 * T
    end = edges[n + 2] if seq else (n + 2) * T
    add(".meas tran i_avg AVG I(VVDD) FROM=%.9fp TO=%.9fp" % (start, end))
    add(".meas tran p_avg PARAM='-i_avg*%.10g'" % V)
    add(".meas tran e_cyc PARAM='p_avg*%.12g'" % ((end - start) * 1000 / n))
    return "\n".join(lines + [".end", ""]), checks


def parse(text):
    out = {}
    tokens = []
    for line in text.lower().splitlines():
        line = line.strip()
        if not line or line.startswith(("$", "*", ".", ";", "#")):
            continue
        m = re.match(r"^(\w+)\s*=\s*([^\s,]+)", line)
        if m:
            try:
                out[m[1]] = num(m[2])
            except ValueError:
                pass
        else:
            tokens.extend(line.split())
    for i, x in enumerate(tokens):
        if (
            re.fullmatch(r"[a-z_][a-z0-9_#]*", x)
            and not x[0].isdigit()
            and x not in ("failed", "nan")
        ):
            continue
        if i and len(tokens) == 2 * i:
            for name, val in zip(tokens[:i], tokens[i : 2 * i]):
                try:
                    out[name] = num(val)
                except ValueError:
                    pass
        break
    return out


def sim(folder, tag, code):
    (folder / (tag + ".sp")).write_text(code)
    with (folder / (tag + ".lis")).open("w") as log:
        subprocess.run(
            ["alps", "-mt", "4", "-o", tag, tag + ".sp"],
            cwd=str(folder),
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
        )
    p = folder / (tag + ".mt0")
    values = parse(p.read_text(errors="replace"))
    with (folder / (tag + ".lis")).open("a") as log:
        log.write("\n--- ALPS mt0 ---\n" + p.read_text(errors="replace"))
    return values


def judge(checks, values, V):
    bad = []
    for c in checks:
        y = values.get(c["id"])
        b = c["expected"]
        ok = y is not None and (y >= 0.7 * V if b else y <= 0.3 * V)
        c.update(
            worst_V=y, status="PASS" if ok else ("MISSING" if y is None else "FAIL")
        )
        if not ok:
            bad.append(c["cycle"] + "/" + c["pin"])
    return bad


def run(opt):
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    root = ROOT / "runs" / stamp
    root.mkdir(parents=True)
    shutil.copy2(__file__, root / "mms.py")
    (root / "args.txt").write_text(repr(vars(opt)))
    results = []
    print(root, flush=True)
    for k in NAMES if opt.module == "all" else [opt.module]:
        paths = list(
            (ROOT / "dut").glob("MMS[0-9][0-9].sp" if k == "top" else NAMES[k] + ".sp")
        )
        rows = list(cases(k, opt.full))
        save(
            root / (k + "_inputs.csv"),
            [
                dict(i=i, **r[0], expected="".join(map(str, r[2])))
                for i, r in enumerate(rows)
            ],
        )
        conditions = (
            itertools.product(CORNERS, range(90, 111, opt.step))
            if opt.mode == "pvt"
            else [("tt", 100)]
        )
        for corner, pct in conditions:
            for T in opt.periods:
                V = round(opt.vnom * pct / 100, 9)
                folder = root / ("%s_%s_%d_%gps" % (k, corner, pct, T))
                folder.mkdir()
                res = dict(
                    module=k,
                    corner=corner,
                    V=V,
                    T_ps=T,
                    status="ERROR",
                    first="",
                    P_uW="",
                    cmp_max_delay_ps="",
                    E_fJ="",
                    ET_fJ_ps="",
                    mos_count="",
                    sum_WL_um2="",
                    sha256="",
                    note="",
                )
                results.append(res)
                try:
                    if opt.mode != "preview":
                        if len(paths) != 1:
                            raise ValueError(
                                "need one dut/"
                                + ("MMSxx.sp" if k == "top" else NAMES[k] + ".sp")
                            )
                        p = folder / "dut.sp"
                        shutil.copyfile(paths[0], p)
                        res["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
                        res["mos_count"], res["sum_WL_um2"], res["note"] = inspect(p, k)
                        if not Path(opt.lib).is_file():
                            raise FileNotFoundError(opt.lib)
                    edges = None
                    if k != "cmp":
                        cal, _ = deck(k, rows, T, V, corner, opt)
                        if opt.mode == "preview":
                            (folder / "clock.sp").write_text(cal)
                            edges = [(i + 1) * T + 5 for i in range(len(rows) + 4)]
                        else:
                            m = sim(folder, "clock", cal)
                            edges = [m["ck%d" % i] * 1e12 for i in range(len(rows) + 4)]
                            if any(
                                not 0 < e - (i + 1) * T < 0.3 * T
                                for i, e in enumerate(edges)
                            ):
                                raise ValueError("clock missing or excessive skew")
                    code, checks = deck(k, rows, T, V, corner, opt, edges)
                    save(folder / "expected.csv", checks)
                    if opt.mode == "preview":
                        (folder / "preview.sp").write_text(
                            "* PREVIEW ONLY - nominal clock edges\n" + code
                        )
                        res["status"] = "PREVIEW"
                    else:
                        m = sim(folder, "test", code)
                        bad = judge(checks, m, V)
                        save(folder / "actual.csv", checks)
                        if edges and any(
                            abs(m["ck%d" % i] * 1e12 - e) > 1
                            for i, e in enumerate(edges)
                        ):
                            raise ValueError("clock changed between runs")
                        if bad:
                            res["first"] = bad[0]
                        if any(c["status"] == "MISSING" for c in checks):
                            raise ValueError("incomplete measurements")
                        if k == "cmp" and not bad:
                            delay = []
                            for j in range(4):
                                a, b = m["ti%d" % j] * 1e12, m["to%d" % j] * 1e12
                                if not (3 + j) * T <= a <= b < (4 + j) * T:
                                    raise ValueError("invalid delay crossing")
                                delay.append(b - a)
                            res["cmp_max_delay_ps"] = max(delay)
                        power = m["p_avg"]
                        energy = m["e_cyc"]
                        if (
                            power <= 0
                            or energy <= 0
                            or not math.isclose(power, -V * m["i_avg"], rel_tol=0.005)
                            or not math.isclose(energy, power * T * 1000, rel_tol=0.01)
                        ):
                            raise ValueError("check power/supply/window")
                        res.update(
                            status="FAIL" if bad else "PASS",
                            P_uW=power * 1e6,
                            E_fJ=energy,
                            ET_fJ_ps=energy * T,
                        )
                except Exception as ex:
                    res["note"] += " " + repr(ex)
                print(
                    k,
                    corner,
                    V,
                    T,
                    res["status"],
                    res["first"],
                    res["note"],
                    flush=True,
                )
                save(root / "summary.csv", results)
                if res["status"] == "ERROR":
                    break
            if res["status"] == "ERROR":
                break
    best = []
    for k in sorted(set(r["module"] for r in results)):
        need = 5 * (20 // opt.step + 1) if opt.mode == "pvt" else 1
        for t in sorted(opt.periods):
            good = [
                r
                for r in results
                if r["module"] == k and r["T_ps"] == t and r["status"] == "PASS"
            ]
            if len(good) == need:
                best.append(
                    next(
                        r
                        for r in good
                        if r["corner"] == "tt" and r["V"] == round(opt.vnom, 9)
                    )
                )
                break
    if best:
        save(root / "shortest_pass.csv", best)
    return int(
        any(r["status"] == "ERROR" for r in results)
        or (
            opt.mode != "preview"
            and len(best) != len(set(r["module"] for r in results))
        )
    )


def options(args=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["preview", "smoke", "speed", "pvt"])
    ap.add_argument("module", choices=["all"] + list(NAMES), default="all", nargs="?")
    ap.add_argument("--reset", choices=["high", "low"], default="high")
    ap.add_argument("--vnom", type=float, default=1.0)
    ap.add_argument("--periods")
    ap.add_argument("--step", type=int, choices=[1, 2, 5, 10], default=10)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--lib", default=LIB)
    for k, v in [("wn", 108), ("wp", 216), ("length", 36)]:
        ap.add_argument("--" + k, type=float, default=v)
    o = ap.parse_args(args)
    o.periods = sorted(
        set(
            map(
                int,
                (
                    o.periods
                    or (
                        "5000,3000,2000,1500,1000,800,600,400,300,200"
                        if o.mode == "speed"
                        else "5000"
                    )
                ).split(","),
            )
        ),
        reverse=True,
    )
    if (
        not 0 < o.vnom <= 1.1
        or min(o.periods) < 100
        or min(o.wn, o.wp) < 108
        or o.length < 36
    ):
        ap.error("check supply, period or driver dimensions")
    return o


if __name__ == "__main__":
    sys.exit(run(options()))

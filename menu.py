import mms as m
import os, sys, shutil, subprocess, tempfile, csv, re
from pathlib import Path

base = m.ROOT
dut = base / "dut"
runs = base / "runs"
lib = Path(m.LIB)
if not lib.is_file():
    lib = Path(m.LIB.replace("/models/", "/cmodels/"))
reset = "high"
voltage = 1.0
period = 5000
patterns = {"cmp": "MMS_CMP.sp", "reg": "MMS_REG_CTRL.sp", "top": "MMS[0-9][0-9].sp"}


def ready():
    ok = []
    for k, pat in patterns.items():
        files = list(dut.glob(pat))
        if len(files) != 1:
            print(k, "缺网表" if not files else "有多个版本，请只保留一份", pat)
            continue
        try:
            n, a, msg = m.inspect(files[0], k)
            print(k, files[0].name, "引脚通过 MOS=", n, "WL_um2=", a, msg)
            ok.append(k)
        except Exception as e:
            print(k, "请检查接口或文件内容", repr(e))
    return ok


def status():
    print(
        "目录",
        base,
        "  Python",
        sys.version.split()[0],
        " 可用空间 %.2f GiB" % (shutil.disk_usage(base).free / 2**30),
    )
    print(
        "ALPS",
        shutil.which("alps") or "未找到",
        " 模型",
        str(lib) if lib.is_file() else "未找到",
    )
    ready()


def probe():
    if not shutil.which("alps") or not lib.is_file():
        print("请检查课程工具环境和模型路径")
        return
    folder = Path(tempfile.mkdtemp(prefix="tutorial_", dir=str(base)))
    print("教程反相器文件", folder)
    # EDA tutorial section 4.2. No MMS circuit used.
    code = (
        """SMIC 40nm LL CMOS Inverter Tutorial
.lib '%s' tt
.option post=binary
.temp 25
VVDD vdd 0 1.1
VIN in 0 dc 0 PULSE(0 1.1 0.5n 20p 20p 1n 2n)
MP out in vdd vdd p11ll_ckt w=400n l=40n
MN out in 0 0 n11ll_ckt w=200n l=40n
CLOAD out 0 20f
.tran 5p 5n
.meas tran tpHL TRIG V(in) VAL=0.55 RISE=1 TARG V(out) VAL=0.55 FALL=1
.meas tran tpLH TRIG V(in) VAL=0.55 FALL=1 TARG V(out) VAL=0.55 RISE=1
.meas tran i_avg AVG I(VVDD) FROM=0.5n TO=4.5n
.meas tran p_avg PARAM='-i_avg*1.1'
.end
"""
        % lib
    )
    try:
        v = m.sim(folder, "inv", code)
        if not all(v[x] > 0 for x in ("tphl", "tplh", "p_avg")):
            raise ValueError("invalid measurement")
        print(
            "ALPS OK | 教程反相器，非 MMS | tPHL %.3f ps, tPLH %.3f ps, P %.3f uW"
            % (v["tphl"] * 1e12, v["tplh"] * 1e12, v["p_avg"] * 1e6)
        )
    except Exception:
        for f in ["inv.lis", "inv.log", "inv.mt0"]:
            p = folder / f
            if p.exists():
                print(f, p.read_text(errors="replace")[-600:])
        raise


def receive():
    name = input("输入文件名 MMS_CMP.sp / MMS_REG_CTRL.sp / MMS两位组号.sp > ").strip()
    if not re.fullmatch(r"MMS(?:_CMP|_REG_CTRL|[0-9]{2})\.sp", name):
        print("文件名不符合接口说明")
        return
    p = dut / name
    if p.exists():
        print("同名文件已存在。请在文件管理器手动备份移出后再导入。")
        return
    print("粘贴完整网表正文，最后另起一行输入 MMS_END 并回车。Ctrl+C 取消。")
    lines = []
    while True:
        line = input()
        if line.strip() == "MMS_END":
            break
        lines.append(line)
    k = "cmp" if "_CMP" in name else "reg" if "_REG" in name else "top"
    text = "\n".join(lines) + "\n"
    if not re.search(r"(?im)^\s*\.ends\b", text):
        print("缺 .ends，未保存")
        return
    with tempfile.NamedTemporaryFile("w", dir=str(base), encoding="utf8") as f:
        f.write(text)
        f.flush()
        m.inspect(Path(f.name), k)
    with p.open("x", encoding="utf8") as f:
        f.write(text)
    print("已保存", p)
    ready()


def report():
    files = sorted(runs.glob("*/summary.csv"))
    if not files:
        print("没有测试记录")
        return
    p = files[-1]
    print(p)
    with p.open() as f:
        rows = list(csv.DictReader(f))
    print("模块 角 V T_ps 状态 P_uW E_fJ ET_fJ_ps CMP延迟_ps MOS WL_um2 首错")
    for r in rows:
        print(
            " ".join(
                r[x] or "-"
                for x in "module corner V T_ps status P_uW E_fJ ET_fJ_ps cmp_max_delay_ps mos_count sum_WL_um2 first".split()
            ),
            r["note"],
        )
    best = p.parent / "shortest_pass.csv"
    if best.exists():
        with best.open() as f:
            for r in csv.DictReader(f):
                print("本轮最短通过间隔", r["module"], r["T_ps"], "ps")
    if any(r["status"] == "ERROR" for r in rows):
        for log in sorted(p.parent.glob("*/*.lis"))[-2:]:
            print(log, log.read_text(errors="replace")[-450:])


def perform(x):
    global reset, voltage, period
    if x == "1":
        status()
        subprocess.run([sys.executable, "-B", "selftest.py"], check=True)
        probe()
        return
    if x == "2":
        receive()
        return
    if x == "7":
        report()
        return
    if x == "8":
        r = input("复位 high / low [回车保持] > ").strip() or reset
        v = float(input("额定电压 V [回车保持] > ") or voltage)
        t = int(input("周期 ps [回车保持] > ") or period)
        if r not in ["high", "low"] or not 0 < v <= 1.1 or t < 100:
            print("参数无效")
            return
        reset, voltage, period = r, v, t
        return
    if x == "9":
        m.run(
            m.options(
                [
                    "preview",
                    "all",
                    "--reset",
                    reset,
                    "--vnom",
                    str(voltage),
                    "--periods",
                    str(period),
                    "--lib",
                    str(lib),
                ]
            )
        )
        print("仅预览，无实测数据")
        return
    if x not in ["3", "4", "5", "6"]:
        return
    ok = ready()
    if not ok or not shutil.which("alps") or not lib.is_file():
        print("需要至少一份网表、ALPS 和工艺库")
        return
    k = input("输入 " + "/".join(ok) + "，回车测全部已就绪模块 > ").strip()
    if k and k not in ok:
        return
    args = ["--reset", reset, "--vnom", str(voltage), "--lib", str(lib)]
    if x == "4":
        periods = input("周期列表 ps，英文逗号分隔，回车默认粗扫 > ").strip()
        if periods:
            args += ["--periods", periods]
    else:
        args += ["--periods", str(period)]
    if x == "6":
        args += ["--full"]
    targets = [k] if k else ok
    if len(targets) == 3:
        targets = ["all"]
    for target in targets:
        m.run(
            m.options(
                [{"3": "smoke", "4": "speed", "5": "pvt", "6": "smoke"}[x], target]
                + args
            )
        )
        report()


if __name__ == "__main__":
    status()
    while True:
        print(
            "\nMMS | reset=%s  Vnom=%g V  T=%d ps  （参数仅本次会话有效）"
            % (reset, voltage, period)
        )
        print(
            "1 环境自检+教程反相器   2 粘贴网表   3 功能与PPA初测\n4 扫周期   5 PVT十五点   6 长度1至32扩展测   7 最近一份汇总\n8 调参数   9 离线预览   0 退出"
        )
        try:
            x = input("MMS > ").strip()
            if x == "0":
                break
            perform(x)
        except EOFError:
            break
        except KeyboardInterrupt:
            print("\n已中断")
        except (Exception, SystemExit) as e:
            print("未完成", repr(e))

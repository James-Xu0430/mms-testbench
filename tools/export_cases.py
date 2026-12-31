"""Export deterministic stimulus and reference data, or check committed copies."""

import csv, io, sys, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import mms


def render(k, full):
    rows = []
    for i, (item, _, bits) in enumerate(mms.cases(k, full)):
        row = dict(index=i, **item)
        if k == "cmp":
            row.update(gt_max=bits[0], lt_min=bits[1])
        else:
            row.update(
                async_after=int(i == 5),
                sample_max=0 if i == 5 else item["max_expected"],
                sample_min=0 if i == 5 else item["min_expected"],
            )
        rows.append(row)
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, k, full in [
        ("cmp_smoke", "cmp", False),
        ("stream_smoke", "reg", False),
        ("stream_full", "reg", True),
    ]:
        p = ROOT / "cases" / (name + ".csv")
        text = render(k, full)
        if args.check:
            if p.read_text(encoding="utf8") != text:
                raise SystemExit("Out of date: " + name)
        else:
            p.write_bytes(text.encode("utf8"))
        print(name, len(text.splitlines()) - 1, "rows")

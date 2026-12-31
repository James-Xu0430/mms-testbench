"""Offline software tests only. Does not create simulation data."""

import unittest, math
import mms as m


class Tests(unittest.TestCase):
    def test_cmp(self):
        rows = list(m.cases("cmp", False))
        self.assertEqual(
            ["".join(map(str, r[2])) for r in rows],
            "00 10 00 01 00 01 00 10 01 00 10 01 10 01 00".split(),
        )

    def test_signed(self):
        for i in range(-128, 128):
            self.assertEqual(m.bits(i), list(map(int, format(i % 256, "08b"))))

    def test_stream(self):
        for k in ["reg", "top"]:
            data = []
            lengths = []
            for i, (r, stim, out) in enumerate(m.cases(k, True)):
                if r["reset_before"]:
                    data = []
                if r["start"]:
                    data = []
                elif r["valid"]:
                    data.append(r["data"])
                elif i >= 15:
                    lengths.append(len(data))
                    self.assertIn(
                        r["max_expected"] if len(data) % 2 else r["min_expected"],
                        [-128, 127],
                    )
                self.assertEqual(
                    out, m.bits(max(data or [0])) + m.bits(min(data or [0]))
                )
            self.assertEqual(lengths, list(range(1, 33)))

    def test_flags(self):
        a = list(m.cases("reg", False))
        self.assertEqual(a[2][1][-2:], [1, 0])
        self.assertEqual(a[4][1][-2:], [0, 1])
        self.assertEqual(a[6][2], m.bits(9) * 2)
        self.assertEqual(a[7][2], [0] * 16)

    def test_timing(self):
        for k in m.NAMES:
            rows = list(m.cases(k, False))
            ins, outs = m.PORTS[k]
            T = 5000
            code, c = m.deck(
                k,
                rows,
                T,
                1,
                "sf",
                m.options(["preview"]),
                [(i + 1) * T + 45 for i in range(len(rows) + 4)],
            )
            self.assertIn(" snfp", code)
            self.assertEqual(code.count(" 20f"), len(outs))
            self.assertEqual(code.count("11ll_ckt"), 4 * len(ins))
            self.assertIn("AVG I(VVDD)", code)
            self.assertNotIn("AVG I(VDRV)", code)
            if k != "cmp":
                self.assertEqual(c[0]["to_ps"], 20045)
                self.assertEqual(c[0]["from_ps"], 19545)
                self.assertIn("5_async", [x["cycle"] for x in c])
                self.assertIn("FROM=15045.000000000p TO=90045.000000000p", code)
            values = {x["id"]: x["expected"] for x in c}
            self.assertFalse(m.judge(c, values, 1))
            values["q2"] = 0.5
            del values["q3"]
            self.assertEqual(len(m.judge(c, values, 1)), 2)
            self.assertEqual(c[3]["status"], "MISSING")

    def test_parse(self):
        d = m.parse(
            "$DATA1\n.TITLE 'test'\n q0 q1\n i_avg p_avg e_cyc alter#\n 0 1\n -1.2u 1.2e-6 6 1\n"
        )
        self.assertAlmostEqual(d["e_cyc"], d["p_avg"] * 5000 * 1000)
        self.assertAlmostEqual(m.parse("q0 = 2.4m")["q0"], 0.0024)
        self.assertNotIn("q0", m.parse("q0 q1\nfailed 0.1"))

    def test_limits(self):
        self.assertEqual(m.CORNERS["fs"], "fnsp")
        self.assertEqual(m.CORNERS["sf"], "snfp")
        self.assertEqual(len(m.options(["speed"]).periods), 10)
        for k, n in [("cmp", 26), ("reg", 30), ("top", 28)]:
            self.assertEqual(len(sum(m.PORTS[k], [])), n)


if __name__ == "__main__":
    unittest.main(verbosity=2)

import os, sys, tempfile, unittest
from decimal import Decimal
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
from qualilens.rounding import round_half_up, decimals_in
from qualilens.spec import parse_spec, make_spec
from qualilens.codes import parse_result
from qualilens.evaluate import evaluate, OK, OOS, OOT, BELOW, ERROR, REVIEW, NA, MISSING
from qualilens import stats as st
from qualilens import sample, template, process
from qualilens.store import Store


class Rounding(unittest.TestCase):
    def test_half_up(self):
        self.assertEqual(round_half_up(Decimal("0.125"), 2), Decimal("0.13"))
        self.assertEqual(round_half_up(Decimal("2.5"), 0), Decimal("3"))
    def test_decimals(self):
        self.assertEqual(decimals_in("0.50"), 2); self.assertEqual(decimals_in("98"), 0); self.assertEqual(decimals_in("+12.0"), 1)


class Spec(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_spec("NMT 0.50").usl, Decimal("0.50"))
        self.assertIsNone(parse_spec("NMT 0.50").lsl)
        self.assertEqual(parse_spec("NLT 98.0").lsl, Decimal("98.0"))
        b = parse_spec("+12.0 to +14.0"); self.assertEqual((b.lsl, b.usl), (Decimal("12.0"), Decimal("14.0")))
        self.assertEqual(parse_spec("98.0 - 102.0").kind, "BETWEEN")
        self.assertEqual(parse_spec("Complies").kind, "TEXT")
        self.assertEqual(parse_spec("").kind, "NONE")
        self.assertEqual(parse_spec("\u2264 0.5").kind, "NMT")
    def test_structured(self):
        s = make_spec("NMT", upper="0.50"); self.assertEqual(s.usl, Decimal("0.50")); self.assertEqual(s.places, 2)


class Codes(unittest.TestCase):
    def test_aliases(self):
        for raw, code in [("BDRL", "BDRL"), ("below quantification limit", "BQL"), ("N.D.", "ND"), ("Not Detected", "ND"), ("bdl", "BDL")]:
            self.assertEqual(parse_result(raw).code, code, raw)
        self.assertEqual(parse_result("N/A").kind, "na")
        self.assertEqual(parse_result("").kind, "blank")
        self.assertEqual(parse_result("0.50").value, Decimal("0.50"))
        self.assertEqual(parse_result("<0.05").qualifier, "<")
        self.assertEqual(parse_result("02:30", "time").value, Decimal(150))


class Evaluate(unittest.TestCase):
    nmt, oot = parse_spec("NMT 0.5"), parse_spec("NMT 0.35")
    def f(self, raw): return evaluate(raw, self.nmt, self.oot, {"mode": "auto"}).flag
    def test_limit_rounding(self):
        # 0.54 rounds to 0.5 at the limit's decimals -> complies (not OOS), but exceeds OOT
        self.assertEqual(self.f("0.54"), OOT)
        self.assertEqual(self.f("0.55"), OOS)       # 0.55 -> 0.6 > 0.5
        self.assertEqual(self.f("0.20"), OK)
    def test_codes(self):
        self.assertEqual(self.f("BQL"), BELOW)
        self.assertEqual(evaluate("ND", parse_spec("NLT 98.0")).flag, ERROR)
        self.assertEqual(self.f("abc"), ERROR)
        self.assertEqual(self.f(""), MISSING)
        self.assertEqual(self.f("N/A"), NA)
    def test_reporting(self):
        ev = evaluate("0.125", self.nmt, None, {"mode": "auto"}); self.assertEqual(ev.display, "0.13")
        ev = evaluate("1.26", parse_spec("NMT 2.0"), None, {"mode": "auto"}); self.assertEqual(ev.display, "1.3")
    def test_text_spec(self):
        self.assertEqual(evaluate("Complies", parse_spec("Complies")).flag, OK)
        self.assertEqual(evaluate("Off-white", parse_spec("Complies")).flag, REVIEW)


class Stats(unittest.TestCase):
    x = [0.21, 0.24, 0.19, 0.26, 0.22, 0.28, 0.23, 0.20, 0.25, 0.27, 0.22, 0.23]
    def test_cap(self):
        c = st.capability(self.x, None, 0.5)
        sw = np.abs(np.diff(self.x)).mean() / 1.128
        self.assertAlmostEqual(c["cpu"], (0.5 - np.mean(self.x)) / (3 * sw), 9)
        self.assertIsNone(c["cpl"]); self.assertEqual(c["cpk"], c["cpu"])
        two = st.capability(self.x, 0.1, 0.5); self.assertEqual(two["cpk"], min(two["cpl"], two["cpu"]))
    def test_rules(self):
        flat = [0.0] * 5 + [10.0]
        ic = st.i_chart([1, 2, 1, 2, 1, 2, 1, 2, 1, 2])
        r = st.nelson_rules([1, 2, 1, 2, 1, 2, 1, 2, 9], 1.5, 0.5)
        self.assertIn(8, r[1])
        r = st.nelson_rules([1.6] * 9, 1.5, 0.5); self.assertEqual(r[2], [8])          # 9 on one side
        r = st.nelson_rules([1, 2, 3, 4, 5, 6], 3.5, 2.0); self.assertEqual(r[3], [5])  # 6 rising
        r = st.nelson_rules([0, 1] * 7, 0.5, 5.0); self.assertEqual(r[4], [13])        # 14 alternating
        we = st.western_electric([1.6] * 8, 1.5, 0.5); self.assertEqual(we["WE4"], [7])
    def test_normality(self):
        r = st.normality(np.random.default_rng(3).normal(10, 1, 40)); self.assertTrue(r["normal"])
        r = st.normality(np.random.default_rng(3).exponential(1, 60)); self.assertFalse(r["normal"])
    def test_transform(self):
        x, lims, info = st.transform("log", [1, 10, 100], (10,)); self.assertAlmostEqual(lims[0], np.log(10))
        x, lims, info = st.transform("boxcox", np.random.default_rng(1).lognormal(0, 0.5, 40), (None, 3.0)); self.assertIn("lambda", info)
        with self.assertRaises(ValueError): st.transform("log", [0, 1])
    def test_bands(self):
        for v, i in [(0.5, 0), (0.996, 1), (1.00, 1), (1.2, 2), (1.324, 2), (1.325, 3), (1.33, 3), (2.0, 3)]:
            self.assertEqual(st.cpk_band(v)[0], i, v)


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.lib = dict((t["name"], t) for t in sample.LIBRARY)
        self.p = sample.product()
        self.tmp = tempfile.mkdtemp()
    def test_roundtrip(self):
        path = os.path.join(self.tmp, "t.xlsx")
        template.build_template(self.p, self.lib, path)
        data = sample.dataset()
        sample.fill_template(path, self.p, data)
        got = template.read_filled(path, self.p)
        self.assertEqual(len(got["batches"]), 24)
        b = got["batches"][15]
        self.assertEqual(b["stages"]["KSM-1"]["results"]["Imp-A"], "0.62")
        self.assertEqual(b["stages"]["KSM-1"]["vendor"], data["batches"][15]["stages"]["KSM-1"]["vendor"])
    def test_wrong_product_refused(self):
        path = os.path.join(self.tmp, "t.xlsx"); template.build_template(self.p, self.lib, path)
        other = dict(self.p); other["code"] = "PRD-999"
        with self.assertRaises(template.TemplateMismatch): template.read_filled(path, other)
    def test_inspect(self):
        P = process.inspect(self.p, self.lib, sample.dataset())
        rows = dict((r["batch"], r) for r in P.stages["KSM-1"]["rows"])
        self.assertEqual(rows["B016"]["cells"]["Imp-A"].flag, OOS)      # 0.62 vs V2 NMT 0.50
        self.assertEqual(rows["B018"]["cells"]["Imp-A"].flag, OOT)      # 0.41 > OOT 0.35 (V2)
        self.assertEqual(rows["B013"]["cells"]["Imp-A"].flag, BELOW)    # BQL
        self.assertEqual(rows["B003"]["cells"]["Imp-F"].flag, NA)       # Imp-F not in V1
        oor = [(r["batch"], k) for r in P.mfg["rows"] for k, c in r["cells"].items() if c.flag == OOS]
        self.assertEqual(oor, [("B021", "Stage 2|2|Temperature")])
    def test_version_boundary(self):
        # 0.55 passes... V1 limit is 0.60, V2 is 0.50: same number, different verdict
        d = {"batches": [{"batch": "X1", "stages": {"KSM-1": {"spec_version": "V1", "results": {"Imp-A": "0.55"}}}, "mfg": None},
                         {"batch": "X2", "stages": {"KSM-1": {"spec_version": "V2", "results": {"Imp-A": "0.55"}}}, "mfg": None}]}
        P = process.inspect(self.p, self.lib, d)
        r = dict((x["batch"], x) for x in P.stages["KSM-1"]["rows"])
        self.assertNotEqual(r["X1"]["cells"]["Imp-A"].flag, OOS)
        self.assertEqual(r["X2"]["cells"]["Imp-A"].flag, OOS)
    def test_censoring_choice(self):
        a = process.inspect(self.p, self.lib, sample.dataset(), "exclude")
        b = process.inspect(self.p, self.lib, sample.dataset(), "half")
        na = [s for s in a.stages["KSM-1"]["summaries"] if s["name"] == "Imp-A" and s["version"] == "V2"][0]
        nb = [s for s in b.stages["KSM-1"]["summaries"] if s["name"] == "Imp-A" and s["version"] == "V2"][0]
        self.assertEqual(nb["n"], na["n"] + 1)
    def test_minmax_vs_numpy(self):
        P = process.inspect(self.p, self.lib, sample.dataset())
        s = [x for x in P.stages["API"]["summaries"] if x["name"] == "Assay (HPLC)"][0]
        vals = [float(r["cells"]["Assay (HPLC)"].ev.result.value) for r in P.stages["API"]["rows"]]
        self.assertAlmostEqual(s["min"], min(vals)); self.assertAlmostEqual(s["max"], max(vals)); self.assertEqual(s["n"], len(vals))


class StoreTests(unittest.TestCase):
    def test_audit_and_soft_delete(self):
        s = Store(":memory:", user="tester")
        s.save_test({"name": "X", "unit": "%"}); s.save_test({"name": "X", "unit": "ppm"}, reason="unit fix")
        s.retire_test("X", "obsolete")
        self.assertIsNone(s.get_test("X"))
        acts = [a[2] for a in s.audit_log("test", "X")]
        self.assertEqual(acts, ["create", "update", "retire"])
        self.assertEqual(s.audit_log()[0][1], "tester")


if __name__ == "__main__":
    unittest.main()

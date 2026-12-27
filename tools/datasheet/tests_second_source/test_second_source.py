#!/usr/bin/env python3
"""Tests for second_source.py on tiny extracts of the two data sets (fixtures/): python3 test_second_source.py
fixtures/pcbparts: 10 lines of pcbparts-mcp@686a17f (MIT, LICENSE kept); fixtures/stpins: the header and pins of
STM32G030F6Px.xml from STM32_open_pin_data@45c0459 (BSD-3-Clause, LICENSE kept)."""
import io, json, os, sys, unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import second_source as ss

FX = os.path.join(HERE, "fixtures")
PCB, ST, LIM = os.path.join(FX, "pcbparts"), os.path.join(FX, "stpins"), os.path.join(FX, "limits")

def look(q, **kw):
    return ss.lookup(q, pcbparts=PCB, stpins=ST, **kw)

def verdicts(limits, q, **kw):
    sec = look(q, **kw)
    return sec, [(x["verdict"], x["second"]["what"], x["second"]["value"],
                  None if x["row"] is None else (x["row"].get("max_v", x["row"].get("clamp_v", x["row"].get("value")))))
                 for x in ss.compare(os.path.join(LIM, limits), sec, q)]

class Units(unittest.TestCase):
    def test_quantities(self):
        self.assertEqual(ss.quantities("±12V", "V"), [12, -12])
        self.assertEqual(ss.quantities("800mV~22V", "V"), [0.8, 22])
        self.assertEqual(ss.quantities("1.8V~5.5V", "V"), [1.8, 5.5])
        self.assertEqual(ss.quantities("7V、12V", "V"), [7, 12])
        self.assertEqual(ss.quantities("+20V,-16V", "V"), [20, -16])
        self.assertEqual(ss.quantities("1.5kV", "V"), [1500])
        self.assertEqual(ss.quantities("-40℃~+150℃@(TJ)", "℃"), [-40, 150])
        self.assertAlmostEqual(ss.quantities("0.7mΩ", "Ω")[0], 0.0007)
        self.assertAlmostEqual(ss.quantities("1.18nF", "F")[0], 1.18e-9)

    def test_attr_rows(self):
        r = ss.attr_rows("Vgs", "+20V,-16V")
        self.assertEqual([(x["what"], x["value"]) for x in r], [("vgs_max", 20), ("vgs_min", -16)])
        r = ss.attr_rows("Voltage - Supply", "3.8V~30V", "power-management-pmic")
        self.assertEqual([(x["what"], x["value"]) for x in r], [("vin_max", 30), ("vin_min", 3.8)])
        r = ss.attr_rows("Voltage - Supply", "1.8V~5.5V", "memory")
        self.assertEqual([(x["what"], x["value"]) for x in r], [("vcc_max", 5.5), ("vcc_min", 1.8)])
        self.assertEqual(ss.attr_rows("Drain to Source Voltage", "-40V")[0]["value"], 40)
        self.assertEqual(ss.attr_rows("Voltage Rating", "50V", "capacitors"), [])
        self.assertEqual(ss.attr_rows("Operating Temperature", "-55℃~+150℃", "transistors-thyristors")[0]["what"], "tj_max")
        self.assertEqual(ss.attr_rows("Operating Temperature", "-40℃~+85℃", "memory")[0]["what"], "top_max")

class Lookup(unittest.TestCase):
    def test_source_pinned(self):
        r = look("AO3400A")
        self.assertTrue(r["source"].startswith("pcbparts-mcp@686a17f3"))

    def test_original_maker_wins(self):
        r = look("AO3400A")                                   # two listings: AOS and a second maker
        self.assertEqual(r["record"]["lcsc"], "C20917")
        self.assertEqual(len(r["others"]), 1)
        r = look("AO3400A", lcsc="C344010")
        self.assertEqual(r["record"]["lcsc"], "C344010")
        self.assertTrue(any("not a known original maker" in w for w in r["warnings"]))

    def test_lcsc_code_naming_another_part(self):
        r = look("SMAJ20A", lcsc="C114005")
        self.assertEqual(r["record"]["mpn"], "SMBJ45A")
        self.assertTrue(any("not SMAJ20A" in w for w in r["warnings"]))

    def test_sold_out_only(self):
        r = look("BAV199DW-7-F")
        self.assertEqual(r["rows"], [])
        self.assertTrue(any("sold-out" in w for w in r["warnings"]))

    def test_st(self):
        r = look("STM32G030F6P6")
        st = [x for x in r["rows"] if "STM32_open_pin_data" in x["source"]]
        self.assertEqual({(x["what"], x["value"]) for x in st} >= {("vcc_max", 3.6), ("vcc_min", 2.0)}, True)
        self.assertEqual(r["st_ref"], "STM32G030F6Px")
        self.assertEqual(len(r["pins"]), 31)

    def test_no_download_at_import(self):
        self.assertFalse(hasattr(ss, "urllib"))

class Compare(unittest.TestCase):
    def test_fet_agrees(self):
        _, v = verdicts("AO3400A.json", "AO3400A")
        self.assertIn(("agree", "vds_max", 30, 30), v)
        self.assertIn(("agree", "vgs_max", 12, 12), v)

    def test_fet_seeded_error(self):
        _, v = verdicts("AO3400A_wrong.json", "AO3400A")
        self.assertIn(("disagree", "vgs_max", 12, 20), v)

    def test_buck_supply_against_abs_max_is_only_consistent(self):
        _, v = verdicts("TPS62933.json", "TPS62933DRLR")
        self.assertIn(("consistent", "vin_max", 30, 32), v)
        self.assertIn(("agree", "vout_min", 0.8, 0.8), v)
        self.assertIn(("agree", "tj_max", 150, 150), v)
        self.assertFalse(any(x[3] == 6 for x in v))           # the BST-SW row (ref) is never a supply row

    def test_supply_against_rec_max(self):
        _, v = verdicts("LMR16006.json", "LMR16006YDDCR")    # non-Q1 part: 4-60 V; the file holds -Q1 rows
        self.assertIn(("disagree", "vin_max", 60, 40), v)
        _, v = verdicts("LMR16006.json", "LMR16006YQDDCRQ1")
        self.assertIn(("agree", "vin_max", 40, 40), v)

    def test_tvs(self):
        _, v = verdicts("TVS2200.json", "TVS2200DRVR")       # TI listing
        self.assertIn(("agree", "vrwm", 22, 22), v)
        self.assertIn(("disagree", "vclamp", 28, 27.7), v)   # 1.1 %: outside the 1 % tolerance
        sec, v = verdicts("TVS2200.json", "TVS2200DRVR", lcsc="C55616459")
        self.assertIn("Maxinmicro", sec["record"]["maker"])

    def test_multi_value_attribute(self):
        _, v = verdicts("SiZ240DT.json", "SiZ240DT-T1-GE3")
        self.assertIn(("agree", "coss", 1.7e-10, 170), v)
        self.assertNotIn(("disagree", "coss", 2.3e-10, 170), v)
        self.assertIn(("agree", "vds_max", 40, 40), v)
        self.assertIn(("agree", "rdson", 0.00841, 0.00841), v)

    def test_st_pins(self):
        sec = look("STM32G030F6P6")
        res = ss.compare(os.path.join(LIM, "STM32G030.json"), sec, "STM32G030F6P6")
        pins = [x for x in res if x["second"]["what"] == "pins"][0]
        self.assertEqual(pins["verdict"], "disagree")
        self.assertIn("PD9", pins["note"])

class CLI(unittest.TestCase):
    def run_cli(self, *a):
        f = io.StringIO()
        with redirect_stdout(f):
            rc = ss.main(list(a) + ["--pcbparts", PCB, "--stpins", ST])
        return rc, f.getvalue()

    def test_lookup(self):
        rc, out = self.run_cli("lookup", "AO3400A")
        self.assertEqual(rc, 0)
        self.assertIn("vds_max", out)

    def test_compare(self):
        rc, out = self.run_cli("compare", os.path.join(LIM, "AO3400A.json"), "AO3400A", "--lcsc", "C20917")
        self.assertEqual(rc, 0)
        self.assertIn("agree      vds_max", out)

    def test_json(self):
        rc, out = self.run_cli("compare", os.path.join(LIM, "TVS2200.json"), "TVS2200DRVR", "--json")
        d = json.loads(out)
        self.assertIn("compare", d)

if __name__ == "__main__":
    unittest.main()

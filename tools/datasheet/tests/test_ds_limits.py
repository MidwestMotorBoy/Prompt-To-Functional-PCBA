#!/usr/bin/env python3
"""Tests for ds_limits.py. The parsing tests need no PDF. The table tests read real datasheets when DS_PDFS names a
folder holding them (the Monolith set: tps62933.pdf, ao3400a.pdf, bq25756.pdf, tps7a4101.pdf, cc2340r5moda.pdf),
and are skipped otherwise: vendor PDFs are not kept in the repo.  python3 tests/test_ds_limits.py"""
import os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ds_limits as D

W = lambda *ts: [{"t": t, "x0": 0, "x1": 1, "y0": 0, "y1": 1} for t in ts]

class Values(unittest.TestCase):
    def test_plain_and_signed(self):
        self.assertEqual(D.parse_value(W("–0.3")), (-0.3, -0.3, None))
        self.assertEqual(D.parse_value(W("±12")), (-12, 12, None))
        self.assertEqual(D.parse_value(W("+20,", "-16")), (-16, 20, None))
        self.assertEqual(D.parse_value(W("-55", "to", "150")), (-55, 150, None))
    def test_relative(self):
        self.assertEqual(D.parse_value(W("SW", "+", "6")), (None, 6, "SW"))
        self.assertEqual(D.parse_value(W("V", "IN", "+", "0.3")), (None, 0.3, "VIN"))      # subscript as its own box
        self.assertEqual(D.parse_value(W("VC3", "+", "8.5,", "or")), (None, 8.5, "VC3"))
        self.assertEqual(D.parse_value(W("VDDS", "+", "0.3,", "max", "4.1")), (None, 4.1, None))
    def test_footnote_marks(self):
        self.assertEqual(D.parse_value(W("17.2", "b,", "c")), (17.2, 17.2, None))

class Pins(unittest.TestCase):
    def pins(self, label, pins, group=""):
        return D.label_pins(label, group, pins)[0]
    def test_lists_and_refs(self):
        self.assertEqual(self.pins("VAC, ACUV, FB", ["VAC", "ACUV", "FB", "GND"]), [("VAC", None, None), ("ACUV", None, None), ("FB", None, None)])
        self.assertEqual(self.pins("BTST1, HIDRV1 with respect to SW1", ["BTST1", "HIDRV1", "SW1"]),
                         [("BTST1", "SW1", None), ("HIDRV1", "SW1", None)])
        self.assertEqual(self.pins("IN pin to GND pin", ["IN", "OUT", "GND"]), [("IN", None, None)])
        self.assertEqual(self.pins("BST–SW", ["BST", "SW"]), [("BST", "SW", None)])
        self.assertEqual(self.pins("OUT–VSS", ["OUT", "VSS"]), [("OUT", None, None)])
    def test_fet_and_diode_symbols(self):
        self.assertEqual(self.pins("Drain-Source Voltage VDS", ["D", "G", "S"]), [("D", None, None)])
        self.assertEqual(self.pins("Gate-Source Voltage V GS", ["D", "G", "S"]), [("G", "S", None)])
        self.assertEqual(self.pins("Reverse voltage VR", None), [("K", None, None)])
    def test_classes_and_aliases(self):
        got = self.pins("GPIOx", ["GPIO0", "GPIO1", "GPIO10", "VBUS"])
        self.assertEqual(sorted(p for p, _, _ in got), ["GPIO0", "GPIO1", "GPIO10"])
        self.assertEqual(self.pins("PRES or SHUTDN", ["PRES/SHUTDN"]), [("PRES/SHUTDN", None, None)])
        self.assertEqual(self.pins("V4V3, V2V1", ["V1", "V2", "V3", "V4"]), [("V4", "V3", None), ("V2", "V1", None)])
    def test_conditions(self):
        self.assertEqual(self.pins("SW, transient < 10 ns", ["SW"]), [("SW", None, "transient < 10 ns")])
    def test_unknown_tokens_reported(self):
        got, unknown = D.label_pins("PTC, PTCEN", "", ["VCC"])
        self.assertEqual(got, []); self.assertEqual(unknown, ["PTC", "PTCEN"])

class Same(unittest.TestCase):
    def test_ref_equals_follows(self):
        self.assertTrue(D.same_limit({"pins": ["BST"], "max_v": 5.5, "follows": "SW"}, {"pins": ["BST"], "max_v": 5.5, "ref": "SW"}))
        self.assertTrue(D.same_limit({"pins": ["G"], "max_v": 12, "ref": "S"}, {"pins": ["G"], "max_v": 12}))
        self.assertFalse(D.same_limit({"pins": ["EN"], "max_v": 60}, {"pins": ["EN"], "max_v": 0.3, "ref": "IN"}))

PDFS = os.environ.get("DS_PDFS")
def pdf(n): return os.path.join(PDFS or "", n)

@unittest.skipUnless(PDFS and os.path.exists(pdf("tps62933.pdf")), "set DS_PDFS to a folder with the Monolith datasheets")
class Tables(unittest.TestCase):
    def rows(self, L, sec): return {p: r for r in L.get(sec, []) for p in r["pins"]}
    def test_tps62933(self):
        L = D.draft(pdf("tps62933.pdf"), "TPS62933", ["VIN", "EN", "FB", "SW", "BST", "SS", "RT", "PG", "GND"])
        a, r = self.rows(L, "abs_max"), self.rows(L, "rec_max")
        self.assertEqual({p: a[p]["max_v"] for p in a}, {"VIN": 32, "EN": 6, "FB": 6, "SW": 32, "BST": 6, "SS": 6, "PG": 6, "RT": 6})   # "SS/PG" names both
        self.assertEqual(a["BST"].get("ref"), "SW")
        self.assertEqual(r["VIN"]["max_v"], 30)
        self.assertEqual(L["facts"]["SW_TRANSIENT_MAX"]["value"], 33)
        for sec in ("abs_max", "rec_max"):
            for row in L[sec]: self.assertTrue(D.check_row(pdf("tps62933.pdf"), row, row["max_v"]).startswith("ok"), row)
    def test_ao3400a(self):
        a = self.rows(D.draft(pdf("ao3400a.pdf"), "AO3400A", ["D", "G", "S"]), "abs_max")
        self.assertEqual((a["D"]["max_v"], a["G"]["max_v"], a["G"].get("ref")), (30, 12, "S"))
    def test_wrapped_pin_list(self):                            # BQ25756: the 6 V row's pins sit on the lines around it
        a = self.rows(D.draft(pdf("bq25756.pdf"), "BQ25756", ["CE", "TS", "STAT2", "SW1", "VAC", "PG", "BTST1", "SW1", "HIDRV1"]), "abs_max")
        self.assertEqual((a["CE"]["max_v"], a["TS"]["max_v"], a["STAT2"]["max_v"]), (6, 6, 6))
        self.assertEqual((a["BTST1"]["ref"], a["HIDRV1"]["ref"]), ("SW1", "SW1"))
    def test_class_row(self):                                   # CC2340R5MODA: "Voltage on any digital pin"
        L = D.draft(pdf("cc2340r5moda.pdf"), "CC2340", ["VDDS", "DIO8", "RSTN", "RFIO", "GND"])
        a = self.rows(L, "abs_max")
        self.assertEqual((a["DIO8"]["max_v"], a["RSTN"]["max_v"]), (4.1, 4.1))
        self.assertNotIn("RFIO", a)                             # an RF pin's limit is a power level
    def test_reader_ingest(self):
        L = D.draft(pdf("tps62933.pdf"), "TPS62933", ["VIN", "EN", "SW"])
        q = next(r["quote"] for r in L["abs_max"] if "VIN" in r["pins"])
        got, bad = D.ingest(L, {"rows": [{"section": "abs_max", "pins": ["VIN"], "max_v": 32, "page": 5, "quote": q},
                                          {"section": "abs_max", "pins": ["EN"], "max_v": 6, "page": 5, "quote": "EN 6 made up"}]}, pdf("tps62933.pdf"))
        self.assertEqual(got[("abs_max", "VIN")][0], "agree")
        self.assertEqual(len(bad), 1)                           # a quote that is not on the page is refused

if __name__ == "__main__":
    unittest.main()

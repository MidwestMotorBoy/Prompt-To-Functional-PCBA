"""python3 tools/sourcing/test_partlib.py: value parsing and spec matching (no database needed)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import partlib as pl

for s, v in (("4.7u", 4.7e-6), ("10k", 1e4), ("4.7R", 4.7), ("3m", 3e-3), ("4k7", 4700), ("100nF", 1e-7), ("1M", 1e6), ("33Ω", 33)):
    assert abs(pl.num(s) - v) < 1e-12 * max(1, v), (s, pl.num(s))
c = {"lib": "Device:C", "footprint": "Capacitor_SMD:C_0805_2012Metric", "value": "4.7u", "fields": {"MPN": "0805 X7R 4.7 uF 16 V"}}
sp = pl.design_spec(c); assert sp == {"kind": "C", "size": "0805", "value": 4.7e-6, "volts": 16, "diel": "X7R"}, sp
r = {"lib": "Device:R", "footprint": "Resistor_SMD:R_0603_1608Metric", "value": "4.7R", "fields": {}}
want = pl.design_spec(r)
assert pl.mismatch(want, {"size": "0603", "value": 33.0}) == ["value 33R, design 4.7R"]
assert pl.mismatch(want, {"size": "0603", "value": 4.7, "tol": 1}) == []
assert pl.mismatch(sp, {"size": "0805", "value": 4.7e-6, "volts": 10, "diel": "X5R"}) == ["rated 10V, design needs 16V", "dielectric X5R, design X7R"]
assert pl.mpn_differs("SMAJ20A", "SMBJ45A") and not pl.mpn_differs("B5819W", "B5819W SL") and not pl.mpn_differs("0603 red LED", "KT-0603R")
led = pl.design_spec({"lib": "Device:LED", "footprint": "LED_SMD:LED_0603_1608Metric", "value": "green"})
assert pl.mismatch(led, {"size": "0603", "color": "emerald green"}) == [] and pl.mismatch(led, {"size": "0603", "color": "red"})
print("partlib tests pass")

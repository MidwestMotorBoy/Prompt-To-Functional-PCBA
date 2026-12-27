"""python3 tools/sourcing/test_partlib.py: value parsing and spec matching (no database needed)."""
import os, sys, json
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
# the assembler fits the order code: a 24 MHz line with a 25 MHz code (USB Hub Y201, C9006), and an MPN one letter off (Sensor C501, C19666)
xt = lambda v, mpn: {"lib": "Device:Crystal_GND24", "footprint": "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "value": v, "fields": {"MPN": mpn}}
cat = lambda pkg, **a: {"pkg": pkg, "attrs": json.dumps([[k.replace("_", " "), v] for k, v in a.items()])}
x25 = cat("SMD3225-4P", Frequency="25MHz")
f, w = pl.code_faults(xt("24MHz 12pF", "X322524MOB4SI"), "C9006", "X322525MOB4SI", "SMD3225-4P", x25)
assert f == ["code C9006 is X322525MOB4SI, 25MHz, design 24MHz"] and not w, (f, w)
assert pl.code_faults(xt("25MHz 12pF", "X322525MOB4SI"), "C9006", "X322525MOB4SI", "SMD3225-4P", x25) == ([], [])
assert pl.code_faults(xt("32.768kHz", ""), "C1", "X", "", cat("x", Frequency="32.768kHz")) == ([], [])
assert pl.code_faults(xt("24MHz", ""), "C1", "X", "", None, "12pF 25MHz SMD3225")[0] and pl.code_faults(xt("24MHz", ""), "C1", "X", "", cat("x"))[1]
c501 = {"lib": "Device:C", "footprint": "Capacitor_SMD:C_0603_1608Metric", "value": "4.7u 10V", "fields": {"MPN": "CL10A475KQ8NNNC"}}
row = cat("0603", Capacitance="4.7uF", Voltage_Rating="16V", Temperature_Coefficient="X5R")
f, w = pl.code_faults(c501, "C19666", "CL10A475KO8NNNC", "0603", row)
assert not f and len(w) == 1 and "two different parts" in w[0], (f, w)
assert not pl.mpn_other("TUSB8041I", "TUSB8041IRGCR") and not pl.mpn_other("0805 X7R 4.7 uF", "CL21") and not pl.mpn_other("", "X1")
ic = {"lib": "x:IC", "footprint": "SOT-23", "value": "SMAJ20A", "fields": {"MPN": "SMAJ20A"}}
assert pl.code_faults(ic, "C1", "SMBJ45A", "SMB", None)[0] == ["code C1 is SMBJ45A, design MPN is SMAJ20A"]
print("partlib tests pass")

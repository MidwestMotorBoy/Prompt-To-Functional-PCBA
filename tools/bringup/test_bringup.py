"""Regression checks for the bring-up stage, from the 2026-12-26 review. Run: python3 tools/bringup/test_bringup.py"""
import json, math, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
D = lambda b: os.path.join(ROOT, "designs", b)

from design import Design, ohms
from power import propagate, regulators
import plan, measure, gate

fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name + (f"  ({got})" if not ok else ""))
    if not ok:
        fails.append(name)


def bare(b):
    d = Design(D(b))
    d.hints = {}
    return d


# values and nodal solve
check("ohms 4k7", ohms("4k7") == 4700)
check("ohms 3m", abs(ohms("3m") - 0.003) < 1e-12)
d = bare("hvboost")
check("hvboost HV to GND through resistors 163 kohm", abs(d.r_to("HV", "GND") - 162.9e3) < 500, d.r_to("HV", "GND"))

# power-up: blank boost passes VIN through the inductor and diode
P = propagate(d, {"VIN": 16.0})
check("hvboost blank: boost off", P["regs"]["U201"].startswith("off"), P["regs"]["U201"])
check("hvboost blank: HV = VIN - 0.7", abs((P["v"]["HV"] or 0) - 15.3) < 0.05, P["v"]["HV"])

# a switch that is on pulls a gate low (review U7)
d = bare("pdtap")
P = propagate(d, {"VBUS": 20.0, "OUT_EN": 3.3})
check("pdtap OUT_EN high turns the output on", (P["v"].get("5V_OUT") or 0) > 5, P["fets"])
P = propagate(d, {"VBUS": 20.0})
check("pdtap blank: output off", not P["v"].get("5V_OUT"), P["fets"])

# an N-FET whose source sits on a low-side shunt node turns on (round 2)
d = bare("hbridge")
P = propagate(d, {"VIN": 24.0, "G_LS1": 10.0})
check("hbridge Q202 on with its gate at 10 V over the shunt node", P["fets"]["Q202"].startswith("on"), P["fets"]["Q202"])

# a state set-point above the net's ceiling is an error unless the state says why (round 2)
d = bare("pdtap")
d.hints = {"states": [{"id": "x", "name": "x", "sources": {"VBUS": 5.0}, "rails": {"VBUS_X": {"expect_v": 1}},
                       "checks": []}, {"id": "y", "name": "y", "sources": {"VBUS": 40.0}}]}
pp = plan.Plan(d).build()
check("a 40 V supply on pdtap VBUS is an error", any(f["level"] == "error" and "40 V" in f["text"] for f in pp["findings"]))

# buck stays a buck when a hint lowers its input's expected voltage (review W2)
d.hints = {"rails": {"VBUS": {"expect_v": 5.0}}}
check("pdtap U201 is a buck", regulators(d)["U201"]["kind"] == "buck")

# ceilings (review U1-U4)
pl = plan.Plan(bare("pdtap"))
srcs = pl.sources()
check("pdtap: the output J301 is not offered as an input", all(s["net"] != "5V_OUT" for s in srcs if not s.get("role")),
      [s["net"] for s in srcs if not s.get("role")])
c = pl.ceiling("VBUS", 20.0)
check("pdtap VBUS ceiling sees the PD chip's supply pin behind R101", "PD_VHV" in c["nets_touched"] and c["ceiling_v"] == 21.0, c)
pl = plan.Plan(bare("hvboost"))
c = pl.ceiling("VIN", 12.0)
check("hvboost VIN ceiling is the SMBJ16A working voltage", c["ceiling_v"] == 16.0, c)
pl = plan.Plan(bare("usbdev"))
c = pl.ceiling("VBUS", 5.0)
check("usbdev: no Schottky drop credited to the 5.5 V WS2812B", c["never_v"] <= 5.5, c)
pl = plan.Plan(bare("hbridge"))
c = pl.ceiling("VIN", 24.0)
check("hbridge VIN ceiling is the SMBJ24CA working voltage (from its part number)", c["ceiling_v"] == 24.0, c)

# switching frequency units (review W1)
p = json.load(open(os.path.join(D("hbridge"), "bringup", "plan.json")))
f = next(x for x in p["checks"] if x["id"] == "S5.F.SW_3V3")
check("hbridge buck frequency in Hz", f["expect"].get("value", 0) > 1e5, f["expect"])

# measurement store on a scratch copy
tmp = tempfile.mkdtemp()
try:
    dd = os.path.join(tmp, "designs", "usbdev")
    shutil.copytree(D("usbdev"), dd, ignore=shutil.ignore_patterns("measurements"))
    p, _ = plan.main(dd)
    cid = next(x["id"] for x in p["checks"] if x["id"].endswith(".V.3V3"))
    rec, vd = measure.record(dd, "T1", cid, 3.29)
    check("record a rail in its window passes", vd == "pass", vd)
    rec, vd = measure.record(dd, "T1", cid, 3300, "mV")
    check("record converts mV to V", abs(rec["value"] - 3.3) < 1e-9 and vd == "pass", rec)
    off = next((x for x in p["checks"] if "stays off" in x["what"]), None)
    if off:
        check("a reversed reading on a stays-off check fails", measure.verdict(off, -12.0) == "fail")
    check("NaN fails", measure.verdict(next(x for x in p["checks"] if x["id"] == cid), float("nan")) == "fail")
    out = measure.compare(dd)
    check("compare lists the reading", cid in out)
    out = measure.calib(tmp)
    check("calib pools the netlist model", "netlist" in out)
    err, warn = gate.gate(dd)
    check("gate passes on the copy", not err, err)
finally:
    shutil.rmtree(tmp)

# every committed plan is current and passes its gate
for b in sorted(os.listdir(os.path.join(ROOT, "designs"))):
    if os.path.exists(os.path.join(D(b), "bringup", "plan.json")):
        err, warn = gate.gate(D(b))
        check(f"gate {b}", not err, err)

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)

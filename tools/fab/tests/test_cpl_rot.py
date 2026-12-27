"""Plain-python test for cpl_rot.py: python3 tools/fab/tests/test_cpl_rot.py (exit 0 = pass)."""
import os, sys, re
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import cpl_rot as C
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
assert [C.norm(a) for a in (0, 180, -180, 270, -90, 540, 359.9999999, -0.0)] == [0, 180, 180, -90, -90, 180, 0, 0]
rules = [(re.compile("^SOT-23"), -90.0, 0.0, 0.0, "")]
corr = {"C1": dict(lcsc="C1", rotation_delta="180", dx_mm="1", dy_mm="0", footprint="SOT-23", confirmed_on="2026-12-26", board="t", confirmed_by="t")}
rows = [dict(ref="U1", footprint="Package_TO_SOT_SMD:SOT-23", lcsc="C1", x=10, y=-10, rot=90, side="Top"),     # confirmed
        dict(ref="U2", footprint="SOT-23-5", lcsc="C2", x=0, y=0, rot=0, side="top"),                          # flag
        dict(ref="R1", footprint="R_0603_1608Metric", lcsc="C3", x=0, y=0, rot=-180, side="Top"),              # ok
        dict(ref="U3", footprint="SOT-23", lcsc="C1", x=0, y=0, rot=0, side="Bottom")]                         # bottom wins
r = C.correct(rows, rules, corr)
assert [d["status"] for d in r] == ["confirmed", "flag", "ok", "bottom"], [d["status"] for d in r]
u1 = r[0]; assert u1["rot_raw"] == 90 and u1["rot"] == -90 and (u1["dx"], u1["dy"]) == (0, 1) and (u1["x_corr"], u1["y_corr"]) == (10, -9), u1
assert r[1]["rot"] == 0 and r[1]["suggest_delta"] == -90 and r[2]["rot"] == 180 and r[3]["rot"] == 0
# shipped tables load; corrections ship empty; pdtap package flags the expected families
assert C.load_corrections() == {} and C.load_rules()
F = os.path.join(ROOT, "designs", "pdtap")
res = C.correct(C.load_rows(os.path.join(F, "fab", "pdtap-bom.csv"), os.path.join(F, "fab", "pdtap-cpl.csv"), os.path.join(F, "out", "netlist.json")))
flags = {d["ref"] for d in res if d["status"] == "flag"}
assert {"J101", "Q301", "Q302", "U101", "U201", "U301", "U401", "U402", "SW401"} <= flags, flags
assert all(d["rot"] == d["rot_raw"] for d in res) and not any(d["status"] == "bottom" for d in res)
print("cpl_rot: all tests pass")

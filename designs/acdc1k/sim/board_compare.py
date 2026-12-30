"""board_compare.py: losses with the current transformer board, the 8-layer JLC version two 6-layer boards and three 4-layer boards. usage: board_compare.py  (after planar_xfmr_jlc.py, planar_xfmr_2x6.py and the drawn.sh of each board)"""
import json, os, sizing as s
H = os.path.dirname(os.path.abspath(__file__)); X = json.load(open(H + "/planar_xfmr_jlc.json")); X["two6"] = json.load(open(H + "/planar_xfmr_2x6.json"))["y_standard_1080"]; X["three4"] = json.load(open(H + "/planar_xfmr_3x4.json"))
def finished(d):
    t = json.load(open(H + "/../xfmr/%sout/drawn_T1.json" % d))[0]; l = json.load(open(H + "/../xfmr/%sout/drawn_L1.json" % d))[0]
    k = t["leakage_nH"]; m = l["L_uH"]
    if len(m) == 2: return (k["P, SA shorted"] + k["P, SB shorted"]) / 2e3, m[0][0] + m[1][1] + 2 * abs(m[0][1]), sum(l["R_mohm"])   # the inductor is half on each board, in series
    return (k["P, SA shorted"] + k["P, SB shorted"]) / 2e3, l["L_uH"][0][0], l["R_mohm"][0]
for name, d in (("current", ""), ("jlc", "jlc/"), ("two6", "two6/"), ("three4", "three4/")):
    lk, ls, rl = finished(d); s.RP, s.RS, s.LLK = X[name]["Rp"] + s.RSER * rl / 9.83, X[name]["Rs"], lk * 1e-6 * .94 + .05e-6 + ls * 1e-6
    print(name, "leakage (one half shorted) %.2f uH, inductor %.2f uH, %.1f mohm" % (lk, ls, rl))
    for vo, io in ((5, 5), (200, 5), (400, 2.5)): r = s.dcdc(vo, io); print("  %3d V %.1f A: transformer copper %.1f W, core %.1f W, stage %.1f W, duty lost %.3f" % (vo, io, r["loss"]["xfmr_cu"], r["loss"]["xfmr_core"], r["total"], r["d_lost"]))

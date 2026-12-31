"""check.py: does the quick model agree with what is known? Vishay's worked example, the two boards already solved in detail, the maker's gapped cores."""
import json, os, numpy as np, model as M
H = M.H; R = H + "/../../../designs/"
v = dict(L=.56, Rdc=.00213, Isat=49, vol=440, w=11.3, d=10.3, ferrite=False); r = M.run_bought(v, 5, 2.3, 20, 3e5)
print("Vishay IHLP-4040DZ 0.56 uH, 300 kHz, 20 A   DC / AC / core W: model %.3f %.3f %.3f, Vishay 0.852 0.217 0.248" % (r["dc"], r["ac"], r["core"]))
print("triangle over sine at D 0.5: %.2f (about 0.9 expected)   at D 0.1: %.2f" % (M.tri(.5, 1.45), M.tri(.1, 1.45)))
c = M.CORES["E22"]
for g, a, tol in ((.95, 160, 3), (.55, 250, 3), (.4, 315, 3), (.28, 400, 5), (.16, 630, 8)):      # centre-leg gap only
    x = 1 / (g / ((c["leg"] + 2 * g) * (c["depth"] + 2 * g)) / (M.MU0 * 1e6) + 1 / 7360); print("E22 centre gap %.2f mm: AL %.0f, maker %.0f (%+.0f %%)" % (g, x, a, 100 * (x / a - 1)))
print("E22 0.127 mm film: AL %.0f, 3-D solve 453 (7.25 uH / 16)" % M.al(c, c["mat"]["3C95"], .127))
if any(k.startswith("E14|4L|1|g") for k in M.Y):
    d = json.load(open(R + "planarbuck/out/inductor_12V.json")); pat = [p for p in M.patterns("4L", 1) if p[0] == 3][0]; p = M.planar("E14", "3F4", "4L", 1, pat, .3); r = M.run_planar(p, 12, 3.3, 6, 2.077e6)
    print("planarbuck: R 80C %.1f mohm, solved 9.2;  L at fsw %.2f, solved 0.83;  DC/AC/core W %.2f %.3f %.3f, solved %.2f %.3f %.3f" % (p["Rdc"] * 1e3, r["L"], r["dc"], r["ac"], r["core"], d["P_dc_W"], d["P_ac_W_upper"], d["P_core_W_typ"]))
if any(k.startswith("E22|6L|1|") for k in M.Y):
    pat = [p for p in M.patterns("6L", 1) if p[0] == 2][0]; p = M.planar("E22", "3C95", "6L", 1, pat, .127); print("planarllc L1: R 80C %.2f mohm, solved 2.63;  L %.2f uH, solved 1.81" % (p["Rdc"] * 1e3, p["L"]))
if any(k.startswith("E22|6L|42") for k in M.Y):
    import transformer as T
    p = [x for x in T.board(2) if x["core"] == "E22" and (x["Np"], x["Ns"]) == (4, 2)][0]; print("planarllc T1 scaled to this 4:2 winding by copper width: about 44 mohm seen from the primary at 80 C, model %.1f" % (p["r"] * 1e3))
import re; h = {x["mpn"]: x["h"] for x in M.catalogue()}
print("heights read from part numbers:", {k: h[k] for k in h if re.match("SLB1365SR82|SLA1210HR68|MWSA1206S-3R3|FXL0630-1R0|MWSA1707S-2R2|IHLP6767GZ 1.0", k)}, "unreadable: %d of %d" % (sum(v is None for v in h.values()), len(h)))

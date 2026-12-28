#!/usr/bin/env python3
"""die.py <grade dir>: how hot U201's pads get, for five ways of sharing its heat over the six pins (tools/copper/thermal.py, same board model).
The kit's own reading shares it by pad area, a sixth each, also into pin 5 (EN), which is not connected and has no copper. A real die joins the
pins: here the shares are solved so that all pads come to one temperature (leads without resistance: the best case). The truth lies between."""
import sys, os, json, numpy as np
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); sys.path.insert(0, R + "/tools/copper")
import thermal as T
g = sys.argv[1]; D = json.load(open(g + "/cu.json")); C = json.load(open(R + "/designs/pdtap/out/constraints.json")); M = np.load(g + "/loss.npz")
st, x0, y0 = float(M["step"]), float(M["x0"]), float(M["y0"]); W = C["heat"]["U201"]["w"]; B = T.Board(g + "/cu.kicad_pcb", D, C, M["loss"], x0, y0, st); base = dict(B.heat)
def mask(p): return T.heat_masks(D, dict(C, heat={"U201": dict(w=1, pads=[p])}), x0, y0, st, *B.shape)["U201"][1]
ms = {p: mask(p) for p in "123456"}
def run(split):
    B.heat = dict(base, U201=(0, sum(s * ms[p] / ms[p].sum() for p, s in split.items()), W)); t = B.solve()[0][0]
    return {p: float((t * ms[p]).sum() / ms[p].sum()) for p in ms}
def one_die(ps):
    n = len(ps); K = np.zeros((n, n))
    for j, p in enumerate(ps): r = run({p: 1.0}); K[:, j] = [r[a] for a in ps]
    x = np.linalg.solve(np.block([[K, -np.ones((n, 1))], [np.ones((1, n)), np.zeros((1, 1))]]), np.r_[np.zeros(n), 1]); return dict(zip(ps, x[:n]))
for name, s in (("a sixth into each pin", {p: 1 / 6 for p in ms}), ("a fifth, none into pin 5", {p: 1 / 5 for p in "12346"}), ("a third into GND, SW, VIN", {p: 1 / 3 for p in "123"}), ("one die on GND, SW, VIN", one_die("123")), ("one die on all six", one_die("123456"))):
    print(f"{name:26s} pad rise, K:", {p: round(v) for p, v in run(s).items()}, " shares:", {p: round(float(v), 2) for p, v in s.items()})

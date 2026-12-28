#!/usr/bin/env python3
"""die.py <grade dir>: how hot U201's pads get, for several ways of sharing its heat over its pins and thermal pad (tools/copper/thermal.py, the
same board model). constraints.json puts all of it into the thermal pad, pad 9: the die sits on it (RthJC(bot) 4.3 K/W, against 54 K/W to the top).
Also printed: the board with U201 alone heated, for TI's RthJA curve, and the case of a part at the FETs' hot maximum resistance."""
import sys, os, json, numpy as np
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); sys.path.insert(0, R + "/tools/copper")
import thermal as T
g = sys.argv[1]; D = json.load(open(g + "/cu.json")); C = json.load(open(R + "/designs/pdtap/out/constraints.json")); M = np.load(g + "/loss.npz")
st, x0, y0 = float(M["step"]), float(M["x0"]), float(M["y0"]); W = C["heat"]["U201"]["w"]; ALL = [p for p in "12356789"]      # pin 4 (PG) is open
B = T.Board(g + "/cu.kicad_pcb", D, C, M["loss"], x0, y0, st); base = dict(B.heat)
def mask(ps): return T.heat_masks(D, dict(C, heat={"U201": dict(w=1, pads=list(ps))}), x0, y0, st, *B.shape)["U201"][1]
one = {p: mask(p) for p in ALL}
TH = {p: T.heat_masks(D, dict(C, heat={"TH301": dict(w=1, pads=[p])}), x0, y0, st, *B.shape)["TH301"][1] for p in "12"}
def run(name, m, w=W, alone=False):
    B.heat = dict({} if alone else base, U201=(0, m / m.sum(), w)); t = B.solve()[0][0]
    pk = {p: float(t[one[p] > 0].max()) for p in ALL}; mean9 = float((t * one["9"]).sum() / one["9"].sum())
    th = {p: float(t[m_ > 0].mean()) for p, m_ in TH.items()}; print(f"{name:44s} {w:.2f} W  hottest cell under each pad, K:", {p: round(v) for p, v in pk.items()}, f" thermal pad mean {mean9:.1f}; TH301 pads NTC {th["1"]:.1f}, GND {th["2"]:.1f}"); return mean9
run("all in the thermal pad (constraints)", one["9"]); run("by pad area over every connected pad", mask(ALL))
run("a third outside the thermal pad", one["9"] / one["9"].sum() * 2 / 3 + sum(one[p] / one[p].sum() for p in "1238") / 12)
m = run("hot maximum FETs, all in the thermal pad", one["9"], 1.48)
a = run("U201 alone on the board", one["9"], W, True); print(f"alone: {a / W:.1f} K/W pad to air; with 4.3 K/W to the junction {a / W + 4.3:.1f} K/W, to set beside TI's figure 9-3")

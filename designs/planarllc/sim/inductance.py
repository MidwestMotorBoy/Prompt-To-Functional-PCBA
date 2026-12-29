"""inductance.py: transformer and inductor inductances from the 3-D field model (tools/planar/box3d.py), film under all legs. Writes inductance.json."""
import json, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "../../../tools/planar")]
from operating import stack, frame, c, SP
from box3d import inductance
xi, yi, xw = frame(c); xm, yo, ym, g = (xi + xw) / 2, 13.5, 10.925, .125
st = stack(); full = [(xi, xw, yi, yo)]; pri = [(xi, xm - g, yi, ym - g), (xm + g, xw, ym + g, yo)]
M, _ = inductance(c, [(z, t, pri if i in (0, 5) else full) for i, (z, t) in enumerate(st)], spacer=SP)      # layers top to bottom, turns in one layer in series
w = np.array([[1, 0, 0, 0, 0, 1], [0, 1, 0, 1, 0, 0], [0, 0, 1, 0, 1, 0]], float); L = w @ M @ w.T
k = lambda i, j: L[i, i] - L[i, j] ** 2 / L[j, j]
M2, _ = inductance(c, [(z, t, full) for z, t in st], spacer=SP); w2 = np.array([[1, 1, 1, 0, 0, 0], [0, 0, 0, 1, 1, 1]]) / 3; Ll = (w2 @ M2 @ w2.T).sum()
o = dict(Lp_uH=L[0, 0] * 1e6, leak_P_S1_nH=k(0, 1) * 1e9, leak_P_S2_nH=k(0, 2) * 1e9, leak_S1_S2_nH=k(1, 2) * 1e9, L_inductor_uH=Ll * 1e6, ratio_P_S1=L[0, 1] / L[1, 1], matrix_uH=(L * 1e6).tolist())
print({a: (round(b, 3) if not isinstance(b, list) else None) for a, b in o.items()}); json.dump(o, open(os.path.join(H, "inductance.json"), "w"), indent=1)

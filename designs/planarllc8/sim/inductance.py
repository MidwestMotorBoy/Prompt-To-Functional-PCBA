"""inductance.py: transformer and inductor inductances from the 3-D field model (tools/planar/box3d.py), film under all legs. Writes inductance.json. About a minute."""
import json, os, sys
import numpy as np
from concurrent.futures import ProcessPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..")]
import windings as D
from box3d import inductance
from operating import stack
def T(_=0):
    c = D.CT; xi, yi, xw = D.W.frame(c); g = .125; xm = (xi + xw) / 2; yo = D.YP - .45; ym = (yi + yo) / 2; full = [(xi, xw, yi, D.YS)]; pri = [(xi, xm - g, yi, ym - g), (xm + g, xw, ym + g, yo)]
    M, _ = inductance(c, [(z, t, pri if i in (0, 3, 4, 7) else full) for i, (z, t) in enumerate(stack(c))], spacer=D.SPACER["T"]); w = np.array([[.5, 0, 0, .5, .5, 0, 0, .5], [0, 1, 0, 0, 0, 1, 0, 0], [0, 0, 1, 0, 0, 0, 1, 0]]); return w @ M @ w.T
def L(_=0):
    c = D.CL; xi, yi, xw = D.W.frame(c); M, _ = inductance(c, [(z, t, [(xi, xw, yi, D.YL)]) for z, t in stack(c)], spacer=D.SPACER["L"]); return float(np.full(8, .25) @ M @ np.full(8, .25))
if __name__ == "__main__":
    with ProcessPoolExecutor(2) as p: a, b = p.submit(T), p.submit(L); M, Ll = a.result(), b.result()
    k = lambda i, j: M[i, i] - M[i, j] ** 2 / M[j, j]
    o = dict(Lp_uH=M[0, 0] * 1e6, leak_P_S1_nH=k(0, 1) * 1e9, leak_P_S2_nH=k(0, 2) * 1e9, leak_S1_S2_nH=k(1, 2) * 1e9, L_inductor_uH=Ll * 1e6, ratio_P_S1=M[0, 1] / M[1, 1], matrix_uH=(M * 1e6).tolist())
    print({a: (round(b, 3) if not isinstance(b, list) else None) for a, b in o.items()}); json.dump(o, open(os.path.join(H, "inductance.json"), "w"), indent=1)

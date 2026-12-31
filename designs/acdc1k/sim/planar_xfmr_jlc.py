"""planar_xfmr_jlc.py: the same cross-section model as planar_xfmr.py for JLC's stack JLC082022-7628B: primary 4 turns on L1 and L8, L2 and L7 empty. Prints both versions."""
import json, numpy as np, window as w, planar_xfmr as x
D = (.3555, .15, .191, .15, .191, .15, .3555); T = (.07,) + (.061,) * 6 + (.07,)
def layers(z0=1.2):
    z = [z0]
    for k, d in enumerate(D): z.append(z[-1] + T[k] + d)
    n = [4, 0, 3, 2, 2, 3, 0, 4]; L, P, S = [], [], []
    for k in range(8):
        pri = k in (0, 7); (a, b), g = (x.PX, x.PG) if pri else (x.SX, x.SG)
        for i in range(n[k]): t = (b - a - g * (n[k] - 1)) / n[k]; (P if pri else S).append([len(L)]); L.append((z[k], T[k], a + i * (t + g), a + i * (t + g) + t))
    return L, P, S, z[-1] + T[7] - z0
def solve(lay, f=150e3):
    L, P, S, th = lay(); m, r = w.mesh(x.CORE, L, 0, 0, .06); n = 10 / 8; Z = w.windings(w.admittance(m, r, f), [P, S]); u = Z @ np.array([1, -1 / n])
    rp, rs = u[0].real, (-u[1] / n).real * n * n; lk = (Z[0, 0] - Z[0, 1] * Z[1, 0] / Z[1, 1]).imag / (2 * np.pi * f); rho = 1 / w.SIG
    dc = [sum(rho / (L[t[0]][3] - L[t[0]][2]) / L[t[0]][1] * 1e6 for t in q) for q in (P, S)]; F = (rp + rs / n ** 2) / (dc[0] + dc[1] / n ** 2)
    return dict(board_mm=round(th, 2), F=round(F, 3), Rp=round(F * dc[0] * (x.P_IN + x.P_OUT) / 1e3, 5), Rs=round(F * dc[1] * (x.S_IN + x.S_OUT) / 1e3, 5), Llk_uH=round(lk * (x.P_IN + (x.P_OUT + x.S_OUT) / 2) / 1e3 * 1e6, 3))
if __name__ == "__main__":
    r = dict(current=solve(x.layers), jlc=solve(layers)); print(json.dumps(r, indent=1)); json.dump(r, open(__file__[:-3] + ".json", "w"), indent=1)

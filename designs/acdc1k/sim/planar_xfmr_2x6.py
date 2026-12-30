"""planar_xfmr_2x6.py: two stacked 6-layer boards instead of one 8-layer board, same cross-section model as planar_xfmr.py. usage: planar_xfmr_2x6.py"""
import json, sys, numpy as np, window as w, planar_xfmr as x
def stack(boards, gap, z0=.3, tout=.07, tin=.061):
    """boards: list of (dielectrics, [(kind, turns) per layer]); gap between boards in mm"""
    L, P, S, z = [], [], [], z0
    for D, lay in boards:
        T = [tout] + [tin] * (len(lay) - 2) + [tout]
        for k, (kind, n) in enumerate(lay):
            if n:
                (a, b), g = (x.PX, x.PG) if kind == "P" else (x.SX, x.SG); t = (b - a - g * (n - 1)) / n
                for i in range(n): (P if kind == "P" else S).append([len(L)]); L.append((z, T[k], a + i * (t + g), a + i * (t + g) + t))
            z += T[k] + (D[k] if k < len(D) else 0)
        z += gap
    return L, P, S, z - gap
def solve(L, P, S, f=150e3):
    m, r = w.mesh(x.CORE, L, 0, 0, .06); n = 10 / 8; Z = w.windings(w.admittance(m, r, f), [P, S]); u = Z @ np.array([1, -1 / n])
    rp, rs = u[0].real, (-u[1] / n).real * n * n; lk = (Z[0, 0] - Z[0, 1] * Z[1, 0] / Z[1, 1]).imag / (2 * np.pi * f); rho = 1 / w.SIG
    dc = [sum(rho / (L[t[0]][3] - L[t[0]][2]) / L[t[0]][1] * 1e6 for t in q) for q in (P, S)]; F = (rp + rs / n ** 2) / (dc[0] + dc[1] / n ** 2)
    return dict(F=round(F, 3), Rp=round(F * dc[0] * (x.P_IN + x.P_OUT) / 1e3, 5), Rs=round(F * dc[1] * (x.S_IN + x.S_OUT) / 1e3, 5), Llk_uH=round(lk * (x.P_IN + (x.P_OUT + x.S_OUT) / 2) / 1e3 * 1e6, 3))
PP = lambda a, b: [("P", 1), ("P", 1), ("S", a), ("S", b), ("P", 1), ("P", 1)]
S1080, S2116 = (.1375, .35, .231, .35, .1375), (.1775, .15, .543, .15, .1775)     # JLC061622-1080 (Standard) and -2116 (Special), 2 oz in and out, mm between copper
Y = [("P", 2), ("-", 0), ("S", 3), ("S", 2), ("-", 0), ("P", 2)]                     # barrier L1-L3 and L4-L6: 0.1375 + 0.35 = 0.4875 mm
XA = [("P", 1), ("P", 1), ("P", 2), ("S", 3), ("S", 2), ("-", 0)]                    # barrier L3-L4: 0.543 mm; second board turned over
if __name__ == "__main__":
    r = dict(now=solve(*x.layers()[:3]), y_standard_1080=solve(*stack([(S1080, Y), (S1080, Y)], .2)[:3]), x_special_2116=solve(*stack([(S2116, XA), (S2116[::-1], XA[::-1])], .2)[:3]))
    r["y_height_mm"] = round(stack([(S1080, Y), (S1080, Y)], .2)[3] - .3, 2)
    print(json.dumps(r, indent=1)); json.dump(r, open(__file__[:-3] + ".json", "w"), indent=1)

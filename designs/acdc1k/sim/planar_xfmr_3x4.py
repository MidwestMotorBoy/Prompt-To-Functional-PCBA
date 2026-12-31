"""planar_xfmr_3x4.py: three 4-layer 1 oz boards in parallel between two E64 halves.
The boards find their own current shares (cross-section solve; end turns added as resistance). usage: planar_xfmr_3x4.py"""
import json, os, numpy as np, window as w, planar_xfmr as x
CU, D, GAP, F = (.035, .03, .03, .035), (.505, .4, .505), .5, 150e3        # JLC041611-7628H, between the boards: 0.2 mm film and room for flat solder joints
PX, PG, SX, SG = (5.9, 25.8), .5, (7.6, 24.0), .5                           # as drawn in xfmr/three4/geom.py
def share(Z, groups, rend, want):
    """parallel boards: groups of currents that must sum to the values in want; Z per metre with end resistance rend"""
    N, M = len(Z), len(groups); A = np.zeros((N + M, N + M), complex); A[:N, :N] = Z + np.diag(rend)
    for j, g in enumerate(groups): A[g, N + j] = -1; A[N + j, g] = 1
    return np.linalg.solve(A, np.r_[np.zeros(N), want])[:N]
def xfmr(nb=3, z0=.6):
    L, G, z = [], [], z0
    for b in range(nb):
        P, S = [], []
        for k, (kind, n) in enumerate((("P", 4), ("S", 5), ("S", 5), ("P", 4))[::-1]):      # bottom layer first
            (a, e), g = (PX, PG) if kind == "P" else (SX, SG); t = (e - a - g * (n - 1)) / n
            for i in range(n): (P if kind == "P" else S).append([len(L)]); L.append((z, CU[k], a + i * (t + g), a + i * (t + g) + t))
            z += CU[k] + (D[k] if k < 3 else 0)
        G += [P, S]; z += GAP
    h = z - GAP - z0; m, r = w.mesh(dict(x.CORE, window_h=10.2), L, 0, 0, .06); Z = w.windings(w.admittance(m, r, F), G); rho = 1 / w.SIG; n = 1.25
    dc = [sum(rho / (L[t[0]][3] - L[t[0]][2]) / L[t[0]][1] * 1e6 for t in q) for q in G]; fr = (x.P_OUT / x.P_IN, x.S_OUT / x.S_IN)
    i = share(Z, [range(0, 2 * nb, 2), range(1, 2 * nb, 2)], [d * fr[k % 2] for k, d in enumerate(dc)], [1, -1 / n])
    rp, rs = dc[0] / nb, dc[1] / nb; Fac = (i.conj() @ Z @ i).real / (rp + rs / n ** 2)
    return dict(F=round(Fac, 3), Rp=round(Fac * rp * (x.P_IN + x.P_OUT) / 1e3, 5), Rs=round(Fac * rs * (x.S_IN + x.S_OUT) / 1e3, 5), share=[round(abs(v), 3) for v in i[::2]], height_mm=round(h, 2), height10_mm=round((h - (nb - 1) * GAP) * 1.1 + (nb - 1) * GAP, 2))
if __name__ == "__main__":
    r = xfmr(); print(r); json.dump(r, open(os.path.dirname(os.path.abspath(__file__)) + "/planar_xfmr_3x4.json", "w"), indent=1)

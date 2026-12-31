"""planar_ind_3x4.py: AC resistance of the 4-turn series inductor and how the three boards share its current. Two E32 halves with 0.40 mm film (0.46 for the 6-layer pair) between their legs, so the gap is at mid height.
The field is taken over 40.6 mm of the 92 mm turn (inside the core), DC resistance over the rest. usage: planar_ind_3x4.py"""
import inspect, json, os, sys, numpy as np, window as w, planar_xfmr_3x4 as q
s = inspect.getsource(w.mesh); a = s.index('        fe = [fe[0]] +'); b = s.index('    cu = [o.addRect')      # the shared mesh has the gap at the plate: put it between two halves
s = s[:a] + '''        zm, tt = wh / 2, wh + sp
        fe = [o.addRectangle(0, -core["plate"], 0, c, core["plate"]), o.addRectangle(0, tt, 0, c, core["back"])]
        for u, v in ((0, a), (b, c)): fe += [o.addRectangle(u, 0, 0, v - u, zm), o.addRectangle(u, zm + sp, 0, v - u, zm)]
''' + s[b:]
s = s.replace('YMin=-.05, YMax=core.get("gap", 0) + sp + .1', 'YMin=wh / 2 - .1, YMax=wh / 2 + sp + .1'); N = {**w.__dict__}; exec(s, N); mesh = N["mesh"]
C = dict(leg=6.35, inner=25.4, outer=31.75, window_h=6.36, back=3.18, plate=3.18, gap=0.); X, TURN, IN = (3.9, 12.1), 92., 40.6; W0 = 2 * np.pi * q.F; rho = 1 / w.SIG
def layers(boards, off, sp):
    H = sum(sum(cu) + sum(d) for cu, d in boards) + q.GAP * (len(boards) - 1); z = (6.36 + sp - H) / 2 + off; L = []
    for cu, d in boards:
        for k, t in enumerate(cu): L.append((z, t, *X)); z += t + (d[k] if k < len(d) else 0)
        z += q.GAP
    return L
def imp(boards, groups, off=0., sp=.40):
    m, r = mesh(dict(C, spacer=sp), layers(boards, off, sp), 0, 0, .06); cu = [t for b_ in boards for t in b_[0]]
    end = [sum(rho / (X[1] - X[0]) / sum(cu[i] for i in t) * 1e6 for t in g) * (TURN - IN) / 1e3 for g in groups]
    return w.windings(w.admittance(m, r, q.F), groups) * IN / 1e3 + np.diag(end)
def three(off): return imp([(q.CU, q.D)] * 3, [[[4 * b + k] for k in range(4)] for b in range(3)], off)
if __name__ == "__main__":
    out = {}; t6 = ([.07] + [.061] * 4 + [.07], (.1375, .35, .231, .35, .1375)); z = imp([t6] * 2, [[[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]]], sp=.46)[0, 0]
    out["two6"] = dict(R_mohm=round(z.real * 1e3, 1), L_uH=round(z.imag / W0 * 1e6, 2))
    for off in (0., .5):
        Z = three(off); i = q.share(Z, [range(3)], [0] * 3, [1]); p = i.conj() @ Z @ i; e = np.ones(3) / 3
        out["three4, %.1f mm off centre" % off] = dict(R_mohm=round(p.real * 1e3, 1), R_equal_share_mohm=round((e @ Z @ e).real * 1e3, 1), L_uH=round(p.imag / W0 * 1e6, 2), share=[round(float(abs(v)), 2) for v in i])
    print(json.dumps(out, indent=1)); json.dump(out, open(os.path.abspath(__file__)[:-3] + ".json", "w"), indent=1)

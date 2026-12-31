"""xfmr_heat.py: temperatures of the transformer boards with their cores, in three dimensions (finite volumes, 1 mm cells, every copper layer as drawn).
Copper loss: each layer's share follows turns^2 / width, even over its winding copper. Core loss even in the ferrite. Values of K as in tools/planar/heat3d.py of PR 45.
All outside faces cool with the same h (convection plus radiation): 13.7 W/m2K still air, 23 at 2 m/s (flat plate). The main board 11 mm below is not in the model. The two 6-layer boards have 0.2 mm polyimide film and 0.1 mm of air between them, the three 4-layer boards 0.2 mm film and 0.3 mm of air.
usage: xfmr_heat.py [cell mm]"""
import json, os, sys, numpy as np, scipy.sparse as sp, shapely
from concurrent.futures import ProcessPoolExecutor
from scipy.sparse.linalg import cg
from shapely.geometry import Polygon
from shapely.ops import unary_union
H0 = os.path.dirname(os.path.abspath(__file__)); K = dict(cu=385., xy=.70, z=.35, fe=4., air=.027, gap=.3 / (.2 / .16 + .1 / .027))
B = dict(current=("", [.07] * 8, [.2, .45, .2, .2, .2, .45, .2], {1: 2, 2: 2, 7: 2, 8: 2}, {3: 3, 4: 2, 5: 2, 6: 3}, 1, 3.18 + .46, 3.2),
         jlc=("jlc/", [.07] + [.061] * 6 + [.07], [.3555, .15, .191, .15, .191, .15, .3555], {1: 4, 8: 4}, {3: 3, 4: 2, 5: 2, 6: 3}, 1, 3.18 + .46, 3.2),
         two6=("two6/", [.07] + [.061] * 4 + [.07], [.1375, .35, .231, .35, .1375], {1: 2, 6: 2}, {3: 3, 4: 2}, 2, 6.36 + .46, 3.18),
         three4=("three4/", [.035, .03, .03, .035], [.505, .4, .505], {1: 4, 4: 4}, {2: 5, 3: 5}, 3, 6.36 + .46, 3.18))
WIN = dict(three4=10.2)                                                       # window of the big core: two E halves; the others have a plate
R = {}                                                                       # winding resistances incl. AC factor, from the models that sizing.py uses
X = json.load(open(H0 + "/planar_xfmr_jlc.json")); X["two6"] = json.load(open(H0 + "/planar_xfmr_2x6.json"))["y_standard_1080"]; X["three4"] = json.load(open(H0 + "/planar_xfmr_3x4.json")); RL = dict(current=9.83, jlc=10.33, two6=27.2, three4=42.0)      # the last two with AC loss, planar_ind_3x4.py
def run(a):
    name, ip, isec, core, lcore, h, cell = a; d, cu, die, prim, sec, nb, win2, low2 = B[name]; G = json.load(open(H0 + "/../xfmr/" + d + "geom.json")); x0, y0, x1, y1 = G["out"]
    nx, ny = int(round((x1 - x0) / cell)), int(round((y1 - y0) / cell)); dx, dy = (x1 - x0) / nx, (y1 - y0) / ny; f = 5
    gx, gy = np.meshgrid(x0 + (np.arange(nx * f) + .5) * dx / f, y0 + (np.arange(ny * f) + .5) * dy / f, indexing="ij"); cx, cy = np.meshgrid(x0 + (np.arange(nx) + .5) * dx, y0 + (np.arange(ny) + .5) * dy, indexing="ij")
    poly = lambda ps: shapely.make_valid(unary_union([Polygon(p[0], p[1:]) for p in ps])); ras = lambda g: shapely.contains_xy(g, gx, gy).reshape(nx, f, ny, f).astype(float)
    brd = np.ones((nx, ny), bool)
    for s in G["slots"]: brd &= ~((cx > s[0]) & (cx < s[2]) & (cy > s[1]) & (cy < s[3]))
    n = len(cu); T = []                                                      # bands top to bottom: (thickness, kind, layer, turned over, holes of which board)
    for b in range(nb):
        turned = b and nb == 2; o = range(n - 1, -1, -1) if turned else range(n)
        if b: T.append((.5 if nb == 3 else .3, "gap", 0, 0))
        for i, k in enumerate(o):
            T.append((cu[k], "cu", k + 1, turned))
            if i < n - 1: q = die[k - 1] if turned else die[k]; T += [(q / 2, "fr4", 0, turned)] * 2
    H = sum(t[0] for t in T); w1 = WIN.get(name, 5.1); e1 = (-(w1 - H) / 2, w1, 5.1, 5.1); e2 = (-(win2 - H) / 2, win2, low2, 3.18)      # z of the window floor, window, part below, back above
    zb = [H]
    for t in T: zb.append(zb[-1] - t[0])
    Z = sorted({round(v, 5) for v in zb} | {round(v, 5) for c in (e1, e2) for v in (c[0] - c[2], c[0] - c[2] / 2, c[0], c[0] + c[1], c[0] + c[1] + c[3] / 2, c[0] + c[1] + c[3])}); Z = np.array([v for i, v in enumerate(Z) if i == 0 or v - Z[i - 1] > 1e-3]); mz = (Z[1:] + Z[:-1]) / 2; dz = np.diff(Z); nz = len(mz)
    kx = np.full((nx, ny, nz), 1e-9); ky, kz, Q = kx.copy(), kx.copy(), np.zeros(kx.shape); solid = np.zeros(kx.shape, bool); inner = solid.copy(); W = {}
    bar = np.zeros((nx, ny)); add = [(v[1], v[2], v[3]) for v in G["vias"]] + [(p[3], p[4], 1.1) for p in G["pins"]]
    for x, y, dr in add: bar[min(nx - 1, int((x - x0) / dx)), min(ny - 1, int((y - y0) / dy))] += np.pi * (dr + .018) * .018 / dx / dy
    rp, rs = X[name]["Rp"], X[name]["Rs"]; wt = {**{k: ("P", v) for k, v in prim.items()}, **{k: ("S", v) for k, v in sec.items()}}; z = H; wind = np.zeros(kx.shape, bool)
    for t, kind, l, b in T:
        for k in np.where((mz < z) & (mz > z - t))[0]:
            solid[:, :, k] = brd; kk = K["xy"]
            if kind == "gap": kx[:, :, k][brd] = ky[:, :, k][brd] = kz[:, :, k][brd] = .5 / (.2 / .16 + .3 / .027) if nb == 3 else K["gap"]
            elif kind == "fr4": kx[:, :, k][brd] = ky[:, :, k][brd] = K["xy"]; kz[:, :, k][brd] = (K["z"] + (bar[::-1] if b else bar) * K["cu"])[brd]
            else:
                nets = G["cu"][str(l)]; m = sum(ras(poly(g)) for g in nets.values()).clip(0, 1); pass
                if b: m = np.flip(m, (0, 1))
                kf = np.where(m > 0, K["cu"], K["xy"]); a_, b_ = (1 / (1 / kf).mean(1)).mean(2), (1 / (1 / kf).mean(3)).mean(1); fm = m.mean((1, 3))
                kx[:, :, k][brd] = a_[brd]; ky[:, :, k][brd] = b_[brd]; kz[:, :, k][brd] = np.maximum(fm * K["cu"], K["z"])[brd]
                if l in wt:
                    w, nt = wt[l]; grp = prim if w == "P" else sec; p = (rp * ip ** 2 if w == "P" else rs * isec ** 2) * nt ** 2 / sum(v ** 2 for v in grp.values()) / nb
                    g = fm * brd * (cy > -58); Q[:, :, k] += p * g / g.sum(); wind[:, :, k] = g > .5
                if "PRI" in nets: g = fm * brd * (cy < -60); Q[:, :, k] += (RL[name] * 1e-3 * ip ** 2 / (nb * n)) * g / g.sum()
        z -= t
    for c, ang, C, w in (((10.2, 53.8, 64., 50.8), 0, e1, core), ((6.35, 25.4, 31.75, 20.3), 1, e2, lcore)):
        u, v = (cx, cy) if not ang else (cy + 76.5, cx); foot = (abs(u) < c[2] / 2) & (abs(v) < c[3] / 2); leg = foot & ((abs(u) < c[0] / 2) | (abs(u) > c[1] / 2)); me = np.zeros(kx.shape, bool)
        for k in range(nz):
            if not C[0] - C[2] < mz[k] < C[0] + C[1] + C[3]: continue
            s = leg if C[0] < mz[k] < C[0] + C[1] else foot
            if (s & solid[:, :, k] & foot & ~leg).any(): raise SystemExit("board through the core")
            for g in (kx, ky, kz): g[:, :, k][s] = K["fe"]
            Q[:, :, k][s] = 0; me[:, :, k] = s; solid[:, :, k] |= s; q = foot & ~solid[:, :, k] & (C[0] < mz[k] < C[0] + C[1]); inner[:, :, k] |= q
            for g in (kx, ky, kz): g[:, :, k][q] = K["air"]
        vv = me * dz; Q += w * vv / vv.sum(); W["core E%d" % c[2]] = me
    act = solid | inner; I = np.arange(act.size).reshape(act.shape); N = act.size; r, cc, g = [], [], []; diag = np.zeros(act.shape); D = (np.full(nx, dx), np.full(ny, dy), dz)
    for ax, kk in enumerate((kx, ky, kz)):
        o = [i for i in range(3) if i != ax]; A = np.ones((1, 1, 1))
        for i in o: s = [1, 1, 1]; s[i] = -1; A = A * D[i].reshape(s)
        s = [1, 1, 1]; s[ax] = -1; hd = (D[ax].reshape(s) / 2 / kk); lo = tuple(slice(0, -1) if i == ax else slice(None) for i in range(3)); hi = tuple(slice(1, None) if i == ax else slice(None) for i in range(3)); both = act[lo] & act[hi]
        ga = (np.broadcast_to(A, [1 if i == ax else act.shape[i] for i in range(3)]) / (hd[lo] + hd[hi])) * 1e-3; r.append(I[lo][both]); cc.append(I[hi][both]); g.append(ga[both])
        P = np.pad(~act, [(1, 1) if i == ax else (0, 0) for i in range(3)], constant_values=True)
        for sl in (slice(0, -2), slice(2, None)): diag += solid * P[tuple(sl if i == ax else slice(None) for i in range(3))] * A * h * 1e-6
    r, cc, g = map(np.concatenate, (r, cc, g)); M = sp.coo_matrix((np.r_[g, g, -g, -g], (np.r_[r, cc, r, cc], np.r_[r, cc, cc, r])), (N, N)).tocsr() + sp.diags(diag.ravel()); j = np.where(act.ravel())[0]; M = M[j][:, j]; q = Q.ravel()[j]
    x, info = cg(M, q, rtol=1e-7, maxiter=20000, M=sp.diags(1 / M.diagonal())); assert info == 0; t = np.zeros(N); t[j] = x; out = float(t @ diag.ravel()); assert abs(out / q.sum() - 1) < .01, (out, q.sum()); t = t.reshape(act.shape)
    return name, h, dict(watts=round(float(q.sum()), 1), winding_max=round(float(t[wind].max()), 1), **{k + "_max": round(float(t[m].max()), 1) for k, m in W.items()}, per_layer=[round(float(t[:, :, k][wind[:, :, k]].max()), 1) for k in range(nz) if wind[:, :, k].any()][::-1])
if __name__ == "__main__":
    cell = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0; import sizing as s; jobs, lab = [], []
    for vo, io in ((200, 5), (400, 2.5)):
        d = s.dcdc(vo, io); i = d["irms_p"]
        for h in (13.7, 23.):
            for b in B: jobs.append((b, i, i / 1.25, d["loss"]["xfmr_core"], d["loss"]["Lser_core"], h, cell)); lab.append((vo, io))
    with ProcessPoolExecutor(4) as p: res = list(p.map(run, jobs))
    out = []
    for (vo, io), (n, h, r) in zip(lab, res): print("%3d V %.1f A  h %4.1f  %-8s %4.1f W  winding +%.1f K  big core +%.1f  small core +%.1f  layers %s" % (vo, io, h, n, r["watts"], r["winding_max"], r["core E64_max"], r["core E31_max"], r["per_layer"])); out.append(dict(vo=vo, io=io, h=h, board=n, **r))
    json.dump(out, open(H0 + "/xfmr_heat.json", "w"), indent=1)

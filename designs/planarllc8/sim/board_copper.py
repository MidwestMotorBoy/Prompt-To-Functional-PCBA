"""board_copper.py <items.json from tools/planar/copper_items.py> <board.json from copper_dump.py>: resistance of the pours between the parts, windings left out,
and the watts they cost at every point of operating.json. Direct current, 80 C, 2 oz on all layers. At 100-180 kHz the skin depth is about 0.2 mm, so a pour is evenly filled
through its thickness, but current that crowds under its return path is not in this number. operating.py uses 0.8 mohm x Isec^2 + 1 mohm x Iout^2 for the same thing."""
import json, os, sys
import numpy as np, scipy.sparse as sp, shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, "..")]
from windings import solve, LAYERS
IT = json.load(open(sys.argv[1]))["items"]; HOLES = json.load(open(sys.argv[2]))["holes"]; h, CU, RHO = .15, .07, 1.724e-5 * (1 + .00393 * 60)
poly = lambda ps: shapely.make_valid(unary_union([Polygon(p[0], p[1:]) for p in ps if len(p[0]) > 2]))

def path(net, src, dst):
    it = [i for i in IT if i[2] == net and i[1] != "turn"]; g = {l: unary_union([poly(i[4]) for i in it if i[0] == l] or [Polygon()]) for l in LAYERS}
    b = np.array([q.bounds for q in g.values() if not q.is_empty]); xs = np.arange(b[:, 0].min(), b[:, 2].max() + h, h); ys = np.arange(b[:, 1].min(), b[:, 3].max() + h, h); X, Y = np.meshgrid(xs, ys); n = X.size
    M = [shapely.contains_xy(g[l], X, Y) for l in LAYERS]; idx = np.arange(8 * n).reshape(8, *X.shape); R, C, G = [], [], []
    for k in range(8):
        for a, c, e in ((idx[k][:, :-1], idx[k][:, 1:], M[k][:, :-1] & M[k][:, 1:]), (idx[k][:-1], idx[k][1:], M[k][:-1] & M[k][1:])): R.append(a[e]); C.append(c[e]); G.append(np.full(e.sum(), CU / RHO))
    for x, y, d in HOLES:
        i, j = round((y - ys[0]) / h), round((x - xs[0]) / h)
        if 0 <= i < len(ys) and 0 <= j < len(xs):
            on = [k for k in range(8) if M[k][i, j]]; gz = np.pi * (d + .018) * .018 / RHO
            for p, q in zip(on, on[1:]): R.append([idx[p][i, j]]); C.append([idx[q][i, j]]); G.append([gz / (q - p) / .2186])
    R, C, G = map(np.concatenate, (R, C, G)); N = 8 * n; A = sp.coo_matrix((np.r_[G, G, -G, -G], (np.r_[R, C, R, C], np.r_[R, C, C, R])), (N, N)).tocsr()
    def end(names):
        o = []
        for i in it:
            if i[1] == "pad" and (i[3] in names) and i[0] in (("F.Cu", "B.Cu") if i[3][:2] in ("T1", "L1", "J1", "J2") else ("F.Cu",)): o.append(idx[LAYERS.index(i[0])][shapely.contains_xy(poly(i[4]), X, Y)])
        if not o: raise SystemExit("no pad %s on %s" % (names, net))
        return np.unique(np.concatenate(o))
    s, d = end(src), end(dst); _, lab = sp.csgraph.connected_components(A); live = np.isin(lab, lab[s]); v = np.zeros(N); v[s] = 1; fx = np.zeros(N, bool); fx[s] = fx[d] = True; f = np.where(live & ~fx)[0]
    if not np.isin(lab[d], lab[s]).any(): raise SystemExit("open: %s" % net)
    v[f] = solve(A[f][:, f], -(A[f] @ v)); return 1 / float((A @ v)[s].sum())

if __name__ == "__main__":
    pads = {}; [pads.setdefault(i[2], set()).add(i[3]) for i in IT if i[1] == "pad"]; P = lambda net, *refs: sorted(p for p in pads[net] if p.split(".")[0] in refs)
    cer = ["C25", "C26", "C27", "C28", "C29", "C30", "C31"]; J = [("SR1_D", ("T1",), ("Q3",), "half"), ("SR2_D", ("T1",), ("Q4",), "half"), ("GND", ("Q3",), cer, "half"), ("GND", ("Q4",), cer, "half"), ("12V", ("T1",), cer, "sec"), ("12V", cer, ("J2",), "out"), ("GND", cer, ("J2",), "out"),
        ("SW", ("Q1",), ("L1",), "hp"), ("SW", ("Q2",), ("L1",), "hp"), ("LX", ("L1",), ("T1",), "pri"), ("CR", ("T1",), ("C15", "C16", "C17", "C18", "C38", "C39"), "pri"), ("PGND", ("C15", "C16", "C17", "C18", "C38", "C39"), ("Q2",), "pri")]
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(4) as p: r = list(p.map(path, [j[0] for j in J], [P(j[0], *j[1]) for j in J], [P(j[0], *j[2]) for j in J]))
    for j, x in zip(J, r): print("%-6s %s to %s: %.3f mohm (%s)" % (j[0], "+".join(j[1][:2]), "+".join(j[2][:2]), x * 1e3, j[3]))
    s = {k: sum(x for j, x in zip(J, r) if j[3] == k) for k in ("half", "sec", "out", "hp", "pri")}
    for w in json.load(open(os.path.join(H, "operating.json")))["points"]:
        a, b, o = w["Isec_rms"] ** 2, w["Ipri_rms"] ** 2, w["iout"] ** 2; print("%g V %4g A: %.3f W solved, %.3f W assumed" % (w["vin"], w["iout"], a * s["sec"] + a / 2 * s["half"] + o * s["out"] + b * s["pri"] + b / 2 * s["hp"], w["board_W"]))

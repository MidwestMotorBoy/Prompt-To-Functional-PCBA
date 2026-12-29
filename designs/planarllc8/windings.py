"""windings.py: the two magnetic parts of planarllc8, made of the copper of an 8-layer board (all layers 2 oz).

T1, E32 core, 4 turns to 2 + 2 with a centre tap. Two halves with the same order, top to bottom:
    P  S1 S2 P  |  P  S1 S2 P      every layer of P has two turns; layers 1 and 8 wind inwards, 4 and 5 outwards, so two primaries in parallel
    S1 = L2 then L6, S2 = L3 then L7, one full-width turn on each
L1, E22 core, 2 turns. Turn 1 = layers 1, 4, 5, 8 and turn 2 = layers 2, 3, 6, 7: mixed, so each layer of a turn carries its share of the current.
Frame: mm, core centre at 0,0, long axis of the core along x, primary ends towards +y, all other terminals towards -y.

python3 windings.py footprints <folder>      python3 windings.py resistance [temp C]      python3 windings.py picture <png>
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../tools/planar"))
import numpy as np
from shapely.geometry import box, Polygon, Point
from shapely.ops import unary_union
from shapely import affinity, contains_xy
import winding6 as W
from inductor import core, slots
W.LAYERS = LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu")
KT, KL = "E32/PLT32-3C95", "E22/PLT22-3C95"; CT, CL = core(KT), core(KL); SPACER = dict(T=0.127, L=0.1016)      # Kapton under all legs: 5 mil under T1, 4 mil (two layers of 2 mil) under L1
EDGE, GAP = W.EDGE, .25
# transformer
XT, YS, YP = 13.6, 17.6, 17.2                         # half width of the end turns; how far they reach (secondary at the tab end; primary)
SEC = dict(D1=(-13.6, -8.55), J1=(-8.3, -2.95), CT=(-2.7, 2.7), J2=(2.95, 8.3), D2=(8.55, 13.6)); TIP_T = -22.0; VYT = (-19.0, -19.85, -20.7)
PV = [(x, y) for x in (-1.3, -.45, .4, 1.25) for y in (11.45, 12.3)]                                       # middle of the primary
P1V = [(8.2 + .85 * i, y) for i in range(6) for y in (19.4, 20.25)]; P2V = [(-x, y) for x, y in P1V]      # its two ends
# inductor
XL, YL = 9.5, 14.6
IND = dict(IN=(-9.5, -3.3), MID=(-3.05, 3.05), OUT=(3.3, 9.5)); TIP_L = -18.6; VYL = (-16.0, -16.8, -17.6)


def primary(c):
    """two turns on one layer: from the terminal at the right of the +y end inwards to PV"""
    xi, yi, xw = W.frame(c); xm = (xi + xw) / 2; g = GAP / 2; yo, ylow = YP, YP - .9; ym = (yi + yo) / 2; ylm = (yi + ylow) / 2; x0, x1, ch = 2.0, 7.4, 2.
    side = unary_union([box(-xw, -yi - .01, xw, yi + .01), Polygon([(-XT, yi), (XT, yi), (XT, yo), (-XT + ch, yo), (-XT, yo - ch)]), Polygon([(-XT, -yi), (XT, -yi), (XT, -ylow + ch), (XT - ch, -ylow), (-XT + ch, -ylow), (-XT, -ylow + ch)])])
    ring = box(-xm - g, -ylm - g, xm + g, ym + g).difference(box(-xm + g, -ylm + g, xm - g, ym - g)).difference(box(x0 + GAP, ym - 1, x1, ym + 1))
    cut = unary_union([ring, box(x0, 0, x0 + GAP, ym + g), box(x1, ym - g, x1 + GAP, yo + 1), unary_union(slots(c)).buffer(EDGE, 8)])
    return W.one(unary_union([side, box(x1 + GAP, yo - 1, 13.1, 21.0)]).difference(cut), "primary")


def transformer(c):
    anti = unary_union([Point(p).buffer(.6) for p in PV]).envelope; anti = anti.union(box(anti.bounds[0], 0, anti.bounds[2], anti.bounds[1] + .1)); p = primary(c); q = affinity.scale(p, -1, 1, origin=(0, 0))
    W.XE = XT; t = lambda a, b: W.turn(c, SEC, a, b, TIP_T, YS, YS, anti)
    return dict(zip(LAYERS, (p, t("D1", "J1"), t("CT", "J2"), q, q, t("J1", "CT"), t("J2", "D2"), p)))


def inductor(c):
    W.XE = XL; a, b = (W.turn(c, IND, m, n, TIP_L, YL, YL) for m, n in (("IN", "MID"), ("MID", "OUT"))); return dict(zip(LAYERS, (a, b, b, a, a, b, b, a)))


def parts(_=None):
    """as winding6.parts: name -> (copper, {node: (layers it joins, vias)}, surface pads {number: (node, rect, layers)})"""
    s = lambda t, n, y0, y1: (t[n][0], y0, t[n][1], y1); l = lambda *k: tuple(LAYERS[i - 1] for i in k); two = ("F.Cu", "B.Cu"); v = lambda t, n, y: W.vias(t, n, y); C = [transformer(CT), inductor(CL)]
    tr = dict(PM=(l(1, 4, 5, 8), PV), P1=(l(1, 8), P1V), P2=(l(4, 5), P2V), D1=(l(2), v(SEC, "D1", VYT)), J1=(l(2, 6), v(SEC, "J1", VYT)), CT=(l(6, 3), v(SEC, "CT", VYT)), J2=(l(3, 7), v(SEC, "J2", VYT)), D2=(l(7), v(SEC, "D2", VYT)))
    tp = {"1": ("P1", (7.65, 18.6, 13.1, 21.0), two), "2": ("P2", (-13.1, 18.6, -7.65, 21.0), two), **{k: (n, s(SEC, n, TIP_T, -18.4), two) for k, n in (("3", "D1"), ("4", "CT"), ("5", "D2"))}}
    a, b = l(1, 4, 5, 8), l(2, 3, 6, 7); il = dict(IN=(a, v(IND, "IN", VYL)), MID=(LAYERS, v(IND, "MID", VYL)), OUT=(b, v(IND, "OUT", VYL)))
    return {"T": (C[0], tr, tp), "L": (C[1], il, {"1": ("IN", s(IND, "IN", TIP_L, -15.4), two), "2": ("OUT", s(IND, "OUT", TIP_L, -15.4), two)})}


def resistance(part, path, cu=(.07,) * 8, temp=80., h=.1, drill=.3, plate=.018, total=1.6, power=False):
    """DC ohms between two pads: one resistive sheet per layer, joined by the plated barrels; current enters along the outer edge of the pad, top and bottom.
    power=True also returns x, y and the share of the heat per layer and cell."""
    import scipy.sparse as sp, scipy.sparse.linalg as sl
    cop, nodes, pads = part; rho = 1.724e-5 * (1 + .00393 * (temp - 20)); nl = len(LAYERS); xs = np.arange(-14.4, 14.4, h) + h / 2; ys = np.arange(-23, 22, h) + h / 2; X, Y = np.meshgrid(xs, ys); n = X.size
    M = [contains_xy(cop[l], X, Y) for l in LAYERS]
    for m, r, ls in pads.values():
        for l in ls: M[LAYERS.index(l)] |= contains_xy(box(*r), X, Y)
    idx = np.arange(nl * n).reshape(nl, *X.shape); R, C, G = [], [], []
    for k in range(nl):
        for a, b, e in ((idx[k][:, :-1], idx[k][:, 1:], M[k][:, :-1] & M[k][:, 1:]), (idx[k][:-1], idx[k][1:], M[k][:-1] & M[k][1:])): R.append(a[e]); C.append(b[e]); G.append(np.full(e.sum(), cu[k] / rho))
    gz = np.pi * (drill + plate) * plate / (rho * (total - .07) / (nl - 1))
    for vs in [v[1] for v in nodes.values()]:
        for x, y in vs:
            i, j = np.abs(ys - y).argmin(), np.abs(xs - x).argmin(); ring = [(p, q) for p in range(i - 2, i + 3) for q in range(j - 2, j + 3) if np.hypot(xs[q] - x, ys[p] - y) <= drill / 2 + h / 2]
            for k in range(nl):
                for p, q in ring:
                    if k < nl - 1: R.append([idx[k][p, q]]); C.append([idx[k + 1][p, q]]); G.append([gz / len(ring)])
                for (p, q), (p2, q2) in zip(ring, ring[1:]): R.append([idx[k][p, q]]); C.append([idx[k][p2, q2]]); G.append([cu[k] / rho])
    R, C, G = map(np.concatenate, (R, C, G)); N = nl * n; A = sp.coo_matrix((np.r_[G, G, -G, -G], (np.r_[R, C, R, C], np.r_[R, C, C, R])), (N, N)).tocsr()
    def end(num):
        _, r, ls = pads[num]; r = (r[0], r[1], r[2], r[1] + .4) if r[1] < 0 else (r[0], r[3] - .4, r[2], r[3]); return idx[0][contains_xy(box(*r), X, Y)]
    src, dst = end(path[0]), end(path[1]); _, lab = sp.csgraph.connected_components(A)
    if lab[src[0]] != lab[dst[0]]: raise SystemExit("%s and %s are not joined" % path)
    live = np.where(lab == lab[src[0]])[0]; v = np.zeros(N); v[src] = 1; fx = np.zeros(N, bool); fx[src] = fx[dst] = True; f = live[~fx[live]]
    v[f] = solve(A[f][:, f], -(A[f] @ v)); r = 1 / float((A @ v)[src].sum())
    if not power: return r
    w = G * (v[R] - v[C]) ** 2; q = (np.bincount(R, w, N) + np.bincount(C, w, N)) / 2
    return r, xs, ys, q.reshape(nl, *X.shape) / q.sum()


def solve(A, b):
    import pyamg
    from scipy.sparse.linalg import cg
    x, info = cg(A, b, rtol=1e-8, maxiter=2000, M=pyamg.smoothed_aggregation_solver(A, max_coarse=500).aspreconditioner())
    if info: raise SystemExit("resistance solve did not converge")
    return x


def picture(png):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    P = parts(); fig, ax = plt.subplots(2, 8, figsize=(21, 9), constrained_layout=True); col = dict(P="#c8702a", A="#2f78b3", B="#3f9a72"); role = "PABPPABP"; tt = ("primary 1, turns 1-2", "secondary 1, turn 1", "secondary 2, turn 1", "primary 1, turns 3-4", "primary 2, turns 3-4", "secondary 1, turn 2", "secondary 2, turn 2", "primary 2, turns 1-2")
    for r, (k, c) in enumerate((("T", CT), ("L", CL))):
        cop, nodes, pads = P[k]
        for i, l in enumerate(LAYERS):
            a = ax[r][i]; a.fill(*cop[l].exterior.xy, color=col[role[i]] if r == 0 else "#8a69ad"); a.set_title("L%d: %s" % (i + 1, tt[i] if r == 0 else "turn %d" % (1 if i in (0, 3, 4, 7) else 2)), fontsize=10)
            for s in slots(c): a.fill(*s.exterior.xy, color="#4a4a4a")
            for n, (_, vs) in nodes.items():
                for x, y in vs: a.add_patch(plt.Circle((x, y), .2, fc="w", ec="k", lw=.5))
                if i in (0, 7) and n in [p[0] for p in pads.values()]: x, y = np.mean(vs, 0); a.text(x, y + (2.6 if y > 0 else -4), n, ha="center", fontsize=9)
            a.set_aspect("equal"); a.set_xlim(-18, 18); a.set_ylim(-25, 24); a.axis("off")
    ax[0][0].text(-18, 23, "Transformer T1, E32", fontsize=12); ax[1][0].text(-18, 20, "Inductor L1, E22", fontsize=12); fig.savefig(png, dpi=110)


NAMES = dict(T="T_PCB_E32_4T_2x2T_8L", L="L_PCB_E22_2T_8L")
if __name__ == "__main__":
    P = parts(); [W.check(p) for p in P.values()]
    if sys.argv[1] == "footprints":
        os.makedirs(sys.argv[2], exist_ok=True)
        for k, c, xe, w in (("T", CT, XT, "Transformer, 4 turns to 2 + 2 turns centre tapped"), ("L", CL, XL, "Inductor, 2 turns")): W.XE = xe; open(os.path.join(sys.argv[2], NAMES[k] + ".kicad_mod"), "w").write(W.footprint(P[k], c, NAMES[k], w)); print(NAMES[k])
    elif sys.argv[1] == "picture": picture(sys.argv[2])
    else:
        t = float(sys.argv[2]) if len(sys.argv) > 2 else 80.
        for k, p, n in (("T", ("1", "2"), "primary"), ("T", ("3", "4"), "secondary 1"), ("T", ("4", "5"), "secondary 2"), ("L", ("1", "2"), "inductor")): print("%-12s %.2f mohm at %g C" % (n, 1e3 * resistance(P[k], p, temp=t), t))

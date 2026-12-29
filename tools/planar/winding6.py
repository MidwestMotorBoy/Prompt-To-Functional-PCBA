"""winding6.py: two magnetic parts made of the copper of a 6-layer board, both on an E22 core with a plate.

transformer: 4 turns to 2 + 2 turns with a centre tap. Primary: two turns on the top and two on the bottom layer.
  Secondary: S1 = L2 then L4, S2 = L3 then L5, one full-width turn on each. Primary ends towards +y, secondary towards -y.
inductor:    2 turns; three layers in parallel for each.
Frame: mm, core centre at 0,0, long axis of the core along x.

python3 winding6.py footprints <core> <folder>      python3 winding6.py resistance <core> [temp C]
"""
import sys, os
import numpy as np
from shapely.geometry import box, Polygon, Point
from shapely.ops import unary_union
from shapely import contains_xy, affinity
from inductor import core, slots
LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu")
EDGE, GAP = 0.25, 0.25
XE = 9.5                                               # half width of the end turns
SEC = dict(D1=(-9.5, -6.0), J1=(-5.75, -2.25), CT=(-2.0, 2.0), J2=(2.25, 5.75), D2=(6.0, 9.5)); SEC_TIP = -18.0
IND = dict(IN=(-9.5, -3.3), MID=(-3.05, 3.05), OUT=(3.3, 9.5)); IND_TIP = -17.6
VY = (-15.0, -15.8, -16.6)


def frame(c):
    cx, cy = c["cutout"]["centre"][0] / 2 + .1, c["cutout"]["centre"][1] / 2 + .1
    return cx + EDGE, cy + EDGE, c["cutout"]["inner_max"] / 2 - .05 - EDGE       # copper starts at x, at y; window's outer copper edge


def turn(c, tabs, a, b, tip, y0=13.5, y1=13.5, anti=None):
    """One full-width open turn between tab a (left) and tab b (right), both towards -y."""
    xi, yi, xw = frame(c); ch = 1.5
    body = Polygon([(-XE, -y0), (XE, -y0), (XE, -yi), (xw, -yi), (xw, yi), (XE, yi), (XE, y1 - ch), (XE - ch, y1), (-XE + ch, y1), (-XE, y1 - ch), (-XE, yi), (-xw, yi), (-xw, -yi), (-XE, -yi)])
    s = (tabs[a][1] + tabs[b][0]) / 2; w = tabs[b][0] - tabs[a][1]; h = max(-xi + .5, min(xi - .5, s))
    slit = unary_union([box(s - w / 2, tip - 1, s + w / 2, -y0 + .4), Polygon([(s - w / 2, -y0 + .3), (s + w / 2, -y0 + .3), (h + w / 2 + .1, -yi + .3), (h - w / 2 - .1, -yi + .3)])])
    p = unary_union([body] + [box(tabs[t][0], tip, tabs[t][1], -y0 + 1) for t in (a, b)]).difference(slit).difference(unary_union(slots(c)).buffer(EDGE, 8))
    if anti is not None: p = p.difference(anti)
    return one(p, "%s-%s" % (a, b))


def one(p, n):
    p = p.buffer(-.05).buffer(.05)
    if p.geom_type != "Polygon" or p.interiors: raise SystemExit("turn %s is not one open strip: a closed ring would be a shorted turn" % n)
    return p


PV = [(x, y) for x in (-.85, 0, .85) for y in (9.1, 9.95)]        # vias in the middle of the primary
P2V = [(-8.4 + .85 * i, y) for i in range(4) for y in (15.5, 16.35)]


def primary(c):
    """Two turns in one layer, wound inwards. Mirrored for the bottom, so both layers drive flux the same way."""
    xi, yi, xw = frame(c); xm, ym, g = (xi + xw) / 2, 10.925, GAP / 2; x0, x1 = 1.5, 4.7; yo = 13.5; ylow = 12.9
    side = unary_union([box(-xw, -yi - .01, xw, yi + .01), box(-XE, yi, XE, yo), box(-XE, -ylow, XE, -yi)])
    side = side.intersection(Polygon([(-XE, -ylow + 1.5), (-XE + 1.5, -ylow), (XE - 1.5, -ylow), (XE, -ylow + 1.5), (XE, yo), (-XE + 1.5, yo), (-XE, yo - 1.5)]))
    ylm = (yi + ylow) / 2                              # strip boundary at the far end
    ring = box(-xm - g, -ylm - g, xm + g, ym + g).difference(box(-xm + g, -ylm + g, xm - g, ym - g)).difference(box(x0 + GAP, ym - 1, x1, ym + 1))
    cut = unary_union([ring, box(x0, 0, x0 + GAP, ym + g), box(x1, ym - g, x1 + GAP, yo + 1), unary_union(slots(c)).buffer(EDGE, 8)])
    p = unary_union([side, box(x1 + GAP, yo - 1, 9.0, 17.3)]).difference(cut)
    return one(p, "primary")


def transformer(c):
    anti = unary_union([Point(p).buffer(.3 + .3) for p in PV]).envelope.union(box(-1.45, 0, 1.45, 9)); p = primary(c)
    t = lambda a, b: turn(c, SEC, a, b, SEC_TIP, 13.5, 14.3, anti)
    return {"F.Cu": p, "In1.Cu": t("D1", "J1"), "In2.Cu": t("CT", "J2"), "In3.Cu": t("J1", "CT"), "In4.Cu": t("J2", "D2"), "B.Cu": affinity.scale(p, -1, 1, origin=(0, 0))}


def inductor(c):
    a, b = turn(c, IND, "IN", "MID", IND_TIP), turn(c, IND, "MID", "OUT", IND_TIP)
    return dict(zip(LAYERS, (a, a, a, b, b, b)))


def vias(tabs, n, ys=VY):
    a, b = tabs[n]; k = int((b - a - .7) / .85) + 1; m = (a + b) / 2
    return [(m + (i - (k - 1) / 2) * .85, y) for i in range(k) for y in ys]


def parts(c):
    """name -> (copper, {node: (layers it joins, vias)}, surface pads {number: (node, rect, layers)})"""
    s = lambda t, n, y0, y1: (t[n][0], y0, t[n][1], y1)
    tr = dict(PM=(("F.Cu", "B.Cu"), PV), P2=(("B.Cu",), P2V), D1=(("In1.Cu",), vias(SEC, "D1")), J1=(("In1.Cu", "In3.Cu"), vias(SEC, "J1")), CT=(("In3.Cu", "In2.Cu"), vias(SEC, "CT")), J2=(("In2.Cu", "In4.Cu"), vias(SEC, "J2")), D2=(("In4.Cu",), vias(SEC, "D2")))
    tp = {"1": ("P1", (4.95, 14.8, 9.0, 17.3), ("F.Cu",)), "2": ("P2", (-9.0, 14.8, -4.95, 17.3), ("F.Cu", "B.Cu")), "3": ("D1", s(SEC, "D1", SEC_TIP, -14.4), ("F.Cu", "B.Cu")), "4": ("CT", s(SEC, "CT", SEC_TIP, -14.4), ("F.Cu", "B.Cu")), "5": ("D2", s(SEC, "D2", SEC_TIP, -14.4), ("F.Cu", "B.Cu"))}
    a, b = LAYERS[:3], LAYERS[3:]
    il = dict(IN=(a, vias(IND, "IN")), MID=(LAYERS, vias(IND, "MID")), OUT=(b, vias(IND, "OUT")))
    ip = {"1": ("IN", s(IND, "IN", IND_TIP, -14.4), ("F.Cu",)), "2": ("OUT", s(IND, "OUT", IND_TIP, -14.4), ("F.Cu", "B.Cu"))}
    return {"T": (transformer(c), tr, tp), "L": (inductor(c), il, ip)}


def check(part):
    cop, nodes, pads = part
    for n, (ls, vs) in nodes.items():
        for x, y in vs:
            q = Point(x, y).buffer(.3)
            for l in LAYERS:
                if l in ls and not cop[l].contains(q): raise SystemExit("via %s %.2f,%.2f not inside its turn on %s" % (n, x, y, l))
                if l not in ls and cop[l].distance(q) < GAP - 1e-6 and not (l in pads_of(pads, n)): raise SystemExit("via %s %.2f,%.2f is %.2f from a turn it must not touch on %s" % (n, x, y, cop[l].distance(q), l))
    for k, (n, r, ls) in pads.items():
        for l in ls:
            if l not in nodes.get(n, (("F.Cu",),))[0] and cop[l].distance(box(*r)) < (1.0 if "PM" in nodes else GAP - 1e-6): raise SystemExit("pad %s too near the winding on %s" % (k, l))


def pads_of(pads, n): return [l for m, r, ls in pads.values() if m == n for l in ls]


def resistance(part, path, cu=(.07,) * 6, temp=80., h=.1, drill=.3, plate=.018, total=1.6, power=False):
    """DC ohms between two nodes: one resistive sheet per layer, joined by the plated barrels. Current enters at the tab pad's outer end.
    power=True also returns where the heat arises: x, y and the share of it per layer and cell."""
    import scipy.sparse as sp, scipy.sparse.linalg as sl
    cop, nodes, pads = part; rho = 1.724e-5 * (1 + .00393 * (temp - 20)); nl = len(LAYERS)
    xs = np.arange(-10, 10, h) + h / 2; ys = np.arange(-19, 18, h) + h / 2; X, Y = np.meshgrid(xs, ys); n = X.size; M = [contains_xy(cop[l], X, Y) for l in LAYERS]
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
        _, r, ls = pads[num]; r = (r[0], r[1], r[2], r[1] + .4) if r[1] < 0 else (r[0], r[3] - .4, r[2], r[3]); return idx[LAYERS.index(ls[0])][contains_xy(box(*r), X, Y)]
    src, dst = end(path[0]), end(path[1]); nc, lab = sp.csgraph.connected_components(A)
    if lab[src[0]] != lab[dst[0]]: raise SystemExit("%s and %s are not joined" % path)
    live = np.where(lab == lab[src[0]])[0]; v = np.zeros(N); v[src] = 1; fx = np.zeros(N, bool); fx[src] = fx[dst] = True; f = live[~fx[live]]
    v[f] = sl.spsolve(A[f][:, f].tocsc(), -(A[f] @ v)); r = 1 / float((A @ v)[src].sum())
    if not power: return r
    w = G * (v[R] - v[C]) ** 2; q = (np.bincount(R, w, N) + np.bincount(C, w, N)) / 2      # heat per cell; divided by its sum below
    return r, xs, ys, q.reshape(nl, *X.shape) / q.sum()


def footprint(part, c, name, what):
    cop, nodes, pads = part; q = lambda v: "%.4f" % v; pts = lambda p: " ".join("(xy %s %s)" % (q(x), q(y)) for x, y in list(p.exterior.coords)[:-1])
    o = ['(footprint "%s" (version 20241229) (generator "tools/planar/winding6.py") (layer "F.Cu")' % name, '\t(descr "%s, board copper around %s")' % (what, ", ".join(p["mpn"] for p in c["parts"])), '\t(tags "planar magnetics PCB winding")',
         '\t(property "Reference" "REF**" (at 0 -19.2 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))', '\t(property "Value" "%s" (at 0 0 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))' % name, '\t(attr exclude_from_pos_files)']
    free = [n for n in nodes if n not in [p[0] for p in pads.values()]]; num = {p[0]: k for k, p in pads.items()}; num.update({n: str(len(pads) + 1 + i) for i, n in enumerate(free)})
    o.append('\t(net_tie_pad_groups "%s")' % ", ".join(sorted(num.values())))
    for l, p in cop.items(): o.append('\t(fp_poly (pts %s) (stroke (width 0) (type solid)) (fill solid) (layer "%s"))' % (pts(p.simplify(.002)), l))
    for s in slots(c): o.append('\t(fp_poly (pts %s) (stroke (width 0.05) (type solid)) (fill no) (layer "Edge.Cuts"))' % pts(s.simplify(.003)))
    a, d = c["outer"] / 2, c["depth"] / 2
    for l in ("F.Fab", "B.Fab"): o.append('\t(fp_rect (start %s %s) (end %s %s) (stroke (width 0.1) (type solid)) (fill no) (layer "%s"))' % (q(-a), q(-d), q(a), q(d), l))
    for x in (-1, 1):
        for y in (-1, 1):
            for l in ("F.SilkS", "B.SilkS"): o.append('\t(fp_line (start %s %s) (end %s %s) (stroke (width 0.15) (type solid)) (layer "%s"))' % (q(x * 11.4), q(y * 8.75), q(x * 10.0), q(y * 8.75), l))
    allc = unary_union(list(cop.values()) + [box(*r) for _, r, _ in pads.values()]); y0, y1 = allc.bounds[1] - .3, allc.bounds[3] + .3
    body = unary_union([box(-XE - .3, y0, XE + .3, y1), box(-13.4, -8.8, 13.4, 8.8)])
    for l in ("F.CrtYd", "B.CrtYd"): o.append('\t(fp_poly (pts %s) (stroke (width 0.05) (type solid)) (fill no) (layer "%s"))' % (pts(body), l))
    for k, (n, r, ls) in pads.items():
        for l in ls: o.append('\t(pad "%s" smd rect (at %s %s) (size %s %s) (layers "%s") (zone_connect 2))' % (k, q((r[0] + r[2]) / 2), q((r[1] + r[3]) / 2), q(r[2] - r[0]), q(r[3] - r[1]), l))
    for n, (ls, vs) in nodes.items():
        for x, y in vs: o.append('\t(pad "%s" thru_hole circle (at %s %s) (size 0.6 0.6) (drill 0.3) (layers "*.Cu") (zone_connect 2))' % (num[n], q(x), q(y)))
    keep = body.buffer(-.15).difference(unary_union([box(r[0] - .5, min(r[1], r[3]) - 2 if r[1] < 0 else r[1], r[2] + .5, r[3] if r[1] < 0 else r[3] + 2) for _, r, _ in pads.values()]))
    if keep.geom_type != "Polygon": keep = max(keep.geoms, key=lambda g: g.area)
    o.append('\t(zone (net 0) (net_name "") (layers "*.Cu") (name "winding") (hatch edge 0.5) (connect_pads (clearance 0)) (min_thickness 0.25)\n\t\t(keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) (footprints not_allowed)) (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))\n\t\t(polygon (pts %s)))' % pts(keep))
    o.append('\t(embedded_fonts no)\n)'); return "\n".join(o) + "\n"


if __name__ == "__main__":
    c = core(sys.argv[2]); P = parts(c)
    for p in P.values(): check(p)
    if sys.argv[1] == "footprints":
        os.makedirs(sys.argv[3], exist_ok=True)
        for k, n, w in (("T", "T_PCB_E22_4T_2x2T", "Transformer, 4 turns to 2 + 2 turns centre tapped"), ("L", "L_PCB_E22_2T", "Inductor, 2 turns")): open(os.path.join(sys.argv[3], n + ".kicad_mod"), "w").write(footprint(P[k], c, n, w)); print(n)
    else:
        t = float(sys.argv[3]) if len(sys.argv) > 3 else 80.
        for k, p, n in (("T", ("1", "2"), "primary"), ("T", ("3", "4"), "secondary 1"), ("T", ("4", "5"), "secondary 2"), ("L", ("1", "2"), "inductor")): print("%-12s %.2f mohm at %g C" % (n, 1e3 * resistance(P[k], p, temp=t), t))

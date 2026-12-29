"""inductor.py: a 3-turn PCB winding for a planar E core on a 4-layer board: copper shapes, KiCad footprint, DC resistance.

Turn 1 is on the top layer, turn 2 on both inner layers in parallel, turn 3 on the bottom. The terminals and the two
via groups that step between layers sit side by side on one end of the core. Frame: mm, core centre at 0,0, the core's
long axis along x, terminals towards -y (KiCad's up).

python3 inductor.py footprint <core key> <out.kicad_mod>
python3 inductor.py resistance <core key> [outer_um inner_um] [temp C]
"""
import sys, json, os
import numpy as np
from shapely.geometry import box, Polygon
from shapely.ops import unary_union
HERE = os.path.dirname(os.path.abspath(__file__))
LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
EDGE = 0.25                                            # copper to a routed slot
# terminal and via-group spans along x: S = pad 1, A and B = layer steps, C = pad 2
TABS = dict(S=(-6.0, -2.4), A=(-2.15, -0.15), B=(0.1, 2.1), C=(2.35, 6.0))
RING, TIP = 6.6, 9.6                                   # outer edge of the end turns; end of the terminals


def core(key): return json.load(open(os.path.join(HERE, "cores.json")))[key]


def slots(c):
    """Board cut-outs, a little over the core maker's minimum: centre leg, and one outer slot a side with the clamp's notch."""
    k = c["cutout"]; cx, cy = k["centre"][0] / 2 + 0.1, k["centre"][1] / 2 + 0.1
    xi, xo, xc, yc = k["inner_max"] / 2 - 0.05, k["outer_min"] / 2 + 0.1, k["clamp_min"][0] / 2 + 0.1, k["clamp_min"][1] / 2 + 0.1
    r = 0.5; rnd = lambda p: p.buffer(-r).buffer(r, 16)
    side = unary_union([rnd(box(xi, -cy, xo, cy)), rnd(box(xi, -yc, xc, yc))])
    mir = Polygon([(-x, y) for x, y in side.exterior.coords])
    return [rnd(box(-cx, -cy, cx, cy)), side, mir]


def copper(c):
    """{layer: polygon} of the winding, tabs included."""
    sl = unary_union(slots(c)).buffer(EDGE, 8); cy = c["cutout"]["centre"][1] / 2 + 0.1
    xw = c["cutout"]["inner_max"] / 2 - 0.05 - EDGE; ch = 1.5; xe = 6.6; yk = cy + EDGE + 0.05
    outer = Polygon([(-xe + ch, -RING), (xe - ch, -RING), (xe, -RING + ch), (xe, -yk), (xw, -yk + .001), (xw, yk - .001), (xe, yk), (xe, RING - ch), (xe - ch, RING),
                     (-xe + ch, RING), (-xe, RING - ch), (-xe, yk), (-xw, yk - .001), (-xw, -yk + .001), (-xe, -yk), (-xe, -RING + ch)])
    ring = outer.difference(sl)
    tab = lambda n: box(TABS[n][0], -TIP, TABS[n][1], -RING + 1.2)
    def turn(a, b):                                    # slit between tab a (left) and tab b (right)
        s = (TABS[a][1] + TABS[b][0]) / 2; g = TABS[b][0] - TABS[a][1]
        cut = unary_union([box(s - g / 2, -TIP - 1, s + g / 2, -cy - EDGE + .1), box(min(s - g / 2, 0), -cy - EDGE - .15, max(s + g / 2, 0), -cy)])
        p = unary_union([ring, tab(a), tab(b)]).difference(cut)
        if p.geom_type != "Polygon" or p.interiors: raise SystemExit("turn %s-%s is not one open strip: a closed ring would be a shorted turn" % (a, b))
        return p
    return {"F.Cu": turn("S", "A"), "In1.Cu": turn("A", "B"), "In2.Cu": turn("A", "B"), "B.Cu": turn("B", "C")}


def vias(name):
    a, b = TABS[name]; n = 2 if b - a < 2.5 else 4; m = (a + b) / 2
    return [(m + (i - (n - 1) / 2) * 0.85, y) for i in range(n) for y in (-7.3, -8.1, -8.9)]


def check_vias(c, gap=0.25):
    """Every step via must land in the turns it joins and stay clear of the others. KiCad cannot see this: the winding is one net-tie part."""
    from shapely.geometry import Point
    joins = {"A": {"F.Cu", "In1.Cu", "In2.Cu"}, "B": {"In1.Cu", "In2.Cu", "B.Cu"}, "C": {"B.Cu"}}; cop = copper(c)
    for g, ls in joins.items():
        for x, y in vias(g):
            for l in LAYERS:
                pad = Point(x, y).buffer(0.3)
                if l in ls and not cop[l].contains(pad): raise SystemExit("via %s %.2f,%.2f is not inside its turn on %s" % (g, x, y, l))
                if l not in ls and cop[l].distance(pad) < gap - 1e-6: raise SystemExit("via %s %.2f,%.2f is %.2f mm from a turn it must not touch on %s" % (g, x, y, cop[l].distance(pad), l))


def resistance(c, cu=(0.070, 0.035, 0.035, 0.070), temp=25.0, h=0.05, drill=0.3, plate=0.018, height=1.6):
    """DC ohms from pad 1 to pad 2: sheet grids on four layers joined by the plated via barrels."""
    from shapely import contains_xy
    import scipy.sparse as sp, scipy.sparse.linalg as sl
    rho = 1.724e-5 * (1 + 0.00393 * (temp - 20)); cop = copper(c)     # ohm mm
    xs = np.arange(-7, 7, h) + h / 2; ys = np.arange(-10, 7, h) + h / 2; X, Y = np.meshgrid(xs, ys); n = X.size
    M = [contains_xy(cop[l], X, Y) for l in LAYERS]; M[0] = M[0] | contains_xy(box(TABS["C"][0], -TIP, TABS["C"][1], -RING - .3), X, Y)
    idx = np.arange(4 * n).reshape(4, *X.shape); r, cc, g = [], [], []
    for k in range(4):
        gs = cu[k] / rho
        for a, b, ma, mb in ((idx[k][:, :-1], idx[k][:, 1:], M[k][:, :-1], M[k][:, 1:]), (idx[k][:-1], idx[k][1:], M[k][:-1], M[k][1:])):
            e = ma & mb; r.append(a[e]); cc.append(b[e]); g.append(np.full(e.sum(), gs))
    area = np.pi * (drill + plate) * plate; gz = [area / (rho * d) for d in (0.25, height - 0.5, 0.25)]
    for name in "ABC":
        for x, y in vias(name):
            ij = (np.abs(ys - y).argmin(), np.abs(xs - x).argmin())
            ring = [(i, j) for i in range(ij[0] - 4, ij[0] + 5) for j in range(ij[1] - 4, ij[1] + 5) if np.hypot(xs[j] - x, ys[i] - y) <= drill / 2 + h / 2]
            for k in range(3):
                for i, j in ring: r.append([idx[k][i, j]]); cc.append([idx[k + 1][i, j]]); g.append([gz[k] / len(ring)])
            for k in range(4):                             # barrels tie their own ring on layers that carry no turn here
                for (i, j), (i2, j2) in zip(ring, ring[1:]): r.append([idx[k][i, j]]); cc.append([idx[k][i2, j2]]); g.append([cu[k] / rho])
    r, cc, g = map(np.concatenate, (r, cc, g)); N = 4 * n
    A = sp.coo_matrix((np.r_[g, g, -g, -g], (np.r_[r, cc, r, cc], np.r_[r, cc, cc, r])), (N, N)).tocsr()
    top = Y < -TIP + .4; src = idx[0][top & contains_xy(box(TABS["S"][0], -TIP, TABS["S"][1], 0), X, Y)]; dst = idx[0][top & contains_xy(box(TABS["C"][0], -TIP, TABS["C"][1], 0), X, Y)]
    d = A.diagonal(); nc, lab = sp.csgraph.connected_components(A); live = np.where((lab == lab[src[0]]) & (d > 0))[0]
    if lab[src[0]] != lab[dst[0]]: raise SystemExit("pad 1 and pad 2 are not joined")
    v = np.zeros(N); v[src] = 1; fixed = np.zeros(N, bool); fixed[src] = fixed[dst] = True; fr = live[~fixed[live]]
    v[fr] = sl.spsolve(A[fr][:, fr].tocsc(), -(A[fr] @ v)); return 1 / float((A @ v)[src].sum())


def footprint(c, key, name):
    q = lambda v: "%.4f" % v
    pts = lambda p: " ".join("(xy %s %s)" % (q(x), q(y)) for x, y in list(p.exterior.coords)[:-1])
    o = ['(footprint "%s" (version 20241229) (generator "tools/planar/inductor.py") (layer "F.Cu")' % name,
         '\t(descr "3-turn inductor made of board copper around a bought planar ferrite core: %s")' % ", ".join(p["mpn"] for p in c["parts"]),
         '\t(tags "planar inductor PCB winding")',
         '\t(property "Reference" "REF**" (at 0 -10.6 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
         '\t(property "Value" "%s" (at 0 8 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))' % name,
         '\t(attr exclude_from_pos_files)', '\t(net_tie_pad_groups "1, 2, 3, 4")']
    for l, p in copper(c).items(): o.append('\t(fp_poly (pts %s) (stroke (width 0) (type solid)) (fill solid) (layer "%s"))' % (pts(p.simplify(0.002)), l))
    for s in slots(c): o.append('\t(fp_poly (pts %s) (stroke (width 0.05) (type solid)) (fill no) (layer "Edge.Cuts"))' % pts(s.simplify(0.003)))
    def rect(x0, y0, x1, y1, l, w): o.append('\t(fp_rect (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (fill no) (layer "%s"))' % (q(x0), q(y0), q(x1), q(y1), w, l))
    a, d = c["outer"] / 2, c["depth"] / 2
    rect(-a, -d, a, d, "F.Fab", 0.1); rect(-a, -d, a, d, "B.Fab", 0.1)
    for x in (-7.35, 7.35):                              # core corners on both silkscreens
        for y in (-2.95, 2.95):
            for l in ("F.SilkS", "B.SilkS"): o.append('\t(fp_line (start %s %s) (end %s %s) (stroke (width 0.15) (type solid)) (layer "%s"))' % (q(x), q(y), q(x * .82), q(y), l))
    ct = "(xy -9.1 -3.5) (xy -6.9 -3.5) (xy -6.9 -6.9) (xy -6.2 -6.9) (xy -6.2 -9.9) (xy 6.2 -9.9) (xy 6.2 -6.9) (xy 6.9 -6.9) (xy 6.9 -3.5) (xy 9.1 -3.5) (xy 9.1 3.5) (xy 6.9 3.5) (xy 6.9 7) (xy -6.9 7) (xy -6.9 3.5) (xy -9.1 3.5)"
    for l in ("F.CrtYd", "B.CrtYd"): o.append('\t(fp_poly (pts %s) (stroke (width 0.05) (type solid)) (fill no) (layer "%s"))' % (ct, l))
    w, m = TABS["S"][1] - TABS["S"][0], sum(TABS["S"]) / 2; y0, y1 = -TIP, -RING - .3
    o.append('\t(pad "1" smd rect (at %s %s) (size %s %s) (layers "F.Cu") (zone_connect 2))' % (q(m), q((y0 + y1) / 2), q(w), q(y1 - y0)))
    w, m = TABS["C"][1] - TABS["C"][0], sum(TABS["C"]) / 2
    for l in ("F.Cu", "B.Cu"): o.append('\t(pad "2" smd rect (at %s %s) (size %s %s) (layers "%s") (zone_connect 2))' % (q(m), q((y0 + y1) / 2), q(w), q(y1 - y0), l))
    for t, num in (("C", "2"), ("A", "3"), ("B", "4")):
        for x, y in vias(t): o.append('\t(pad "%s" thru_hole circle (at %s %s) (size 0.6 0.6) (drill 0.3) (layers "*.Cu") (zone_connect 2))' % (num, q(x), q(y)))
    o.append('\t(zone (net 0) (net_name "") (layers "*.Cu") (name "winding") (hatch edge 0.5) (connect_pads (clearance 0)) (min_thickness 0.25)\n'
             '\t\t(keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) (footprints not_allowed)) (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))\n'
             '\t\t(polygon (pts (xy -2.3 -9.5) (xy 2.3 -9.5) (xy 2.3 -6.9) (xy 6.9 -6.9) (xy 6.9 -3.2) (xy 9.1 -3.2) (xy 9.1 3.2) (xy 6.9 3.2) (xy 6.9 6.9) (xy -6.9 6.9) (xy -6.9 3.2) (xy -9.1 3.2) (xy -9.1 -3.2) (xy -6.9 -3.2) (xy -6.9 -6.9) (xy -2.3 -6.9))))')
    o.append('\t(embedded_fonts no)\n)'); return "\n".join(o) + "\n"


if __name__ == "__main__":
    c = core(sys.argv[2]); check_vias(c)
    if sys.argv[1] == "footprint":
        n = os.path.basename(sys.argv[3]).replace(".kicad_mod", ""); os.makedirs(os.path.dirname(os.path.abspath(sys.argv[3])), exist_ok=True)
        open(sys.argv[3], "w").write(footprint(c, sys.argv[2], n)); print(sys.argv[3])
    else:
        a = [float(x) / 1000 for x in sys.argv[3:5]] or [0.070, 0.035]; t = float(sys.argv[5]) if len(sys.argv) > 5 else 25
        for h in (0.1, 0.05): print("grid %.2f mm: %.2f mohm at %g C" % (h, 1e3 * resistance(c, (a[0], a[1], a[1], a[0]), t, h), t))

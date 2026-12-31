"""geom.py: 4-layer board, three of which are stacked in parallel as the transformer, for JLC's stack JLC041611-7628H (1.54 mm, 1 oz everywhere, 0.505 / 0.40 / 0.505 mm). Changed from ../jlc/geom.py.
Copper as polygons, y up, mm, origin in the middle of the E64 centre leg. Writes geom.json for make_board.py and pictures.
Each board is a complete transformer. Primary: P1 pins, 4 turns of the series inductor (one per layer), L1 4 turns in, L4 4 turns out, P2 pins. Secondary: S1 pins, L2 5 turns in, middle vias, L3 5 turns out, S4 pins.
The middle leaves on L1 and L4, past the end of the primary copper, to the S2 and S3 pins, which the main board joins anyway.
Barriers: L1 to L2 and L3 to L4 (0.505 mm). On the outside, primary copper and core stay 8 mm from the middle's copper."""
import json, sys
from shapely.geometry import box, Polygon, Point, LineString
from shapely.ops import unary_union as U
from shapely.affinity import scale, translate
mir = lambda g: scale(g, -1, 1, origin=(0, 0))
SLOT = 5.5; YS = 25.9                                   # half width and half length of the centre slot
ch = lambda g, r=1.2: g.buffer(-r / 2).buffer(r / 2)    # soften outer corners a little
def tracks(a, b, n, g): t = (b - a - g * (n - 1)) / n; return [(a + i * (t + g), a + i * (t + g) + t) for i in range(n)]
def spiral(n, a, b, g, far, near, inner, exit_y, exit_box=None):
    """n turns. Legs at +-x between a and b; far end: n bands from far[0] with pitch far[1]; near end: left track 0 runs to the inner via bar, right i crosses to left i+1, right n-1 leaves at exit_y.
    All 'near' values are given for a near end at negative y. Returns list of pieces (all one conductor)."""
    T = tracks(a, b, n, g); f0, fw = far; n0, nw = near; P = []
    for i, (x0, x1) in enumerate(T):                     # far ends and legs
        y0, y1 = f0 + i * (fw + g), f0 + i * (fw + g) + fw
        P.append(box(-x1, y0, x1, y1)); P.append(box(x0, 0, x1, y1)); P.append(box(-x1, 0, -x0, y1))
    P.append(box(-T[0][1], inner[0], -T[0][0], 0)); P.append(box(-T[0][1], inner[0], inner[2], inner[1]))
    for i in range(n - 1):
        yt = n0 - i * (nw + g); yb = yt - nw                                # crossing band i
        P += [box(T[i][0], yb, T[i][1], 0), box(-T[i + 1][1], yb, T[i][1], yt), box(-T[i + 1][1], yb, -T[i + 1][0], 0)]
    P.append(box(T[-1][0], exit_y, T[-1][1], 0))
    if exit_box: P.append(exit_box)
    return U(P)
flip = lambda g: scale(g, 1, -1, origin=(0, 0))
cu = {l: {} for l in range(1, 5)}; vias = []            # vias: (net, x, y, drill, pad, tag)
def row(net, xs, y, tag, drill=.4, pad=.8): vias.extend((net, round(x, 3), round(y, 3), drill, pad, tag) for x in xs)
span = lambda a, b, n: [a + (b - a) * i / (n - 1) for i in range(n)]
def add(l, net, g): cu[l][net] = U([cu[l][net], g]) if net in cu[l] else g
# ------- primary
PX, PG = (5.9, 25.8), .5
A, B = (-28.2, -26.4), (-31.0, -29.2)                   # bars of the inner via rows, y
IY = 4.6                                                 # bars end 0.7 short of the first turn on the other side
row("PRI", span(-IY, IY, 11), sum(A) / 2, "L1-L4 inner"); row("PRI", span(-IY, IY, 11), sum(B) / 2, "L1-L4 inner")
near = (-31.9, 8.0); far = (26.4, 3.75)
C = (0.0, -76.5); TX = 21.5; TY = [9.6, 4.8, 0, -4.8, -9.6]              # inductor centre, tab column, tab heights
T0 = C[1] + TY[0]; T4 = C[1] + TY[4]
def hexits(ex): return ex
BAR = (B[0], A[1], IY + .6)
L1 = spiral(4, *PX, PG, far, near, BAR, -58, Polygon([(21.3, -44), (25.8, -44), (35, -54), (35, T0 - 1.9), (19.7, T0 - 1.9), (19.7, -58.6), (21.3, -57.4)]))
P2P, P1P = (-28.5, -95.5), (28.5, -95.5)                # pin header centres
L4 = mir(spiral(4, *PX, PG, far, near, BAR, -58, Polygon([(21.3, -44), (25.8, -44), (35, -54), (35, -98.8), (22.5, -98.8), (22.5, -58.6), (21.3, -57.4)])))
for l, g in ((1, L1), (4, L4)): add(l, "PRI", g)
bus2 = mir(Polygon([(25.8, -61), (35, -61), (35, -98.8), (22.5, -98.8), (22.5, -64)]))  # P2 bus on every layer
[add(l, "PRI", bus2) for l in (1, 2, 3)]; row("PRI", [-24.5, -27, -29.5, -32], -64.5, "P2 bus"); row("PRI", [-24.5, -27, -29.5, -32], -66.5, "P2 bus")
# ------- series inductor: E32 turned 90 degrees, one turn on each layer, slit between its two tabs
ring = box(-18.9, -12.1, 18.9, 12.1).difference(box(-11, -3.9, 11, 3.9))
for k in range(4):
    ys = (TY[k] + TY[k + 1]) / 2; r = ring.difference(LineString([(20, ys), (14.5, ys), (10, max(-3.2, min(3.2, ys)))]).buffer(.3))   # the slit must reach the hole for the core leg
    tabs = U([box(18, TY[k] - 1.8, 23.3, TY[k] + 1.8), box(18, TY[k + 1] - 1.8, 23.3, TY[k + 1] + 1.8)])
    add(k + 1, "PRI", translate(U([r, tabs]), *C))
row("PRI", [21.4], T0, "tab 0")                         # L1 only: one hole, a place to measure at
for k in range(1, 5): [row("PRI", [20.2, 21.4, 22.6], C[1] + TY[k] + d, "tab %d" % k) for d in (-1.1, 0, 1.1)]
for l in (1, 2, 3, 4): add(l, "PRI", Polygon([(19.8, T4 - 1.8), (19.8, T4 + 1.8), (28, T4 + 1.8), (35, T4 - 4), (35, -98.8), (22, -98.8), (22, T4 - 1.8)]))
# ------- secondary, buried
SX, SG = (7.6, 24.0), .5
SA = (51.6, 53.4); row("SEC", span(-IY, IY, 11), sum(SA) / 2, "middle")
YP = 73.0; PINX = {"S2": -28.5, "S4": -9.5, "S3": 9.5, "S1": 28.5}
def sec(n, bar, pin, mirror):
    """built with its near end at negative y, then turned over"""
    far_ = (33.2, 3.0); near_ = (-54.2, 2.7)
    T = tracks(*SX, n, SG); x = abs(pin); yb = near_[0] - (n - 1) * (near_[1] + SG) + SG
    e = box(x - 3.9, -YP - 2.6, x + 3.9, -YP + 2.6)
    a, b = T[-1]
    link = Polygon([(a, -56), (b, -56), (32.4, -66), (32.4, -75.6), (24.6, -75.6), (24.6, -68), (a, -62.2)]) if x > 15 else Polygon([(a, -56), (b, -56), (b, -67.4), (21, -70.4), (21, -75.6), (5.6, -75.6), (5.6, -67.9), (a, -67.9)])
    g = spiral(n, *SX, SG, far_, near_, (-bar[1], -bar[0], IY + .6), -66, U([e, link])); return flip(mir(g) if mirror else g)
add(2, "SEC", sec(5, SA, PINX["S1"], False)); add(3, "SEC", sec(5, SA, PINX["S4"], True))
MID = Polygon([(-IY - .6, SA[0]), (IY + .6, SA[0]), (13.4, 60), (13.4, YP + 2.6), (5.6, YP + 2.6), (5.6, 67.5), (-24.6, 67.5), (-24.6, YP + 2.6), (-32.4, YP + 2.6), (-32.4, 62.5), (-26, 59)])
for l in (1, 4): add(l, "SEC", MID)
pins = []                                                # (name, number, net, x, y)
num = 1
for name, net, (cx, cy), c in (("P1", "PRI", P1P, 4), ("P2", "PRI", P2P, 4), *((s, "SEC", (PINX[s], YP), 3) for s in ("S1", "S2", "S3", "S4"))):
    for i in range(2 * c): pins.append((name, num, net, round(cx + 2.54 * (i % c - (c - 1) / 2), 3), round(cy + 1.27 - 2.54 * (i // c), 3))); num += 1
OUT = (-36.5, -101.0, 36.5, 78.0)
slots = [box(-SLOT, -YS, SLOT, YS), box(26.4, -YS, 32.6, YS), box(-32.6, -YS, -26.4, YS)]
slots += [translate(box(-10.65, -3.55, 10.65, 3.55), *C)] + [translate(box(-10.65, s * 14.3 - 1.85, 10.65, s * 14.3 + 1.85), *C) for s in (1, -1)]
holes = [(-33.2, 55), (33.2, 55), (-33.2, -40), (33.2, -40)]
if __name__ == "__main__":
    bad = []; board = box(*OUT)
    pads = [(n, Point(x, y).buffer(p / 2), t) for n, x, y, d, p, t in vias] + [(n, Point(x, y).buffer(.95), "pin " + s) for s, _, n, x, y in pins]
    for l in cu:
        for net, g in cu[l].items():
            parts = list(getattr(g, "geoms", [g])); thin = g.difference(g.buffer(-.6).buffer(.62)).area
            print("L%d %-6s %d piece(s) %6.0f mm2, narrow bits %.1f mm2" % (l, net, len(parts), g.area, thin))
            for p in parts:
                for i in p.interiors:
                    if any(Polygon(i).contains(s.centroid) for s in slots): bad.append("L%d %s: closed ring round a core leg" % (l, net))
            for s in slots:
                need = .3 if net == "PRI" else 8 if l in (1, 4) else 1.9
                if g.distance(s) < need: bad.append("L%d %s %.2f from a slot" % (l, net, g.distance(s)))
            if g.distance(board.exterior) < 1: bad.append("L%d %s at the board edge %.2f" % (l, net, g.distance(board.exterior)))
            for n, p, t in pads:
                d = g.distance(p)
                if n != net and d < (2 if "PRI" in (n, net) else 1.3): bad.append("L%d %s: %.2f to %s via %s" % (l, net, d, n, t))
            for q in holes:
                if g.distance(Point(q).buffer(1.6)) < (1.5 if net == "PRI" else 4): bad.append("L%d %s near hole" % (l, net))
        k = list(cu[l].items())
        for i in range(len(k)):
            for j in range(i): bad += ["L%d %s to %s %.2f" % (l, k[i][0], k[j][0], k[i][1].distance(k[j][1]))] if k[i][1].distance(k[j][1]) < (8 if l in (1, 4) else 2) else []
    want = {"L1-L4 inner": {1, 4}, "middle": {1, 2, 3, 4}, "P2 bus": {1, 2, 3, 4}, "tab 0": {1}, "tab 1": {1, 2}, "tab 2": {2, 3}, "tab 3": {3, 4}, "tab 4": {1, 2, 3, 4}, "pin P1": {1, 2, 3, 4}, "pin P2": {1, 2, 3, 4}, "pin S1": {2}, "pin S2": {1, 4}, "pin S3": {1, 4}, "pin S4": {3}}
    pieces = {(1, "PRI"): 3, (2, "PRI"): 3, (3, "PRI"): 3, (4, "PRI"): 2}      # L1: ring with winding, P1 bus, P2 bus. L2, L3: ring, both buses. L4: ring with P1 bus, winding with P2 bus
    bad += ["L%d %s is in %d pieces" % (l, n, len(getattr(g, "geoms", [g]))) for l in cu for n, g in cu[l].items() if len(getattr(g, "geoms", [g])) != pieces.get((l, n), 1)]
    for l in (1, 4): bad += ["L%d middle %.2f from %s" % (l, MID.distance(p), t) for n, p, t in pads if t in ("pin S1", "pin S4") and MID.distance(p) < 3.2]
    seen = set()
    for n, p, t in pads:
        for l in cu:
            g = cu[l].get(n); hit = g is not None and g.contains(p); near_ = g is not None and g.distance(p) < .45
            if hit != (l in want[t]) or (near_ and not hit): seen.add("%s on L%d: %s" % (t, l, "touches" if near_ else "not joined"))
    bad += sorted(seen)
    # surface distance between the primary side (primary copper on L1/L8, both cores) and the secondary side (its vias and pins)
    ps = U([cu[1]["PRI"], cu[4]["PRI"], box(-32.1, -25.5, 32.1, 25.5)] + [p for n, p, t in pads if n == "PRI"]); ss = U([MID] + [p for n, p, t in pads if n != "PRI"]); print("primary to secondary along the surface: %.2f mm" % ps.distance(ss))
    print("\n".join(["FAULT " + b for b in dict.fromkeys(bad)]) or "geometry check: pass")
    q = lambda g: [[list(map(list, r.coords)) for r in [p.exterior, *p.interiors]] for p in getattr(g, "geoms", [g])]
    json.dump(dict(cu={l: {n: q(g) for n, g in v.items()} for l, v in cu.items()}, vias=vias, pins=pins, out=OUT, slots=[list(s.bounds) for s in slots], holes=holes), open("geom.json", "w"))
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.patches import PathPatch; from matplotlib.path import Path
    f, ax = plt.subplots(1, 4, figsize=(20, 12)); col = {"PRI": "#c0392b", "SEC": "#1f6fb2"}
    for l, a in zip(cu, ax.flat):
        for net, g in cu[l].items():
            for p in getattr(g, "geoms", [g]): a.add_patch(PathPatch(Path.make_compound_path(*[Path(list(r.coords)) for r in [p.exterior, *p.interiors]]), fc=col[net], ec="k", lw=.4, alpha=.8))
        for s in slots: x0, y0, x1, y1 = s.bounds; a.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#999", ec="k"))
        for n, x, y, d, p, t in vias: a.add_patch(plt.Circle((x, y), .4, fc=col[n], ec="k", lw=.5))
        for s, i, n, x, y in pins: a.add_patch(plt.Circle((x, y), .95, fc=col[n], ec="k", lw=.5))
        a.add_patch(plt.Rectangle(OUT[:2], OUT[2] - OUT[0], OUT[3] - OUT[1], fill=False)); a.set_aspect("equal"); a.set_xlim(-38, 38); a.set_ylim(-103, 80); a.set_title("L%d" % l)
    plt.tight_layout(); plt.savefig("/tmp/geom_three4.png", dpi=75)

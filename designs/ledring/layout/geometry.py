"""geometry.py <out.json>: every coordinate of the ledring board, from a few radii and angles. Plain python + shapely.
Origin: board centre, y down, mm. Angle a is measured from the cutout (+y) towards +x, so P(r, a) = (r sin a, r cos a).
Copper idea (top layer): the 5 V pour fills everything that is left over; all LED anodes sit in it. Each LED's cathode has its
own patch, then its resistor, then a group return ring. Rings, from inside: group 3 (r 25-29), group 2 (r 42-46), group 1
(r 47-50), group 3 (r 61-64). A resistor may bridge one ring, so the rings need no crossings. The three MOSFETs stand where the
rings begin, right of the connector; 5 V enters left of it. Bottom layer: ground."""
import sys, json, math
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
P = lambda r, a: (r * math.sin(math.radians(a)), r * math.cos(math.radians(a)))
def at(r, a, t=0):                       # t: sideways, towards growing angle
    x, y = P(r, a); c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); return (x + t * c, y - t * s)
def sector(r0, r1, a0, a1):
    n = max(3, int(abs(a1 - a0) / 1.0)); A = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    return Polygon([P(r1, a) for a in A] + [P(r0, a) for a in reversed(A)])
thick = lambda pts, w: LineString(pts).buffer(w / 2, cap_style=2, join_style=1)
R, CW, CD, EDGE = 65.0, 16.0, 14.0, 0.5
disc = Point(0, 0).buffer(R, 256); cut = box(-CW / 2, R - CD, CW / 2, R + 5); board = disc.difference(cut)
HOLES = {f"H{i + 1}": P(56, a) for i, a in enumerate((45, 135, 225, 315))}

# LEDs: (ring radius, angle, group)
leds = [(18, 60 * i, g) for i, g in enumerate((1, 2, 3, 1, 2, 3))]
leds[1], leds[2], leds[4], leds[5] = (18, 60, 3), (18, 120, 2), (18, 240, 3), (18, 300, 2)
leds += [(36, 15 + 30 * i, (1, 2, 3)[i % 3]) for i in range(12)]
for i in range(18):
    a = 20 + 320 / 17 * i
    if i == 6: a = 128.7                 # 132.9 falls on the hole at 135 degrees
    if i == 11: a = 231.3                # 227.1 falls on the hole at 225 degrees
    leds.append((57, a, (1, 2, 3)[i % 3]))
place, zones, vias, texts, n = {}, [], [], [], {1: 0, 2: 0, 3: 0}
info = []
for r, a, g in leds:
    n[g] += 1; k = 100 * g + n[g]; net = f"K{k}"
    out = {18: g == 3, 36: g != 3, 57: g == 3}[r]; s = 1 if out else -1       # side the cathode faces
    place[f"D{k}"] = (*P(r, a), 90 + a if out else a - 90)
    # resistor centre and patch far edge
    rr = {(18, 1): 10.2, (18, 2): 10.2, (18, 3): 24.2, (36, 1): 46.2, (36, 2): 42.2, (36, 3): 29.8, (57, 1): 51.0, (57, 2): 47.1, (57, 3): 60.9}[r, g]
    if r == 36 and a == 15: rr = 42.2
    far = {(18, 1): 11.4, (18, 2): 11.4, (18, 3): 23.4, (57, 1): 51.7, (57, 2): 51.7, (57, 3): 60.6}.get((r, g), 41.6 if out else 30.4)
    place[f"R{k}"] = (*P(rr, a), a - 90 if out else a + 90)
    near = r + 0.22 * s
    h = {18: 0, 36: 5.0, 57: 6.0}[r]; h0 = h1 = h
    if r == 36 and a == 15: h1 = 3.5
    if r == 36 and a == 45: h0 = 3.5
    if r == 57 and a == 20: h0 = 2.2
    if r == 57 and abs(a - 340) < .01: h1 = 3.0
    lo, hi = min(near, far), max(near, far)
    if r == 18: w = 15 if s < 0 else 13; patch = sector(lo, hi, a - w, a + w)
    else: patch = Polygon([at(lo, a, -h0), at(lo, a, h1), at(hi, a, h1), at(hi, a, -h0)])
    pad = rr - 0.825 * s                                                       # the resistor's LED-side pad
    notch = Polygon([at(near + 1.5 * s, a, -.6), at(near + 1.5 * s, a, .6), at(pad + 0.38 * s, a, .6), at(pad + 0.38 * s, a, -.6)])
    zones.append(dict(net=net, layer="F.Cu", pri=20, poly=patch.union(notch)))
    zones.append(dict(net=net, layer="B.Cu", pri=20, poly=patch, island=1))
    for f in (0.28, 0.74):
        rv = near + (far - near) * f
        for t in ((-3.4, 3.4) if r == 18 and s > 0 else (-2.6, 2.6) if r == 18 else (-4.4, -2.6, 2.6, 4.4) if r == 36 else (-5.2, -3.0, 3.0, 5.2)):
            q = Point(at(rv, a, t))
            if patch.buffer(-0.45).contains(q) and all(q.distance(Point(H)) > 4.0 for H in HOLES.values()): vias.append((net, q.x, q.y))
    texts.append(("+", *at(r - 0.9 * s, a, 2.3), 1.0)); texts.append(("-", *at(r + 0.9 * s, a, 2.3), 1.0)); texts.append((f"D{k}", *(at(r - 0.2 * s, a, -3.6) if k not in (107, 310) else (21.8, 57.4) if k == 107 else (-49.6, -32.0)), 1.0))
    info.append((k, r, round(a, 1), g))

# fixed and support parts
place.update({"J1": (0, 47.81, 0), "F1": (-9.6, 40.2, 180), "D1": (-18.2, 41.0, 180), "C1": (-13.6, 45.3, 180), "C2": (-13.6, 48.0, 180),
              "R1": (7.75, 43.0, 0), "R2": (7.75, 45.0, 0), "SW1": (13.0, 54.5, 90)})
QA = {1: (43.0, 22.5), 2: (43.0, 30.0), 3: (40.5, 36.0)}
for g, (r, a) in QA.items(): place[f"Q{g}"] = (*P(r, a), 90 + a)
COL = {1: 10.2, 2: 12.7, 3: 15.2}
for g, x in COL.items(): place[f"R{2 + g}"] = (x, 47.9, 90); place[f"R{5 + g}"] = (x, 44.9, 90)

RTN = {g: f"LED_RTN{g}" for g in (1, 2, 3)}; Z = lambda net, pri, *polys, layer="F.Cu": zones.append(dict(net=net, layer=layer, pri=pri, poly=unary_union(polys)))
zones.append(dict(net="5V", layer="F.Cu", pri=0, poly=board.buffer(-EDGE))); zones.append(dict(net="GND", layer="B.Cu", pri=0, poly=board.buffer(-EDGE)))
Z("VBUS", 15, box(-8.95, 38.9, 3.4, 41.4), box(-3.9, 41, -2.1, 42.75), box(2.1, 41, 3.4, 42.75), box(-2.75, 42, -2.15, 44.4), box(2.15, 42, 2.75, 44.4), box(-8.95, 38.9, -7.4, 41.5))
Z(RTN[1], 10, sector(46.65, 50.4, 12, 307), sector(39.7, 50.4, 13, 27), thick([P(41, 24), P(20, 22), P(10.6, 20), (0, 8.2)], 1.6), box(-1.6, -9.95, 1.6, 9.95))
Z(RTN[2], 11, sector(42.9, 46.45, 27.2, 324), sector(38, 46.45, 27.2, 32.6), thick([P(40, 29.6), P(20, 29.5), P(10.6, 32.5), P(8.6, 40)], 1.5), sector(7.2, 9.95, 32, 126), thick([(8.6, 1.4), (3.2, 1.4)], 2.4))
Z(RTN[2], 11, sector(6.0, 9.95, 286, 314), thick([P(8, 300), (-3.0, 1.75)], 2.4))
Z(RTN[3], 12, sector(25.2, 29.4, 33, 349), thick([P(26, 34.6), P(40, 35.6)], 2.2))
Z(RTN[3], 12, sector(61.3, 64.45, 46, 341.5))

T = []                                    # tracks: net, layer, width, points
def tr(net, w, pts, layer="F.Cu"): T.append(dict(net=net, w=w, layer=layer, pts=pts))
arc = lambda r, a0, a1: [P(r, a0 + (a1 - a0) * i / 8) for i in range(9)]
for sx in (-1, 1): tr("GND", 0.5, [(3.25 * sx, 43.77), (4.32 * sx, 44.4)])
# CC pins: up to a via, along the bottom to the two pulldowns
tr("CC1", 0.25, [(-1.25, 43.77), (-1.25, 42.25)]); tr("CC1", 0.25, [(-1.25, 42.25), (-0.6, 41.6), (5.2, 41.6), (6.0, 42.4), (6.0, 43.0)], "B.Cu"); tr("CC1", 0.25, [(6.0, 43.0), (6.93, 43.0)])
tr("CC2", 0.25, [(1.75, 43.77), (1.75, 42.9), (1.45, 42.6), (1.45, 42.25)]); tr("CC2", 0.25, [(1.45, 42.25), (4.9, 42.25), (5.3, 42.65), (5.3, 44.3), (6.0, 45.0)], "B.Cu"); tr("CC2", 0.25, [(6.0, 45.0), (6.93, 45.0)])
vias += [("CC1", -1.25, 42.25), ("CC1", 6.0, 43.0), ("CC2", 1.45, 42.25), ("CC2", 6.0, 45.0)]
tr("GND", 0.4, [(8.58, 43.0), (8.58, 45.0)]); vias += [("GND", 8.58, 44.0), ("GND", 8.75, 41.9)]; tr("GND", 0.4, [(8.58, 43.0), (8.75, 41.9)])
# gates
for g, x in COL.items():
    px = 13.0 + 1.27 * (g - 2)
    tr(f"SW{g}", 0.3, [(px, 50.69), (px, 49.9), (x, 49.2 + 0.0 * g), (x, 48.72)])
    tr(f"GATE{g}", 0.3, [(x, 47.08), (x, 45.72)]); vx = x + 0.9
    vias.append((f"GATE{g}", vx, 46.4)); tr(f"GATE{g}", 0.3, [(x, 46.4), (vx, 46.4)])
    tr("GND", 0.4, [(x, 44.08), (x, 42.9 if g < 3 else 42.6)]); vias.append(("GND", x, 42.9 if g < 3 else 42.6))
    r, a = QA[g]; ra = {1: 46.1, 2: 47.2, 3: 48.4}[g]; a0 = {1: 14.6, 2: 17.5, 3: 20.2}[g]; rv = r + 2.2
    ge = a - math.degrees(0.95 / rv)
    tr(f"GATE{g}", 0.3, [(vx, 46.4)] + arc(ra, a0, ge - (0.0 if g == 1 else 0)) + [at(rv, a, -0.95)], "B.Cu")
    tr(f"GATE{g}", 0.3, [at(r + 0.9375, a, -0.95), at(rv, a, -0.95)]); vias.append((f"GATE{g}", *at(rv, a, -0.95)))
    for t in (0.55, 1.45): tr("GND", 0.5, [at(r + 0.9375, a, 0.95), at(rv, a, t)]); vias.append(("GND", *at(rv, a, t)))
# group 3: inner ring to outer ring under the board; group 2: one hop under group 1's centre strip
tr(RTN[3], 1.5, [P(27.5, 56), P(37.5, 56.3), P(50, 51), P(62.8, 50)], "B.Cu")
for q in ((27.5, 56), (62.8, 50)):
    for t in (-0.45, 0.45): vias.append((RTN[3], *at(*q, t)))
tr(RTN[2], 1.5, [(-3.2, 1.6), (3.6, 1.4)], "B.Cu")
for x in (-3.2, 3.6):
    for dy in (-0.35, 0.35): vias.append((RTN[2], x, 1.5 + dy))
# ground pads of the clamp and the two capacitors
for (x, y), vv in (((-19.6, 41.0), ((-20.9, 40.6), (-20.9, 41.4))), ((-14.55, 45.3), ((-15.9, 44.9), (-15.9, 45.7))), ((-14.4, 48.0), ((-15.6, 47.7), (-15.6, 48.4)))):
    for v in vv: tr("GND", 0.5, [(x, y), v]); vias.append(("GND", *v))

texts += [("5V", -8.2, 45.2, 1.1), ("USB-C", -8.2, 47.0, 1.1), ("1", 11.1, 60.2, 1.1), ("2", 13.0, 60.2, 1.1), ("3", 14.9, 60.2, 1.1), ("ON", 17.2, 50.9, 1.0),
          ("BRIGHTNESS", 0, -26.6, 1.2), ("1 ON = 1/3   2 ON = 2/3   3 ON = FULL", 0, -24.4, 1.0), ("LEDRING  REV A  5V 0.8A", 0, 22.6, 1.2)]
refs = {"J1": (0, 47.6), "R1": (7.75, 41.2), "R2": (6.9, 46.5), "Q3": at(40.5, 36, -3.4), "Q2": at(43.4, 30, -3.1), "Q1": at(43.4, 22.5, -3.0), "SW1": (13.0, 54.5)}
for g, x in COL.items(): refs[f"R{2 + g}"] = (x - 1.25, 47.9, 90); refs[f"R{5 + g}"] = (x - 1.25, 44.9, 90)
refs["R6"] = (9.0, 46.45)
def ring(p): return [[round(x, 4), round(y, 4)] for x, y in p.simplify(0.003).exterior.coords[:-1]]
Zo = []
for z in zones:
    ps = z["poly"]; ps = list(ps.geoms) if ps.geom_type == "MultiPolygon" else [ps]
    for p in ps: assert not p.interiors, z["net"]; Zo.append(dict(net=z["net"], layer=z["layer"], pri=z["pri"], island=z.get("island", 0), pts=ring(p)))
json.dump(dict(place=place, zones=Zo, vias=vias, tracks=T, texts=texts, refs=refs, holes=HOLES, R=R, CW=CW, CD=CD, leds=info), open(sys.argv[1], "w"))
for g in (1, 2, 3):
    q = [P(r, a) for k, r, a, gg in info if gg == g]; print("group", g, len(q), "LEDs, centre of light (%.1f, %.1f) mm" % (sum(x for x, y in q) / 12, sum(y for x, y in q) / 12), "rings", [sum(1 for i in info if i[3] == g and i[1] == r) for r in (18, 36, 57)])


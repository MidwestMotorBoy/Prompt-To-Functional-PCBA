"""geometry.py <out.json>: every coordinate of the rgbtile board. Plain python + shapely. Origin: board centre, y down, mm.
Angle a is measured from the bottom (+y) towards +x, so P(r, a) = (r sin a, r cos a). The Wi-Fi module sits at a = 180 (top), midway between two
sockets and on a side with no hole. Logan's angles are these plus 30 degrees: sockets at 30, 90 ... here are 0, 60 ... there.
Top copper, from the rim: 15 V ring (r 62.5 to 74.4) over the sockets, the DATA ring (r 62.1), then 5V_LED fills the rest. Bottom copper: ground.
Power block: left of the module, drawn in its own frame turned by 45 degrees (T)."""
import sys, json, math
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
P = lambda r, a: (r * math.sin(math.radians(a)), r * math.cos(math.radians(a)))
def rot(p, th, o=(0, 0)):                 # a footprint's local point on the board, KiCad angle th
    c, s = math.cos(math.radians(th)), math.sin(math.radians(th)); return (o[0] + p[0] * c + p[1] * s, o[1] - p[0] * s + p[1] * c)
def sector(r0, r1, a0, a1):
    n = max(3, int(abs(a1 - a0))); A = [a0 + (a1 - a0) * i / n for i in range(n + 1)]; return Polygon([P(r1, a) for a in A] + [P(r0, a) for a in reversed(A)])
place, zones, vias, texts, T_, refs = {}, [], [], [], [], {}
def Z(net, pri, *polys, layer="F.Cu"): zones.append(dict(net=net, layer=layer, pri=pri, poly=unary_union(polys)))
def tr(net, w, *pts, layer="F.Cu"): T_.append(dict(net=net, w=w, layer=layer, pts=list(pts)))
def via(net, *pts, d=0.6):
    for p in pts: vias.append((net, p[0], p[1], d))
R, EDGE = 75.0, 0.6
HOLES = {f"H{i + 1}": P(71, a) for i, a in enumerate((0, 120, 240))}

# ---- LEDs: ring in chain order (ref base, radius, angles, KiCad angle minus a)
OUT = [167, 150, 130, 110, 90, 70, 50, 30, 10, -10, -30, -50, -70, -90, -110, -130, -150, -167]
MID, INN = list(range(-165, 166, 30)), [150, 90, 30, -30, -90, -150]
led = {}
for base, r, A, d in ((100, 57, OUT, 180), (200, 36, MID, 0), (300, 18, INN, 180)):
    for i, a in enumerate(A): led[base + i + 1] = (P(r, a), a + d)
L = lambda k, x, y: rot((x, y), led[k][1], led[k][0])
for n, (k, (o, th)) in enumerate(led.items(), 1):
    place[f"D{k}"] = (*o, th); place[f"C{k}"] = (*L(k, 2.3, 3.75), th + 180)      # capacitor: 5 V end beside the LED's supply pad
    x1 = 2.0
    Z("GND", 20, Polygon([L(k, x, y) for x, y in ((-3.4, -4.4), (x1, -4.4), (x1, -2.8), (1.1, -2.8), (1.1, -1.0), (-3.4, -1.0))]))
    via("GND", *[L(k, x, y) for x, y in ((-2.9, -3.9), (-1.7, -3.9), (-.5, -3.9), (.7, -3.9), (-2.9, -2.85), (-1.7, -2.85), (-.5, -2.85), (-.8, -1.6), (.5, -1.6))])
    v = L(k, .3, 3.75); via("GND", v); tr("GND", .5, L(k, 1.5, 3.75), v)
    q = L(k, -1.7, 3.9) if n != 17 else L(k, -.2, 4.0); texts.append((str(n), *q, 1.0))
def link(net, k, m, *mid):                # data hop: out of LED k, into LED m
    pts = [L(k, 2.45, -1.6), L(k, 4.1, -1.6), *mid, L(m, -4.1, 1.6), L(m, -2.45, 1.6)]; tr(net, .25, *pts)
for A, n in ((100, 18), (200, 12), (300, 6)):
    for i in range(1, n): link(f"DO{A + i}", A + i, A + i + 1)
# ring changes: 118 -> 201 under the 3.3 V parts, 212 -> 301 across the free ring
a0, b0 = (-9.75, -58.3), (-9.75, -41.4); tr("DO118", .25, L(118, 2.45, -1.6), a0); via("DO118", a0, b0, d=.5); tr("DO118", .25, a0, b0, layer="B.Cu"); tr("DO118", .25, b0, (-7.9, -39.55), L(201, -2.45, 1.6))
tr("DO212", .25, L(212, 2.45, -1.6), L(212, 4.1, -1.6), (4.0, -30.5), (4.0, -18.0), L(301, -2.45, 1.6))

# ---- sockets underneath, rim copper
for i in range(6):
    a = 30 + 60 * i; th = a + 270; o = P(66, a); place[f"J{i + 1}"] = (*o, th, "B")
    S = lambda t, r: (r * math.sin(math.radians(a)) + t * math.cos(math.radians(a)), r * math.cos(math.radians(a)) - t * math.sin(math.radians(a)))
    for s in (-1, 1):
        Z("15V", 20, Polygon([S(s * 4.1, 62.9), S(s * 8.4, 62.9), S(s * 8.4, 69.0), S(s * 4.1, 69.0)]), layer="B.Cu")
        via("15V", *[S(s * t, r) for t in (6.75, 7.85) for r in (63.5, 64.7, 65.9, 67.1, 68.3)], *[S(s * 5.1, r) for r in (67.1, 68.3)])
    via("DATA", S(0, 62.15)); tr("DATA", .3, S(0, 64.3), S(0, 62.15), layer="B.Cu")
    for t, h in ((-7.6, "15V"), (0, "LINK"), (7.6, "15V")): texts.append((h, *S(t, 70.2 if h == "15V" else 71.3), 1.0, a if abs(a - 180) > 90 else a - 180, 1))
Z("15V", 5, sector(62.55, 74.4, -157.5, 157.5))
arc = lambda r, a0, a1, n=120: [P(r, a0 + (a1 - a0) * i / n) for i in range(n + 1)]
tr("DATA", .25, *arc(62.15, -150, 160))
zones.append(dict(net="5V_LED", layer="F.Cu", pri=0, poly=Point(0, 0).buffer(61.75, 128))); zones.append(dict(net="GND", layer="B.Cu", pri=0, poly=Point(0, 0).buffer(R - EDGE, 128)))

# ---- power block, frame T: X towards the module, Y towards the centre
O, S2 = P(47, 225), math.sqrt(.5)
T = lambda x, y: (O[0] + S2 * (x + y), O[1] + S2 * (y - x)); TB = lambda x0, y0, x1, y1: Polygon([T(x0, y0), T(x1, y0), T(x1, y1), T(x0, y1)])
def pt(ref, x, y, th=0): place[ref] = (*T(x, y), th + 45)
place["F1"] = (*P(57, 240), 330)
for t in (-.9, 0, .9):
    q = lambda r: (P(r, 240)[0] + t * math.cos(math.radians(240)), P(r, 240)[1] - t * math.sin(math.radians(240))); via("15V", q(60.6), q(64.0))
Z("15V", 21, sector(57.7, 61.5, 238.2, 241.8)); Z("15V", 21, sector(59.9, 65, 238.2, 241.8), layer="B.Cu")
Z("15V_TILE", 21, sector(52, 56.3, 238.4, 241.6), TB(-13.5, -5.4, -11, 5.5), TB(-13.5, 2.0, -.4, 5.5), TB(-1.8, .7, -.4, 3))
pt("U1", 0, 0); pt("C2", 0, 2.45); pt("C1", 0, 4.45); pt("R2", -3.6, -.8, 90); pt("R1", -3.6, 2.25, 90)       # R2: ground end up; R1: supply end down
tr("START", .25, T(-1.14, 0), T(-3.6, 0)); tr("START", .25, T(-3.6, -.02), T(-3.6, 1.47)); via("GND", T(-3.6, -2.7)); tr("GND", .4, T(-3.6, -1.57), T(-3.6, -2.7))
Z("GND", 22, TB(.4, .68, 2.0, 5.5), TB(.4, 2.6, 4.2, 5.5)); via("GND", *[T(x, y) for x in (2.8, 3.7) for y in (3.1, 4.0, 4.9)])
pt("L1", 5.4, 0); Z("SW", 23, TB(.7, -.32, 2.4, .32), TB(2.2, -3.5, 4.2, 1.2)); pt("C3", 1.93, -3.1); tr("BOOT", .3, T(1.14, -.95), T(1.14, -3.1))
tr("5V", .25, T(-1.14, -.95), T(-1.14, -4.3), T(5.2, -4.3), T(6.9, -2.6))
Z("5V", 21, TB(6.5, -2.8, 18.0, 1.95), TB(11.9, 1.5, 13.0, 3.1)); pt("C4", 9.4, -3.1, 90); pt("C5", 11.4, -3.1, 90); pt("TP1", 14.4, -.8)
for x in (9.4, 11.4): via("GND", T(x - .45, -5.4), T(x + .45, -5.4)); tr("GND", .6, T(x, -4.05), T(x, -5.4))
pt("U2", 11.5, 3.9, -90); via("GND", T(11.5, 3.86), d=.5); tr("GND", .4, T(11.5, 2.76), T(11.5, 3.86))
pt("R3", 11.5, 7.5, -90); tr("ILIM", .25, T(11.5, 5.04), T(11.5, 6.7)); via("GND", T(11.5, 9.4)); tr("GND", .4, T(11.5, 8.3), T(11.5, 9.4))
pt("C8", 15.0, 5.3); via("GND", T(17.3, 4.9), T(17.3, 5.7)); tr("GND", .6, T(15.95, 5.3), T(17.3, 5.3))
Z("5V_LED", 24, TB(12.05, 4.45, 14.4, 6.1))
e0 = T(8.9, 3.6); via("LED_EN", e0); tr("LED_EN", .25, T(10.55, 2.76), T(9.74, 2.76), e0)
pt("D2", 18.6, 0, 180)

# LEDs 16 to 18 sit behind the 15 V feed: their 5 V passes under it
Z("5V_LED", 22, TB(-9.6, .1, -6.4, 7.4), layer="B.Cu"); via("5V_LED", *[T(x, y) for x in (-9, -8, -7) for y in (.7, 6.8)])

# ---- Wi-Fi module and what stands around it, board axes
U4 = (0, -55.2); place["U4"] = (*U4, 0); M = lambda x, y: (U4[0] + x, U4[1] + y)
via("GND", *[M(x, y) for x in (-.825, .825) for y in (1.725, 3.375)], M(-4, 0), M(4, 0), M(-4, 4), M(4, 4), M(-2, 7.6), M(2, 7.6), M(-4.6, 7.2), M(4.6, 7.2))
Z("GND", 22, Polygon([M(-7.6, -4.9), M(7.6, -4.9), M(7.6, 9.95), M(-7.6, 9.95)]))
ypin = lambda n: U4[1] - 3.4 + .85 * (n - 1) if n < 16 else U4[1] + 8.5 - .85 * (n - 31); xb = lambda n: -5.95 + .85 * (n - 16); yb = U4[1] + 9.55
# 3.3 V: regulator left of the module, a strip up its left side
place["U3"] = (-14.6, -45.9, 0); via("GND", (-14.6, -45.9)); tr("GND", .4, (-15.74, -45.9), (-14.6, -45.9))
place["C11"] = (-18.3, -44.15, -90); K = T(20.25, 0); tr("5V_OR", .8, K, (-18.3, -44.95)); tr("5V_OR", .5, (-18.3, -44.95), (-16.85, -46.75), (-15.74, -46.85)); tr("5V_OR", .3, (-16.85, -46.75), (-16.85, -44.95), (-15.74, -44.95))
via("GND", (-19.6, -43.35)); tr("GND", .5, (-18.3, -43.35), (-19.6, -43.35))
place["D3"] = (-13.4, -42.3, 0); tr("5V_OR", .5, (-15.05, -42.3), (-16.2, -42.3), (-16.85, -42.95), (-16.85, -44.95)); tr("USB_5V", .5, (-11.75, -42.3), (-6.0, -42.3), (-3.81, -39.9))
yv = -46.85
Z("3V3", 25, box(-14.0, -47.8, -8.0, -46.8), box(-14.0, -47.8, -12.85, -46.5), box(-10.6, -51.2, -8.0, -45.6), box(-8.95, ypin(3) - .25, -8.0, -43.7), box(-8.95, ypin(3) - .25, -6.65, ypin(3) + .2))
place["C12"] = (-10.8, -46.1, 180); via("GND", (-12.0, -44.7)); tr("GND", .5, (-12.0, -46.1), (-12.0, -44.7))
place["C6"] = (-11.3, -48.6, 180); via("GND", (-13.5, -48.6)); tr("GND", .5, (-12.25, -48.6), (-13.5, -48.6)); place["C7"] = (-10.7, -50.4, 180); via("GND", (-12.6, -50.4)); tr("GND", .5, (-11.5, -50.4), (-12.6, -50.4))
place["R4"] = (-7.6, -43.8, 0); tr("LED_EN", .25, (xb(16), yb), (xb(16), -43.8)); via("LED_EN", (-5.5, -43.6), d=.5); tr("LED_EN", .25, (-6.8, -43.8), (-5.95, -43.8), (-5.5, -43.6))
tr("LED_EN", .25, (-5.5, -43.6), (-7.0, -42.1), (-7.0, -40.3), (-22.3, -40.3), e0, layer="B.Cu")
# button and EN on the right; 3.3 V crosses below the module on the bottom
yx = -49.6; via("3V3", (-8.5, yx - .5), (-8.5, yx + .5)); via("3V3", (12.4, yx)); tr("3V3", .5, (-8.5, yx), (12.4, yx), layer="B.Cu")
place["R5"] = (10.4, -49.3, 180); place["C13"] = (10.4, -50.9, 0); tr("3V3", .4, (11.2, -49.3), (12.4, yx))
tr("EN", .25, (7.0, ypin(45)), (8.4, ypin(45)), (8.4, -52.4), (9.6, -51.2), (9.6, -49.3)); tr("GND", .4, (11.2, -50.9), L(101, .3, 3.75))
place["R8"] = (10.4, -47.7, 180); tr("3V3", .4, (11.2, -47.7), (12.4, yx)); q0, q1 = (-5.75, ypin(4)), (8.3, -50.5)
via("BUTTON", q0, q1, d=.5); tr("BUTTON", .25, (-7, ypin(4)), q0); tr("BUTTON", .25, q0, (7.6, ypin(4)), (8.3, ypin(4) + .7), q1, layer="B.Cu"); tr("BUTTON", .25, q1, (8.3, -47.7), (9.6, -47.7), (9.6, -46.2), (11.4, -44.9))
place["SW1"] = (13.6, -44.9, 0); via("GND", (15.83, -46.7)); tr("GND", .5, (15.83, -44.9), (15.83, -46.7))
# data for the LEDs and the shared wire
tr("LED_DATA_3V3", .25, (xb(20), yb), (xb(20), -43.7)); via("LED_DATA_3V3", (xb(20), -43.7), (5.5, -43.7), d=.5); tr("LED_DATA_3V3", .25, (xb(20), -43.7), (5.5, -43.7), layer="B.Cu"); tr("LED_DATA_3V3", .25, (5.5, -43.7), (6.6, -43.4), (7.6, -43.4), (8.9, -42.1), (8.9, -41.3), (10.46, -41.3))
place["R9"] = (6.6, -42.6, -90); via("GND", (6.6, -40.5)); tr("GND", .4, (6.6, -41.8), (6.6, -40.5))
place["U5"] = (11.6, -41.3, 0); via("GND", (11.6, -41.3), d=.5); tr("GND", .3, (10.46, -42.25), (11.6, -42.25), (11.6, -40.35), (10.46, -40.35)); place["C9"] = (15.4, -42.2, 0); via("GND", (17.0, -43.0)); tr("GND", .4, (16.2, -42.2), (17.0, -43.0))
place["R10"] = (15.4, -40.35, 0); tr("LED_DATA_5V", .25, (12.74, -40.35), (14.6, -40.35)); tr("LED_DATA", .25, (16.2, -40.35), (18.2, -42.35), (18.2, -47.0)); place["TP5"] = (18.2, -44.6, 0)
via("LED_DATA", (18.2, -47.0), (10.9, -53.5), d=.5); tr("LED_DATA", .25, (18.2, -47.0), (14.9, -50.3), (13.6, -52.8), (10.9, -53.5), layer="B.Cu"); tr("LED_DATA", .25, (10.9, -53.5), L(101, -2.45, 1.6))
via("MCU_DATA", (xb(21), -44.6), (20.0, -45.4), d=.5); tr("MCU_DATA", .25, (xb(21), yb), (xb(21), -44.6)); tr("MCU_DATA", .25, (xb(21), -44.6), (18.9, -44.6), (20.0, -45.4), layer="B.Cu"); tr("MCU_DATA", .25, (20.0, -45.4), (21.2, -45.6), (21.85, -43.9))
place["R12"] = (21.2, -46.6, -90); place["D4"] = (22.9, -43.9, 0); via("GND", (25.2, -43.9)); tr("GND", .4, (23.95, -43.9), (25.2, -43.9)); via("DATA", P(62.15, 160), (21.2, -48.6)); tr("DATA", .25, P(62.15, 160), (21.2, -57.0), (21.2, -48.6), layer="B.Cu"); tr("DATA", .25, (21.2, -48.6), (21.2, -47.4))
# USB holes for the first firmware
place["J7"] = (-3.81, -39.6, 90); place["R7"] = (-.1, -43.1, 90); place["R6"] = (1.5, -43.1, 90)
tr("MCU_D-", .25, (xb(23), yb), (xb(23), -44.2)); tr("MCU_D+", .25, (xb(24), yb), (xb(24), -45.1), (1.5, -44.1)); tr("USB_D-", .25, (-.1, -42.3), (-1.27, -41.1), (-1.27, -39.6)); tr("USB_D+", .25, (1.5, -42.3), (1.27, -39.6))
# loose parts
place["C10"] = (*P(46, 135), 45); q = rot((2.4, 0), 45, P(46, 135)); via("GND", q); tr("GND", .5, rot((.95, 0), 45, P(46, 135)), q)
place["TP2"] = (*P(46, 100), 0); place["TP3"] = (14.4, -48.7, 0); tr("3V3", .4, (12.4, yx), (14.4, -48.7)); place["TP4"] = (*P(46, 80), 0); q = P(48.5, 80); via("GND", q); tr("GND", .6, P(46, 80), q)
texts += [("PARK BOARD", 0, -5.0, 1.5), ("RGBTILE REV A", 0, -2.2, 1.2), ("36 RGBW  15V IN", 0, .2, 1.0), ("NAME", 0, 3.2, 1.0), ("____________", 0, 5.2, 1.2),
  ("USB SETUP", 0, -37.4, .9), ("BUTTON", 13.9, -47.05, .8), ("5V", *T(16.0, -1.6), .9), ("LED5V", *P(43.6, 97), .9), ("GND", *P(43.4, 84), .9), ("PARK BOARD - 15 V LINKS", 0, 0, 2.0, 0, 1), ("USE ONLY WITH THE USB-C POWER BOARD", 0, 4, 1.5, 0, 1), ("PINS 15V GND DATA GND 15V", 0, 8, 1.5, 0, 1)]
show = ["U1", "U2", "F1", "L1"]; refs = {"U1": T(-3.0, -2.9), "U2": T(8.2, 6.6), "L1": T(5.4, -5.3), "F1": P(53, 237)}
def ring(p): return [[round(x, 4), round(y, 4)] for x, y in p.simplify(0.003).exterior.coords[:-1]]
Zo = []
for z in zones:
    ps = z["poly"]; ps = list(ps.geoms) if ps.geom_type == "MultiPolygon" else [ps]
    for p in ps: assert not p.interiors, z["net"]; Zo.append(dict(net=z["net"], layer=z["layer"], pri=z["pri"], pts=ring(p)))
C = [P(R, 45 * i) for i in range(9)]
json.dump(dict(place=place, zones=Zo, vias=vias, tracks=T_, texts=texts, refs=refs, show=show, holes=HOLES, outline=[[C[i], C[i + 1], C[i + 2]] for i in (0, 2, 4, 6)]), open(sys.argv[1], "w"))

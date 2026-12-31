"""geometry.py <out.json>: every coordinate of the rgbtile board, 100 mm round. Plain python + shapely. Origin: board centre, y down, mm.
Angle a is measured from the bottom (+y) towards +x, so P(r, a) = (r sin a, r cos a). The Wi-Fi module sits at a = 180 (top), which points at a corner
of the tile without a screw. The tile's sides are at 30, 90, 150 ... here. No part on top lies beyond r = 41, a plastic ledge starts at 43.
Top copper, from the rim: 5V_LED for the outer LEDs, their data hops, the 15 V ring (r 28.3 to 32) that feeds the six side switches between the outer
LEDs, 5V_LED again. Bottom copper: ground. Power block: below the middle, drawn in its own frame turned by 180 degrees (T)."""
import sys, json, math
from shapely.geometry import Polygon, Point, box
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
def gnd(a, *pts, w=.4, d=.5):             # a pad to its ground vias
    for p in pts: via("GND", p, d=d); tr("GND", w, a, p)
R, EDGE = 50.0, 0.6
HOLES = {f"H{i + 1}": P(46.8, a) for i, a in enumerate((0, 120, 240))}

# ---- LEDs in chain order: middle, inner ring (supply side inwards), outer ring (supply side outwards)
STEP = 316 / 11; OUT = [-158 + STEP * i for i in range(12)]; INN = [130, 78, 26, -26, -78, -130]
led = {101: ((0, -3.9), 0)}
for base, r, A, d in ((200, 19.5, INN, 180), (300, 36.8, OUT, 0)):
    for i, a in enumerate(A): led[base + i + 1] = (P(r, a), a + d)
L = lambda k, x, y: rot((x, y), led[k][1], led[k][0])
for n, (k, (o, th)) in enumerate(led.items(), 1):
    place[f"D{k}"] = (*o, th + 180); place[f"C{k}"] = (*L(k, 2.3, 3.75), th + 180)      # capacitor: 5 V end beside the LED's supply pad
    G = ((-3.4, -4.4), (2, -4.4), (2, -2.8), (1.1, -2.8), (1.1, -1.0), (-3.4, -1.0)); V = [(-2.9, -3.9), (-1.7, -3.9), (-.5, -3.9), (.7, -3.9), (-2.9, -2.85), (-1.7, -2.85), (-.5, -2.85), (-.8, -1.6), (.5, -1.6)]
    if k == 301: G = ((-3.3, -2.5), (-1.7, -2.5), (-1.7, -4.4), (2, -4.4), (2, -2.8), (1.1, -2.8), (1.1, -1.0), (-3.3, -1.0)); V = V[2:4] + V[6:]       # beside the module
    Z("GND", 20, Polygon([L(k, *p) for p in G])); via("GND", *[L(k, *p) for p in V])
    v = L(k, .3, 3.75); via("GND", v); tr("GND", .5, L(k, 1.5, 3.75), v)
    texts.append((str(n), *L(k, -1.7, 3.9), 1.0))
D_ = lambda k: L(k, 2.45, -1.6); I_ = lambda k: L(k, -2.45, 1.6)          # data out, data in
for i in range(1, 12):                    # outer hops: round the outside of what stands between two LEDs
    k, m, c = 300 + i, 301 + i, OUT[i - 1] + STEP / 2; tr(f"DO{k}", .25, D_(k), L(k, 3.75, -1.0), L(k, 3.9, 4.3), P(41.85, c - 6), P(41.85, c + 6), L(m, -3.9, 4.3), L(m, -3.9, 1.6), I_(m))
for i in (1, 3, 5): k = 200 + i; tr(f"DO{k}", .25, D_(k), L(k, 4.1, -1.6), L(k + 1, -4.1, 1.6), I_(k + 1))
for i in (2, 4):                          # these two pass under the power block's feeds
    k = 200 + i; a, b = L(k, 4.1, -1.6), L(k + 1, -4.1, 1.6); via(f"DO{k}", a, b, d=.5); tr(f"DO{k}", .25, D_(k), a); tr(f"DO{k}", .25, a, b, layer="B.Cu"); tr(f"DO{k}", .25, b, I_(k + 1))
tr("DO101", .25, D_(101), (10.6, -5.5), (11.6, -6.5), (11.6, -12.8), I_(201))
a, b = (-14.6, -17.2), L(301, -3.9, 2.3); via("DO206", a, b, d=.5); tr("DO206", .25, D_(206), a); tr("DO206", .25, a, (-14.6, -22), (-16.4, -26), (-16.4, -36), (-13.8, -38.6), (b[0] - .6, -38.6), b, layer="B.Cu"); tr("DO206", .25, b, I_(301))

# ---- six side switches, each in the gap between two outer LEDs; frame S: t along the rim, r outwards. Power flows outwards: ring, transistor, wire hole
SIDES = [OUT[i] + STEP / 2 for i in (6, 8, 10, 0, 2, 4)]                    # at 28.7, 86.2, 143.6, -143.6, -86.2, -28.7
for k, a in enumerate(SIDES, 1):
    S = lambda t, r: (r * math.sin(math.radians(a)) + t * math.cos(math.radians(a)), r * math.cos(math.radians(a)) - t * math.sin(math.radians(a)))
    n = lambda x: f"{x}{k}"; ps = lambda *q: Polygon([S(*x) for x in q]); IN = a - 90            # IN: a part's pad 1 inwards, pad 2 outwards
    place[f"Q{k}"] = (*S(-2.9, 34.3), IN); place[f"C4{k}1"] = (*S(.15, 32.3), IN); place[f"R4{k}1"] = (*S(1.9, 32.3), IN); place[f"R4{k}2"] = (*S(3.5, 34.0), IN)
    place[f"C4{k}2"] = (*S(-.3, 35.9), IN); place[f"R4{k}3"] = (*S(1.95, 36.6), a)
    tr(n("GATE"), .3, S(-1.95, 33.36), S(-1.8, 33.2), S(3.5, 33.2)); tr(n("GATE"), .3, S(-.3, 33.2), S(-.3, 35.1)); tr(n("DETECT"), .3, S(3.5, 34.8), S(3.9, 36), S(3.9, 39.2))
    Z("15V", 21, ps((-4.4, 31.5), (-4.4, 34.0), (-2.7, 34.0), (-2.7, 31.5))); Z("15V", 21, ps((-.7, 31), (-.7, 32.1), (2.4, 32.1), (2.4, 31)))
    Z(n("EDGE"), 21, ps((-4.3, 34.6), (-4.3, 37), (-5.1, 37.6), (-5.1, 40.6), (-2.5, 40.6), (-2.5, 37.9), (-1.5, 37.5), (1.6, 37.4), (1.6, 36.0), (-.9, 36.0), (-1.9, 34.6)))
    gnd(S(2.77, 36.6), S(2.4, 37.8))
    fl = a if abs(a) < 90 else a - 180
    for w, t, h in ((1, -3.9, "15V"), (2, 0, "GND"), (3, 3.9, "DET")): place[f"W{k}{w}"] = (*S(t, 39.2), a); texts.append((h, *S(t, 37.2), .9, fl, 1))
    texts.append((f"SIDE {k}", *S(0, 35.4), 1.0, fl, 1))
Z("15V", 5, sector(28.3, 32.0, -148, 148))
ant = box(-10.4, -51, 10.4, -33.4)        # nothing under or in front of the antenna
zones.append(dict(net="5V_LED", layer="F.Cu", pri=0, poly=Point(0, 0).buffer(R - EDGE, 128) - ant)); zones.append(dict(net="GND", layer="B.Cu", pri=0, poly=Point(0, 0).buffer(R - EDGE, 128) - ant))
for a in (-57.5, 114.9):                  # 5 V for the outer LEDs passes under the 15 V ring
    Z("5V_LED", 22, sector(25.6, 44.2, a - 2.6, a + 2.6), layer="B.Cu"); via("5V_LED", *[P(r, a + d) for r, q in ((26.4, 2), (27.4, 2), (43.2, 1.4)) for d in (-q, 0, q)])
place["C10"] = (*P(36.5, -57.5), -57.5 + 90); p1, p2 = P(37.45, -57.5), P(35.55, -57.5)            # pad 1 outwards
via("5V_LED", P(39.0, -57.5)); tr("5V_LED", .6, p1, P(39.0, -57.5)); gnd(p2, P(35.55, -53), w=.5, d=.6)

# ---- power block, frame T: X to the left, Y upwards
O = (1, 8.4); T = lambda x, y: (O[0] - x, O[1] - y); TB = lambda x0, y0, x1, y1: Polygon([T(x0, y0), T(x1, y0), T(x1, y1), T(x0, y1)])
def pt(ref, x, y, th=0): place[ref] = (*T(x, y), th + 180)
place["F1"] = (*P(25.2, 52), 142); Z("15V", 21, sector(25.8, 29.5, 49.9, 54.1))
Z("15V_TILE", 21, Polygon([(1.4, 2.9), (13.3, 2.9), (13.3, 8.6), (20.1, 13.4), (17.3, 16.3), (10.6, 10.8), (10.6, 6.4), (1.4, 6.4)]), TB(-1.8, .7, -.4, 3))
pt("U1", 0, 0); pt("C2", 0, 2.45); pt("C1", 0, 4.45); pt("R2", -3.6, -.8, 90); pt("R1", -3.6, 2.25, 90)
tr("START", .25, T(-1.14, 0), T(-3.6, 0)); tr("START", .25, T(-3.6, -.02), T(-3.6, 1.47)); gnd(T(-3.6, -1.57), T(-3.6, -2.7))
Z("GND", 22, TB(.4, .68, 2.0, 5.5), TB(.4, 2.6, 4.2, 5.5)); via("GND", *[T(x, y) for x in (2.8, 3.7) for y in (3.1, 4.0, 4.9)])
pt("L1", 5.4, 0); Z("SW", 23, TB(.7, -.32, 2.4, .32), TB(2.2, -3.5, 4.2, 1.2)); pt("C3", 1.93, -3.1); tr("BOOT", .3, T(1.14, -.95), T(1.14, -3.1))
tr("5V", .25, T(-1.14, -.95), T(-1.14, -4.3), T(5.2, -4.3), T(6.9, -2.6))
Z("5V", 21, TB(6.5, -2.8, 13.4, 1.95), TB(11.9, 1.5, 13.0, 3.1)); pt("C4", 9.4, -3.1, 90); pt("C5", 11.4, -3.1, 90); pt("TP1", 10.4, 0)
gnd(T(9.4, -4.05), T(9.4, -5.3), w=.6); gnd(T(11.4, -4.05), T(11.4, -5.3), w=.6)
pt("U2", 11.5, 3.9, -90); gnd(T(11.5, 2.76), T(11.5, 3.86))
pt("R3", 11.5, 7.5, -90); tr("ILIM", .25, T(11.5, 5.04), T(11.5, 6.7)); gnd(T(11.5, 8.3), T(11.5, 9.4))
place["C8"] = (-13, .6, 90); tr("GND", .5, (-13, -.35), (-11.9, -1.0), (-10.5, -1.0)); Z("5V_LED", 24, TB(12.05, 4.45, 14.6, 7.3))
e0 = T(8.9, 3.6); via("LED_EN", e0, d=.5); tr("LED_EN", .25, T(10.55, 2.76), T(9.74, 2.76), e0)
v0, v1 = (-12.0, 9.0), (-11.9, -3.0); via("5V", v0, (-12.0, 8.0), v1); tr("5V", .8, v0, (-12.0, 8.0), v1, layer="B.Cu")

# ---- 3.3 V supply, left
place["D2"] = (-14.9, -3.0, 0); place["D3"] = (-14.9, -5.6, 0); tr("5V", .6, v1, (-13.25, -3.0)); tr("5V_OR", .6, (-16.55, -5.6), (-16.55, -3.0))
place["U3"] = (-21.0, -3.6, 180); place["C11"] = (-18.2, -3.6, 90); tr("5V_OR", .5, (-16.55, -3.0), (-18.2, -2.83), (-19.86, -2.65)); tr("5V_OR", .3, (-16.55, -5.6), (-19.2, -5.6), (-19.86, -4.95), (-19.86, -4.55))
tr("GND", .3, (-19.86, -3.6), (-19.0, -3.9), (-18.2, -4.37)); via("GND", (-19.0, -3.95), d=.5)
place["C12"] = (-24.6, -3.6, 90); tr("3V3", .6, (-22.14, -2.65), (-24.6, -2.65)); gnd((-24.6, -4.55), (-24.6, -5.8), w=.5, d=.6); place["TP3"] = (-26.0, -.7, 0); tr("3V3", .4, (-24.6, -2.65), (-26.0, -.7))
via("3V3", (-22.6, -1.5), (-23.5, -1.5)); tr("3V3", .5, (-23.5, -2.65), (-23.5, -1.5)); tr("3V3", .5, (-22.6, -2.65), (-22.6, -1.5))
tr("3V3", .6, (-23.5, -1.5), (-22.6, -1.5), (-22.6, -6.6), (-21.9, -7.3), (-11, -7.3), (-10.2, -8.1), (-10.2, -15.9), layer="B.Cu"); tr("3V3", .4, (-10.2, -8.1), (-9.0, -7.8), layer="B.Cu"); via("3V3", (-10.2, -15.9), (-9.3, -15.9), d=.5); tr("3V3", .5, (-10.2, -15.9), (-9.3, -15.9), layer="B.Cu")

# ---- Wi-Fi module and what stands around it
U4 = (0, -28); place["U4"] = (*U4, 0); M = lambda x, y: (U4[0] + x, U4[1] + y); yp = lambda n: U4[1] + (2 * n - 5.5 if n < 9 else 40.5 - 2 * n); XI = 5.93
Z("GND", 22, box(-6.1, -32.5, 6.1, -17.2)); via("GND", *[M(x, y) for x in (-2, 2) for y in (0, 5, 9)], M(-4.9, 4), M(4.9, 0), d=.5); gnd((7.6, yp(15)), (9.6, yp(15)), w=.5)
Z("3V3", 25, box(-10.6, -20.3, -8.0, -15.4)); place["C7"] = (-10.6, -17.5, 180); place["C6"] = (-10.9, -19.5, 180); gnd((-11.4, -17.5), (-12.4, -17.5)); gnd((-11.85, -19.5), (-11.85, -20.8), w=.5)
place["R5"] = (-11.1, -26.4, 0); place["C13"] = (-11.1, -28.0, 180); tr("EN", .25, (-7.6, yp(3)), (-10.3, yp(3)), (-10.3, -26.4)); tr("EN", .25, (-10.3, yp(3)), (-10.33, -28.0)); gnd((-11.88, -28.0), (-13.0, -28.0))
via("3V3", (-13.1, -26.4), d=.5); tr("3V3", .4, (-11.93, -26.4), (-13.1, -26.4)); tr("3V3", .4, (-13.1, -26.4), (-13.1, -18.5), (-10.5, -15.9), layer="B.Cu")
yx = -20.8; tr("3V3", .5, (-9.3, -15.9), (-9.3, yx), (13.0, yx), (13.0, -23.5), layer="B.Cu")
place["R11"] = (11.0, yp(16), 0); tr("BOOT_LOW", .25, (7.6, yp(16)), (10.2, yp(16))); gnd((11.83, yp(16)), (12.8, yp(16) + .5))
place["R8"] = (11.1, yp(18), 180); via("3V3", (13.0, yp(18)), d=.5); tr("3V3", .4, (11.93, yp(18)), (13.0, yp(18))); tr("BUTTON", .25, (7.6, yp(18)), (10.28, yp(18)), (10.28, -26.2)); place["SW1"] = (12.5, -26.2, 0); gnd((14.73, -26.2), (14.73, -28.0), w=.5)
# below the module: serial holes, LED on/off, data for the LEDs
YJ = -10.6; place["J7"] = (-3.81, YJ, 90); place["R7"] = (-.1, -13.4, 90); place["R6"] = (1.5, -13.4, 90)
tr("MCU_TX", .25, (7.6, yp(22)), (0, yp(22)), (0, -14.6), (-.1, -14.2)); tr("SET_TX", .25, (-.1, -12.6), (-1.27, -11.4), (-1.27, YJ)); tr("SET_RX", .25, (1.5, -12.6), (1.27, YJ))
tr("LED_DATA_3V3", .25, (7.6, yp(21)), (4, yp(21)), (4, -14.6), (5.3, -13.3), (5.3, -12.4), (7.16, -12.4)); tr("LED_DATA_3V3", .25, (4, -14.6), (1.9, -14.6), (1.5, -14.2))
place["R9"] = (5.45, -10.6, -90); tr("LED_DATA_3V3", .25, (5.3, -12.4), (5.45, -11.4)); gnd((5.45, -9.77), (5.45, -8.8))
place["U5"] = (8.3, -12.4, 0); via("GND", (8.3, -12.4), d=.5); tr("GND", .3, (7.16, -13.35), (8.3, -13.35), (8.3, -11.45), (7.16, -11.45)); place["C9"] = (9.0, -9.4, 0); gnd((9.78, -9.4), (9.78, -8.5))
place["R10"] = (8.9, -7.2, 180); tr("LED_DATA_5V", .25, (9.44, -11.45), (10.75, -10.4), (10.75, -7.9), (9.72, -7.2)); place["TP5"] = (6.2, -7.2, 0); q, w = (4.6, -7.2), (-4.3, -2.3); tr("LED_DATA", .25, (8.07, -7.2), q); via("LED_DATA", q, w, d=.5); tr("LED_DATA", .25, q, (3.9, -7.2), (-1, -2.3), w, layer="B.Cu"); tr("LED_DATA", .25, w, I_(101))
place["R12"] = (-6.7, -13.4, 180); place["R4"] = (-6.7, -11.8, 0); tr("MCU_LED_EN", .25, (-7.6, yp(7)), (-XI, yp(7)), (-XI, -13.4)); tr("LED_EN", .25, (-7.55, -13.4), (-5.9, -11.8)); e1 = (-4.7, -12.6); via("LED_EN", e1, d=.5); tr("LED_EN", .25, (-5.9, -11.8), e1)
tr("LED_EN", .25, e1, (-5.7, -11.6), (-5.7, -3.4), (-7.9, -1.2), e0, layer="B.Cu"); tr("3V3", .4, (-9.0, -15.6), (-9.0, -12.6), (-7.55, -11.8))
tr("USB_5V", .5, (-3.81, YJ), (-4.8, -9.6), (-10.2, -9.6), (-13.25, -6.55), (-13.25, -5.6))
# heat cut-off, between the middle LED and the ring
X6, Y6 = -7.8, -5.4; place["U6"] = (X6, Y6, 0); place["C14"] = (X6, -7.8, 0); via("3V3", (-9.6, -7.7), d=.5); tr("3V3", .3, (-9.6, -7.7), (X6 - .8, -7.8)); tr("3V3", .2, (X6 - .8, -7.8), (X6 - .8, Y6 - .5)); tr("3V3", .2, (X6 - .7, Y6 - .5), (X6, Y6 - .5), (X6, Y6), (X6 + .7, Y6))
gnd((X6 + .8, -7.8), (X6 + 1.7, -7.2)); via("GND", (X6 + 1.5, Y6 - .75), (X6 - 1.6, Y6), (X6 + 1.0, Y6 + 1.3), d=.5); tr("GND", .2, (X6 + .7, Y6 - .5), (X6 + 1.5, Y6 - .75)); tr("GND", .2, (X6 - .7, Y6), (X6 - 1.6, Y6)); tr("GND", .2, (X6 + .7, Y6 + .5), (X6 + 1.0, Y6 + 1.3))
via("LED_EN", (X6 - .7, Y6 + 1.6), d=.5); tr("LED_EN", .2, (X6 - .7, Y6 + .5), (X6 - .7, Y6 + 1.6)); tr("LED_EN", .25, (X6 - .7, Y6 + 1.6), (-5.7, Y6 + 1.6), layer="B.Cu")
place["TP2"] = (18.5, -4.6, 0); place["TP4"] = (23.0, -4.6, 0); gnd((23.0, -4.6), (24.6, -4.6), w=.6)
texts += [("RGBTILE REV C", 20.5, -1.6, 1.0), ("5V TX RX GND", 0, -8.7, .7), ("BUTTON", 12.6, -28.2, .7), ("LED5V", 18.5, -6.4, .8), ("GND", 23.0, -6.4, .8), ("15V IN", 21.0, 19.6, .8, 52),
  ("PARK BOARD", 0, -6, 1.8, 0, 1), ("USE ONLY WITH THE USB-C POWER BOARD", 0, 14.5, 1.0, 0, 1), ("SOLDER SIDE WIRES HERE, THEN GLUE THEM", 0, 17, 1.0, 0, 1), ("NAME ____________", 0, 21, 1.3, 0, 1)]
show = ["U1", "U2", "F1", "L1"]; refs = {"U1": T(-3.0, -2.9), "U2": (-8.0, 2.4), "L1": T(5.4, 2.4), "F1": P(25.2, 58)}
def ring(p): return [[round(x, 4), round(y, 4)] for x, y in p.simplify(0.003).exterior.coords[:-1]]
Zo = []
for z in zones:
    ps = z["poly"]; ps = list(ps.geoms) if ps.geom_type == "MultiPolygon" else [ps]
    for p in ps: assert not p.interiors, z["net"]; Zo.append(dict(net=z["net"], layer=z["layer"], pri=z["pri"], pts=ring(p)))
C = [P(R, 45 * i) for i in range(9)]
json.dump(dict(place=place, zones=Zo, vias=vias, tracks=T_, texts=texts, refs=refs, show=show, holes=HOLES, outline=[[C[i], C[i + 1], C[i + 2]] for i in (0, 2, 4, 6)]), open(sys.argv[1], "w"))

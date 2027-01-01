"""geometry.py <out.json>: every coordinate of the rgbtile board for the 4 inch square tile: an 85 mm square with a 40 mm tab on each side, 97.6 mm across.
Plain python + shapely. Origin: board centre, y down, mm. Top copper: LEDs in four rows, a 20 V ring at 31.6 to 33.6 mm (open at the antenna corner), then the four side
switches, then the side contacts on the tabs. The Wi-Fi module sits diagonally in the top left with its antenna towards the corner; that corner has no copper.
5 V and 3.3 V live in the free strip between LED rows 2 and 3, module helpers between rows 1 and 2. Bottom copper: ground with a few crossings."""
import sys, json, math, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbedge"))
from side import side
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
def rot(p, th, o=(0, 0)):                 # a footprint's local point on the board, KiCad angle th
    c, s = math.cos(math.radians(th)), math.sin(math.radians(th)); return (o[0] + p[0] * c + p[1] * s, o[1] - p[0] * s + p[1] * c)
place, zones, vias, texts, T_ = {}, [], [], [], []
def Z(net, pri, *polys, layer="F.Cu"): zones.append(dict(net=net, layer=layer, pri=pri, poly=unary_union(polys)))
def tr(net, w, *pts, layer="F.Cu"): T_.append(dict(net=net, w=w, layer=layer, pts=list(pts)))
def via(net, *pts, d=0.6):
    for p in pts: vias.append((net, p[0], p[1], d))
def gnd(a, *pts, w=.4, d=.5):             # a pad to its ground vias
    for p in pts: via("GND", p, d=d); tr("GND", w, a, p)
B, F = "B.Cu", "F.Cu"
H, TAB, FACE, RI, RO = 42.5, 20.0, 48.8, 31.6, 33.6
HOLES = {f"H{i + 1}": p for i, p in enumerate(((-37, -37), (37, -37), (37, 37), (-37, 37)))}

# ---- LEDs in chain order: rows there and back again. Supply pads of rows 1 and 2 face each other, so do those of rows 3 and 4
led = {101: ((-7.5, -27.5), 0), 102: ((9.2, -27.5), 0), 103: ((27.5, -27.5), 0), 201: ((27.5, -9.2), 180), 202: ((9.2, -9.2), 180), 203: ((-8.5, -8.5), 180), 204: ((-27.5, -7.5), 180),
       301: ((-27.5, 9.2), 0), 302: ((-9.2, 9.2), 0), 303: ((9.2, 9.2), 0), 304: ((27.5, 9.2), 0), 401: ((27.5, 27.5), 180), 402: ((9.2, 27.5), 180), 403: ((-9.2, 27.5), 180), 404: ((-27.5, 27.5), 180)}
L = lambda k, x, y: rot((x, y), led[k][1], led[k][0])
D_ = lambda k: L(k, 2.45, -1.6); I_ = lambda k: L(k, -2.45, 1.6)          # data out, data in
for n, (k, (o, th)) in enumerate(led.items(), 1):
    place[f"D{k}"] = (*o, th + 180); place[f"C{k}"] = (*L(k, 1.75, 3.75), th + 180)             # capacitor: 5 V end beside the LED's supply pad
    e = -3.75 if k // 100 in (1, 4) else -4.4                                              # the outer rows stop short of the 20 V ring
    Z("GND", 20, Polygon([L(k, *p) for p in ((-3.4, e), (2, e), (2, -2.8), (1.1, -2.8), (1.1, -1.0), (-3.4, -1.0))]))
    via("GND", *[L(k, *p) for p in [(-2.9, -2.85), (-1.7, -2.85), (-.5, -2.85), (-.8, -1.6), (.5, -1.6)] + ([] if e > -4 else [(-2.9, -3.9), (-1.7, -3.9), (-.5, -3.9), (.7, -3.9)])])
    v = L(k, -.25, 3.75); via("GND", v); tr("GND", .5, L(k, .95, 3.75), v); texts.append((str(n), *L(k, -2.2, 3.9), 1.0))
for k in (101, 102, 201, 202, 301, 302, 303, 401, 402, 403):
    if k != 202: tr(f"DO{k}", .25, D_(k), L(k, 4.1, -1.6), L(k + 1, -4.1, 1.6), I_(k + 1))
    else: tr("DO202", .25, D_(202), L(202, 4.1, -1.6), L(203, -4.1, 1.6), I_(203))
for a, b in ((103, 201), (304, 401)): p, q = D_(a), I_(b); tr(f"DO{a}", .25, p, (31.12, p[1] + 1.17), (31.12, q[1] - 1.17), q)
a, b = (-11.95, -6.2), (-23.6, -9.1); via("DO203", a, b, d=.5); tr("DO203", .25, D_(203), a); tr("DO203", .25, a, (-11.95, -.4), (-23.6, -.4), b, layer=B); tr("DO203", .25, b, I_(204))
a, b = (-31.1, .7), (-31.1, 5.5); via("DO204", a, b, d=.5); p, q = D_(204), I_(301); tr("DO204", .25, p, (-31.1, p[1] + 1.15), a); tr("DO204", .25, a, b, layer=B); tr("DO204", .25, b, (-31.1, q[1] - 1.15), q)

# ---- four sides, clockwise from the top. Frame S: t along the edge, to the right seen from outside; r outwards. Pins on the +t half, blocks on the -t half
for k, a in enumerate((180, 90, 0, -90), 1):
    S = lambda t, r: (r * round(math.sin(math.radians(a)), 9) + t * round(math.cos(math.radians(a)), 9), r * round(math.cos(math.radians(a)), 9) - t * round(math.sin(math.radians(a)), 9))
    side(k, a, S, globals())
vias[:] = [v for v in vias if math.dist(v[1:3], (-36, -15.2)) > .1]          # side 4: no bottom ground there, the 20 V strip runs past
out = unary_union([box(-H, -H, H, H), box(-TAB, -FACE, TAB, FACE), box(-FACE, -TAB, FACE, TAB)])
U4, TH = (-21.85, -21.85), 45; M = lambda x, y: rot((x, y), TH, U4)
ant = Polygon([M(-15, -5.4), M(15, -5.4), M(15, -40), M(-15, -40)]).union(Polygon([(-60, -60), (-22, -60), (-22, -36), (-36, -22), (-60, -22)]))        # nothing around or in front of the antenna
field = out.buffer(-.6) - ant
for l in (F, B): Z("GND", 0, field, layer=l)
Z("20V", 5, box(-6, -RO, RO, -RI), box(RI, -RO, RO, RO), box(-RO, RI, RO, RO), box(-RO, -6, -RI, RO))
via("GND", *[(x, y) for x, y in ((24.5, -37), (37, -24.5), (24.5, 37), (37, 24.5), (-24.5, 37), (-37, 24.5), (40.5, -30), (30, -40.5), (40.5, 30), (30, 40.5), (-40.5, 30), (-30, 40.5))], (-38.4, -9.9), (-38.4, -8.7))


# ---- wider 20 V corners on both layers, ring closed on the bottom behind the antenna, under the module. 5.2 mm away from the screws, whose heads may be metal
screw = unary_union([Point(p).buffer(5.2) for p in HOLES.values()])
W_ = 36.2
for sx, sy in ((1, -1), (1, 1), (-1, 1)):
    c = [(6.2, 31.4), (31.4, 31.4), (31.4, 6.2), (W_, 6.2), (W_, W_), (6.2, W_)]
    Z("20V", 6, Polygon([(sx * x, sy * y) for x, y in c]) - screw, layer=B)
    Z("20V", 6, Polygon([(sx * x, sy * y) for x, y in ((16.5, 31.6), (31.6, 31.6), (31.6, 16.5), (35.9, 16.5), (35.9, 35.9), (16.5, 35.9))]) - screw)
    for t in (9.3, 11.5, 13.7, 15.9, 18.1, 20.3, 22.5, 24.7, 26.9): via("20V", (sx * t, sy * 32.5), *([] if sx < 0 and t < 15 else [(sx * 32.5, sy * t)]))
Z("20V", 6, box(-16.5, -RO, -5, -RI)); Z("20V", 6, box(-34.0, -5.2, -31.6, 1.4))
Z("20V", 6, unary_union([Polygon([M(-16, -4.9), M(16, -4.9), M(16, -1.5), M(-16, -1.5)]), box(-18.5, -35.5, -8.0, -31.4), box(-35.5, -18.5, -32.9, 1.6)]) - ant, layer=B)
via("20V", *[(x, y) for x in (-9, -10.6, -12.2, -13.8) for y in (-32.1, -33.1)], *[(-33.25, y) for y in (-4.9, -4.1, -3.3, -2.5, -1.7, -.9, -.1, .7)])

# ---- 5 V for the LEDs: one area between rows 1 and 2, one between rows 3 and 4, both fed from the switch at the right through the bottom
Z("5V_LED", 3, Polygon([(-12, -26.5), (30.9, -26.5), (30.9, -10.2), (-11.6, -10.2), (-11.6, -13.4), (-8, -17), (-8, -20.4), (-10.8, -23)])); Z("5V_LED", 3, box(-30.9, 10.2, 30.9, 26.5)); Z("5V_LED", 3, box(17.6, -6.8, 30.9, 6.8))
for y in (-1, 1):
    Z("5V_LED", 22, box(22.0, min(4.6 * y, 14.6 * y), 24.2, max(4.6 * y, 14.6 * y)), layer=B); via("5V_LED", *[(x, r * y) for x in (22.5, 23.7) for r in (5.1, 6.1, 13.1, 14.1)])
via("5V_LED", (-30.6, 14.5), (-30.6, 15.7), (-32.2, -8.7), (-32.2, -9.8), d=.6); tr("5V_LED", .9, (-30.6, 15.7), (-30.6, 14.5), (-32.2, 12.9), (-32.2, -9.8), layer=B); tr("5V_LED", .8, (-32.2, -9.8), (-29.95, -9.4)); tr("5V_LED", .8, (-32.2, -8.7), (-29.95, -9.1)); tr("5V_LED", .6, (-29.95, -9.1), (-30.5, -11.1))
place["C10"] = (-18, 18.5, 0); gnd((-17.05, 18.5), (-15.8, 18.5), w=.5)

# ---- 20 V to 5 V, between LED rows 2 and 3; U1 at the board's centre
TB = lambda x0, y0, x1, y1: box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
def pt(ref, x, y, th=0): place[ref] = (x, y, th)
pt("F1", -22.0, 3.1); Z("20V", 24, TB(-33, 1.6, -22.5, 4.5))
Z("20V_TILE", 21, TB(-21.4, 1.9, -.4, 4.5), TB(-3, 1.9, -.4, 5.5), TB(-1.8, .7, -.4, 3))
pt("U1", 0, 0); pt("C2", 0, 2.45); pt("C1", 0, 4.45); pt("R2", -3.6, -.8, 90); pt("R1", -3.6, 2.25, 90)
tr("START", .25, (-1.14, 0), (-3.6, 0)); tr("START", .25, (-3.6, -.02), (-3.6, 1.47)); gnd((-3.6, -1.57), (-4.9, -1.57))
Z("GND", 22, TB(.4, .68, 2.0, 5.5), TB(.4, 2.6, 4.2, 5.5)); via("GND", *[(x, y) for x in (2.8, 3.7) for y in (3.1, 4.0, 4.9)])
pt("L1", 5.4, 0); Z("SW", 23, TB(.7, -.32, 2.4, .32), TB(2.2, -3.5, 4.2, 1.2)); pt("C3", 1.93, -3.1); tr("BOOT", .3, (1.14, -.95), (1.14, -3.1))
tr("5V", .25, (-1.14, -.95), (-1.14, -4.3)); tr("5V", .6, (7.2, -2.6), (5.5, -4.45), (-1.9, -4.45), (-4.4, -3.2), (-6.4, -3.2), (-8.2, -1.35), (-9.75, -1.35))
Z("5V", 21, TB(6.5, -2.8, 13.0, 1.95), TB(12.5, -2.8, 18.0, .7), TB(16.75, .3, 17.6, 2.4)); pt("C4", 9.4, -3.1, 90); pt("C5", 11.4, -3.1, 90); pt("TP1", 10.4, 0)
tr("GND", .6, (9.4, -4.05), (9.7, -5.3)); gnd((11.4, -4.05), (12.6, -5.0), w=.6)
pt("U2", 16.2, 3.0, -90); gnd((16.2, 1.86), (16.2, 3.0)); pt("R3", 16.2, 6.6, -90); tr("ILIM", .25, (16.2, 4.14), (16.2, 5.8)); gnd((16.2, 7.4), (15.0, 7.15))
pt("C8", 20.2, 4.2, 0); gnd((21.15, 4.2), (21.3, 2.9), w=.5); Z("5V_LED", 24, TB(16.8, 3.6, 20.1, 5.3)); e0 = (13.9, 2.7); via("LED_EN", e0, d=.5); tr("LED_EN", .25, (15.25, 1.86), (14.6, 1.95), e0)
pt("TP2", 21.5, -1.5); pt("TP4", -14.0, 22.0); gnd((-14.0, 22.0), (-12.4, 22.0), w=.6)

# ---- 3.3 V supply, left of the converter
pt("D2", -11.4, -1.35); pt("D3", -13.65, -4.6); pt("C11", -14.7, -1.95, 90); pt("U3", -17.5, -1.95, 180); pt("C12", -21.1, -1.95, 90)
tr("5V_OR", .4, (-15.3, -4.6), (-14.4, -4.55), (-13.3, -3.4), (-13.05, -1.35)); tr("5V_OR", .5, (-13.05, -1.35), (-14.7, -1.18), (-16.36, -1.0)); tr("5V_OR", .3, (-15.3, -4.6), (-16.36, -3.5), (-16.36, -2.9))
tr("GND", .3, (-16.36, -1.95), (-15.55, -2.2), (-14.7, -2.72)); via("GND", (-15.55, -2.25), d=.5); gnd((-21.1, -2.9), (-20.0, -3.25))
tr("3V3", .6, (-18.64, -1.0), (-21.1, -1.0), (-22.4, -1.0), (-22.4, -4.5), (-21.75, -5.15), (-20.15, -5.15), (-20.15, -7.2)); tr("3V3", .6, (-20.15, -5.15), (-19.65, -5.15)); pt("TP3", -24.3, -2.3); tr("3V3", .5, (-22.4, -2.3), (-24.3, -2.3))

# ---- Wi-Fi module, diagonal; pads 1-8 look down left, 15-22 up right
place["U4"] = (*U4, TH); yp = lambda n: 2 * n - 5.5 if n < 9 else 40.5 - 2 * n; pad = lambda n: M(-7.6 if n < 9 else 7.6, yp(n))
Z("GND", 22, Polygon([M(-6.1, -4.5), M(6.1, -4.5), M(6.1, 10.9), M(-6.1, 10.9)])); via("GND", *[M(x, y) for x in (-3.4, -.4) for y in (0, 5, 9)], M(5.2, 4), M(5.2, 9.5), d=.5); tr("GND", .5, pad(15), M(5.2, 9.5))
pt("C6", -18.7, -5.15); gnd((-17.75, -5.15), (-17.2, -4.3), w=.5); pt("C7", -22.45, -7.2, 180); gnd((-23.23, -7.2), (-22.6, -6.1), w=.4); tr("3V3", .5, (-20.15, -7.2), pad(8)); tr("3V3", .4, pad(8), (-21.9, -7.2))
place["R5"] = (*M(-11.1, -1.0), TH); place["C13"] = (*M(-11.1, -2.6), TH + 180); tr("EN", .25, pad(3), M(-10.3, .5), M(-10.27, -1.0), M(-10.33, -2.6)); tr("GND", .4, M(-11.88, -2.6), M(-13.0, -2.6))
va, vb = (-18.9, -6.95), M(-13.2, -1.0); via("3V3", va, vb, d=.5); tr("3V3", .4, (-20.15, -7.1), va); tr("3V3", .4, M(-11.93, -1.0), vb); tr("3V3", .4, va, M(-6.1, 9.0), M(-9.6, 3.0), M(-9.6, .6), vb, layer=B)
tr("EN", .25, pad(1), M(-9.6, -3.5), M(-10.33, -2.6))                       # RST shares EN's pull-up and capacitor
i0, i1, i3 = M(5.2, 6.5), (-7.5, -20.6), (-5.9, -19.9); pt("R16", -6.25, -20.48, 180); via("BOOT_HIGH", i0, i1, d=.5); tr("BOOT_HIGH", .25, pad(17), i0); tr("BOOT_HIGH", .25, i0, i1, layer=B); tr("BOOT_HIGH", .25, i1, (-6.76, -20.48)); via("3V3", i3, d=.5); tr("3V3", .3, i3, (-5.74, -20.48))
# LED on/off: from pad 7 down under the module, R12 and R4 in the strip
tr("MCU_LED_EN", .25, pad(7), M(-5.93, 8.5), M(-5.93, 13.2), (-15.7, -8.05)); pt("R12", -14.88, -8.05); pt("R4", -14.88, -6.55); tr("LED_EN", .25, (-14.05, -6.55), (-14.05, -9.1)); e1 = (-14.05, -9.1); via("LED_EN", e1, d=.5)
v2 = (-16.6, -6.6); via("3V3", v2, d=.5); tr("3V3", .4, v2, (-15.7, -6.55)); tr("3V3", .4, va, v2, layer=B)
tr("3V3", .5, v2, (-16.6, -9.9), (-6.6, -19.9), (21.3, -19.9), layer=B); tr("LED_EN", .25, e1, (-14.05, -10.4), (-8.45, -16.0), (20.4, -16.0), (20.4, -3.5), (14.2, 2.7), e0, layer=B)
# right pads: pull-downs, button
place["R11"] = (-6.6, -21.7, 0); tr("BOOT_LOW", .25, pad(16), (-9.0, -21.7), (-7.4, -21.7)); gnd((-5.78, -21.7), (-5.0, -20.8))
b0, b1 = M(9.6, 4.5), (15.6, -22.7); via("BUTTON", b0, b1, d=.5); tr("BUTTON", .25, pad(18), b0); tr("BUTTON", .25, b0, (b0[0] + 2.76, -22.7), b1, layer=B); pt("R8", 14.0, -21.4); pt("SW1", 17.1, -18.0); tr("BUTTON", .25, b1, (14.83, -21.4), (14.87, -18.0)); gnd((19.33, -18.0), (19.33, -16.9), w=.5)
via("3V3", (12.3, -19.9), d=.5); tr("3V3", .4, (12.3, -19.9), (13.17, -21.4))
# serial lines and LED data leave under the module's inner end
tr("MCU_TX", .25, pad(22), M(2, yp(22)), M(2, 13.2), (-10.35, -13.95), (2.07, -13.95)); tr("LED_DATA_3V3", .25, pad(21), M(4, yp(21)), M(4, 13.0), (-9.5, -15.35), (-2.9, -15.35), (-2.5, -15.75), (-2.5, -16.86)); tr("LED_DATA_3V3", .25, (-2.9, -15.35), (.78, -15.4))
place["R9"] = (-6.75, -16.05, 90); pt("R7", 2.9, -13.95, 180); pt("R6", 1.6, -15.45, 180); place["J7"] = (10.62, -18.0, -90)
tr("SET_RX", .25, (2.42, -15.45), (4.0, -16.5), (5.54, -18.0)); tr("SET_TX", .25, (3.73, -13.95), (5.65, -13.95), (8.08, -16.4), (8.08, -18.0))
u0, u1 = (10.62, -14.9), (-12.85, -5.65); via("USB_5V", u0, u1, d=.5); tr("USB_5V", .5, (10.62, -18.0), u0); tr("USB_5V", .5, u0, (-8.7, -14.9), (-12.85, -10.75), u1, layer=B); tr("USB_5V", .4, u1, (-12.0, -4.6))
# 3.3 V to 5 V for the LED data
pt("U5", -2.5, -18.0, 90); pt("C9", -5.0, -18.2, -90); tr("5V_LED", .4, (-3.45, -19.14), (-5.0, -18.98)); tr("GND", .3, (-3.45, -16.86), (-5.0, -17.43)); gnd((-5.0, -17.43), (-6.0, -17.45), w=.3); tr("GND", .3, (-6.0, -17.45), (-6.75, -16.9)); gnd((-1.55, -16.86), (-.6, -17.2), w=.3)
pt("R10", -2.4, -21.0, 180); tr("LED_DATA_5V", .25, (-1.55, -19.14), (-1.58, -21.0)); tr("LED_DATA", .25, (-3.22, -21.0), (-4.3, -22.75), (-9.2, -22.75), (-9.95, -23.5), I_(101)); pt("TP5", -1.0, -23.0); tr("LED_DATA", .25, (-1.0, -23.0), (-3.9, -23.0), (-4.3, -22.75))
# heat cut-off, between two LEDs at the right
X6, Y6 = 23.6, -18.0; pt("U6", X6, Y6); pt("C14", X6, -20.6); via("3V3", (21.3, -19.9), d=.5); tr("3V3", .3, (21.3, -19.9), (X6 - .78, -20.6)); tr("3V3", .2, (X6 - .78, -20.6), (X6 - .78, Y6 - 1.6), (X6, Y6 - .8), (X6, Y6), (X6 + .7, Y6)); tr("GND", .2, (X6 - .7, Y6 - .5), (X6 - 1.6, Y6))
gnd((X6 + .78, -20.6), (X6 + 1.9, -20.6)); via("GND", (X6 - 1.6, Y6), (X6 + 1.1, Y6 + 1.3), d=.5); pt("R14", 27.4, -18.6); pt("R13", 27.4, -20.4, 180); tr("TRIP_60C", .2, (X6 + .7, Y6 - .5), (26.2, Y6 - .5), (26.57, -18.6), (26.57, -20.4)); gnd((28.23, -18.6), (29.2, -18.6)); tr("3V3", .3, (28.23, -20.4), (29.2, -20.4)); via("3V3", (29.2, -20.4), d=.5); tr("3V3", .4, (21.3, -19.9), (22.8, -21.4), (28.2, -21.4), (29.2, -20.4), layer=B); tr("GND", .2, (X6 - .7, Y6), (X6 - 1.6, Y6)); tr("GND", .2, (X6 + .7, Y6 + .5), (X6 + 1.1, Y6 + 1.3))
e2 = (X6 - .7, Y6 + 1.6); via("LED_EN", e2, d=.5); tr("LED_EN", .2, (X6 - .7, Y6 + .5), e2); tr("LED_EN", .25, e2, (20.4, -16.0), layer=B)
texts += [("RGBTILE REV F", 3, 17.5, 1.3), ("R13: 60C", 27.6, -21.9, .8), ("GND", 3.0, -20.5, .8), ("RX", 5.54, -20.5, .8), ("TX", 8.08, -20.5, .8), ("5V", 10.62, -20.5, .8), ("BUTTON", 17.5, -20.4, .8), ("LED5V", 21.5, -3.2, .8), ("GND", -14.0, 20.3, .8), ("20V IN", -27.2, 3.1, .8), ("3V3", -27.0, -2.3, .8), ("5V", 10.4, 2.0, .8), ("DATA", -1.0, -24.8, .8),
  ("PARK BOARD", 0, 13, 1.8, 0, 1), ("USE ONLY WITH THE USB-C POWER BOARD", 0, 17, 1.2, 0, 1), ("PLASTIC SCREW HERE", -26, -30, .9, 45, 1), ("NAME ____________", 0, 21, 1.5, 0, 1)]
show = ["U1", "U2", "F1", "L1"]; refs = {"U1": (-2.2, -2.6), "U2": (18.9, 2.1), "L1": (5.4, 2.95), "F1": (-22.0, 5.3)}
def ring(p): return [[round(x, 4), round(y, 4)] for x, y in p.simplify(0.003).exterior.coords[:-1]]
Zo = []
for z in zones:
    q = z["poly"]; q = list(q.geoms) if q.geom_type == "MultiPolygon" else [q]
    for p in q: assert not p.interiors, z["net"]; Zo.append(dict(net=z["net"], layer=z["layer"], pri=z["pri"], pts=ring(p)))
# outline with 1 mm rounded corners, inside and out
C, seg = list(out.simplify(.001).exterior.coords)[:-1], []
for i, c in enumerate(C):
    p, q = C[i - 1], C[(i + 1) % len(C)]; u = lambda a, b: ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)); d, e = u(c, p), u(c, q)
    s0, s1 = (c[0] + d[0], c[1] + d[1]), (c[0] + e[0], c[1] + e[1]); m = tuple(c[j] + (d[j] + e[j]) * (1 - math.sqrt(.5)) for j in (0, 1)); seg.append((s0, m, s1))
outline = [[*map(list, s)] for s in seg] + [[list(seg[i][2]), list(seg[(i + 1) % len(seg)][0])] for i in range(len(seg))]
json.dump(dict(place=place, zones=Zo, vias=vias, tracks=T_, texts=texts, refs=refs, show=show, holes=HOLES, outline=outline), open(sys.argv[1], "w"))

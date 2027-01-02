"""geometry.py <out.json>: every coordinate of the rgbtile board for the 4 inch square tile: an 85 mm square with a 28 mm tab on each side and 3.15 mm more beside the Wi-Fi module, 96.8 mm across (98 with the USB-C shelf).
Plain python + shapely. Origin: board centre, y down, mm. Top copper: LEDs in four rows, a 20 V ring at 31.6 to 33.6 mm (open at the antenna corner), then the four side
switches, then the side contacts on the tabs. The Wi-Fi module stands on top at the left edge, its antenna in the top left corner; that corner has no copper on either side.
4 V and 3.3 V live in the free strip between LED rows 2 and 3, module helpers between rows 1 and 2. Bottom copper: ground with a few crossings."""
import sys, json, math, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbedge"))
from side import side, EDGE, TABW, PING_L, PING_R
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
H, TAB, FACE, RI, RO = 42.5, TABW, EDGE, 31.6, 33.6
HOLES = {"PEG2": (37, -37), "PEG3": (37, 37), "PEG4": (-37, 37)}; TOOL = [(-39.4, 33.2), (39.4, 33.2), (-26.0, -35.2)]          # the top left one made room for the Wi-Fi module in rev U

# ---- LEDs in chain order: rows there and back again. Supply pads of rows 1 and 2 face each other, so do those of rows 3 and 4
P = 16.5                                  # LED pitch, the same both ways. The corner LED at the antenna sets it: its copper ends 1 mm before the antenna
led = {100 * row + i + 1: (((-1) ** row * P * (i - 1.5), P * (2.5 - row)), 180 if row % 2 else 0) for row in range(1, 5) for i in range(4)}
L = lambda k, x, y: rot((x, y), led[k][1], led[k][0])
D_ = lambda k: L(k, 2.45, -1.6); I_ = lambda k: L(k, -2.45, 1.6)          # data out, data in
for n, (k, (o, th)) in enumerate(led.items(), 1):
    place[f"D{k}"] = (*o, th + 180); place[f"C{k}"] = (*L(k, 1.75, 3.75), th + 180)             # capacitor: 4 V end beside the LED's supply pad
    e = -3.75 if k // 100 in (1, 4) else -3.5
    Z("GND", 20, Polygon([L(k, *p) for p in ((-3.4, e), (2, e), (2, -2.8), (1.1, -2.8), (1.1, -1.0), (-3.4, -1.0))]))
    via("GND", *[L(k, *p) for p in ([(-2.9, -2.85)] if k != 304 else []) + [(-1.7, -2.85), (-.5, -2.85), (-.8, -1.6), (.5, -1.6)]])
    v = L(k, -.25, 3.75) if k != 304 else (-26.0, -10.9); via("GND", v); tr("GND", .5, L(k, .95, 3.75), v); texts.append((str(n), *(L(k, -2.2, 3.9) if k != 304 else (-29.4, -11.6)), 1.0))
for k in led:
    if k % 100 < 4: tr(f"DO{k}", .25, D_(k), L(k, 4.1, -1.6), L(k + 1, -4.1, 1.6), I_(k + 1))
tr("DO304", .25, D_(304), (-28.5, -7.77), (-28.5, -13.2), (-27.8, -13.9), (-27.8, -22.5), I_(401))          # closer in beside the module's lands
for a, b in ((104, 201), (204, 301)): p, q = D_(a), I_(b); x = math.copysign(28.5, p[0]); tr(f"DO{a}", .25, p, (x, p[1] - 1.17), (x, q[1] + 1.17), q)


# ---- four sides, clockwise from the top. Frame S: t along the edge, to the right seen from outside; r outwards. Pins on the +t half, the gold card on the -t half
for k, a in enumerate((180, 90, 0, -90), 1):
    S = lambda t, r: (r * round(math.sin(math.radians(a)), 9) + t * round(math.cos(math.radians(a)), 9), r * round(math.cos(math.radians(a)), 9) - t * round(math.sin(math.radians(a)), 9))
    side(k, a, S, globals())
texts = [(t[0], -40.6, 18.0, *t[3:]) if t[0] == "SIDE 4" else t for t in texts]          # its usual place lies under the module
out = unary_union([box(-H, -H, H, H), box(-TAB, -FACE, TAB, FACE), box(-FACE, -TAB, FACE, TAB)])
out = unary_union([out, box(19, -49.1, 33, -40)])       # the USB-C shelf beside side 1: a charger's plug is 12.4 mm wide, the tile's magnet starts at 33
out = unary_union([out, box(-45.65, -39, -42, -16.05)])   # 3.15 mm more board under the module's outer row of lands; 2 mm beside the tab stay open for the plug guide
U4 = (-36.75, -27.95); M = lambda x, y: (U4[0] + x, U4[1] + y)          # the module, on top at the left edge, antenna up; its last 1 mm stands out over the board's step
ant = Polygon([M(-15, -4.7), M(15, -4.7), M(15, -40), M(-15, -40)])        # nothing around or in front of the antenna
field = out.buffer(-.6) - ant
for l in (F, B): Z("GND", 0, field, layer=l)
Z("20V", 5, box(-6, -RO, RO, -RI), box(RI, -RO, RO, RO), box(-RO, RI, RO, RO), box(-RO, -6, -RI, RO))
via("GND", *[(x, y) for x, y in ((24.5, 38.8), (38.8, 24.5), (-24.5, 37), (-37, 24.5), (40.5, 30), (30, 40.5), (-40.5, 30), (-30, 40.5))], (19.9, -46.3))


# ---- wider 20 V corners on both layers, open at the antenna corner. 5.2 mm away from the screws, whose heads may be metal
screw = unary_union([Point(p).buffer(5.2) for p in HOLES.values()])
W_ = 36.2
for sx, sy in ((1, -1), (1, 1), (-1, 1)):
    c = [(6.2, 31.4), (31.4, 31.4), (31.4, 6.2), (W_, 6.2), (W_, W_), (6.2, W_)]
    Z("20V", 6, Polygon([(sx * x, sy * y) for x, y in c]) - screw, layer=B)
    Z("20V", 6, Polygon([(sx * x, sy * y) for x, y in ((16.5, 31.6), (31.6, 31.6), (31.6, 16.5), (35.9, 16.5), (35.9, 35.9), (16.5, 35.9))]) - screw)
    for t in (9.3, 11.5, 13.7, 15.9, 18.1, 20.3, 22.5, 24.7, 26.9): via("20V", *([] if sx > 0 > sy and 19 < t < 25 else [(sx * t, sy * 32.5)]), *([] if sx < 0 and t < 15 else [(sx * 32.5, sy * t)]))
# the ring stays open at the antenna corner: the module stands there

# ---- 4 V for the LEDs: one area between rows 1 and 2, one between rows 3 and 4, both joined at the right through the bottom
Z("4V", 3, box(-28.0, -23.75, 30.0, -9.25)); Z("4V", 3, box(-30.0, 9.25, 30.0, 23.75)); Z("4V", 3, box(17.6, -6.8, 30.0, 6.8))
for y in (-1, 1):
    Z("4V", 22, box(18.6, min(4.6 * y, 14.6 * y), 20.8, max(4.6 * y, 14.6 * y)), layer=B); via("4V", *[(x, r * y) for x in (19.1, 20.3) for r in (5.1, 6.1, 13.1, 14.1)])
place["C10"] = (-6, 16.5, 0); gnd((-5.05, 16.5), (-3.8, 16.5), w=.5)

# ---- 20 V to 4 V, between LED rows 2 and 3; U1 at the board's centre, turned by half a turn: 20 V goes round it on top, C1 bridges its input and ground directly and the switch line runs out under C1's body
TB = lambda x0, y0, x1, y1: box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
def pt(ref, x, y, th=0): place[ref] = (x, y, th)
pt("TP2", -23.2, 3.1); Z("20V", 24, TB(-33, 1.6, -21, 4.5), TB(-21.4, 1.9, -2.6, 4.5), TB(-7.4, 2.5, -6.4, -4.85), TB(-7.4, -4.85, 4.1, -3.85), TB(2.5, -4.85, 4.1, -.1), TB(.5, -.45, 2.6, .1))
U0 = .8; pt("U1", 0, U0, 180); pt("R2", -4.0, 0, 90); pt("R1", -4.0, 3.05, 90)
tr("START", .25, (-1.14, U0), (-4.0, U0)); tr("START", .25, (-4.0, .8), (-4.0, 2.25)); gnd((-4.0, -.83), (-5.3, -.83))
pt("C1", 3.22, U0, -90); pt("L1", 7.25, U0); Z("SW", 23, TB(.7, U0 - .32, 4.9, U0 + .32)); pt("C3", 0, 3.25)
tr("SW", .3, (1.14, U0), (.05, U0), (.05, 2.55), (.5, 3.0), (.78, 3.25)); tr("BOOT", .3, (-1.14, 1.75), (-.9, 2.7), (-.78, 3.25))
Z("GND", 22, TB(.5, 1.48, 2.0, 2.1), TB(1.6, 1.48, 4.2, 6.0)); via("GND", *[(x, y) for x in (2.0, 2.8, 3.6) for y in (3.4, 4.2, 5.0)])
pt("R27", -2.5, -2.4, 90); pt("R28", -1.02, -2.4, 90); pt("C18", .46, -2.4, 90)
tr("FB", .25, (-2.5, -1.58), (.46, -1.58)); tr("FB", .25, (-1.14, -.15), (-1.14, -1.58)); gnd((-2.5, -3.22), (-3.6, -3.22))
v9, v10 = (1.75, -3.2), (7.75, -2.9); via("4V", v9, v10, d=.5); tr("4V", .25, (-1.02, -3.2), v9); tr("4V", .25, v9, (7.45, -3.2), v10, layer=B); tr("4V", .25, v10, (8.35, -2.3), (9.3, -2.3))          # sensed at C4
pt("C2", 5.4, -2.3); tr("20V", .6, (3.6, -2.3), (4.62, -2.3)); gnd((6.18, -2.3), (6.2, -3.95))
Z("4V", 21, TB(7.3, -3.15, 13.0, 2.75), TB(12.5, -2.8, 20.0, 5.2)); pt("C4", 9.3, -3.27, 90); pt("C5", 11.28, -3.27, 90); pt("TP1", 11.6, 1.1)
tr("GND", .6, (9.3, -4.22), (8.9, -5.3)); tr("GND", .6, (9.3, -4.22), (9.75, -5.3)); gnd((11.28, -4.22), (12.6, -4.5), w=.6); tr("GND", .6, (11.28, -4.22), (11.15, -5.3))
pt("TP4", -14.0, 16.5); gnd((-14.0, 16.5), (-12.4, 16.5), w=.6)

# ---- 3.3 V supply, left of the converter
pt("U3", -17, -1.75, 180); pt("C11", -10.6, -3.72, -90); gnd((-10.6, -2.95), (-9.4, -2.9)); gnd((-13.85, .55), (-12.2, .55), w=.6)
Z("3V3", 21, TB(-23.0, -4.7, -19.2, -1.2), TB(-22.0, -2.6, -13.0, -.9)); pt("C12", -23.2, -1.9, 180); gnd((-24.15, -1.9), (-25.4, -1.9), w=.5); pt("TP3", -22.9, -4.2)
pt("D1", -10.6, .6, 90); gnd((-10.6, -1.05), (-9.3, -1.3), w=.5); tr("3V3", .6, (-16.1, -1.75), (-16.1, -6.2))
h0, h1 = (-16.1, -6.2), (-14.3, -11.4); via("3V3", h0, h1); tr("3V3", .6, h0, (-14.3, -8.0), h1, layer=B); v8 = (-11.0, -20.2); tr("3V3", .6, h1, (-14.3, -17.8), (-13.4, -18.7), (-13.4, -19.6), (-12.8, -20.2), v8)

# ---- Wi-Fi module on top at the left edge, antenna up. C6 and C7 stand below it; the other helpers stayed between LED rows 3 and 4. Its signal lines are found by maproute.py, mostly underneath
place["U4"] = (*U4, 0); yp = lambda n: 2 * n - 5.5 if n < 9 else 40.5 - 2 * n; pad = lambda n: M(-7.425 if n < 9 else 7.425, yp(n))
gnd(pad(15), (-31.2, -17.2), (-31.2, -17.9), w=.5); pt("C6", -31.3, -14.6); pt("C7", -39.1, -14.8); gnd((-30.35, -14.6), (-30.1, -13.2), w=.6); gnd((-38.32, -14.8), (-37.2, -15.0), w=.5)
h2 = (-25.3, -4.4); tr("3V3", .6, (-22.9, -4.2), h2); via("3V3", h2, (-32.5, -13.0), (-31.8, -13.0)); tr("3V3", .6, (-31.8, -13.0), (-32.25, -13.4), (-32.25, -15.6), (-33.05, -16.4), (-41.0, -16.4)); tr("3V3", .6, (-32.5, -13.0), (-32.25, -13.4)); tr("3V3", .6, (-32.5, -13.0), (-31.8, -13.0), layer=B)
tr("3V3", .6, (-39.88, -14.8), (-39.88, -16.4)); tr("3V3", .6, (-41.0, -16.4), (-42.03, -17.43), pad(8)); tr("EN", .25, pad(1), (-41.4, pad(1)[1]), (-41.4, pad(3)[1]), pad(3))
e3 = (-19.2, -21.4); via("EN", e3, d=.5); via("EN", (-13.0, -16.3), d=.5); via("PULL_RESET", (-10.3, -17.3), d=.5); pt("R26", -11.9, -17.2, 180); tr("EN", .25, (-13.0, -16.3), (-12.73, -17.2)); tr("PULL_RESET", .25, (-11.07, -17.2), (-10.3, -17.3)); tr("PULL_RESET", .25, (-10.3, -17.3), (-8.9, -18.7), (-8.9, -19.0), (-8.2, -19.7), (-6.6, -19.7), (-5.77, -18.87), (-5.77, -18.435), layer=B)
pt("R5", -17.5, -20.7, 180); pt("C13", -17.5, -22.2); tr("EN", .25, e3, (-18.33, -20.7)); tr("EN", .25, e3, (-18.28, -22.2)); gnd((-16.72, -22.2), (-15.8, -22.6))
a0, a1, a2 = (-22.7, -14.85), (-24.11, -16.2), (-25.4, -17.9); via("BOOT_LOW", a0, d=.5); via("BOOT_HIGH", a1, d=.5); via("BUTTON", a2, d=.5); tr("BOOT_LOW", .25, a0, (-22.7, -14.23)); tr("BOOT_HIGH", .25, a1, (-23.11, -16.2))
pt("R11", -22.7, -13.4, -90); gnd((-22.7, -12.58), (-21.2, -12.3))
pt("R16", -22.6, -16.2, 180); tr("3V3", .3, (-22.09, -16.2), (-21.7, -15.85), (-14.3, -15.85))
place["SW1"] = (-18.7, -42.5, 0); pt("R8", -23.4, -19.4, 180); tr("BUTTON", .25, a2, (-20.73, -17.9)); tr("BUTTON", .25, (-24.23, -17.9), (-24.23, -19.4)); tr("3V3", .3, (-18.5, -15.85), (-18.5, -19.5), (-22.57, -19.5)); tr("3V3", .3, (-18.5, -19.5), (-17.2, -19.9), (-16.68, -20.7))
# serial lines and LED data. R6 taps the data line close to the module
x0 = (-18.1, -12.45); via("LED_DATA_3V3", x0, d=.5); pt("R6", -16.6, -12.45, 180); tr("LED_DATA_3V3", .25, x0, (-17.43, -12.45))
tr("LED_DATA_3V3", .25, x0, (-18.3, -11.0), (-18.3, 18.0), (-17.1, 19.15), (11.0, 19.15), layer=B)
r0, r1 = (-15.05, -12.9), (-13.2, -13.9); via("SET_RX", r0, r1, d=.5); tr("SET_RX", .25, (-15.78, -12.45), r0); tr("SET_RX", .25, r0, r1, layer=B); tr("SET_RX", .25, r1, (-12.8, -13.5), (4.0, -13.5), (5.54, -15.04), (5.54, -18.1)); tr("SET_RX", .25, (5.54, -18.1), (4.5, -16.7), (1.2, -16.7), (.6, -17.3), (.6, -18.9), (.1, -19.4), (-3.8, -19.4), (-4.5, -18.435), layer=B)
t0, t1 = (-1.1, -14.9), (2.4, -14.9); via("MCU_TX", t0, d=.5); via("SET_TX", t1, d=.5); tr("MCU_TX", .25, (-15.6, -14.9), t0, layer=B); pt("R7", .6, -14.9, 180); tr("MCU_TX", .25, t0, (-.23, -14.9)); tr("SET_TX", .25, (1.43, -14.9), t1)
tr("SET_TX", .25, t1, (7.2, -14.9), (8.08, -15.8), (8.08, -18.0), layer=B); tr("SET_TX", .25, (8.08, -16.25), (-3.6, -16.25), (-4.5, -17.165), layer=B)
place["J7"] = (3.0, -18.0, 0); tr("PULL_BUTTON", .25, (-2.6, -18.8), (-2.1, -19.3), (15.1, -19.3), (15.70, -18.7), (15.70, -18.1)); tr("PULL_RESET", .25, (-5.77, -18.435), (-4.9, -19.3), (-4.4, -19.85), (9.4, -19.85), (9.95, -19.3), (11.7, -19.3), (13.1, -17.9), layer=B); place["J8"] = (-4.5, -17.8, 180, 1); via("GND", (-8.3, -18.0), d=.5); tr("GND", .3, (-5.77, -17.165), (-6.4, -17.8), (-7.8, -17.8), (-8.3, -18.0), layer=B); tr("GND", .3, (-8.3, -18.0), (-9.2, -18.8), (-10.8, -18.8))
b0, b1, b2 = (-19.35, -18.6), (-8.35, -16.7), (-2.6, -18.8); via("BUTTON", b0, b1, d=.5); via("PULL_BUTTON", b2, d=.5); tr("BUTTON", .25, (-20.73, -17.9), b0); tr("BUTTON", .25, b0, (-18.74, -18.74), (-15.63, -15.63), (-9.8, -15.6), (-9.1, -16.5), b1, layer=B); tr("BUTTON", .25, b1, (-8.1, -17.2), (-7.5, -17.8), (-5.73, -17.8)); pt("R25", -4.9, -17.8, 180); tr("PULL_BUTTON", .25, (-4.07, -17.8), (-3.4, -17.8), b2); tr("PULL_BUTTON", .25, b2, (-3.23, -18.435), layer=B)
k0 = (-2.75, -16.78); via("TAG_5V", k0, d=.5); tr("TAG_5V", .3, (-3.23, -17.165), (-2.845, -16.78), k0, layer=B); pt("D11", -3.9, -15.6); tr("TAG_5V", .4, k0, (-2.25, -16.28), (-2.25, -15.6)); k1 = (-5.55, -14.3); via("4V", k1, d=.5); tr("4V", .4, (-5.55, -15.6), k1); tr("4V", .4, k1, (-5.55, -12.9), layer=B)         # D11 and D10 end in the 4 V area on top
u0, u1 = (10.62, -12.9), (-12.85, -5.65); via("4V", u0, u1, d=.5); pt("D10", 13.2, -15.6, 180); tr("SETUP_5V", .5, (10.62, -18.0), (10.62, -16.5), (11.55, -15.6)); tr("4V", .5, u0, (-9.6, -12.9), (-12.85, -9.65), u1, layer=B); tr("4V", .4, u1, (-12.85, -4.6)); tr("4V", .6, (-13.85, -4.3), (-10.6, -4.49))
# LED data beside the first LED: the link R29, or U5 with C9 in its place (the other parts list)
d1 = (11.0, 19.15); via("LED_DATA_3V3", d1, d=.5); tr("LED_DATA_3V3", .25, d1, (16.6, 19.15), (17.0, 18.75), (17.0, 17.64)); place["R9"] = (12.75, 18.45, 90)
pt("U5", 17.0, 16.5, 90); pt("C9", 14.5, 16.3, -90); tr("4V", .4, (16.05, 15.36), (14.5, 15.52)); tr("GND", .3, (16.05, 17.64), (14.5, 17.07)); gnd((14.5, 17.07), (13.5, 17.05), w=.3); tr("GND", .3, (13.5, 17.05), (12.75, 17.6)); gnd((17.95, 17.64), (18.9, 17.3), w=.3)
pt("R29", 20.3, 17.25, 90); tr("LED_DATA_3V3", .25, (16.6, 19.15), (19.6, 19.15), (20.3, 18.45), (20.3, 18.05)); tr("LED_DRIVE", .25, (20.3, 16.45), (20.3, 15.36)); pt("R10", 22.55, 16.4); tr("LED_DRIVE", .25, (17.95, 15.36), (20.3, 15.36), (20.7, 15.36), (21.72, 16.4)); pt("TP5", 25.4, 16.4); tr("LED_DATA", .25, (23.37, 16.4), (25.4, 16.4), (28.5, 19.5), (28.5, 21.9), I_(101))
# thermistor between two LEDs at the right, as far from the module as it gets; its divider sits beside the module's input, the line between them on the bottom under ground
q0, s0, s1 = (20.0, -19.9), (-16.2, -30.4), (20.6, -16.6); pt("RT1", 22.0, -16.6, 180); tr("3V3", .4, v8, (-10.2, -19.9), q0); tr("3V3", .3, q0, (22.51, -17.39), (22.51, -16.6)); tr("TEMP", .25, (21.49, -16.6), s1); via("TEMP_ADC", s0, d=.5); via("TEMP", tv := (-12.5, -26.7), s1, d=.5)
tr("TEMP", .25, tv, (-7.7, -21.9), (15.3, -21.9), s1, layer=B); pt("C14", -14.2, -30.0); pt("R24", -14.2, -28.4, 180); pt("R13", -14.2, -26.9); tr("TEMP_ADC", .25, s0, (-15.8, -30.0), (-15.03, -30.0), (-15.03, -26.9)); gnd((-13.37, -30.0), (-12.3, -29.2)); tr("TEMP", .25, (-13.37, -28.4), (-12.5, -27.55), tv)
# three holes for a light inside the model, above the last LED: 4 V, the chain's next data, ground
h6, h7, h8 = (29.9, -29.3), (27.4, -29.3), (24.9, -29.3); pt("TP6", *h6); pt("TP7", *h7); pt("TP8", *h8)
tr("4V", .8, h6, (29.6, -28.9), (29.6, -23.3)); tr("DO404", .25, D_(404), (D_(404)[0], -28.6), h7); gnd(h8, (23.4, -29.3), w=.6)
texts += [("4V", 30.2, -30.95, .8), ("OUT", 27.5, -30.95, .8), ("GND", 24.4, -30.95, .8)]
# ---- USB-C input, beside side 1 in the top right corner: socket, switch Q6 to the 20 V ring, clamp. The chip that asks for 20 V sits beyond the screw
US = (26.6, -45.9); place["J1"] = (*US, 180)                         # mouth at y = -49.3, 1.5 mm behind the tile's face, out of reach of a neighbor's springs
Z("VBUS", 27, box(20.2, -41.1, 31.0, -39.95), box(23.4, -41.1, 29.2, -38.5), box(26.4, -41.1, 29.2, -36.7), box(27.7, -43.3, 28.5, -41), box(24.7, -43.3, 25.5, -41))
pt("Q6", 24.7, -37.8, 90); tr("20V", .8, (25.65, -36.86), (25.65, -35.6)); via("20V", (24.6, -35.6), (25.3, -35.6), (26.0, -35.6), d=.6)
Z("VBUS", 28, box(26.9, -37, 27.75, -33.7)); pt("R23", 26.76, -34.1, 180); pt("D3", 23.6, -34.1); pt("Q7", 19.8, -33.1, -90); pt("R20", 22.2, -36.75, 90); pt("R21", 22.35, -31.5, -90); pt("R22", 24.6, -32.33, 180)
tr("USB_SENSE", .25, (25.93, -34.1), (24.65, -34.1)); tr("USB_NODE", .25, (20.75, -34.04), (22.5, -34.1)); tr("USB_NODE", .25, (22.2, -35.93), (22.2, -34.1)); gnd((22.2, -37.57), (22.2, -38.55))
tr("USB_GATE", .25, (23.75, -36.86), (23.6, -36.6), (23.6, -32.33), (19.8, -32.33)); gnd((22.35, -30.68), (22.35, -29.9))
pt("D2", 30.03, -37.2, 0); pt("C16", 30.6, -39.9)
gnd((31.38, -39.9), (32.5, -39.9)); gnd((32.1, -37.6), (31.3, -38.75), (32.3, -38.75), w=.6)
pt("R18", 20.7, -39.75, -90); pt("R19", 20.7, -36.77, -90); tr("CHARGER", .25, (20.7, -38.92), (20.7, -37.6)); gnd((20.7, -35.94), (19.6, -36.5))
pt("U6", 39.4, -25, 90); via("GND", (38.4, -25), (39.4, -25), (40.4, -25), (38.9, -24.3), (39.9, -24.3), d=.5)
c1, c2, e1, e2 = (27.1, -40.5), (26.1, -40.5), (40.4, -30), (41.4, -30); via("CC1", c1, e1, d=.5); via("CC2", c2, e2, d=.5)
tr("CC1", .25, (27.1, -42), c1); tr("CC2", .25, (26.1, -42), c2); tr("CC1", .25, c1, (27.4, -40.8), (40.5, -40.8), (40.9, -40.4), (40.9, -30.9), e1, layer=B); tr("CC2", .25, c2, (26.95, -41.35), (41.0, -41.35), (41.6, -40.75), (41.6, -30.6), e2, layer=B)
tr("CC1", .25, e1, (40.4, -27.6)); tr("CC2", .25, e2, (41.4, -27.6))
tr("VBUS", .3, (30.9, -40.9), (31.2, -41.2), (40.6, -41.2), (41.3, -40.5), (41.3, -34.7), (39.4, -32.8), (39.4, -27.6)); tr("VBUS", .3, (39.4, -32.8), (37.0, -32.8), (36.45, -32.25), (36.45, -23), (37.1, -22.36), (37.4, -22.36))
pt("R17", 38.2, -30.4, 90); tr("PD_CFG", .25, (38.2, -29.58), (38.4, -29.2), (38.4, -27.6)); gnd((38.2, -31.22), (37.3, -31.6)); tr("PD_DPDM", .25, (40.4, -22.36), (41.4, -22.36))
pt("C17", 38.2, -20.2); tr("VBUS", .3, (37.4, -22.36), (37.42, -20.2)); gnd((38.98, -20.2), (39.3, -19.0))
via("GND", (23.5, -47.8), (29.7, -47.8), (15.5, -40.7), (17.0, -40.7), (14.8, -40.1), (41.2, -20.5))       # the last four: more ways out for the socket's ground, and across to side 2
via("GND", *[(u * t, v * 47.2) for u, v in ((1, -1), (1, 1)) for t in (-13.05, 13.05)], *[(v * 47.2, t) for v in (-1, 1) for t in (-13.05, 13.05)], d=.5)       # beside the plugs' hold-down pads, against peeling
pt("D4", 24.0, 0); Z("GND", 25, box(24.9, -2.0, 28.0, 2.0)); via("GND", (27.6, -.8), (27.6, 0), (27.6, .8), (25.6, -1.6), (26.6, -1.6), (25.6, 1.6), (26.6, 1.6), d=.5)        # clamp on the 4 V for the LEDs
# PING: one line past all four sides. Underneath in the corners, between the 20 V copper and the screws
pp = lambda *q: tr("PING", .25, *q, layer=B)
pp((13.2, -43.45), (13.2, -43.0), (14.6, -41.6), (17.45, -41.6), (22.15, -36.9), (30.9, -36.9), (36.9, -30.9), (36.9, -23.15), (41.6, -18.45), (41.6, -14.5), (43.4, -12.7))
pp((43.45, 13.2), (43.0, 13.2), (41.6, 14.6), (41.6, 18.45), (36.9, 23.15), (36.9, 30.9), (30.9, 36.9), (23.15, 36.9), (18.45, 41.6), (14.5, 41.6), (12.7, 43.4))
# the sender, right of the LED nearest the antenna
pt("C15", -18.7, -28.0); pt("R14", -18.7, -29.5, 180); pt("R15", -18.7, -31.0); pt("Q5", -18.7, -33.7, 90)
tr("SAY_EDGE", .25, (-17.93, -28.0), (-17.93, -29.5)); tr("SAY_BASE", .25, (-19.47, -29.5), (-19.47, -31.0), (-19.65, -32.76)); gnd((-17.93, -31.0), (-16.7, -32.1)); tr("GND", .4, (-17.75, -32.76), (-16.7, -32.1))
p0 = (-18.7, -35.9); via("PING", p0, d=.5); tr("PING", .25, (-18.7, -34.64), p0); pp(p0, (-18.7, -41.35), (-18.45, -41.6), (-14.5, -41.6), (-12.7, -43.4))
for n_, l_, q_, *w_ in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbtile/layout/maplines.json"))): tr(n_, *(w_ or [.2]), *map(tuple, q_), layer=l_) if l_ else via(n_, tuple(q_), d=.5)          # found by layout/maproute.py
texts += [("RGBTILE REV V", 3.6, 16.5, 1.3), ("USB-C 20V", 36.3, -41.9, .8), ("TEMP", 22.0, -18.0, .8), *[(t, 3 + 2.54 * i, -19.6, .8) for i, t in enumerate(("GND", "RX", "TX", "5V", "RST", "BTN"))], ("GND", -14.0, 14.8, .8), ("20V IN", -28.0, 3.1, .8), ("3V3", -27.6, -4.2, .8), ("4V", 11.6, 3.05, .8), ("DATA", 25.4, 14.8, .8), ("TAG-CONNECT: 5V POWER, 3.3V SIGNALS", 7.5, -20.9, 1.0, 0, 1),
  ("BUTTON", -25.1, -41.4, .9), ("HOLD 10 S", -25.0, -39.9, .8), ("FACTORY", -25.1, -38.7, .8), ("RESET", -25.1, -37.5, .8), ("PARK BOARD", 0, 13, 1.8, 0, 1), ("USB-C CHARGER WITH 20 V, 45 W AT MOST", 0, 18.7, 1.2, 0, 1), ("PLASTIC PINS, NO SCREWS", -30.9, -40.9, 1.0, 0, 1), ("NAME ____________", 0, 21.6, 1.5, 0, 1)]
show = ["U1", "L1"]; refs = {"U1": (-2.4, 3.0), "L1": (7.25, 3.65)}
def ring(p): return [[round(x, 4), round(y, 4)] for x, y in p.simplify(0.003).exterior.coords[:-1]]
Zo = []
for z in zones:
    q = z["poly"]; q = list(q.geoms) if q.geom_type == "MultiPolygon" else [q]
    for p in q: assert not p.interiors, z["net"]; Zo.append(dict(net=z["net"], layer=z["layer"], pri=z["pri"], pts=ring(p)))
# outline with 1 mm rounded corners, inside and out
C, seg = list(out.simplify(.001).exterior.coords)[:-1], []
for i, c in enumerate(C):
    p, q = C[i - 1], C[(i + 1) % len(C)]; u = lambda a, b: ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)); d, e = u(c, p), u(c, q)
    R = 1; s0, s1 = (c[0] + R * d[0], c[1] + R * d[1]), (c[0] + R * e[0], c[1] + R * e[1]); m = tuple(c[j] + R * (d[j] + e[j]) * (1 - math.sqrt(.5)) for j in (0, 1)); seg.append((s0, m, s1))
outline = [[*map(list, s)] for s in seg] + [[list(seg[i][2]), list(seg[(i + 1) % len(seg)][0])] for i in range(len(seg))]
json.dump(dict(place=place, zones=Zo, vias=vias, tracks=T_, texts=texts, refs=refs, show=show, holes=HOLES, tool=TOOL, ink=[[-42.4, -17.9, -31.1, -15.7]], outline=outline, ant=[list(p) for p in ant.exterior.coords]), open(sys.argv[1], "w"))

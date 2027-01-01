"""geometry.py <out.json>: every coordinate of the rgbpower board. 50 mm wide, 47.8 mm deep with the 40 mm wide front tab, y down, mm. USB-C and the switch sit on the
top edge, power runs down through the chip in the middle and leaves through the spring pins at the bottom edge, behind the same side switch as a park. Top copper: 21 V input side, then 20 V. Bottom: ground.
"""
import sys, json, math, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbedge"))
from side import side
place, zones, vias, texts, T_ = {}, [], [], [], []
B = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
def Z(net, pri, pts, layer="F.Cu", **k): zones.append(dict(net=net, layer=layer, pri=pri, pts=pts, **k))
def tr(net, w, *pts, layer="F.Cu"): T_.append(dict(net=net, w=w, layer=layer, pts=list(pts)))
def via(net, *pts, d=0.6):
    for p in pts: vias.append((net, p[0], p[1], d))
def gv(a, *pts, w=.6):                    # pad to ground vias
    for p in pts: via("GND", p); tr("GND", w, a, p)
Z("GND", 0, [[-24.4, -19.4], [24.4, -19.4], [24.4, 20.9], [19.4, 20.9], [19.4, 27.2], [-19.4, 27.2], [-19.4, 20.9], [-24.4, 20.9]], layer="B.Cu")
Z("GND", 0, [[-24.4, -19.4], [24.4, -19.4], [24.4, 20.9], [19.4, 20.9], [19.4, 27.2], [-19.4, 27.2], [-19.4, 20.9], [-24.4, 20.9]])                                      # ground also fills what is left on top
via("GND", *[(x, y) for x in (-23, 23) for y in (-9, -3, 3, 9)], (-19, 3), (20, -1), (13, -4), (13, -10))

# ---- USB-C: mouth at the top edge
U = (-6, -16.81); place["J1"] = (*U, 180)
Z("VBUS", 10, [[-14, -10.4], [-8.85, -10.4], [-8.85, -13], [-8.05, -13], [-8.05, -11.75], [-3.95, -11.75], [-3.95, -13], [-3.15, -13], [-3.15, -9.4], [5.3, -9.4], [5.3, -11.2], [7.3, -11.2], [7.3, -8.6], [6, -7.2], [2.9, -7], [2.9, -4], [1.25, -4], [1.25, -3.2], [-.75, -3.2],
  [-.75, -5], [-2.05, -5], [-2.05, -3.4], [-2.6, -3.4], [-2.6, -7.2], [-11, -7.2], [-11, -5.4], [-14, -5.4]])
Z("GND", 12, B(-11.6, -13.51, -9.0, -10.75)); via("GND", (-11, -11.2), (-10.3, -11.2), (-11, -12), (-9.55, -11.2))
Z("GND", 12, B(-3.0, -13.51, -1.2, -10.7)); via("GND", (-2.55, -11.25), (-1.75, -11.25))
place["D1"] = (-12.5, -4.5, -90); gv((-12.5, -2.35), (-13.2, -.4), (-12.5, -.4), (-11.8, -.4), w=.8)
place["R1"] = (-14.9, -10, 180); place["D2"] = (-18.1, -10, 0); tr("LED_USB", .3, (-15.7, -10), (-17.3, -10)); gv((-18.9, -10), (-20.3, -10))

# ---- U1 asks for 20 V: turned so its CC pins face the connector
O = (3.5, -13.8); place["U1"] = (*O, 180); pin = lambda n: (O[0] + 2.64, O[1] + 2 - (n - 1)) if n < 6 else (O[0] - 2.64, O[1] - 2 + (n - 6))
via("GND", *[(O[0] + a, O[1] + b) for a in (-.6, .6) for b in (-1.1, 0, 1.1)])
c1, c2 = (-4.75, -11.15), (-7.75, -11.15); e1, e2 = (-.5, -14.8), (-.5, -16.0)
via("CC1", c1, e1, d=.5); via("CC2", c2, e2, d=.5); tr("CC1", .25, (-4.75, -12.45), c1); tr("CC2", .25, (-7.75, -12.45), c2)
tr("CC1", .25, c1, (-3.6, -10.0), (-1.0, -10.0), (-.45, -10.55), (-.5, -14.8), layer="B.Cu"); tr("CC2", .25, c2, (-6, -9.4), (-.7, -9.4), (.2, -10.3), (.2, -15.3), e2, layer="B.Cu")
tr("CC1", .25, e1, pin(7)); tr("CC2", .25, e2, pin(6))
tr("VBUS", .25, pin(8), (2.08, -13.8), (2.08, -9.2)); tr("VBUS", .5, pin(1), (6.14, -10.6))
place["R2"] = (-.9, -10.2, 180); tr("PD_CFG", .25, pin(9), (-.45, -12.8), (-.45, -11.0), (-.1, -10.2)); tr("GND", .4, (-1.7, -10.2), (-1.75, -11.25)); tr("PD_DPDM", .25, pin(4), pin(5))
place["C3"] = (7.6, -9.4, 0); gv((8.4, -9.4), (8.4, -8.0))

# ---- U2: main switch, input side up
S = (-2, -1); place["U2"] = (*S, -90); top = lambda n: (S[0] + 2.925 - .65 * (n - 1), S[1] - 2.86); bot = lambda n: (S[0] - 2.925 + .65 * (n - 11), S[1] + 2.86)
via("GND", *[(S[0] + 1.2 * i, S[1] + 1.1 * j) for i in range(-2, 3) for j in (-1, 0, 1)]); tr("GND", .3, top(9), (top(9)[0], S[1] - 1))
for r, x, a in (("R3", -3.6, -90), ("R4", -5.1, 90), ("R6", -6.7, 90), ("R5", -8.2, -90)): place[r] = (x, -7.0, a)
via("GND", (-5.9, -7.0)); tr("GND", .4, (-5.1, -7.8), (-6.7, -7.8)); tr("GND", .4, (-5.9, -7.8), (-5.9, -7.0))
tr("UVLO", .25, top(7), (top(7)[0], -5.6), (-3.6, -6.2), (-5.1, -6.2)); tr("OVP", .25, top(8), (top(8)[0], -5.4), (-3.8, -5.2), (-7.2, -5.2), (-8.2, -6.2)); tr("OVP", .25, (-6.7, -6.2), (-6.7, -5.2))
place["C4"] = (-7.6, -3.86, 180); tr("RAMP", .25, top(10), (-6.8, -3.86)); gv((-8.4, -3.86), (-9.6, -3.86), w=.4)
place["R7"] = (-7.6, 1.86, 180); tr("ILIM", .25, bot(11), (-6.8, 1.86)); gv((-8.4, 1.86), (-9.6, 1.86), w=.4)
place["JP1"] = (-7.5, -.25, 180); place["R9"] = (-10.8, 0, 180); tr("ILIM", .25, (-6.8, 1.86), (-6.8, -.25)); tr("ILIM_HIGH", .25, (-8.15, -.25), (-10.0, 0)); tr("GND", .4, (-11.6, 0), (-11.8, -.4))
place["C2"] = (3.0, -4.6, 0); place["C1"] = (3.0, -6.3, 0); gv((3.8, -4.6), (5.0, -4.6)); gv((3.8, -6.3), (5.0, -6.3))

# ---- on/off
W = (13, -18.2); place["SW1"] = (*W, 180); o0, o1 = (bot(13)[0], 3.4), (7.6, 3.3)
via("ON_OFF", o0, o1, d=.5); tr("ON_OFF", .25, bot(13), o0); tr("ON_OFF", .25, o0, o1, layer="B.Cu"); tr("ON_OFF", .25, o1, (10.6, .3), (10.6, -14.2), (W[0] - .75, -15.9), (W[0] - .75, -16.25)); gv((W[0] + 2.25, -16.25), (W[0] + 2.25, -14.6), w=.4)

# ---- 20 V out
Z("20V", 10, [[-10.6, 4.3], [-1.0, 4.3], [-1.0, 1.0], [1.25, 1.0], [2.0, 1.5], [3.2, 1.5], [3.2, 4.3], [10, 4.3], [10, 12.9], [-14, 12.9], [-14, 10.6], [-10.6, 10.6]])
place["C6"] = (3.4, 2.2, 0); gv((4.2, 2.2), (5.6, 2.2)); place["C5"] = (11, 8, 0); gv((13.7, 8), (16.2, 7.2), (16.2, 8), (16.2, 8.8), w=.8)
place["R8"] = (-11.4, 9, 180); place["D3"] = (-14.6, 9, 0); tr("LED_ON", .3, (-12.2, 9), (-13.8, 9)); gv((-15.4, 9), (-16.8, 9)); place["TP2"] = (-8.0, 7.0, 0); place["TP3"] = (20.5, 8.0, 0); gv((20.5, 8.0), (20.5, 6.2))

# ---- the side switch and its contacts, as on a park: r = 48.8 is the front edge, at y = 27.8
DY = -21.0; ZL = Z
def Z(net, pri, *polys, layer="F.Cu"):
    for q in polys: ZL(net, pri + zones_n(net), [[x, y] for x, y in q.exterior.coords[:-1]], layer)
def zones_n(net): return sum(z["net"] == net and z["pri"] > 19 for z in zones)          # overlapping zones of one net need different priorities
def gnd(a, *pts, w=.4, d=.5):
    for p in pts: via("GND", p, d=d); tr("GND", w, a, p)
side(1, 0, lambda t, r: (t, r + DY), globals())
texts[:] = [("PARK", *q[1:]) if q[0] == "SIDE 1" else q for q in texts]
texts += [("RGBPOWER REV F", -14, 5.0, 1.2), ("JOIN JP1 FOR 11 TO 19 PARKS", -9.9, 3.5, .8), ("USB", -18.1, -8.4, .9), ("USB-C 20V", -11.9, -15.9, .9, 90), ("ON", -14.6, 7.4, .9), ("ON", W[0] - 4.9, -14.6, .9), ("OFF", W[0] + 5.2, -14.6, .9), ("20V", -5.6, 7.0, .9), ("GND", 20.5, 9.9, .9),
  ("USB-C CHARGER, 45 W OR MORE, WITH 20 V", 0, -3, 1.2, 0, 1), ("FOR PARK BOARDS ONLY", 0, 0, 1.2, 0, 1)]
P = [(-25, -20), (25, -20), (25, 21.5), (20, 21.5), (20, 27.8), (-20, 27.8), (-20, 21.5), (-25, 21.5)]
json.dump(dict(place=place, zones=zones, vias=vias, tracks=T_, texts=texts, refs={"U1": (3.5, -18.4), "U2": (3.0, -1.2)}, show=["U1", "U2"], holes={f"H{i + 1}": (x, y) for i, (x, y) in enumerate(((-21, -16), (21, -16), (-21, 16), (21, 16)))},
  silk_y={"J1": [-19.6, 99], "SW1": [-19.6, 99]}, outline=[[P[i], P[(i + 1) % len(P)]] for i in range(len(P))]), open(sys.argv[1], "w"))

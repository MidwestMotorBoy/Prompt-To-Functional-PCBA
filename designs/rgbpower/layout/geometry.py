"""geometry.py <out.json>: every coordinate of the rgbpower board. 50 mm wide, 49.0 mm deep with the 42.6 mm wide front tab, y down, mm. USB-C sits on the
top edge, power runs down the middle and leaves through the springs and posts at the bottom edge. Top copper: 20 V. Bottom: ground.
"""
import sys, json, math, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbedge"))
from side import side_live, EDGE, TABW, NOTCHES, POST
place, zones, vias, texts, T_ = {}, [], [], [], []
B = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
def Z(net, pri, pts, layer="F.Cu", **k): zones.append(dict(net=net, layer=layer, pri=pri, pts=pts, **k))
def tr(net, w, *pts, layer="F.Cu"): T_.append(dict(net=net, w=w, layer=layer, pts=list(pts)))
def via(net, *pts, d=0.6):
    for p in pts: vias.append((net, p[0], p[1], d))
def gv(a, *pts, w=.6):                    # pad to ground vias
    for p in pts: via("GND", p); tr("GND", w, a, p)
Z("GND", 0, [[-24.4, -19.4], [24.4, -19.4], [24.4, 20.9], [20.7, 20.9], [20.7, 28.4], [-20.7, 28.4], [-20.7, 20.9], [-24.4, 20.9]], layer="B.Cu")
Z("GND", 0, [[-24.4, -19.4], [24.4, -19.4], [24.4, 20.9], [20.7, 20.9], [20.7, 28.4], [-20.7, 28.4], [-20.7, 20.9], [-24.4, 20.9]])                                      # ground also fills what is left on top
via("GND", *[(x, y) for x in (-23, 23) for y in (-9, -3, 3, 9)], (-19, 3), (20, -1), (13, -4), (13, -10))

# ---- USB-C: mouth 0.5 mm past the top edge
U = (-6, -17.1); place["J1"] = (*U, 180)
Z("20V", 10, [[-14, -10.4], [-7.95, -10.4], [-7.95, -13.5], [-7.1, -13.5], [-7.1, -10.95], [-4.9, -10.95], [-4.9, -13.5], [-4.05, -13.5], [-4.05, -9.4], [5.3, -9.4], [5.3, -11.2], [7.3, -11.2], [7.3, -8.6], [6, -7.2], [3.9, -7.2], [3.9, -4.5],
  [-3.3, -4.5], [-3.3, -7.2], [-11, -7.2], [-11, -5.4], [-14, -5.4]])
Z("GND", 12, B(-11.6, -15.9, -8.3, -10.75)); via("GND", (-11, -11.2), (-10.3, -11.2), (-11, -12), (-9.55, -11.2))
Z("GND", 12, B(-3.7, -15.9, -0.7, -10.9)); via("GND", (-2.55, -11.25), (-1.75, -11.25))
place["D1"] = (-12.5, -4.5, -90); gv((-12.5, -2.35), (-13.2, -.4), (-12.5, -.4), (-11.8, -.4), w=.8)
place["R1"] = (-14.9, -10, 180); place["D2"] = (-18.1, -10, 0); tr("LED_USB", .3, (-15.7, -10), (-17.3, -10)); gv((-18.9, -10), (-20.3, -10))

# ---- U1 asks for 20 V: turned so its CC pins face the connector
O = (3.5, -13.8); place["U1"] = (*O, 180); pin = lambda n: (O[0] + 2.7, O[1] + 2 - (n - 1)) if n < 6 else (O[0] - 2.7, O[1] - 2 + (n - 6))
c1, c2 = (-5.5, -11.6), (-6.5, -11.6); e1, e2 = (-.3, -14.8), (-.3, -16.0)
via("CC1", c1, e1, d=.5); via("CC2", c2, e2, d=.5); tr("CC1", .25, (-5.5, -13), c1); tr("CC2", .25, (-6.5, -13), c2)
tr("CC1", .25, c1, (-3.9, -10.0), (-1.0, -10.0), (-.45, -10.55), (-.45, -14.6), (-.3, -14.8), layer="B.Cu"); tr("CC2", .25, c2, (-4.3, -9.4), (-.7, -9.4), (.2, -10.3), (.3, -10.4), (.3, -15.4), e2, layer="B.Cu")
tr("CC1", .25, e1, pin(7)); tr("CC2", .25, e2, pin(6))
tr("20V", .25, pin(8), (2.08, -13.8), (2.08, -9.2)); tr("20V", .5, pin(1), (6.2, -10.6))
place["R2"] = (-.9, -10.2, 180); tr("PD_CFG", .25, pin(9), (-.45, -12.8), (-.45, -11.0), (-.1, -10.2)); tr("GND", .4, (-1.7, -10.2), (-1.75, -11.25)); tr("PD_DPDM", .25, pin(4), pin(5))
place["C3"] = (7.6, -9.4, 0); gv((8.4, -9.4), (8.4, -8.0))

# ---- input capacitors, 20 V out
place["C1"] = (4.6, -5.7, 0); gv((6.08, -5.7), (7.5, -5.2), (7.5, -6.1)); place["C2"] = (-3.6, -5.5, 180); gv((-4.4, -5.5), (-5.8, -5.5))
Z("20V", 11, [[-2, -6.5], [3.2, -6.5], [3.2, 4.3], [17.6, 4.3], [17.6, 13], [-17.6, 13], [-17.6, 4.3], [-2, 4.3]])
place["TP2"] = (-8.0, 7.0, 0); place["TP3"] = (20.5, 8.0, 0); gv((20.5, 8.0), (20.5, 6.2))

# ---- the contacts, as on a park: r = 50.0 is the front edge, at y = 29.0
DY = -21.0; ZL = Z
def Z(net, pri, *polys, layer="F.Cu"):
    for q in polys: ZL(net, pri + zones_n(net), [[x, y] for x, y in q.exterior.coords[:-1]], layer)
def zones_n(net): return sum(z["net"] == net and z["pri"] > 19 for z in zones)          # overlapping zones of one net need different priorities
def gnd(a, *pts, w=.4, d=.5):
    for p in pts: via("GND", p, d=d); tr("GND", w, a, p)
side_live(1, 0, lambda t, r: (t, r + DY), globals())
texts[:] = [("PARK", *q[1:]) if q[0] == "SIDE 1" else q for q in texts]
texts += [("RGBPOWER REV K", -14, 5.0, 1.2), ("NO FUSE: 45 W CHARGER AT MOST", -11.0, 1.6, .8), ("USB", -18.1, -8.4, .9), ("USB-C 20V", -12.9, -15.9, .9, 90), ("20V", -5.6, 7.0, .9), ("GND", 20.5, 9.9, .9),
  ("USB-C CHARGER WITH 20 V, 45 W AT MOST", 0, -3, 1.2, 0, 1), ("FOR PARK BOARDS ONLY", 0, 0, 1.2, 0, 1)]
F_, N0 = EDGE + DY, POST + DY
P = [(-25, -20), (25, -20), (25, 21.5), (TABW, 21.5), (TABW, F_)]; O_ = [[P[i], P[i + 1]] for i in range(4)]; at = (TABW, F_)
for t in sorted(NOTCHES, reverse=True):                             # a 3 mm notch for the stub of each post
    O_ += [[at, (t + 1.5, F_)], [(t + 1.5, F_), (t + 1.5, N0)], [(t + 1.5, N0), (t, N0 - 1.5), (t - 1.5, N0)], [(t - 1.5, N0), (t - 1.5, F_)]]; at = (t - 1.5, F_)
Q_ = [at, (-TABW, F_), (-TABW, 21.5), (-25, 21.5), (-25, -20)]; O_ += [[Q_[i], Q_[i + 1]] for i in range(4)]
json.dump(dict(place=place, zones=zones, vias=vias, tracks=T_, texts=texts, refs={"U1": (3.5, -18.4)}, show=["U1"], holes={f"H{i + 1}": (x, y) for i, (x, y) in enumerate(((-21, -16), (21, -16), (-21, 16), (21, 16)))},
  silk_y={"J1": [-19.6, 99]}, outline=O_), open(sys.argv[1], "w"))

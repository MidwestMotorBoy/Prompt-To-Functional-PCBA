"""geometry.py <out.json>: every coordinate of the rgbedge contact board, 54 x 12 mm. Origin: middle, y down, mm, seen from inside the tile (parts side, "top").
The other side faces the neighbour and holds the contacts, so a contact at +x seen from outside is at -x here. Parts stay within x +-22: the clips press on the ends."""
import sys, json
place, zones, vias, texts, T_ = {}, [], [], [], []
B = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
def Z(net, pri, pts, layer="F.Cu", **k): zones.append(dict(net=net, layer=layer, pri=pri, pts=pts, **k))
def tr(net, w, *pts, layer="F.Cu"): T_.append(dict(net=net, w=w, layer=layer, pts=list(pts)))
def via(net, *pts, d=0.6):
    for p in pts: vias.append((net, p[0], p[1], d))
def gv(a, *pts, w=.4):
    for p in pts: via("GND", p); tr("GND", w, a, p)
for l in ("F.Cu", "B.Cu"): Z("GND", 0, B(-26.45, -5.45, 26.45, 5.45), l)
via("GND", (24.5, -4), (24.5, 4), (-24.5, 4), (18.5, -4.6), (21.3, -4.4), (-8.6, -3.6), (8.6, -3.6))

# ---- contacts, on the outer face
for k, d in enumerate((4, 8, 12, 16, 20, 24), 1): place[f"P{k}"] = (-d, 0, 0, 1); place[f"TP{k}"] = (d, 0, 0, 1)
Z("15V_EDGE", 10, [[-21.4, -1.45], [-14.6, -1.45], [-14.6, 1.9], [14.4, 1.9], [14.4, -1.6], [21.6, -1.6], [21.6, 5.45], [-21.4, 5.45]], "B.Cu")
tr("DATA", .3, (-4, 0), (4, 0), layer="B.Cu"); tr("DATA", .3, (0, 0), (0, -2.45), layer="B.Cu"); via("DATA", (0, -2.45)); tr("DATA", .4, (0, -1), (0, -2.45))

# ---- cable plug
place["J1"] = (0, .5, 0)
for x in (-4, -2, 2, 4): tr("GND", .9, (x, -1), (x, -3.2)); via("GND", (x, -2.45), (x, -3.25))
Z("15V", 10, [[-6.6, 2.6], [-5.4, 2.6], [-5.4, 4.05], [5.4, 4.05], [5.4, .45], [10.05, .45], [10.05, -3.2], [11.5, -3.2], [11.5, .45], [12.7, .45], [12.7, 3.95], [10.2, 3.95], [10.2, 5.45], [-6.6, 5.45]])

# ---- 15 V switch
place["Q1"] = (14, 2.65, 0); place["R6"] = (11.7, -.95, 0); place["C2"] = (15.3, -1.0, 0); place["Q4"] = (12.6, -3.5, 0); place["R5"] = (15.9, -3.9, 90); place["R8"] = (20.5, -1.5, 0)
Z("15V_EDGE", 10, [[15.65, -1.7], [20.2, -1.7], [20.2, .3], [21.6, .3], [21.6, 5.45], [15.3, 5.45], [15.3, .2], [15.65, .2]])
via("15V_EDGE", *[(x, y) for x in (18.4, 19.6, 20.8) for y in (2.1, 3.1, 4.1, 5.0)]); gv((21.32, -1.5), (22.3, -2.4))
g = 13.54; tr("GATE", .3, (11.52, 4.555), (13.2, 4.555), (g, 4.2), (g, -3.5)); tr("GATE", .3, (12.52, -.95), (14.48, -1.0)); tr("GATE", .3, (g, -2.2), (15.0, -2.2), (15.9, -3.08))

# ---- neighbour there?
place["D1"] = (-20.3, -4.6, 0); gv((-19.25, -4.6), (-18.1, -4.6)); place["R1"] = (-21.1, 3.4, 90); place["R9"] = (-18.9, -2.4, 0); place["Q2"] = (-15.3, -2.4, 180)
tr("DETECT", .3, (-24, 0), (-24, -2.6), layer="B.Cu"); via("DETECT", (-24, -2.6)); tr("DETECT", .3, (-24, -2.6), (-22, -4.6), (-21.35, -4.6), (-21.35, 2.4)); tr("DETECT", .3, (-21.35, -2.4), (-19.72, -2.4))
tr("DET_G", .25, (-18.08, -2.4), (-14.46, -2.4))
gv((-16.14, -3.05), (-16.7, -3.9), w=.25)
# ---- hold and timer
y1, y2 = -4.45, -5.2
place["R7"] = (-11.2, -3.6, 90); tr("HOLD", .25, (-14.46, -3.05), (-13.06, y1), (11.66, y1)); tr("15V", .3, (-11.2, -2.78), (-11.2, 5.2))
place["C1"] = (-18.2, .1, 0); place["R2"] = (-19.5, 3.4, 90); place["R3"] = (-17.9, 3.4, -90); place["R4"] = (-16.3, 3.4, 90); place["Q3"] = (-13.3, 2.9, 180)
tr("TIMER", .25, (-16.14, -1.75), (-16.7, -1.25), (-18.4, -1.25), (-19.15, -.5), (-19.15, .1)); tr("TIMER", .25, (-19.15, .1), (-19.5, 1.2), (-19.5, 2.58), (-17.9, 2.58))
tr("TIMER_G", .25, (-17.9, 4.22), (-12.73, 4.22), (-12.36, 3.85)); tr("15V", .3, (-21.1, 4.22), (-21.1, 5.2), (-6, 5.2)); tr("15V", .3, (-19.5, 4.22), (-19.5, 5.2))
gv((-14.46, -1.75), (-13.4, -1.75), w=.3); tr("GND", .3, (-17.25, .1), (-15.6, .1), (-14.46, -1.0), (-14.46, -1.75)); tr("GND", .3, (-16.3, 2.58), (-16.3, .1)); via("GND", (-12.3, 1.45), d=.5); tr("GND", .3, (-12.36, 1.95), (-12.3, 1.45))
a, b = (-12.4, -3.5), (-12.4, y2); via("GATE_ON", a, b, d=.5); tr("GATE_ON", .25, (-14.24, 2.9), (-14.24, 1.2), (-12.4, -.64), a); tr("GATE_ON", .25, a, b, layer="B.Cu"); tr("GATE_ON", .25, b, (15.42, y2), (15.9, -4.72))
for d, n, m in ((4, "DATA", "DATA"), (8, "GND", "GND"), (12, "GND", "GND"), (16, "15V", "15V"), (20, "15V", "15V"), (24, "DET", "GND")): texts += [(n, -d, -2.1 if d < 24 else 2.1, .8, 0, 1), (m, d, -2.1, .8, 0, 1)]
texts += [("RGBEDGE REV A", 0, -4.4, 1.0, 0, 1), ("THIS WAY UP", 14, -4.4, 1.0, 0, 1), ("INSIDE", 24, 0, .8, 90)]
P = [(-27, -6), (27, -6), (27, 6), (-27, 6)]
json.dump(dict(place=place, zones=zones, vias=vias, tracks=T_, texts=texts, refs={}, show=[], holes={}, silk_y={}, outline=[[P[i], P[(i + 1) % 4]] for i in range(4)]), open(sys.argv[1], "w"))

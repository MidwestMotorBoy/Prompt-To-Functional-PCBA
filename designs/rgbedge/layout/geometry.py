"""geometry.py <out.json>: every coordinate of the rgbedge contact board, 40 x 12 mm. Origin: middle, y down, mm, seen from outside the tile
(contacts side, "top"). The back holds only three wire pads, within the middle 13 mm. Top copper: 15 V strip along the upper edge, ground elsewhere."""
import sys, json
place, zones, vias, texts, T_ = {}, [], [], [], []
B = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
def Z(net, pri, pts, layer="F.Cu", **k): zones.append(dict(net=net, layer=layer, pri=pri, pts=pts, **k))
def tr(net, w, *pts, layer="F.Cu"): T_.append(dict(net=net, w=w, layer=layer, pts=list(pts)))
def via(net, *pts, d=0.6):
    for p in pts: vias.append((net, p[0], p[1], d))
for l in ("F.Cu", "B.Cu"): Z("GND", 0, B(-19.45, -5.45, 19.45, 5.45), l)
for k, d in enumerate((6, 11, 16), 1): place[f"P{k}"] = (d, 0, 0); place[f"TP{k}"] = (-d, 0, 0)
for k, x in ((1, -5), (2, 0), (3, 5)): place[f"W{k}"] = (x, 0, 0, "B")
Z("15V_EDGE", 10, [[-19.45, -5.45], [19.45, -5.45], [19.45, 2.5], [14, 2.5], [14, -2.7], [-13.6, -2.7], [-13.6, 2.5], [-19.45, 2.5]])
Z("15V_EDGE", 10, B(3.3, -5.45, 6.7, 2.2), "B.Cu"); via("15V_EDGE", *[(x, y) for x in (3.9, 5, 6.1) for y in (-4.7, -3.5)])
tr("DETECT", .4, (-11, 0), (-11, 3.2)); via("DETECT", (-11, 3.2)); tr("DETECT", .4, (-11, 3.2), (-5, 3.2), (-5, 0), layer="B.Cu")
place["R1"] = (-2.5, 1.3, 180); tr("HERE", .3, (11, 0), (11, 3.4), (-1.0, 3.4), (-1.99, 2.4), (-1.99, 1.3))
via("GND", *[(x, y) for x in (-1, 1) for y in (4.5,)], (-2.5, -1.4), (0.3, 2.6), (8.5, 0), (8.5, 4.6), (13, 0), (13, 4.2), (-8.4, 0), (-8.4, 4.6), (-13, 4.2), (17.5, 4.2), (-17.5, 4.2))
for n, x in (("DET", -5), ("GND", 0), ("15V", 5)): texts.append((n, x, 3.05 if n != "DET" else -3.2, 1.0, 0, 1))
texts += [("RGBEDGE C", -13.2, -3.6, 1.0, 0, 1), ("THIS UP", 13, -3.6, 1.0, 0, 1), ("INSIDE", 13, 1.9, 1.0, 0, 1)]
P = [(-20, -6), (20, -6), (20, 6), (-20, 6)]
json.dump(dict(place=place, zones=zones, vias=vias, tracks=T_, texts=texts, refs={}, show=[], holes={}, silk_y={}, outline=[[P[i], P[(i + 1) % 4]] for i in range(4)]), open(sys.argv[1], "w"))

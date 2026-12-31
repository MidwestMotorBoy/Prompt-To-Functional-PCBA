"""geometry.py <out.json>: every coordinate of the rgbedge contact board, 54 x 12 mm. Origin: middle, y down, mm, seen from outside the tile
(contacts side, "top"). The back holds only three wire pads, within the middle 14 mm. Top copper: 15 V strip along the upper edge, ground elsewhere."""
import sys, json
place, zones, vias, texts, T_ = {}, [], [], [], []
B = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
def Z(net, pri, pts, layer="F.Cu", **k): zones.append(dict(net=net, layer=layer, pri=pri, pts=pts, **k))
def tr(net, w, *pts, layer="F.Cu"): T_.append(dict(net=net, w=w, layer=layer, pts=list(pts)))
def via(net, *pts, d=0.6):
    for p in pts: vias.append((net, p[0], p[1], d))
for l in ("F.Cu", "B.Cu"): Z("GND", 0, B(-26.45, -5.45, 26.45, 5.45), l)
for k, d in enumerate((8, 16, 24), 1): place[f"P{k}"] = (d, 0, 0); place[f"TP{k}"] = (-d, 0, 0)
for k, x in ((1, -5), (2, 0), (3, 5)): place[f"W{k}"] = (x, 0, 0, "B")
Z("15V_EDGE", 10, [[-26.45, -5.45], [26.45, -5.45], [26.45, 3], [21.5, 3], [21.5, -2.7], [-21.4, -2.7], [-21.4, 3], [-26.45, 3]])
Z("15V_EDGE", 10, B(3.3, -5.45, 6.7, 2.2), "B.Cu"); via("15V_EDGE", *[(x, y) for x in (3.9, 5, 6.1) for y in (-4.7, -3.5)])
tr("DETECT", .4, (-16, 0), (-16, 3.6)); via("DETECT", (-16, 3.6)); tr("DETECT", .4, (-16, 3.6), (-5, 3.6), (-5, 0), layer="B.Cu")
place["R1"] = (1.5, 1.3, 180); tr("HERE", .3, (16, 0), (16, 2.7), (2.01, 2.7), (2.01, 1.3))
via("GND", *[(x, y) for x in (-1, 1) for y in (4.3,)], (-3, 1.5), (-2.2, -1.2), (12, 0), (12, 4), (20, 0), (20, 4), (-12, 0), (-12, 4.8), (-20.3, 4), (-20, -1.5), (8, 4.2), (-8, 4.6), (24, 4.4), (-24, 4.4))
for n, x in (("DET", -5), ("GND", 0), ("15V", 5)): texts.append((n, x, 3.05 if n != "DET" else -3.2, 1.0, 0, 1))
texts += [("RGBEDGE REV B", -16, -3.6, 1.0, 0, 1), ("THIS WAY UP", 15.5, -3.6, 1.0, 0, 1), ("INSIDE", 15.5, 0, 1.0, 0, 1)]
P = [(-27, -6), (27, -6), (27, 6), (-27, 6)]
json.dump(dict(place=place, zones=zones, vias=vias, tracks=T_, texts=texts, refs={}, show=[], holes={}, silk_y={}, outline=[[P[i], P[(i + 1) % 4]] for i in range(4)]), open(sys.argv[1], "w"))

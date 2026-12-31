"""film.py: the 0.2 mm polyimide sheet between two boards, two per transformer. Writes out/film.dxf (mm, seen from above, y up) and checks it against the copper of geom.json.
Facing sides are L4 of the upper board and L1 of the lower one: both mains copper, but at different places in the winding, so up to the full 390 V lies between them."""
import json
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union as U
G = json.load(open("geom.json")); g = lambda l, n: U([Polygon(p[0], p[1:]) for p in G["cu"][l][n]])
legs = [box(-5.1, -25.4, 5.1, 25.4), box(26.9, -25.4, 32, 25.4), box(-32, -25.4, -26.9, 25.4)]; C = -76.5              # core legs, nominal
small = [box(-10.15, C - 3.2, 10.15, C + 3.2), box(-10.15, C + 12.7, 10.15, C + 15.9), box(-10.15, C - 20, 10.15, C - 12.7)]
F = box(-36, -91.5, 36, 46.5).difference(U([l.buffer(.2, join_style=2) for l in legs] + [l.buffer(.15, join_style=2) for l in small] + [Point(s * 33.2, -40).buffer(1.9) for s in (1, -1)]))
A, B = g("4", "PRI"), g("1", "PRI"); S = U([g("1", "SEC"), g("4", "SEC")]); P2 = box(-36, -100, -22, -60); P1 = box(19.5, -100, 36, -84)      # there both sides are the same pin
print("faces with different voltage, not under the film: %.1f mm2" % (A.intersection(B).difference(F).difference(U([P1, P2])).area))
edge = F.exterior.union(U([i for i in F.interiors]))
a, b = A.difference(U([P1, P2])), B.difference(U([P1, P2])); m = [edge.interpolate(k * .5) for k in range(int(edge.length * 2))]
w = min((a.distance(q) + b.distance(q), round(q.x, 1), round(q.y, 1)) for q in m)
outer = min((a.distance(q) + b.distance(q), round(q.x, 1), round(q.y, 1)) for q in m if abs(q.x) > 26); print("round the film's edge: %.2f mm at %s (all), %.2f mm at %s (outer turns, up to about 340 V)" % (w[0], w[1:], outer[0], outer[1:]))
print("film to output copper %.2f mm, mains to output across the gap %.2f mm" % (F.distance(S), min(A.distance(g("1", "SEC")), B.distance(g("4", "SEC")))))
L = ["0\nSECTION\n2\nHEADER\n9\n$INSUNITS\n70\n4\n0\nENDSEC\n0\nSECTION\n2\nENTITIES"]
for r in [F.exterior, *F.interiors]:
    L.append("0\nPOLYLINE\n8\nCUT\n66\n1\n70\n1"); L += ["0\nVERTEX\n8\nCUT\n10\n%.3f\n20\n%.3f" % c for c in list(r.coords)[:-1]]; L.append("0\nSEQEND")
open("out/film.dxf", "w").write("\n".join(L) + "\n0\nENDSEC\n0\nEOF\n")
json.dump([list(map(list, r.coords)) for r in [F.exterior, *F.interiors]], open("out/film.json", "w"))

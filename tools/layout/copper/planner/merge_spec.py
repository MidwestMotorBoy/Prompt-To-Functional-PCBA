#!/usr/bin/env python3
"""merge_spec.py <spec.json> [out.json]: pours of one net on one layer at one priority that touch become one pour.
split_spec.py writes one zone per outline; ortho.py then moves each outline by itself (up to --grow mm outward) and
hand copper is drawn over planned pours, so neighbours of the same net can come to overlap. KiCad reports that as
zones_intersect. Last step before write_copper.py. Pours that touch no other are left exactly as they are.
Writes in place if no out path."""
import json, sys
from shapely import make_valid
from shapely.geometry import Polygon
from shapely.ops import unary_union
s = json.load(open(sys.argv[1])); out = []; n0 = len(s["zones"])
def geom(z): return unary_union([make_valid(Polygon(p["ring"], p.get("holes", []))) for p in z["polys"]])
def pts(r): return [[round(x, 4), round(y, 4)] for x, y in r.coords[:-1]]
for z in s["zones"]:
    k = (z["net"], z["layer"], z["priority"]); g = geom(z); hit = [o for o in out if o[0] == k and o[1].intersects(g)]
    if hit:
        u = unary_union([g] + [o[1] for o in hit])
        if u.geom_type != "Polygon": u = u.buffer(0.01, join_style=2)       # they meet at a point only: give the joint some width
        if u.geom_type != "Polygon": out.append([k, g, z]); continue        # still in pieces: leave them, the DRC will say
        zs = [o[2] for o in hit] + [z]; first = hit[0]
        first[1] = u; first[2] = dict(zs[0], soft=all(q.get("soft") for q in zs), kinds=sorted({c for q in zs for c in q["kinds"]}), area_mm2=round(u.area, 2),
                                      polys=[dict(ring=pts(u.exterior), holes=[pts(h) for h in u.interiors])])
        out = [o for o in out if o is first or not any(o is h for h in hit)]
    else: out.append([k, g, z])
s["zones"] = [o[2] for o in out]
json.dump(s, open(sys.argv[2] if len(sys.argv) > 2 else sys.argv[1], "w"))
print(f"merge_spec: {n0} zones -> {len(out)}, touching pours of one net joined")

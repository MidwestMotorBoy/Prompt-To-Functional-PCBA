"""short_check.py <items.json from copper_items.py> [spacing mm, default 0.2]: looks for shorted turns on the FINISHED board. Exit 1 on a fault.

A winding drawn as a net-tie footprint is invisible to KiCad's rule check: a pour of the tab's own net may run across the slit of
the turn next to it and nobody complains. A turn that is bridged becomes a closed ring round a leg of the core. So:
1. per layer, all copper is joined and grown by half the spacing; no hole in it may enclose only some of a core's legs;
2. the same for every net seen through all layers at once;
3. a pour, track or via may only touch a turn if its net has a tab of that part on that layer."""
import sys, json
from collections import defaultdict
from shapely import make_valid
from shapely.geometry import Polygon
from shapely.ops import unary_union
D = json.load(open(sys.argv[1])); sp = float(sys.argv[2]) if len(sys.argv) > 2 else .2; bad = []
G = [(l, k, n, r, make_valid(unary_union([Polygon(p[0], p[1:]) for p in ps if len(p[0]) > 2]))) for l, k, n, r, ps in D["items"]]
turns = defaultdict(list)
for l, k, n, r, g in G:
    if k == "turn": turns[r].append((l, g))
slots = [Polygon(s) for s in D["slots"]]; legs = {r: [s for s in slots if s.distance(unary_union([g for _, g in t])) < .6] for r, t in turns.items()}
def rings(g, where):
    for p in getattr(g, "geoms", [g]):
        for i in getattr(p, "interiors", []):
            h = Polygon(i).buffer(sp)                      # undo the growth, and a little more
            for r, s in legs.items():
                k = [q for q in s if h.contains(q.centroid)]
                if 0 < len(k) < len(s): bad.append("%s: %s closes a ring round %d of the %d slots of %s, or leaves less than %.2f mm" % (where, "copper", len(k), len(s), r, sp))
for l in dict.fromkeys(g[0] for g in G): rings(unary_union([g.buffer(sp / 2 - .001, 4) for m, k, n, r, g in G if m == l]), l)
for n in {g[2] for g in G if g[2]}: rings(unary_union([g.buffer(.001) for l, k, m, r, g in G if m == n]), "net " + n)
for r, t in turns.items():
    for l, w in t:
        own = {n for m, k, n, q, g in G if m == l and k == "pad" and q.split(".")[0] == r and g.intersects(w)}
        for m, k, n, q, g in G:
            if m == l and k not in ("turn",) and q.split(".")[0] != r and n not in own and g.distance(w) < sp - .002: bad.append("%s: %s of %s is %.3f mm from the winding of %s" % (l, k, n or q, g.distance(w), r))
print("legs found:", {r: len(s) for r, s in legs.items()}); [print("SHORT CHECK:", b) for b in dict.fromkeys(bad)]; print("short check:", "FAIL" if bad else "pass"); sys.exit(1 if bad else 0)

"""viaout.py <spec.json> <bare.json>      planner step (SPEC_STEPS, after the hand copper): vias out of small pads
Every planner via whose hole sits in a small SMD pad (helpers/viapad.py) moves beside the pad, with a short track from
the pad on 0/45/90 degrees. The new spot keeps the clearance to other nets' pads, tracks and vias, the hole spacing to
every hole, and 0.4 mm to the board edge; the nearest one wins. A via with no legal spot within REACH stays and is
listed. Vias written in copper.txt (locked) are the agent's: they are listed, not moved. The step is
on for every board (env.sh SPEC_STEPS; SPEC_STEPS= in
plan.env or the pack turns it off, and the planner's vias stay in the pads).
Clearances come from the board's net classes and rules (bare.kicad_pro / .kicad_dru, tools/copper/clearance.py).
Env: VIAOUT_CLR 0.15, VIAOUT_REACH 1.6 (mm, pad centre to via), VIAOUT_W 0.3 (track; 0.2 where that has no room), VIAOUT_AVOID=<routes.json>: routes
to keep clear of, for a board that is already routed and will be routed again with --keep."""
import json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "helpers"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "copper"))
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree
from viapad import NEAR, pad_shapes, scan
E = lambda k, d: float(os.environ.get(k, d))
HOLE_GAP, PAD_HOLE_GAP = 0.25, 0.45        # via to via; to a plated or bare hole of 0.5 mm and more


def fix(S, D, clr=0.15, reach=1.6, w=0.3, routes=None, rules=None):
    """Moves the vias in S in place; returns (moved, stuck, hand) as lists of text"""
    lay = D["layers"]; copper = []; holes = []        # copper: (net, layer or "*" = all, shape, is a pad)
    memo = {}
    def need(a, b, pad=False):          # the clearance between two nets
        if rules is None or not a or not b: return clr
        k = (a, b, pad)
        if k not in memo: memo[k] = max(clr, rules.clr(a, b, False, pad))
        return memo[k]
    far = max(clr, rules.max if rules else 0)
    for p in D["pads"]:
        d = p.get("drill") or 0; d = max(d) if isinstance(d, (list, tuple)) else d
        if d: holes.append((p["x"], p["y"], d))
        for L, g in pad_shapes(p).items(): copper.append((None if p.get("npth") else p["net"], L, g, True))
        if p.get("npth") and d: copper.append((None, "*", Point(p["x"], p["y"]).buffer(d / 2 + 0.05), True))
    for t in S["tracks"]: copper.append((t["net"], t["layer"], LineString([t["a"], t["b"]]).buffer(t["w"] / 2), False))
    for r in (routes or {}).get("routes", []):
        for i in r["items"]:
            if i[0] == "T": copper.append((r["net"], lay[i[1]], LineString([(i[2], i[3]), (i[4], i[5])]).buffer(i[6] / 2), False))
            else: copper.append((r["net"], "*", Point(i[2], i[3]).buffer(i[4] / 2), False)); holes.append((i[2], i[3], i[5]))
    for k in D.get("keepouts") or []:
        ring = k.get("ring") or (k.get("polys") or [{}])[0].get("ring")
        if ring: copper.append((None, "*", Polygon(ring).buffer(0), True))
    edge = [Polygon(o["ring"], o.get("holes") or []) for o in D["outline"]]
    tree = STRtree([c[2] for c in copper]); smd = [g for p in D["pads"] if not p.get("npth") for g in pad_shapes(p).values()]; ptree = STRtree(smd)
    def clear(net, L, g):
        return not any((copper[i][1] in ("*", L) or L == "*") and copper[i][0] != net and copper[i][2].distance(g) < need(net, copper[i][0], copper[i][3]) - 1e-6 for i in tree.query(g.buffer(far)))
    small, _ = scan(D["pads"], S["vias"]); by = {}
    for p, L, g, v, gap in small: by.setdefault(id(v), (v, []))[1].append((p, L, g))
    moved, stuck, hand = [], [], []; live = list(S["vias"])
    for v, hit in sorted(by.values(), key=lambda b: min(h[2].area for h in b[1])):
        p, L, g = next((h for h in hit if h[0]["net"] == v["net"]), hit[0]); name = "%s.%s" % (p["ref"], p["num"])
        if v.get("locked"): hand.append(name); continue
        rv, rh = v["size"] / 2, v["drill"] / 2; x0, y0, x1, y1 = g.bounds; best = None; rest = [q for q in live if q is not v]
        for u in sorted({w, min(w, 0.2)}, reverse=True):      # a thinner track where the full width has no room
            if best: break
            sx = max(0.0, (x1 - x0) / 2 - u / 2); sy = max(0.0, (y1 - y0) / 2 - u / 2)
            for fx in (0, -1, 1):
                for fy in (0, -1, 1):
                    a = (p["x"] + fx * sx, p["y"] + fy * sy)
                    if not g.contains(Point(a)): continue
                    for k in range(8):
                        dx, dy = math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)
                        for n in range(4, int(reach / 0.05) + 1):
                            x, y = round(a[0] + dx * n * 0.05, 3), round(a[1] + dy * n * 0.05, 3); c = Point(x, y); dist = g.distance(c) + 0.02 * (abs(fx) + abs(fy))
                            if best and dist >= best[0]: continue
                            if math.hypot(x - p["x"], y - p["y"]) > reach + max(sx, sy): break
                            if any(smd[i].distance(c) < rh + NEAR for i in ptree.query(c.buffer(rh + NEAR))): continue
                            if not any(e.contains(c) and e.exterior.distance(c) >= rv + 0.4 and all(LineString(h).distance(c) >= rv + 0.4 for h in e.interiors) for e in edge): continue
                            if any(math.hypot(x - q["x"], y - q["y"]) < rh + q["drill"] / 2 + HOLE_GAP or (q["net"] != v["net"] and math.hypot(x - q["x"], y - q["y"]) < rv + q["size"] / 2 + need(v["net"], q["net"])) for q in rest): continue
                            if any(math.hypot(x - hx, y - hy) < rh + hd / 2 + (PAD_HOLE_GAP if hd >= 0.5 else HOLE_GAP) for hx, hy, hd in holes): continue
                            tr = LineString([a, (x, y)]).buffer(u / 2)
                            if not clear(v["net"], "*", c.buffer(rv)) or not clear(v["net"], L, tr): continue
                            if any(q["net"] != v["net"] and tr.distance(Point(q["x"], q["y"])) < q["size"] / 2 + need(v["net"], q["net"]) for q in rest): continue
                            best = (dist, x, y, a, u); break
        if not best: stuck.append(name); continue
        _, x, y, a, u = best; v["x"], v["y"] = x, y; v.pop("link", None)
        t = dict(net=v["net"], layer=L, a=[round(a[0], 4), round(a[1], 4)], b=[x, y], w=u, locked=True); S["tracks"].append(t)
        copper.append((v["net"], L, LineString([a, (x, y)]).buffer(u / 2), False)); tree = STRtree([c[2] for c in copper])
        for q, L2, g2 in hit:        # another pad of the same net that lost the via (a USB-C ground pair shares one)
            if q is not p and q["net"] == v["net"] and not g2.intersects(g): moved.append("%s.%s (was shared, check it is joined)" % (q["ref"], q["num"]))
        moved.append(name)
    return moved, stuck, hand


if __name__ == "__main__":
    S, D = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])); f = os.environ.get("VIAOUT_AVOID")
    if f and not os.path.exists(f): sys.exit("viaout: no VIAOUT_AVOID file %s" % f)
    import clearance
    C = clearance.of_board(os.path.splitext(sys.argv[2])[0], sorted({p["net"] for p in D["pads"] if p["net"]}))
    m, s, h = fix(S, D, E("VIAOUT_CLR", 0.15), E("VIAOUT_REACH", 1.6), E("VIAOUT_W", 0.3), json.load(open(f)) if f else None, C)
    json.dump(S, open(sys.argv[1], "w")); print("viaout " + json.dumps(dict(moved=m, no_room=s, hand_copper=h)))

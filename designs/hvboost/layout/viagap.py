"""viagap.py spec.json bare.json   (a SPEC_STEPS step of the layout kit, named in plan.env; runs after the hand copper)
The planner sets its ground and supply drops inside the pads they serve (on an earlier kit 0.05 mm beside them): an open
hole there takes the solder of a small joint. This moves each via that is in, or closer than GAP (hole edge to pad edge)
to, a pad of up to 3 mm2 to the nearest free spot GAP or more outside the pad, and joins it to the pad with a 0.3 mm track.
(Copy of designs/sensor/layout/viagap.py with this board's outline and voltage spacing.)
It goes nowhere that would break the board's clearance to other copper, holes, keep-outs or the edge; what stays is listed."""
import sys, json, math
from shapely.geometry import Point, LineString, Polygon
from shapely.ops import unary_union
S = json.load(open(sys.argv[1])); B = json.load(open(sys.argv[2])); GAP, CLR, DR = 0.11, 0.16, 0.15
HV = {"HV", "HV_SW", "OUT1", "OUT2", "OVP_A"}; MID = {"FB_A", "FB_B", "BLD_M", "LED_HV_M", "MON_A", "MON_B"}
def clr(a, b): return 1.27 if {a, b} & HV else 0.66 if {a, b} & MID else CLR      # outer-layer spacing by voltage
def polys(rs): return unary_union([Polygon(r["ring"], r["holes"]) for r in rs])
pads = [(p, polys(p["shapes"][next(iter(p["shapes"]))])) for p in B["pads"] if p["shapes"]]
f_small = [(p, g) for p, g in pads if not p["drill"] and g.area <= 3.0]
keep = [polys(k["poly"]) for k in B["keepouts"]]
def bad(v, x, y, stub, pour):
    c = Point(x, y); n = v["net"]
    if any(p["net"] != n and (g.distance(c) < 0.225 + clr(p["net"], n) or g.distance(stub) < 0.15 + clr(p["net"], n)) for p, g in pads): return True
    if any(math.hypot(p["x"] - x, p["y"] - y) < p["drill"] / 2 + DR + 0.46 for p, g in pads if p["drill"]): return True
    if any(g.distance(c) < DR + GAP - 0.002 for p, g in f_small): return True
    if any(k.distance(c) < 0.25 for k in keep): return True
    if not (100.8 < x < 165.2 and 100.8 < y < 139.2): return True
    for t in S["tracks"]:
        if t["net"] == n: continue
        q = LineString([t["a"], t["b"]])
        if q.distance(c) < t["w"] / 2 + 0.225 + (CLR if t["layer"].startswith("In") else clr(t["net"], n)) or (t["layer"] == "F.Cu" and q.distance(stub) < t["w"] / 2 + 0.15 + clr(t["net"], n)): return True
    for w in S["vias"]:
        if w is v: continue
        d = math.hypot(w["x"] - x, w["y"] - y)
        if d < (0.52 if w["net"] == n else 0.45 + clr(w["net"], n)): return True
        if w["net"] != n and stub.distance(Point(w["x"], w["y"])) < 0.15 + 0.225 + clr(w["net"], n): return True
    if any(z["layer"] == "F.Cu" and z["net"] != n and z["net"] in HV and polys(z["polys"]).distance(c) < 0.225 + 1.27 for z in S["zones"]): return True
    if pour: return False
    for z in S["zones"]:                                    # hand and planner pours of other nets on top keep their shape
        if z["layer"] == "F.Cu" and z["net"] != n and polys(z["polys"]).distance(c) < 0.225 + 0.2: return True
    return False
moved, stay = 0, []
for v in S["vias"]:
    c = Point(v["x"], v["y"]); near = [(g.distance(c), p, g) for p, g in f_small if g.distance(c) < DR + GAP - 0.002]
    if not near: continue
    d0, p, g = min(near, key=lambda t: t[0])
    if p["net"] != v["net"]: stay.append((v["net"], v["x"], v["y"], p["ref"], "pad of another net")); continue
    core = g.buffer(-0.14); core = Point(g.centroid) if core.is_empty else core; ok = None
    for pour in (False, True):                              # second try: inside another net's pour, which then fills round it
        cand = []
        for r in (0.265, 0.30, 0.35, 0.42, 0.5):
            ring = g.buffer(r, 16).exterior; n = int(ring.length / 0.05)
            for k in range(n):
                q = ring.interpolate(k * ring.length / n); s = core if core.geom_type == "Point" else core.exterior.interpolate(core.exterior.project(q))
                L = math.hypot(q.x - s.x, q.y - s.y); skew = min(abs(q.x - s.x), abs(q.y - s.y))
                cand.append((round(L + 0.8 * min(skew, abs(abs(q.x - s.x) - abs(q.y - s.y))) + 0.3 * math.hypot(q.x - v["x"], q.y - v["y"]), 4), round(q.x, 3), round(q.y, 3), s))
        for _, x, y, s in sorted(cand, key=lambda c: c[:3]):
            if not bad(v, x, y, LineString([(s.x, s.y), (x, y)]), pour): ok = (x, y, s); break
        if ok: break
    if not ok: stay.append((v["net"], v["x"], v["y"], p["ref"], "no room")); continue
    x, y, s = ok
    for t in S["tracks"]:
        for e in ("a", "b"):
            if t["net"] == v["net"] and math.hypot(t[e][0] - v["x"], t[e][1] - v["y"]) < 0.02: t[e] = [x, y]
    v["x"], v["y"] = x, y; moved += 1
    S["tracks"].append(dict(net=v["net"], layer="F.Cu", a=[round(s.x, 3), round(s.y, 3)], b=[x, y], w=0.3))
json.dump(S, open(sys.argv[1], "w")); print("viagap: moved", moved, "left", stay)

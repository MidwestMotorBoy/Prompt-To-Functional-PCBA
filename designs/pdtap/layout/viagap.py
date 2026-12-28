"""viagap.py spec.json bare.json   (bare.kicad_pcb must lie beside bare.json; a SPEC_STEPS step of the layout kit, named in plan.env; runs after the hand copper)
The planner sets its ground and supply drops inside the pads they serve (on an earlier kit 0.05 mm beside them): an open
hole there takes the solder of a small joint. This moves each via that is in, or closer than GAP (hole edge to pad edge)
to, a pad of up to 3 mm2 to the nearest free spot GAP or more outside the pad, and joins it to the pad with a 0.3 mm track.
It goes nowhere that would break the board's clearance to other copper, holes, keep-outs or the edge; what stays is listed.
A slotted hole is taken at its full length: bare.json holds only a hole's smaller size, so the slots are read from the board file."""
import sys, json, math, re, os
from shapely.geometry import Point, LineString, Polygon
from shapely.ops import unary_union
S = json.load(open(sys.argv[1])); B = json.load(open(sys.argv[2])); GAP, CLR, DR = 0.11, 0.16, 0.15
def polys(rs): return unary_union([Polygon(r["ring"], r["holes"]) for r in rs])
pads = [(p, polys(p["shapes"][next(iter(p["shapes"]))])) for p in B["pads"] if p["shapes"]]
f_small = [(p, g) for p, g in pads if not p["drill"] and g.area <= 3.0]
keep = [polys(k["poly"]) for k in B["keepouts"]]
def blocks(t, head):                                         # each "(head ..." of the board file, whole; brackets in strings skipped
    for m in re.finditer(r"\(" + head + r"\s", t):
        d = 0
        for q in re.finditer(r'"(?:[^"\\]|\\.)*"|[()]', t[m.start():]):
            d += {"(": 1, ")": -1}.get(q.group(), 0)
            if d == 0: yield t[m.start():m.start() + q.end()]; break
def slots(path):                                             # [(centre line of the slot, its width)]; pad angles in the file are absolute
    out = []; at = r"\(at (-?[\d.]+) (-?[\d.]+)(?: (-?[\d.]+))?\)"
    for f in blocks(open(path, encoding="utf-8").read(), "footprint"):
        fx, fy, fa = (float(v or 0) for v in re.search(at, f).groups()); fa = math.radians(fa)
        for p in blocks(f, "pad"):
            m = re.search(r"\(drill oval ([\d.]+)(?: ([\d.]+))?", p)
            if not m: continue
            px, py, pa = (float(v or 0) for v in re.search(at, p).groups()); w = float(m[1]); h = float(m[2] or w); a = math.radians(pa)
            x, y = fx + px * math.cos(fa) + py * math.sin(fa), fy - px * math.sin(fa) + py * math.cos(fa); L = abs(w - h) / 2
            dx, dy = (L * math.cos(a), -L * math.sin(a)) if w > h else (L * math.sin(a), L * math.cos(a))
            out.append((LineString([(x - dx, y - dy), (x + dx, y + dy)]), min(w, h)))
    return out
SLOTS = slots(os.path.splitext(sys.argv[2])[0] + ".kicad_pcb")
def bad(v, x, y, stub, pour):
    c = Point(x, y); n = v["net"]
    if any(p["net"] != n and (g.distance(c) < 0.225 + CLR or g.distance(stub) < 0.15 + CLR) for p, g in pads): return True
    if any(math.hypot(p["x"] - x, p["y"] - y) < p["drill"] / 2 + DR + 0.46 for p, g in pads if p["drill"]): return True
    if any(l.distance(c) < w / 2 + DR + 0.46 for l, w in SLOTS): return True
    if any(g.distance(c) < DR + GAP - 0.002 for p, g in f_small): return True
    if any(k.distance(c) < 0.25 for k in keep): return True
    if not (100.6 < x < 157.4 and 100.6 < y < 135.4): return True
    for t in S["tracks"]:
        if t["net"] == n: continue
        q = LineString([t["a"], t["b"]])
        if q.distance(c) < t["w"] / 2 + 0.225 + CLR or (t["layer"] == "F.Cu" and q.distance(stub) < t["w"] / 2 + 0.15 + CLR): return True
    for w in S["vias"]:
        if w is v: continue
        d = math.hypot(w["x"] - x, w["y"] - y)
        if d < (0.52 if w["net"] == n else 0.45 + CLR): return True
        if w["net"] != n and stub.distance(Point(w["x"], w["y"])) < 0.15 + 0.225 + CLR: return True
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
json.dump(S, open(sys.argv[1], "w")); print("viagap: moved", moved, "left", stay, "slotted holes", len(SLOTS))

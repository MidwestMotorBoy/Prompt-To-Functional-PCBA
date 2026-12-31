"""ground_vias.py cu.e.json constraints.json out.json: one via of the net's own ground plane beside every surface ground pad, drawn before any signal is routed
(the plane is the shortest return, and the router then keeps clear of it). Chips: under the body first; two-pin parts: away from the other pin. Written for copper.py (board mm, offset taken off)."""
import json, math, sys
E = json.load(open(sys.argv[1])); C = json.load(open(sys.argv[2]))["nets"]; O = 100.0; G = ("GND", "PGND", "UGND"); R, W = .3, .4
hv = lambda n: (2.55 if C.get(n, {}).get("max_v", 0) > 100 else .65 if n in ("L_IN", "N") else .22)
def inside(q, x, y):
    c = False
    for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0: c = not c
    return c
def bd(b, x, y): return math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3]))
def sd(a, b, x, y):
    dx, dy = b[0] - a[0], b[1] - a[1]; L = dx * dx + dy * dy; t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / L)) if L else 0; return math.hypot(a[0] + t * dx - x, a[1] + t * dy - y)
plane = {n: [z["fill"] for z in E["zones"] if z["net"] == n and z["layer"] == "In1.Cu"] for n in G}
def polys(f): return [r["ring"] if isinstance(r, dict) else r for r in f]
def on_plane(n, x, y): return all(any(inside(q, x + a, y + b) for f in plane[n] for q in polys(f)) for a, b in ((.4, 0), (-.4, 0), (0, .4), (0, -.4)))
HARD = ("LEG_A", "LEG_C", "PFC_SW", "SEC_1", "SEC_2", "RECT_P")     # their copper stays whole: no ground via may push it back
hard = [r["ring"] if isinstance(r, dict) else r for z in E["zones"] if z["net"] in HARD and z["layer"] == "B.Cu" for r in z["outline"]]
flat = [z for z in E["zones"] if z["layer"] in ("F.Cu", "B.Cu")]; P = [p for p in E["pads"] if p.get("net") is not None]; cen = {}
for p in P: cen.setdefault(p["ref"], []).append(p)
cen = {r: (sum(p["x"] for p in q) / len(q), sum(p["y"] for p in q) / len(q), len(q)) for r, q in cen.items()}
V, T, bad = [], [], []; vias = [(v["x"], v["y"], v["size"] / 2, v["net"]) for v in E["vias"]]; segs = [(t["a"], t["b"], t["w"] / 2, t["net"], t["layer"]) for t in E["tracks"]]
def free(n, x, y, r, layers=None):                 # a disc of copper of net n
    if layers is None and any(inside(q, x, y) or any(sd(a, b, x, y) < r + 2.5 for a, b in zip(q, q[1:] + q[:1])) for q in hard): return False
    for p in P:
        thru = p["drill"][0] > 0
        if p["net"] == n and not (layers is None and bd(p["box"], x, y) < r + .1): continue
        if layers is not None and not thru and "F.Cu" not in layers: continue
        if bd(p["box"], x, y) < r + (.1 if p["net"] == n else hv(p["net"])): return False
    for vx, vy, vr, vn in vias:
        if math.hypot(vx - x, vy - y) < r + vr + (.0 if vn == n and layers else .25 if vn == n else hv(vn)): return False
    for a, b, w, tn, l in segs:
        if tn != n and (layers is None or l in layers) and sd(a, b, x, y) < r + w + hv(tn): return False
    for z in flat:
        if z["net"] != n and (layers is None or z["layer"] in layers) and any(inside(q, x, y) for q in polys(z["fill"])): return False
    return True
jobs = sorted([p for p in P if p["net"] in G and p["drill"][0] == 0], key=lambda p: (-cen[p["ref"]][2], p["ref"], p["num"]))
for p in jobs:
    n, x, y, b = p["net"], p["x"], p["y"], p["box"]
    if any(z["net"] == n and any(inside(q, x, y) for q in polys(z["fill"])) for z in flat if z["layer"] == "F.Cu"): continue    # sits in its own pour
    cx, cy, k = cen[p["ref"]]; best = None
    for i in range(16):
        a = i * math.pi / 8; ux, uy = math.cos(a), math.sin(a); e = min((b[2] - b[0]) / 2 / abs(ux) if abs(ux) > 1e-6 else 9, (b[3] - b[1]) / 2 / abs(uy) if abs(uy) > 1e-6 else 9)
        if i % 2: continue                              # 45 and 90 degrees only
        for d in (.42, .55, .7, .9, 1.2, 1.6, 2.1, 2.7, 3.4):
            vx, vy = round(x + ux * (e + d), 2), round(y + uy * (e + d), 2)
            out = ((vx - x) * (x - cx) + (vy - y) * (y - cy)) / (math.hypot(vx - x, vy - y) * (math.hypot(x - cx, y - cy) or 1))
            cost = d + (.5 * (1 + out) if k > 3 else .5 * (1 - out)) + (.15 if i % 4 else 0)
            if best and cost >= best[0]: continue
            if not on_plane(n, vx, vy) or not free(n, vx, vy, R): continue
            m = int((e + d) / .15) + 1
            if all(free(n, x + (vx - x) * j / m, y + (vy - y) * j / m, W / 2, ("F.Cu",)) for j in range(1, m + 1)): best = (cost, vx, vy)
    if not best: bad.append("%s.%s" % (p["ref"], p["num"])); continue
    V.append((n, round(best[1] - O, 2), round(best[2] - O, 2))); T.append((n, W, round(x - O, 3), round(y - O, 3), V[-1][1], V[-1][2])); vias.append((best[1], best[2], R, n)); segs.append(((x, y), (best[1], best[2]), W / 2, n, "F.Cu"))
json.dump({"vias": V, "tracks": T}, open(sys.argv[3], "w")); print("ground vias: %d placed, %d in a pour, no room for: %s" % (len(V), len(jobs) - len(V) - len(bad), bad))

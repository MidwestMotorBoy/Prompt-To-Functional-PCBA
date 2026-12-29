"""viaout.py <cu.e.json> : for each ground via whose hole is in (or within 0.05 mm of) an SMD pad under 4 mm2, print copper.txt
lines that take it off and put one beside the pad with a short track. An open hole in a small pad drains the solder."""
import json, sys, math
d = json.load(open(sys.argv[1])); pads, vias, tr = d["pads"], d["vias"], d["tracks"]
smd = lambda p: not any(p["drill"]) and not p["npth"]
def dbox(b, x, y): return math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3]))
def dseg(a, b, x, y):
    l = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2; t = 0 if l == 0 else max(0, min(1, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / l))
    return math.hypot(a[0] + t * (b[0] - a[0]) - x, a[1] + t * (b[1] - a[1]) - y)
small = [p for p in pads if smd(p) and "F.Cu" in p["shapes"] and (p["box"][2] - p["box"][0]) * (p["box"][3] - p["box"][1]) < 4]
new = []
def ok(x, y, own):
    if not (100.8 < x < 179.2 and 100.8 < y < 141.4): return 0
    for p in pads:
        g = dbox(p["box"], x, y)
        if smd(p):
            if p["net"] == "GND" or p is own:
                if g < .2: return 0
            elif g < .225 + .17: return 0
        elif g < .15 + .3 or (p["net"] != "GND" and g < .4): return 0
    for t in tr:
        if t["net"] != "GND" and dseg(t["a"], t["b"], x, y) < t["w"] / 2 + .225 + (.2 if "USB" not in t["net"] else .3): return 0
    for v in vias:
        if (v["x"], v["y"]) not in gone and math.hypot(v["x"] - x, v["y"] - y) < (.55 if v["net"] == "GND" else .7): return 0
    return all(math.hypot(a - x, b - y) >= .55 for a, b in new)
def lane(a, b):
    """track 0.3 wide a-b clear of other nets on F.Cu"""
    n = max(2, int(math.dist(a, b) / .05))
    for i in range(n + 1):
        x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
        if any(p["net"] != "GND" and "F.Cu" in p["shapes"] and dbox(p["box"], x, y) < .31 for p in pads): return 0
        if any(t["net"] != "GND" and t["layer"] == "F.Cu" and dseg(t["a"], t["b"], x, y) < t["w"] / 2 + .31 for t in tr): return 0
        if any(v["net"] != "GND" and math.hypot(v["x"] - x, v["y"] - y) < .53 for v in vias): return 0
    return 1
gone, todo = set(), []
for v in vias:
    if v["net"] != "GND": continue
    for p in small:
        if dbox(p["box"], v["x"], v["y"]) < .15 + .045: gone.add((v["x"], v["y"])); todo.append((v, p)); break
for v, p in todo:
    print(f"unvia GND {v['x']:g},{v['y']:g}")
for p in {id(p): p for _, p in todo}.values():
    if p["net"] != "GND": print("# via of another pad's net at", p["ref"], p["num"]); continue
    c = (p["x"], p["y"]); best = None
    for r in [i * .05 for i in range(8, 45)]:
        for k in range(0, 48):
            a = k * math.pi / 24; q = (round((c[0] + r * math.cos(a)) / .05) * .05, round((c[1] + r * math.sin(a)) / .05) * .05)
            if ok(*q, p) and lane(c, q):
                s = math.dist(c, q) + (.12 if k % 6 else 0)
                if best is None or s < best[0]: best = (s, q)
        if best and r > best[0] + .15: break
    if not best: print(f"# NO ROOM at {p['ref']}.{p['num']} {c}"); continue
    q = best[1]; new.append(q); print(f"via GND {q[0]:g},{q[1]:g}\ntrack GND F.Cu 0.3 {c[0]:g},{c[1]:g} {q[0]:g},{q[1]:g}")

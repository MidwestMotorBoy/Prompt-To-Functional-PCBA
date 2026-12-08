"""where.py <run dir> pads REF...                     absolute pad boxes and centres of placed parts
where.py <run dir> win x0 y0 x1 y1                 courtyards of every part touching a window (top to bottom)
where.py <run dir> free W H [x0 y0 x1 y1] [REF,REF]  top-side spots where a W x H mm courtyard fits (parts in the
                                                   list are ignored, e.g. the part being moved)
Reads <run>/base.e.json + <run>/placement.json (layout.sh moves writes it): seconds, no KiCad.
From the Fable 5.2 bench run (2026-12-07), which wrote these three for itself."""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "place"))
import plib
R, sub, a = sys.argv[1], sys.argv[2], sys.argv[3:]
B = plib.Board(R + "/base.e.json")
if os.path.exists(R + "/placement.json"): B.set(json.load(open(R + "/placement.json")))
U = set(B.unplaced())
if sub == "pads":
    for r in a:
        if r not in B.fp: print("%s: no such part" % r); continue
        x, y, t, s = B.P[r]; c = B.court(r)
        print("%s at (%.3f,%.3f) r%d side %s court [%.2f %.2f %.2f %.2f]%s" % (r, x, y, t, s, c[0], c[1], c[2], c[3], " (still beside the board)" if r in U else ""))
        for p in B.pads(r):
            b = p["box"]; print("   %-4s %-24s [%.2f %.2f %.2f %.2f] c(%.2f,%.2f)%s" % (p["num"], p["net"][-24:], b[0], b[1], b[2], b[3], p["x"], p["y"], " drilled" if p["th"] else ""))
elif sub == "win":
    x0, y0, x1, y1 = [float(v) for v in a[:4]]; out = []
    for r in B.fp:
        if r in U: continue
        c = B.court(r)
        if c[2] < x0 or c[0] > x1 or c[3] < y0 or c[1] > y1: continue
        out.append((c[1], c[0], "%-6s [%.2f %.2f %.2f %.2f] %s%s" % (r, c[0], c[1], c[2], c[3], B.side(r), " fixed" if B.fixed(r) else "")))
    for o in sorted(out): print(o[2])
elif sub == "free":
    W, H = float(a[0]), float(a[1]); box = [float(v) for v in a[2:6]] if len(a) >= 6 else B.box
    ex = set(a[6].split(",")) if len(a) > 6 else (set(a[2].split(",")) if len(a) == 3 else set())
    cs = [B.court(r) for r in B.fp if r not in U and r not in ex and B.side(r) == "F"]
    ko = [k["box"] for k in B.keepouts]
    seen = set(); n = 0
    xs = [box[0] + 0.2 * i for i in range(int(max(box[2] - box[0] - W, 0) / 0.2) + 1)]; ys = [box[1] + 0.2 * i for i in range(int(max(box[3] - box[1] - H, 0) / 0.2) + 1)]
    import shapely.geometry as sg
    poly = sg.Polygon(B.outline[0])
    for x in xs:
        for y in ys:
            if any(x < c[2] and x + W > c[0] and y < c[3] and y + H > c[1] for c in cs + ko): continue
            if not poly.contains(sg.box(x, y, x + W, y + H)): continue
            k = (round(x), round(y))
            if k in seen: continue
            seen.add(k); n += 1; print("free %.1f x %.1f at x %.1f y %.1f (courtyard corner; centre %.2f,%.2f)" % (W, H, x, y, x + W / 2, y + H / 2))
    if not n: print("no free %.1f x %.1f spot in the window" % (W, H))
else: sys.exit(__doc__)

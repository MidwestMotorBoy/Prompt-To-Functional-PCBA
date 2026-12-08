"""yard.py <base dump.json> [placement.json] x0,y0,x1,y1 [--side=F] [--clr=0.15] [--esc=0.4] [--png=out.png]
Can power copper reach an escape yard? A yard is a strip in front of a chip's pin row kept free of parts so the
signal pins can get out; the copper planner grows power pours into any free room, so the yard must be walled by
small parts. Free room for power copper = everything not within clr+esc of a signal pad or within clr of any other
pad (the planner's rule for grown copper). Prints the free area inside the box and whether that free room joins the
room outside the box (within a 6 mm frame round it), and where it leaks. 'yard closed' is what you want.
(Team B's yard_check.py on the shared placement library.)"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plib
from shapely.geometry import box as sbox
from shapely.ops import unary_union
a = [x for x in sys.argv[1:] if not x.startswith("--")]; opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
B = plib.Board(a[0], constraints=os.environ.get("BOARD_CONSTRAINTS"))
if len(a) > 2: B.set(json.load(open(a[1])))
W = [float(v) for v in a[-1].split(",")]
side = opt.get("side", "F") + ".Cu"; clr = float(opt.get("clr", 0.15)); esc = float(opt.get("esc", 0.4))
power = {plib.norm_net(k) for k, v in B.con.get("nets", {}).items() if v.get("kind") == "power"} | set(B.rules.get("plane_nets", []))
frame = sbox(W[0] - 6, W[1] - 6, W[2] + 6, W[3] + 6); yard = sbox(*W); ob = []
for r in B.fp:
    for p in B.pads(r):
        if side not in p["layers"]: continue
        b = p["box"]
        if b[2] < W[0] - 7 or b[0] > W[2] + 7 or b[3] < W[1] - 7 or b[1] > W[3] + 7: continue
        m = clr + (esc if p["net"] and p["net"] not in power else 0.0)
        ob.append(sbox(*b).buffer(m, 8))
free = frame.difference(unary_union(ob)).buffer(-0.05).buffer(0.05)
inside = free.intersection(yard)
print("free power-copper room inside the yard: %.2f mm2" % inside.area)
leak = []
for g in getattr(free, "geoms", [free]):
    if g.intersects(yard) and g.intersection(yard).area > 0.01:
        out = g.difference(yard.buffer(0.3))
        if out.area > 0.05:
            leak.append(g); print("  LEAK: a free piece of %.2f mm2 in the yard joins %.1f mm2 outside; near %s" % (
                g.intersection(yard).area, out.area, tuple(round(c, 2) for c in g.intersection(yard.buffer(0.6)).bounds)))
        else: print("  closed piece %.2f mm2 at %s" % (g.intersection(yard).area, tuple(round(c, 2) for c in g.bounds)))
print("yard closed" if not leak else "yard open: %d leak(s)" % len(leak))
if opt.get("png"):
    from PIL import Image, ImageDraw
    S = 30; x0, y0 = W[0] - 6, W[1] - 6; im = Image.new("RGB", (int((W[2] - W[0] + 12) * S), int((W[3] - W[1] + 12) * S)), "white"); d = ImageDraw.Draw(im)
    P = lambda q: [((x - x0) * S, (y - y0) * S) for x, y in q]
    for g in getattr(free, "geoms", [free]): d.polygon(P(g.exterior.coords), fill=(200, 230, 255) if g not in leak else (255, 190, 190))
    for o in ob: d.polygon(P(o.exterior.coords), outline=(120, 120, 120))
    d.rectangle([(W[0] - x0) * S, (W[1] - y0) * S, (W[2] - x0) * S, (W[3] - y0) * S], outline=(0, 120, 0), width=2)
    im.save(opt["png"]); print("picture:", opt["png"])

"""pairs.py <run dir>: every high-speed pair of the KVM board, drawn from centre lines, written to stdout as copper.txt lines.
Reads the pad positions of the run's placement (layout.sh moves <run> first). Each chain is one physical pair, pad to pad
through its ESD array: P and N lines at half the pitch each side of the centre line, 45 degree fan-ins, staggered via pairs
where the lines must swap sides, a ground via beside each via pair, and bumps on the shorter line. Prints lengths and skew
to stderr and checks its own copper against the pads and itself (0.13 mm)."""
import json, math, os, re, sys
R = sys.argv[1]; REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
sys.path[:0] = [os.path.join(REPO, "tools/layout/place"), os.path.join(REPO, "tools/layout/helpers")]
import plib
from pairdraw import offset, bumps, length, chamfer
from shapely.geometry import LineString, Point, box

B = plib.Board(R + "/base.e.json"); B.set(json.load(open(R + "/placement.json")))
CLR, VD = 0.13, 0.45
CH = []
EX = []          # single tracks and vias that belong to the pairs' neighbourhood: (net, layer, width, points) / (net, 'via', 0, points)


def pad(ref, num, near=None):
    ps = [p for p in B.pads(ref) if str(p["num"]) == str(num)]
    return (round(ps[0]["x"], 4), round(ps[0]["y"], 4))


def add(a, b, k=1): return (a[0] + b[0] * k, a[1] + b[1] * k)
def unit(a, b): l = math.hypot(b[0] - a[0], b[1] - a[1]); return ((b[0] - a[0]) / l, (b[1] - a[1]) / l)


class Chain:
    """state: the P and N line ends and the layer"""
    def __init__(s, P, N, w, gap, layer="F.Cu"):
        s.P, s.N, s.w, s.h, s.L = P, N, w, (w + gap) / 2, layer; s.t = {P: [], N: []}; s.v = {P: [], N: []}; s.gv = []; s.run = []; s.fix = {}; CH.append(s)

    def seg(s, net, pts): s.t[net].append([s.L, [(round(x, 4), round(y, 4)) for x, y in pts]])

    def link(s, a, b, a2, b2, lead=0.0):
        """P from pad a to b, N from a2 to b2: straight down, 45 degrees, straight"""
        for net, p, q in ((s.P, a, b), (s.N, a2, b2)):
            dx, dy = q[0] - p[0], q[1] - p[1]; k = min(abs(dx), abs(dy)); sy = math.copysign(1, dy)
            y1 = q[1] - sy * (k + lead); s.seg(net, [p, (p[0], y1), (q[0], q[1] - sy * lead), q] if k > 1e-3 else [p, q])
        s.e = {s.P: b, s.N: b2}; return s

    def start(s, p, n): s.e = {s.P: p, s.N: n}; return s

    def go(s, *pts, ch=0.7, tune=False):
        """centre line from the present ends; the ends join it by 45 degree pieces"""
        pts = chamfer(list(pts), ch); d = unit(pts[0], pts[1]); lat = (-d[1], d[0])
        ep, en = s.e[s.P], s.e[s.N]; sg = 1 if (ep[0] - en[0]) * lat[0] + (ep[1] - en[1]) * lat[1] > 0 else -1
        for net, k in ((s.P, sg), (s.N, -sg)):
            l = [add(q, (0, 0)) for q in offset(pts, k * s.h)]; a = s.e[net]; f = (l[0][0] - a[0]) * d[0] + (l[0][1] - a[1]) * d[1]; x = abs((l[0][0] - a[0]) * lat[0] + (l[0][1] - a[1]) * lat[1])
            pre = [a, add(a, d, f - x)] if x > 1e-3 and f > x + 1e-3 else [a]
            if f < x - 1e-3: print("WARN %s: no room for the fan-in (%.2f along, %.2f across)" % (net, f, x), file=sys.stderr)
            s.seg(net, pre + l); s.e[net] = l[-1]
            if tune: s.run.append((net, len(s.t[net]) - 1))
        s.d = unit(pts[-2], pts[-1]); return s

    def to(s, p, n):
        """each line end to its pad: 45 degrees first, then straight on"""
        d = s.d; lat = (-d[1], d[0])
        for net, q in ((s.P, p), (s.N, n)):
            a = s.e[net]; f = (q[0] - a[0]) * d[0] + (q[1] - a[1]) * d[1]; x = (q[0] - a[0]) * lat[0] + (q[1] - a[1]) * lat[1]
            if f < abs(x) - 1e-3: print("WARN %s: no room for the fan-out (%.2f along, %.2f across)" % (net, f, abs(x)), file=sys.stderr)
            m = (a[0] + d[0] * abs(x) + lat[0] * x, a[1] + d[1] * abs(x) + lat[1] * x); s.seg(net, [a, m, q] if abs(x) > 1e-3 else [a, q]); s.e[net] = q
        return s

    def tail(s, pp, nn):
        for net, pts in ((s.P, pp), (s.N, nn)): s.seg(net, [s.e[net]] + pts); s.e[net] = pts[-1]
        return s

    def vias(s, layer, swap=False, out=0.3, gnd=1, first=None):
        """a via pair at the present ends. swap: the lines change sides (staggered vias, each line passes the other's via)"""
        d = s.d; ep, en = s.e[s.P], s.e[s.N]; c = ((ep[0] + en[0]) / 2, (ep[1] + en[1]) / 2)
        o = unit(en, ep)                                              # towards P
        if not swap:
            vp, vn = add(c, o, out), add(c, o, -out)
            for net, v in ((s.P, vp), (s.N, vn)):
                a = s.e[net]; k = out - s.h; m = add(add(a, d, k), o, k if net == s.P else -k); s.seg(net, [a, m]); s.v[net].append(m); s.e[net] = m
            g = [add(add(c, d, k), o, 1.0 * i) for i in ((1,) if gnd == 1 else (-1,) if gnd == -1 else ())] + ([add(add(c, d, k), o, 1.0), add(add(c, d, k), o, -1.0)] if gnd == 2 else [])
        else:
            # P's via straight ahead on its own side, pushed out; N runs on and crosses to P's side beyond it
            A, Bn = (s.P, s.N) if first != "N" else (s.N, s.P); oo = o if A == s.P else (-o[0], -o[1])
            a, b = s.e[A], s.e[Bn]; k = 0.3 - s.h if s.h < 0.3 else 0; k = max(k, 0.145)
            va = add(add(a, d, k), oo, k); s.seg(A, [a, va]); s.v[A].append(va)
            b1 = add(b, d, k + 0.02); xx = 2 * s.h + k; vb = add(add(b1, d, xx), oo, xx)
            if (vb[0] - va[0]) * d[0] + (vb[1] - va[1]) * d[1] < 0.64: q = 0.64 - ((vb[0] - va[0]) * d[0] + (vb[1] - va[1]) * d[1]); b1 = add(b1, d, q); vb = add(vb, d, q)
            s.seg(Bn, [b, b1, vb]); s.v[Bn].append(vb)
            s.L = layer                                                # A leaves its via across to the other side
            c2 = add(c, d, 0); ax = add(add(va, d, k + 2 * s.h), oo, -(k + 2 * s.h)); s.seg(A, [va, ax]); s.e[A] = ax
            bx = add(add(vb, d, k), oo, -k); s.seg(Bn, [vb, bx]); s.e[Bn] = bx
            g = [add(va, oo, 0.62)] if gnd else []
            s.gv += g; return s
        s.gv += g; s.L = layer; return s

    def corner(s, e, y, layer, k=0.3, dy=0.27):
        """a row heading west ends in a via pair below it, the upper line at the west via: the lines then leave
        north or south on the other layer with their left-right order swapped against a plain corner"""
        up, lo = (s.P, s.N) if s.e[s.P][1] < s.e[s.N][1] else (s.N, s.P)
        for net, x in ((up, e - k), (lo, e + k)):
            a = s.e[net]; v = (x, y + dy); d = v[1] - a[1]; s.seg(net, [a, (x + d, a[1]), v]); s.v[net].append(v); s.e[net] = v
        s.gv += [(e, y + dy + 0.62), (e - k - 0.66, y + dy)]; s.L = layer; return s

    def len(s, net): return sum(length(p) for _, p in s.t[net])

    def tune(s):
        lp, ln = s.len(s.P), s.len(s.N); need = abs(lp - ln)
        if need < 0.1 or not s.run: return
        short, other = (s.P, s.N) if lp < ln else (s.N, s.P)
        ks = [k for n, k in s.run if n == short]; ok = [k for n, k in s.run if n == other]
        for k, o in sorted(zip(ks, ok), key=lambda x: -length(s.t[short][x[0]][1])):
            pts, got = bumps(s.t[short][k][1], need, s.w, s.t[other][o][1]); s.t[short][k][1] = pts; need -= got
            if need < 0.1: break


USB, HD = dict(w=0.15, gap=0.16), dict(w=0.13, gap=0.22)
mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def through(c, ref, a, b, up=True):
    """from the array's connector side to its other side, straight under the package. a, b: (near pad, far pad) of P and N"""
    c.link(pad(ref, a[0]), pad(ref, a[1]), pad(ref, b[0]), pad(ref, b[1])); return c


exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "routes.py")).read())

# ---- skew, output, check
items = []
for c in CH:
    c.tune(); lp, ln = c.len(c.P), c.len(c.N)
    print("%-8s %-8s %6.2f %6.2f skew %.2f vias %d" % (c.P, c.N, lp, ln, lp - ln, len(c.v[c.P])), file=sys.stderr)
    print("# pair %s/%s" % (c.P, c.N))
    for net in (c.P, c.N):
        for L, p in c.t[net]:
            q = [p[0]] + [b for a, b in zip(p, p[1:]) if math.hypot(b[0] - a[0], b[1] - a[1]) > 1e-3]
            if len(q) < 2: continue
            print("track %s %s %.3f %s" % (net, L, c.w, " ".join("%.4f,%.4f" % x for x in q))); items.append((net, L, LineString(q).buffer(c.w / 2), q))
        if c.v[net]:
            print("via %s %s" % (net, " ".join("%.4f,%.4f" % x for x in c.v[net])))
            items += [(net, "*", Point(x).buffer(VD / 2), [x]) for x in c.v[net]]
for net, L, w, q in EX:
    if L == "via": print("via %s %s" % (net, " ".join("%.4f,%.4f" % x for x in q))); items += [(net, "*", Point(x).buffer(VD / 2), [x]) for x in q]
    else: print("track %s %s %.3f %s" % (net, L, w, " ".join("%.4f,%.4f" % x for x in q))); items.append((net, L, LineString(q).buffer(w / 2), q))
gnd = []
for c in CH:
    for g in c.gv:
        gg = Point(g).buffer(VD / 2)
        gnd.append((g, gg))
P = []
for r in B.fp:
    for p in B.pads(r):
        b = p["box"]; th = p["th"]
        P.append((p["net"], "*" if th else B.layer(r), Point(p["x"], p["y"]).buffer((b[2] - b[0]) / 2) if th and abs((b[2] - b[0]) - (b[3] - b[1])) < 0.01 else box(*b), "%s.%s" % (r, p["num"])))
bad = 0
lay = lambda a, b: a == "*" or b == "*" or a == b
for i, (n, L, g, q) in enumerate(items):
    for (m, M, h, who) in P:
        if n != m and lay(L, M) and g.distance(h) < CLR - 2e-3: print("NEAR %.3f %s %s at %.2f,%.2f to %s %s" % (g.distance(h), n, L, *g.intersection(h.buffer(0.2)).centroid.coords[0], who, m), file=sys.stderr); bad += 1
    for (m, M, h, q2) in items[i + 1:]:
        if n != m and lay(L, M) and g.distance(h) < CLR - 2e-3: print("NEAR %.3f %s %s at %.2f,%.2f to %s %s" % (g.distance(h), n, L, *g.intersection(h.buffer(0.2)).centroid.coords[0], m, M), file=sys.stderr); bad += 1
# ground vias: the wanted spots, one beside every connector, array and switch ground pad between two pairs, then a second
# one near any via pair that still has fewer than two within 1.5 mm. hand.txt (power copper of the outer layers) is kept clear.
HAND = []
hf = os.path.join(os.path.dirname(os.path.abspath(__file__)), "power.txt")
for l in open(hf):
    t = l.split("#")[0].split()
    if t and t[0] == "track": HAND.append((t[1], t[2], LineString([tuple(map(float, q.split(","))) for q in t[4:]]).buffer(float(t[3]) / 2)))
    if t and t[0] == "via": HAND += [(t[1], "*", Point(*map(float, q.split(","))).buffer(VD / 2)) for q in t[2:]]
KEEPOUT = [box(x - 3.5, *sorted((y - s * 1.305, y + s * 4.4))[:1], x + 3.5, *sorted((y - s * 1.305, y + s * 4.4))[1:]) for x, y, s in
           ((B.P[r][0], B.P[r][1], 1 if r[1] == "4" else -1) for r in B.fp if r[:3] in ("J30", "J40"))]      # no copper under a USB-C shell
# the two CC lines leave the middle ESD array of every USB-C port on the chip's side: no ground via in their way
LANE = [box(p["x"] - 0.2, *sorted((p["y"], p["y"] + (2.1 if r[1] == "3" else -2.1)))[:1], p["x"] + 0.2, *sorted((p["y"], p["y"] + (2.1 if r[1] == "3" else -2.1)))[1:])
        for r in B.fp if r[:2] in ("U3", "U4") and len(r) == 4 and r[3] == "2" and r[2] != "0" for p in B.pads(r) if p["num"] in ("10", "6")]
def ok(g):
    gg = Point(g).buffer(VD / 2)
    if any(gg.distance(k) < 0.05 for k in KEEPOUT): return False
    if any(gg.distance(k) < 0.02 for k in LANE): return False
    return all(gg.distance(h) >= 0.155 for n, L, h, _ in items) and all(gg.distance(h) >= 0.155 for n, L, h in HAND) and \
        all(gg.distance(h) >= (0.3 if L == "*" else 0.05 if n == "GND" else 0.155) for n, L, h, _ in P) and all(math.hypot(g[0] - k[0], g[1] - k[1]) > 0.66 for k in keep) and \
        B.box[0] + 0.6 < g[0] < B.box[2] - 0.6 and B.box[1] + 0.6 < g[1] < B.box[3] - 0.6
keep = [x for net, L, w, q in EX if net == "GND" and L == "via" for x in q]; given = set(keep)
for g, _ in gnd:
    if ok(g): keep.append(g)
for r in B.fp:
    if r[:2] in ("U3", "U4", "U5") and r not in ("U401", "U402") and any(p["net"].endswith(("P", "N")) for p in B.pads(r)) or r in ("J501", "J502", "J503"):
        for p in B.pads(r):
            if p["net"] != "GND" or p["th"]: continue
            b = p["box"]; cx, cy = p["x"], p["y"]; vert = (b[3] - b[1]) > (b[2] - b[0])
            for q in ([(cx, b[3] + 0.4), (cx, b[1] - 0.4), (cx, b[3] + 0.55), (cx, b[1] - 0.55), (cx, b[3] + 0.3), (cx, b[1] - 0.3)] if vert else [(b[2] + 0.4, cy), (b[0] - 0.4, cy)]):
                if ok(q):
                    keep.append(q); print("track GND F.Cu 0.250 %.4f,%.4f %.4f,%.4f" % (cx, cy, *q)); break
for r in B.fp:                        # the ground pads of an ESD array, joined straight across the package
    g = {p["num"]: p for p in B.pads(r) if p["net"] == "GND"} if r[:2] in ("U3", "U4", "U5") and len(B.pads(r)) == 10 else {}
    for i, j in (("3", "8"), ("2", "3"), ("8", "9"), ("5", "6")):
        if i in g and j in g: print("track GND F.Cu 0.200 %.4f,%.4f %.4f,%.4f" % (g[i]["x"], g[i]["y"], g[j]["x"], g[j]["y"]))
for c in CH:
    for a, b in zip(c.v[c.P], c.v[c.N]):
        m = mid(a, b)
        for _ in range(4):
            if sum(math.hypot(k[0] - m[0], k[1] - m[1]) < 1.5 for k in keep) >= 2: break
            cand = sorted((round(rr, 2), round(m[0] + rr * math.cos(t * math.pi / 12), 3), round(m[1] + rr * math.sin(t * math.pi / 12), 3)) for rr in (0.75, 0.9, 1.05, 1.2, 1.35, 1.48) for t in range(24))
            hit = next(((x, y) for _, x, y in cand if ok((x, y))), None)
            if not hit: break
            keep.append(hit)
        k = sum(math.hypot(k[0] - m[0], k[1] - m[1]) < 1.5 for k in keep)
        if k < 1: print("NOGND via pair of %s at %.1f,%.1f" % (c.P, *m), file=sys.stderr)
if keep: print("via GND " + " ".join("%.4f,%.4f" % g for g in keep if g not in given))
print("%d chains, %d clearance faults, %d ground vias" % (len(CH), bad, len(keep)), file=sys.stderr)

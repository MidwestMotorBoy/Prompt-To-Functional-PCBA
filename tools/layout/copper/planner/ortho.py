"""ortho.py <spec.json> <bare.json> [--tol=0.2] [--snap=0.4] [--grow=0.4] [--jog=0.15] [--zones=1] [--tracks=1] [--why]
Last step of the copper plan (plan.sh; ORTHO=0 skips, ORTHO_OPTS passes options). Makes the planned copper look
drawn by hand: every track and every pour outline edge on 0, 45 or 90 degrees.

Tracks: a planned or hand track at any other angle becomes a two-piece dogleg, one diagonal and one straight piece,
in the order that keeps clearance to pads, vias and tracks of other nets. Where neither order is legal the track
stays as it was (counted in the report line).

Pour outlines: each outline is simplified (Douglas-Peucker, --tol mm). An edge that is short or nearly on a
direction turns about its middle onto that direction (moves it by at most --snap mm); a longer one gets one corner
on the inner side. The new outline may not reach more than --grow mm outside the old one or change the area by more
than a quarter. A pad or via of the pour's own net that falls outside is added back as a box, also a pad the old
outline joined at its rim only. Sheets (kind "bus")
turn a corner outward where the inward one would drop their own pads, and may grow. An outline that fails these
keeps its old shape (counted; --why prints the reason). Holes get the same treatment, growing never shrinking.
KiCad's fill keeps clearance to other nets as before: only outlines change.
Prints one line: 'ortho: tracks A of B redrawn (C kept), outlines D of E redrawn (F kept), vertices V0 -> V1'."""
import sys, json, math, os
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
a = [x for x in sys.argv[1:] if not x.startswith("--")]; opt = dict(x[2:].split("=") for x in sys.argv[1:] if x.startswith("--") and "=" in x)
TOL = float(opt.get("tol", 0.2)); DO_Z = opt.get("zones", "1") != "0"; DO_T = opt.get("tracks", "1") != "0"
S = json.load(open(a[0])); B = json.load(open(a[1])); CLR = float(S.get("clearance_mm", B.get("clearance_mm", 0.15)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "copper"))
import clearance
PC = clearance.of_board(os.path.splitext(a[1])[0], {p["net"] for p in B["pads"]})      # clearances between nets, when the board has more than one
PC = PC if PC and PC.multi else None
def off(p, q):
    d = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) % 45
    return min(d, 45 - d) > 0.05 and math.hypot(q[0] - p[0], q[1] - p[1]) > 1e-4
def elbows(p, q):
    dx, dy = q[0] - p[0], q[1] - p[1]; m = min(abs(dx), abs(dy)); sx, sy = math.copysign(m, dx), math.copysign(m, dy)
    return (p[0] + sx, p[1] + sy), (q[0] - sx, q[1] - sy)        # diagonal first, straight first
# ---------------------------------------------------------------- tracks
nt = rt = kt = 0
if DO_T:
    obs = {}                                # layer -> [(net, geometry)]
    for p in B["pads"]:
        for L, shp in p["shapes"].items():
            for s in shp:
                try: obs.setdefault(L, []).append((p["net"], Polygon(s["ring"]), True))
                except Exception: pass
    for v in S["vias"]:
        g = Point(v["x"], v["y"]).buffer(v.get("size", 0.45) / 2, 8)
        for L in B["layers"]: obs.setdefault(L, []).append((v["net"], g, False))
    for t in S["tracks"]: obs.setdefault(t["layer"], []).append((t["net"], LineString([t["a"], t["b"]]).buffer(t["w"] / 2, 4), False))
    trees = {L: (STRtree([g for _, g, _ in o]), o) for L, o in obs.items()}
    def legal(net, L, pts, w):
        if L not in trees: return True
        tr, o = trees[L]; g = LineString(pts).buffer(w / 2 + CLR - 0.005, 4)
        if PC:
            l = LineString(pts); far = l.buffer(w / 2 + max(CLR, PC.max), 4)
            if any(o[i][0] != net and o[i][1].distance(l) < w / 2 + max(CLR, PC.clr(net, o[i][0], False, o[i][2])) - 0.005 for i in tr.query(far)): return False
        return not any(o[i][0] != net and o[i][1].intersects(g) for i in tr.query(g))
    out = []
    for t in S["tracks"]:
        p, q = tuple(t["a"]), tuple(t["b"])
        if not off(p, q): out.append(t); continue
        nt += 1; done = False
        for e in elbows(p, q):
            e = (round(e[0], 4), round(e[1], 4))
            if legal(t["net"], t["layer"], [p, e, q], t["w"]):
                for u, v in ((p, e), (e, q)):
                    if math.hypot(v[0] - u[0], v[1] - u[1]) > 1e-4: out.append(dict(t, a=list(u), b=list(v)))
                rt += 1; done = True; break
        if not done: kt += 1; out.append(t)
    S["tracks"] = out
# ---------------------------------------------------------------- pour outlines
DIRS = [(math.cos(math.radians(45 * k)), math.sin(math.radians(45 * k))) for k in range(8)]
def snapk(p, q):
    ang = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) % 360; k = int(round(ang / 45)) % 8
    return k, abs((ang - 45 * k + 180) % 360 - 180)
def meet(l1, l2):
    (p, k1), (q, k2) = l1, l2; d1, d2 = DIRS[k1], DIRS[k2]; den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9: return None
    t = ((q[0] - p[0]) * d2[1] - (q[1] - p[1]) * d2[0]) / den
    return (p[0] + t * d1[0], p[1] + t * d1[1])
def offs(l):                                    # signed distance of the line from the origin along its normal
    (p, k) = l; d = DIRS[k]; return p[0] * -d[1] + p[1] * d[0]
def schem(pts, ccw, ds, inner=True, flip=None):
    """Ring of points -> ring on 8 directions. Short or nearly straight edges turn about their middle (moves the
    edge by at most ds); the others get one corner on the inner (or outer) side."""
    lines = []                                  # (point on line, direction index, start point)
    n = len(pts)
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]; L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < 1e-6: continue
        k, th = snapk(p, q)
        if th < 0.05 or L / 2 * math.sin(math.radians(th)) <= ds:
            lines.append((((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), k, p))
        else:
            e1, e2 = elbows(p, q); cr = (q[0] - p[0]) * (e1[1] - p[1]) - (q[1] - p[1]) * (e1[0] - p[0])
            e = e1 if ((cr > 0) == ccw) == inner else e2
            if flip and any(Polygon([p, e, q]).buffer(0.3).contains(g) for g in flip):   # the cut corner holds own pads: corner outward
                e = e2 if e is e1 else e1
            for u, v in ((p, e), (e, q)):
                if math.hypot(v[0] - u[0], v[1] - u[1]) > 1e-6: lines.append((((u[0] + v[0]) / 2, (u[1] + v[1]) / 2), snapk(u, v)[0], u))
    for _ in range(4):                          # join neighbours that run the same way; a real step gets a square jog
        out = []; m = len(lines)
        for i in range(m):
            a = lines[i]
            if out and out[-1][1] == a[1] and abs(offs(out[-1][:2]) - offs(a[:2])) < JOG:
                continue
            out.append(a)
        if len(out) > 1 and out[0][1] == out[-1][1] and abs(offs(out[0][:2]) - offs(out[-1][:2])) < JOG: out.pop()
        if len(out) == len(lines): break
        lines = out
    full = []; m = len(lines)
    for i in range(m):
        a, b = lines[i], lines[(i + 1) % m]; full.append(a[:2])
        if (a[1] - b[1]) % 4 == 0: full.append((b[2], (a[1] + 2) % 8))      # parallel: jog through the old corner
    res = []; m = len(full)
    for i in range(m):
        v = meet(full[i], full[(i + 1) % m])
        if v is None: return None
        res.append(v)
    return res
JOG = float(opt.get("jog", 0.15)); DS = float(opt.get("snap", 0.4)); GROW = float(opt.get("grow", 0.4)); SPIKE = float(opt.get("spike", 0))
nz = rz = kz = v0 = v1 = 0
def octi(ring, pts_own, inner=True, sheet=False, rims=()):
    P = Polygon(ring)
    if not P.is_valid: P = P.buffer(0)
    if P.geom_type != "Polygon" or P.area < 0.02: return None
    keep = [(g, b) for g, b in pts_own if P.contains(g)]; why = []
    rim = [(g, b) for c, g, b in rims if not P.contains(c) and P.intersects(g)]      # pads joined at the rim, centre outside
    for tol, ds in ((TOL, DS), (TOL, DS / 2), (TOL / 2, DS / 2), (TOL / 2, 0.0)):
        Q = P.simplify(tol, preserve_topology=True)
        if Q.geom_type != "Polygon" or Q.is_empty: continue
        pts = list(Q.exterior.coords)[:-1]; res = schem(pts, Q.exterior.is_ccw, ds, inner, [g for g, _ in keep] if sheet else None)
        if not res or len(res) < 3: why.append('schem'); continue
        N = Polygon(res)
        if not N.is_valid:
            N = N.buffer(0)
            if N.geom_type == "MultiPolygon": N = max(N.geoms, key=lambda g: g.area)
        if N.geom_type != "Polygon" or N.is_empty: why.append('shape'); continue
        if not (0.75 * P.area <= N.area <= (1.6 if sheet else 1.3) * P.area): why.append('area %.2f' % (N.area / P.area)); continue
        if inner and not sheet and not P.buffer(GROW).contains(N): why.append('grow %.2f' % N.difference(P).buffer(-GROW/2).area); continue
        if not inner and not N.buffer(GROW).contains(P): continue
        M = N if SPIKE <= 0 else N.buffer(-SPIKE, join_style=2).buffer(2 * SPIKE, join_style=2).buffer(-SPIKE, join_style=2)   # spikes off, notches shut
        if M.geom_type == "MultiPolygon": M = max(M.geoms, key=lambda g: g.area)
        if M.geom_type == "Polygon" and M.area > 0.97 * N.area: N = Polygon(M.exterior).simplify(0.002)
        if inner and (keep or rim):                      # a pad or via of its own that fell outside: add its box back
            lost = [b for g, b in keep if not N.buffer(-0.05).contains(g)] + [b for g, b in rim if not N.intersects(g)]
            if lost:
                N = unary_union([N] + lost)
                if N.geom_type != "Polygon":    # the box stands just off the new outline: close the gap there
                    N = unary_union([N, N.buffer(0.15, join_style=2).buffer(-0.15, join_style=2).intersection(unary_union([b.buffer(0.3, join_style=2) for b in lost]))])
                if N.geom_type != "Polygon": why.append('pads %d' % len(lost)); continue
                N = Polygon(N.exterior)
        return [[round(x, 4), round(y, 4)] for x, y in list(N.exterior.coords)[:-1]]
    if '--why' in sys.argv: print('kept', len(ring), round(P.area, 1), why)
    return None
if DO_Z:
    own = {}; rims = {}                         # rims: (net, layer) -> [(centre, pad copper less 0.05 mm, box)]
    for p in B["pads"]:
        xs = [c[0] for shp in p["shapes"].values() for s_ in shp for c in s_["ring"]] or [p["x"] - 0.1, p["x"] + 0.1]
        ys = [c[1] for shp in p["shapes"].values() for s_ in shp for c in s_["ring"]] or [p["y"] - 0.1, p["y"] + 0.1]
        own.setdefault(p["net"], []).append((Point(p["x"], p["y"]), box(min(xs), min(ys), max(xs), max(ys))))
        for L, shp in p["shapes"].items():
            g = unary_union([Polygon(s_["ring"]).buffer(-0.05) for s_ in shp if len(s_["ring"]) >= 3])
            if not g.is_empty: rims.setdefault((p["net"], L), []).append((Point(p["x"], p["y"]), g, box(*g.buffer(0.05).bounds)))
    for v in S["vias"]:
        r = v.get("size", 0.45) / 2
        own.setdefault(v["net"], []).append((Point(v["x"], v["y"]), box(v["x"] - r, v["y"] - r, v["x"] + r, v["y"] + r)))
    for z in S["zones"]:
        pts_own = own.get(z["net"], [])
        for poly in z["polys"]:
            nz += 1; v0 += len(poly["ring"]); r = octi(poly["ring"], pts_own, sheet="bus" in z.get("kinds", []), rims=rims.get((z["net"], z["layer"]), []))
            if r is None: kz += 1; v1 += len(poly["ring"])
            else: poly["ring"] = r; rz += 1; v1 += len(r)
            hs = []
            for h in poly.get("holes", []):
                r = octi(h, [], inner=False); hs.append(r if r else h)
            if hs: poly["holes"] = hs
        if "area_mm2" in z:
            try: z["area_mm2"] = round(sum(Polygon(p["ring"], p.get("holes", [])).area for p in z["polys"]), 2)
            except Exception: pass
json.dump(S, open(a[0], "w"))
print("ortho: tracks %d of %d redrawn (%d kept), outlines %d of %d redrawn (%d kept), vertices %d -> %d" % (rt, nt, kt, rz, nz, kz, v0, v1))

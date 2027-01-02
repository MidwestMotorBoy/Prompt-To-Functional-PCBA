"""maproute.py: draws the six map lines (SAY, PING to side 4, HEARD1 to 4), the charger sense line and the line to the button on the finished rest of the park board and writes them to maplines.json, which geometry.py reads. Run after any change of the board: make_board.sh, maproute.py, make_board.sh. Two-layer A* on a 0.2 mm grid; only ground pours may be cut."""
import json, re, math, heapq, os, numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely import contains_xy
D = os.path.dirname(os.path.abspath(__file__)) + "/"; s = open(D + "rgbtile.kicad_pcb").read(); g = json.load(open(D + "geo.json"))
def parse(s):
    st = [[]]
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|\(|\)|[^\s()"]+', s):
        t = m.group(0)
        if t == "(": st.append([])
        elif t == ")": a = st.pop(); st[-1].append(a)
        else: st[-1].append(m.group(1) if t[0] == '"' else t)
    return st[0][0]
get = lambda n, k: [x for x in n if isinstance(x, list) and x and x[0] == k]; num = lambda q: [float(v) for v in q[1:] if re.match(r"^-?[\d.]+$", v)]
old = json.load(open(D + "maplines.json")); same = lambda a, b: len(a) == len(b) and all(math.dist(p, q) < 1e-6 for p, q in zip(a, b))
g["tracks"] = [t for t in g["tracks"] if not any(l and n == t["net"] and same(t["pts"], q) for n, l, q in old)]; g["vias"] = [v for v in g["vias"] if not any(l is None and n == v[0] and math.dist(q, v[1:3]) < 1e-6 for n, l, q in old)]
pads = {}
ob = {"F.Cu": [], "B.Cu": []}
for f in get(parse(s), "footprint"):
    fx, fy, fr = (num(get(f, "at")[0]) + [0])[:3]; fx -= 150; fy -= 100; ref = [p[2] for p in get(f, "property") if p[1] == "Reference"][0]
    for p in get(f, "pad"):
        pa = num(get(p, "at")[0]) + [0]; c, n = math.cos(math.radians(fr)), math.sin(math.radians(fr)); x, y = pa[0] * c + pa[1] * n + fx, -pa[0] * n + pa[1] * c + fy
        w, h = num(get(p, "size")[0]); th = math.radians(pa[2]); q = Polygon([(x + u * math.cos(th) + v * math.sin(th), y - u * math.sin(th) + v * math.cos(th)) for u, v in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2))])
        l = get(p, "layers")[0][1:] if get(p, "layers") else ["F.Cu"]; pads[ref, p[1]] = (x, y)
        for L in ob:
            if L in l or "*.Cu" in l: ob[L].append(q)
for t in g["tracks"]: ob[t["layer"]].append(LineString(t["pts"]).buffer(t["w"] / 2))
for z in g["zones"]:
    if z["net"] != "GND": ob[z["layer"]].append(Polygon(z["pts"]).buffer(.15))
for v in g["vias"]: [ob[L].append(Point(v[1], v[2]).buffer(v[3] / 2)) for L in ob]
for x, y in g["holes"].values(): [ob[L].append(Point(x, y).buffer(3.5)) for L in ob]
O_ = g["outline"]; n_ = len(O_) // 2; out = Polygon([p for i in range(n_) for p in O_[i]])        # corner arcs in turn
ant = Polygon([(-60, -60), (-22, -60), (-22, -36), (-19.9, -36), (-36, -19.9), (-36, -22), (-60, -22)])
G, N = .2, 500; X = (np.arange(N) - N // 2) * G; XX, YY = np.meshgrid(X, X, indexing="ij"); mask = lambda q, r: contains_xy(unary_union([a.buffer(r) for a in q]), XX, YY)
inside = contains_xy(out.buffer(-.75).difference(ant.buffer(.2)), XX, YY); ix = lambda p: (int(round(p[0] / G)) + N // 2, int(round(p[1] / G)) + N // 2); W = .2
def route(src, dst, free, flip=14):
    """src, dst: (point, layer index or None for both); free: (centre, radius) of our own copper"""
    blk = [mask(ob[L], .18 + W / 2) | ~inside for L in ("F.Cu", "B.Cu")]; vb = mask(ob["F.Cu"], .44) | mask(ob["B.Cu"], .44) | ~inside
    for (c, r, ls) in free:
        for l in ls: blk[l][(XX - c[0]) ** 2 + (YY - c[1]) ** 2 < r * r] = False
    Q, dist, par = [], {}, {}
    for l in ((0, 1) if src[1] is None else (src[1],)): i = (l, *ix(src[0]), 0, 0); dist[i] = 0; heapq.heappush(Q, (0, i, None))
    dx, dy = ix(dst[0])
    while Q:
        d, i, pp = heapq.heappop(Q)
        if i in par: continue
        par[i] = pp; l, x, y, a0, b0 = i; gd = dist[i]
        if (x, y) == (dx, dy) and dst[1] in (None, l):
            o = [i]
            while par[o[-1]]: o.append(par[o[-1]])
            return o[::-1]
        for a, b, c in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)):
            turn = 0 if (a0, b0) in ((0, 0), (a, b)) else 1.0 if a * a0 + b * b0 > 0 else 20
            j = (l, x + a, y + b, a, b); c += turn
            if 0 <= j[1] < N and 0 <= j[2] < N and not blk[l][j[1], j[2]] and gd + c < dist.get(j, 1e9): dist[j] = gd + c; heapq.heappush(Q, (gd + c + math.hypot(j[1] - dx, j[2] - dy), j, i))
        j = (1 - l, x, y, 0, 0)
        if not vb[x, y] and gd + flip < dist.get(j, 1e9): dist[j] = gd + flip; heapq.heappush(Q, (gd + flip + math.hypot(x - dx, y - dy), j, i))
res = []
def go(net, src, dst, free):
    o = route(src, dst, free)
    if not o: print(net, "NO ROUTE"); return
    xy = lambda c: (round(float(X[c[1]]), 2), round(float(X[c[2]]), 2)); LN = ("F.Cu", "B.Cu"); cur = [tuple(round(v, 3) for v in src[0])]; L0 = o[0][0]; le = 0; nv = 0
    def flush(q, l):
        q = [p for i, p in enumerate(q) if i == 0 or math.dist(p, q[i - 1]) > 1e-6]; r = q[:1]
        for i in range(1, len(q) - 1):
            a, b, c = r[-1], q[i], q[i + 1]
            if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-6: r.append(b)
        r.append(q[-1])
        if len(r) > 1: res.append([net, LN[l], r]); ob[LN[l]].append(LineString(r).buffer(W / 2)); return LineString(r).length
        return 0
    for A, B_ in zip(o, o[1:] + [None]):
        cur.append(xy(A))
        if B_ and B_[0] != A[0]: le += flush(cur, A[0]); v = xy(A); res.append([net, None, v]); nv += 1; [ob[L].append(Point(v).buffer(.25)) for L in ob]; cur = [v]
    cur.append(tuple(round(v, 3) for v in dst[0])); le += flush(cur, o[-1][0]); print(net, round(le), "mm,", nv, "vias")
if __name__ == "__main__":
    P = lambda r, n: pads[r, str(n)]; via = {}
    for v in g["vias"]: via.setdefault(v[0], []).append((v[1], v[2]))
    go("SAY", (P("U4", 4), 1), (P("C15", 1), 0), [(P("U4", 4), 1.0, (1,)), (P("C15", 1), .8, (0,))])
    go("HEARD1", (P("U4", 5), 1), (via["HEARD1"][0], 1), [(P("U4", 5), 1.0, (1,)), (via["HEARD1"][0], .6, (0, 1))])
    a2 = [v for v in via["BUTTON"] if abs(v[0] + 25.5) < .3][0]; go("BUTTON", (a2, None), (P("SW1", 1), 1), [(a2, .8, (0, 1)), (P("SW1", 1), .8, (1,))])
    p0 = [v for v in via["PING"] if abs(v[0] + 18.7) < .01][0]
    go("PING", (p0, None), (P("D54", 1), 0), [(p0, .7, (0, 1)), (P("D54", 1), .8, (0,))])
    go("HEARD4", (P("U4", 20), 1), (via["HEARD4"][0], None), [(P("U4", 20), 1.0, (1,)), (via["HEARD4"][0], .6, (0, 1))])
    # HEARD3 beside the LED data line and HEARD2 beside the TEMP line, so that they cut no ground off
    for net, n, mid in (("HEARD3", 19, [(-18.8, -9.0), (-18.8, 17.8)]), ("HEARD2", 6, [(-6.6, -22.6), (15.4, -22.6)])):
        q = [(P("U4", n), 1)] + [(m, 1) for m in mid] + [(via[net][0], None)]
        for a, b in zip(q, q[1:]): go(net, a, b, [(P("U4", n), 1.0, (1,)), (via[net][0], .6, (0, 1))] + [(m, .5, (1,)) for m in mid])
    c = (20.7, -38.4); go("CHARGER", (P("U4", 7), 1), (c, 0), [(P("U4", 7), 1.0, (1,)), (c, .9, (0,))])
    json.dump(res, open(D + "maplines.json", "w"))

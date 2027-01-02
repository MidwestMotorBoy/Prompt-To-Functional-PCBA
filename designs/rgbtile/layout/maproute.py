"""maproute.py: draws all lines of the Wi-Fi module, PING to side 4 and the line to the button on the finished rest of the park board and writes them to maplines.json, which geometry.py reads. Run after any change of the board: make_board.sh, maproute.py [turns] [seed], make_board.sh. Try a few seeds side by side and take the shortest; 33 turns with seed 6 drew rev V. Two-layer A* on a 0.2 mm grid; only ground pours may be cut."""
import json, re, math, os, sys, subprocess, tempfile, ctypes, numpy as np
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
g["tracks"] = [t for t in g["tracks"] if not any(l and n == t["net"] and same(t["pts"], q) for n, l, q, *_ in old)]; g["vias"] = [v for v in g["vias"] if not any(l is None and n == v[0] and math.dist(q, v[1:3]) < 1e-6 for n, l, q, *_ in old)]
pads, PADS, GP = {}, {"F.Cu": [], "B.Cu": []}, []
ob = {"F.Cu": [], "B.Cu": []}
for f in get(parse(s), "footprint"):
    fx, fy, fr = (num(get(f, "at")[0]) + [0])[:3]; fx -= 150; fy -= 100; ref = [p[2] for p in get(f, "property") if p[1] == "Reference"][0]
    for p in get(f, "pad"):
        pa = num(get(p, "at")[0]) + [0]; c, n = math.cos(math.radians(fr)), math.sin(math.radians(fr)); x, y = pa[0] * c + pa[1] * n + fx, -pa[0] * n + pa[1] * c + fy
        w, h = num(get(p, "size")[0]); th = math.radians(pa[2]); q = Polygon([(x + u * math.cos(th) + v * math.sin(th), y - u * math.sin(th) + v * math.cos(th)) for u, v in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2))])
        l = get(p, "layers")[0][1:] if get(p, "layers") else ["F.Cu"]; pads[ref, p[1]] = (x, y)
        if get(p, "net") and get(p, "net")[0][-1] == "GND" and "*.Cu" not in l: GP.append((x, y, int("B.Cu" in l)))
        for L in ob:
            if L in l or "*.Cu" in l: ob[L].append((get(p, "net")[0][-1] if get(p, "net") else "", q)); PADS[L].append(q)
for t in g["tracks"]: ob[t["layer"]].append((t["net"], LineString(t["pts"]).buffer(t["w"] / 2)))
for z in g["zones"]:
    if z["net"] != "GND": ob[z["layer"]].append((z["net"], Polygon(z["pts"]).buffer(.15)))
for v in g["vias"]: [ob[L].append((v[0], Point(v[1], v[2]).buffer(v[3] / 2))) for L in ob]
for x, y in g["holes"].values(): [ob[L].append(("", Point(x, y).buffer(3.5))) for L in ob]
O_ = g["outline"]; n_ = len(O_) // 2; out = Polygon([p for i in range(n_) for p in O_[i]])        # corner arcs in turn
ant = Polygon(g["ant"])
G, N = .2, 500; X = (np.arange(N) - N // 2) * G; XX, YY = np.meshgrid(X, X, indexing="ij"); LN = ("F.Cu", "B.Cu"); RV = .44
inside = contains_xy(out.buffer(-.75).difference(ant.buffer(.2)), XX, YY); ix = lambda p: (int(round(p[0] / G)) + N // 2, int(round(p[1] / G)) + N // 2)
so = os.path.join(tempfile.mkdtemp(), "astar.so"); subprocess.run(["gcc", "-O2", "-shared", "-fPIC", "-o", so, D + "astar.c", "-lm"], check=True); C = ctypes.CDLL(so)
# how many pieces of copper block each grid point, all nets and per net; objects are drawn into their own small window only, so adding and taking away is quick
cnt, own = {}, {}
def draw(l, net, q, sign=1):
    for r in (.28, .48, RV):
        a = q.buffer(r); x0, y0, x1, y1 = a.bounds; i0, j0 = (max(0, int((v) / G) + N // 2 - 1) for v in (x0, y0)); i1, j1 = (min(N, int((v) / G) + N // 2 + 2) for v in (x1, y1))
        if i1 <= i0 or j1 <= j0: continue
        m = contains_xy(a, XX[i0:i1, j0:j1], YY[i0:i1, j0:j1]).astype(np.int16) * sign
        for k in ((l, r), (l, r, net)):
            if k not in cnt: cnt[k] = np.zeros((N, N), np.int16)
            cnt[k][i0:i1, j0:j1] += m
for l, L in enumerate(LN):
    for net, q in ob[L]: draw(l, net, q)
padv = contains_xy(unary_union([q.buffer(.45) for L in LN for q in PADS[L]] + [box(-42.4, -17.9, -31.1, -15.7)]), XX, YY);          # the box: the module's six bare flash contacts lie there on the board, so no via under them
zero = np.zeros((N, N), np.int16)
def route(net, src, dst, W, cost, flip=14):
    """src, dst: (point, layer index or None for both). Copper of the same net is no obstacle; a via never goes into a pad"""
    f = lambda l, r: (cnt[l, r] - cnt.get((l, r, net), zero)) > 0; r = .28 if W == .2 else .48
    blk = np.stack([f(l, r) | ~inside for l in (0, 1)]).astype(np.uint8); vb = (f(0, RV) | f(1, RV) | padv | ~inside).astype(np.uint8)
    out_ = (ctypes.c_int * 30000)(); la = lambda v: -1 if v is None else v; c = cost.astype(np.float32)
    n = C.route(blk.ctypes.data_as(ctypes.c_char_p), vb.ctypes.data_as(ctypes.c_char_p), c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)), *ix(src[0]), la(src[1]), *ix(dst[0]), la(dst[1]), ctypes.c_float(flip), out_, 10000)
    return [(out_[3 * k + 2], out_[3 * k], out_[3 * k + 1]) for k in range(n)][::-1] if n > 0 else None
def go(net, src, dst, W=.2, cost=np.zeros((2, N, N))):
    """the line as [net, layer or None for a via, points, width if not 0.2] pieces, or None"""
    o = route(net, src, dst, W, cost)
    if not o: return None
    res = []; xy = lambda c: (round(float(X[c[1]]), 2), round(float(X[c[2]]), 2)); cur = [tuple(round(v, 3) for v in src[0])]
    def flush(q, l):
        q = [p for i, p in enumerate(q) if i == 0 or math.dist(p, q[i - 1]) > 1e-6]; r = q[:1]
        for i in range(1, len(q) - 1):
            a, b, c = r[-1], q[i], q[i + 1]
            if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > 1e-6: r.append(b)
        r.append(q[-1])
        if len(r) > 1: res.append([net, LN[l], r] + ([W] if W != .2 else []))
    for A, B_ in zip(o, o[1:] + [None]):
        cur.append(xy(A))
        if B_ and B_[0] != A[0]: flush(cur, A[0]); v = xy(A); res.append([net, None, v]); cur = [v]
    cur.append(tuple(round(v, 3) for v in dst[0])); flush(cur, o[-1][0]); return res
def put(res, sign=1):
    for net, l, q, *w in res:
        if l: draw(LN.index(l), net, LineString(q).buffer((w or [.2])[0] / 2), sign)
        else: [draw(k, net, Point(q).buffer(.25), sign) for k in (0, 1)]
def lost():
    """square mm of ground, both layers, that no longer hangs together with the rest, counting a ground via wherever one fits; and how many ground pads lie in such pieces"""
    from scipy.ndimage import label
    nog = lambda l, r: (cnt[l, r] - cnt.get((l, r, "GND"), zero)) > 0
    A, na = label(~nog(0, .28) & inside); B, nb = label(~nog(1, .28) & inside); v = ~nog(0, RV) & ~nog(1, RV) & ~padv & inside
    for q in g["vias"]:
        if q[0] == "GND": v[ix(q[1:3])] = True
    B = np.where(B, B + na, 0); up = list(range(na + nb + 1))
    def root(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    for a, b in set(zip(A[v].tolist(), B[v].tolist())):
        if a and b: up[root(a)] = root(b)
    size = np.bincount(np.concatenate([A.ravel(), B.ravel()]), minlength=na + nb + 1); tot = {}
    for i in range(1, na + nb + 1): tot[root(i)] = tot.get(root(i), 0) + size[i]
    main = max(tot, key=tot.get); cut = 0
    for x, y, l in GP:
        c = (A, B)[l][ix((x, y))]; cut += bool(c) and root(int(c)) != main
    return (sum(tot.values()) - max(tot.values())) * G * G, cut
if __name__ == "__main__":
    P = lambda r, n: pads[r, str(n)]; via = {}
    for v in g["vias"]: via.setdefault(v[0], []).append((v[1], v[2]))
    U = lambda n: (P("U4", n), 0); B2 = lambda *p: (p, 1); any_ = lambda *p: (p, None); near = lambda net, x, y: (min(via[net], key=lambda v: math.dist(v, (x, y))), None)
    jobs = []; J = lambda *a: jobs.append(a)
    J("3V3", near("3V3", -25.3, -4.4), near("3V3", -31.8, -13.0), .6)
    e3 = near("EN", -19.2, -21.4); J("TEMP_ADC", U(2), near("TEMP_ADC", -16.2, -30.4)); J("EN", U(3), e3); J("EN", e3, near("EN", -13, -16.3))
    J("SAY", U(4), (P("C15", 1), 0)); J("HEARD1", U(5), near("HEARD1", -12, -37.9))
    J("LED_DATA_3V3", U(21), near("LED_DATA_3V3", -18.1, -12.45)); J("MCU_TX", U(22), B2(-15.6, -14.9))
    J("BOOT_LOW", U(16), near("BOOT_LOW", -22.7, -14.8)); J("BOOT_HIGH", U(17), near("BOOT_HIGH", -24.1, -16.2)); J("BUTTON", U(18), near("BUTTON", -25.4, -17.9)); J("BUTTON", near("BUTTON", -19.35, -18.6), (P("SW1", 1), 0))
    J("PING", near("PING", -18.7, -35.9), (P("D54", 1), 0)); J("HEARD4", U(20), near("HEARD4", -38, 12))
    # HEARD3 beside the LED data line and HEARD2 beside the TEMP line, so that they cut no ground off
    for net, n, mid in (("HEARD3", 19, [(-18.8, -9.0), (-18.8, 17.8)]), ("HEARD2", 6, [(-6.6, -22.6), (15.4, -22.6)])):
        q = [U(n)] + [(m, 1) for m in mid] + [(via[net][0], None)]
        jobs += [(net, a, b) for a, b in zip(q, q[1:])]
    J("CHARGER", U(7), ((20.7, -38.4), 0))
    # one line at a time; a line with no way through goes to the front and all start again, and the cells it needs get dearer for the others
    import random; rnd = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 6); first, best = jobs[:1], None; order = jobs[1:]; cost = np.zeros((2, N, N)); cost[1][(XX < -28) & (YY < -16)] = 1.5          # under the module the lines stay on top, so that the ground below is whole
    for turn in range(int(sys.argv[1]) if len(sys.argv) > 1 else 33):
        done, bad = [], []
        for j in first + order:
            r = go(*j[:3], j[3] if len(j) > 3 else .2, cost)
            if r: put(r); done.append((j, r))
            else: bad.append(j)
        L_ = sum(LineString(q).length for _, r in done for n, l, q, *w in r if l) + 5 * sum(l is None for _, r in done for n, l, *w in r); lo, cut = lost(); key = (len(bad) + cut, L_ + 10 * lo)
        if best is None or key < best[0]: best = (key, done, bad); print(turn, "open", len(bad), [b[0] for b in bad], "length with 5 mm a via", round(L_), "ground cut off %.0f mm2," % lo, cut, "ground pads in it", flush=True)
        for _, r in done: put(r, -1)
        if bad: order = bad + [j for j in order if j not in bad]
        else: order = [x[0] for x in best[1]][1:]
        if not bad or turn % 7 == 6: i = rnd.randrange(len(order)); k = rnd.randrange(len(order)); order.insert(k, order.pop(i))
    res = [p for _, r in best[1] for p in r]
    # ground vias wherever there is room around and under the module, so that the lines cut off no piece of ground
    put(res); n = 0; free = lambda x, y: inside[x, y] and not padv[x, y] and not any(cnt[l, RV][x, y] for l in (0, 1))
    for u in np.arange(-44.8, -20, 1.2):
        for v in np.arange(-32, -13.5, 1.2):
            i, k = ix((u, v)); p = (round(float(X[i]), 2), round(float(X[k]), 2))
            if free(i, k) and not (p[0] < -41.9 and p[1] > -17) and all(math.dist(p, q[1:3]) > 2.2 for q in g["vias"] if q[0] == "GND") and all(math.dist(p, r[2]) > 2.2 for r in res if r[0] == "GND"): r = ["GND", None, p]; res.append(r); put([r]); n += 1
    # pieces of ground that no via joins yet get one where the other layer has the main ground, far from everything else
    from scipy.ndimage import label, distance_transform_edt
    nog = lambda l, r: (cnt[l, r] - cnt.get((l, r, "GND"), zero)) > 0
    A, na = label(~nog(0, .28) & inside); B, nb = label(~nog(1, .28) & inside); B = np.where(B, B + na, 0); ok = ~nog(0, RV) & ~nog(1, RV) & ~padv & inside; far = distance_transform_edt(ok)
    size = np.bincount(np.concatenate([A.ravel(), B.ravel()]), minlength=na + nb + 1); size[0] = 0; up = list(range(na + nb + 1))
    def root(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    def join(c):
        if A[c] and B[c]: up[root(A[c])] = root(B[c])
    for v in [q[1:3] for q in g["vias"] if q[0] == "GND"] + [r[2] for r in res if r[0] == "GND" and r[1] is None]: join(ix(v))
    while True:
        tot = {}
        for i in range(1, na + nb + 1): tot[root(i)] = tot.get(root(i), 0) + size[i]
        main = max(tot, key=tot.get); ra = np.array([root(i) for i in range(na + nb + 1)]); ra[0] = -1; a, b = ra[A], ra[B]
        m = ok & (a >= 0) & (b >= 0) & (a != b) & ((a == main) | (b == main))
        if not m.any(): break
        c = np.unravel_index(np.argmax(np.where(m, far, 0)), m.shape); i = b[c] if a[c] == main else a[c]
        if tot[i] * G * G < 2: size[[k for k in range(1, na + nb + 1) if root(k) == i]] = 0; up[i] = main; continue          # a crumb: the board file leaves it out
        r = ["GND", None, (round(float(X[c[0]]), 2), round(float(X[c[1]]), 2))]; res.append(r); put([r]); join(c); n += 1; print("joins %.0f mm2 of ground at" % (tot[i] * G * G), r[2])
    for i, t in sorted(tot.items(), key=lambda q: -q[1])[1:6]: print("  not joined: %.1f mm2 around" % (t * G * G), [(round(float(X[k[0]]), 1), round(float(X[k[1]]), 1)) for k in np.argwhere((ra[A] == i) | (ra[B] == i))[:1]])
    print(n, "ground vias")
    for j, r in best[1]: print(j[0], round(sum(LineString(q).length for n, l, q, *w in r if l)), "mm,", sum(l is None for n, l, *w in r), "vias")
    json.dump(res, open(D + "maplines.json", "w"))

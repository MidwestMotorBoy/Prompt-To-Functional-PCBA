"""pairs.py - coupled differential pairs in the kit's router (er.World): the pseudo-net method (as in ACORN).

  pairs = find_pairs(W, spec)          the board's pairs: two nets of one pair net class whose names differ by
                                       _P/_N, +/-, DP/DM or P/N, or an explicit list "P:N,P:N"
  pair_pass(W, opt, log)               lay every pair that is not laid yet (eroute.py runs it after the power pass)

How a pair is laid
- Sections. A pair is two nets. A series part (the 27 ohm resistors of USB) ends one pair of nets and starts the
  next (USB_DP/USB_DM, then USB_DP_MCU/USB_DM_MCU): each such pair of nets is a section of its own.
- Clusters. The pads of the two nets are grouped: pads whose copper is within EROUTE_PAIR_JOIN (1.5 mm) of each
  other belong to one cluster (a receptacle's doubled pins and an ESD array right behind it are one cluster). A
  cluster that holds pads of both nets is an end of a coupled run; the runs join the clusters along their shortest
  tree. Inside a cluster nothing is coupled: those ties are left to the signal pass (uncoupled breakout).
- Ports. At each end of a run one pad of each net is the port: the pair of pads nearest the other end, kept close
  together. The run leaves the port in the pads' outward direction (or toward the other end) and the P track must
  be on the same side at both ends; a pair whose order flips between its ends needs a crossover and is left to the
  signal pass (said in the log).
- Pseudo-net. The run is searched as one centre line of width 2w+g on one copper layer (a numba search of its own,
  8 directions, with bend, 90 degree and staircase prices) that keeps the clearance from all copper, the pair's
  own pads and routes included, and the pair clearance of every other net (er.World.sd/dd/rd, so a net class with
  a larger clearance is held). Its first and last cells lie within EROUTE_PAIR_BREAK (3 mm) of the port, priced by
  their distance and their offset from the port's centre, so the uncoupled ends are short and alike.
- Tracks. The centre line is drawn as octilinear segments (90 degree corners cut to two 45 degree bends where the
  room allows) and offset by (w+g)/2 to each side with exact geometry (shapely). Every point of both tracks is then
  checked against the router's exact distance stores at the class clearance, and the run must split no pour.
- Breakouts. Each port pad is joined to its track's end by the router's own search (er.World.connect on the run's
  layer only, no via, class width where it fits, else the neck width). A breakout longer than EROUTE_PAIR_BREAK_MAX
  (4 mm) or one that finds no way undoes the run.
- The runs and their breakouts are pinned routes (meta pair=<P>/<N>): later passes, rip-up, improve, retree and quiet
  leave them where they are; the rest of the two nets (connector ties, flow-through joins) is routed as usual.
Not done: pair vias (a run stays on one layer), length or skew tuning (left to KiCad's tuning patterns), crossovers.
Width and gap: the net class's diff_pair_width and diff_pair_gap in the board's .kicad_pro (tools/layout/si/zcalc.py
--write-pro writes them); EROUTE_PAIR_W / EROUTE_PAIR_GAP override. A gap under the board clearance is raised to it.
"""
import os, math, json, time, heapq
import numpy as np
from numba import njit
import er

SKIP_CLASSES = ("Default", "GND", "Power", "HighCurrent", "GateDrive", "Kelvin")
SWAPS = (("_P", "_N"), ("+", "-"), ("DP", "DM"), ("P", "N"))
JOIN_MM = float(os.environ.get("EROUTE_PAIR_JOIN", "1.5"))        # pads this close (copper gap) are one cluster
BREAK_MM = float(os.environ.get("EROUTE_PAIR_BREAK", "3.0"))      # the run starts and ends this near its port
BREAK_MAX = float(os.environ.get("EROUTE_PAIR_BREAK_MAX", "4.0")) # longest breakout track kept
MARGIN = float(os.environ.get("EROUTE_PAIR_MARGIN", "0.02"))      # band half width over w + g/2 (corners)
EC_D, EC_L = 4.0, 2.0                                             # price per mm of a run end from its port, and of its offset across
MIN_RUN = 0.4                                                     # mm: a shorter coupled run is not laid


def _classes(pro):
    """net class name -> (diff_pair_width, diff_pair_gap) from a .kicad_pro"""
    out = {}
    if not pro or not os.path.exists(pro): return out
    try: P = json.load(open(pro))
    except Exception: return out
    for c in P.get("net_settings", {}).get("classes", []):
        if c.get("diff_pair_width") and c.get("diff_pair_gap") is not None:
            out[c["name"]] = (float(c["diff_pair_width"]), float(c["diff_pair_gap"]))
    return out


def _cls(W, n):
    return [c.strip() for c in str(W.cls.get(n, "") or "Default").split(",") if c.strip()] or ["Default"]


def match_names(names, cls_of, is_pair_class):
    """pairs (P, N) among net names: two nets of one class that is_pair_class accepts, whose names differ by one of
    SWAPS (the P side first). Each net is in one pair at most."""
    S = set(names); out = []; used = set()
    for a in sorted(names):
        ca = cls_of(a)
        if not is_pair_class(ca): continue
        for x, y in SWAPS:
            i = a.rfind(x)
            while i >= 0:
                b = a[:i] + y + a[i + len(x):]
                if b in S and cls_of(b) == ca and a not in used and b not in used: out.append((a, b)); used |= {a, b}
                i = a.rfind(x, 0, i)
    return out


def find_pairs(W, spec=None, log=print):
    """The pairs to lay: list of dict(p, n, name, cls, w, gap). spec: None or 'auto' (net class and name match),
    '0' / 'off' (none), or 'P:N,P:N' (these, whatever their class)."""
    spec = (spec if spec is not None else os.environ.get("EROUTE_PAIRS", "auto")).strip()
    if spec.lower() in ("0", "off", "none", ""): return []
    C = _classes(er.STACK_INFO.get("pro"))
    names = {nm: n for n, nm in W.netname.items()}
    cand = []
    if spec.lower() != "auto":
        for w_ in spec.split(","):
            if ":" not in w_: raise ValueError("pairs: '%s' is not P:N" % w_)
            a, b = [s.strip() for s in w_.split(":", 1)]
            for s in (a, b):
                if s not in names:
                    hit = [x for x in names if x.endswith("/" + s)]
                    if len(hit) != 1: raise ValueError("pairs: no net %s on this board" % s)
            a = a if a in names else [x for x in names if x.endswith("/" + a)][0]
            b = b if b in names else [x for x in names if x.endswith("/" + b)][0]
            cand.append((a, b))
    else:
        cand = match_names([a for a in names if a not in er.SOFTNETS], lambda a: ",".join(_cls(W, names[a])),
                           lambda c: not any(x in SKIP_CLASSES for x in c.split(",")) and any(x in C for x in c.split(",")))
    out = []; used = set()
    for a, b in cand:
        if a in used or b in used: continue
        pa, pb = names[a], names[b]
        cl = next((c for c in _cls(W, pa) if c in C), None)
        w, g = C.get(cl, (None, None)) if cl else (None, None)
        if os.environ.get("EROUTE_PAIR_W"): w = float(os.environ["EROUTE_PAIR_W"])
        if os.environ.get("EROUTE_PAIR_GAP"): g = float(os.environ["EROUTE_PAIR_GAP"])
        if w is None:
            log("  pair %s/%s: no diff_pair_width / diff_pair_gap in the .kicad_pro for class %s: not coupled" % (a, b, ",".join(_cls(W, pa)))); continue
        if g < er.CLR - 1e-6:
            log("  pair %s/%s: class gap %.3f under the board clearance %.3f: laid at %.3f" % (a, b, g, er.CLR, er.CLR)); g = er.CLR
        used |= {a, b}
        out.append(dict(p=pa, n=pb, name="%s/%s" % (a, b), cls=cl, w=w, gap=g))
    return out


# ------------------------------------------------------------------ the band search (one layer, direction states)
_DX = np.array([1, 1, 0, -1, -1, -1, 0, 1], np.int64)
_DY = np.array([0, 1, 1, 1, 0, -1, -1, -1], np.int64)


@njit(cache=True)
def _band_search(free, freed, pen, scost, sdir, tcost, tdir, lc, b45, b90, stair, srun, maxn):
    """free/freed [h, w] uint8 (centre line legal for a straight / diagonal step), pen [h, w] price per cell,
    scost/tcost [h, w] price of starting / ending at a cell (inf: not a start / end), sdir/tdir [8] directions a run
    may leave its start / arrive at its end in. A state is (direction, y, x). Returns the cells of the cheapest
    run (y, x pairs, start first) and its price, or an empty array."""
    h, w = free.shape
    A = h * w
    N = 8 * A
    SINK = N
    DX = np.array([1, 1, 0, -1, -1, -1, 0, 1])
    DY = np.array([0, 1, 1, 1, 0, -1, -1, -1])
    dist = np.full(N + 1, np.inf, dtype=np.float32)
    par = np.full(N + 1, -1, dtype=np.int64)
    run = np.zeros(N + 1, dtype=np.int16)
    heap = [(np.float32(0.0), np.int64(-1))]
    heap.pop()
    for y in range(h):
        for x in range(w):
            c = scost[y, x]
            if c < 1e30 and free[y, x]:
                for k in range(8):
                    if sdir[k]:
                        i = k * A + y * w + x
                        dist[i] = c
                        run[i] = srun
                        heapq.heappush(heap, (np.float32(c), np.int64(i)))
    seen = 0
    while len(heap) > 0:
        f, idx = heapq.heappop(heap)
        if f > dist[idx] + 1e-6:
            continue
        if idx == SINK:
            break
        seen += 1
        if seen > maxn:
            break
        k = idx // A
        r = idx - k * A
        y = r // w
        x = r - y * w
        g = dist[idx]
        if tcost[y, x] < 1e30 and tdir[k]:
            ng = g + tcost[y, x]
            if ng < dist[SINK]:
                dist[SINK] = ng
                par[SINK] = idx
                heapq.heappush(heap, (np.float32(ng), np.int64(SINK)))
        for t in (0, 1, 7, 2, 6):
            k2 = (k + t) % 8
            X = x + DX[k2]
            Y = y + DY[k2]
            if X < 0 or Y < 0 or X >= w or Y >= h:
                continue
            if k2 % 2 == 0:
                if not free[Y, X]:
                    continue
                c = lc
            else:
                if not (freed[y, x] and freed[Y, X]):
                    continue
                c = 1.4142 * lc
            c += pen[Y, X]
            if t == 1 or t == 7:
                c += b45
            elif t == 2 or t == 6:
                c += b90
            if t != 0 and run[idx] < srun:
                c += stair
            ng = g + c
            ni = k2 * A + Y * w + X
            if ng < dist[ni]:
                dist[ni] = ng
                par[ni] = idx
                if t != 0:
                    run[ni] = 1
                elif run[idx] < srun:
                    run[ni] = run[idx] + 1
                else:
                    run[ni] = srun
                heapq.heappush(heap, (np.float32(ng), np.int64(ni)))
    if par[SINK] < 0:
        return np.zeros((0, 2), dtype=np.int64), 1e30
    out = []
    cur = par[SINK]
    while cur >= 0:
        r = cur % A
        out.append((r // w, r % w))
        cur = par[cur]
    res = np.zeros((len(out), 2), dtype=np.int64)
    for i in range(len(out)):
        res[i, 0] = out[len(out) - 1 - i][0]
        res[i, 1] = out[len(out) - 1 - i][1]
    return res, float(dist[SINK])


# ------------------------------------------------------------------ geometry helpers
def _pads_of(W, n):
    return [p for p in W.D["pads"] if p.get("_n") == n and not p.get("npth")]


def _boxgap(a, b):
    A, B = a["box"], b["box"]
    return math.hypot(max(B[0] - A[2], A[0] - B[2], 0.0), max(B[1] - A[3], A[1] - B[3], 0.0))


def _clusters(W, P, N):
    """clusters of the pair's pads: [dict(P=[pads], N=[pads], xy=centroid)], only those holding both nets"""
    pads = [(p, 0) for p in _pads_of(W, P)] + [(p, 1) for p in _pads_of(W, N)]
    par = list(range(len(pads)))
    def find(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for i in range(len(pads)):
        for j in range(i + 1, len(pads)):
            if _boxgap(pads[i][0], pads[j][0]) <= JOIN_MM:
                ra, rb = find(i), find(j)
                if ra != rb: par[ra] = rb
    grp = {}
    for i, (p, s) in enumerate(pads): grp.setdefault(find(i), []).append((p, s))
    out = []
    for g in grp.values():
        c = dict(P=[p for p, s in g if s == 0], N=[p for p, s in g if s == 1])
        c["xy"] = (float(np.mean([p["x"] for p, s in g])), float(np.mean([p["y"] for p, s in g])))
        out.append(c)
    return [c for c in out if c["P"] and c["N"]], out


def _tree(cl):
    """the shortest tree over the cluster centroids (Prim): list of (i, j)"""
    if len(cl) < 2: return []
    d = lambda i, j: math.hypot(cl[i]["xy"][0] - cl[j]["xy"][0], cl[i]["xy"][1] - cl[j]["xy"][1])
    inn = {0}; out = []
    while len(inn) < len(cl):
        i, j = min(((i, j) for i in inn for j in range(len(cl)) if j not in inn), key=lambda e: d(*e))
        inn.add(j); out.append((i, j))
    return out


def _outward(W, p):
    """the direction out of a pad, away from its part: along the pad's long side, else from the part's centre"""
    f = next((f for f in W.D.get("fps", []) if f["ref"] == p["ref"]), None)
    if f is None: return None
    b = p["box"]; pw, ph = b[2] - b[0], b[3] - b[1]; dx, dy = p["x"] - f["x"], p["y"] - f["y"]
    if pw > 1.2 * ph and abs(dx) > 1e-3: return (math.copysign(1.0, dx), 0.0)
    if ph > 1.2 * pw and abs(dy) > 1e-3: return (0.0, math.copysign(1.0, dy))
    if abs(dx) < 1e-3 and abs(dy) < 1e-3: return None
    return (math.copysign(1.0, dx), 0.0) if abs(dx) >= abs(dy) else (0.0, math.copysign(1.0, dy))


def _ports(W, c, other_xy, k=4):
    """candidate ports of cluster c toward other_xy, best first: [(P pad, N pad, midpoint, front direction, cost)]. The
    best pair of pads is near the other end and close together."""
    d = lambda p: math.hypot(p["x"] - other_xy[0], p["y"] - other_xy[1])
    out = []
    for p in c["P"]:
        for q in c["N"]:
            cost = d(p) + d(q) + 2 * math.hypot(p["x"] - q["x"], p["y"] - q["y"])
            M = ((p["x"] + q["x"]) / 2, (p["y"] + q["y"]) / 2)
            tw = (other_xy[0] - M[0], other_xy[1] - M[1]); tl = math.hypot(*tw) or 1.0; f = (tw[0] / tl, tw[1] / tl)
            op, oq = _outward(W, p), _outward(W, q)
            if op and oq and p["ref"] == q["ref"] and op != oq: continue      # pads on two sides of one part
            if op and oq and op == oq: f = op          # out of the pads, away from their part
            out.append((p, q, M, f, cost))
    out.sort(key=lambda t: t[4])
    return out[:k]


def _side(port, arriving=False):
    """which side of the run's direction the P pad is on at this port (+1 / -1; 0: on the line)"""
    p, q, M, f = port[:4]
    if arriving: f = (-f[0], -f[1])
    v = f[0] * (p["y"] - M[1]) - f[1] * (p["x"] - M[0])
    return 0 if abs(v) < 1e-6 else (1 if v > 0 else -1)


def _layers_of(p):
    if max(p["drill"]) > 0: return set(range(er.NL))
    return {er.LAYERS.index(l) for l in p["shapes"] if l in er.LAYERS}


def _net_field(W, n, win, L):
    """distance to the nearest copper of another net on layer L, as net n's tracks must see it (masks() of er)"""
    x0, y0, x1, y1 = win
    d = np.minimum(W.sd(n, y0, y1, x0, x1)[L], W.dd(n, y0, y1, x0, x1)[L])
    if W.Rs is not None: d = np.minimum(d, W.rd(n, y0, y1, x0, x1)[L])
    if n in W.small:
        d = np.minimum(d, np.minimum(W.Hs.other(n, y0, y1, x0, x1)[L], W.Hd.other(n, y0, y1, x0, x1)[L]) - (er.HC_CLR - er.CLR))
    elif n in W.hc:
        d = np.minimum(d, np.minimum(W.Ss.other(n, y0, y1, x0, x1)[L], W.Sd.other(n, y0, y1, x0, x1)[L]) - (er.HC_CLR - er.CLR))
    return d.astype(np.float32)


def _band_field(W, P, N, win, L):
    """distance to the nearest copper the pair's band must keep the clearance from: every other net's (with its pair
    clearance) and the pair's own pads and routes"""
    x0, y0, x1, y1 = win
    d = np.minimum(_net_field(W, P, win, L), _net_field(W, N, win, L))
    d = np.minimum(d, np.minimum(W.As.d1[L, y0:y1, x0:x1], W.Ad.d1[L, y0:y1, x0:x1]))
    if W.Rs is not None: d = np.minimum(d, W.Rs.d1[L, y0:y1, x0:x1])
    return d


def _simplify(pts):
    """cell centres of a run -> its corner points"""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = out[-1], pts[i], pts[i + 1]
        d1 = (np.sign(round(b[0] - a[0], 6)), np.sign(round(b[1] - a[1], 6))); d2 = (np.sign(round(c[0] - b[0], 6)), np.sign(round(c[1] - b[1], 6)))
        if d1 != d2: out.append(b)
    out.append(pts[-1])
    return out


def _chamfer(pts, ok, size=0.3):
    """cut each 90 degree corner to two 45 degree bends, as far as `ok(point)` allows"""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = np.array(out[-1]), np.array(pts[i]), np.array(pts[i + 1])
        u, v = b - a, c - b; lu, lv = np.hypot(*u), np.hypot(*v)
        if lu < 1e-9 or lv < 1e-9: continue
        u, v = u / lu, v / lv
        if abs(float(u @ v)) > 0.2: out.append(tuple(b)); continue       # a 45 degree bend (or straight)
        done = False
        for s in (size, size * 0.66, size * 0.4, 0.08):
            s = min(s, 0.45 * lu, 0.45 * lv)
            p1, p2 = b - u * s, b + v * s
            if all(ok(p1 + (p2 - p1) * t) for t in np.linspace(0, 1, 9)):
                out += [tuple(p1), tuple(p2)]; done = True; break
        if not done: out.append(tuple(b))
    out.append(pts[-1])
    return out


def _offset(pts, dist):
    from shapely.geometry import LineString
    ls = LineString(pts)
    o = ls.offset_curve(dist, join_style="mitre", mitre_limit=4.0)
    if o.geom_type != "LineString" or o.is_empty: return None
    cs = [(round(x, 4), round(y, 4)) for x, y in o.coords]
    # offset_curve keeps the direction of the line (shapely 2): make sure, and drop zero-length steps
    if math.hypot(cs[0][0] - pts[0][0], cs[0][1] - pts[0][1]) > math.hypot(cs[-1][0] - pts[0][0], cs[-1][1] - pts[0][1]): cs = cs[::-1]
    out = [cs[0]]
    for q in cs[1:]:
        if math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > 1e-4: out.append(q)
    return out


def _track_ok(W, field, win, L, pts, w, step=0.01):
    """every point of the track (polyline pts, width w) keeps CLR from the copper in `field` (exact store values at
    cell centres, a distance is 1-Lipschitz) and is outside the no-track keep-outs. Returns (ok, worst point)."""
    x0, y0, x1, y1 = win
    need = er.CLR + w / 2 + 0.001
    ko = W.ko_trk[L, y0:y1, x0:x1]
    for a, b in zip(pts, pts[1:]):
        ln = math.hypot(b[0] - a[0], b[1] - a[1]); k = max(2, int(ln / step) + 1)
        t = np.linspace(0, 1, k); X = a[0] + (b[0] - a[0]) * t; Y = a[1] + (b[1] - a[1]) * t
        # each of the four cell centres round a point gives a lower bound d(cell) - |p - cell|: take the best
        fx = np.floor((X - W.X0) / er.G).astype(int); fy = np.floor((Y - W.Y0) / er.G).astype(int)
        if (fx - x0 < 0).any() or (fy - y0 < 0).any() or (fx + 1 - x0 >= x1 - x0).any() or (fy + 1 - y0 >= y1 - y0).any(): return False, (a, b)
        lb = np.full(len(X), -9.0)
        for dx in (0, 1):
            for dy in (0, 1):
                cx, cy = fx + dx, fy + dy
                off = np.hypot(X - (W.X0 + cx * er.G), Y - (W.Y0 + cy * er.G))
                lb = np.maximum(lb, field[cy - y0, cx - x0] - off)
        cx = np.rint((X - W.X0) / er.G).astype(int) - x0; cy = np.rint((Y - W.Y0) / er.G).astype(int) - y0
        bad = (lb < need) | ko[cy, cx]
        if bad.any():
            i = int(np.argmax(bad)); return False, (round(float(X[i]), 3), round(float(Y[i]), 3))
    return True, None


def _length(items):
    return sum(math.hypot(it[4] - it[2], it[5] - it[3]) for it in items if it[0] == "T")


def _label(W, n, win, lab, p):
    x0, y0 = win[0], win[1]
    cx, cy = W.cell(p["x"], p["y"])
    for L in sorted(_layers_of(p)):
        v = lab[L, cy - y0, cx - x0] if 0 <= cy - y0 < lab.shape[1] and 0 <= cx - x0 < lab.shape[2] else 0
        if v: return int(v)
    return 0


def _label_pt(W, win, lab, L, xy):
    x0, y0 = win[0], win[1]
    cx, cy = W.cell(*xy); cx -= x0; cy -= y0
    for r in range(0, 4):
        sub = lab[L, max(cy - r, 0):cy + r + 1, max(cx - r, 0):cx + r + 1]
        v = sub[sub > 0]
        if len(v): return int(np.bincount(v).argmax())
    return 0


def _close_end(W, n, items, e, L):
    """the router ends a breakout inside the run's copper, a little off its end point: cut it at its point nearest
    that end and carry it on to the end exactly (one short track, when legal), so every reader of the board sees the
    two meet"""
    from shapely.geometry import LineString, Point
    tr = [it for it in items if it[0] == "T"]
    if not tr: return items
    # the breakout as one chain from the pad: order its tracks so the end nearest e comes last
    if math.hypot(tr[0][2] - e[0], tr[0][3] - e[1]) < math.hypot(tr[-1][4] - e[0], tr[-1][5] - e[1]):
        tr = [(it[0], it[1], it[4], it[5], it[2], it[3], it[6]) for it in reversed(tr)]
    pts = [(tr[0][2], tr[0][3])] + [(it[4], it[5]) for it in tr]
    if math.hypot(pts[-1][0] - e[0], pts[-1][1] - e[1]) < 1e-4: return items
    ls = LineString(pts); s_ = ls.project(Point(e)); q = ls.interpolate(s_); q = (round(q.x, 4), round(q.y, 4))
    d = math.hypot(q[0] - e[0], q[1] - e[1])
    if d > 0.3: return items
    # the tracks up to q, then q -> e
    out = []; acc = 0.0
    for it in tr:
        ln = math.hypot(it[4] - it[2], it[5] - it[3])
        if acc + ln <= s_ + 1e-6: out.append(it); acc += ln; continue
        if s_ - acc > 1e-4: out.append((it[0], it[1], it[2], it[3], q[0], q[1], it[6]))
        break
    w = min(it[6] for it in tr)
    cx0, cy0 = W.cell(min(q[0], e[0]) - 1, min(q[1], e[1]) - 1); cx1, cy1 = W.cell(max(q[0], e[0]) + 1, max(q[1], e[1]) + 1)
    win = (max(cx0, 0), max(cy0, 0), min(cx1 + 1, W.NX), min(cy1 + 1, W.NY))
    if d > 1e-4:
        if not _track_ok(W, _net_field(W, n, win, L), win, L, [q, e], w)[0]: return items
        out.append(("T", L, q[0], q[1], round(e[0], 4), round(e[1], 4), w))
    return out + [it for it in items if it[0] != "T"]


# ------------------------------------------------------------------ one coupled run
def lay_run(W, pr, A, B, opt, log=print, margin=4.0, avoid=(), avoid_price=4.0):
    """Lay one coupled run of pair pr between port A and port B (each (P pad, N pad, midpoint, front)). Returns a dict
    with the route ids and lengths, or None (nothing is left on the board) with the reason in res['why']."""
    P, N, w, g = pr["p"], pr["n"], pr["w"], pr["gap"]
    s = (w + g) / 2; hb = w + g / 2 + MARGIN
    (pa, na, Ma, fa), (pb, nb, Mb, fb) = A[:4], B[:4]
    sa, sb = _side(A), _side(B, arriving=True)
    if sa * sb <= 0:
        return dict(why="P and N swap sides between %s.%s/%s.%s and %s.%s/%s.%s (needs a crossover)" % (pa["ref"], pa["num"], na["ref"], na["num"], pb["ref"], pb["num"], nb["ref"], nb["num"]))
    side = 1.0 if sa > 0 else -1.0
    lays = [L for L in opt["layers"] if L in (_layers_of(pa) & _layers_of(na) & _layers_of(pb) & _layers_of(nb))]
    if not lays: return dict(why="the four port pads share no routing layer")
    xs = [Ma[0], Mb[0]] + [p["box"][0] for p in (pa, na, pb, nb)] + [p["box"][2] for p in (pa, na, pb, nb)]
    ys = [Ma[1], Mb[1]] + [p["box"][1] for p in (pa, na, pb, nb)] + [p["box"][3] for p in (pa, na, pb, nb)]
    m = margin + BREAK_MM
    cx0, cy0 = W.cell(min(xs) - m, min(ys) - m); cx1, cy1 = W.cell(max(xs) + m, max(ys) + m)
    win = (max(cx0, 0), max(cy0, 0), min(cx1 + 1, W.NX), min(cy1 + 1, W.NY)); x0, y0, x1, y1 = win
    h, wd = y1 - y0, x1 - x0
    Xc = W.X0 + (np.arange(x0, x1) * er.G)[None, :]; Yc = W.Y0 + (np.arange(y0, y1) * er.G)[:, None]
    def endcost(M, f):
        rx, ry = Xc - M[0], Yc - M[1]; dd = np.hypot(rx, ry); fr = rx * f[0] + ry * f[1]; lat = np.abs(rx * f[1] - ry * f[0])
        c = (EC_D * dd + EC_L * lat) / er.G
        return np.where((dd <= BREAK_MM) & (fr > 0), c, np.inf).astype(np.float32)
    def dirs(f, sign):
        return np.array([1 if (sign * (_DX[k] * f[0] + _DY[k] * f[1])) > 0.3 else 0 for k in range(8)], np.uint8)
    best = None; why = "no legal run"
    for L in lays:
        band = _band_field(W, P, N, win, L)
        ko = W.ko_trk[L, y0:y1, x0:x1]
        if W.kdist is not None: ko = ko | (W.kdist[L, y0:y1, x0:x1] < hb + er.TOL_D)
        free = ((band >= er.CLR + hb + er.TOL_O) & ~ko).astype(np.uint8)
        freed = ((band >= er.CLR + hb + er.TOL_D) & ~ko).astype(np.uint8)
        pen = np.zeros((h, wd), np.float32)
        zn = W.znet[L, y0:y1, x0:x1]; zo = (zn >= 0) & (zn != P) & (zn != N)
        zd = np.minimum(W.zdepth[L, y0:y1, x0:x1], 1.2)
        # other nets' pours give way at the router's price; not near the ports, where the breakouts cross them anyway
        near = (np.hypot(Xc - Ma[0], Yc - Ma[1]) <= BREAK_MM) | (np.hypot(Xc - Mb[0], Yc - Mb[1]) <= BREAK_MM)
        pen += np.where(zo & ~near, 0.5 + 12.0 * zd * zd, 0.0).astype(np.float32)
        if W.hard_nets: pen[np.isin(zn, list(W.hard_nets)) & zo] = 5000.0
        ac = W.acc[L, y0:y1, x0:x1]; pen += np.where((ac > 0) & (ac != P + 1) & (ac != N + 1), 6.0, 0.0).astype(np.float32)
        if W.softpen is not None: pen += W.softpen[L, y0:y1, x0:x1]
        if W.hist is not None: pen += W.hist[L, y0:y1, x0:x1]
        if avoid:                      # copper pulled out of the way for this search (power joins): crossing it pays
            am = np.zeros((h, wd), np.uint8); X0w, Y0w = W.X0 + x0 * er.G, W.Y0 + y0 * er.G
            for it in avoid:
                if it[0] == "T" and it[1] == L: er.paint_seg(am, it[2], it[3], it[4], it[5], it[6] / 2 + er.CLR + hb, X0w, Y0w, 1)
                elif it[0] == "V": er.paint_seg(am, it[2], it[3], it[2], it[3], it[4] / 2 + er.CLR + hb, X0w, Y0w, 1)
            pen += am.astype(np.float32) * avoid_price
        sc, tc = endcost(Ma, fa), endcost(Mb, fb)
        for tries in range(3):
            path, cost = _band_search(free, freed, pen, sc, dirs(fa, 1), tc, dirs(fb, -1), float(er.LCOST[L]), 3.0, 40.0, er.STAIR or 12.0, er.STAIR_RUN, 4000000)
            if len(path) < 2: why = "no legal run on %s" % er.LAYERS[L]; break
            pts = [(W.X0 + (x0 + int(c[1])) * er.G, W.Y0 + (y0 + int(c[0])) * er.G) for c in path]
            okp = lambda q: (lambda cx, cy: 0 <= cx - x0 < wd and 0 <= cy - y0 < h and free[cy - y0, cx - x0] > 0)(*W.cell(q[0], q[1]))
            cl = _chamfer(_simplify(pts), okp)
            run = math.hypot(cl[-1][0] - cl[0][0], cl[-1][1] - cl[0][1]) if len(cl) == 2 else sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(cl, cl[1:]))
            if run < MIN_RUN: why = "coupled run only %.2f mm" % run; break
            tp, tn = _offset(cl, side * s), _offset(cl, -side * s)
            if not tp or not tn or len(tp) < 2 or len(tn) < 2: why = "offset failed"; break
            fP, fN = _net_field(W, P, win, L), _net_field(W, N, win, L)
            okP, wP = _track_ok(W, fP, win, L, tp, w); okN, wN = _track_ok(W, fN, win, L, tn, w)
            if not (okP and okN):
                why = "offset track too near other copper at %s on %s" % (wP if not okP else wN, er.LAYERS[L])
                # price the spot out and look again
                q = wP if not okP else wN
                if isinstance(q[0], tuple): q = q[0]
                cx, cy = W.cell(q[0], q[1]); r = int(round((hb + 0.3) / er.G))
                pen[max(cy - y0 - r, 0):cy - y0 + r + 1, max(cx - x0 - r, 0):cx - x0 + r + 1] += 200.0
                continue
            itP = [("T", L, a[0], a[1], b[0], b[1], w) for a, b in zip(tp, tp[1:])]
            itN = [("T", L, a[0], a[1], b[0], b[1], w) for a, b in zip(tn, tn[1:])]
            cut = W.cuts_pour(P, itP) or W.cuts_pour(N, itN)
            if cut is not None:
                M_, Lc, (bx0, by0, bx1, by1) = cut
                if Lc == L:
                    sub = pen[max(by0 - y0, 0):by1 - y0, max(bx0 - x0, 0):bx1 - x0]
                    sub[zn[max(by0 - y0, 0):by1 - y0, max(bx0 - x0, 0):bx1 - x0] == M_] += 800.0
                why = "the run would split a pour of %s" % W.netname.get(M_, M_); continue
            if best is None or cost < best[0]: best = (cost, L, itP, itN, run, tp, tn)
            break
    if best is None: return dict(why=why)
    cost, L, itP, itN, run, tp, tn = best
    meta = dict(pin=True, pair=pr["name"], t=time.time())
    rP = W.add_route(P, itP, dict(meta, trunk=True)); rN = W.add_route(N, itN, dict(meta, trunk=True))
    rids = [rP, rN]; brk = {}
    # breakouts: each port pad to its own track's end, on the run's layer, no via
    ends = [(P, pa, tp[0], "A"), (N, na, tn[0], "A"), (P, pb, tp[-1], "B"), (N, nb, tn[-1], "B")]
    for order in (ends, [ends[1], ends[0], ends[3], ends[2]]):
        laid = []; fail = None
        for n, pad, e, side_ in order:
            win_n, lab, k, cu, thr = W.pieces(n)
            lp, lt = _label(W, n, win_n, lab, pad), _label_pt(W, win_n, lab, L, e)
            if not lp or not lt: fail = "no copper label at %s.%s" % (pad["ref"], pad["num"]); break
            if lp == lt: brk[(n, side_)] = 0.0; continue
            res = W.connect(n, src_piece=lp, only_target=[lt], w=w, neck=opt["neck"], layers=(L,), win=win_n, via_cost=1e4)
            if not res or not res.get("items"): fail = "no breakout from %s.%s" % (pad["ref"], pad["num"]); break
            items = _close_end(W, n, list(res["items"]), e, L)
            ln = _length(items)
            if ln > BREAK_MAX or any(it[0] == "V" for it in items): fail = "breakout from %s.%s is %.1f mm" % (pad["ref"], pad["num"], ln); break
            laid.append(W.add_route(n, items, dict(meta, breakout=True))); brk[(n, side_)] = ln
        if fail is None: rids += laid; break
        W.rip(laid); brk = {}
    if fail is not None:
        W.rip(rids); return dict(why=fail)
    lp_ = _length(itP) + brk.get((P, "A"), 0) + brk.get((P, "B"), 0); ln_ = _length(itN) + brk.get((N, "A"), 0) + brk.get((N, "B"), 0)
    return dict(rids=rids, layer=L, run=run, lenP=lp_, lenN=ln_, brk=brk, trunkP=_length(itP), trunkN=_length(itN))


def _items_ok(W, n, items):
    """are these tracks and vias of net n legal on the board as it stands (exact store values, as lay_run checks)?"""
    xs = [v for it in items for v in ((it[2], it[4]) if it[0] == "T" else (it[2],))]
    ys = [v for it in items for v in ((it[3], it[5]) if it[0] == "T" else (it[3],))]
    m = 1.5
    cx0, cy0 = W.cell(min(xs) - m, min(ys) - m); cx1, cy1 = W.cell(max(xs) + m, max(ys) + m)
    win = (max(cx0, 0), max(cy0, 0), min(cx1 + 1, W.NX), min(cy1 + 1, W.NY)); x0, y0, x1, y1 = win
    fields = {}
    for it in items:
        if it[0] == "T":
            if it[1] not in fields: fields[it[1]] = _net_field(W, n, win, it[1])
            if not _track_ok(W, fields[it[1]], win, it[1], [(it[2], it[3]), (it[4], it[5])], it[6])[0]: return False
        else:
            cx, cy = W.cell(it[2], it[3]); off = math.hypot(it[2] - (W.X0 + cx * er.G), it[3] - (W.Y0 + cy * er.G))
            d = min(float(_net_field(W, n, win, L)[cy - y0, cx - x0]) for L in range(er.NL))
            hole = min(float(W.hole_s[cy, cx]), float(W.hole_d[cy, cx]))
            if d - off < er.CLR + it[4] / 2 or hole - off < er.HOLE2HOLE + it[5] / 2 or W.ko_via[cy, cx]: return False
    return True


def lay_moving_power(W, pr, A, B, opt, log=print):
    """lay_run where pinned power-pass joins (er.relayable) are in the way: they are pulled, the run is searched with
    a price on their old copper, and each join that the run now blocks is laid again around it (eroute.power_relay:
    its own two ends, its width, the power pass's prices); the rest go back as they were. Everything is undone when
    a join cannot be laid again."""
    import eroute
    P, N = pr["p"], pr["n"]
    xs = [p["x"] for p in (A[0], A[1], B[0], B[1])]; ys = [p["y"] for p in (A[0], A[1], B[0], B[1])]
    bx0, by0, bx1, by1 = min(xs) - 6, min(ys) - 6, max(xs) + 6, max(ys) + 6
    def inbox(it):
        ex = (it[2], it[4]) if it[0] == "T" else (it[2],); ey = (it[3], it[5]) if it[0] == "T" else (it[3],)
        return max(ex) >= bx0 and min(ex) <= bx1 and max(ey) >= by0 and min(ey) <= by1
    pw = [r for r, rec in W.dyn.items() if rec["net"] not in (P, N) and er.relayable(rec["meta"]) and rec["meta"].get("power") and any(inbox(it) for it in rec["items"])]
    if not pw: return dict(why="no power join to move")
    snap = W.snapshot(); old = [(W.dyn[r]["net"], dict(W.dyn[r]["meta"]), list(W.dyn[r]["items"])) for r in pw]
    W.rip(pw)
    res = lay_run(W, pr, A, B, opt, log, avoid=[it for _, _, its in old for it in its])
    if not res or "rids" not in res:
        W.restore(snap); return dict(why=(res or {}).get("why", "no run") + " (with the power joins pulled too)")
    moved = []
    for m, meta, items in sorted(old, key=lambda o: -float(o[1].get("power") or 0)):
        if _items_ok(W, m, items): W.add_route(m, items, meta); continue
        if not eroute.power_relay(W, m, meta, items, opt):
            W.restore(snap); return dict(why="power join of %s could not be laid round the run" % W.netname[m])
        moved.append(W.netname[m])
    res["moved"] = moved
    log("  pair %s: power joins laid again round the run: %s" % (pr["name"], ", ".join(moved) or "none"))
    res["rids"] = [r for r in res["rids"] if r in W.dyn]
    return res


def pair_pass(W, opt, log=print, spec=None):
    """Lay the coupled runs of every pair (find_pairs) that has none yet. Returns (runs laid, runs left to the
    signal pass)."""
    t0 = time.time()
    try: prs = find_pairs(W, spec, log)
    except ValueError as e: log("pairs: %s" % e); return 0, 0
    if not prs: return 0, 0
    done = left = 0
    for pr in prs:
        P, N = pr["p"], pr["n"]
        if any(rec["meta"].get("pair") == pr["name"] for rec in W.dyn.values()):
            log("  pair %s: laid in an earlier pass, kept" % pr["name"]); continue
        if W.net_window(P) is None or W.net_window(N) is None: continue
        cl, allc = _clusters(W, P, N)
        if len(cl) < 2:
            log("  pair %s: its pads make %d cluster%s with both nets: nothing to couple" % (pr["name"], len(cl), "" if len(cl) == 1 else "s")); continue
        for i, j in _tree(cl):
            ca, cb = _ports(W, cl[i], cl[j]["xy"]), _ports(W, cl[j], cl[i]["xy"])
            # pairs of ports, cheapest first; the P pad must be on the same side of the run at both ends (a
            # receptacle's doubled pins give a choice: A6/A7 or B6/A7 ...)
            combos = sorted(((a, b) for a in ca for b in cb), key=lambda ab: ab[0][4] + ab[1][4])
            good = [(a, b) for a, b in combos if _side(a) * _side(b, arriving=True) > 0]
            res = None; tag = ""
            for A, B in (good[:3] or combos[:1]):
                tag = "%s.%s/%s.%s -> %s.%s/%s.%s" % (A[0]["ref"], A[0]["num"], A[1]["ref"], A[1]["num"], B[0]["ref"], B[0]["num"], B[1]["ref"], B[1]["num"])
                res = lay_run(W, pr, A, B, opt, log)
                if (res is None or "rids" not in res) and good:
                    res2 = lay_run(W, pr, A, B, opt, log, margin=9.0)
                    if res2 and "rids" in res2: res = res2
                if (res is None or "rids" not in res) and good and os.environ.get("EROUTE_PAIR_MOVE", "1") == "1":
                    res2 = lay_moving_power(W, pr, A, B, opt, log)
                    if res2 and "rids" in res2: res = res2
                if res and "rids" in res: break
            if res and "rids" in res:
                done += 1
                b = res["brk"]
                log("  pair %s %s: coupled %.1f mm on %s at %.3f / %.3f mm; breakouts P %.1f + %.1f, N %.1f + %.1f mm; P %.2f N %.2f mm (skew %.2f)" % (
                    pr["name"], tag, res["run"], er.LAYERS[res["layer"]], pr["w"], pr["gap"], b.get((P, "A"), 0), b.get((P, "B"), 0), b.get((N, "A"), 0), b.get((N, "B"), 0),
                    res["lenP"], res["lenN"], abs(res["lenP"] - res["lenN"])))
            else:
                left += 1; log("  pair %s %s: not coupled (%s): left to the signal pass" % (pr["name"], tag, (res or {}).get("why", "?")))
    log("pairs: %d coupled runs laid, %d left to the signal pass, %.1f s" % (done, left, time.time() - t0))
    return done, left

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
Via pairs: with EROUTE_PAIR_VIAS=1 (off by default; the usbhub pack turns it on) and two or more pair layers (EROUTE_PAIR_LAYERS, default the outer
routing layers) the run is searched over all of them at once (lay_run_ml): a layer change puts one via of each net side
by side across the run, priced EROUTE_PAIR_VIA_COST cells, with a ground via beside each pair (EROUTE_PAIR_STITCH).
Not done: length or skew tuning (left to KiCad's tuning patterns), crossovers.
Width and gap: the net class's diff_pair_width and diff_pair_gap in the board's .kicad_pro (tools/layout/si/zcalc.py
--write-pro writes them); EROUTE_PAIR_W / EROUTE_PAIR_GAP override. A gap under the board clearance is raised to it.
"""
import os, re, math, json, time, heapq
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


def _track_widths(pro):
    """net class name -> track_width from a .kicad_pro"""
    try: P = json.load(open(pro))
    except Exception: return {}
    return {c["name"]: float(c["track_width"]) for c in P.get("net_settings", {}).get("classes", []) if c.get("track_width")}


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


@njit(cache=True)
def _band_search_ml(free, freed, pen, vp, scost, sdir, tcost, tdir, lc, b45, b90, stair, srun, vcost, maxn, m45, m90, vmin):
    """_band_search over several layers: free/freed/pen/scost/tcost [nl, h, w]; lc [nl] price per cell per layer;
    vp [4, h, w] uint8: a via pair (one via per net, side by side across the run) is legal at this cell for a run in
    direction k (vp[k % 4]). A state is (layer, direction, y, x); a layer change costs vcost and keeps the direction.
    The run must go straight for two cells before a via pair and for two cells after it. Returns the cells (layer, y,
    x; start first) and the price, or an empty array. A 45 degree bend needs m45 straight cells since the last bend,
    a 90 degree bend m90 (so the inner track of a turn never folds back on itself); a via pair needs vmin cells on
    its layer since the start or the last via pair, and so does the end."""
    nl, h, w = free.shape
    A = h * w
    LA = 8 * A
    N = nl * LA
    SINK = N
    DX = np.array([1, 1, 0, -1, -1, -1, 0, 1])
    DY = np.array([0, 1, 1, 1, 0, -1, -1, -1])
    dist = np.full(N + 1, np.inf, dtype=np.float32)
    par = np.full(N + 1, -1, dtype=np.int64)
    run = np.zeros(N + 1, dtype=np.int16)
    lst = np.zeros(N + 1, dtype=np.int16)
    heap = [(np.float32(0.0), np.int64(-1))]
    heap.pop()
    for l in range(nl):
        for y in range(h):
            for x in range(w):
                c = scost[l, y, x]
                if c < 1e30 and free[l, y, x]:
                    for k in range(8):
                        if sdir[k]:
                            i = l * LA + k * A + y * w + x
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
        l = idx // LA
        r0 = idx - l * LA
        k = r0 // A
        r = r0 - k * A
        y = r // w
        x = r - y * w
        g = dist[idx]
        rn = run[idx]
        ls = lst[idx]
        if tcost[l, y, x] < 1e30 and tdir[k] and rn > 0 and ls >= vmin:
            ng = g + tcost[l, y, x]
            if ng < dist[SINK]:
                dist[SINK] = ng
                par[SINK] = idx
                heapq.heappush(heap, (np.float32(ng), np.int64(SINK)))
        # a via pair: straight for two cells before it, the same direction after it
        if rn >= 2 and ls >= vmin and vp[k % 4, y, x]:
            for l2 in range(nl):
                if l2 == l or not free[l2, y, x]:
                    continue
                ni = l2 * LA + k * A + y * w + x
                ng = g + vcost
                if ng < dist[ni]:
                    dist[ni] = ng
                    par[ni] = idx
                    run[ni] = -2
                    lst[ni] = 0
                    heapq.heappush(heap, (np.float32(ng), np.int64(ni)))
        for t in (0, 1, 7, 2, 6):
            if t != 0 and rn < 0:
                continue                        # no bend within two cells after a via pair
            if (t == 1 or t == 7) and rn < m45:
                continue
            if (t == 2 or t == 6) and rn < m90:
                continue
            k2 = (k + t) % 8
            X = x + DX[k2]
            Y = y + DY[k2]
            if X < 0 or Y < 0 or X >= w or Y >= h:
                continue
            if k2 % 2 == 0:
                if not free[l, Y, X]:
                    continue
                c = lc[l]
            else:
                if not (freed[l, y, x] and freed[l, Y, X]):
                    continue
                c = 1.4142 * lc[l]
            c += pen[l, Y, X]
            if t == 1 or t == 7:
                c += b45
            elif t == 2 or t == 6:
                c += b90
            if t != 0 and rn < srun:
                c += stair
            ng = g + c
            ni = l * LA + k2 * A + Y * w + X
            if ng < dist[ni]:
                dist[ni] = ng
                par[ni] = idx
                lst[ni] = ls + 1 if ls < 30000 else ls
                if t != 0:
                    run[ni] = 1
                elif rn < 0:
                    run[ni] = rn + 1 if rn < -1 else 1
                elif rn < srun:
                    run[ni] = rn + 1
                else:
                    run[ni] = srun
                heapq.heappush(heap, (np.float32(ng), np.int64(ni)))
    if par[SINK] < 0:
        return np.zeros((0, 3), dtype=np.int64), 1e30
    out = []
    cur = par[SINK]
    while cur >= 0:
        l = cur // LA
        r = cur % A
        out.append((l, r // w, r % w))
        cur = par[cur]
    res = np.zeros((len(out), 3), dtype=np.int64)
    for i in range(len(out)):
        res[i, 0] = out[len(out) - 1 - i][0]
        res[i, 1] = out[len(out) - 1 - i][1]
        res[i, 2] = out[len(out) - 1 - i][2]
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


def _ports(W, c, other_xy, k=4, linked=False):
    """candidate ports of cluster c toward other_xy, best first: [(P pad, N pad, midpoint, front direction, cost)]. The
    best pair of pads is near the other end and close together."""
    d = lambda p: math.hypot(p["x"] - other_xy[0], p["y"] - other_xy[1])
    # a cluster that holds a connector and a part behind it (a flow-through ESD array): the run leaves from the pads
    # farthest from the connector, so the connector's pins tie to the array's entry pads and nothing hangs off the line
    jp = [p for p in c["P"] + c["N"] if re.match(r"(J|P|CN|X)\d", p["ref"])]
    other_refs = {p["ref"] for p in c["P"] + c["N"]} - {p["ref"] for p in jp}
    dj = (lambda p: 0.0 if p in jp else -3.0 * min(math.hypot(p["x"] - j["x"], p["y"] - j["y"]) for j in jp)) if jp and other_refs else (lambda p: 0.0)
    out = []
    far = None
    if jp and other_refs and linked:
        # the links to the connector are laid (_lay_links): the run leaves from each net's pad farthest from it, the
        # pads next to the connector hold its links
        dist = lambda p: min(math.hypot(p["x"] - j["x"], p["y"] - j["y"]) for j in jp)
        far = {id(max((p for p in c[s] if p not in jp), key=dist)) for s in ("P", "N") if any(p not in jp for p in c[s])}
    for p in c["P"]:
        for q in c["N"]:
            if jp and other_refs and (p in jp or q in jp): continue
            if far is not None and (id(p) not in far or id(q) not in far): continue
            cost = d(p) + d(q) + 2 * math.hypot(p["x"] - q["x"], p["y"] - q["y"]) + dj(p) + dj(q)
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
    if VIAS:
        pl = pair_layers(opt)
        if len(pl) >= 2:
            res = lay_run_ml(W, pr, A, B, opt, pl, log, margin=margin, avoid=avoid, avoid_price=avoid_price)
            if res and "rids" not in res and "breakout from" in res.get("why", "") and SWAP:
                # a pad's breakout is fenced off on its own layer (a pour or a track between the pads): start the run on
                # the other layer, each line dropping through its own via next to its pad
                r2 = lay_run_ml(W, pr, A, B, opt, pl, log, margin=margin, avoid=avoid, avoid_price=avoid_price, a_off=True)
                if r2 and "rids" in r2: return r2
                if os.environ.get("PAIR_DEBUG"): log("    start on the other layer: %s" % (r2 or {}).get("why"))
            return res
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
            res = W.connect(n, src_piece=lp, only_target=[lt], w=w, neck=opt["neck"], layers=(L,), win=win_n, via_cost=1e4, exact_w=True)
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


# ------------------------------------------------------------------ runs that change layer (via pairs)
SWAP = os.environ.get("EROUTE_PAIR_SWAP", "1") != "0"              # with VIAS: a pair whose lines swap sides crosses over at one end
XO_EXPLICIT = os.environ.get("EROUTE_PAIR_XO_EXPLICIT", "1") != "0"   # crossover vias placed by rule (splayed stub), not searched
SWAP_VIA = float(os.environ.get("EROUTE_PAIR_SWAP_VIA", "30"))   # via price in a crossover breakout
VIAS = os.environ.get("EROUTE_PAIR_VIAS", "0") != "0"             # runs may change layer through a via pair
VIA_COST = float(os.environ.get("EROUTE_PAIR_VIA_COST", "200"))    # price of one via pair, in cells of track (200 = 10 mm)
STITCH = os.environ.get("EROUTE_PAIR_STITCH", "1") != "0"         # a ground via beside each via pair


def pair_layers(opt):
    """the layers a coupled run may use: EROUTE_PAIR_LAYERS (names or indices), else the outer routing layers (the
    layers whose impedance the net class width and gap were written for; an inner layer between two planes is a
    stripline and wants another width)"""
    env = os.environ.get("EROUTE_PAIR_LAYERS", "").strip()
    if env:
        out = []
        for s in env.split(","):
            s = s.strip()
            out.append(int(s) if s.isdigit() else er.LAYERS.index(s))
        return [L for L in out if L in opt["layers"]]
    return [L for L in opt["layers"] if L in (0, er.NL - 1)]


def _via_pair_masks(W, P, N, win, sv):
    """vp [4, h, w]: a via of P and a via of N at +-sv across a run in direction k (k % 4) from this cell are both
    legal: clearance on every layer to all copper the band keeps clear of, hole to hole, no via keep-out, not on an
    SMD pad"""
    x0, y0, x1, y1 = win; h, wd = y1 - y0, x1 - x0
    need = er.CLR + er.VIA_D / 2 + er.TOL_O
    d = np.full((h, wd), np.inf, np.float32)
    for L in range(er.NL): d = np.minimum(d, _band_field(W, P, N, win, L))
    hole = np.minimum(W.hole_s[y0:y1, x0:x1], W.hole_d[y0:y1, x0:x1])
    ok = (d >= need) & ~W.ko_via[y0:y1, x0:x1] & (hole >= er.HOLE2HOLE + er.VIA_DRILL / 2 + er.TOL_O) & (W.smd[y0:y1, x0:x1] == 0)
    vp = np.zeros((4, h, wd), np.uint8)
    for k in range(4):
        nx, ny = -float(_DY[k]), float(_DX[k]); ln = math.hypot(nx, ny); nx, ny = nx / ln, ny / ln
        ox, oy = int(round(sv * nx / er.G)), int(round(sv * ny / er.G))
        a = np.zeros_like(ok); b = np.zeros_like(ok)
        # a[y, x] = ok[y + oy, x + ox]; b[y, x] = ok[y - oy, x - ox]
        def shift(src, dy, dx):
            out = np.zeros_like(src)
            ys0, ys1 = max(0, -dy), min(h, h - dy); xs0, xs1 = max(0, -dx), min(wd, wd - dx)
            if ys1 > ys0 and xs1 > xs0: out[ys0:ys1, xs0:xs1] = src[ys0 + dy:ys1 + dy, xs0 + dx:xs1 + dx]
            return out
        vp[k] = (shift(ok, oy, ox) & shift(ok, -oy, -ox)).astype(np.uint8)
    return vp


def _via_ok(W, n, x, y, field_min, win):
    x0, y0 = win[0], win[1]
    cx, cy = W.cell(x, y); off = math.hypot(x - (W.X0 + cx * er.G), y - (W.Y0 + cy * er.G))
    if not (0 <= cy - y0 < field_min.shape[0] and 0 <= cx - x0 < field_min.shape[1]): return False
    hole = min(float(W.hole_s[cy, cx]), float(W.hole_d[cy, cx]))
    return (float(field_min[cy - y0, cx - x0]) - off >= er.CLR + er.VIA_D / 2 and hole - off >= er.HOLE2HOLE + er.VIA_DRILL / 2
            and not W.ko_via[cy, cx] and W.smd[cy, cx] == 0)


def _stitch(W, joints, s_out, log):
    """a via of the reference plane's net beside each via pair, on its outer side (the return current's way between
    the two reference layers); kept only where legal. Returns the number laid."""
    if not er.PLANES or not er.SOFTNETS: return 0
    laid = 0
    for C, u in joints:
        cx, cy = W.cell(*C)
        net = next((W.netid[s_] for s_ in er.SOFTNETS if s_ in W.netid), None)     # the plane net (board.sh SOFTNETS)
        if net is None: continue
        f = (u[1], -u[0])
        for sgn in (1, -1):
            for extra, along in ((0.0, 0.0), (0.15, 0.0), (0.0, 0.5), (0.0, -0.5), (0.3, 0.0), (0.0, 1.0), (0.0, -1.0)):
                q = (round(C[0] + sgn * u[0] * (s_out + extra) + f[0] * along, 4), round(C[1] + sgn * u[1] * (s_out + extra) + f[1] * along, 4))
                it = ("V", -1, q[0], q[1], er.VIA_D, er.VIA_DRILL)
                if _items_ok(W, net, [it]):
                    W.add_route(net, [it], dict(pin=True, stitch=True, t=time.time())); laid += 1; break
    return laid


def _xo_breakout(W, n, pad, e, L, d, out, w, neck, pl):
    """a crossover breakout: from the line's end e on layer L a short splayed stub (along d, outward by out) to a via,
    then on the pad's layer pl from the via to the pad. The other line's breakout crosses this one's stub or line on
    the other layer. Returns items or None."""
    for a, b in ((0.3, 0.2), (0.45, 0.25), (0.2, 0.3), (0.6, 0.35), (0.3, 0.45), (0.8, 0.2), (0.05, 0.35), (0.1, 0.55), (0.35, 0.7), (0.7, 0.6), (1.0, 0.3), (1.2, 0.6), (0.0, 0.8)):
        v = (round(e[0] + d[0] * a + out[0] * b, 4), round(e[1] + d[1] * a + out[1] * b, 4))
        stub = [("T", L, round(e[0], 4), round(e[1], 4), v[0], v[1], w), ("V", -1, v[0], v[1], er.VIA_D, er.VIA_DRILL)]
        # checked from a little way along: its first point is the line's end, which sits at exactly the pair gap from
        # the other line (and the stub only moves away from it)
        q = (e[0] + (v[0] - e[0]) * 0.25, e[1] + (v[1] - e[1]) * 0.25)
        chk_ = [("T", L, round(q[0], 4), round(q[1], 4), v[0], v[1], w), stub[1]]
        if not _items_ok(W, n, chk_):
            if os.environ.get("PAIR_DEBUG"): print("      xo %s a %.2f b %.2f via (%.2f, %.2f): stub not legal %s" % (W.netname[n], a, b, v[0], v[1], [it for it in chk_ if not _items_ok(W, n, [it])]))
            continue
        rid = W.add_route(n, stub, dict(pin=True, t=time.time()))
        win_n, lab, k, cu, thr = W.pieces(n)
        lp, lt = _label(W, n, win_n, lab, pad), _label_pt(W, win_n, lab, pl, v)
        res = W.connect(n, src_piece=lp, only_target=[lt], w=w, neck=neck, layers=(pl,), win=win_n, via_cost=1e4, exact_w=True) if lp and lt and lp != lt else None
        W.rip([rid])
        if os.environ.get("PAIR_DEBUG"): print("      xo %s a %.2f b %.2f via (%.2f, %.2f): labels %s %s, path %s" % (W.netname[n], a, b, v[0], v[1], lp, lt, bool(res and res.get("items"))))
        if res and res.get("items") and not any(it[0] == "V" for it in res["items"]):
            items = _close_end(W, n, list(res["items"]), v, pl)
            return stub + items
    return None


def lay_run_ml(W, pr, A, B, opt, lays, log=print, margin=4.0, avoid=(), avoid_price=4.0, a_off=False):
    """lay_run with via pairs: one search over the pair layers; a layer change puts one via of each net side by side
    across the run (pitch: the via size plus the clearance, or the track pitch if larger), with a short jog from the
    tracks to the vias, and a ground via beside each pair (STITCH)."""
    P, N, w, g = pr["p"], pr["n"], pr["w"], pr["gap"]
    s = (w + g) / 2; hb = w + g / 2 + MARGIN
    sv = max(s, (er.VIA_D + er.CLR) / 2 + 0.005, (er.VIA_DRILL + er.HOLE2HOLE) / 2 + 0.005)
    (pa, na, Ma, fa), (pb, nb, Mb, fb) = A[:4], B[:4]
    sa, sb = _side(A), _side(B, arriving=True)
    la_, lb_ = _layers_of(pa) & _layers_of(na), _layers_of(pb) & _layers_of(nb)
    swap = sa * sb <= 0
    if swap and (not SWAP or sa == 0 or not [L for L in lays if L not in lb_]):
        return dict(why="P and N swap sides between %s.%s/%s.%s and %s.%s/%s.%s (needs a crossover)" % (pa["ref"], pa["num"], na["ref"], na["num"], pb["ref"], pb["num"], nb["ref"], nb["num"]))
    side = 1.0 if sa > 0 else -1.0
    # a swap (crossover) at end B: the run ends on a layer the end pads are not on, and each line's breakout drops
    # through its own via to its pad; seen from above one breakout crosses the other line's end on the other layer
    # (what a person does under a chip whose pins come in the mirror order)
    lbr = [L for L in lays if L not in lb_] if swap else None
    lar = [L for L in lays if L not in la_] if a_off else None
    if a_off and not lar: return dict(why="no other layer to start on")
    if not (a_off or any(L in la_ for L in lays)) or not (swap or any(L in lb_ for L in lays)): return dict(why="no pair layer at one end")
    xs = [Ma[0], Mb[0]] + [p["box"][0] for p in (pa, na, pb, nb)] + [p["box"][2] for p in (pa, na, pb, nb)]
    ys = [Ma[1], Mb[1]] + [p["box"][1] for p in (pa, na, pb, nb)] + [p["box"][3] for p in (pa, na, pb, nb)]
    m = margin + BREAK_MM
    cx0, cy0 = W.cell(min(xs) - m, min(ys) - m); cx1, cy1 = W.cell(max(xs) + m, max(ys) + m)
    win = (max(cx0, 0), max(cy0, 0), min(cx1 + 1, W.NX), min(cy1 + 1, W.NY)); x0, y0, x1, y1 = win
    h, wd = y1 - y0, x1 - x0; nl = len(lays)
    Xc = W.X0 + (np.arange(x0, x1) * er.G)[None, :]; Yc = W.Y0 + (np.arange(y0, y1) * er.G)[:, None]
    def endcost(M, f, dmin=0.0, latmin=0.0):
        rx, ry = Xc - M[0], Yc - M[1]; dd = np.hypot(rx, ry); fr = rx * f[0] + ry * f[1]; lat = np.abs(rx * f[1] - ry * f[0])
        c = (EC_D * dd + EC_L * np.abs(lat - latmin)) / er.G
        return np.where((dd <= BREAK_MM + dmin) & (fr > dmin) & (lat >= latmin), c, np.inf).astype(np.float32)
    def dirs(f, sign):
        return np.array([1 if (sign * (_DX[k] * f[0] + _DY[k] * f[1])) > 0.3 else 0 for k in range(8)], np.uint8)
    free = np.zeros((nl, h, wd), np.uint8); freed = np.zeros((nl, h, wd), np.uint8); pen = np.zeros((nl, h, wd), np.float32)
    sc = np.full((nl, h, wd), np.inf, np.float32); tc = np.full((nl, h, wd), np.inf, np.float32)
    # a run that ends (or starts) on a layer its pads are not on leaves room in front of them for the two vias
    xo_d = float(os.environ.get("EROUTE_PAIR_XO_D", str(round(2 * er.VIA_D + er.CLR + 0.4, 3))))
    # a crossover end: the run ends beside the pads, not in front of them, so that one line's breakout can cross over
    # the other line on the pads' layer (one via each, staggered)
    xo_l = float(os.environ.get("EROUTE_PAIR_XO_LAT", str(round(s + er.VIA_D, 3))))
    scA, tcB = endcost(Ma, fa, xo_d if a_off else 0.0), endcost(Mb, fb, xo_d if swap else 0.0, xo_l if swap else 0.0)
    near = (np.hypot(Xc - Ma[0], Yc - Ma[1]) <= BREAK_MM) | (np.hypot(Xc - Mb[0], Yc - Mb[1]) <= BREAK_MM)
    for i, L in enumerate(lays):
        band = _band_field(W, P, N, win, L)
        ko = W.ko_trk[L, y0:y1, x0:x1]
        if W.kdist is not None: ko = ko | (W.kdist[L, y0:y1, x0:x1] < hb + er.TOL_D)
        free[i] = ((band >= er.CLR + hb + er.TOL_O) & ~ko); freed[i] = ((band >= er.CLR + hb + er.TOL_D) & ~ko)
        zn = W.znet[L, y0:y1, x0:x1]; zo = (zn >= 0) & (zn != P) & (zn != N)
        zd = np.minimum(W.zdepth[L, y0:y1, x0:x1], 1.2)
        pen[i] += np.where(zo & ~near, 0.5 + 12.0 * zd * zd, 0.0).astype(np.float32)
        if W.hard_nets: pen[i][np.isin(zn, list(W.hard_nets)) & zo] = 5000.0
        ac = W.acc[L, y0:y1, x0:x1]; pen[i] += np.where((ac > 0) & (ac != P + 1) & (ac != N + 1), 6.0, 0.0).astype(np.float32)
        if W.softpen is not None: pen[i] += W.softpen[L, y0:y1, x0:x1]
        if W.hist is not None: pen[i] += W.hist[L, y0:y1, x0:x1]
        if avoid:                      # copper pulled out of the way for this search (power joins): crossing it pays
            am = np.zeros((h, wd), np.uint8); X0w, Y0w = W.X0 + x0 * er.G, W.Y0 + y0 * er.G
            for it in avoid:
                if it[0] == "T" and it[1] == L: er.paint_seg(am, it[2], it[3], it[4], it[5], it[6] / 2 + er.CLR + hb, X0w, Y0w, 1)
                elif it[0] == "V": er.paint_seg(am, it[2], it[3], it[2], it[3], it[4] / 2 + er.CLR + hb, X0w, Y0w, 1)
            pen[i] += am.astype(np.float32) * avoid_price
            for it in avoid:           # items that carry their own price (the bus corridors of other pairs)
                if len(it) > 7 and it[0] == "T" and it[1] == L:
                    bm = np.zeros((h, wd), np.uint8); er.paint_seg(bm, it[2], it[3], it[4], it[5], it[6] / 2 + er.CLR + hb, X0w, Y0w, 1)
                    pen[i] += bm.astype(np.float32) * (float(it[7]) - avoid_price)
        nbl = L + 1 if L == 0 else L - 1 if L == er.NL - 1 else None
        if nbl is not None and nbl not in er.PLANES:
            # the run's reference is the next layer, which is not a plane: where another net pours there the run has
            # no ground under it (the grade's plane check), so those cells cost
            zr = W.znet[nbl, y0:y1, x0:x1]; gid = [W.netid[s_] for s_ in er.SOFTNETS if s_ in W.netid]
            pen[i] += np.where((zr >= 0) & ~np.isin(zr, gid), float(os.environ.get("EROUTE_PAIR_REFPEN", "20")), 0.0).astype(np.float32)
        if (L in lar) if a_off else (L in la_): sc[i] = scA
        if (L in lbr) if swap else (L in lb_): tc[i] = tcB
    vp = _via_pair_masks(W, P, N, win, sv)
    if swap or a_off:          # an end on the other layer needs room for its two vias there
        vok = vp.max(axis=0) > 0
        for i in range(nl):
            if swap: tc[i] = np.where(vok, tc[i], np.inf)
            if a_off: sc[i] = np.where(vok, sc[i], np.inf)
    lc = np.array([float(er.LCOST[L]) for L in lays], np.float64)
    why = "no legal run"
    if os.environ.get("PAIR_DEBUG"):
        log("    ml %s: win %dx%d layers %s free %s vp %s start %s end %s sv %.3f" % (pr["name"], wd, h, [er.LAYERS[L] for L in lays], [int(f.sum()) for f in free],
            [int(v.sum()) for v in vp], [int(((sc[i] < 1e30) & (free[i] > 0)).sum()) for i in range(nl)], [int(((tc[i] < 1e30) & (free[i] > 0)).sum()) for i in range(nl)], sv))
        from scipy import ndimage
        for i in range(nl):
            lab_, k_ = ndimage.label(free[i]); s_ = set(np.unique(lab_[(sc[i] < 1e30) & (free[i] > 0)])) - {0}; e_ = set(np.unique(lab_[(tc[i] < 1e30) & (free[i] > 0)])) - {0}
            vs_ = set(np.unique(lab_[vp.max(axis=0) > 0])) - {0}
            if i == 1:
                lab0, _ = ndimage.label(free[0]); lab1, _ = ndimage.label(free[1]); V = vp.max(axis=0) > 0
                s0 = set(np.unique(lab0[(sc[0] < 1e30) & (free[0] > 0)])) - {0}; e0 = set(np.unique(lab0[(tc[0] < 1e30) & (free[0] > 0)])) - {0}
                b_from_s = set(np.unique(lab1[V & np.isin(lab0, list(s0)) & (free[1] > 0)])) - {0}
                b_from_e = set(np.unique(lab1[V & np.isin(lab0, list(e0)) & (free[1] > 0)])) - {0}
                log("      B regions reached by vias from the start regions %s, from the end regions %s; B region sizes %s" % (sorted(b_from_s), sorted(b_from_e), np.bincount(lab1.ravel())[1:6]))
            log("      %s: %d regions; start in %s, end in %s; start regions with a via site %s, end %s" % (er.LAYERS[lays[i]], k_, sorted(s_)[:5], sorted(e_)[:5], sorted(s_ & vs_)[:5], sorted(e_ & vs_)[:5]))
    for tries in range(4):
        path, cost = _band_search_ml(free, freed, pen, vp, sc, (np.ones(8, np.uint8) if a_off else dirs(fa, 1)), tc, (dirs(fb, 1) if swap else dirs(fb, -1)), lc, 3.0, 40.0, er.STAIR or 12.0, er.STAIR_RUN, VIA_COST, int(os.environ.get("EROUTE_PAIR_MAXN", "30000000")),
                                      int(math.ceil(s / er.G)), int(math.ceil(2 * s / er.G)) + 1, int(math.ceil(0.5 / er.G)))
        if len(path) < 2: why = "no legal run on %s" % "+".join(er.LAYERS[L] for L in lays); break
        # split into one stretch per layer; the cell of a via pair ends one stretch and starts the next
        segs = [[path[0]]]
        for c in path[1:]:
            if c[0] != segs[-1][-1][0]: segs.append([c])
            else: segs[-1].append(c)
        Ls = [lays[int(sg[0][0])] for sg in segs]
        itP, itN, joints, tps, tns, bad = [], [], [], [], [], None
        for si, sg in enumerate(segs):
            L = Ls[si]; li = int(sg[0][0])
            pts = [(W.X0 + (x0 + int(c[2])) * er.G, W.Y0 + (y0 + int(c[1])) * er.G) for c in sg]
            if len(pts) < 2: bad = "a stretch of one cell"; break
            okp = lambda q, li=li: (lambda cx, cy: 0 <= cx - x0 < wd and 0 <= cy - y0 < h and free[li, cy - y0, cx - x0] > 0)(*W.cell(q[0], q[1]))
            cl = _chamfer(_simplify(pts), okp)
            tp, tn = _offset(cl, side * s), _offset(cl, -side * s)
            if os.environ.get("PAIR_DEBUG") and tp and tn: log("      stretch %d %s: cl %s .. %s, P %s, N %s, side %+d sa %d sb %d" % (si, er.LAYERS[L], cl[:2], cl[-1:], tp[0], tn[0], side, sa, sb))
            if not tp or not tn or len(tp) < 2 or len(tn) < 2: bad = "offset failed"; break
            # jogs to the via pair at each end that is a layer change
            def jog(tr, at_end, sgn):
                e = tr[-1] if at_end else tr[0]; C = cl[-1] if at_end else cl[0]
                u = ((e[0] - C[0]) / s, (e[1] - C[1]) / s); v = (round(C[0] + u[0] * sv, 4), round(C[1] + u[1] * sv, 4))
                return v, u
            if si > 0:
                vP, u = jog(tp, False, 1); vN, _ = jog(tn, False, -1)
                itP.append(("T", L, vP[0], vP[1], tp[0][0], tp[0][1], w)); itN.append(("T", L, vN[0], vN[1], tn[0][0], tn[0][1], w))
            itP += [("T", L, a[0], a[1], b[0], b[1], w) for a, b in zip(tp, tp[1:])]
            itN += [("T", L, a[0], a[1], b[0], b[1], w) for a, b in zip(tn, tn[1:])]
            if si < len(segs) - 1:
                vP, u = jog(tp, True, 1); vN, _ = jog(tn, True, -1)
                itP.append(("T", L, tp[-1][0], tp[-1][1], vP[0], vP[1], w)); itN.append(("T", L, tn[-1][0], tn[-1][1], vN[0], vN[1], w))
                itP.append(("V", -1, vP[0], vP[1], er.VIA_D, er.VIA_DRILL)); itN.append(("V", -1, vN[0], vN[1], er.VIA_D, er.VIA_DRILL))
                joints.append((cl[-1], u))
            tps.append(tp); tns.append(tn)
        if bad: why = bad; break
        itP = [it for it in itP if it[0] == "V" or math.hypot(it[4] - it[2], it[5] - it[3]) > 1e-4]
        itN = [it for it in itN if it[0] == "V" or math.hypot(it[4] - it[2], it[5] - it[3]) > 1e-4]
        run = _length(itP)
        if run < MIN_RUN: why = "coupled run only %.2f mm" % run; break
        okP, okN = _items_ok(W, P, itP), _items_ok(W, N, itN)
        if not (okP and okN):
            # find the first bad item and price its spot out
            q = None
            for n_, its in ((P, itP), (N, itN)):
                for it in its:
                    if not _items_ok(W, n_, [it]): q = (it[2], it[3]) if it[0] == "V" else ((it[2] + it[4]) / 2, (it[3] + it[5]) / 2); Lq = it[1]; break
                if q: break
            why = "run too near other copper at (%.2f, %.2f)" % q if q else "run not legal"
            if q is None: break
            cx, cy = W.cell(q[0], q[1]); r = int(round((hb + 0.3) / er.G))
            for i in range(nl):
                if Lq < 0 or lays[i] == Lq: pen[i, max(cy - y0 - r, 0):cy - y0 + r + 1, max(cx - x0 - r, 0):cx - x0 + r + 1] += 200.0
            vp[:, max(cy - y0 - r, 0):cy - y0 + r + 1, max(cx - x0 - r, 0):cx - x0 + r + 1] = 0 if Lq < 0 else vp[:, max(cy - y0 - r, 0):cy - y0 + r + 1, max(cx - x0 - r, 0):cx - x0 + r + 1]
            continue
        cut = W.cuts_pour(P, [it for it in itP if it[0] == "T"]) or W.cuts_pour(N, [it for it in itN if it[0] == "T"])
        if cut is not None:
            M_, Lc, (bx0, by0, bx1, by1) = cut
            for i, L in enumerate(lays):
                if Lc == L:
                    zn = W.znet[L, y0:y1, x0:x1]
                    sub = pen[i, max(by0 - y0, 0):by1 - y0, max(bx0 - x0, 0):bx1 - x0]
                    sub[zn[max(by0 - y0, 0):by1 - y0, max(bx0 - x0, 0):bx1 - x0] == M_] += 800.0
            why = "the run would split a pour of %s" % W.netname.get(M_, M_); continue
        break
    else:
        return dict(why=why)
    if why and (len(path) < 2 or bad or run < MIN_RUN): return dict(why=why)
    if not (_items_ok(W, P, itP) and _items_ok(W, N, itN)): return dict(why=why)
    meta = dict(pin=True, pair=pr["name"], t=time.time())
    rP = W.add_route(P, itP, dict(meta, trunk=True)); rN = W.add_route(N, itN, dict(meta, trunk=True))
    rids = [rP, rN]; brk = {}
    LA_, LB_ = Ls[0], Ls[-1]
    ends = [(P, pa, tps[0][0], "A", LA_), (N, na, tns[0][0], "A", LA_), (P, pb, tps[-1][-1], "B", LB_), (N, nb, tns[-1][-1], "B", LB_)]
    fail = None
    xv, xa = [], []
    for order in (ends, [ends[1], ends[0], ends[3], ends[2]]):
        laid = []; fail = None; xv[:] = []; xa[:] = []
        for n, pad, e, side_, L in order:
            win_n, lab, k, cu, thr = W.pieces(n)
            lp, lt = _label(W, n, win_n, lab, pad), _label_pt(W, win_n, lab, L, e)
            if not lp or not lt: fail = "no copper label at %s.%s" % (pad["ref"], pad["num"]); break
            if lp == lt: brk[(n, side_)] = 0.0; continue
            if swap and side_ == "B" and XO_EXPLICIT:
                tr = tps[-1] if n == P else tns[-1]; ot = tns[-1] if n == P else tps[-1]
                dx_, dy_ = tr[-1][0] - tr[-2][0], tr[-1][1] - tr[-2][1]; dl_ = math.hypot(dx_, dy_) or 1.0
                ox_, oy_ = tr[-1][0] - ot[-1][0], tr[-1][1] - ot[-1][1]; ol_ = math.hypot(ox_, oy_) or 1.0
                pl_ = sorted(set(lb_) & set(range(er.NL)))[0]
                items = _xo_breakout(W, n, pad, e, L, (dx_ / dl_, dy_ / dl_), (ox_ / ol_, oy_ / ol_), w, opt["neck"], pl_)
                if not items: fail = "no crossover breakout from %s.%s" % (pad["ref"], pad["num"]); break
                ln = _length(items)
                if ln > BREAK_MAX: fail = "breakout from %s.%s is %.1f mm with 1 via" % (pad["ref"], pad["num"], ln); break
                xv.extend((it[2], it[3]) for it in items if it[0] == "V")
                laid.append(W.add_route(n, items, dict(meta, breakout=True))); brk[(n, side_)] = ln
                continue
            xo = (swap and side_ == "B") or (a_off and side_ == "A")   # the crossover breakout, or a start on the other layer: one via down to the pad's layer
            lys = tuple(sorted({L} | (set(lb_ if side_ == "B" else la_) & set(lays)))) if xo else (L,)
            res = W.connect(n, src_piece=lp, only_target=[lt], w=w, neck=opt["neck"], layers=lys, win=win_n, via_cost=SWAP_VIA if xo else 1e4, exact_w=True)
            if not res or not res.get("items"):
                fail = "no breakout from %s.%s" % (pad["ref"], pad["num"])
                if os.environ.get("PAIR_DEBUG"):
                    rg = W.connect(n, src_piece=lp, only_target=[lt], w=w, neck=opt["neck"], layers=lys, win=win_n, via_cost=1e4, exact_w=True, ghost=True)
                    bl = sorted({W.netname[W.dyn[b]["net"]] + ("(pin)" if W.dyn[b]["meta"].get("pin") else "") for b in (rg or {}).get("blockers", []) if b in W.dyn})
                    log("    breakout %s.%s -> (%.2f, %.2f) on %s, layers %s, labels %s %s; ghost %s blockers %s" % (pad["ref"], pad["num"], e[0], e[1], er.LAYERS[L], lys, lp, lt, bool(rg and rg.get("items")), bl))
                    r3 = W.connect(n, src_piece=lp, only_target=[lt], w=0.15, neck=0.15, layers=lys, win=win_n, via_cost=1e4, exact_w=True)
                    r4 = W.connect(n, src_piece=lt, w=w, neck=opt["neck"], layers=lys, win=win_n, via_cost=1e4, exact_w=True)
                    log("      at 0.15 mm: %s; from the run end to any piece: %s" % (bool(r3 and r3.get("items")), (r4 or {}).get("items", [])[:3]))
                break
            items = _close_end(W, n, list(res["items"]), e, L)
            ln = _length(items); nv = sum(1 for it in items if it[0] == "V")
            if ln > BREAK_MAX or nv > (1 if xo else 0): fail = "breakout from %s.%s is %.1f mm%s" % (pad["ref"], pad["num"], ln, " with %d vias" % nv if nv else ""); break
            if xo and side_ == "B": xv.extend((it[2], it[3]) for it in items if it[0] == "V")
            if xo and side_ == "A": xa.extend((it[2], it[3]) for it in items if it[0] == "V")
            laid.append(W.add_route(n, items, dict(meta, breakout=True))); brk[(n, side_)] = ln
        if fail is None: rids += laid; break
        W.rip(laid); brk = {}
    if fail is not None:
        W.rip(rids); return dict(why=fail)
    sw = sv
    for xx in (xv, xa):
        if len(xx) == 2:                 # the breakout vias change layer too: a ground via beside them
            mx, my = (xx[0][0] + xx[1][0]) / 2, (xx[0][1] + xx[1][1]) / 2; dx, dy = xx[1][0] - xx[0][0], xx[1][1] - xx[0][1]; dl = math.hypot(dx, dy) or 1.0
            joints.append(((mx, my), (dx / dl, dy / dl))); sw = max(sw, dl / 2)
    st = _stitch(W, joints, sw + er.VIA_D + er.CLR + 0.01, log) if STITCH and joints else 0
    lp_ = _length(itP) + brk.get((P, "A"), 0) + brk.get((P, "B"), 0); ln_ = _length(itN) + brk.get((N, "A"), 0) + brk.get((N, "B"), 0)
    return dict(rids=rids, layer=Ls[0], layers=Ls, vias=len(joints), stitch=st, swap=len(xv) == 2, a_off=a_off, run=run, lenP=lp_, lenN=ln_, brk=brk, trunkP=_length(itP), trunkN=_length(itN))


def lay_moving_power(W, pr, A, B, opt, log=print, extra_avoid=()):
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
    res = lay_run(W, pr, A, B, opt, log, avoid=[it for _, _, its in old for it in its] + list(extra_avoid))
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


# ------------------------------------------------------------------ skew: bumps on the shorter line
SKEW_TOL = float(os.environ.get("EROUTE_PAIR_SKEW", "0.25"))      # mm of skew left alone
BUMP_H = (0.25, 0.6)                                               # mm: the least and most a bump stands out


def _tune_skew(W, pr, res, log=print):
    """bring the two lines of a laid pair to one length: square bumps on the shorter line's straight stretches,
    standing out on the side away from its partner (each adds twice its height), on the longest stretches first.
    Each changed route is checked against the board before it replaces the old one. Returns the skew left."""
    P, N, w, g = pr["p"], pr["n"], pr["w"], pr["gap"]
    skew = res["lenP"] - res["lenN"]
    if abs(skew) <= SKEW_TOL: return abs(skew)
    ns = N if skew > 0 else P; need = abs(skew)
    rid = next((r for r in res["rids"] if r in W.dyn and W.dyn[r]["net"] == ns and W.dyn[r]["meta"].get("trunk")), None)
    oid = next((r for r in res["rids"] if r in W.dyn and W.dyn[r]["net"] != ns and W.dyn[r]["meta"].get("trunk")), None)
    if rid is None or oid is None: return abs(skew)
    items = list(W.dyn[rid]["items"]); meta = W.dyn[rid]["meta"]; other = [it for it in W.dyn[oid]["items"] if it[0] == "T"]
    # the partner's run sits at exactly the clearance (the pair gap): lift it while the bumps are checked (they stand
    # out on the side away from it), and put it back as it was
    o_items, o_meta, o_net = list(W.dyn[oid]["items"]), W.dyn[oid]["meta"], W.dyn[oid]["net"]
    W.rip([oid]); nid_o = None
    def back():
        nid = W.add_route(o_net, o_items, o_meta); res["rids"] = [nid if r == oid else r for r in res["rids"]]
    def dpart(x, y, L):
        best = 9.0
        for it in other:
            if it[1] != L: continue
            ax, ay, bx, by = it[2], it[3], it[4], it[5]; vx, vy = bx - ax, by - ay; ll = vx * vx + vy * vy or 1e-12
            u = max(0.0, min(1.0, ((x - ax) * vx + (y - ay) * vy) / ll)); best = min(best, math.hypot(x - ax - u * vx, y - ay - u * vy))
        return best
    space = 2 * w            # along the track: bump top and the gap between bumps
    order = sorted([i for i, it in enumerate(items) if it[0] == "T"], key=lambda i: -math.hypot(items[i][4] - items[i][2], items[i][5] - items[i][3]))
    added = 0.0
    for i in order:
        if need - added <= SKEW_TOL: break
        it = items[i]; L = it[1]; ax, ay, bx, by = it[2], it[3], it[4], it[5]; ln = math.hypot(bx - ax, by - ay)
        nb_max = int((ln - 2 * space) // (2 * space))
        if nb_max < 1: continue
        f = ((bx - ax) / ln, (by - ay) / ln); nrm = (-f[1], f[0])
        mx, my = (ax + bx) / 2, (ay + by) / 2
        o = nrm if dpart(mx + nrm[0] * 0.5, my + nrm[1] * 0.5, L) > dpart(mx - nrm[0] * 0.5, my - nrm[1] * 0.5, L) else (-nrm[0], -nrm[1])
        rest = need - added
        for nb in range(1, nb_max + 1):
            h = rest / (2 * nb)
            if h <= BUMP_H[1]: break
        h = max(BUMP_H[0], min(BUMP_H[1], rest / (2 * nb)))
        while nb >= 1:
            span = nb * 2 * space - space; t0 = (ln - span) / 2
            pts = [(ax, ay)]
            for k in range(nb):
                s0 = t0 + k * 2 * space; s1 = s0 + space
                p0 = (ax + f[0] * s0, ay + f[1] * s0); p1 = (ax + f[0] * s1, ay + f[1] * s1)
                pts += [p0, (p0[0] + o[0] * h, p0[1] + o[1] * h), (p1[0] + o[0] * h, p1[1] + o[1] * h), p1]
            pts.append((bx, by))
            new = [("T", L, round(a[0], 4), round(a[1], 4), round(b[0], 4), round(b[1], 4), it[6]) for a, b in zip(pts, pts[1:])]
            okb = _items_ok(W, ns, new)
            if not okb and os.environ.get("PAIR_DEBUG"):
                badi = [x for x in new if not _items_ok(W, ns, [x])]
                log("    bump try %s L%d len %.2f nb %d h %.2f o %s: %d of %d bad, first %s" % (W.netname[ns], L, ln, nb, h, o, len(badi), len(new), badi[:1]))
            if okb:
                items = items[:i] + new + items[i + 1:]
                order = [j + (len(new) - 1 if j > i else 0) for j in order]
                added += 2 * h * nb; break
            if h > BUMP_H[0] + 1e-6: h = max(BUMP_H[0], h * 0.7); continue
            nb -= 1
    back()
    if added <= 0:
        if os.environ.get("PAIR_DEBUG"): log("    tune %s: no bump fits (%d stretches, longest %.2f mm)" % (pr["name"], len(order), max([math.hypot(it[4] - it[2], it[5] - it[3]) for it in items if it[0] == "T"] or [0])))
        return abs(skew)
    W.rip([rid]); nid = W.add_route(ns, items, meta)
    res["rids"] = [nid if r == rid else r for r in res["rids"]]
    if ns == P: res["lenP"] += added
    else: res["lenN"] += added
    log("  pair %s: skew %.2f mm tuned with bumps on %s (+%.2f mm): %.2f mm left" % (pr["name"], abs(skew), W.netname[ns], added, abs(res["lenP"] - res["lenN"])))
    return abs(res["lenP"] - res["lenN"])


def _joined(W, n, a, b):
    """are pads a and b of net n joined by copper already (one piece)?"""
    try:
        win_n, lab, k, cu, thr = W.pieces(n)
        la, lb = _label(W, n, win_n, lab, a), _label(W, n, win_n, lab, b)
        return bool(la) and la == lb
    except Exception:
        return False


def pair_pass(W, opt, log=print, spec=None):
    """Lay the coupled runs of every pair (find_pairs) that has none yet. Returns (runs laid, runs left to the
    signal pass). When a pair is left and others were laid, the pass is tried once more with the pairs left first
    (EROUTE_PAIR_REORDER): pairs crowd each other at a chip's pins, so the order matters; the better try is kept."""
    t0 = time.time()
    try: prs = find_pairs(W, spec, log)
    except ValueError as e: log("pairs: %s" % e); return 0, 0
    if not prs: return 0, 0
    if os.environ.get("EROUTE_PAIR_SE", "1") != "0":
        # the uncoupled pieces of a pair net (a connector's pins to its ESD array, the links under a flow-through array,
        # fan-out at the pins) at the class track_width, written as the single line's width for half the pair's
        # impedance (zcalc.py --se 45 for a 90 ohm pair), where it fits; the neck width where it does not
        tw = _track_widths(er.STACK_INFO.get("pro")); W.netw = getattr(W, "netw", None) or {}
        for pr in prs:
            if pr["cls"] in tw and tw[pr["cls"]] > opt["w"]:
                W.netw[pr["p"]] = W.netw[pr["n"]] = tw[pr["cls"]]
        W.netvia = getattr(W, "netvia", None) or {}
        for pr in prs: W.netvia[pr["p"]] = W.netvia[pr["n"]] = float(os.environ.get("EROUTE_PAIR_SIGVIA", "600"))
        if W.netw: log("  pairs: uncoupled pieces of %d pair nets at the class track width (%s)" % (len(W.netw), ", ".join(sorted({"%s %.3f mm" % (pr["cls"], tw[pr["cls"]]) for pr in prs if pr["cls"] in tw}))))
    snap = W.snapshot(); buf = []
    done, left, failed, sk = _lay_pairs(W, prs, opt, buf.append)
    if failed and done and os.environ.get("EROUTE_PAIR_REORDER", "1") != "0":
        snap1 = W.snapshot(); W.restore(snap); buf2 = []
        order = [pr for pr in prs if pr["name"] in failed] + [pr for pr in prs if pr["name"] not in failed]
        d2, l2, f2, sk2 = _lay_pairs(W, order, opt, buf2.append)
        if (d2, -sk2) > (done, -sk):
            buf = ["  pairs: tried again with %s first: %d laid instead of %d" % (", ".join(failed), d2, done)] + buf2; done, left = d2, l2
        else:
            W.restore(snap1); buf.append("  pairs: tried again with %s first: %d laid, not better" % (", ".join(failed), d2))
    for s_ in buf: log(s_)
    log("pairs: %d coupled runs laid, %d left to the signal pass, %.1f s" % (done, left, time.time() - t0))
    return done, left


def _lay_links(W, pr, c, opt, log):
    """pad to pad: the short links inside a cluster that holds a connector and a part behind it (connector pin to the
    flow-through ESD array, the link under the array), laid by the pair pass on the pads' own layer with no via, so
    they do not wait for the signal pass (which adds vias and stubs there). Returns {net: mm laid}."""
    jp = [p for p in c["P"] + c["N"] if re.match(r"(J|P|CN|X)\d", p["ref"])]
    if not jp or not ({p["ref"] for p in c["P"] + c["N"]} - {p["ref"] for p in jp}): return {}
    out = {}
    for n, pads in ((pr["p"], c["P"]), (pr["n"], c["N"])):
        xs = [v for p in pads for v in (p["box"][0], p["box"][2])]; ys = [v for p in pads for v in (p["box"][1], p["box"][3])]
        cx0, cy0 = W.cell(min(xs) - 1.5, min(ys) - 1.5); cx1, cy1 = W.cell(max(xs) + 1.5, max(ys) + 1.5)
        win = (max(cx0, 0), max(cy0, 0), min(cx1 + 1, W.NX), min(cy1 + 1, W.NY))
        lays = sorted(set.intersection(*[set(_layers_of(p)) for p in pads]) & set(range(er.NL))) or [0]
        for _ in range(len(pads)):
            win_, lab, k, cu, thr = W.pieces(n, win)
            labs = {_label(W, n, win_, lab, p) for p in pads}
            if len(labs - {0}) <= 1: break
            res = None
            for sp in sorted(labs - {0}):
                res = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=lays, win=win, via_cost=1e6)
                if res and res.get("items"): break
            if not res or not res.get("items"): break
            if any(it[0] == "V" for it in res["items"]): break
            W.add_route(n, res["items"], dict(pin=True, link=pr["name"], t=time.time()))
            out[n] = out.get(n, 0.0) + _length(res["items"])
    if out: log("  pair %s: links in the %s cluster laid first (%s)" % (pr["name"], jp[0]["ref"], ", ".join("%s %.1f mm" % (W.netname[n], v) for n, v in out.items())))
    return out


BUS = os.environ.get("EROUTE_PAIR_BUS", "0") != "0"               # pairs into one chip: keep out of the others' corridors
BUS_PRICE = float(os.environ.get("EROUTE_PAIR_BUS_PRICE", "30"))


def _corridors(W, pr, prs, done_names, chip_ref, log):
    """the ways the pairs not laid yet will need into the chip chip_ref: from the midpoint of their two pins, across
    the chip on the far outer layer and a little way out in front of the pins (where their crossover vias go) on both
    outer layers. Returned as thin tracks for lay_run's avoid (each costs BUS_PRICE a cell within the run's half band)"""
    out = []
    for q in prs:
        if q["name"] == pr["name"] or q["name"] in done_names: continue
        cl, _ = _clusters(W, q["p"], q["n"])
        for c in cl:
            pp = [p for p in c["P"] if p["ref"] == chip_ref]; nn = [p for p in c["N"] if p["ref"] == chip_ref]
            if not pp or not nn: continue
            p, n = pp[0], nn[0]; M = ((p["x"] + n["x"]) / 2, (p["y"] + n["y"]) / 2)
            f = _outward(W, p)
            if not f: continue
            a = (M[0] - f[0] * 8.0, M[1] - f[1] * 8.0); b = (M[0] + f[0] * 2.5, M[1] + f[1] * 2.5)
            cw = 2 * (q["w"] + q["gap"] / 2)        # the other pair's own band: the run keeps its band plus the clearance from it
            out.append(("T", er.NL - 1, a[0], a[1], b[0], b[1], cw, BUS_PRICE))
            # and the straight way from the pair's other end to the top of that corridor (a rubber band of its route)
            far = [c2 for c2 in cl if c2 is not c]
            if far and os.environ.get("EROUTE_PAIR_BUS_BAND", "1") != "0":
                fx, fy = far[0]["xy"]
                for Lb in (0, er.NL - 1):
                    out.append(("T", Lb, fx, fy, a[0], a[1], cw, BUS_PRICE / 4))
            out.append(("T", 0, M[0] + f[0] * 0.8, M[1] + f[1] * 0.8, b[0], b[1], cw, BUS_PRICE))
    return out


def _lay_pairs(W, prs, opt, log):
    """one try of the pair pass in this order: (laid, left, names left, total skew)"""
    done = left = 0; failed = []; skew = 0.0; laid_names = set()
    for pr in prs:
        P, N = pr["p"], pr["n"]
        if any(rec["meta"].get("pair") == pr["name"] for rec in W.dyn.values()):
            log("  pair %s: laid in an earlier pass, kept" % pr["name"]); continue
        if W.net_window(P) is None or W.net_window(N) is None: continue
        cl, allc = _clusters(W, P, N)
        if len(cl) < 2:
            log("  pair %s: its pads make %d cluster%s with both nets: nothing to couple" % (pr["name"], len(cl), "" if len(cl) == 1 else "s")); continue
        links = {}
        if os.environ.get("EROUTE_PAIR_LINKS", "0") != "0":   # off by default; the usbhub pack turns it on
            for c in cl:
                for n, v in _lay_links(W, pr, c, opt, log).items(): links[n] = links.get(n, 0.0) + v
        for i, j in _tree(cl):
            if _joined(W, P, cl[i]["P"][0], cl[j]["P"][0]) and _joined(W, N, cl[i]["N"][0], cl[j]["N"][0]):
                log("  pair %s: %s.%s and %s.%s are joined already (hand copper or an earlier pass): no run laid" % (pr["name"], cl[i]["P"][0]["ref"], cl[i]["P"][0]["num"], cl[j]["P"][0]["ref"], cl[j]["P"][0]["num"])); continue
            ca, cb = _ports(W, cl[i], cl[j]["xy"], linked=bool(links)), _ports(W, cl[j], cl[i]["xy"], linked=bool(links))
            # pairs of ports, cheapest first; the P pad must be on the same side of the run at both ends (a
            # receptacle's doubled pins give a choice: A6/A7 or B6/A7 ...)
            combos = sorted(((a, b) for a in ca for b in cb), key=lambda ab: ab[0][4] + ab[1][4])
            good = [(a, b) for a, b in combos if _side(a) * _side(b, arriving=True) > 0]
            if not good and SWAP and VIAS and len(pair_layers(opt)) >= 2: good = combos[:3]     # each needs a crossover at end B
            res = None; tag = ""
            for A, B in (good[:3] or combos[:1]):
                tag = "%s.%s/%s.%s -> %s.%s/%s.%s" % (A[0]["ref"], A[0]["num"], A[1]["ref"], A[1]["num"], B[0]["ref"], B[0]["num"], B[1]["ref"], B[1]["num"])
                av = _corridors(W, pr, prs, laid_names, B[0]["ref"], log) if BUS else ()
                res = lay_run(W, pr, A, B, opt, log, avoid=av, avoid_price=4.0) if av else lay_run(W, pr, A, B, opt, log)
                if (res is None or "rids" not in res) and good:
                    res2 = lay_run(W, pr, A, B, opt, log, margin=9.0, avoid=av, avoid_price=4.0) if av else lay_run(W, pr, A, B, opt, log, margin=9.0)
                    if res2 and "rids" in res2: res = res2
                if (res is None or "rids" not in res) and good and os.environ.get("EROUTE_PAIR_MOVE", "1") == "1":
                    res2 = lay_moving_power(W, pr, A, B, opt, log, extra_avoid=av)
                    if os.environ.get("PAIR_DEBUG"): log("    moving power joins: %s" % ("laid" if res2 and "rids" in res2 else (res2 or {}).get("why")))
                    if res2 and "rids" in res2: res = res2
                if res and "rids" in res: break
            if res and "rids" in res:
                done += 1; laid_names.add(pr["name"])
                res["lenP"] += links.get(P, 0.0); res["lenN"] += links.get(N, 0.0)     # skew counted pad to pad
                if os.environ.get("EROUTE_PAIR_TUNE", "1") != "0": _tune_skew(W, pr, res, log)
                b = res["brk"]
                log("  pair %s %s: coupled %.1f mm on %s%s at %.3f / %.3f mm; breakouts P %.1f + %.1f, N %.1f + %.1f mm; P %.2f N %.2f mm (skew %.2f)" % (
                    pr["name"], tag, res["run"], "+".join(er.LAYERS[L] for L in res.get("layers", [res["layer"]])),
                    (" (%d via pair%s, %d ground via%s)" % (res["vias"], "" if res["vias"] == 1 else "s", res["stitch"], "" if res["stitch"] == 1 else "s")) if res.get("vias") else "", pr["w"], pr["gap"], b.get((P, "A"), 0), b.get((P, "B"), 0), b.get((N, "A"), 0), b.get((N, "B"), 0),
                    res["lenP"], res["lenN"], abs(res["lenP"] - res["lenN"])))
                skew += abs(res["lenP"] - res["lenN"])
            else:
                left += 1; failed.append(pr["name"]); log("  pair %s %s: not coupled (%s): left to the signal pass" % (pr["name"], tag, (res or {}).get("why", "?")))
    return done, left, failed, skew

"""er.py - team E router core: a fast maze router on the real copper of a KiCad board.

  W = World(dump_json)                 the board (edump.py output): pads, hard pours, tracks, vias, keep-outs
  W.add_routes(routes)                 earlier routed copper (rip-able)
  W.route_all(...)                     join every net's pieces, with rip-up and retry

How it works
- 0.05 mm grid over the whole board, on the board's own copper layers (configure(): the stack of the dump, plane
  layers from the board's layer table or $PLANE_LAYERS, rule values from the board's .kicad_pro / .kicad_dru).
- For every cell and layer it keeps the distance to the nearest copper and to the nearest copper of a second net
  (DS: d1, n1, d2). "Is a track of net n and half width h legal here" is then one comparison:
  distance to the nearest OTHER net's copper >= clearance + h. Distances are exact for pads, tracks and vias
  (computed from the geometry) and from a distance transform for pour fills.
- Static copper (pads, hard pours, the copper plan's tracks and vias, board edge) and routed copper (rip-able) sit in
  two such stores, so pulling a route only rebuilds the routed store near it.
- A net is a set of pieces (connected copper). A search runs from one whole piece to any other piece of the net
  (Dijkstra in numba over layer, y, x); it may end on a pad, a track, a via, a pour, or by a via onto a plane.
- Rules (defaults, replaced by configure() from the board's files): 0.15 mm clearance, 0.25 mm between HighCurrent
  copper (not pads) and Default-class signals, 0.25 mm to the board edge and bare holes, via 0.45/0.3 with 0.2 mm hole
  to hole (0.45 to pad holes), keep-outs. Net classes are read by name: HighCurrent, Power, GND, GateDrive, Kelvin.
"""
import json, math, os, sys, time, heapq, fnmatch
import numpy as np
# numba freezes the module values G and DMAX into the machine code it caches, and keys that cache by this file alone:
# a run with another EROUTE_G or EROUTE_DMAX would silently reuse code compiled for the old values (tracks painted
# at the wrong scale, distances cut at the old reach). Each non-default pair gets its own cache folder.
_gd = (os.environ.get("EROUTE_G") or "", os.environ.get("EROUTE_DMAX") or "")
if any(_gd) and not os.environ.get("NUMBA_CACHE_DIR"):
    os.environ["NUMBA_CACHE_DIR"] = os.path.join(os.path.expanduser("~"), ".cache", "layout-numba", "g%s_d%s" % _gd)
from numba import njit
from PIL import Image, ImageDraw
from scipy import ndimage
import padexit

# grid in mm: EROUTE_G (default 0.05). A board much larger than 100 x 100 mm needs a coarser grid (0.08: a 250 x 250 mm
# six-layer board takes about 6 GB instead of 14 GB); the raster margins below grow with it
G = float(os.environ.get("EROUTE_G") or 0.05)
# staircase price: a bend that follows the bend before it by less than STAIR_RUN cells pays STAIR on top of `bend`
# (EROUTE_STAIR="price:mm", "0" turns it off)
_st = (os.environ.get("EROUTE_STAIR") or "12:1.0").split(":")
# pad exit price (padexit.py): within 0.2 mm of a pad of the net a track pays EXIT a cell for leaving over a corner, over
# the long side of a pin or slanted (EROUTE_EXIT=price, "0" turns it off)
EXIT = float(os.environ.get("EROUTE_EXIT") or 10)
STAIR = float(_st[0]); STAIR_RUN = int(round(float(_st[1]) / G)) if len(_st) > 1 else 20
# the stack: set by configure() (World does it from its dump); these are only the values before that
LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
NL = 6
PLANES = (1, 4)                      # plane layer indices: the router does not route on them (vias pass)
ROUTE_LAYERS = (0, 2, 3, 5)          # routing layers: every copper layer that is not a plane
TAP_LAYERS = (3,)                    # Kelvin tap arrival layer: the last inner routing layer (B.Cu on a 2-layer board)
LCOST = (1.25, 9, 1.0, 1.0, 9, 1.35) # price per cell per layer: top 1.25, bottom 1.35, inner routing 1.0, planes 9
PREF = (0, 0, 1, 2, 0, 0)            # preferred direction per layer: inner routing layers alternate x (1) / y (2)
JOIN_LCOST = (1.0, 9, 2.2, 2.2, 9, 1.0)
HOLE2HOLE = 0.2
STACK_INFO = {}
# how far the distance stores see (mm): must exceed half the widest track the router lays plus its clearance.
# EROUTE_DMAX sets it (0.8 serves tracks to 1.2 mm; 1.6 serves 2.6 mm); connect() refuses a width it cannot check. On a
# board with several clearances World raises it by itself to what a 1.2 mm track beside the widest of them needs
DMAX = _DMAX0 = float(os.environ.get("EROUTE_DMAX") or 0.8)
BIG = 9.0
CLR = 0.15
ZCLR = 0.2                           # what a pour keeps from other copper (rules zclr)
HC_CLR = 0.25
EDGE_CLR = 0.25
VIA_D, VIA_DRILL = 0.45, 0.3
TOL_O, TOL_D = 0.031 + (G - 0.05) * 0.44, 0.043 + (G - 0.05) * 0.57   # raster margins: straight steps, diagonal steps (0.031, 0.043 at 0.05 mm)
# Clearances by net pair (tools/copper/clearance.py: the .kicad_pro classes and .kicad_dru rules, as KiCad applies them)
# hold by themselves on a board where some pair of nets needs more than CLR and the HighCurrent rule above
# (World.cclr); EROUTE_CLASS_CLR=0 switches them off. How: the distance stores hold true distances; sd(), dd() and rd()
# give them as the net being routed sees them, each neighbour's distance less what that pair needs over CLR, so every
# test against CLR in the router is a test against the pair's own clearance. A board with one clearance is untouched.
SOFTNETS = tuple(n for n in os.environ.get("LAYOUT_SOFTNETS", "GND").split(",") if n)   # plane nets (board.sh SOFTNETS)
ACC_LEN = 0.7                        # pin access strip in front of a fine-pitch IC pin
EDGE_NET = -2
_NOFLOW = np.zeros((2, 1, 1, 1), np.float32)


def _lv(v):
    """a per-layer margin as the stores broadcast it: a plain float when it is the same on every layer, else (NL, 1, 1)"""
    v = np.asarray(v, np.float32)
    return float(v[0]) if np.allclose(v, v[0]) else v.reshape(-1, 1, 1)


def layer_index(tok):
    """a layer given as an index into the stack (0 = F.Cu) or by name: F, B, In2, In2.Cu"""
    t = str(tok).strip()
    if t.lstrip("-").isdigit():
        i = int(t); return i if i >= 0 else NL + i
    n = t if t.endswith(".Cu") else t + ".Cu"
    if n not in LAYERS: raise ValueError("layer %s is not in this board's stack %s" % (tok, LAYERS))
    return LAYERS.index(n)


def layer_list(s):
    """'0,2,3' or 'F,In2,B' -> tuple of indices"""
    return tuple(layer_index(v) for v in str(s).split(",") if v.strip())


def configure(D=None, path=None, quiet=True):
    """Set the stack and the rule values from a board dump (edump.py output) and the board files beside it.
    Layers: D['layers']. Plane layers: $PLANE_LAYERS, else the layers the board's layer table types 'power'
    (D['layer_types'], or read from <base>.kicad_pcb / $BOARD_TEMPLATE_DIR/board.kicad_pcb). Routing layers:
    $ROUTE_LAYERS (names or indices), else every layer that is not a plane. Rules: tools/copper/stack.rules() on
    <base>.kicad_pro/.kicad_dru beside the dump, else the board pack's template files, $ROUTE_RULES on top."""
    global LAYERS, NL, PLANES, ROUTE_LAYERS, TAP_LAYERS, LCOST, PREF, JOIN_LCOST, CLR, ZCLR, HC_CLR, EDGE_CLR, VIA_D, VIA_DRILL, HOLE2HOLE, STACK_INFO
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "copper"))
    import stack as _stk
    base = None
    if isinstance(path, str):
        base = path[:-len(".e.json")] if path.endswith(".e.json") else os.path.splitext(path)[0]
    tpl = os.environ.get("BOARD_TEMPLATE_DIR")
    def pick(ext):
        for b in ([base] if base else []) + ([os.path.join(tpl, "board")] if tpl else []):
            if b and os.path.exists(b + ext): return b + ext
        return None
    names = list(D["layers"]) if D and D.get("layers") else list(LAYERS)
    types = D.get("layer_types") if D else None
    if not types:
        pcb = pick(".kicad_pcb")
        if pcb:
            lt = dict(_stk.layers(open(pcb, encoding="utf-8").read())); types = [lt.get(n, "signal") for n in names]
    pl = _stk.planes(names, types)
    LAYERS = names; NL = len(names)
    PLANES = tuple(LAYERS.index(n) for n in pl)
    env = os.environ.get("ROUTE_LAYERS")
    ROUTE_LAYERS = layer_list(env) if env else tuple(i for i in range(NL) if i not in PLANES)
    inner = [i for i in ROUTE_LAYERS if 0 < i < NL - 1]
    TAP_LAYERS = (inner[-1],) if inner else (NL - 1,)
    LCOST = tuple(9.0 if i in PLANES else 1.25 if i == 0 else 1.35 if i == NL - 1 else 1.0 for i in range(NL))
    JOIN_LCOST = tuple(9.0 if i in PLANES else 1.0 if i in (0, NL - 1) else 2.2 for i in range(NL))
    pref = [0] * NL
    if len(inner) >= 2:
        for k, i in enumerate(inner): pref[i] = 1 + k % 2
    PREF = tuple(pref)
    R = _stk.rules(pick(".kicad_pro"), pick(".kicad_dru"))
    CLR, ZCLR, HC_CLR, EDGE_CLR = R["clr"], R["zclr"], R["hc_clr"], R["edge"]
    VIA_D, VIA_DRILL, HOLE2HOLE = R["via_d"], R["via_drill"], R["hole_to_hole"]
    STACK_INFO = dict(layers=LAYERS, planes=[LAYERS[i] for i in PLANES], route=[LAYERS[i] for i in ROUTE_LAYERS],
                      tap=[LAYERS[i] for i in TAP_LAYERS], rules={k: v for k, v in R.items() if k != "_src"}, rules_from=R["_src"],
                      pro=pick(".kicad_pro"), dru=pick(".kicad_dru"))
    if not quiet:
        print("stack: %s; planes %s; routing %s; rules %s%s" % (" ".join(LAYERS), ",".join(STACK_INFO["planes"]) or "none",
              ",".join(STACK_INFO["route"]), " ".join("%s=%g" % kv for kv in STACK_INFO["rules"].items()),
              "" if STACK_INFO["pro"] else " (no .kicad_pro found: built-in rule values)"), flush=True)
    return STACK_INFO


# ------------------------------------------------------------------ distance store kernels
@njit(cache=True)
def _upd(d1, n1, d2, L, y, x, d, net):
    if net == n1[L, y, x]:
        if d < d1[L, y, x]:
            d1[L, y, x] = d
    elif d < d1[L, y, x]:
        if n1[L, y, x] != -1:
            d2[L, y, x] = d1[L, y, x]
        d1[L, y, x] = d
        n1[L, y, x] = net
    elif d < d2[L, y, x]:
        d2[L, y, x] = d


@njit(cache=True)
def _ins_seg(d1, n1, d2, L, ax, ay, bx, by, r, net, X0, Y0, reach):
    NY, NX = d1.shape[1], d1.shape[2]
    R = r + reach
    x0 = max(0, int(math.floor((min(ax, bx) - R - X0) / G)))
    x1 = min(NX - 1, int(math.ceil((max(ax, bx) + R - X0) / G)))
    y0 = max(0, int(math.floor((min(ay, by) - R - Y0) / G)))
    y1 = min(NY - 1, int(math.ceil((max(ay, by) + R - Y0) / G)))
    dx = bx - ax
    dy = by - ay
    LL = dx * dx + dy * dy
    for y in range(y0, y1 + 1):
        py = Y0 + y * G
        for x in range(x0, x1 + 1):
            px = X0 + x * G
            t = 0.0
            if LL > 0:
                t = ((px - ax) * dx + (py - ay) * dy) / LL
                if t < 0:
                    t = 0.0
                elif t > 1:
                    t = 1.0
            ex = px - (ax + t * dx)
            ey = py - (ay + t * dy)
            d = math.sqrt(ex * ex + ey * ey) - r
            if d < 0:
                d = 0.0
            if d < reach:
                _upd(d1, n1, d2, L, y, x, d, net)


@njit(cache=True)
def _poly_dist(px, py, xs, ys):
    n = len(xs)
    inside = False
    best = 1e18
    j = n - 1
    for i in range(n):
        xi, yi, xj, yj = xs[i], ys[i], xs[j], ys[j]
        if (yi > py) != (yj > py):
            if px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                inside = not inside
        dx = xj - xi
        dy = yj - yi
        LL = dx * dx + dy * dy
        t = 0.0
        if LL > 0:
            t = ((px - xi) * dx + (py - yi) * dy) / LL
            if t < 0:
                t = 0.0
            elif t > 1:
                t = 1.0
        ex = px - (xi + t * dx)
        ey = py - (yi + t * dy)
        d = ex * ex + ey * ey
        if d < best:
            best = d
        j = i
    if inside:
        return 0.0
    return math.sqrt(best)


@njit(cache=True)
def _ins_poly(d1, n1, d2, L, xs, ys, net, X0, Y0, grow, reach):
    NY, NX = d1.shape[1], d1.shape[2]
    R = reach + grow
    x0 = max(0, int(math.floor((xs.min() - R - X0) / G)))
    x1 = min(NX - 1, int(math.ceil((xs.max() + R - X0) / G)))
    y0 = max(0, int(math.floor((ys.min() - R - Y0) / G)))
    y1 = min(NY - 1, int(math.ceil((ys.max() + R - Y0) / G)))
    for y in range(y0, y1 + 1):
        py = Y0 + y * G
        for x in range(x0, x1 + 1):
            px = X0 + x * G
            d = _poly_dist(px, py, xs, ys) - grow
            if d < 0:
                d = 0.0
            if d < reach:
                _upd(d1, n1, d2, L, y, x, d, net)


@njit(cache=True)
def _ins_dist(d1, n1, d2, L, y0, x0, dist, net, reach):
    h, w = dist.shape
    for y in range(h):
        for x in range(w):
            d = dist[y, x]
            if d < reach:
                _upd(d1, n1, d2, L, y0 + y, x0 + x, d, net)


@njit(cache=True)
def _ins_min_disc(arr, cx, cy, r, X0, Y0, reach):
    """arr[y, x] = min(arr, distance to the disc)"""
    NY, NX = arr.shape
    R = r + reach
    x0 = max(0, int(math.floor((cx - R - X0) / G)))
    x1 = min(NX - 1, int(math.ceil((cx + R - X0) / G)))
    y0 = max(0, int(math.floor((cy - R - Y0) / G)))
    y1 = min(NY - 1, int(math.ceil((cy + R - Y0) / G)))
    for y in range(y0, y1 + 1):
        py = Y0 + y * G
        for x in range(x0, x1 + 1):
            px = X0 + x * G
            d = math.sqrt((px - cx) ** 2 + (py - cy) ** 2) - r
            if d < 0:
                d = 0.0
            if d < arr[y, x]:
                arr[y, x] = d


# the kernels take the reach DMAX as an argument: World sets it per board, and numba would freeze a module value
def ins_seg(d1, n1, d2, L, ax, ay, bx, by, r, net, X0, Y0): _ins_seg(d1, n1, d2, L, ax, ay, bx, by, r, net, X0, Y0, DMAX)
def ins_poly(d1, n1, d2, L, xs, ys, net, X0, Y0, grow): _ins_poly(d1, n1, d2, L, xs, ys, net, X0, Y0, grow, DMAX)
def ins_dist(d1, n1, d2, L, y0, x0, dist, net): _ins_dist(d1, n1, d2, L, y0, x0, dist, net, DMAX)
def ins_min_disc(arr, cx, cy, r, X0, Y0): _ins_min_disc(arr, cx, cy, r, X0, Y0, DMAX)


@njit(cache=True)
def paint_seg(mask, ax, ay, bx, by, r, X0, Y0, val):
    """mask[y, x] = val for cells whose centre is within r of the segment"""
    NY, NX = mask.shape
    x0 = max(0, int(math.floor((min(ax, bx) - r - X0) / G)))
    x1 = min(NX - 1, int(math.ceil((max(ax, bx) + r - X0) / G)))
    y0 = max(0, int(math.floor((min(ay, by) - r - Y0) / G)))
    y1 = min(NY - 1, int(math.ceil((max(ay, by) + r - Y0) / G)))
    dx = bx - ax
    dy = by - ay
    LL = dx * dx + dy * dy
    rr = r * r + 1e-12
    for y in range(y0, y1 + 1):
        py = Y0 + y * G
        for x in range(x0, x1 + 1):
            px = X0 + x * G
            t = 0.0
            if LL > 0:
                t = ((px - ax) * dx + (py - ay) * dy) / LL
                if t < 0:
                    t = 0.0
                elif t > 1:
                    t = 1.0
            ex = px - (ax + t * dx)
            ey = py - (ay + t * dy)
            if ex * ex + ey * ey <= rr:
                mask[y, x] = val


@njit(cache=True)
def dijkstra(free, freed, vfree, tgt, through, pen, vpen, src, routable, pref, lcost, via_cost, bend, gap, maxn, flow, useflow, stair, srun, ax0=0, ay0=0, ax1=0, ay1=0, aw=0.0):
    """free/freed/tgt/pen: [NL, h, w]; vfree/through/vpen: [h, w]; src: node indices. Returns the path (node indices,
    source first) or an empty array. A node is L * h * w + y * w + x.
    flow [2, NL, h, w] (used when useflow): extra price of a step into a cell, [0] for a step that moves in x (the
    track runs across current that flows in y), [1] for a step that moves in y; a diagonal step pays 0.71 of both.
    stair: extra price of a bend that comes fewer than srun cells after the bend before it (a staircase step or a
    jog); the first bend of a path and bends after a long straight run pay only `bend`.
    aw > 0: A* search, the remaining octile distance (in cells, times aw) to the box ax0..ax1, ay0..ay1 that holds
    every target cell is added to the heap key; aw <= the cheapest price per cell keeps the result the cheapest path."""
    nl, h, w = free.shape
    A = h * w
    N = nl * A
    dist = np.full(N, np.inf, dtype=np.float32)
    par = np.full(N, -1, dtype=np.int32)
    pdir = np.full(N, -1, dtype=np.int8)
    sv = np.zeros(N, dtype=np.int16)
    rl = np.zeros(N, dtype=np.int16)
    heap = [(np.float32(0.0), np.int64(-1))]
    heap.pop()
    for s in src:
        dist[s] = 0.0
        sv[s] = gap
        rl[s] = srun
        hv0 = 0.0
        if aw > 0.0:
            r0 = s - (s // A) * A
            sy0 = r0 // w
            sx0 = r0 - sy0 * w
            dx0 = (ax0 - sx0) if sx0 < ax0 else ((sx0 - ax1) if sx0 > ax1 else 0)
            dy0 = (ay0 - sy0) if sy0 < ay0 else ((sy0 - ay1) if sy0 > ay1 else 0)
            hv0 = aw * (max(dx0, dy0) + 0.4142 * min(dx0, dy0))
        heapq.heappush(heap, (np.float32(hv0), np.int64(s)))
    DX = np.array([1, -1, 0, 0, 1, 1, -1, -1])
    DY = np.array([0, 0, 1, -1, 1, -1, 1, -1])
    goal = -1
    seen = 0
    while len(heap) > 0:
        f, idx = heapq.heappop(heap)
        g = dist[idx]
        L = idx // A
        r = idx - L * A
        y = r // w
        x = r - y * w
        hv = 0.0
        if aw > 0.0:
            ddx = (ax0 - x) if x < ax0 else ((x - ax1) if x > ax1 else 0)
            ddy = (ay0 - y) if y < ay0 else ((y - ay1) if y > ay1 else 0)
            hv = aw * (max(ddx, ddy) + 0.4142 * min(ddx, ddy))
        if f > g + hv + (1e-6 if aw == 0.0 else 1e-2):
            continue
        if tgt[L, y, x] and g > 0:
            goal = idx
            break
        seen += 1
        if seen > maxn:
            break
        if routable[L]:
            lc = lcost[L]
            pd = pdir[idx]
            for k in range(8):
                X = x + DX[k]
                Y = y + DY[k]
                if X < 0 or Y < 0 or X >= w or Y >= h:
                    continue
                if not free[L, Y, X]:
                    if not tgt[L, Y, X]:
                        continue
                if k >= 4:
                    if not (freed[L, y, x] and (freed[L, Y, X] or tgt[L, Y, X])):
                        continue
                    c = 1.4142
                else:
                    c = 1.0
                if pref[L] == 1 and DX[k] != 0:
                    c *= 1.7
                elif pref[L] == 2 and DY[k] != 0:
                    c *= 1.7
                c = c * lc + pen[L, Y, X]
                if useflow:
                    if k >= 4:
                        c += 0.7071 * (flow[0, L, Y, X] + flow[1, L, Y, X])
                    elif DX[k] != 0:
                        c += flow[0, L, Y, X]
                    else:
                        c += flow[1, L, Y, X]
                turn = pd != -1 and pd != k
                if turn:
                    c += bend
                    if rl[idx] < srun:
                        c += stair
                ng = g + c
                ni = L * A + Y * w + X
                if ng < dist[ni]:
                    dist[ni] = ng
                    par[ni] = idx
                    pdir[ni] = k
                    if turn:
                        rl[ni] = 1
                    elif rl[idx] < srun:
                        rl[ni] = rl[idx] + 1
                    else:
                        rl[ni] = srun
                    s2 = sv[idx] + 1
                    if s2 > gap:
                        s2 = gap
                    sv[ni] = s2
                    hn = 0.0
                    if aw > 0.0:
                        ddx = (ax0 - X) if X < ax0 else ((X - ax1) if X > ax1 else 0)
                        ddy = (ay0 - Y) if Y < ay0 else ((Y - ay1) if Y > ay1 else 0)
                        hn = aw * (max(ddx, ddy) + 0.4142 * min(ddx, ddy))
                    heapq.heappush(heap, (np.float32(ng + hn), np.int64(ni)))
        th = through[y, x]
        if th or (vfree[y, x] and sv[idx] >= gap and (free[L, y, x] or g == 0)):
            vc = 0.0 if th else via_cost + vpen[y, x]
            for L2 in range(nl):
                if L2 == L:
                    continue
                if not (tgt[L2, y, x] or (routable[L2] and free[L2, y, x])):
                    continue
                ng = g + vc
                ni = L2 * A + r
                if ng < dist[ni]:
                    dist[ni] = ng
                    par[ni] = idx
                    pdir[ni] = -1
                    rl[ni] = srun
                    sv[ni] = 0 if not th else sv[idx]
                    heapq.heappush(heap, (np.float32(ng + hv), np.int64(ni)))
    if goal < 0:
        return np.zeros(0, dtype=np.int64)
    out = [goal]
    cur = goal
    while par[cur] != -1:
        cur = par[cur]
        out.append(cur)
    res = np.zeros(len(out), dtype=np.int64)
    for i in range(len(out)):
        res[i] = out[len(out) - 1 - i]
    return res


# EROUTE_ASTAR=<0..1>: A* instead of plain Dijkstra (the octile distance to the targets' box times this, times the
# cheapest layer price, added to the heap key). 1 still finds the cheapest path and visits far fewer cells on a
# large board; 0 (default) is the plain search. EROUTE_MAXN: cells a search may visit (default: the caller's, 6 M).
ASTAR = float(os.environ.get("EROUTE_ASTAR") or 0)
MAXN = int(float(os.environ.get("EROUTE_MAXN") or 0))
VIA_GAP = max(4, int(round(0.8 / G)))    # cells a path runs before it may change layer again (0.8 mm)
INNER_ENDS = os.environ.get("EROUTE_INNER_ENDS", "1") != "0"

def _inner(m):
    """[NL, h, w] copper mask -> the cells well inside it: two cells (0.1 mm) from the rim where the copper is that
    wide, one cell where it is not (a 0.15 mm track keeps its centre line), the copper itself where it is thinner."""
    out = np.zeros_like(m)
    for L in range(m.shape[0]):
        a = m[L]
        if not a.any(): continue
        e1 = ndimage.binary_erosion(a); e2 = ndimage.binary_erosion(e1)
        o = e2 | (e1 & ~ndimage.binary_dilation(e2, iterations=3))
        out[L] = o | (a & ~ndimage.binary_dilation(e1, iterations=2))
    return out


class DS:
    def __init__(self, NY, NX):
        self.d1 = np.full((NL, NY, NX), BIG, np.float32)
        self.n1 = np.full((NL, NY, NX), -1, np.int32)
        self.d2 = np.full((NL, NY, NX), BIG, np.float32)

    def other(self, n, y0, y1, x0, x1):
        return np.where(self.n1[:, y0:y1, x0:x1] == n, self.d2[:, y0:y1, x0:x1], self.d1[:, y0:y1, x0:x1])

    def clear(self, y0, y1, x0, x1):
        self.d1[:, y0:y1, x0:x1] = BIG
        self.n1[:, y0:y1, x0:x1] = -1
        self.d2[:, y0:y1, x0:x1] = BIG


class World:
    def __init__(self, dump, pro=None, soft_inner=True, verbose=True, all_soft=False, hard_pours=False):
        t0 = time.time()
        D = json.load(open(dump)) if isinstance(dump, str) else dump
        self.D = D
        configure(D, dump if isinstance(dump, str) else pro, quiet=not verbose)
        xs = [p[0] for o in D["outline"] for p in o["ring"]]
        ys = [p[1] for o in D["outline"] for p in o["ring"]]
        self.X0, self.Y0 = min(xs) - 0.5, min(ys) - 0.5
        self.NX = int((max(xs) - min(xs) + 1.0) / G) + 2
        self.NY = int((max(ys) - min(ys) + 1.0) / G) + 2
        self.bbox = (min(xs), min(ys), max(xs), max(ys))
        self.netid = {"": -1}
        self.netname = {}
        for nm in sorted(D["netclass"]):
            if nm == "":
                continue
            self.netid[nm] = len(self.netname) + 1
            self.netname[self.netid[nm]] = nm
        self.cls = {self.netid[nm]: c for nm, c in D["netclass"].items() if nm}
        self.hc = {n for n, c in self.cls.items() if "HighCurrent" in c}
        self.small = {n for n, c in self.cls.items() if not any(k in c for k in ("HighCurrent", "Power", "GND", "GateDrive", "Kelvin"))}
        self.sig = self.small          # small-signal nets (the fine-pitch escapes are for these)
        self._pair_setup(dump, pro, verbose)
        self.soft_ids = {self.netid[n] for n in SOFTNETS if n in self.netid}
        NY, NX = self.NY, self.NX
        self.As, self.Hs, self.Ss = DS(NY, NX), DS(NY, NX), DS(NY, NX)       # static: all copper / HighCurrent non-pad / small-signal non-pad
        self.Ad, self.Hd, self.Sd = DS(NY, NX), DS(NY, NX), DS(NY, NX)       # routed (rip-able)
        self.hole_s = np.full((NY, NX), BIG, np.float32)
        self.hole_d = np.full((NY, NX), BIG, np.float32)
        self.ko_trk = np.zeros((NL, NY, NX), bool)
        self.ko_via = np.zeros((NY, NX), bool)
        self.kdist = None              # distance to the no-track keep-outs, kept only with pair clearances
        self.smd = np.zeros((NY, NX), np.int32)                              # net id + 1 of an SMD pad a via would touch (0 none)
        self.net_items = {}            # net id -> list of static copper items for connectivity
        self._miss, self._padg = {}, {}                # pour or track -> its near-miss pads; net id -> pad polygons (_near_miss)
        self.dyn = {}                  # route id -> dict(net, items)
        self.rid = 0
        self.fill_override = None
        self.voids = []                # [dict(x, y, r)]: no pour within r of (x, y) on any layer
        self.softpen = None            # [NL, NY, NX] price per cell on a current-carrying soft pour (set_softpen)
        self.softpen_nets = {}         # net id -> [(L, y0, y1, x0, x1, price array)]: that net's own share (it does not pay it)
        self.netpen = {}               # net id -> [NL, NY, NX] price per cell for that net only (quiet nets near switching copper)
        self.plan = None               # eplan.Plan: the run's route_plan.txt (order, and prices per net dropped by look_off)
        self.allpen = None             # [NL, NY, NX] price per cell for every net but allpen_free (hot-loop areas); vias pay 4x
        self.allpen_free = set()
        self.stair_on = False          # True: connect() charges the staircase price (the after-routing steps set it)
        self.exit_on = False           # True: connect() charges the pad exit price (the after-routing steps set it)
        self.look_off = False          # True: connect() drops the stair, hot-loop and quiet prices (nets that failed: closing comes first)
        self.price_off = False         # True: connect() ignores the flow prices (route_all sets it for nets that failed)
        self.flow = None               # [2, NL, NY, NX] price of a step across the planned current (set_flow)
        self.flow_nets = {}            # net id -> [(L, y0, y1, x0, x1, [2, h, w])]: that net's own share
        self.flow_via = None           # [NY, NX] price of a via through the planned current (all layers)
        # negotiated rip-up and reroute (eroute.negotiate, EROUTE_RRR=1): a history price per cell that grows where
        # nets fought for room, paid by every net in every search; the present-sharing price of crossing another net's
        # loose route in a ghost search; and pinned routes (taps, power joins) as walls in a ghost search
        self.hist = None               # [NL, NY, NX] float32 or None
        self.pres = 25.0               # ghost: price per cell of a track over another net's loose route (vias 6x)
        self.ghost_pins = False        # ghost: pinned routes of other nets cannot be crossed
        self.soft_anchor = False       # cuts_pour: a plane net's pour piece holding one of its vias is not a split piece (negotiate)
        self.ghost_power = 0.0         # > 0 (with ghost_pins): pinned power-pass routes may be crossed at this many times the present price
        self.no_soft = False           # True: connectivity (pieces, connect) on hard copper only, the plane sheets left out
        # escape reservation (eroute.reserve_escapes, EROUTE_ESC=1): the escape track and via site kept for a
        # fine-pitch pin, as phantom copper of its net in a distance store of its own: every other net keeps its
        # clearance from it (a wall), its own net does not see it. Not copper: no connectivity, nothing written out.
        self.Rs = None                 # DS or None
        self.Gr = []
        self.resv = {}                 # net id -> [items] reserved
        self._nonet = 100000
        self.pad_cells = {}
        self.znet = np.full((NL, NY, NX), -1, np.int32)                       # hard pour at this cell: its net (pours give way to tracks)
        self.zdepth = np.zeros((NL, NY, NX), np.float32)                      # how deep inside that pour (mm from its edge)
        self.padnet = np.full((NL, NY, NX), -1, np.int32)                     # pad copper at this cell: its net
        self.hard_nets = set()                                                # nets whose pours may not be crossed at all
        # ---- board edge and outside (as copper of net EDGE_NET, grown so the 0.15 test gives 0.25)
        im = Image.new("1", (NX, NY), 1)
        dr = ImageDraw.Draw(im)
        for o in D["outline"]:
            dr.polygon([self.pix(x, y) for x, y in o["ring"]], fill=0)
            for hh in o["holes"]:
                dr.polygon([self.pix(x, y) for x, y in hh], fill=1)
        outside = np.array(im, dtype=bool)
        self.outside = outside
        dist = ndimage.distance_transform_edt(~outside).astype(np.float32) * G - (EDGE_CLR - CLR) - 0.035
        np.maximum(dist, 0, out=dist)
        self._edist = dist
        if self.cclr: self.edge = np.where(dist < DMAX, dist, BIG).astype(np.float32)      # the edge has its own rule, not a net's clearance
        self.dropped = []              # [(net name, x, y)] planner vias taken out (drop_static_via)
        self.dropped_t = []            # [(net name, L, ax, ay, bx, by, w)] planner tracks taken out (drop_static_track)
        for L in range(0 if self.cclr else NL):
            ins_dist(self.As.d1, self.As.n1, self.As.d2, L, 0, 0, dist, EDGE_NET)
        # ---- pads
        for p in D["pads"]:
            n = self.netid.get(p["net"], -1)
            if n == -1:
                self._nonet += 1
                n = self._nonet
            p["_n"] = n
            drill = max(p["drill"])
            lays = range(NL) if drill > 0 else [LAYERS.index(l) for l in p["shapes"]]
            if p["npth"]:
                r = drill / 2 + (EDGE_CLR - CLR)
                if self.cclr: ins_min_disc(self.edge, p["x"], p["y"], r, self.X0, self.Y0)
                for L in range(0 if self.cclr else NL):
                    ins_seg(self.As.d1, self.As.n1, self.As.d2, L, p["x"], p["y"], p["x"], p["y"], r, EDGE_NET, self.X0, self.Y0)
                ins_min_disc(self.hole_s, p["x"], p["y"], drill / 2 + 0.25, self.X0, self.Y0)
                continue
            any_shape = None
            for lname, recs in p["shapes"].items():
                any_shape = recs
            for L in lays:
                recs = p["shapes"].get(LAYERS[L], any_shape if drill > 0 else None)
                if not recs:
                    continue
                for rec in recs:
                    xs_ = np.array([q[0] for q in rec["ring"]], dtype=np.float64)
                    ys_ = np.array([q[1] for q in rec["ring"]], dtype=np.float64)
                    if len(xs_) >= 3:
                        ins_poly(self.As.d1, self.As.n1, self.As.d2, L, xs_, ys_, n, self.X0, self.Y0, 0.0)
                        for g in self._grp(self.Gs, n, True): ins_poly(g.d1, g.n1, g.d2, L, xs_, ys_, n, self.X0, self.Y0, 0.0)
                        bx0, by0 = self.cell(xs_.min(), ys_.min()); bx1, by1 = self.cell(xs_.max(), ys_.max())
                        bx0 = max(bx0 - 1, 0); by0 = max(by0 - 1, 0); bx1 = min(bx1 + 2, NX); by1 = min(by1 + 2, NY)
                        if bx1 > bx0 and by1 > by0:
                            pm = self._fill_mask([dict(ring=list(zip(xs_, ys_)), holes=[])], bx0, by0, bx1 - bx0, by1 - by0)
                            self.padnet[L, by0:by1, bx0:bx1][pm] = n
                        self.net_items.setdefault(n, []).append(("P", L, xs_, ys_, p["ref"], p["num"]))
            if drill > 0:
                ins_min_disc(self.hole_s, p["x"], p["y"], drill / 2 + (0.25 if drill >= 0.5 else 0.0), self.X0, self.Y0)
                self.net_items.setdefault(n, []).append(("H", -1, p["x"], p["y"], drill, p["ref"], p["num"]))
            else:
                b = p["box"]
                if min(b[2] - b[0], b[3] - b[1]) <= 1.6:
                    m = VIA_D / 2 + 0.02
                    cx0, cy0 = self.cell(b[0] - m, b[1] - m)
                    cx1, cy1 = self.cell(b[2] + m, b[3] + m)
                    self.smd[max(cy0, 0):cy1 + 1, max(cx0, 0):cx1 + 1] = n + 1
        # ---- pin access: the strip a fine-pitch IC pin needs to get out (0.7 mm outward from the pad) is dear for
        # every other net, on the pad's layer, and a foreign via next to it is dearer still
        self.acc = np.zeros((NL, NY, NX), np.int32)
        fpc = {f["ref"]: f for f in D.get("fps", [])}
        npad = {}
        for p in D["pads"]:
            npad[p["net"]] = npad.get(p["net"], 0) + 1
        for p in D["pads"]:
            f = fpc.get(p["ref"])
            if f is None or f.get("npads", 0) < 8 or max(p["drill"]) > 0 or not p["net"] or npad[p["net"]] < 2:
                continue
            b = p["box"]; pw, ph = b[2] - b[0], b[3] - b[1]
            if min(pw, ph) > 0.4 or max(pw, ph) < 1.5 * min(pw, ph):
                continue
            if ph > pw:
                sg = 1 if p["y"] > f["y"] else -1
                r = (b[0] - 0.08, b[3] if sg > 0 else b[1] - ACC_LEN, b[2] + 0.08, b[3] + ACC_LEN if sg > 0 else b[1])
            else:
                sg = 1 if p["x"] > f["x"] else -1
                r = (b[2] if sg > 0 else b[0] - ACC_LEN, b[1] - 0.08, b[2] + ACC_LEN if sg > 0 else b[0], b[3] + 0.08)
            cx0, cy0 = self.cell(r[0], r[1]); cx1, cy1 = self.cell(r[2], r[3])
            for lname in p["shapes"]:
                sub = self.acc[LAYERS.index(lname), max(cy0, 0):cy1 + 1, max(cx0, 0):cx1 + 1]
                sub[sub == 0] = p["_n"] + 1
        # ---- zones
        self.soft_fill = {}            # net id -> [(L, polys)] soft pours (not obstacles; reached by via / track end)
        for z in D["zones"]:
            n = self.netid.get(z["net"], -1)
            L = LAYERS.index(z["layer"])
            soft = z["net"] in SOFTNETS and ((soft_inner and 0 < L < NL - 1) or z["prio"] == 0 or z["name"].startswith("plane_"))
            z["_soft"] = soft
            if soft or all_soft:
                self.soft_fill.setdefault(n, []).append((L, z["fill"]))
                continue
            self.net_items.setdefault(n, []).append(("Z", L, z["fill"]))
            if hard_pours:
                self._ins_fill(self.As, L, z["fill"], n)
                if n in self.hc:
                    self._ins_fill(self.Hs, L, z["fill"], n)
                for g in self._grp(self.Gs, n): self._ins_fill(g, L, z["fill"], n)
            else:
                bb = self._poly_bbox(z["fill"], 0.1)
                if bb is not None:
                    zx0, zy0, zx1, zy1 = bb
                    m = self._fill_mask(z["fill"], zx0, zy0, zx1 - zx0, zy1 - zy0)
                    if m.any():
                        dep = ndimage.distance_transform_edt(m).astype(np.float32) * G
                        self.znet[L, zy0:zy1, zx0:zx1][m] = n
                        zd = self.zdepth[L, zy0:zy1, zx0:zx1]
                        zd[m] = dep[m]
        # ---- keep-outs
        for k in D["keepouts"]:
            if not (k["no_tracks"] or k["no_vias"]):
                continue
            im = Image.new("1", (NX, NY), 0)
            dr = ImageDraw.Draw(im)
            for pl in k["poly"]:
                dr.polygon([self.pix(x, y) for x, y in pl["ring"]], fill=1)
            m = np.array(im, dtype=bool)
            mt = ndimage.binary_dilation(m, iterations=max(1, int(math.ceil(0.2 / G - 1e-6))))          # 0.2 mm: track half width + margin
            mv = ndimage.binary_dilation(m, iterations=max(1, int(math.ceil(0.3 / G - 1e-6))))
            if self.cclr and k["no_tracks"]:       # high-voltage joins are wide: the margin follows the track's width (masks)
                if self.kdist is None: self.kdist = np.full((NL, NY, NX), BIG, np.float32)
                kd = ndimage.distance_transform_edt(~m).astype(np.float32) * G
                for lname in k["layers"]: np.minimum(self.kdist[LAYERS.index(lname)], kd, out=self.kdist[LAYERS.index(lname)])
            for lname in k["layers"]:
                if k["no_tracks"]:
                    self.ko_trk[LAYERS.index(lname)] |= mt
            if k["no_vias"]:
                self.ko_via |= mv
        # ---- static tracks and vias (the copper plan's)
        for t in D["tracks"]:
            if t["layer"] not in LAYERS:
                continue
            self._ins_track(self.netid.get(t["net"], -1), LAYERS.index(t["layer"]), t["a"], t["b"], t["w"], static=True)
        for v in D["vias"]:
            self._ins_via(self.netid.get(v["net"], -1), v["x"], v["y"], v["size"], v["drill"], static=True)
        if verbose:
            print("world: %d x %d cells, %d nets, built in %.1f s" % (NX, NY, len(self.netname), time.time() - t0), flush=True)

    # ---------------------------------------------------------------- clearance by net pair
    def _pair_setup(self, dump, pro, verbose):
        """cclr and the pair clearances. One extra distance store per group of nets that some net must keep further from
        than CLR (nets with the same clearances to everybody share one): Gs static, Gd routed, Gr reserved."""
        global DMAX
        DMAX = _DMAX0; self.cclr = False; self.C = None; self.Gs, self.Gd, self.Gr = [], [], []
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "copper"))
        import clearance
        src = dump if isinstance(dump, str) else pro
        base = None if not isinstance(src, str) else src[:-len(".e.json")] if src.endswith(".e.json") else os.path.splitext(src)[0]
        C = clearance.of_board(base, self.D["netclass"], self.D["netclass"], CLR)
        if C is None or not C.multi:
            if C is not None and C.skipped and verbose: print("clearance rules not understood, not held: " + ", ".join(C.skipped), flush=True)
            return
        self.cclr = True; self.C = C; self.hc = set(); self.small = set()       # the pair clearances hold the HighCurrent rule too
        DMAX = max(DMAX, math.ceil((C.max + 0.6 + TOL_D) * 10 - 1e-6) / 10)
        sg = C.sigs; cols = {}; self._gof = {}; self._sig = {}
        # per layer: a rule with a (layer outer / inner / name) clause holds only there (a high-voltage board keeps the
        # wide outer spacing and the smaller inner one). A column holds, for each signature q, its clearance on each layer.
        lay = [C.layer_name(LAYERS[L]) for L in range(NL)]
        for t in sg:
            for pad in (False, True):
                col = tuple(tuple(max(C.sclr(q, t, False, pad, ln), CLR) for ln in lay) for q in sg)
                self._gof[(t, pad)] = None if max(max(c) for c in col) <= CLR + 1e-6 else cols.setdefault(col, len(cols))
        free = None in self._gof.values()
        low = {q: np.array([min([c[i][L] for c in cols] + ([CLR] if free else [])) for L in range(NL)], np.float32) for i, q in enumerate(sg)}
        # what a net of each signature needs over CLR, per layer: from everything (its smallest), and from each group beyond that
        self._need = {}
        for i, q in enumerate(sg):
            more = [(g, np.array(c[i], np.float32) - CLR) for c, g in cols.items() if (np.array(c[i]) > low[q] + 1e-6).any()]
            self._need[q] = (_lv(low[q] - CLR), [(g, _lv(e)) for g, e in more])
        # the edge: a net's own edge_clearance rule (a high-voltage class) over the board's, per layer
        self._edge_x = {q: _lv(np.array([max(0.0, (C.sedge(q, False, ln) or 0.0) - EDGE_CLR) for ln in lay], np.float32)) for q in sg}
        self.Gs = [DS(self.NY, self.NX) for _ in cols]; self.Gd = [DS(self.NY, self.NX) for _ in cols]
        if verbose: print(C.text() + "; distances to %.1f mm" % DMAX, flush=True)

    def _sg(self, n):
        q = self._sig.get(n)
        if q is None: q = self._sig[n] = self.C.sig(self.netname.get(n, ""))
        return q

    def _grp(self, stores, n, pad=False):
        """the group stores (of Gs, Gd or Gr) that hold copper of net n: none or one"""
        if not self.cclr: return []
        g = self._gof[(self._sg(n), pad)]
        return [] if g is None else [stores[g]]

    def _eff(self, base, groups, n, y0, y1, x0, x1):
        d = base.other(n, y0, y1, x0, x1)
        if not self.cclr: return d
        lo, more = self._need[self._sg(n)]
        if np.any(lo > 0): d = d - lo
        for g, e in more: d = np.minimum(d, groups[g].other(n, y0, y1, x0, x1) - e)
        return d.astype(np.float32)

    def sd(self, n, y0, y1, x0, x1):
        """distance to the nearest static copper of another net, as net n sees it: legal is >= CLR + half width"""
        d = self._eff(self.As, self.Gs, n, y0, y1, x0, x1)
        if not self.cclr: return d
        ex = self._edge_x[self._sg(n)]
        return np.minimum(d, self.edge[None, y0:y1, x0:x1] - ex) if np.any(ex > 0) else np.minimum(d, self.edge[None, y0:y1, x0:x1])

    def dd(self, n, y0, y1, x0, x1): return self._eff(self.Ad, self.Gd, n, y0, y1, x0, x1)       # the same for routed copper
    def rd(self, n, y0, y1, x0, x1): return self._eff(self.Rs, self.Gr, n, y0, y1, x0, x1)       # and for escape reservations

    def reach_x(self, n):
        """the most net n keeps over CLR from anything"""
        lo, more = self._need[self._sg(n)]
        return float(max([np.max(lo)] + [np.max(e) for _, e in more] + [np.max(self._edge_x[self._sg(n)])]))

    def xtra(self, n, m, pad=False, L=None):
        """mm over CLR that net n's tracks and vias keep from copper of net m (on layer index L; None: the most on any layer)"""
        if self.cclr: return max(0.0, self.C.sclr(self._sg(n), self._sg(m), False, pad, None if L is None else self.C.layer_name(LAYERS[L])) - CLR)
        return (HC_CLR - CLR) if ((n in self.small and m in self.hc) or (n in self.hc and m in self.small)) else 0.0

    # ---------------------------------------------------------------- helpers
    def pix(self, x, y):
        return ((x - self.X0) / G + 0.5, (y - self.Y0) / G + 0.5)

    def cell(self, x, y):
        return int(round((x - self.X0) / G)), int(round((y - self.Y0) / G))

    def xy(self, cx, cy):
        return round(self.X0 + cx * G, 4), round(self.Y0 + cy * G, 4)

    def _fill_mask(self, polys, x0, y0, w, h):
        im = Image.new("1", (w, h), 0)
        dr = ImageDraw.Draw(im)
        for pl in polys:
            if len(pl["ring"]) >= 3:
                dr.polygon([((x - self.X0) / G + 0.5 - x0, (y - self.Y0) / G + 0.5 - y0) for x, y in pl["ring"]], fill=1)
            for hh in pl["holes"]:
                if len(hh) >= 3:
                    dr.polygon([((x - self.X0) / G + 0.5 - x0, (y - self.Y0) / G + 0.5 - y0) for x, y in hh], fill=0)
        return np.array(im, dtype=bool)

    def _poly_bbox(self, polys, margin):
        xs = [q[0] for pl in polys for q in pl["ring"]]
        ys = [q[1] for pl in polys for q in pl["ring"]]
        if not xs:
            return None
        if self.plan is not None:           # the window must hold the planned corridor
            for wx, wy in self.plan.waypoints(n): xs.append(wx); ys.append(wy)
        cx0, cy0 = self.cell(min(xs) - margin, min(ys) - margin)
        cx1, cy1 = self.cell(max(xs) + margin, max(ys) + margin)
        return max(cx0, 0), max(cy0, 0), min(cx1 + 1, self.NX), min(cy1 + 1, self.NY)

    def _ins_fill(self, ds, L, polys, n):
        bb = self._poly_bbox(polys, DMAX + 0.1)
        if bb is None:
            return
        x0, y0, x1, y1 = bb
        m = self._fill_mask(polys, x0, y0, x1 - x0, y1 - y0)
        if not m.any():
            return
        dist = ndimage.distance_transform_edt(~m).astype(np.float32) * G - 0.035
        np.maximum(dist, 0, out=dist)
        ins_dist(ds.d1, ds.n1, ds.d2, L, y0, x0, dist, n)

    def _ins_track(self, n, L, a, b, w, static=False, rid=None):
        A, H, S = (self.As, self.Hs, self.Ss) if static else (self.Ad, self.Hd, self.Sd)
        ins_seg(A.d1, A.n1, A.d2, L, a[0], a[1], b[0], b[1], w / 2, n, self.X0, self.Y0)
        if n in self.hc:
            ins_seg(H.d1, H.n1, H.d2, L, a[0], a[1], b[0], b[1], w / 2, n, self.X0, self.Y0)
        elif n in self.small:
            ins_seg(S.d1, S.n1, S.d2, L, a[0], a[1], b[0], b[1], w / 2, n, self.X0, self.Y0)
        for g in self._grp(self.Gs if static else self.Gd, n): ins_seg(g.d1, g.n1, g.d2, L, a[0], a[1], b[0], b[1], w / 2, n, self.X0, self.Y0)
        it = ("T", L, a[0], a[1], b[0], b[1], w)
        if static:
            self.net_items.setdefault(n, []).append(it)
        return it

    def _ins_via(self, n, x, y, size, drill, static=False):
        A, H, S = (self.As, self.Hs, self.Ss) if static else (self.Ad, self.Hd, self.Sd)
        for L in range(NL):
            ins_seg(A.d1, A.n1, A.d2, L, x, y, x, y, size / 2, n, self.X0, self.Y0)
            if n in self.hc:
                ins_seg(H.d1, H.n1, H.d2, L, x, y, x, y, size / 2, n, self.X0, self.Y0)
            elif n in self.small:
                ins_seg(S.d1, S.n1, S.d2, L, x, y, x, y, size / 2, n, self.X0, self.Y0)
            for g in self._grp(self.Gs if static else self.Gd, n): ins_seg(g.d1, g.n1, g.d2, L, x, y, x, y, size / 2, n, self.X0, self.Y0)
        ins_min_disc(self.hole_s if static else self.hole_d, x, y, drill / 2, self.X0, self.Y0)
        it = ("V", -1, x, y, size, drill)
        if static:
            self.net_items.setdefault(n, []).append(it)
        return it

    def drop_static_via(self, n, x, y, tol=0.01):
        """Take a planner (static) via of net n at (x, y) out of the board: its copper and hole leave the static
        stores (rebuilt round it from what stays). Returns True when there was one."""
        D = self.D; nm = self.netname.get(n)
        hit = [v for v in D["vias"] if v["net"] == nm and abs(v["x"] - x) < tol and abs(v["y"] - y) < tol]
        if not hit:
            return False
        D["vias"] = [v for v in D["vias"] if not any(v is h for h in hit)]
        self.net_items[n] = [it for it in self.net_items.get(n, []) if not (it[0] == "V" and abs(it[2] - x) < tol and abs(it[3] - y) < tol)]
        self.dropped.append((nm, round(x, 4), round(y, 4)))
        r = max(h["size"] for h in hit) / 2 + DMAX + 0.5
        x0, y0 = self.cell(x - r, y - r); x1, y1 = self.cell(x + r, y + r)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1 + 1, self.NX), min(y1 + 1, self.NY)
        self._rebuild_static((x0, y0, x1, y1))
        return True

    def drop_static_track(self, n, L, a, b, tol=0.01):
        """Take a planner (static) track of net n on layer L from a to b out of the board (see drop_static_via)."""
        nm = self.netname.get(n); LN = LAYERS[L]
        same = lambda t: t["net"] == nm and t["layer"] == LN and ((abs(t["a"][0] - a[0]) < tol and abs(t["a"][1] - a[1]) < tol and abs(t["b"][0] - b[0]) < tol and abs(t["b"][1] - b[1]) < tol) or
                                                                  (abs(t["a"][0] - b[0]) < tol and abs(t["a"][1] - b[1]) < tol and abs(t["b"][0] - a[0]) < tol and abs(t["b"][1] - a[1]) < tol))
        hit = [t for t in self.D["tracks"] if same(t)]
        if not hit:
            return False
        self.D["tracks"] = [t for t in self.D["tracks"] if not same(t)]
        self.net_items[n] = [it for it in self.net_items.get(n, []) if not (it[0] == "T" and it[1] == L and same(dict(net=nm, layer=LN, a=it[2:4], b=it[4:6])))]
        self.dropped_t.append((nm, L, round(a[0], 4), round(a[1], 4), round(b[0], 4), round(b[1], 4), hit[0]["w"]))
        r = hit[0]["w"] / 2 + DMAX + 0.5
        x0, y0 = self.cell(min(a[0], b[0]) - r, min(a[1], b[1]) - r); x1, y1 = self.cell(max(a[0], b[0]) + r, max(a[1], b[1]) + r)
        self._rebuild_static((max(x0, 0), max(y0, 0), min(x1 + 1, self.NX), min(y1 + 1, self.NY)))
        return True

    def add_static_track(self, nm, L, a, b, w):
        """Put a dropped planner track back (undo of drop_static_track)."""
        n = self.netid[nm]
        self.D["tracks"].append(dict(net=nm, layer=LAYERS[L], a=list(a), b=list(b), w=w))
        self._ins_track(n, L, a, b, w, static=True)
        self.dropped_t = [d for d in self.dropped_t if not (d[0] == nm and d[1] == L and abs(d[2] - a[0]) < 0.01 and abs(d[3] - a[1]) < 0.01 and abs(d[4] - b[0]) < 0.01 and abs(d[5] - b[1]) < 0.01)]

    def _rebuild_static(self, box):
        """Rebuild the static stores (all copper, HighCurrent, small-signal, holes) in a cell box from the board."""
        x0, y0, x1, y1 = box
        for ds in [self.As, self.Hs, self.Ss] + self.Gs:
            ds.clear(y0, y1, x0, x1)
        self.hole_s[y0:y1, x0:x1] = BIG
        for L in range(0 if self.cclr else NL):
            ins_dist(self.As.d1, self.As.n1, self.As.d2, L, y0, x0, np.ascontiguousarray(self._edist[y0:y1, x0:x1]), EDGE_NET)
        bx0, by0 = self.xy(x0, y0); bx1, by1 = self.xy(x1, y1); m = DMAX + 1.0
        inb = lambda xa, ya, xb, yb: max(xa, xb) >= bx0 - m and min(xa, xb) <= bx1 + m and max(ya, yb) >= by0 - m and min(ya, yb) <= by1 + m
        for p in self.D["pads"]:
            b = p["box"]
            if not inb(b[0], b[1], b[2], b[3]):
                continue
            n = p["_n"]; drill = max(p["drill"])
            if p["npth"]:
                for L in range(0 if self.cclr else NL):
                    ins_seg(self.As.d1, self.As.n1, self.As.d2, L, p["x"], p["y"], p["x"], p["y"], drill / 2 + (EDGE_CLR - CLR), EDGE_NET, self.X0, self.Y0)
                ins_min_disc(self.hole_s, p["x"], p["y"], drill / 2 + 0.25, self.X0, self.Y0)
                continue
            any_shape = None
            for lname, recs in p["shapes"].items():
                any_shape = recs
            lays = range(NL) if drill > 0 else [LAYERS.index(l) for l in p["shapes"]]
            for L in lays:
                recs = p["shapes"].get(LAYERS[L], any_shape if drill > 0 else None)
                for rec in recs or []:
                    xs_ = np.array([q[0] for q in rec["ring"]], dtype=np.float64); ys_ = np.array([q[1] for q in rec["ring"]], dtype=np.float64)
                    if len(xs_) >= 3:
                        ins_poly(self.As.d1, self.As.n1, self.As.d2, L, xs_, ys_, n, self.X0, self.Y0, 0.0)
                        for g in self._grp(self.Gs, n, True): ins_poly(g.d1, g.n1, g.d2, L, xs_, ys_, n, self.X0, self.Y0, 0.0)
            if drill > 0:
                ins_min_disc(self.hole_s, p["x"], p["y"], drill / 2 + (0.25 if drill >= 0.5 else 0.0), self.X0, self.Y0)
        for t in self.D["tracks"]:
            if t["layer"] in LAYERS and inb(t["a"][0], t["a"][1], t["b"][0], t["b"][1]):
                n = self.netid.get(t["net"], -1); L = LAYERS.index(t["layer"])
                ins_seg(self.As.d1, self.As.n1, self.As.d2, L, t["a"][0], t["a"][1], t["b"][0], t["b"][1], t["w"] / 2, n, self.X0, self.Y0)
                if n in self.hc: ins_seg(self.Hs.d1, self.Hs.n1, self.Hs.d2, L, t["a"][0], t["a"][1], t["b"][0], t["b"][1], t["w"] / 2, n, self.X0, self.Y0)
                elif n in self.small: ins_seg(self.Ss.d1, self.Ss.n1, self.Ss.d2, L, t["a"][0], t["a"][1], t["b"][0], t["b"][1], t["w"] / 2, n, self.X0, self.Y0)
                for g in self._grp(self.Gs, n): ins_seg(g.d1, g.n1, g.d2, L, t["a"][0], t["a"][1], t["b"][0], t["b"][1], t["w"] / 2, n, self.X0, self.Y0)
        for v in self.D["vias"]:
            if inb(v["x"], v["y"], v["x"], v["y"]):
                n = self.netid.get(v["net"], -1)
                for L in range(NL):
                    ins_seg(self.As.d1, self.As.n1, self.As.d2, L, v["x"], v["y"], v["x"], v["y"], v["size"] / 2, n, self.X0, self.Y0)
                    if n in self.hc: ins_seg(self.Hs.d1, self.Hs.n1, self.Hs.d2, L, v["x"], v["y"], v["x"], v["y"], v["size"] / 2, n, self.X0, self.Y0)
                    elif n in self.small: ins_seg(self.Ss.d1, self.Ss.n1, self.Ss.d2, L, v["x"], v["y"], v["x"], v["y"], v["size"] / 2, n, self.X0, self.Y0)
                    for g in self._grp(self.Gs, n): ins_seg(g.d1, g.n1, g.d2, L, v["x"], v["y"], v["x"], v["y"], v["size"] / 2, n, self.X0, self.Y0)
                ins_min_disc(self.hole_s, v["x"], v["y"], v["drill"] / 2, self.X0, self.Y0)

    def add_static_via(self, nm, x, y, size=None, drill=None):
        size = VIA_D if size is None else size; drill = VIA_DRILL if drill is None else drill
        """Put a dropped planner via back (undo of drop_static_via)."""
        n = self.netid[nm]
        self.D["vias"].append(dict(net=nm, x=x, y=y, size=size, drill=drill))
        self._ins_via(n, x, y, size, drill, static=True)
        self.dropped = [d for d in self.dropped if not (d[0] == nm and abs(d[1] - x) < 0.01 and abs(d[2] - y) < 0.01)]

    def reserve(self, n, items):
        """Escape reservation: phantom copper of net n (tracks, vias) that other nets keep their clearance from."""
        if self.Rs is None:
            self.Rs = DS(self.NY, self.NX)
            self.Gr = [DS(self.NY, self.NX) for _ in self.Gs]
        for ds in [self.Rs] + self._grp(self.Gr, n):
            for it in items:
                if it[0] == "T":
                    ins_seg(ds.d1, ds.n1, ds.d2, it[1], it[2], it[3], it[4], it[5], it[6] / 2, n, self.X0, self.Y0)
                else:
                    for L in range(NL):
                        ins_seg(ds.d1, ds.n1, ds.d2, L, it[2], it[3], it[2], it[3], it[4] / 2, n, self.X0, self.Y0)
        self.resv.setdefault(n, []).extend(items)

    def release(self, nets):
        """Drop the escape reservations of these nets (the store is rebuilt from the others)."""
        if not any(m in self.resv for m in nets):
            return
        for m in nets:
            self.resv.pop(m, None)
        keep = self.resv; self.resv = {}; self.Rs = None
        for m, its in keep.items():
            self.reserve(m, its)

    # ---------------------------------------------------------------- routed copper
    def add_route(self, n, items, meta=None):
        """items: ("T", L, ax, ay, bx, by, w) / ("V", -1, x, y, size, drill). Returns the route id."""
        self.rid += 1
        for it in items:
            if it[0] == "T":
                self._ins_track(n, it[1], (it[2], it[3]), (it[4], it[5]), it[6])
            else:
                self._ins_via(n, it[2], it[3], it[4], it[5])
        self.dyn[self.rid] = dict(net=n, items=list(items), meta=meta or {})
        return self.rid

    def snapshot(self):
        return dict(self.dyn)

    def restore(self, snap):
        """Put the routed copper back to a snapshot."""
        self.rip([r for r in self.dyn if r not in snap or self.dyn[r] is not snap[r]])
        for r, rec in snap.items():
            if r not in self.dyn:
                for it in rec["items"]:
                    if it[0] == "T":
                        self._ins_track(rec["net"], it[1], (it[2], it[3]), (it[4], it[5]), it[6])
                    else:
                        self._ins_via(rec["net"], it[2], it[3], it[4], it[5])
                self.dyn[r] = rec

    def _items_bbox(self, items, margin):
        xs, ys = [], []
        for it in items:
            if it[0] == "T":
                xs += [it[2], it[4]]; ys += [it[3], it[5]]
            else:
                xs.append(it[2]); ys.append(it[3])
        cx0, cy0 = self.cell(min(xs) - margin, min(ys) - margin)
        cx1, cy1 = self.cell(max(xs) + margin, max(ys) + margin)
        return max(cx0, 0), max(cy0, 0), min(cx1 + 1, self.NX), min(cy1 + 1, self.NY)

    def rip(self, rids):
        """Remove routes; rebuild the routed stores in the area they touched."""
        gone = [self.dyn.pop(r) for r in rids if r in self.dyn]
        if not gone:
            return
        boxes = [self._items_bbox(g["items"], DMAX + 0.4) for g in gone]
        for (x0, y0, x1, y1) in boxes:
            for ds in [self.Ad, self.Hd, self.Sd] + self.Gd:
                ds.clear(y0, y1, x0, x1)
            self.hole_d[y0:y1, x0:x1] = BIG
        # re-insert every remaining routed item that reaches into a cleared box (inserting twice is harmless: min)
        for r, rec in self.dyn.items():
            bb = self._items_bbox(rec["items"], DMAX + 0.4)
            if not any(bb[0] < b[2] and bb[2] > b[0] and bb[1] < b[3] and bb[3] > b[1] for b in boxes):
                continue
            for it in rec["items"]:
                if it[0] == "T":
                    self._ins_track(rec["net"], it[1], (it[2], it[3]), (it[4], it[5]), it[6])
                else:
                    self._ins_via(rec["net"], it[2], it[3], it[4], it[5])

    # ---------------------------------------------------------------- connectivity
    def net_window(self, n, margin=3.0):
        xs, ys = [], []
        for it in self.all_items(n):
            if it[0] == "P":
                xs += [it[2].min(), it[2].max()]; ys += [it[3].min(), it[3].max()]
            elif it[0] == "T":
                xs += [it[2], it[4]]; ys += [it[3], it[5]]
            elif it[0] in ("V", "H"):
                xs.append(it[2]); ys.append(it[3])
            elif it[0] == "Z":
                for pl in it[2]:
                    xs += [q[0] for q in pl["ring"]]; ys += [q[1] for q in pl["ring"]]
        if not xs:
            return None
        cx0, cy0 = self.cell(min(xs) - margin, min(ys) - margin)
        cx1, cy1 = self.cell(max(xs) + margin, max(ys) + margin)
        return max(cx0, 0), max(cy0, 0), min(cx1 + 1, self.NX), min(cy1 + 1, self.NY)

    def set_softpen(self, n, L, wt):
        """A price per cell for other nets' tracks on layer L where net n's soft pour lies: a sheet that carries current
        and that signal tracks would cut into strips (the soft pours themselves cost nothing to cross). May be called
        for several nets and layers; a net never pays for its own sheet."""
        if self.softpen is None:
            self.softpen = np.zeros((NL, self.NY, self.NX), np.float32)
        for L2, polys in self.soft_fill.get(n, []):
            bb = self._poly_bbox(polys, 0.1) if L2 == L else None
            if bb is None: continue
            zx0, zy0, zx1, zy1 = bb
            m = self._fill_mask(polys, zx0, zy0, zx1 - zx0, zy1 - zy0)
            add = np.where(m, np.maximum(wt - self.softpen[L, zy0:zy1, zx0:zx1], 0), 0).astype(np.float32)
            self.softpen[L, zy0:zy1, zx0:zx1] += add
            self.softpen_nets.setdefault(n, []).append((L, zy0, zy1, zx0, zx1, add))

    def set_flow(self, path, k=10.0, cap=60.0, kvia=30.0, par=0.25, capvia=200.0, floor=0.05):
        """Price tracks and vias by the current the copper plan carries where they cut it. path: the .jmap.npz that
        tools/copper/dc_score.py --jmap writes for the planned board (per power net and layer: A per mm of width that
        flows in x and in y, every terminal at its own current). A step that moves in x pays k * (current flowing in
        y) at the cell it enters, a step in y pays k * (current in x), each at most cap; nothing below floor A/mm.
        A step along the flow still pays par times that price: a track with its clearance takes 0.6 mm of width out of
        the sheet wherever it runs. The cap is high on purpose: next to a loaded terminal (several A/mm) a crossing
        costs as much as a long way round. A new via pays kvia * (current through that spot, all layers summed), at
        most capvia: its clearance hole cuts every sheet. A net never pays for its own copper. So a track may run along the flow of a ground or supply
        sheet almost free and pays to run across it, most where the sheet is loaded."""
        Z = np.load(path)
        self.flow = np.zeros((2, NL, self.NY, self.NX), np.float32)
        tot = np.zeros((self.NY, self.NX), np.float32)
        nets = sorted({f.split("|")[0] for f in Z.files})
        for nm in nets:
            n = self.netid.get(nm)
            if n is None or nm + "|org" not in Z.files: continue
            jx0, jy0, res = [float(v) for v in Z[nm + "|org"]]
            for L, lname in enumerate(LAYERS):
                if nm + "|" + lname + "|x" not in Z.files: continue
                jx = Z[nm + "|" + lname + "|x"].astype(np.float32); jy = Z[nm + "|" + lname + "|y"].astype(np.float32)
                H, Wd = jx.shape
                # the router cells this map covers
                cx0, cy0 = self.cell(jx0, jy0); cx1, cy1 = self.cell(jx0 + (Wd - 1) * res, jy0 + (H - 1) * res)
                cx0 = max(cx0, 0); cy0 = max(cy0, 0); cx1 = min(cx1 + 1, self.NX); cy1 = min(cy1 + 1, self.NY)
                if cx1 <= cx0 or cy1 <= cy0: continue
                ix = np.clip(np.round((self.X0 + np.arange(cx0, cx1) * G - jx0) / res).astype(int), 0, Wd - 1)
                iy = np.clip(np.round((self.Y0 + np.arange(cy0, cy1) * G - jy0) / res).astype(int), 0, H - 1)
                # a track with its clearance takes a strip about 0.6 mm wide out of a sheet: look at the flow that wide
                jx = ndimage.maximum_filter(jx, size=3); jy = ndimage.maximum_filter(jy, size=3)
                fx = jx[np.ix_(iy, ix)]; fy = jy[np.ix_(iy, ix)]
                fx[fx < floor] = 0; fy[fy < floor] = 0
                sub = np.stack([np.minimum(k * (fy + par * fx), cap), np.minimum(k * (fx + par * fy), cap)]).astype(np.float32)   # [0] step in x cuts y flow
                self.flow[:, L, cy0:cy1, cx0:cx1] += sub
                self.flow_nets.setdefault(n, []).append((L, cy0, cy1, cx0, cx1, sub, fx + fy))
                tot[cy0:cy1, cx0:cx1] += fx + fy
        self.flow_via = np.minimum(kvia * tot, capvia).astype(np.float32)
        self._flow_k = (kvia, capvia)
        return nets

    def all_items(self, n, with_soft=True):
        out = list(self.net_items.get(n, []))
        for rec in self.dyn.values():
            if rec["net"] == n:
                out += rec["items"]
        if with_soft and not self.no_soft:
            src = self.fill_override if self.fill_override is not None else self.soft_fill
            for L, polys in src.get(n, []):
                out.append(("Z", L, polys))
        return out

    def net_copper(self, n, win):
        """Boolean copper of net n in the window: [NL, h, w], plus the list of through points (vias, plated holes)."""
        x0, y0, x1, y1 = win
        w, h = x1 - x0, y1 - y0
        cu = np.zeros((NL, h, w), np.uint8)
        zcu = np.zeros((NL, h, w), np.uint8)
        thr = []
        X0w, Y0w = self.X0 + x0 * G, self.Y0 + y0 * G
        def padm(it):
            im = Image.new("1", (w, h), 0)
            ImageDraw.Draw(im).polygon([((x - X0w) / G + 0.5, (y - Y0w) / G + 0.5) for x, y in zip(it[2], it[3])], fill=1)
            return np.array(im, dtype=bool)
        items = self.all_items(n)
        by = {}                                       # pad -> tracks that pass it by less than a cell or two, not joined
        for it in items:
            if it[0] == "T":
                for p in self._near_miss(n, it): by.setdefault(id(p), []).append(it)
        for it in items:
            if it[0] == "P":
                pm = padm(it)
                for t in by.get(id(it), []):          # a cell of air between the pad and such a track
                    tm = np.zeros((h, w), np.uint8)
                    paint_seg(tm, t[2], t[3], t[4], t[5], max(t[6] / 2 - 0.03, 0.03), X0w, Y0w, 1)
                    pm &= ~ndimage.binary_dilation(tm, structure=np.ones((3, 3), bool))
                cu[it[1]] |= pm.astype(np.uint8)
            elif it[0] == "T":
                # 0.03 under the half width: two track ends that only touch (0.15 mm tracks whose ends are 0.15 mm
                # apart, left when the via between them is pulled) are not joined in KiCad and must not be here
                paint_seg(cu[it[1]], it[2], it[3], it[4], it[5], max(it[6] / 2 - 0.03, 0.03), X0w, Y0w, 1)
            elif it[0] == "V":
                # a via one cell smaller than it is: a via that only comes within a cell of a pad of its net is not
                # joined to it in KiCad (improve dropped the pad's own stub as a leftover and left the pad open)
                for L in range(NL):
                    paint_seg(cu[L], it[2], it[3], it[2], it[3], it[4] / 2 - 0.07, X0w, Y0w, 1)
                thr.append((it[2], it[3]))
            elif it[0] == "H":
                thr.append((it[2], it[3]))
            elif it[0] == "Z":
                zm = self._fill_mask(it[2], x0, y0, w, h)
                zm &= self.zone_ok(n, it[1], win)
                for p in self._near_miss(n, it): zm &= ~padm(p)      # no cell shared with these pads: the pull-in below then parts them
                zcu[it[1]] |= zm.astype(np.uint8)
        # a pour that only touches a pad or a track along its edge does not connect in KiCad: pull every pour in by
        # one cell, so that only a real overlap counts
        for L in range(NL):
            if zcu[L].any():
                zcu[L] = ndimage.binary_erosion(zcu[L], structure=np.ones((3, 3), bool)).astype(np.uint8)
        if self.voids:                                # pour voids round Kelvin tap vias (rule areas on the board)
            vm = np.zeros((h, w), np.uint8)
            for v in self.voids:
                paint_seg(vm, v["x"], v["y"], v["x"], v["y"], v["r"], X0w, Y0w, 1)
            zcu[:, vm > 0] = 0
        self._zonly = zcu & ~cu                       # cells that are copper only by a pour
        self._zall = zcu
        cu |= zcu
        return cu, thr

    def _near_miss(self, n, it):
        """Pads of net n that this pour or track stops just short of (within 2 cells, no real overlap). The planner
        leaves a gap at a pad it does not serve and ortho.py moves outlines: a gap under a cell looks joined on the
        grid, and the pad stayed open in KiCad with no track laid. Exact geometry decides, once per item."""
        key = (n, id(it[2])) if it[0] == "Z" else (n,) + it
        hit = self._miss.get(key)
        if hit is None or (it[0] == "Z" and hit[0] is not it[2]):
            from shapely import make_valid
            from shapely.geometry import LineString, Polygon
            if n not in self._padg:
                self._padg[n] = [(p, make_valid(Polygon(list(zip(p[2], p[3]))))) for p in self.net_items.get(n, []) if p[0] == "P"]
            pads = [(p, g) for p, g in self._padg[n] if p[1] == it[1]]
            if it[0] == "T": cop = [LineString([it[2:4], it[4:6]]).buffer(it[6] / 2)]
            else: cop = [make_valid(Polygon(pl["ring"], [hh for hh in pl["holes"] if len(hh) >= 3])) for pl in it[2] if len(pl["ring"]) >= 3] if pads else []
            miss = [p for p, g in pads if any(c.dwithin(g, 2 * G) for c in cop) and not any(c.intersects(g.buffer(-0.01)) for c in cop)]
            hit = self._miss[key] = (it[2], miss)
        return hit[1]

    def zone_ok(self, n, L, win):
        """Cells of layer L where a pour of net n survives next to the routed copper of other nets."""
        x0, y0, x1, y1 = win
        ok = np.where(self.Ad.n1[L, y0:y1, x0:x1] == n, self.Ad.d2[L, y0:y1, x0:x1], self.Ad.d1[L, y0:y1, x0:x1]) >= ZCLR + 0.02
        if self.cclr:
            ok &= self.dd(n, y0, y1, x0, x1)[L] >= CLR + 0.02
        if n in self.hc:
            ok &= np.where(self.Sd.n1[L, y0:y1, x0:x1] == n, self.Sd.d2[L, y0:y1, x0:x1], self.Sd.d1[L, y0:y1, x0:x1]) >= HC_CLR + 0.02
        return ok

    def pieces(self, n, win=None):
        """Label the connected pieces of net n. Returns (win, lab[NL, h, w] int32 (0 none), number of pieces, cu, thr)."""
        win = win or self.net_window(n)
        cu, thr = self.net_copper(n, win)
        x0, y0, x1, y1 = win
        lab = np.zeros(cu.shape, np.int32)
        base = 0
        st = np.ones((3, 3), int)
        for L in range(NL):
            l, k = ndimage.label(cu[L], structure=st)
            l[l > 0] += base
            lab[L] = l
            base += k
        parent = list(range(base + 1))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        for (vx, vy) in thr:
            cx, cy = self.cell(vx, vy)
            cx -= x0; cy -= y0
            if not (0 <= cx < x1 - x0 and 0 <= cy < y1 - y0):
                continue
            ls = [lab[L, cy, cx] for L in range(NL) if lab[L, cy, cx] > 0]
            for a in ls[1:]:
                ra, rb = find(ls[0]), find(a)
                if ra != rb:
                    parent[ra] = rb
        roots = {}
        remap = np.zeros(base + 1, np.int32)
        for a in range(1, base + 1):
            r = find(a)
            if r not in roots:
                roots[r] = len(roots) + 1
            remap[a] = roots[r]
        lab = remap[lab]
        # a piece made of pour alone is an island the fill drops: not a piece
        k = len(roots)
        real = np.zeros(k + 1, bool)
        real[np.unique(lab[(cu > 0) & (self._zonly == 0)])] = True
        real[0] = True
        if not real.all():
            newid = np.cumsum(real) - 1
            newid[~real] = 0
            lab = newid.astype(np.int32)[lab]
            cu = cu * (lab > 0)
            self._zonly = self._zonly * (lab > 0)
            self._zall = self._zall * (lab > 0)
            k = int(real.sum()) - 1
        return win, lab, k, cu, thr

    # ---------------------------------------------------------------- legality masks
    def masks(self, n, win, hw, ghost=False, tol=None):
        """free (straight), freed (diagonal) for a track of half width hw; vfree for a new via. With ghost=True the
        routed copper is ignored and returned separately as blocked-by-routes masks."""
        x0, y0, x1, y1 = win
        os_ = self.sd(n, y0, y1, x0, x1)
        if self.Rs is not None:                   # escape reservations of other nets: walls, like static copper
            os_ = np.minimum(os_, self.rd(n, y0, y1, x0, x1))
        od = self.dd(n, y0, y1, x0, x1)
        need = CLR + hw
        if n in self.small:
            hs = self.Hs.other(n, y0, y1, x0, x1) - (HC_CLR - CLR)
            hd = self.Hd.other(n, y0, y1, x0, x1) - (HC_CLR - CLR)
            os_ = np.minimum(os_, hs); od = np.minimum(od, hd)
        elif n in self.hc:
            ss = self.Ss.other(n, y0, y1, x0, x1) - (HC_CLR - CLR)
            sd = self.Sd.other(n, y0, y1, x0, x1) - (HC_CLR - CLR)
            os_ = np.minimum(os_, ss); od = np.minimum(od, sd)
        ko = self.ko_trk[:, y0:y1, x0:x1]
        to, td = (TOL_O, TOL_D) if tol is None else (tol, tol)     # tol: exact copper on cell centres (escapes laid as copper)
        if self.kdist is not None: ko = ko | (self.kdist[:, y0:y1, x0:x1] < hw + td)
        fs = (os_ >= need + to) & ~ko
        fsd = (os_ >= need + td) & ~ko
        bd = od < need + to
        bdd = od < need + td
        vneed = CLR + VIA_D / 2 + to
        vs = (os_.min(axis=0) >= vneed) & ~self.ko_via[y0:y1, x0:x1] & (self.hole_s[y0:y1, x0:x1] >= HOLE2HOLE + VIA_DRILL / 2 + to)
        sm = self.smd[y0:y1, x0:x1]
        vs &= (sm == 0)
        vbd = (od.min(axis=0) < vneed) | (self.hole_d[y0:y1, x0:x1] < HOLE2HOLE + VIA_DRILL / 2 + to)
        if ghost:
            return fs, fsd, vs, bd, bdd, vbd
        return fs & ~bd, fsd & ~bdd, vs & ~vbd, None, None, None

    # ---------------------------------------------------------------- one connection
    def connect(self, n, src_piece=None, w=0.2, layers=None, ghost=False, margin=4.0, via_cost=60.0, bend=3.0,
                lcost=None, pref=None, hist=None, win=None, maxn=6000000, neck=0.15,
                only_target=None, allow_padvia=False, extra_pen=None, zcost=(0.5, 12.0), narrow_pen=0.6, tap=None, acc_pen=6.0, no_flow=False, exact_w=False):
        """Join piece src_piece of net n (default: its smallest piece) to any other piece. Returns dict(items, cells, ...)
        or None. With ghost=True routed copper of other nets may be crossed at a price; the result lists the crossed
        route ids in 'blockers' and nothing is added."""
        layers = ROUTE_LAYERS if layers is None else layers
        nw = getattr(self, "netw", None)
        if nw and n in nw and w < nw[n] and not tap and not exact_w: w = nw[n]          # a net with a width of its own (pairs.py: the 45 ohm line of a pair net)
        nv = getattr(self, "netvia", None)
        if nv and n in nv and via_cost < nv[n]: via_cost = nv[n]         # a net whose vias cost more (pairs.py: a pair net's uncoupled pieces stay on their layer)
        lcost = LCOST if lcost is None else lcost
        pref = PREF if pref is None else pref
        need_d = w / 2 + (CLR + self.reach_x(n) if self.cclr else CLR) + TOL_D
        if need_d > DMAX:      # beyond what the distance stores hold: the search would see free room everywhere
            raise ValueError("a %.2f mm track needs distances to %.2f mm, the stores hold %.2f mm: set EROUTE_DMAX=%.1f" % (w, need_d, DMAX, math.ceil(need_d * 10 + 1) / 10))
        win0 = self.net_window(n, margin)
        if win0 is None:
            return None
        win = win or win0
        win, lab, k, cu, thr = self.pieces(n, win)
        zonly = self._zonly
        if k < 2:
            return dict(done=True)
        x0, y0, x1, y1 = win
        h, wd = y1 - y0, x1 - x0
        # a track must end inside a pour, not on its rim: pour-only cells within 0.1 mm of the pour's edge are no ends
        zrim = np.zeros(zonly.shape, bool)
        for L in range(NL):
            if zonly[L].any():
                zrim[L] = zonly[L].astype(bool) & ~ndimage.binary_erosion(self._zall[L].astype(bool) | (cu[L] > 0), iterations=3)
        sizes = np.bincount(lab.ravel(), minlength=k + 1)
        if src_piece is None:
            src_piece = int(np.argmin(np.where(np.arange(k + 1) == 0, 10 ** 12, sizes)))
        hw_n = neck / 2
        fs, fsd, vs, bd, bdd, vbd = self.masks(n, win, hw_n, ghost)
        f2 = self.masks(n, win, w / 2, ghost)[0] if w / 2 > hw_n + 1e-9 else fs
        if allow_padvia:
            sm = self.smd[y0:y1, x0:x1]
            vs2 = self.masks(n, win, hw_n, ghost)[2]
            # a via in an own-net pad: allowed on request
            os_ = self.sd(n, y0, y1, x0, x1)
            vneed = CLR + VIA_D / 2 + TOL_O
            own = (sm == n + 1) & (os_.min(axis=0) >= vneed) & ~self.ko_via[y0:y1, x0:x1] & (self.hole_s[y0:y1, x0:x1] >= HOLE2HOLE + VIA_DRILL / 2 + TOL_O)
            if not ghost:
                own &= ~((self.dd(n, y0, y1, x0, x1).min(axis=0) < vneed) | (self.hole_d[y0:y1, x0:x1] < HOLE2HOLE + VIA_DRILL / 2 + TOL_O))
            vs = vs | own
        src_mask = (lab == src_piece)
        tgt = ((lab > 0) & ~src_mask) & ~zrim
        if tap is not None:
            # Kelvin tap: the only target is the tap via at (x, y), reached on an inner layer; every other piece of
            # the net's own copper is an obstacle (the tap must not touch the pour it senses across)
            tx, ty, tl = tap
            X0w, Y0w = self.X0 + x0 * G, self.Y0 + y0 * G
            tg2 = np.zeros(tgt.shape, np.uint8)
            for L in tl:
                paint_seg(tg2[L], tx, ty, tx, ty, VIA_D / 2 - 0.05, X0w, Y0w, 1)
            near = np.zeros(tgt.shape[1:], np.uint8)
            paint_seg(near, tx, ty, tx, ty, VIA_D / 2 + 0.6, X0w, Y0w, 1)
            own = (lab > 0) & ~src_mask
            it = int(round((hw_n + ZCLR + 0.05) / G))
            blk = np.zeros(own.shape, bool)
            for L in range(NL):
                if own[L].any():
                    blk[L] = ndimage.binary_dilation(own[L] & ~(near > 0), iterations=it)
            fs = fs & ~blk
            fsd = fsd & ~blk
            f2 = f2 & ~blk
            vs = vs & ~(blk[0] | blk[NL - 1])
            tgt = tg2.astype(bool)
        if only_target is not None:
            tgt &= np.isin(lab, list(only_target) if hasattr(only_target, "__iter__") else [only_target])
        # a track must end well inside a pour: targets on pours are trimmed by the raster (they are cell centres inside copper)
        routable = np.zeros(NL, np.uint8)
        for L in layers:
            routable[L] = 1
        # tracks may only end on copper that is on a routable layer, or reach any layer's copper by a via (through / new)
        through = np.zeros((h, wd), np.uint8)
        for (vx, vy) in thr:
            cx, cy = self.cell(vx, vy)
            if 0 <= cx - x0 < wd and 0 <= cy - y0 < h:
                through[cy - y0, cx - x0] = 1
        pen = np.zeros((NL, h, wd), np.float32)
        pen += np.where(f2, 0.0, narrow_pen).astype(np.float32)      # prefer room for the full width
        vpen = np.zeros((h, wd), np.float32)
        if hist is not None:
            pen += hist[:, y0:y1, x0:x1]
        if self.hist is not None:
            hh = self.hist[:, y0:y1, x0:x1]
            pen += hh
            vpen += 2.0 * hh.max(axis=0)
        if ghost and self.ghost_pins:
            pb, pvb, ppw, pvw = self.pin_block(n, win, hw_n)
            fs = fs & ~pb; fsd = fsd & ~pb; vs = vs & ~pvb
            if self.ghost_power > 0:
                pen += np.where(ppw, self.ghost_power * self.pres, 0.0).astype(np.float32)
                vpen += np.where(pvw, 6.0 * self.ghost_power * self.pres, 0.0).astype(np.float32)
        if extra_pen is not None:
            pen += extra_pen[:, y0:y1, x0:x1]
        if ghost:
            pen += np.where(bd, self.pres, 0.0).astype(np.float32)
            vpen += np.where(vbd, 6.0 * self.pres, 0.0).astype(np.float32)
        # other nets' pours give way to a track, at a price that grows with the depth into the pour
        zn = self.znet[:, y0:y1, x0:x1]
        zo = (zn >= 0) & (zn != n)
        zd = np.minimum(self.zdepth[:, y0:y1, x0:x1], 1.2)
        zp = np.where(zo, zcost[0] + zcost[1] * zd * zd, 0.0).astype(np.float32)
        if self.hard_nets:
            zp[np.isin(zn, list(self.hard_nets)) & zo] = 5000.0
        pen += zp
        vpen += 4.0 * zp.sum(axis=0)
        if self.price_off:               # closing a net comes before loss: a net that failed is tried without the flow prices
            no_flow = True
        if self.softpen is not None:
            pen += self.softpen[:, y0:y1, x0:x1]
            for (Ls, sy0, sy1, sx0, sx1, add) in self.softpen_nets.get(n, []):     # not for its own sheet
                a0, a1, b0, b1 = max(sy0, y0), min(sy1, y1), max(sx0, x0), min(sx1, x1)
                if a1 > a0 and b1 > b0:
                    pen[Ls, a0 - y0:a1 - y0, b0 - x0:b1 - x0] -= add[a0 - sy0:a1 - sy0, b0 - sx0:b1 - sx0]
        if self.allpen is not None and n not in self.allpen_free and not self.look_off:
            ap = self.allpen[:, y0:y1, x0:x1]
            pen += ap
            vpen += 4.0 * ap.max(axis=0)
        if n in self.netpen and extra_pen is None and not self.look_off:
            pen += self.netpen[n][:, y0:y1, x0:x1]
        if self.plan is not None and not self.look_off:
            self.plan.add(n, pen, vpen, win)
        flow = _NOFLOW
        if self.flow is not None and not no_flow:
            flow = self.flow[:, :, y0:y1, x0:x1]
            vadd = self.flow_via[y0:y1, x0:x1]
            if n in self.flow_nets:
                flow = flow.copy(); own = np.zeros((h, wd), np.float32)
                for (Ls, sy0, sy1, sx0, sx1, sub, jsum) in self.flow_nets[n]:
                    a0, a1, b0, b1 = max(sy0, y0), min(sy1, y1), max(sx0, x0), min(sx1, x1)
                    if a1 > a0 and b1 > b0:
                        flow[:, Ls, a0 - y0:a1 - y0, b0 - x0:b1 - x0] -= sub[:, a0 - sy0:a1 - sy0, b0 - sx0:b1 - sx0]
                        own[a0 - y0:a1 - y0, b0 - x0:b1 - x0] += jsum[a0 - sy0:a1 - sy0, b0 - sx0:b1 - sx0]
                np.maximum(flow, 0, out=flow)
                vadd = np.maximum(vadd - self._flow_k[0] * own, 0)
            vpen += vadd
            flow = np.ascontiguousarray(flow)
        if self.exit_on and EXIT > 0 and not self.look_off and not tap:
            pads = self.exit_pads(n, w)
            if pads:
                ep, es = padexit.price(pads, w / 2, G, self.X0 + x0 * G, self.Y0 + y0 * G, (NL, h, wd), EXIT)
                pen += ep
                flow = es if flow.shape[2] == 1 else np.ascontiguousarray(flow + es)
        if acc_pen:
            ac = self.acc[:, y0:y1, x0:x1]
            fo = (ac > 0) & (ac != n + 1)
            if fo.any():
                pen += np.where(fo, acc_pen, 0.0).astype(np.float32)
                vpen += np.where(ndimage.binary_dilation(fo[0] | fo[NL - 1], iterations=max(1, int(round(0.45 / G)))), 25.0 * acc_pen, 0.0).astype(np.float32)      # 0.45 mm: a via nearer than that shuts the strip
        free = fs.astype(np.uint8)
        freed = fsd.astype(np.uint8)
        sidx0 = np.flatnonzero((src_mask & ~zrim).ravel())
        if len(sidx0) == 0:
            return None
        # a track starts and ends inside copper, not on its rim: an end on a pad corner overlaps the pad by a sliver
        # (KiCad: connection narrower than the track). Where that leaves no path, the rim will do.
        deep = tap is None and INNER_ENDS
        sidx = np.flatnonzero(_inner(src_mask & ~zrim).ravel()) if deep else sidx0
        tg = (_inner(tgt) if deep else tgt).astype(np.uint8)
        A = h * wd
        for attempt in range(6):
            ab = (0, 0, 0, 0)
            if ASTAR > 0:                 # A*: the box of every cell a path may end on (targets on any layer)
                ty_, tx_ = np.nonzero(tg.any(axis=0))
                if len(tx_): ab = (int(tx_.min()), int(ty_.min()), int(tx_.max()), int(ty_.max()))
            path = dijkstra(free, freed, vs.astype(np.uint8), tg, through, pen, vpen, sidx.astype(np.int64), routable,
                            np.array(pref, np.int64), np.array(lcost, np.float64), via_cost, bend, VIA_GAP, MAXN or maxn, flow, flow.shape[2] > 1, STAIR if (self.stair_on and not self.look_off) else 0.0, STAIR_RUN,
                            ab[0], ab[1], ab[2], ab[3], ASTAR * float(min(lcost[i] for i in layers)) if ASTAR > 0 and len(tx_) else 0.0)
            if len(path) == 0 and deep:
                deep = False; sidx = sidx0; tg = tgt.astype(np.uint8); continue
            if len(path) == 0:
                return None
            cells = [(int(p // A), int((p % A) // wd) + y0, int((p % A) % wd) + x0) for p in path]
            if ghost and not self.ghost_pins:
                break
            # (a ghost search of negotiate checks pour cuts too: a way that only looks free because it splits a pour
            # must not hide the route that is really in the way)
            items = self.emit(n, cells, w, neck, f2, win, through)
            cut = self.cuts_pour(n, items)
            if cut is None:
                break
            M, Lc, (bx0, by0, bx1, by1) = cut
            # that pour may not be crossed here: price it out around the cut and look again
            sub = pen[Lc, max(by0 - y0, 0):by1 - y0, max(bx0 - x0, 0):bx1 - x0]
            sub[zn[Lc, max(by0 - y0, 0):by1 - y0, max(bx0 - x0, 0):bx1 - x0] == M] += 800.0
            vsub = vpen[max(by0 - y0, 0):by1 - y0, max(bx0 - x0, 0):bx1 - x0]
            vsub[zn[Lc, max(by0 - y0, 0):by1 - y0, max(bx0 - x0, 0):bx1 - x0] == M] += 3000.0
        else:
            return None
        res = dict(cells=cells, src_piece=src_piece, pieces=k)
        if ghost:
            hit = set()
            for (L, cy, cx) in cells:
                if bd[L, cy - y0, cx - x0]:
                    hit.add((L, cy, cx))
            vias = [(cells[i][1], cells[i][2]) for i in range(1, len(cells)) if cells[i][0] != cells[i - 1][0]]
            for (cy, cx) in vias:
                if vbd[cy - y0, cx - x0]:
                    for L in layers:
                        hit.add((L, cy, cx))
            res["blockers"] = self.routes_near(n, cells, vias, hw_n)
            res["hit"] = sorted(hit)
            return res
        res["items"] = items
        return res

    def exit_pads(self, n, w):
        """boxes (layer, x0, y0, x1, y1) of net n's surface pads that stand square on the page and are wider than the track"""
        out = []
        for p in self.D["pads"]:
            if p.get("_n") != n or max(p["drill"]) > 0: continue
            for ln, shapes in p["shapes"].items():
                if ln not in LAYERS: continue
                for s in shapes:
                    xs = [q[0] for q in s["ring"]]; ys = [q[1] for q in s["ring"]]; b = (min(xs), min(ys), max(xs), max(ys))
                    r = np.asarray(s["ring"], float); a = 0.5 * abs(np.dot(r[:, 0], np.roll(r[:, 1], 1)) - np.dot(r[:, 1], np.roll(r[:, 0], 1)))
                    if a > 0.88 * (b[2] - b[0]) * (b[3] - b[1]) and w <= min(b[2] - b[0], b[3] - b[1]) + 0.02: out.append((LAYERS.index(ln),) + b)
        return out

    def pin_block(self, n, win, hw):
        """Cells of the window where pinned routes of other nets (taps, joins, power) leave no room: (track [NL, h, w],
        via [h, w]) masks. A ghost search with ghost_pins treats them as walls, so it never asks to pull them."""
        x0, y0, x1, y1 = win
        h, w = y1 - y0, x1 - x0
        X0w, Y0w = self.X0 + x0 * G, self.Y0 + y0 * G
        tb = np.zeros((NL, h, w), np.uint8)
        vb = np.zeros((h, w), np.uint8)
        tpw = np.zeros((NL, h, w), np.uint8)       # power-pass routes when ghost_power: priced, not walls
        vpw = np.zeros((h, w), np.uint8)
        bx0, by0 = X0w - 2.0, Y0w - 2.0
        bx1, by1 = X0w + w * G + 2.0, Y0w + h * G + 2.0
        for rec in self.dyn.values():
            if rec["net"] == n or not rec["meta"].get("pin"):
                continue
            extra = self.xtra(n, rec["net"])
            soft = self.ghost_power > 0 and relayable(rec["meta"])
            tb_, vb_ = (tpw, vpw) if soft else (tb, vb)
            for it in rec["items"]:
                if it[0] == "T":
                    if max(it[2], it[4]) < bx0 or min(it[2], it[4]) > bx1 or max(it[3], it[5]) < by0 or min(it[3], it[5]) > by1:
                        continue
                    paint_seg(tb_[it[1]], it[2], it[3], it[4], it[5], it[6] / 2 + CLR + hw + TOL_D + extra, X0w, Y0w, 1)
                    paint_seg(vb_, it[2], it[3], it[4], it[5], it[6] / 2 + CLR + VIA_D / 2 + TOL_O + extra, X0w, Y0w, 1)
                else:
                    if not (bx0 <= it[2] <= bx1 and by0 <= it[3] <= by1):
                        continue
                    for L in range(NL):
                        paint_seg(tb_[L], it[2], it[3], it[2], it[3], it[4] / 2 + CLR + hw + TOL_D + extra, X0w, Y0w, 1)
                    paint_seg(vb_, it[2], it[3], it[2], it[3], max(CLR + VIA_D / 2 + it[4] / 2, HOLE2HOLE + VIA_DRILL) + TOL_O + extra, X0w, Y0w, 1)
        return tb.astype(bool), vb.astype(bool), tpw.astype(bool), vpw.astype(bool)

    def cuts_pour(self, n, items, margin=2.0, min_cells=150):
        """Would this route split a hard pour of another net (or cut one of that net's pads off its pour)?
        Looks at each crossed pour layer by layer in a window round the route. Returns (net, layer, window) or None."""
        x0, y0, x1, y1 = self._items_bbox(items, margin)
        h, w = y1 - y0, x1 - x0
        X0w, Y0w = self.X0 + x0 * G, self.Y0 + y0 * G
        zn = self.znet[:, y0:y1, x0:x1]
        halo = np.zeros((NL, h, w), np.uint8)
        halo2 = np.zeros((NL, h, w), np.uint8)
        clr2 = max(ZCLR, CLR + self.reach_x(n)) if self.cclr else HC_CLR
        for it in items:
            if it[0] == "T":
                paint_seg(halo[it[1]], it[2], it[3], it[4], it[5], it[6] / 2 + ZCLR + 0.03, X0w, Y0w, 1)
                paint_seg(halo2[it[1]], it[2], it[3], it[4], it[5], it[6] / 2 + clr2 + 0.03, X0w, Y0w, 1)
            else:
                for L in range(NL):
                    paint_seg(halo[L], it[2], it[3], it[2], it[3], it[4] / 2 + ZCLR + 0.03, X0w, Y0w, 1)
                    paint_seg(halo2[L], it[2], it[3], it[2], it[3], it[4] / 2 + clr2 + 0.03, X0w, Y0w, 1)
        st = np.ones((3, 3), int)
        for L in range(NL):
            hit = zn[L][(halo2[L] > 0) & (zn[L] >= 0) & (zn[L] != n)]
            if len(hit) == 0:
                continue
            for M in np.unique(hit):
                M = int(M)
                hl = halo2[L] if (M in self.hc and n in self.small) else halo[L]
                if self.cclr and CLR + self.xtra(n, M) > ZCLR + 1e-6:      # KiCad's fill keeps the pair's clearance
                    r2 = CLR + self.xtra(n, M) + 0.03; hl = np.zeros((h, w), np.uint8)
                    for it in items:
                        if it[0] == "V": paint_seg(hl, it[2], it[3], it[2], it[3], it[4] / 2 + r2, X0w, Y0w, 1)
                        elif it[1] == L: paint_seg(hl, it[2], it[3], it[4], it[5], it[6] / 2 + r2, X0w, Y0w, 1)
                if not ((zn[L] == M) & (hl > 0)).any():
                    continue
                pads = self.padnet[L, y0:y1, x0:x1] == M
                if self.soft_anchor and M in self.soft_ids:
                    # a plane net's pour piece that keeps a via or plated hole of its own is still joined (through the
                    # planes): count it like a piece with a pad, so cutting it off is no split
                    am = np.zeros((h, w), np.uint8)
                    for it2 in self.all_items(M, with_soft=False):
                        if it2[0] in ("V", "H") and x0 * G + self.X0 - 1 <= it2[2] <= x1 * G + self.X0 + 1 and y0 * G + self.Y0 - 1 <= it2[3] <= y1 * G + self.Y0 + 1:
                            paint_seg(am, it2[2], it2[3], it2[2], it2[3], (it2[4] if it2[0] == "V" else it2[4] + 0.2) / 2, X0w, Y0w, 1)
                    pads = pads | (am > 0)
                base = ((zn[L] == M) & self.zone_ok(M, L, (x0, y0, x1, y1))) | pads

                def count(mask):
                    lab, k = ndimage.label(mask, structure=st)
                    if k == 0:
                        return 0
                    sz = np.bincount(lab.ravel(), minlength=k + 1)
                    hasp = np.zeros(k + 1, bool)
                    hasp[np.unique(lab[pads])] = True
                    return int(((sz >= min_cells) | hasp)[1:].sum())
                if count(base & ~((hl > 0) & ~pads)) > count(base):
                    return M, L, (x0, y0, x1, y1)
        return None

    def routes_near(self, n, cells, vias, hw):
        """Route ids of other nets whose copper is closer than the clearance to this path."""
        out = set()
        pts = {}
        for (L, cy, cx) in cells:
            pts.setdefault(L, []).append((self.X0 + cx * G, self.Y0 + cy * G))
        vpts = [(self.X0 + cx * G, self.Y0 + cy * G) for cy, cx in vias]
        for rid, rec in self.dyn.items():
            if rec["net"] == n:
                continue
            extra = self.xtra(n, rec["net"])
            bb = self._items_bbox(rec["items"], 1.0)
            near = False
            for it in rec["items"]:
                if it[0] == "T":
                    need = CLR + hw + it[6] / 2 + TOL_O + extra
                    for (px, py) in pts.get(it[1], ()):
                        if _segd(it[2], it[3], it[4], it[5], px, py) < need:
                            near = True; break
                    if not near:
                        for (px, py) in vpts:
                            if _segd(it[2], it[3], it[4], it[5], px, py) < CLR + VIA_D / 2 + it[6] / 2 + TOL_O + extra:
                                near = True; break
                else:
                    need = CLR + hw + it[4] / 2 + TOL_O + extra
                    for L2, pl in pts.items():
                        for (px, py) in pl:
                            if math.hypot(px - it[2], py - it[3]) < need:
                                near = True; break
                        if near:
                            break
                    if not near:
                        for (px, py) in vpts:
                            if math.hypot(px - it[2], py - it[3]) < max(CLR + VIA_D / 2 + it[4] / 2, HOLE2HOLE + VIA_DRILL) + TOL_O + extra:
                                near = True; break
                if near:
                    break
            if near:
                out.add(rid)
        return out

    def emit(self, n, cells, w, neck, f2, win, through):
        """Cells -> tracks (straight runs merged, one width per run) and vias."""
        x0, y0, x1, y1 = win
        items = []
        runs = []            # (L, [cells])
        cur = [cells[0]]
        for c in cells[1:]:
            if c[0] != cur[-1][0]:
                runs.append(cur)
                # layer change at this (x, y)
                if not through[c[1] - y0, c[2] - x0]:
                    if not any(it[0] == "V" and abs(it[2] - (self.X0 + c[2] * G)) < 1e-6 and abs(it[3] - (self.Y0 + c[1] * G)) < 1e-6 for it in items):
                        items.append(("V", -1, round(self.X0 + c[2] * G, 4), round(self.Y0 + c[1] * G, 4), VIA_D, VIA_DRILL))
                cur = [c]
            else:
                cur.append(c)
        runs.append(cur)
        segs = []
        for run in runs:
            if len(run) < 2:
                continue
            L = run[0][0]
            i = 0
            while i < len(run) - 1:
                dy, dx = run[i + 1][1] - run[i][1], run[i + 1][2] - run[i][2]
                j = i + 1
                while j + 1 < len(run) and (run[j + 1][1] - run[j][1], run[j + 1][2] - run[j][2]) == (dy, dx):
                    j += 1
                wide = all(f2[L, run[k][1] - y0, run[k][2] - x0] for k in range(i, j + 1))
                segs.append([L, run[i], run[j], wide, math.hypot(dy, dx) * (j - i) * G])
                i = j
        tot = sum(s[4] for s in segs) or 1.0
        narrow = sum(s[4] for s in segs if not s[3])
        allnarrow = narrow > 0.5 * tot
        for L, a, b, wide, ln in segs:
            ww = w if (wide and not allnarrow) else neck
            items.append(("T", L, round(self.X0 + a[2] * G, 4), round(self.Y0 + a[1] * G, 4), round(self.X0 + b[2] * G, 4), round(self.Y0 + b[1] * G, 4), ww))
        return items


def relayable(meta):
    """A pinned route that negotiate (EROUTE_RRR) may pull and lay again: a power-pass join, or a routes.txt join that
    carries its layers and width (EROUTE_RRR_JOINS=0 keeps those fixed). Kelvin taps never."""
    if not meta.get("pin") or meta.get("tap"):
        return False
    if meta.get("join"):
        return "jl" in meta and os.environ.get("EROUTE_RRR_JOINS", "1") == "1"
    return bool(meta.get("power"))


@njit(cache=True)
def _segd(ax, ay, bx, by, px, py):
    dx = bx - ax
    dy = by - ay
    LL = dx * dx + dy * dy
    t = 0.0
    if LL > 0:
        t = ((px - ax) * dx + (py - ay) * dy) / LL
        if t < 0:
            t = 0.0
        elif t > 1:
            t = 1.0
    ex = px - (ax + t * dx)
    ey = py - (ay + t * dy)
    return math.sqrt(ex * ex + ey * ey)


@njit(cache=True)
def flood(free, freed, vfree, through, src, routable):
    """Cells a route from src can reach at all (no costs). Returns reached[NL, h, w] uint8."""
    nl, h, w = free.shape
    A = h * w
    seen = np.zeros(nl * A, np.uint8)
    stack = [np.int64(0)]
    stack.pop()
    for s in src:
        seen[s] = 1
        stack.append(np.int64(s))
    DX = np.array([1, -1, 0, 0, 1, 1, -1, -1])
    DY = np.array([0, 0, 1, -1, 1, -1, 1, -1])
    while len(stack) > 0:
        idx = stack.pop()
        L = idx // A
        r = idx - L * A
        y = r // w
        x = r - y * w
        if routable[L]:
            for k in range(8):
                X = x + DX[k]
                Y = y + DY[k]
                if X < 0 or Y < 0 or X >= w or Y >= h or not free[L, Y, X]:
                    continue
                if k >= 4 and not (freed[L, y, x] and freed[L, Y, X]):
                    continue
                ni = L * A + Y * w + X
                if not seen[ni]:
                    seen[ni] = 1
                    stack.append(np.int64(ni))
        if through[y, x] or (vfree[y, x] and free[L, y, x]):
            for L2 in range(nl):
                if L2 != L and routable[L2] and free[L2, y, x]:
                    ni = L2 * A + r
                    if not seen[ni]:
                        seen[ni] = 1
                        stack.append(np.int64(ni))
    return seen.reshape((nl, h, w))


def why(W, n, piece, layers=None, hw=0.075, ghost=True, margin=4.0):
    """Text diagnosis of a piece that cannot be joined: how far can a track get from it."""
    layers = ROUTE_LAYERS if layers is None else layers
    win = W.net_window(n, margin)
    win, lab, k, cu, thr = W.pieces(n, win)
    x0, y0, x1, y1 = win
    fs, fsd, vs, bd, bdd, vbd = W.masks(n, win, hw, ghost)
    routable = np.zeros(NL, np.uint8)
    for L in layers:
        routable[L] = 1
    through = np.zeros(fs.shape[1:], np.uint8)
    for (vx, vy) in thr:
        cx, cy = W.cell(vx, vy)
        if 0 <= cx - x0 < x1 - x0 and 0 <= cy - y0 < y1 - y0:
            through[cy - y0, cx - x0] = 1
    src = np.flatnonzero((lab == piece).ravel()).astype(np.int64)
    r = flood(fs.astype(np.uint8), fsd.astype(np.uint8), vs.astype(np.uint8), through, src, routable)
    out = []
    for L in layers:
        ys, xs = np.nonzero(r[L] & ~(lab[L] == piece))
        if len(xs) == 0:
            out.append("%s: stuck on its own copper" % LAYERS[L])
        else:
            a = W.xy(xs.min() + x0, ys.min() + y0)
            b = W.xy(xs.max() + x0, ys.max() + y0)
            out.append("%s: reaches %d cells, x %.1f..%.1f y %.1f..%.1f" % (LAYERS[L], len(xs), a[0], b[0], a[1], b[1]))
    sy, sx = np.nonzero((lab == piece).any(axis=0))
    return "piece %d at (%.1f, %.1f): " % (piece, *W.xy(int(sx.mean()) + x0, int(sy.mean()) + y0)) + "; ".join(out)

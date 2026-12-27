"""tclean.py: trace cleanup pass for a routed KiCad board (no KiCad needed; geometry from cl_dump.py).

  python3 tclean.py <board.kicad_pcb> <dump.json> <out.kicad_pcb> [--pro template.kicad_pro] [--report out.json]
                    [--revert uuids.txt] [--sweeps 2] [--no-widths]

What it does, net by net (signal nets only, see POLICY):
  1. Splits every net's tracks into chains: runs of segments on one layer between fixed nodes. A node is fixed when it
     is a pad, a via, a junction of three or more tracks, a track end, or a point where another track of the net ends
     on the middle of this one (the T is kept by cutting the host there).
  2. Redraws each chain from its first node to its last with 0/45/90 degree segments only: from the current point it
     takes the farthest original vertex it can reach with a straight, two-segment (diagonal + straight) or
     three-segment (Z) connector that is clear of every other net's copper (pads, tracks, vias, zone fills, holes,
     keep-outs, board edge) by the board's rules, and stays within the net's deviation limit of the old path.
     That removes staircases, off-45 pieces and collinear splits in one step.
  3. Draws the chain at one width: the net class width if it is clear, otherwise the old narrowest width.
  4. Keeps the new chain only if it is better: fewer off-45 segments, fewer segments, no longer than 1.15x.
Nodes never move, so every connection is kept as it was. Power, ground, pours, switch nodes, RF and anything locked
are left as drawn. Run KiCad DRC afterwards (clean_board.sh does, and reverts any chain that DRC flags)."""
import sys, json, math, re, fnmatch, argparse, collections, uuid as _uuid
from shapely.geometry import LineString, Point, Polygon, MultiPolygon, box
from shapely.strtree import STRtree
from shapely.ops import unary_union
import shapely, os as _os0
sys.path.insert(0, _os0.path.join(_os0.path.dirname(_os0.path.abspath(__file__)), '..', 'layout', 'route'))
import padexit

ap = argparse.ArgumentParser()
ap.add_argument('pcb'); ap.add_argument('dump'); ap.add_argument('out')
ap.add_argument('--pro', default=None, help='.kicad_pro whose net classes to use (default: the board\'s own)')
ap.add_argument('--report', default=None)
ap.add_argument('--revert', default=None, help='file of chain ids (from a previous report) to leave as drawn')
ap.add_argument('--sweeps', type=int, default=2)
ap.add_argument('--no-widths', action='store_true')
ap.add_argument('--only', default=None, help='regex: only these nets')
A = ap.parse_args()

D = json.load(open(A.dump))
pro = json.load(open(A.pro or re.sub(r'\.kicad_pcb$', '.kicad_pro', A.pcb)))
NS = pro['net_settings']; PATS = NS.get('netclass_patterns', [])
CLS = {c['name']: c for c in NS['classes']}
def ncls(n):
    for p in PATS:
        if fnmatch.fnmatchcase(n, p['pattern']): return p['netclass']
    return 'Default'

# ---------------------------------------------------------------- policy
# max_dev: how far (mm) a redrawn chain may stray from the old path; widths: whether to unify the width.
# None = leave the net as drawn.
# switch-node nets (left as drawn): the usual converter pin names, plus the board pack's QUIET_AGG
import os as _os
_SWRX = r'(^|/)(SW\d?|SW_\w+|BTST\d?|BST\w*|BOOT\w*|HIDRV\d?|LODRV\d?|HG\d?|LG\d?)$'
SWITCH = re.compile(_SWRX + ('|' + _os.environ['QUIET_AGG'] if _os.environ.get('QUIET_AGG') else ''))
RF = re.compile(r'(RFIO|ANT_IN)$')
def policy(net, zoned):
    if not net or zoned or SWITCH.search(net) or RF.search(net): return None
    c = ncls(net)
    if c == 'Default': return dict(max_dev=2.0, widths=True)
    if c in ('Kelvin', 'GateDrive'): return dict(max_dev=0.35, widths=False)   # pairs and gate loops: only local tidying
    if c in ('Power', 'HighCurrent'): return dict(max_dev=0.35, widths=False)  # tracks that carry current: shape kept
    return None
MIN_W = pro['board']['design_settings']['rules'].get('min_track_width', 0.15)
BASE_CLR = max(c.get('clearance', 0.15) for c in [CLS.get('Default', {'clearance': 0.15})])
# rule values from the board pack's .kicad_pro / .kicad_dru beside --pro (tools/copper/stack.py): HighCurrent non-pad
# copper to Default non-pad copper, copper to edge, hole clearance (Monolith: 0.25, 0.25, 0.2)
import os as _os
sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'copper'))
import stack as _stack
_pro = A.pro or re.sub(r'\.kicad_pcb$', '.kicad_pro', A.pcb)
_RU = _stack.rules(_pro, re.sub(r'\.kicad_pro$', '.kicad_dru', _pro))
HC_CLR = _RU['hc_clr']; EDGE_CLR = _RU['edge']; HOLE_CLR = _RU['hole_to_hole']
EPS = -0.0005        # exact geometry (segments, via and hole circles, pad polygons drawn outside): 0.5 um of rounding
EPS_ZONE = -0.005    # zone fills are KiCad's polygon approximation and get refilled around the new track anyway
# a board with more than one clearance (tools/copper/clearance.py: .kicad_pro classes, .kicad_dru rules): every pair of
# nets keeps its own, and an item's class is then the net's signature there
import clearance as _clearance
_CC = _clearance.Clearances(_pro, re.sub(r'\.kicad_pro$', '.kicad_dru', _pro), {o['net'] for k in ('pads', 'tracks', 'vias', 'zones') for o in D[k]})
PAIRS = _CC if _CC.multi else None
if PAIRS: print(PAIRS.text())
MAX_CLR = max(HC_CLR, PAIRS.max) if PAIRS else HC_CLR
def kcls(n): return PAIRS.sig(n) if PAIRS else ncls(n)
def pair_clr(mycls, ocls, okind):
    if PAIRS: return PAIRS.sclr(mycls, kcls('') if ocls == 'Default' else ocls, False, okind == 'pad')
    c = max(CLS.get(mycls, {}).get('clearance', BASE_CLR), CLS.get(ocls, {}).get('clearance', BASE_CLR))
    small = ('Default',)
    if okind != 'pad' and ((mycls == 'HighCurrent' and ocls in small) or (ocls == 'HighCurrent' and mycls in small)):
        c = max(c, HC_CLR)
    return c

# ---------------------------------------------------------------- geometry of the board
def poly(p):
    g = Polygon(p['ring'], p.get('holes', []))
    return g if g.is_valid else g.buffer(0)
LAYERS = D['layers']
outline = unary_union([poly(p) for p in D['outline']])
edge_line = outline.boundary
za = collections.Counter()
for z in D['zones']:
    if z['teardrop']: continue
    for l, ps in z['fills'].items():
        for p in ps: za[z['net']] += poly(p).area
ZONED = {n for n, a in za.items() if a > 3.0}

# static obstacles per layer: (geom, net, cls, kind, extra_clearance)
static = collections.defaultdict(list)
for p in D['pads']:
    for l, shapes in p['shapes'].items():
        for s in shapes: static[l].append((poly(s), p['net'], kcls(p['net']), 'pad', 0.0))
    if p['hole']:
        h = LineString([p['hole']['a'], p['hole']['b']]) if p['hole']['a'] != p['hole']['b'] else Point(p['hole']['a'])
        for l in LAYERS: static[l].append((h, '' if p['npth'] else p['net'], 'Default', 'npth' if p['npth'] else 'hole', p['hole']['r']))
for v in D['vias']:
    g = Point(v['x'], v['y'])          # exact circle: distance to the centre minus the radius
    for l in v['layers']: static[l].append((g, v['net'], kcls(v['net']), 'via', v['size'] / 2))
for z in D['zones']:
    for l, ps in z['fills'].items():
        for s in ps: static[l].append((poly(s), z['net'], kcls(z['net']), 'zone', z.get('clearance', 0) or 0))
for k in D['keepouts']:
    if not k['no_tracks']: continue
    for l in k['layers']:
        for s in k['poly']: static[l].append((poly(s), '#keepout', 'Default', 'keep', 0.0))


# tracks: live set, indexed per layer; changes are tracked so later checks see them
TR = {}
for t in D['tracks']:
    if t.get('arc'): continue
    TR[t['uuid']] = dict(t, a=tuple(t['a']), b=tuple(t['b']), w=round(t['w'], 4))
ARCS = [t for t in D['tracks'] if t.get('arc')]
track_tree_items = collections.defaultdict(list)
for u, t in TR.items():
    track_tree_items[t['layer']].append(u)
TTREE = {l: STRtree([LineString([TR[u]['a'], TR[u]['b']]) if TR[u]['a'] != TR[u]['b'] else Point(TR[u]['a']) for u in us]) for l, us in track_tree_items.items()}
removed = set()                          # uuids of tracks taken out
added = collections.defaultdict(list)    # layer -> list of (LineString, w, net, cls)
for t in ARCS:                           # arcs stay: obstacles only
    g = LineString([t['a'], t['m'], t['b']])
    static[t['layer']].append((g.buffer(t['w'] / 2), t['net'], kcls(t['net']), 'track', 0.0))
# switch-node copper (aggressors): a redrawn track may not get closer to it than the old track was.
# exposure(line) = length within AGG_NEAR of switch copper on the same layer + length over switch copper on a
# neighbouring layer (what grading's expo.py and the coupling solve punish)
AGG_NEAR = 0.5
_agg = collections.defaultdict(list)
for l, obs in static.items():
    for g, onet, ocls, kind, xc in obs:
        if onet and SWITCH.search(onet) and kind in ('pad', 'zone', 'via'):
            _agg[l].append(g.buffer(xc) if kind == 'via' else g)
for t in D['tracks']:
    if t['net'] and SWITCH.search(t['net']):
        _agg[t['layer']].append(LineString([t['a'], t['b']]).buffer(t['w'] / 2) if t['a'] != t['b'] else Point(t['a']).buffer(t['w'] / 2))
AGG_W = 0.15         # half of the widest signal track: exposure is measured on the track's copper, not its centre line
AGG_SAME = {l: unary_union(v).buffer(AGG_NEAR + AGG_W) for l, v in _agg.items()}
AGG_ADJ = {}
for i, l in enumerate(LAYERS):
    nb = [unary_union(_agg[LAYERS[j]]) for j in (i - 1, i + 1) if 0 <= j < len(LAYERS) and _agg.get(LAYERS[j])]
    if nb: AGG_ADJ[l] = unary_union(nb).buffer(AGG_W)
def exposure(pl, layer):
    if len(pl) < 2: return 0.0
    L = LineString(pl); e = 0.0
    if layer in AGG_SAME: e += L.intersection(AGG_SAME[layer]).length
    if layer in AGG_ADJ: e += L.intersection(AGG_ADJ[layer]).length
    return e
def _qgeom(o): return o[0].buffer(o[4], 8) if o[3] in ('via', 'hole', 'npth') else o[0]     # the tree must see the full circle
TREE = {l: STRtree([_qgeom(o) for o in obs]) for l, obs in static.items()}

def clear(seg, w, layer, net, mycls, ignore=()):
    """True when segment seg (LineString) drawn at width w on layer is legal against all other-net copper."""
    reach = w / 2 + MAX_CLR + 0.3
    q = seg.buffer(reach, 4) if seg.length > 0 else seg.buffer(reach)
    # board edge
    if not outline.contains(seg) or seg.distance(edge_line) < w / 2 + EDGE_CLR + EPS: return False
    for i in TREE[layer].query(q):
        g, onet, ocls, kind, xc = static[layer][i]
        if kind == 'keep':
            if seg.distance(g) < w / 2: return False
            continue
        if kind == 'npth':                  # a non-plated hole is board edge to KiCad
            if seg.distance(g) - xc < w / 2 + EDGE_CLR + EPS: return False
            continue
        if kind == 'hole':
            if onet == net: continue
            if seg.distance(g) - xc < w / 2 + HOLE_CLR + EPS: return False
            continue
        if onet == net: continue
        if kind == 'via':
            if seg.distance(g) - xc < w / 2 + pair_clr(mycls, ocls, kind) + EPS: return False
            continue
        need = w / 2 + max(pair_clr(mycls, ocls, kind), xc)
        if seg.distance(g) < need + (EPS_ZONE if kind == 'zone' else EPS): return False
    if layer in TTREE:
        for i in TTREE[layer].query(q):
            u = track_tree_items[layer][i]
            if u in removed or u in ignore: continue
            t = TR[u]
            if t['net'] == net: continue
            g = LineString([t['a'], t['b']]) if t['a'] != t['b'] else Point(t['a'])
            if seg.distance(g) < w / 2 + t['w'] / 2 + pair_clr(mycls, kcls(t['net']), 'track') + EPS: return False
    for g, ow, onet, ocls in added[layer]:
        if onet == net: continue
        if seg.distance(g) < w / 2 + ow / 2 + pair_clr(mycls, ocls, 'track') + EPS: return False
    return True

# ---------------------------------------------------------------- chains
R3 = lambda p: (round(p[0], 4), round(p[1], 4))
pads_by_net = collections.defaultdict(list)
for p in D['pads']:
    for l, shapes in p['shapes'].items():
        for s in shapes: pads_by_net[(p['net'], l)].append(poly(s))
rawpads = collections.defaultdict(list)
for p in D['pads']:
    if 'w' in p:
        for l in p['shapes']: rawpads[(p['net'], l)].append(p)
def badx(pl, net, layer, w):
    """bad pad exits (padexit.py) of a polyline: corners and long sides count 1, slants 0.5"""
    k = 0.0
    for a, b in zip(pl, pl[1:]):
        for p in rawpads.get((net, layer), ()):
            if abs(p['x'] - a[0]) > 6 and abs(p['x'] - b[0]) > 6: continue
            j = padexit.judge(p, a, b, w)
            if j and j[0]: k += 0.5 if j[0] == 'slant' else 1.0
    return k
vias_by_net = collections.defaultdict(list)
for v in D['vias']:
    for l in v['layers']: vias_by_net[(v['net'], l)].append((v['x'], v['y'], v['size'] / 2))

def build_chains(net, layer, uuids):
    """chains of one net on one layer: list of dict(nodes=[pts], uuids=[...], w=[...])"""
    segs = [TR[u] for u in uuids]
    # T-joints: a track end that lies on the middle of another track splits it there
    pts = collections.defaultdict(list)     # uuid -> extra split points on it
    ends = [R3(s['a']) for s in segs] + [R3(s['b']) for s in segs]
    owner = collections.defaultdict(set)     # end point -> uuids of the segments that end there
    for s in segs: owner[R3(s['a'])].add(s['uuid']); owner[R3(s['b'])].add(s['uuid'])
    nbr = collections.defaultdict(set)       # uuid -> uuids sharing an end point with it
    for p, us in owner.items():
        for u in us: nbr[u] |= us
    pinned = set()                           # vertices that hold a joint made by overlapping copper, not a shared point
    for s in segs:
        L = LineString([s['a'], s['b']])
        if L.length < 1e-6: continue
        for e in set(ends):
            if e == R3(s['a']) or e == R3(s['b']): continue
            if owner[e] & nbr[s['uuid']]: continue          # a neighbour in the same run (staircase step): joined already
            P = Point(e)
            if L.distance(P) <= s['w'] / 2 + 1e-4:
                d = L.project(P)
                # an end that lies in the host's end cap is joined there: no cut, but neither the host's end nor this
                # end may move (KiCad joins them only while one's end point lies in the other's copper)
                da, db = math.dist(e, R3(s['a'])), math.dist(e, R3(s['b']))
                if min(da, db) <= s['w'] / 2 + 0.01 and not (0.005 < d < L.length - 0.005 and L.distance(P) < 1e-4):
                    pinned.add(R3(s['a']) if da < db else R3(s['b'])); pinned.add(e); continue
                if 0.005 < d < L.length - 0.005:
                    q = L.interpolate(d); pts[s['uuid']].append((d, R3((q.x, q.y)), e))
    # a same-net via or pad that the middle of a track passes through: the track is cut there so the joint stays
    padg_ = pads_by_net.get((net, layer), []); vg_ = vias_by_net.get((net, layer), [])
    for s in segs:
        L = LineString([s['a'], s['b']])
        if L.length < 0.01: continue
        hits = [Point(x, y) for x, y, r in vg_ if L.distance(Point(x, y)) <= r + s['w'] / 2]
        for g in padg_:
            if g.distance(Point(s['a'])) < 1e-4 or g.distance(Point(s['b'])) < 1e-4: continue   # already ends in it
            if L.intersects(g):
                ii = L.intersection(g)
                if not ii.is_empty: hits.append(ii.centroid)
        for P in hits:
            d = L.project(P)
            if 0.005 < d < L.length - 0.005:
                q = L.interpolate(d); q = R3((q.x, q.y)); pts[s['uuid']].append((d, q, q))
    # pieces: (a, b, w, uuid) with split points
    pieces = []; tj = set(pinned); link = []; tjoff = set(pinned)
    for s in segs:
        if s['uuid'] in pts:
            sp = sorted(pts[s['uuid']]); prev = R3(s['a'])
            for d, q, e in sp:
                if q != prev: pieces.append((prev, q, s['w'], s['uuid']))
                tj.add(q)
                if q != e: link.append((q, e)); tjoff.add(q); tjoff.add(e)   # T end off the centre line: widths stay too
                tj.add(e); prev = q
            if prev != R3(s['b']): pieces.append((prev, R3(s['b']), s['w'], s['uuid']))
        else:
            if R3(s['a']) != R3(s['b']): pieces.append((R3(s['a']), R3(s['b']), s['w'], s['uuid']))
    adj = collections.defaultdict(list)
    for i, (a, b, w, u) in enumerate(pieces):
        adj[a].append(i); adj[b].append(i)
    padg = pads_by_net.get((net, layer), []); vg = vias_by_net.get((net, layer), [])
    def fixed(p):
        if len(adj[p]) != 2 or p in tj: return True
        for x, y, r in vg:
            if math.hypot(x - p[0], y - p[1]) <= r + 1e-4: return True
        P = Point(p)
        for g in padg:
            if g.distance(P) < 1e-4: return True
        # a vertex shared by pieces of different width keeps its place only if near a pad (a pin neck); else free
        return False
    fx = {p: fixed(p) for p in adj}
    used = [False] * len(pieces); chains = []
    def walk(start, i):
        nodes = [start]; ws = []; us = []; pid = []
        cur = start
        while True:
            used[i] = True; a, b, w, u = pieces[i]
            nxt = b if a == cur else a
            nodes.append(nxt); ws.append(w); us.append(u); pid.append(i); cur = nxt
            if fx[cur]: break
            j = [k for k in adj[cur] if not used[k]]
            if not j: break
            i = j[0]
        def padof(p):               # the chain ends in a pad of its net: that end may land anywhere inside the pad
            if p in tj or len(adj[p]) > 1: return None
            for x, y, r in vg:
                if math.hypot(x - p[0], y - p[1]) <= r + 0.05: return None
            P_ = Point(p)
            for g in padg:
                if g.distance(P_) < 1e-4: return g
            return None
        def free_end(p):            # a track end on nothing: KiCad's dangling test depends on the exact copper there
            if len(adj[p]) != 1 or p in tj: return False
            for x, y, r in vg:
                if math.hypot(x - p[0], y - p[1]) <= r + 1e-4: return False
            P_ = Point(p)
            return not any(g.distance(P_) < 1e-4 for g in padg)
        keepw = any(p in tjoff for p in nodes) or free_end(nodes[0]) or free_end(nodes[-1])
        return dict(nodes=nodes, w=ws, uuids=us, pid=pid, pad0=padof(nodes[0]), padn=padof(nodes[-1]), keepw=keepw)
    for p in adj:
        if fx[p]:
            for i in adj[p]:
                if not used[i]: chains.append(walk(p, i))
    for i in range(len(pieces)):                 # closed loops with no fixed node: leave
        if not used[i]: used[i] = True
    return chains, pieces

# ---------------------------------------------------------------- octilinear connectors
def off45(a, b):
    ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 45
    return min(ang, 45 - ang)
def connectors(p, q):
    """candidate 0/45/90 polylines from p to q (lists of points, both ends included)"""
    dx, dy = q[0] - p[0], q[1] - p[1]; L = math.hypot(dx, dy)
    if L < 1e-6: return [[p]]
    if off45(p, q) <= 0.5: return [[p, q]]
    ax, ay = abs(dx), abs(dy); sx, sy = math.copysign(1, dx), math.copysign(1, dy)
    d = min(ax, ay)                              # diagonal run (per axis)
    if ax > ay: o = (sx * (ax - d), 0.0)
    else: o = (0.0, sy * (ay - d))
    dg = (sx * d, sy * d)
    out = []
    m1 = (p[0] + dg[0], p[1] + dg[1]); out.append([p, m1, q])                     # diagonal then straight
    m2 = (p[0] + o[0], p[1] + o[1]); out.append([p, m2, q])                       # straight then diagonal
    h = (o[0] / 2, o[1] / 2)
    z1 = (p[0] + h[0], p[1] + h[1]); z2 = (z1[0] + dg[0], z1[1] + dg[1]); out.append([p, z1, z2, q])   # Z, diagonal in middle
    g = (dg[0] / 2, dg[1] / 2)
    y1 = (p[0] + g[0], p[1] + g[1]); y2 = (y1[0] + o[0], y1[1] + o[1]); out.append([p, y1, y2, q])     # diagonal - straight - diagonal
    return out

def path_ok(pl, w, layer, net, mycls, ignore):
    for a, b in zip(pl, pl[1:]):
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6: continue
        if not clear(LineString([a, b]), w, layer, net, mycls, ignore): return False
    return True

def redraw(ch, net, layer, pol, w_try):
    """new polyline for one chain at width w_try, or None"""
    P = ch['nodes']; n = len(P) - 1; mycls = kcls(net); ignore = set(ch['uuids'])
    old = LineString(P)
    out = [P[0]]; i = 0
    while i < n:
        done = False
        for k in range(n, i, -1):
            sub = LineString(P[i:k + 1])
            cands = connectors(P[i], P[k])
            best = None
            for c in cands:
                if len(c) == 1: continue
                lc = LineString(c)
                dev = max(shapely.hausdorff_distance(lc, sub, densify=0.25) if sub.length > 0 else 0, 0)
                if dev > pol['max_dev']: continue
                if not path_ok(c, w_try, layer, net, mycls, ignore): continue
                if (layer in AGG_SAME or layer in AGG_ADJ) and exposure(c, layer) > exposure(P[i:k + 1], layer) + 0.02: continue
                key = (len(c), dev)
                if best is None or key < best[0]: best = (key, c)
            if best:
                out += best[1][1:]; i = k; done = True; break
        if not done:
            # the old segment stays as it is (at the trial width it must still be clear)
            if not path_ok([P[i], P[i + 1]], w_try, layer, net, mycls, ignore): return None
            out.append(P[i + 1]); i += 1
    # merge collinear
    m = [out[0]]
    for p in out[1:]:
        if math.hypot(p[0] - m[-1][0], p[1] - m[-1][1]) < 1e-5: continue
        if len(m) >= 2:
            a, b = m[-2], m[-1]
            cr = (b[0] - a[0]) * (p[1] - b[1]) - (b[1] - a[1]) * (p[0] - b[0])
            dot = (b[0] - a[0]) * (p[0] - b[0]) + (b[1] - a[1]) * (p[1] - b[1])
            if abs(cr) < 1e-6 and dot > 0: m[-1] = p; continue
        m.append(p)
    return m

# ---------------------------------------------------------------- min-bend octilinear search inside the corridor
import heapq, numpy as np
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
BEND = {0: 0.0, 1: 0.5, 2: 1.2}            # mm of extra cost for a 45 / 90 degree bend; sharper is not allowed
def obstacles_near(bb, layer, net, ignore):
    """(geometry, needed distance from the track centre line minus w/2, extra radius) of other-net copper in bb"""
    out = []
    if PAIRS: bb = (bb[0] - MAX_CLR - 0.3, bb[1] - MAX_CLR - 0.3, bb[2] + MAX_CLR + 0.3, bb[3] + MAX_CLR + 0.3)     # what is that far outside still matters
    q = box(*bb)
    for i in TREE[layer].query(q):
        g, onet, ocls, kind, xc = static[layer][i]
        if kind == 'keep': out.append((g, 0.0, 0.0)); continue
        if kind == 'npth': out.append((g, EDGE_CLR, xc)); continue
        if onet == net: continue
        if kind == 'hole': out.append((g, HOLE_CLR, xc)); continue
        if kind == 'via': out.append((g, None, xc, ocls, kind)); continue
        out.append((g, None, 0.0, ocls, kind, xc))
    if layer in TTREE:
        for i in TTREE[layer].query(q):
            u = track_tree_items[layer][i]
            if u in removed or u in ignore: continue
            t = TR[u]
            if t['net'] == net: continue
            g = LineString([t['a'], t['b']]) if t['a'] != t['b'] else Point(t['a'])
            out.append((g, None, t['w'] / 2, kcls(t['net']), 'track'))
    for g, ow, onet, ocls in added[layer]:
        if onet == net: continue
        if g.bounds[0] > bb[2] or g.bounds[2] < bb[0] or g.bounds[1] > bb[3] or g.bounds[3] < bb[1]: continue
        out.append((g, None, ow / 2, ocls, 'track'))
    return out

EXITK = 6.0            # mm of extra cost per mm run out of a pad the wrong way (corner, long side, slant), see layout/route/padexit.py
DBG = __import__('os').environ.get('TCLEAN_DEBUG')
def astar(ch, net, layer, pol, w):
    for g in (0.05, 0.025):
        r = astar_g(ch, net, layer, pol, w, g)
        if DBG: print('  astar', g, w, 'n', len(ch['nodes']) - 1, '->', (len(r) - 1) if isinstance(r, list) else r, file=sys.stderr)
        if isinstance(r, list): return r
    return None

def astar_g(ch, net, layer, pol, w, g0):
    P = [tuple(p) for p in ch['nodes']]; mycls = kcls(net)
    pad0, padn = ch.get('pad0'), ch.get('padn')
    if pad0 is not None and padn is None:          # grid on the fixed end
        P = P[::-1]; pad0, padn = padn, pad0
    shrink0 = pad0.buffer(-0.03) if pad0 is not None else None
    shrinkn = padn.buffer(-0.03) if padn is not None else None
    p0, pn = P[0], P[-1]
    old = LineString(P)
    dev = pol['max_dev']
    bb = old.bounds; bb = (bb[0] - dev, bb[1] - dev, bb[2] + dev, bb[3] + dev)
    area = (bb[2] - bb[0]) * (bb[3] - bb[1])
    g = g0
    while area / (g * g) > 120000: g *= 2
    if g > 0.1: return 'big'
    # grid phase: the one most of the chain's inner vertices sit on (the old router's grid), else the first node
    ph = collections.Counter((round(p[0] % g, 3) % g, round(p[1] % g, 3) % g) for p in P[1:-1])
    org = ph.most_common(1)[0][0] if ph else (p0[0] % g, p0[1] % g)
    O = (math.floor(p0[0] / g) * g + org[0], math.floor(p0[1] / g) * g + org[1])
    ix0 = int(math.floor((bb[0] - O[0]) / g)); ix1 = int(math.ceil((bb[2] - O[0]) / g))
    iy0 = int(math.floor((bb[1] - O[1]) / g)); iy1 = int(math.ceil((bb[3] - O[1]) / g))
    nx, ny = ix1 - ix0 + 1, iy1 - iy0 + 1
    xs = O[0] + (np.arange(nx) + ix0) * g; ys = O[1] + (np.arange(ny) + iy0) * g
    X, Y = np.meshgrid(xs, ys, indexing='ij'); pts = shapely.points(X.ravel(), Y.ravel())
    ok = shapely.dwithin(old, pts, dev)                       # the corridor
    ok &= shapely.contains_xy(outline, X.ravel(), Y.ravel())
    ok &= ~shapely.dwithin(edge_line, pts, w / 2 + EDGE_CLR + 0.01)
    tree = STRtree(pts)
    m = 0.012
    oldpts = shapely.dwithin(old, pts, 0.004)
    for o in obstacles_near(bb, layer, net, set(ch['uuids'])):
        gg = o[0]
        if o[1] is not None: need = w / 2 + o[1] + o[2] + m
        elif len(o) == 5: need = w / 2 + o[2] + pair_clr(mycls, o[3], o[4]) + m
        else: need = w / 2 + max(pair_clr(mycls, o[3], o[4]), o[5]) + m
        idx = tree.query(gg, predicate='dwithin', distance=need)
        if DBG and len(idx) and oldpts[idx].any() and g0 == 0.05:
            print('   blocks old path:', o[3:] if len(o) > 3 else o[1:], gg.geom_type, round(float(shapely.distance(gg, old)), 3), 'need', round(need, 3), file=sys.stderr)
        ok[idx] = False
    # the old path is legal as drawn (DRC-clean input): cells on it stay open even where the raster margin grazes a
    # neighbour routed at exactly the clearance; the exact check at the end has the last word
    for A_ in (AGG_SAME.get(layer), AGG_ADJ.get(layer)):
        if A_ is not None and not A_.is_empty and A_.intersects(box(*bb)):
            ok &= ~shapely.contains_xy(A_, X.ravel(), Y.ravel())
    onold = oldpts & shapely.contains_xy(outline, X.ravel(), Y.ravel())
    ok |= onold
    ok = ok.reshape(nx, ny); onold = onold.reshape(nx, ny)
    s = (int(round((p0[0] - O[0]) / g)) - ix0, int(round((p0[1] - O[1]) / g)) - iy0)
    gx = int(round((pn[0] - O[0]) / g)) - ix0; gy = int(round((pn[1] - O[1]) / g)) - iy0
    if not (0 <= gx < nx and 0 <= gy < ny) or not (0 <= s[0] < nx and 0 <= s[1] < ny): return 'goal-out'
    ok[s] = True; ok[gx, gy] = True
    src = [s]; goals = {(gx, gy)}
    flat = np.arange(nx * ny)
    if shrink0 is not None and not shrink0.is_empty:
        inside = shapely.contains_xy(shrink0, X.ravel(), Y.ravel()) & ok.ravel()
        src = [(int(i) // ny, int(i) % ny) for i in flat[inside]] or [s]
    if shrinkn is not None and not shrinkn.is_empty:
        inside = shapely.contains_xy(shrinkn, X.ravel(), Y.ravel()) & ok.ravel()
        gl = {(int(i) // ny, int(i) % ny) for i in flat[inside]}
        if gl: goals = gl
    # the first and last 0.15 mm around the end points: let the search leave a pad even if the margin grazes it
    for (cx, cy) in (s, (gx, gy)):
        r = int(0.15 / g)
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if 0 <= cx + dx < nx and 0 <= cy + dy < ny and dx * dx + dy * dy <= r * r and shapely.dwithin(old, Point(xs[cx + dx], ys[cy + dy]), 0.02):
                    ok[cx + dx, cy + dy] = True
    def h(x, y):
        dx, dy = abs(x - gx), abs(y - gy)
        return g * (max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy))
    bxs = [(0, p['x'] - pw / 2, p['y'] - ph / 2, p['x'] + pw / 2, p['y'] + ph / 2) for p in rawpads.get((net, layer), ()) if p['shape'] == 'rect' and abs(p['rot'] % 90) < 0.1
           and w <= min(p['w'], p['h']) + 0.02 for pw, ph in ((p['h'], p['w']) if round(p['rot'] / 90) % 2 else (p['w'], p['h']),)]
    xp, xs_ = padexit.price(bxs, w / 2, g, xs[0], ys[0], (1, ny, nx), EXITK * g) if bxs else (None, None)      # bad ways out of a pad cost EXITK per mm
    best = {}; pq = []; cnt = 0
    for c0 in src:
        for d in range(8):
            heapq.heappush(pq, (h(*c0), 0.0, cnt, c0[0], c0[1], d, None)); cnt += 1
    prev = {}
    goal = None; seen = 0
    while pq:
        f, c, _, x, y, d, par = heapq.heappop(pq)
        key = (x, y, d)
        if key in prev: continue
        prev[key] = par; seen += 1
        if seen > 400000: return 'budget'
        if (x, y) in goals: goal = key; break
        for nd in (d, (d + 1) % 8, (d - 1) % 8, (d + 2) % 8, (d - 2) % 8):
            dx, dy = DIRS[nd]; X2, Y2 = x + dx, y + dy
            if not (0 <= X2 < nx and 0 <= Y2 < ny) or not ok[X2, Y2]: continue
            if dx and dy and not (ok[x + dx, y] or ok[x, y + dy] or (onold[x, y] and onold[X2, Y2])): continue
            turn = min((nd - d) % 8, (d - nd) % 8)
            step = g * (1.4142135 if dx and dy else 1.0)
            c2 = c + step + (BEND[turn] if par is not None else 0.0)
            if xp is not None: c2 += float(xp[0, Y2, X2]) + (float(xs_[0, 0, Y2, X2]) if dx else 0.0) + (float(xs_[1, 0, Y2, X2]) if dy else 0.0)
            k2 = (X2, Y2, nd)
            if k2 in prev: continue
            if best.get(k2, 1e9) <= c2: continue
            best[k2] = c2
            heapq.heappush(pq, (c2 + h(X2, Y2), c2, cnt, X2, Y2, nd, key)); cnt += 1
    if goal is None: return 'nopath'
    cells = []; k = goal
    while k is not None:
        cells.append(k); k = prev[k]
    cells.reverse()
    # vertices where the direction changes
    V = [(cells[0][0], cells[0][1])]; dirs = []
    for i in range(1, len(cells)):
        if i >= 2 and cells[i][2] != cells[i - 1][2]: V.append((cells[i - 1][0], cells[i - 1][1]))
    V.append((cells[-1][0], cells[-1][1]))
    pl = [(xs[a], ys[b]) for a, b in V]
    if shrink0 is None:
        # leave exactly from p0: move the first bend along the second run so the first run keeps its angle
        if len(pl) >= 3 and math.dist(pl[0], p0) > 1e-6:
            a_, b_, c_ = pl[2], pl[1], pl[0]
            d1 = (b_[0] - a_[0], b_[1] - a_[1]); d2 = (c_[0] - b_[0], c_[1] - b_[1])
            den = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(den) > 1e-12:
                t = ((p0[0] - a_[0]) * d2[1] - (p0[1] - a_[1]) * d2[0]) / den
                nb = (a_[0] + t * d1[0], a_[1] + t * d1[1])
                if math.dist(nb, b_) < 3 * g: pl[1] = nb
        pl[0] = p0
    # land exactly on pn: move the last bend along the previous run so the last run stays at its angle
    if shrinkn is not None and len(goals) > 1: pass
    elif len(pl) >= 3:
        a, b, c = pl[-3], pl[-2], pl[-1]
        d1 = (b[0] - a[0], b[1] - a[1]); d2 = (c[0] - b[0], c[1] - b[1])
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) > 1e-12:
            t = ((pn[0] - a[0]) * d2[1] - (pn[1] - a[1]) * d2[0]) / den
            nb = (a[0] + t * d1[0], a[1] + t * d1[1])
            if math.dist(nb, b) < 3 * g: pl[-2] = nb
    if not (shrinkn is not None and len(goals) > 1): pl[-1] = pn
    pl = [(round(x, 6), round(y, 6)) for x, y in pl]
    q = [pl[0]]
    for p in pl[1:]:
        if math.dist(p, q[-1]) > 1e-5: q.append(p)
    pl = q
    if len(pl) < 2: return 'short'
    if ch.get('pad0') is not None and ch.get('padn') is None: pl = pl[::-1]      # back to the chain's own direction
    if not path_ok(pl, w, layer, net, mycls, set(ch['uuids'])): return 'exact-fail'
    if shapely.hausdorff_distance(LineString(pl), old, densify=0.25) > dev + 0.05: return 'dev'
    return pl

def stats(pl):
    segs = list(zip(pl, pl[1:]))
    L = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in segs)
    off = sum(1 for a, b in segs if math.hypot(b[0] - a[0], b[1] - a[1]) >= 0.3 and off45(a, b) > 1.0)
    short = sum(1 for a, b in segs[1:-1] if math.hypot(b[0] - a[0], b[1] - a[1]) < 0.3)
    return dict(n=len(segs), L=round(L, 4), off=off, short=short)

# ---------------------------------------------------------------- main loop
# width each class is drawn at: the class width when the board already draws most of that class at it, otherwise the
# width the board mostly uses for the class (E draws signals at 0.15 mm: narrowing the rest to it is always legal, and
# a board that reads as one width matters more than which width)
_cw = collections.defaultdict(collections.Counter)
for t in TR.values():
    if policy(t['net'], t['net'] in ZONED) and policy(t['net'], t['net'] in ZONED)['widths']:
        _cw[ncls(t['net'])][t['w']] += math.dist(t['a'], t['b'])
TARGET = {}
for c, cnt in _cw.items():
    main = cnt.most_common(1)[0][0]; cw = CLS.get(c, {}).get('track_width', 0.2)
    TARGET[c] = cw if abs(main - cw) < 1e-6 else max(main, MIN_W)
print('target widths', TARGET, file=sys.stderr)
revert = set(l.strip() for l in open(A.revert) if l.strip()) if A.revert else set()
by_nl = collections.defaultdict(list)
for u, t in TR.items():
    by_nl[(t['net'], t['layer'])].append(u)
changes = []         # dict(id, net, layer, old_uuids, new=[pts], w)
skipped = collections.Counter()
newtracks = {}       # uuid -> track dict for tracks this pass draws
def chain_id(net, layer, ch):
    a, b = ch['nodes'][0], ch['nodes'][-1]
    return f"{net}|{layer}|{a[0]:.3f},{a[1]:.3f}|{b[0]:.3f},{b[1]:.3f}"
for sweep in range(A.sweeps):
    nchg = 0
    keys = sorted(by_nl, key=lambda k: (len(by_nl[k]), k))
    for net, layer in keys:
        if A.only and not re.search(A.only, net): continue
        pol = policy(net, net in ZONED)
        if pol is None: skipped['protected'] += 1; continue
        live = [u for u in by_nl[(net, layer)] if u not in removed]
        tried = set(); again = True
        while again:
          again = False
          live = [u for u in by_nl[(net, layer)] if u not in removed]
          chains, pieces = build_chains(net, layer, live)
          for ch in chains:
            if len(ch['nodes']) < 2 or R3(ch['nodes'][0]) == R3(ch['nodes'][-1]): continue    # a loop: leave
            cid = chain_id(net, layer, ch)
            if cid in revert or cid in tried: continue
            tried.add(cid)
            if any(TR[u].get('locked') for u in ch['uuids']): skipped['locked'] += 1; continue      # hand copper stays as drawn; the net's other chains are cleaned
            if DBG: print(' consider', cid, len(ch['nodes']) - 1, 'pads', ch['pad0'] is not None, ch['padn'] is not None, 'keepw', ch['keepw'], file=sys.stderr)
            old = stats(ch['nodes']); ws = set(ch['w']); xo = badx(ch['nodes'], net, layer, min(ws))
            cw0 = TARGET.get(ncls(net), CLS.get(ncls(net), {}).get('track_width', 0.2))
            if old['off'] == 0 and old['n'] <= 2 and xo == 0 and len(ws) == 1 and (not pol['widths'] or min(ws) == cw0):
                skipped['clean'] += 1; continue
            cw = TARGET.get(ncls(net), CLS.get(ncls(net), {}).get('track_width', 0.2))
            if pol['widths'] and not A.no_widths and not (ch['keepw'] and len(ws) == 1):
                tries = [cw] + sorted({max(min(ws), MIN_W)} - {cw})
            else:
                if len(ws) > 1: continue          # mixed widths on a current-carrying or T-joined chain: leave
                tries = [min(ws)]
            best = None
            for w in tries:
                cand = []
                for fn in (astar, redraw):
                    p_ = fn(ch, net, layer, pol, w)
                    if p_ is not None and badx(p_, net, layer, w) <= xo: cand.append(p_)      # never a worse way out of a pad
                if DBG: print(' chain', net, layer, 'w', w, old, [stats(c) for c in cand], file=sys.stderr)
                if not cand: continue
                pl = min(cand, key=lambda c: (stats(c)['off'], badx(c, net, layer, w), stats(c)['short'] + stats(c)['n'] * 0.5, stats(c)['L']))
                st = stats(pl)
                better = (badx(pl, net, layer, w) < xo or st['off'] < old['off'] or st['n'] < old['n'] or (len(ws) > 1 or w != min(ws)))
                if st['L'] > 1.15 * old['L'] + 0.05: continue
                if exposure(pl, layer) > exposure(ch['nodes'], layer) + 0.02: continue      # no closer to switch copper
                if st['off'] > old['off'] or st['n'] > old['n'] + 1: continue
                if not better: continue
                best = (pl, w, st); break
            if best is None: continue
            pl, w, st = best
            if pl == ch['nodes'] and len(ws) == 1 and w == min(ws): continue
            # apply
            for u in ch['uuids']: removed.add(u)
            nu = []
            # a host track cut at a T-joint: its pieces outside this chain are drawn again as they were
            mine = set(ch['pid'])
            for j, (a, b, w0, u0) in enumerate(pieces):
                if u0 in set(ch['uuids']) and j not in mine:
                    u = str(_uuid.uuid4()); added[layer].append((LineString([a, b]), w0, net, kcls(net)))
                    TR[u] = dict(uuid=u, layer=layer, net=net, w=w0, a=a, b=b, locked=False, new=True); nu.append(u); newtracks[u] = TR[u]
            for a, b in zip(pl, pl[1:]):
                u = str(_uuid.uuid4()); g = LineString([a, b])
                added[layer].append((g, w, net, kcls(net)))
                TR[u] = dict(uuid=u, layer=layer, net=net, w=w, a=a, b=b, locked=False, new=True); nu.append(u)
                newtracks[u] = TR[u]
            by_nl[(net, layer)] = [x for x in by_nl[(net, layer)] if x not in set(ch['uuids'])] + nu
            changes.append(dict(id=cid, net=net, layer=layer, old=ch['uuids'], new=nu, w=w, before=old, after=st))
            nchg += 1
            again = True; break   # the net's chains changed: build them again
    print(f'sweep {sweep + 1}: {nchg} chains redrawn', file=sys.stderr)
    if nchg == 0: break

# ---------------------------------------------------------------- final merge of collinear pieces (all nets: the copper is unchanged)
def merge_collinear():
    nm = 0
    by = collections.defaultdict(list)
    for u, t in TR.items():
        if u in removed or t.get('locked'): continue
        by[(t['net'], t['layer'])].append(u)
    for key, us in by.items():
        ends = collections.defaultdict(list)
        for u in us:
            t = TR[u]; ends[R3(t['a'])].append(u); ends[R3(t['b'])].append(u)
        for p, lst in list(ends.items()):
            if len(lst) != 2: continue
            u1, u2 = lst
            if u1 == u2 or u1 in removed or u2 in removed: continue
            t1, t2 = TR[u1], TR[u2]
            if abs(t1['w'] - t2['w']) > 1e-6: continue
            a = t1['a'] if R3(t1['b']) == p else t1['b']; b = t2['a'] if R3(t2['b']) == p else t2['b']
            if R3(a) == p or R3(b) == p: continue
            cr = (p[0] - a[0]) * (b[1] - p[1]) - (p[1] - a[1]) * (b[0] - p[0])
            dot = (p[0] - a[0]) * (b[0] - p[0]) + (p[1] - a[1]) * (b[1] - p[1])
            if dot <= 0 or abs(cr) > 1e-7 * max(1.0, math.dist(a, p) * math.dist(p, b)) * 1e3: continue
            if abs(cr) / max(1e-9, math.dist(a, b)) > 1e-4: continue       # p within 0.1 um of the line a-b
            removed.add(u1); removed.add(u2)
            u = str(_uuid.uuid4()); TR[u] = dict(uuid=u, layer=t1['layer'], net=t1['net'], w=t1['w'], a=a, b=b, locked=False, new=True); newtracks[u] = TR[u]
            for q in (R3(a), R3(b)):
                ends[q] = [u if x in (u1, u2) else x for x in ends[q]]
            ends[p] = []
            nm += 1
    return nm
print(f'merged {merge_collinear()} collinear pairs', file=sys.stderr)
# a track the pass split (T-joint) or replaced may be in several chains' old lists; final set:
gone = removed - set(newtracks)
keep_new = {u: t for u, t in newtracks.items() if u not in removed}
# ---------------------------------------------------------------- write the board
txt = open(A.pcb, encoding='utf-8').read()
blocks = {}
for m in re.finditer(r'\n\t\(segment\n.*?\n\t\)', txt, re.S):
    u = re.search(r'\(uuid "([^"]+)"\)', m.group(0))
    if u and u.group(1) in gone: blocks[m.start()] = m.end()
parts = []; last = 0
for s in sorted(blocks):
    parts.append(txt[last:s]); last = blocks[s]
parts.append(txt[last:])
txt = ''.join(parts)
def fmt(v): return ('%.6f' % v).rstrip('0').rstrip('.')
new = []
for u, t in keep_new.items():
    if math.dist(t['a'], t['b']) < 1e-5: continue
    new.append(f'\n\t(segment\n\t\t(start {fmt(t["a"][0])} {fmt(t["a"][1])})\n\t\t(end {fmt(t["b"][0])} {fmt(t["b"][1])})\n\t\t(width {fmt(t["w"])})\n'
               f'\t\t(layer "{t["layer"]}")\n\t\t(net "{t["net"]}")\n\t\t(uuid "{u}")\n\t)')
k = txt.rfind('\n\t(segment')
k = txt.find('\n\t)', k) + 3 if k >= 0 else txt.rfind('\n)')
txt = txt[:k] + ''.join(new) + txt[k:]
open(A.out, 'w', encoding='utf-8').write(txt)
rep = dict(chains=len(changes), removed=len(gone), added=len(keep_new), skipped=dict(skipped), target_widths=TARGET,
           changes=[dict(id=c['id'], net=c['net'], layer=c['layer'], w=c['w'], before=c['before'], after=c['after'], new=c['new'], old=c['old'],
                         segs=[[TR[u]['a'], TR[u]['b']] for u in c['new']]) for c in changes])
if A.report: json.dump(rep, open(A.report, 'w'), indent=0)
print(f'tclean: {len(changes)} chains redrawn, {len(gone)} segments out, {len(keep_new)} in -> {A.out}')

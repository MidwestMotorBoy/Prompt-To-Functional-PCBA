"""hcheck.py <run dir> [copper.txt] [REF,REF to skip]
Clearance check of the hand tracks and vias in copper.txt (default <run>/copper.txt) against the pads, the planned
vias and tracks of <run>/cu.e.json and each other, before a copper rebuild: seconds instead of a 2 minute
`layout.sh place` that ends in DRC errors.

Rules: the board's own. The clearance between two nets is the larger of their net classes' clearances in
<run>/cu.kicad_pro (Monolith: 0.15 mm for every class), and the clearance rules of <run>/cu.kicad_dru that name a net
class (Monolith: 0.25 mm between HighCurrent tracks / vias and small-signal tracks / vias, pads excepted). These
are the numbers KiCad DRC and the router use. Pads count by their real outline (rounded corners, turned pads), so a
gap printed here is the gap DRC measures; a gap of 0.10 mm to a pad in router output that passes DRC does not exist
(an earlier version of this check measured to the pad's bounding box and printed such gaps).

The `drop`, `dropz`, `unvia` lines of the file are applied first, in file order, the way the copper build
(copper/ecopper.py) applies them: planner tracks of the net that touch a drop box go, `drop` also takes the net's
planner vias inside the box (`dropz` keeps them), `unvia` takes the planner via at its point, and a `zone` / `box`
takes the planner tracks of other nets it crosses on its layer. Copper those lines remove is not reported as a
conflict. The tracks and vias the file lays itself are never removed by them.
cu.e.json is the board of the LAST `layout.sh place`: hand copper you have since deleted from copper.txt is still
in it until the rebuild, and pours are not checked (KiCad fills them round everything)."""
import json, sys, math, os, re
from shapely.geometry import Polygon, LineString, Point, box as sbox

run = sys.argv[1]; cf = sys.argv[2] if len(sys.argv) > 2 and os.path.exists(sys.argv[2]) else run + '/copper.txt'
skip = set(sys.argv[-1].split(',')) if len(sys.argv) > 2 and not os.path.exists(sys.argv[-1]) else set()
d = json.load(open(f'{run}/cu.e.json'))
nets = {p['net'] for p in d['pads']}
nc = d['netclass']

# ---- the board's rules
CLS = {}; HC = []; SRC = []
for nm in ('cu', 'bare', 'base'):
    f = f'{run}/{nm}.kicad_pro'
    if os.path.exists(f):
        try:
            for c in json.load(open(f))['net_settings']['classes']: CLS[c['name']] = float(c.get('clearance', 0.15))
            SRC.append(os.path.basename(f)); break
        except Exception: pass
for nm in ('cu', 'bare', 'base'):
    f = f'{run}/{nm}.kicad_dru'
    if os.path.exists(f):
        # (rule "..." (constraint clearance (min Xmm)) (condition "... A.hasNetclass('C') ... !B.hasNetclass('D') ..."))
        for m in re.finditer(r'\(rule\s+"([^"]*)"\s*\(constraint\s+clearance\s+\(min\s+([0-9.]+)mm\)\)\s*\(condition\s+"([^"]*)"\)\)', open(f).read()):
            name, v, cond = m.group(1), float(m.group(2)), m.group(3)
            a = re.findall(r"(?<!!)A\.hasNetclass\('([^']+)'\)", cond); nb = set(re.findall(r"!B\.hasNetclass\('([^']+)'\)", cond))
            if a: HC.append(dict(name=name, v=v, a=set(a), notb=nb, pads="A.Type != 'Pad'" not in cond))
        SRC.append(os.path.basename(f)); break
if not CLS: CLS = {'Default': 0.15}
if not SRC: HC = [dict(name='HighCurrent copper to small signals', v=0.25, a={'HighCurrent'}, notb={'HighCurrent', 'Power', 'GND', 'GateDrive', 'Kelvin'}, pads=False)]
def cls(n): return nc.get(n, 'Default')
# a board with more than one clearance: KiCad's own order of rules and classes (tools/copper/clearance.py)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'copper'))
import clearance
_b = next((f'{run}/{nm}' for nm in ('cu', 'bare', 'base') if os.path.exists(f'{run}/{nm}.kicad_pro')), None)
PC = clearance.of_board(_b, nc, nc); PC = PC if PC and PC.multi else None
def need(n1, n2, pad=False):
    if PC: return PC.clr(n1, n2, False, pad)
    c1, c2 = cls(n1), cls(n2); v = max(CLS.get(c1, CLS.get('Default', 0.15)), CLS.get(c2, CLS.get('Default', 0.15)))
    for r in HC:
        if pad and not r['pads']: continue
        for x, y in ((c1, c2), (c2, c1)):
            if x in r['a'] and y not in r['notb']: v = max(v, r['v'])
    return v
base = sorted(set(CLS.values()))
if PC: print(PC.text())
else: print('rules (%s): %s mm between nets (net class clearance)%s; pads by their real outline' % (
    ', '.join(SRC) or 'defaults: no .kicad_pro / .kicad_dru in the run', '/'.join('%g' % v for v in base),
    ''.join('; %g mm "%s"%s' % (r['v'], r['name'], '' if r['pads'] else ' (not to pads)') for r in HC)))

def full(n):
    if '@' in n:
        a, b = n.split('@'); return os.environ.get('NET_AT_FMT', '%s/%s') % (b, a)
    if n in nets: return n
    c = [x for x in nets if x.endswith('/' + n)]
    return c[0] if c else n
def segd(p, a, b):
    ax, ay = a; bx, by = b; px, py = p; dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)
def segseg(a, b, c, e):
    def ccw(p, q, r): return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if ccw(a, b, c) * ccw(a, b, e) < 0 and ccw(c, e, a) * ccw(c, e, b) < 0: return 0
    return min(segd(a, c, e), segd(b, c, e), segd(c, a, b), segd(e, a, b))

# ---- the file, in order: hand items into H, removals applied to the planned copper
PT = list(d['tracks']); PV = list(d['vias']); H = []; sh = (0.0, 0.0); gone_t = gone_v = 0
spaced = sorted([x for x in nets if ' ' in x], key=len, reverse=True)
def pt(q):
    v = [float(x) for x in q.split(',')]
    return [x + sh[i % 2] for i, x in enumerate(v)]
def cut_tracks(test):
    """remove the planned tracks that test(net, layer, a, b, w) names"""
    global PT, gone_t
    n0 = len(PT); PT = [t for t in PT if not test(t['net'], t['layer'], t['a'], t['b'], t['w'])]; gone_t += n0 - len(PT)
def cut_vias(test):
    global PV, gone_v
    n0 = len(PV); PV = [v for v in PV if not test(v['net'], v['x'], v['y'])]; gone_v += n0 - len(PV)
for ln, l in enumerate(open(cf), 1):
    l = l.split('#')[0]
    for x in spaced:
        for q in ('"%s"' % x, "'%s'" % x, x):
            if q in l: l = l.replace(q, x.replace(' ', '\x00'))
    l = [w.replace('\x00', ' ').strip('"\'') for w in l.split()]
    if not l: continue
    k = l[0]
    if k == 'shift': sh = (float(l[1]), float(l[2]))
    elif k == 'via':
        for q in l[2:]:
            x, y = pt(q); H.append(('via', full(l[1]), None, 0.45, [(x, y)], ln))
    elif k == 'track':
        pts = [tuple(pt(q)) for q in l[4:]]
        for a, b in zip(pts, pts[1:]): H.append(('trk', full(l[1]), l[2], float(l[3]), [a, b], ln))
    elif k in ('drop', 'dropz'):
        n = full(l[1]); L = l[2]; b = sbox(*pt(l[3]))
        cut_tracks(lambda tn, tl, ta, tb, tw: tn == n and (L == '*' or tl == L) and LineString([ta, tb]).intersects(b))
        if k == 'drop': cut_vias(lambda vn, x, y: vn == n and b.contains(Point(x, y)))
    elif k == 'unvia':
        n = full(l[1])
        for q in l[2:]:
            x, y = pt(q); cut_vias(lambda vn, vx, vy: vn == n and abs(vx - x) < 0.06 and abs(vy - y) < 0.06)
    elif k in ('zone', 'box'):
        n = full(l[1]); L = l[2]
        ring = [pt(q) for q in l[4:]] if k == 'zone' else (lambda b: [[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]]])(pt(l[4]))
        poly = Polygon(ring)
        cut_tracks(lambda tn, tl, ta, tb, tw: tn != n and tl == L and LineString([ta, tb]).buffer(tw / 2 + 0.2).intersects(poly))

# ---- pads by their real outline, per layer
PADS = []
for p in d['pads']:
    if p['ref'] in skip: continue
    for L, shp in p['shapes'].items():
        g = None
        for s in shp:
            q = Polygon(s['ring'], s.get('holes', [])).buffer(0); g = q if g is None else g.union(q)
        if g is not None and not g.is_empty: PADS.append((p, L, g, g.bounds))
bad = 0
for k, net, lay, w, pts, ln in H:
    r = w / 2; geo = LineString(pts) if k == 'trk' else Point(pts[0])
    m = max(1, PC.max + r) if PC else 1; x0 = min(q[0] for q in pts) - m; x1 = max(q[0] for q in pts) + m; y0 = min(q[1] for q in pts) - m; y1 = max(q[1] for q in pts) + m
    seen = {}
    for p, L, g, bx in PADS:
        if p['net'] == net or (k == 'trk' and L != lay): continue
        if bx[2] < x0 or bx[0] > x1 or bx[3] < y0 or bx[1] > y1: continue
        dd = g.distance(geo) - r
        if dd < need(net, p['net'], pad=True) - 1e-3:
            key = (p['ref'], p['num'])
            if key not in seen or dd < seen[key][0]: seen[key] = (dd, p)
    for dd, p in seen.values():
        print(f'L{ln} {k} {net} {pts} vs pad {p["ref"]}.{p["num"]} {p["net"]} gap {dd:.3f}'); bad += 1
    for v in PV:
        if v['net'] == net: continue
        dd = segd((v['x'], v['y']), pts[0], pts[-1]) - r - v['size'] / 2
        if dd < need(net, v['net']) - 1e-3: print(f'L{ln} {k} {net} {pts} vs planned via {v["net"]} ({v["x"]},{v["y"]}) gap {dd:.3f}'); bad += 1
    for t in PT:
        if t['net'] == net or (k == 'trk' and t['layer'] != lay): continue
        dd = segseg(pts[0], pts[-1], t['a'], t['b']) - r - t['w'] / 2
        if dd < need(net, t['net']) - 1e-3: print(f'L{ln} {k} {net} {pts} vs planned trk {t["net"]} {t["layer"]} {t["a"]}{t["b"]} gap {dd:.3f}'); bad += 1
for i, (k, net, lay, w, pts, ln) in enumerate(H):
    for k2, net2, lay2, w2, pts2, ln2 in H[i + 1:]:
        if net == net2: continue
        if k == 'trk' and k2 == 'trk' and lay != lay2: continue
        dd = segseg(pts[0], pts[-1], pts2[0], pts2[-1]) - w / 2 - w2 / 2
        if dd < need(net, net2) - 1e-3: print(f'L{ln} {k} {net} vs L{ln2} {k2} {net2} gap {dd:.3f}'); bad += 1
if gone_t or gone_v: print('drop / dropz / unvia / zone lines take %d tracks and %d vias of the last build (planner copper, or the net\'s own hand copper): not counted' % (gone_t, gone_v))
print('hand items', len(H), 'problems', bad)

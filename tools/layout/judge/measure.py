"""measure.py: the numbers of a placement that go into a judge's facts.md (used by packet.py; no command of its own).
A run dir needs base.e.json, placement.json (layout.sh moves). The board comes from env.sh: BOARD_CONSTRAINTS, BOARD_NETLIST,
BOARD_BUDGETS, PLACE_RULES. Every length is mm: shortest trees over pad centres (what the router can at best achieve), so
they do not see obstacles. Classes come from the constraints and net classes; no board or part name is written here."""
import sys, os, json, math, re, collections, itertools
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'place'))
import plib
CLASSES = ['gate', 'switch', 'sense', 'feedback', 'analog', 'pair', 'data', 'supply']
d2 = lambda p, q: math.dist((p['x'], p['y']), (q['x'], q['y']))
def load(p):
    try: return json.load(open(p))
    except Exception: return None
def mst(P, key=d2):
    if len(P) < 2: return 0.0, []
    out = set(range(1, len(P))); best = {j: (key(P[0], P[j]), 0) for j in out}; e = []
    while out:
        j = min(out, key=lambda k: best[k][0]); e.append((best[j][0], best[j][1], j)); out.remove(j)
        for k in out:
            d = key(P[j], P[k])
            if d < best[k][0]: best[k] = (d, j)
    return sum(x[0] for x in e), e
def cross(a, b, c, d):
    o = lambda p, q, r: (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    return o(a, b, c)*o(a, b, d) < -1e-9 and o(c, d, a)*o(c, d, b) < -1e-9

class Run:
    def __init__(s, d):
        s.dir = d.rstrip('/'); E = os.environ.get
        s.con = load(E('BOARD_CONSTRAINTS')) or {}; s.bud = load(E('BOARD_BUDGETS')) or {}; s.rules = load(E('PLACE_RULES')) or {}
        s.base = load(s.dir + '/base.e.json')
        s.B = plib.Board(s.base, rules=s.rules, constraints=E('BOARD_CONSTRAINTS'), netlist=E('BOARD_NETLIST'))
        s.B.set(load(s.dir + '/placement.json') or {})
        s.nets = s.B.nets(); s.nc = {plib.norm_net(n): c for n, c in s.base.get('netclass', {}).items()}
        s.plane = set(s.rules.get('plane_nets', ['GND']))
        s.cls = s.classify()
    def pads(s, pin):
        ref = pin.split('.')[0]
        if ref not in s.B.fp: return []
        num = set(s.B.pin_pads(pin)); return [p for p in s.B.pads(ref) if p['num'] in num]
    def classify(s):
        con = s.con; C = {}; N = con.get('nets', {})
        pinnet = lambda pin: {p['net'] for p in s.pads(pin) if p['net']}
        gate = {n for n, c in s.nc.items() if 'GateDrive' in c}
        for pin in con.get('pin_pads', {}):
            if re.match(r'Q\d+\.G$', pin): gate |= pinnet(pin)
        fb = set()
        for u, d in con.get('draw', {}).items():
            if d.get('fb'): fb |= pinnet(f"{u}.{d['fb']}")
        sense = {v[k] for v in con.get('kelvin', {}).values() if str(v.get('resistor', ''))[:1] == 'R' for k in ('pos', 'neg')}
        pair = set()
        for r in s.bud.get('rules', []):
            if r['kind'] == 'diff_pair': pair |= set(r['nets'])
        for n, P in s.nets.items():
            if any(p['ref'][0] == 'Y' for p in P): pair.add(n)
            if re.search(r'USB', str(s.nc.get(n, ''))): pair.add(n)
        for n in s.nets:
            k = N.get(n, {}); a = k.get('current_a') or 0
            if n in s.plane: c = 'ground'
            elif any(p['ref'][0] == 'Y' for p in s.nets[n]) and not a: c = 'pair'      # crystal nets with the clocks
            elif n in gate: c = 'gate'
            elif k.get('kind') == 'switching' and a >= 0.5: c = 'switch'
            elif n in sense: c = 'sense'
            elif n in fb: c = 'feedback'
            elif k.get('kind') == 'sensitive' : c = 'analog'
            elif n in pair or k.get('kind') == 'switching': c = 'pair'
            elif k.get('kind') == 'power' or a: c = 'supply'
            else: c = 'data'
            C[n] = c
        return C

def measure(s):
    B, con = s.B, s.con; m = {}; N = con.get('nets', {})
    # ---- length per class
    cl = {c: dict(sum=0.0, worst=0.0, worst_net=None, nets=0) for c in CLASSES}; E = []
    for n, P in s.nets.items():
        c = s.cls[n]
        if c == 'ground' or len(P) < 2: continue
        t, e = mst(P); k = cl[c]; k['sum'] += t; k['nets'] += 1
        if t > k['worst']: k['worst'] = t; k['worst_net'] = n
        if c != 'supply' and c != 'switch': E += [((P[i]['x'], P[i]['y']), (P[j]['x'], P[j]['y']), n) for w, i, j in e if w > 0.5]
    for k in cl.values(): k['sum'] = round(k['sum'], 1); k['worst'] = round(k['worst'], 1)
    m['len'] = cl
    m['crossings'] = sum(1 for p, q in itertools.combinations(E, 2) if p[2] != q[2] and cross(p[0], p[1], q[0], q[1]))
    # ---- power path: tree over the parts that carry the net's DC current (capacitors, chips with a small share left out)
    pw = []
    for n, P in s.nets.items():
        a = N.get(n, {}).get('current_a') or 0
        if a < 0.05 or n in s.plane: continue
        Q = [p for p in P if p['ref'][0] in 'QJLDF' or (p['ref'][0] == 'R' and p['ref'] in {q.split('.')[0] for h in con.get('hot_loops', {}).values() for q in h['switch_pins']})
             or (p['ref'][0] == 'U' and a < 1)]
        by = collections.defaultdict(list)
        for p in Q: by[p['ref']].append(p)
        rs = list(by.values())
        if len(rs) < 2: continue
        t, e = mst(rs, key=lambda A, C: min(d2(p, q) for p in A for q in C)); pw.append((round(a*t, 1), round(t, 1), n, a))
    pw.sort(reverse=True)
    m['power_mm'] = round(sum(x[1] for x in pw), 1); m['power_A_mm'] = round(sum(x[0] for x in pw), 1); m['power_nets'] = [dict(net=x[2], amps=x[3], mm=x[1]) for x in pw]
    # ---- hot loops: hops between parts, round the loop through the nearest listed capacitor; area enclosed
    H = {}
    for h, v in con.get('hot_loops', {}).items():
        best = None
        for c in v['caps']:
            if c not in B.fp: continue
            cp = [p for p in B.pads(c) if p['net'] == v['supply']]; cg = [p for p in B.pads(c) if p['net'] == v['ret']]
            if not cp or not cg: continue
            pts = [cp[0]]; hops = 0; prev = cp[0]; pr = c; ok = True
            for pin in v['switch_pins'] + [None]:
                ps = s.pads(pin) if pin else cg
                if not ps: ok = False; break
                p = min(ps, key=lambda q: d2(prev, q)); r = pin.split('.')[0] if pin else c
                if r != pr: hops += d2(prev, p)
                pts.append(p); prev, pr = p, r
            if not ok: continue
            ar = abs(sum(a['x']*b['y']-b['x']*a['y'] for a, b in zip(pts, pts[1:]+pts[:1])))/2
            per = sum(d2(a, b) for a, b in zip(pts, pts[1:]+pts[:1]))
            if best is None or hops < best['gap_mm']: best = dict(gap_mm=round(hops, 1), round_mm=round(per, 1), area_mm2=round(ar, 1), cap=c)
        if best: H[h] = best
    m['hot_loop'] = H
    # ---- parts that serve a pin
    dec, srv = [], []
    for part, pin in con.get('serves', {}).items():
        if part not in B.fp: continue
        T = s.pads(pin); best = min((d2(a, t) for a in B.pads(part) for t in T if a['net'] == t['net'] and a['net']), default=None)
        if best is None:   # a part on the far side of a series part: courtyard to pin
            best = min((d2(a, t) for a in B.pads(part) for t in T), default=None)
        if best is not None: (dec if part[0] == 'C' else srv).append((round(best, 1), part, pin))
    for k, v in (('decap', dec), ('serve', srv)):
        v.sort(reverse=True); x = [q[0] for q in v]
        m[k] = dict(mean=round(sum(x)/max(1, len(x)), 2), top=[f'{p}>{t} {q}' for q, p, t in v[:5]])
    # ---- quiet pads against the noisy copper: switch-node pads and power inductors
    noisy = [p for n, P in s.nets.items() if s.cls[n] == 'switch' for p in P if p['ref'][0] in 'QLD']
    if noisy:
        q = []
        for n, P in s.nets.items():
            if s.cls[n] not in ('feedback', 'analog', 'sense'): continue
            for p in P:
                if p['ref'] in {x['ref'] for x in noisy}: continue
                if p['ref'][0] == 'R' and s.cls[n] == 'sense' and any(q['net'] in s.plane or (N.get(q['net'], {}).get('current_a') or 0) >= .5 for q in B.pads(p['ref'])): continue   # the tap itself
                w = min(noisy, key=lambda z: d2(p, z)); q.append((round(d2(p, w), 1), f"{p['ref']}({n})~{w['ref']}"))
        q.sort(); m['quiet'] = [f'{b} {a}' for a, b in q[:3]]
    return m

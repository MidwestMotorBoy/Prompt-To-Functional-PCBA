"""Geometric exposure of analog and I2C copper to switch-node copper (complements coup.py's field solve).
Victims: tracks of nets in victims.py categories Current sense, Charger analog, Regulator feedback, Gauge analog, I2C / SMBus.
Aggressors: switch-node groups of coup.py (SW1/SW2 legs with BTST/HIDRV/HG, 5 V and 3V3 buck SW/BST): tracks, pads, zone fills.
For every victim track, 0.1 mm samples:
  same_mm    victim length within 0.5 mm (edge to edge) of aggressor copper on the same layer (parallel run / proximity)
  cross_mm   victim length directly over/under aggressor copper on the adjacent copper layer (overlap across layers)
  any_mm     victim length within 1.0 mm on the same layer, or overlapping on any other layer (wider net)
PCB=<board> TAG=<tag> PYTHONPATH=<compare dir> python3 expo.py -> ./expo_<tag>.json  (unchanged from tools/grade/expo.py)"""
import os, json, math, collections
from shapely.geometry import LineString, Polygon, Point, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
import board as B
from victims import category
TAG = os.environ['TAG']
P1, P2 = '/USB Port 1/', '/USB Port 2/'
AGG = set()
for p in (P1, P2):
    AGG |= {p+n for n in ('SW1', 'BTST1', 'HIDRV1', 'HG1', 'SW2', 'BTST2', 'HIDRV2', 'HG2', 'SW_5V', 'BST_5V')}
AGG.add('/3V3 Rail/SW_3V3')
VCAT = {'Current sense', 'Charger analog', 'Regulator feedback', 'Gauge analog', 'I2C / SMBus'}
ORDER = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu']
geo = collections.defaultdict(list)
for s in B.SEG:
    if s['net'] in AGG: geo[s['layer']].append(LineString([(s['x1'], s['y1']), (s['x2'], s['y2'])]).buffer(s['w']/2))
for z in B.ZON:
    if z['net'] in AGG:
        for L, pts in z['fills']:
            if len(pts) > 2: geo[L].append(Polygon(pts).buffer(0))
for fp in B.FP:
    for p in fp['pads']:
        if p['net'] in AGG:
            w, h = p['w'], p['h']; a = math.radians(-p['rot'])
            c, s_ = math.cos(a), math.sin(a)
            pts = [(p['x']+dx*c-dy*s_, p['y']+dx*s_+dy*c) for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2))]
            lays = p['layers']
            for L in ORDER:
                if L in lays or '*.Cu' in lays:
                    geo[L].append(Polygon(pts))
for v in B.VIA:
    if v['net'] in AGG:
        for L in ORDER: geo[L].append(Point(v['x'], v['y']).buffer(v['size']/2))
U = {L: unary_union(g) for L, g in geo.items() if g}
res = dict(same_mm=0.0, cross_mm=0.0, any_mm=0.0, victim_mm=0.0, by_net={})
for s in B.SEG:
    cat = category(s['net'])
    if cat not in VCAT: continue
    L = s['layer']; i = ORDER.index(L); adj = [ORDER[j] for j in (i-1, i+1) if 0 <= j < len(ORDER)]
    n = max(1, int(B.seglen(s)/0.1)); step = B.seglen(s)/n
    same = cross = anyx = 0.0
    for k in range(n):
        t = (k+0.5)/n; pt = Point(s['x1']+(s['x2']-s['x1'])*t, s['y1']+(s['y2']-s['y1'])*t)
        dsame = U[L].distance(pt) - s['w']/2 if L in U else 99
        if dsame < 0.5: same += step
        if any(A in U and U[A].distance(pt) < s['w']/2 for A in adj): cross += step
        if dsame < 1.0 or any(A in U and U[A].distance(pt) < s['w']/2 for A in ORDER if A != L): anyx += step
    res['victim_mm'] += B.seglen(s); res['same_mm'] += same; res['cross_mm'] += cross; res['any_mm'] += anyx
    if same or cross:
        d = res['by_net'].setdefault(s['net'], dict(cat=cat, same_mm=0.0, cross_mm=0.0)); d['same_mm'] += same; d['cross_mm'] += cross
for k in ('same_mm', 'cross_mm', 'any_mm', 'victim_mm'): res[k] = round(res[k], 2)
for d in res['by_net'].values(): d['same_mm'] = round(d['same_mm'], 2); d['cross_mm'] = round(d['cross_mm'], 2)
json.dump(res, open(f'expo_{TAG}.json', 'w'), indent=1)
print(TAG, {k: res[k] for k in ('same_mm', 'cross_mm', 'any_mm', 'victim_mm')})
for n, d in sorted(res['by_net'].items(), key=lambda kv: -(kv[1]['same_mm']+kv[1]['cross_mm']))[:15]: print('  ', n, d)

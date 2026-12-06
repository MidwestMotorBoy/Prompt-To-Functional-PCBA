"""leftover.py <board.kicad_pcb> <dump.json> [template.kicad_pro]: what off-45 signal pieces are left and where (class, at a pad or not, length)"""
import sys, json, math, re, collections, fnmatch
from shapely.geometry import Polygon, Point
pcb, dump = sys.argv[1:3]
pro = json.load(open(sys.argv[3] if len(sys.argv) > 3 else re.sub(r'\.kicad_pcb$', '.kicad_pro', pcb)))
pats = pro['net_settings']['netclass_patterns']
def nc(n):
    for p in pats:
        if fnmatch.fnmatchcase(n, p['pattern']): return p['netclass']
    return 'Default'
d = json.load(open(dump))
za = collections.Counter(); padg = collections.defaultdict(list); vias = collections.defaultdict(list)
for z in d['zones']:
    for l, ps in z['fills'].items():
        for p in ps: za[z['net']] += Polygon(p['ring']).area
for p in d['pads']:
    for l, ss in p['shapes'].items():
        for s in ss: padg[(p['net'], l)].append(Polygon(s['ring']))
for v in d['vias']: vias[v['net']].append((v['x'], v['y']))
SEG = re.compile(r'\(segment\n\t\t\(start ([-\d.]+) ([-\d.]+)\)\n\t\t\(end ([-\d.]+) ([-\d.]+)\)\n\t\t\(width ([\d.]+)\)\n\t\t\(layer "([^"]+)"\)\n\t\t\(net "([^"]+)"\)')
c = collections.Counter(); ex = collections.defaultdict(list)
for m in SEG.finditer(open(pcb).read()):
    x1, y1, x2, y2, w = map(float, m.groups()[:5]); L = m.group(6); net = m.group(7)
    if za[net] > 3: continue
    l = math.hypot(x2 - x1, y2 - y1)
    if l < 0.3: continue
    a = math.degrees(math.atan2(y2 - y1, x2 - x1)) % 45
    if min(a, 45 - a) <= 1: continue
    atpad = any(g.distance(Point(x, y)) < 0.01 for g in padg[(net, L)] for x, y in ((x1, y1), (x2, y2)))
    atvia = any(math.hypot(vx - x, vy - y) < 0.05 for vx, vy in vias[net] for x, y in ((x1, y1), (x2, y2)))
    k = (nc(net), 'pad' if atpad else ('via' if atvia else 'free'))
    c[k] += 1; ex[k].append((net, L, (x1, y1), (x2, y2), round(l, 2)))
for k, v in c.most_common(): print(k, v, ex[k][:3])

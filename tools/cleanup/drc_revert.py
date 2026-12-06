"""drc_revert.py <drc_before.json> <drc_after.json> <report.json> <revert.txt>
Finds the redrawn chains that KiCad flags after cleanup: new tracks named in an error (or in a dangling / connection
warning the input did not have), and the chains of a net that has an unconnected item it did not have before.
Appends their chain ids to revert.txt and prints how many it added."""
import sys, json, collections
b, a, rep = (json.load(open(f)) for f in sys.argv[1:4])
newu = {}
for c in rep['changes']:
    for u in c['new']: newu[u] = c['id']
def sig(v): return (v['type'], tuple(sorted(it['description'] for it in v['items'])))
before = collections.Counter(sig(v) for v in b['violations'])
bad = set()
WARN = ('track_dangling', 'via_dangling')    # connection_width (pour necks) moves with every refill: gated by count, not by item
for v in a['violations']:
    if not (v['severity'] == 'error' or v['type'] in WARN): continue
    s = sig(v)
    if before[s] > 0: before[s] -= 1; continue
    for it in v['items']:
        if it.get('uuid') in newu: bad.add(newu[it['uuid']]); continue
        d = it['description']
        if 'Track [' in d:                       # a track the final merge made: find the chains drawn there
            net = d[d.index('[') + 1:d.index(']')]; x, y = it['pos']['x'], it['pos']['y']
            for c in rep['changes']:
                if c['net'] == net and any(min(abs(x - a[0]) + abs(y - a[1]), abs(x - b_[0]) + abs(y - b_[1]),
                                                abs(x - (a[0] + b_[0]) / 2) + abs(y - (a[1] + b_[1]) / 2)) < 0.6 for a, b_ in c.get('segs', [])):
                    bad.add(c['id'])
unc_before = collections.Counter(sig(v) for v in b.get('unconnected_items', []))
nets = set()
for v in a.get('unconnected_items', []):
    s = sig(v)
    if unc_before[s] > 0: unc_before[s] -= 1; continue
    for it in v['items']:
        if it.get('uuid') in newu: bad.add(newu[it['uuid']])
        d = it['description']
        if '[' in d: nets.add(d[d.index('[') + 1:d.index(']')])
for c in rep['changes']:
    if c['net'] in nets: bad.add(c['id'])
old = set(open(sys.argv[4]).read().split('\n')) - {''}
add = bad - old
with open(sys.argv[4], 'a') as f:
    for x in sorted(add): f.write(x + '\n')
print(len(add))

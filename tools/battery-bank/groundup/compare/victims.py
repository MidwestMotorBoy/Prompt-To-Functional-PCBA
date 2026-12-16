"""Victim categories for the coupling study (from the board pack) and an estimate of each victim node's own capacitance."""
import re, collections
from board import FP, SEG, REF
def last(n): return n.split('/')[-1]
import boardpack       # tools/copper (board.py puts it on the path)
# victim categories: the board pack's COUP_VICTIMS file, else derived from the constraints (boardpack.victim_rules)
_V = boardpack.victim_rules(FP)
SCORED = _V['scored']
def category(net): return _V['category'](net)
def capval(v):
    m = re.match(r'^\s*([\d.]+)\s*([pnuµ])', v or '')
    return float(m.group(1)) * {'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'µ': 1e-6}[m.group(2)] if m else 0.0
def node_caps():
    """per net: sum of capacitor values on it, IC/connector pin count, track length (mm)"""
    c = collections.defaultdict(float); pins = collections.defaultdict(int); ln = collections.defaultdict(float)
    for fp in FP:
        r = fp['ref'] or ''
        for p in fp['pads']:
            if not p['net']: continue
            if r.startswith('C') and r[1:2].isdigit(): c[p['net']] += capval(fp['val'])
            elif r[:1] in 'UQJ': pins[p['net']] += 1
    for s in SEG:
        if s['net']: ln[s['net']] += ((s['x2']-s['x1'])**2 + (s['y2']-s['y1'])**2) ** 0.5
    return c, pins, ln
def label(net): return _V['label'](net)

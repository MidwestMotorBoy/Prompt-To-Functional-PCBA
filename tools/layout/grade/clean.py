"""Cleanliness of ALL routed copper (signal and power tracks), as Logan judges it by eye:
  stairs    staircase runs (stairs.py) on tracks of nets without a pour: count, mm, runs per m of that track
  offangle  segments >= 0.3 mm not at a multiple of 45 deg (1 deg tolerance): count and mm
  short     segments < 0.2 mm that are not at a pad (grid-router staircase steps)
  wsteps    places on one layer where a net's track changes width further than 1.6 mm from any of its pads
            (a neck at a pin escape is fine; a step out in the run reads as random)
  widths_per_class  for signal nets: how many distinct widths each net uses (1 is ideal)
  zigzag    consecutive bends closer than 0.5 mm along a track chain (wiggles / jogs)
  exits     bad pad exits (route/padexit.py): tracks that leave a pad over its corner, over the long side of a pin, or
            slanted; share of all exits judged, a slant counting half; nets with a pour are not judged
  detour    signal length over shortest pad tree (from tidy.py style MST), share of nets over 1.5x
PCB=<board> TAG=<tag> PRO=<template .kicad_pro> PYTHONPATH=<compare dir> python3 clean.py  -> ./clean_<tag>.json
(ported from tools/grade/clean.py; only the template path changed: $PRO, default tools/score/template/board.kicad_pro)"""
import os, math, json, collections
import board as B
TAG = os.environ['TAG']
pads = collections.defaultdict(list)
for fp in B.FP:
    for p in fp['pads']:
        if p['net']: pads[p['net']].append((p['x'], p['y']))
def area(pts): return abs(sum(pts[i][0]*pts[(i+1) % len(pts)][1]-pts[(i+1) % len(pts)][0]*pts[i][1] for i in range(len(pts))))/2
za = collections.Counter()
for z in B.ZON:
    if z['net']: za[z['net']] += sum(area(p) for _, p in z['fills'])
zoned = {n for n, a in za.items() if a > 3.0}
segs = collections.defaultdict(list)
for s in B.SEG: segs[s['net']].append(s)
def near_pad(net, x, y, r):
    return any(math.hypot(px-x, py-y) <= r for px, py in pads[net])
def ang(s): return math.atan2(s['y2']-s['y1'], s['x2']-s['x1'])
out = dict(offangle_n=0, offangle_mm=0.0, offangle_power_n=0, offangle_signal_n=0, short_n=0, wsteps_mid=0, wsteps_mid_power=0,
           zigzag=0, seg_n=len(B.SEG), track_mm=0.0, signal_nets=0, signal_multiwidth_nets=0, widths_used=0)
widths_all = collections.Counter(); worst = collections.Counter()
for net, ss in segs.items():
    pw = net in zoned
    for s in ss:
        L = B.seglen(s); out['track_mm'] += L; widths_all[s['w']] += L
        if L >= 0.3:
            a = math.degrees(ang(s)) % 45
            if min(a, 45-a) > 1.0:
                out['offangle_n'] += 1; out['offangle_mm'] += L; worst[net] += 1
                out['offangle_power_n' if pw else 'offangle_signal_n'] += 1
        if L < 0.2 and not (near_pad(net, s['x1'], s['y1'], 0.6) or near_pad(net, s['x2'], s['y2'], 0.6)): out['short_n'] += 1
    ends = collections.defaultdict(list)
    for s in ss:
        ends[(s['layer'], round(s['x1'], 3), round(s['y1'], 3))].append(s); ends[(s['layer'], round(s['x2'], 3), round(s['y2'], 3))].append(s)
    for (l, x, y), lst in ends.items():
        if len({s['w'] for s in lst}) > 1 and not near_pad(net, x, y, 1.6):
            out['wsteps_mid'] += 1
            if pw: out['wsteps_mid_power'] += 1
    # zigzag: a vertex with a bend whose neighbouring segment (also bent at its other end) is shorter than 0.5 mm
    bentv = set()
    for k, lst in ends.items():
        if len(lst) == 2:
            a1 = ang(lst[0]); a2 = ang(lst[1]); d = abs((a1-a2+math.pi) % (2*math.pi)-math.pi); d = min(d, math.pi-d)
            if d > 0.05: bentv.add(k)
    for s in ss:
        k1 = (s['layer'], round(s['x1'], 3), round(s['y1'], 3)); k2 = (s['layer'], round(s['x2'], 3), round(s['y2'], 3))
        if k1 in bentv and k2 in bentv and B.seglen(s) < 0.5: out['zigzag'] += 1
    if not pw and len(pads[net]) >= 2:
        out['signal_nets'] += 1; nw = len({s['w'] for s in ss}); out['widths_used'] += nw
        if nw > 1: out['signal_multiwidth_nets'] += 1
# staircases (stairs.py): runs of >= 3 short segments flipping between two headings, on tracks of nets without a pour
import stairs
st = stairs.measure({n: ss for n, ss in segs.items() if n not in zoned})
sig_mm = sum(B.seglen(s) for n, ss in segs.items() if n not in zoned for s in ss)
out.update(stair_runs=st['stair_runs'], stair_mm=st['stair_mm'], stair_segs=st['stair_segs'], signal_track_mm=round(sig_mm, 1),
           stair_runs_per_m=round(st['stair_runs'] / max(sig_mm / 1000, 1e-6), 1), worst_stair_nets=st['worst_stair_nets'])
import sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'route'))
import padexit
nx, bx = padexit.exits([dict(p, ref=fp['ref']) for fp in B.FP for p in fp['pads']], B.SEG, B.VIA, zoned)
kx = collections.Counter(b['kind'] for b in bx)
out.update(exits_n=nx, exits_corner=kx['corner'], exits_side=kx['side'], exits_slant=kx['slant'],
           exits_bad_share=round((kx['corner'] + kx['side'] + 0.5 * kx['slant']) / max(nx, 1), 4), worst_exit_parts=collections.Counter(b['ref'] for b in bx).most_common(8))
json.dump(bx, open(f'exits_{TAG}.json', 'w'), indent=0)
out['distinct_widths'] = len(widths_all)
out['width_mm'] = {str(w): round(v, 1) for w, v in sorted(widths_all.items())}
out['worst_offangle_nets'] = worst.most_common(8)
out['offangle_mm'] = round(out['offangle_mm'], 1); out['track_mm'] = round(out['track_mm'], 1)
json.dump(out, open(f'clean_{TAG}.json', 'w'), indent=1)
print(TAG, json.dumps({k: v for k, v in out.items() if k != 'width_mm'}))
# --- per netclass width consistency, fab figures
import fnmatch
pro = json.load(open(os.environ.get('PRO') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'score', 'template', 'board.kicad_pro')))
pats = pro['net_settings']['netclass_patterns']
def ncls(n):
    for p in pats:
        if fnmatch.fnmatchcase(n, p['pattern']): return p['netclass']
    return 'Default'
cls = collections.defaultdict(collections.Counter)
for s in B.SEG: cls[ncls(s['net'])][s['w']] += B.seglen(s)
cw = {}
for c, cnt in cls.items():
    tot = sum(cnt.values()); top = cnt.most_common(1)[0]
    cw[c] = dict(mm=round(tot, 1), widths=len(cnt), main_w=top[0], main_share=round(top[1] / tot, 3))
out['class_widths'] = cw
# length-weighted share of all track on its class's main width (1.0 = every class drawn at one width)
out['class_main_share'] = round(sum(v['mm'] * v['main_share'] for v in cw.values()) / max(1, sum(v['mm'] for v in cw.values())), 3)
vd = collections.Counter(round(v['drill'], 3) for v in B.VIA)
out['vias'] = len(B.VIA); out['via_drills'] = dict(vd); out['min_track'] = min(s['w'] for s in B.SEG)
vip = 0
for v in B.VIA:
    for fp in B.FP:
        if abs(fp['x'] - v['x']) > 8 or abs(fp['y'] - v['y']) > 8: continue
        for p in fp['pads']:
            if p['type'] == 'smd' and abs(p['x'] - v['x']) < p['w'] / 2 and abs(p['y'] - v['y']) < p['h'] / 2: vip += 1; break
out['via_in_smd_pad_approx'] = vip
json.dump(out, open(f'clean_{TAG}.json', 'w'), indent=1)
print('classes', {c: (v['widths'], v['main_w'], v['main_share']) for c, v in cw.items()}, 'share', out['class_main_share'], 'vias', out['vias'], dict(vd), 'vip', vip)

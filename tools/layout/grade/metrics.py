"""metrics.py <outdir> <tag> : every measured number of one graded board -> <outdir>/metrics.json.
Port of tools/grade/collect.py for a single board (same fields, same arithmetic). Reads, in <outdir>:
drc.json, drc_refill.json (KiCad), dc.json, thermal.json (tools/copper), hot.json + hot_gate.log (with --hot),
clean_<tag>.json, expo_<tag>.json, coup_sum_<tag>.json, tidy_<tag>.json. Missing inputs leave their fields out."""
import json, os, re, sys, collections
D, TAG = sys.argv[1], sys.argv[2]
def J(f):
    p = os.path.join(D, f)
    return json.load(open(p)) if os.path.exists(p) else None
s = {'tag': TAG}
for f, k in (('drc.json', ''), ('drc_refill.json', '_refill')):
    d = J(f)
    if d is None: continue
    s['drc_errors' + k] = sum(1 for v in d['violations'] if v['severity'] == 'error')
    s['unconnected' + k] = len(d.get('unconnected_items', []))
    s['drc_error_types' + k] = dict(collections.Counter(v['type'] for v in d['violations'] if v['severity'] == 'error'))
    s['warn_types' + k] = dict(collections.Counter(v['type'] for v in d['violations'] if v['severity'] == 'warning' and v['type'] in ('isolated_copper', 'connection_width', 'track_dangling', 'via_dangling', 'starved_thermal', 'hole_clearance', 'drill_out_of_range')))
    # first few unconnected items with what they join (zone-to-zone items name zone corners, not pads)
    s['unconnected_items' + k] = [' <-> '.join(i.get('description', '') for i in u.get('items', [])) for u in d.get('unconnected_items', [])[:20]]
    s['drc_error_list' + k] = [v['type'] + ': ' + ' | '.join(i.get('description', '') for i in v.get('items', [])) for v in d['violations'] if v['severity'] == 'error'][:20]
# movable parts on the bottom side (placement rules top_only): a gate line in score.py
rp = os.environ.get('PLACE_RULES') or ''      # the board pack's placement rules (grade.sh sets it from the pack)
pcb = os.path.join(D, 'cu.kicad_pcb')
if rp and os.path.exists(rp) and os.path.exists(pcb):
    R = json.load(open(rp))
    if R.get('top_only'):
        def fixed(r):
            m = re.match(r'[A-Z]+', r)
            return r in R.get('fixed', []) or (bool(m) and m.group() in R.get('fixed_prefix', []) and r[len(m.group()):][:1].isdigit())
        txt = open(pcb).read(); bot = []
        for blk in re.split(r'\n\s*\(footprint ', txt)[1:]:
            ly = re.search(r'\(layer "([^"]+)"\)', blk); rf = re.search(r'\(property "Reference" "([^"]+)"', blk)
            if ly and rf and ly.group(1) == 'B.Cu' and not fixed(rf.group(1)): bot.append(rf.group(1))
        s['bottom_parts'] = sorted(bot)
dc = J('dc.json')
if dc is not None:
    nets = dc.get('nets', dc)
    s['loss_W'] = round(sum(v.get('loss_W', 0) for v in nets.values() if isinstance(v, dict)), 3)
    s['power_open'] = {k: v.get('open') for k, v in nets.items() if isinstance(v, dict) and v.get('open')}
    s['loss_by_net'] = {k: round(v.get('loss_W', 0), 3) for k, v in sorted(nets.items(), key=lambda kv: -(kv[1].get('loss_W', 0) if isinstance(kv[1], dict) else 0))[:6] if isinstance(v, dict)}
dm = J('dc.modes.json')      # operating modes of the design's budgets.json (dc_score.py): loss per mode and how they were combined
if dm is not None: s['loss_modes'] = dict(combine=dm.get('combine'), loss_W={k: v.get('loss_W') for k, v in dm.get('modes', {}).items()}, share={k: v.get('share') for k, v in dm.get('modes', {}).items()})
th = J('thermal.json')
if th is not None:
    s['max_rise_K'] = th.get('max_rise_K'); s['mean_rise_K'] = th.get('mean_rise_K'); s['hot_at'] = th.get('at')
if os.path.exists(os.path.join(D, 'hot_gate.log')):
    g = open(os.path.join(D, 'hot_gate.log')).read(); m = re.search(r'(\d+) of (\d+) hot loops pass.*?([\d.]+) nH', g)
    s['hot'] = (int(m.group(1)), int(m.group(2)), float(m.group(3))) if m else None
    rows = []
    for line in g.splitlines():
        c = [x.strip() for x in line.strip().strip('|').split('|')]
        if len(c) >= 5 and c[2] in ('pass', 'FAIL', 'fail'): rows.append(dict(loop=c[0], switch=c[1], tier1=c[2], total_nH=c[3], limit=c[4], peak=c[5] if len(c) > 5 else ''))
    s['hot_rows'] = rows
for nm in ('clean', 'expo', 'coup_sum'):
    d = J(f'{nm}_{TAG}.json')
    if d is not None: s[nm] = d
t = J(f'tidy_{TAG}.json')
if t is not None: s['tidy'] = t['total']
cs = s.get('coup_sum', {}).get('victims', {})
if cs:
    sc = s['coup_sum'].get('scored') or ('I2C / SMBus', 'Charger analog', 'Regulator feedback', 'Gauge analog', 'Current sense')
    # the Noise line counts only the scored categories: list those first, the others apart so nobody chases them
    s['coup_worst'] = sorted(((v['worst_mV'], v['label'], v['cat']) for v in cs.values() if v['cat'] in sc), reverse=True)[:5]
    s['coup_worst_unscored'] = sorted(((v['worst_mV'], v['label'], v['cat']) for v in cs.values() if v['cat'] not in sc), reverse=True)[:5]
    s['coup_over10'] = sum(1 for v in cs.values() if v['worst_mV'] > 10 and v['cat'] in sc)
    s['coup_i2c_analog_max'] = max([v['worst_mV'] for v in cs.values() if v['cat'] in sc] or [None])
    s['coup_sum_fF'] = round(sum(v['c_total_fF'] for v in cs.values()), 1)
json.dump(s, open(os.path.join(D, 'metrics.json'), 'w'), indent=1)
c = s.get('clean', {}); e = s.get('expo', {})
print(TAG, 'drc', s.get('drc_errors'), s.get('drc_errors_refill'), 'unc', s.get('unconnected'), s.get('unconnected_refill'), 'open', s.get('power_open'),
      'loss', s.get('loss_W'), 'rise', s.get('max_rise_K'), 'hot', s.get('hot'),
      '| clean off', c.get('offangle_signal_n'), 'stairs', c.get('stair_runs'), 'wstep', c.get('wsteps_mid'), 'mm', c.get('track_mm'), 'cls', c.get('class_main_share'),
      '| expo same', e.get('same_mm'), 'cross', e.get('cross_mm'), '| coup >10mV', s.get('coup_over10'), 'max', s.get('coup_i2c_analog_max'),
      '| noise worst (scored)', ', '.join('%s %.0f' % (l, v) for v, l, _ in s.get('coup_worst', [])[:3]) or '-',
      '| not scored', ', '.join('%s %.0f' % (l, v) for v, l, _ in s.get('coup_worst_unscored', [])[:2]) or '-')

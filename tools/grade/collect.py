"""Collect every team's grading numbers into summary.json and print a table."""
import json, os, re, collections
G = '/home/claude/grade'
out = {}
TAGS = os.environ.get('TAGS', 'A B C D E F').split()
for t in TAGS:
    r = f'{G}/run_{t}'
    if not os.path.exists(f'{r}/thermal.json'): continue
    s = {}
    for f, k in (('drc.json', ''), ('drc_refill.json', '_refill')):
        if not os.path.exists(f'{r}/{f}'): continue
        d = json.load(open(f'{r}/{f}'))
        s['drc_errors' + k] = sum(1 for v in d['violations'] if v['severity'] == 'error')
        s['unconnected' + k] = len(d.get('unconnected_items', []))
        s['drc_error_types' + k] = dict(collections.Counter(v['type'] for v in d['violations'] if v['severity'] == 'error'))
        s['warn_types' + k] = dict(collections.Counter(v['type'] for v in d['violations'] if v['severity'] == 'warning' and v['type'] in ('isolated_copper', 'connection_width', 'track_dangling', 'via_dangling', 'starved_thermal', 'hole_clearance', 'drill_out_of_range')))
    dc = json.load(open(f'{r}/dc.json')); nets = dc.get('nets', dc)
    s['loss_W'] = round(sum(v.get('loss_W', 0) for v in nets.values() if isinstance(v, dict)), 3)
    s['power_open'] = {k: v.get('open') for k, v in nets.items() if isinstance(v, dict) and v.get('open')}
    s['loss_by_net'] = {k: round(v.get('loss_W', 0), 3) for k, v in sorted(nets.items(), key=lambda kv: -(kv[1].get('loss_W', 0) if isinstance(kv[1], dict) else 0))[:6] if isinstance(v, dict)}
    th = json.load(open(f'{r}/thermal.json')); s['max_rise_K'] = th.get('max_rise_K'); s['mean_rise_K'] = th.get('mean_rise_K'); s['hot_at'] = th.get('at')
    if os.path.exists(f'{r}/hot_gate.log'):
        g = open(f'{r}/hot_gate.log').read(); m = re.search(r'(\d+) of (\d+) hot loops pass.*?([\d.]+) nH', g)
        s['hot'] = (int(m.group(1)), int(m.group(2)), float(m.group(3))) if m else None
        s['hot_rows'] = re.findall(r'^\| (\S+(?: \d)?/?\S*) \| \S+ \| (\w+) \| ([\d.]+) \|', g, re.M)
    for nm in ('clean', 'expo', 'coup_sum'):
        f = f'{G}/compare/{nm}_{t}.json'
        if os.path.exists(f): s[nm] = json.load(open(f))
    if os.path.exists(f'{G}/compare/tidy_{t}.json'): s['tidy'] = json.load(open(f'{G}/compare/tidy_{t}.json'))['total']
    out[t] = s
for t, s in out.items():
    cs = s.get('coup_sum', {}).get('victims', {})
    s['coup_worst'] = sorted(((v['worst_mV'], v['label'], v['cat']) for v in cs.values()), reverse=True)[:5]
    s['coup_over10'] = sum(1 for v in cs.values() if v['worst_mV'] > 10)
    s['coup_i2c_analog_max'] = max([v['worst_mV'] for v in cs.values() if v['cat'] in ('I2C / SMBus', 'Charger analog', 'Regulator feedback', 'Gauge analog', 'Current sense')] or [None]) if cs else None
    s['coup_sum_fF'] = round(sum(v['c_total_fF'] for v in cs.values()), 1) if cs else None
json.dump(out, open(os.environ.get('SUMMARY', f'{G}/summary.json'), 'w'), indent=1)
for t, s in out.items():
    c = s.get('clean', {}); e = s.get('expo', {})
    print(t, 'drc', s.get('drc_errors'), s.get('drc_errors_refill'), 'unc', s.get('unconnected'), s.get('unconnected_refill'), 'open', s['power_open'],
          'loss', s['loss_W'], 'rise', s['max_rise_K'], 'hot', s.get('hot'),
          '| clean off', c.get('offangle_n'), 'wstep', c.get('wsteps_mid'), 'zig', c.get('zigzag'), 'short', c.get('short_n'), 'mm', c.get('track_mm'), 'cls', c.get('class_main_share'),
          '| expo same', e.get('same_mm'), 'cross', e.get('cross_mm'), '| coup >10mV', s['coup_over10'], 'max', s['coup_i2c_analog_max'], 'sum', s['coup_sum_fF'])

"""Rubric points from summary.json plus the judged (render-based) items. Writes scores.json and scores.md."""
import json, os
G = '/home/claude/grade'
S = json.load(open(os.environ.get('SUMMARY', f'{G}/summary.json')))
COST = {'A': 715, 'B': 524, 'C': 120, 'D': 252, 'E': 77, 'F': 313}   # USD, cumulative session spend at list prices
FABLE = COST['E']
# judged items (renders, method); reasons are in REPORT.md
PLACE = {'A': 13, 'B': 14, 'C': 8, 'D': 11, 'E': 10, 'F': 11}
REUSE = {'A': 3.5, 'B': 3.5, 'C': 3, 'D': 2.5, 'E': 4, 'F': 4}
CATS = ('I2C / SMBus', 'Charger analog', 'Regulator feedback', 'Gauge analog', 'Current sense')
def clip(x, a, b): return max(a, min(b, x))
rows = {}
for t in S:
    s = S[t]; c = s['clean']; td = s['tidy']; e = s['expo']; v = s['coup_sum']['victims']
    r = {}
    unc = s['unconnected']; drc = s['drc_errors']
    gate = drc == 0 and unc == 0 and s['hot'] and s['hot'][0] == 7 and set(s['power_open']) <= {'3V3'}
    r['gate'] = 'pass' if gate else 'FAIL'
    # Completion 15: open items and DRC errors cost, thin pour necks and dangling copper cost a little
    w = s.get('warn_types', {})
    r['completion'] = clip(15 - 0.2 * unc - 0.5 * drc - 0.01 * w.get('connection_width', 0) * 1.5 - 0.02 * (w.get('track_dangling', 0) + w.get('via_dangling', 0)) - 0.5 * w.get('isolated_copper', 0), 0, 15)
    nh = s['hot'][2]
    r['ringing'] = clip(20 - (nh - 4.87) * 5.65, 0, 20)   # rescaled with the 2026-12-15 solver fix (sums 0.885x); was 20 - 5 (nH - 5.5)
    r['losses'] = clip(15 - (s['loss_W'] - 1.1) * 15 - max(0, s['max_rise_K'] - 290) * 0.05, 0, 15)
    r['placement'] = PLACE[t[0]]
    an = [x for x in v.values() if x['cat'] in CATS]
    i2c_max = max([x['worst_mV'] for x in an if x['cat'] == 'I2C / SMBus'] or [0])
    an_sum = sum(x['worst_mV'] for x in an)
    n10 = sum(1 for x in an if x['worst_mV'] > 10)
    # Noise 10: field-solve step on analog + I2C nodes (sum, I2C worst, count over 10 mV) and geometric overlap across layers
    r['noise'] = clip(10 - an_sum / 150 - i2c_max / 40 - 0.2 * n10 - 0.5 * e['cross_mm'], 0, 10)
    m = c['track_mm'] / 1000
    # Cleanliness 10 (rev. 2026-12-06: staircases scored on their own):
    #   angles 3     off-45 signal segments per m of track
    #   stairs 2.5   staircase runs per m of signal track (stairs.py)
    #   squiggle 2   signal detour over the pad tree, bends per mm
    #   widths 2.5   share of track at its class's main width, width steps out in the runs
    ang = clip(3 - c['offangle_signal_n'] / m / 40, 0, 3)
    stp = clip(2.5 - c['stair_runs_per_m'] / 40, 0, 2.5)
    sq = clip(2 - (td['detour'] - 1.05) * 2 - (td['bends_per_mm'] - 0.35) * 1.5, 0, 2)
    wd = clip(2.5 * c['class_main_share'] - c['wsteps_mid'] / 40, 0, 2.5)
    r['clean'] = ang + stp + sq + wd; r['clean_parts'] = (round(ang, 1), round(stp, 1), round(sq, 1), round(wd, 1))
    r['manuf'] = clip(5 - 0.01 * w.get('connection_width', 0) - 0.02 * (w.get('track_dangling', 0) + w.get('via_dangling', 0)) - 0.3 * w.get('isolated_copper', 0) - 0.5 * drc, 0, 5)
    q = COST[t[0]] / FABLE
    r['cost'] = 5 if q <= 1 else (5 - 2.5 * (q - 1) if q <= 2 else max(0, 2.5 - 1.25 * (q - 2)))
    r['reuse'] = REUSE[t[0]]
    r['total'] = sum(r[k] for k in ('completion', 'ringing', 'losses', 'placement', 'noise', 'clean', 'manuf', 'cost', 'reuse'))
    r['facts'] = dict(unconnected=unc, drc=drc, nH=nh, loss_W=s['loss_W'], rise_K=s['max_rise_K'], an_sum_mV=round(an_sum), i2c_max_mV=round(i2c_max), n10=n10,
                      cross_mm=e['cross_mm'], same_mm=e['same_mm'], usd=COST[t[0]], x_fable=round(q, 2), offsig=c['offangle_signal_n'], detour=round(td['detour'], 2),
                      wsteps=c['wsteps_mid'], short=c['short_n'], stairs=c['stair_runs'], stairs_per_m=c['stair_runs_per_m'], cls=c['class_main_share'], vias=c['vias'])
    rows[t] = r
OUTP = os.environ.get('SCORES', f'{G}/scores')
json.dump(rows, open(OUTP + '.json', 'w'), indent=1)
K = [('gate', 'Gate'), ('completion', 'Completion /15'), ('ringing', 'Ringing /20'), ('losses', 'Losses /15'), ('placement', 'Placement /15'), ('noise', 'Noise /10'),
     ('clean', 'Clean /10'), ('manuf', 'Manuf. /5'), ('cost', 'Cost /5'), ('reuse', 'Reuse /5'), ('total', 'Total /100')]
lines = ['| Team | ' + ' | '.join(k[1] for k in K) + ' |', '|---' * (len(K) + 1) + '|']
for t, r in sorted(rows.items(), key=lambda kv: -kv[1]['total']):
    lines.append(f'| {t} | ' + ' | '.join(r[k] if isinstance(r[k], str) else f'{r[k]:.1f}' for k, _ in K) + ' |')
open(OUTP + '.md', 'w').write('\n'.join(lines) + '\n')
print('\n'.join(lines))
for t, r in rows.items(): print(t, r['clean_parts'], r['facts'])

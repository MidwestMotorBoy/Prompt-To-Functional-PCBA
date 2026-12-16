"""collect.py <suite dir> [round ...]      one table for the small-board test set.
Reads, for every <suite dir>/<round>/<board>/, the lead's grade of the subject's final board
(<board dir>/lead_grade/{gate,score,metrics}.json, made with `grade.sh <final board> <board dir>/lead_grade --hot`
from the full repository, not the subject's own numbers), the picture reviewer's verdict if there is one
(lead_look/look.json) and the round's runs.tsv (wall time, tokens). Prints a Markdown table and writes
<suite dir>/suite.json. The comparable numbers across runs are the margins (measured / budget; 1 or less meets) and
the rule counts, not the points: point totals have different maxima per board (score.json max_total)."""
import json, os, sys, csv, datetime
S = sys.argv[1]; rounds = sys.argv[2:] or sorted(d for d in os.listdir(S) if os.path.isdir(os.path.join(S, d)))
rows = []
def J(p):
    try: return json.load(open(p))
    except Exception: return None
for rnd in rounds:
    meta = {}
    t = os.path.join(S, rnd, 'runs.tsv')
    if os.path.exists(t):
        for r in csv.DictReader(open(t), delimiter='\t'): meta[r['board']] = r
    for b in sorted(os.listdir(os.path.join(S, rnd))):
        X = os.path.join(S, rnd, b)
        if not os.path.isdir(X): continue
        g, s, lk = J(X + '/lead_grade/gate.json'), J(X + '/lead_grade/score.json'), J(X + '/lead_look/look.json')
        m = meta.get(b, {}); row = dict(round=rnd, board=b, gate=g['gate'] if g else 'no board', failed=(g or {}).get('failed', []))
        if s:
            mg = s.get('margins', {}); f = s.get('facts', {})
            rl = mg.get('rules', {}); rl = list(rl.values()) if isinstance(rl, dict) else rl
            hard = [r for r in rl if r.get('hard')]; soft = [r for r in rl if not r.get('hard')]
            ok = lambda r: r.get('ok') is True or r.get('status') == 'ok'
            vic = [v for v in mg.get('victims', {}).values() if v.get('ratio') is not None]
            row.update(pct=s.get('auto_pct'), unconnected=f.get('unconnected'), drc=f.get('drc'),
                       loop=max([v['ratio'] for v in mg.get('loops', {}).values() if v.get('ratio') is not None] or [None], key=lambda x: -1 if x is None else x),
                       loss=(mg.get('loss') or {}).get('ratio'), rise=(mg.get('rise') or {}).get('ratio'),
                       noise=max([v['ratio'] for v in vic] or [None], key=lambda x: -1 if x is None else x),
                       hard='%d/%d' % (sum(map(ok, hard)), len(hard)), soft='%d/%d' % (sum(map(ok, soft)), len(soft)),
                       points={k: s.get(k) for k in ('completion', 'ringing', 'losses', 'noise', 'rules', 'clean', 'manuf')})
        if lk: row['review'] = '%s (%s reject, %s fix)' % (lk.get('verdict'), lk.get('open', {}).get('reject', 0), lk.get('open', {}).get('fix', 0))
        try:
            a, e = (datetime.datetime.fromisoformat(m[k]) for k in ('start_utc', 'end_utc')); row['minutes'] = round((e - a).total_seconds() / 60)
        except Exception: pass
        if m.get('tokens'): row['tokens_k'] = round(int(m['tokens']) / 1000)
        rows.append(row)
json.dump(rows, open(os.path.join(S, 'suite.json'), 'w'), indent=1)
f = lambda x: '-' if x is None else ('%.2f' % x if isinstance(x, float) else str(x))
H = ['round', 'board', 'gate', 'unconnected', 'drc', 'hard', 'soft', 'loop', 'loss', 'rise', 'noise', 'pct', 'review', 'minutes', 'tokens_k']
print('| ' + ' | '.join(H) + ' |'); print('|---' * len(H) + '|')
for r in rows: print('| ' + ' | '.join(f(r.get(h)) for h in H) + ' |')
print('\nloop, loss, rise, noise: worst measured / budget (1.00 or less meets). hard, soft: layout rules met. pct: automatic points as a share of their maximum.')

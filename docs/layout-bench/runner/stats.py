"""stats.py <runs.tsv|suite.json> [--a ARM --b ARM] [--metric pct ...] [--k 3] [--delta 2] [--seed 1] [--json out]

Statistics for layout bench runs: how sure are we that arm B beats arm A?

Input: one row per run (TSV with a header, or the list of dicts that bench.py collect / suite collect.py write).
Needed columns: arm, board, gate ("pass" or anything else). Optional: rep, and any numeric metric columns
(pct, total, loop, loss, rise, noise, minutes, tool_uses, cost_usd).

What it prints, per metric:
- per arm and board: n, mean, sd;
- noise: pooled within-board, within-arm run-to-run sd (sigma), the number the power line uses;
- paired comparison B - A, blocked on board: the mean over boards of (mean_B(board) - mean_A(board)), with a
  95 % t interval for these boards (pooled run noise), a bootstrap interval over boards when there are 5 or more
  (does the gain carry to boards like these), and a sign-flip permutation p over boards. Only boards both arms ran
  count;
- power: runs per arm per board needed to see a difference of --delta at 80 % power, alpha 0.05, two-sided,
  given the measured sigma and the number of boards.
And for the gate: pass rate, pass@k and pass^k per arm (unbiased estimates from c passes in n runs:
pass@k = 1 - C(n-c,k)/C(n,k), pass^k = C(c,k)/C(n,k)), averaged over boards.

Direction: for metrics where lower is better (loop, loss, rise, noise, minutes, tool_uses, cost_usd) a negative
B - A is the improvement; the table says which way is better.

Standard library only (no numpy), so it runs in any checkout."""
import csv, json, math, random, sys, statistics as st
from itertools import combinations

LOWER_BETTER = {'loop', 'loss', 'rise', 'noise', 'minutes', 'tokens_k', 'cost_usd', 'nh', 'loss_w', 'tool_uses',
                'unconnected', 'drc'}
DEFAULT_METRICS = ['pct', 'total', 'loop', 'loss', 'rise', 'noise', 'minutes', 'tool_uses', 'cost_usd']


def load(path):
    if path.endswith('.json'):
        rows = json.load(open(path))
    else:
        rows = list(csv.DictReader(open(path), delimiter='\t'))
    out = []
    for r in rows:
        r = dict(r)
        for k, v in list(r.items()):
            if isinstance(v, str):
                v = v.strip()
                if v in ('', '-', 'None', 'null'):
                    r[k] = None; continue
                try: r[k] = float(v)
                except ValueError: r[k] = v
        out.append(r)
    return out


def num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and not math.isnan(x) else None


def comb(n, k):
    return math.comb(n, k) if 0 <= k <= n else 0


def pass_at_k(n, c, k):
    if n < k: return None
    return 1 - comb(n - c, k) / comb(n, k)


def pass_hat_k(n, c, k):
    if n < k: return None
    return comb(c, k) / comb(n, k)


def by(rows, *keys):
    d = {}
    for r in rows: d.setdefault(tuple(r.get(k) for k in keys), []).append(r)
    return d


def pooled_sd(groups):
    """sqrt of the pooled within-group variance (groups with n >= 2 only)."""
    ss = df = 0.0
    for g in groups:
        if len(g) >= 2:
            m = sum(g) / len(g); ss += sum((x - m) ** 2 for x in g); df += len(g) - 1
    return math.sqrt(ss / df) if df else None


T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
        11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086,
        22: 2.074, 24: 2.064, 26: 2.056, 28: 2.048, 30: 2.042, 40: 2.021, 60: 2.000, 120: 1.980}


def t975(df):
    if df < 1: return None
    for d in sorted(T975):
        if df <= d: return T975[d]
    return 1.960


def paired(rows, a, b, metric, iters=10000, seed=1):
    """B - A blocked on board. Two intervals:
    - fixed boards (the main one): the question is "on these boards"; the only noise is run-to-run noise, taken as
      one pooled sigma over all arm-board cells; Student t with df = runs - cells. Honest with 1-3 runs per cell,
      where a bootstrap of so few runs is far too narrow.
    - random boards (needs >= 5 boards): resample boards with replacement, each board's mean taken with its own
      run noise (normal, pooled sigma / sqrt(n)); this one also carries how much the gain differs from board to
      board, i.e. whether it would carry to other boards like these."""
    cells = by(rows, 'arm', 'board')
    boards = sorted({r['board'] for r in rows})
    data = []
    for bd in boards:
        xa = [num(r.get(metric)) for r in cells.get((a, bd), [])]; xa = [x for x in xa if x is not None]
        xb = [num(r.get(metric)) for r in cells.get((b, bd), [])]; xb = [x for x in xb if x is not None]
        if xa and xb: data.append((bd, xa, xb))
    if not data: return None
    B = len(data)
    diffs = [sum(xb) / len(xb) - sum(xa) / len(xa) for _, xa, xb in data]
    est = sum(diffs) / B
    sig = pooled_sd([x for _, xa, xb in data for x in (xa, xb)])
    df = sum(len(xa) + len(xb) for _, xa, xb in data) - 2 * B
    out = dict(metric=metric, boards=[d[0] for d in data], per_board=dict(zip([d[0] for d in data], diffs)), diff=est,
               n_a=sum(len(d[1]) for d in data), n_b=sum(len(d[2]) for d in data), sigma=sig, df=df)
    if sig is not None and df >= 1:
        se = math.sqrt(sum(sig ** 2 * (1 / len(xa) + 1 / len(xb)) for _, xa, xb in data)) / B
        t = t975(df); out.update(se=se, ci95=(est - t * se, est + t * se))
    if B >= 5 and sig is not None:
        rng = random.Random(seed); boot = []
        for _ in range(iters):
            s = 0.0
            for _ in range(B):
                _, xa, xb = data[rng.randrange(B)]
                s += (sum(xb) / len(xb) + rng.gauss(0, sig / math.sqrt(len(xb)))) - (sum(xa) / len(xa) + rng.gauss(0, sig / math.sqrt(len(xa))))
            boot.append(s / B)
        boot.sort(); out['ci95_boards'] = (boot[int(0.025 * iters)], boot[int(0.975 * iters) - 1])
    hits = 0
    for mask in range(2 ** B):
        sm = sum(d if (mask >> i) & 1 == 0 else -d for i, d in enumerate(diffs)) / B
        if abs(sm) >= abs(est) - 1e-12: hits += 1
    out['p_signflip'] = hits / 2 ** B
    return out


def runs_needed(sigma, delta, boards, z_a=1.959964, z_b=0.841621):
    """runs per arm per board so that the mean-over-boards difference has 80 % power at alpha 0.05 two-sided,
    when run-to-run noise sigma is the only noise (board effects cancel in the paired design)."""
    if not sigma or not delta or not boards: return None
    return max(1, math.ceil(2 * (z_a + z_b) ** 2 * sigma ** 2 / (delta ** 2 * boards)))


def main(argv):
    args = {'--metric': [], '--k': '3', '--delta': None, '--seed': '1', '--a': None, '--b': None, '--json': None}
    path = None; i = 0
    while i < len(argv):
        x = argv[i]
        if x in args:
            if x == '--metric': args[x].append(argv[i + 1])
            else: args[x] = argv[i + 1]
            i += 2
        else: path = x; i += 1
    if not path: print(__doc__); return 2
    rows = [r for r in load(path) if r.get('arm') is not None and r.get('board') is not None
            and r.get('gate') not in ('not graded', 'not run')]  # a run with no result yet is not a failure
    for r in rows: r['arm'] = str(r['arm']); r['board'] = str(r['board'])
    arms = sorted({r['arm'] for r in rows}); k = int(args['--k'])
    metrics = args['--metric'] or [m for m in DEFAULT_METRICS if any(num(r.get(m)) is not None for r in rows)]
    a = args['--a'] or arms[0]; b = args['--b'] or (arms[1] if len(arms) > 1 else None)
    out = {'arms': arms, 'a': a, 'b': b, 'gate': {}, 'metrics': {}}

    print('## Gate (pass = lead regrade gate pass)\n')
    print('| arm | runs | passes | pass rate | pass@%d | pass^%d | boards with n >= %d |' % (k, k, k)); print('|---|---|---|---|---|---|---|')
    for arm in arms:
        cells = {bd: rs for (am, bd), rs in by(rows, 'arm', 'board').items() if am == arm}
        n = sum(len(rs) for rs in cells.values()); c = sum(1 for rs in cells.values() for r in rs if r.get('gate') == 'pass')
        pk = [pass_at_k(len(rs), sum(r.get('gate') == 'pass' for r in rs), k) for rs in cells.values()]
        hk = [pass_hat_k(len(rs), sum(r.get('gate') == 'pass' for r in rs), k) for rs in cells.values()]
        pk = [x for x in pk if x is not None]; hk = [x for x in hk if x is not None]
        g = dict(runs=n, passes=c, rate=c / n if n else None, pass_at_k=sum(pk) / len(pk) if pk else None,
                 pass_hat_k=sum(hk) / len(hk) if hk else None, boards_k=len(hk))
        out['gate'][arm] = g
        f = lambda v: '-' if v is None else '%.2f' % v
        print('| %s | %d | %d | %s | %s | %s | %d |' % (arm, n, c, f(g['rate']), f(g['pass_at_k']), f(g['pass_hat_k']), len(hk)))
    print('\npass^%d: chance that %d runs in a row all pass, per board, averaged over boards (needs >= %d runs on a board).' % (k, k, k))

    for m in metrics:
        better = 'lower' if m in LOWER_BETTER else 'higher'
        print('\n## %s (%s is better)\n' % (m, better))
        boards = sorted({r['board'] for r in rows})
        print('| board | ' + ' | '.join('%s n / mean / sd' % arm for arm in arms) + ' |'); print('|---' * (len(arms) + 1) + '|')
        cells = by(rows, 'arm', 'board'); groups = []
        for bd in boards:
            line = []
            for arm in arms:
                xs = [num(r.get(m)) for r in cells.get((arm, bd), [])]; xs = [x for x in xs if x is not None]
                if xs: groups.append(xs)
                line.append('%d / %s / %s' % (len(xs), '%.2f' % (sum(xs) / len(xs)) if xs else '-',
                                              '%.2f' % st.stdev(xs) if len(xs) >= 2 else '-'))
            print('| %s | %s |' % (bd, ' | '.join(line)))
        sig = pooled_sd(groups); mo = {'sigma': sig, 'better': better}
        print('\nrun-to-run sigma (pooled within arm and board): %s' % ('-' if sig is None else '%.3f' % sig))
        if b:
            p = paired(rows, a, b, m, seed=int(args['--seed']))
            if p:
                mo['paired'] = p
                ci = p.get('ci95'); cb = p.get('ci95_boards')
                print('paired %s - %s over %d boards: %+.3f (runs %d vs %d)' % (b, a, len(p['boards']), p['diff'], p['n_b'], p['n_a']))
                if ci: print('  95 %% interval, these boards (t, df %d, pooled sigma): [%+.3f, %+.3f]' % (p['df'], ci[0], ci[1]))
                else: print('  no interval: no cell has 2 or more runs, so run-to-run noise is unknown')
                if cb: print('  95 %% interval, boards like these (bootstrap over boards): [%+.3f, %+.3f]' % cb)
                print('  sign-flip p over boards = %.3f (smallest possible with %d boards: %.3f)' % (p['p_signflip'], len(p['boards']), 2 / 2 ** len(p['boards'])))
                verdict = 'unknown'
                if ci:
                    lo, hi = ci
                    verdict = ('B better' if (lo > 0 if better == 'higher' else hi < 0) else
                               'A better' if (hi < 0 if better == 'higher' else lo > 0) else 'not settled (interval spans 0)')
                    if cb and verdict.endswith('better') and (cb[0] <= 0 <= cb[1]):
                        verdict += ' on these boards; not shown to carry to other boards'
                print('  verdict at 95 %%: %s' % verdict); mo['verdict'] = verdict
                nb = len(p['boards'])
                deltas = [float(args['--delta'])] if args['--delta'] else ([0.5, 1, 2, 3] if m in ('pct', 'total') else [])
                for dl in deltas:
                    rn = runs_needed(sig, dl, nb)
                    if rn: print('  to see a %s difference of %g with 80 %% power: %d runs per arm per board (%d boards)' % (m, dl, rn, nb))
                mo['runs_needed'] = {str(dl): runs_needed(sig, dl, nb) for dl in deltas}
        out['metrics'][m] = mo
    if args['--json']:
        json.dump(out, open(args['--json'], 'w'), indent=1, default=str)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

"""rank.py <judge dir>     (layout.sh judge rank) verdicts -> Bradley-Terry ranking with uncertainty, and the faults named per run.
Per pair and judge the two orders are joined: the same winner twice is a win, anything else (an order flip, or a tie in either
order) is a tie = half a win each. Strengths are log-odds with a weak normal prior (sd 1.5), so an undefeated run stays finite;
the 90 % interval and P(best) come from the curvature at the optimum. Runs never compared, directly or through others, are
ranked in separate groups. Writes <judge dir>/rank.json."""
import sys, os, json, glob, collections
import numpy as np
def verdicts(d):
    """{prompt name: verdict}, and the names of verdict files that cannot be used"""
    key = json.load(open(d + '/key.json')); V, bad = {}, []
    for f in sorted(glob.glob(d + '/verdicts/*.json')):
        n = os.path.basename(f)[:-5]
        try: v = json.load(open(f)); ok = v['winner'] in ('A', 'B', 'tie') and n.split('.')[0] in key and v.get('id', n) == n
        except Exception: ok = False
        if ok: V[n] = v
        else: bad.append(n)
    return key, V, bad
def joined(key, V):
    G = collections.defaultdict(dict); R = []
    for n, v in V.items(): i, j = n.split('.'); k = key[i]; G[k['pair'], j][k['order']] = (None if v['winner'] == 'tie' else k[v['winner']], (k['A'], k['B']))
    for o in G.values():
        if len(o) == 2: x, y = o['ab'][0], o['ba'][0]; R.append(dict(runs=o['ab'][1], winner=x if x == y else None, flip=bool(x and y and x != y)))
    return R
def bt(R, sd=1.5):
    W = collections.defaultdict(float); names = sorted({n for r in R for n in r['runs']})
    for r in R:
        a, b = r['runs']
        if r['winner'] is None: W[a, b] += .5; W[b, a] += .5
        else: W[r['winner'], b if r['winner'] == a else a] += 1
    ix = {n: i for i, n in enumerate(names)}; x = np.zeros(len(names))
    for _ in range(100):
        g = -x/sd**2; H = np.eye(len(x))/sd**2
        for (a, b), w in W.items():
            i, j = ix[a], ix[b]; p = 1/(1+np.exp(x[j]-x[i])); g[i] += w*(1-p); g[j] -= w*(1-p); q = w*p*(1-p); H[i, i] += q; H[j, j] += q; H[i, j] -= q; H[j, i] -= q
        s = np.linalg.solve(H, g); x += s
        if abs(s).max() < 1e-9: break
    return names, x, np.linalg.inv(H)
def groups(R):
    G = []
    for r in R:
        hit = [g for g in G if set(r['runs']) & g]; new = set(r['runs']).union(*hit); G = [g for g in G if g not in hit]+[new]
    return G
def table(R):
    n, x, C = bt(R); z = np.random.default_rng(1).multivariate_normal(x, C, 20000); best = np.bincount(z.argmax(1), minlength=len(n))/len(z); T = []
    for i in np.argsort(-x.round(6), kind='stable'):
        S = [r for r in R if n[i] in r['runs']]; w = sum(r['winner'] == n[i] for r in S); t = sum(r['winner'] is None for r in S)
        T.append(dict(run=n[i], strength=round(float(x[i]), 2), sd=round(float(C[i, i]**.5), 2), p_best=round(float(best[i]), 3), won=w, tied=t, lost=len(S)-w-t))
    return T
if __name__ == '__main__':
    d = os.path.abspath(sys.argv[1])
    if not os.path.exists(d + '/key.json'): raise SystemExit(f'no judge plan in {d}')
    key, V, bad = verdicts(d); R = joined(key, V); F = collections.defaultdict(list); out = dict(groups=[], faults=F)
    if bad: print('verdicts that cannot be read (left out):', ' '.join(bad))
    for f in sorted(glob.glob(d + '/batches/*.txt')):
        miss = [n for n in (os.path.basename(l.strip())[:-4] for l in open(f) if l.strip().endswith('.txt')) if n not in V]
        if miss: print(f'no usable verdict yet: {os.path.basename(f)}: {" ".join(miss)}')
    if not R: raise SystemExit('no pair is judged in both orders: nothing to rank')
    for n, v in V.items():
        for s in 'AB':
            if v.get('worst_' + s): F[key[n.split('.')[0]][s]].append(v['worst_' + s])
    for g in groups(R):
        S = [r for r in R if set(r['runs']) <= g]; T = table(S); out['groups'].append(T)
        print(f'\n{len(S)} judged pairs, {sum(r["winner"] is None for r in S)} ties ({sum(r["flip"] for r in S)} order flips)\n{"run":24s} strength   90 % interval   P(best)  won tied lost')
        for t in T: e = 1.645*t['sd']; print(f"{t['run']:24s} {t['strength']:+7.2f}   {t['strength']-e:+.2f} .. {t['strength']+e:+.2f}   {t['p_best']:6.0%}   {t['won']:3d} {t['tied']:4d} {t['lost']:4d}")
    json.dump(out, open(d + '/rank.json', 'w'), indent=1)
    print('\nWorst faults named (all of them: rank.json)')
    for g in out['groups']:
        for t in g: print(t['run']); [print('  -', x) for x in F[t['run']][:4]]

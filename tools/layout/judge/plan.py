"""plan.py <out> <judges per pair> <against or ''> <run name> ...     (judge.sh plan; the runs are in <out>/runs)
Every pair is packed in both orders under random ids: <out>/packets/<id>/, <out>/key.json (which run is A and B; never shown
to a judge), <out>/prompts/<id>.<judge>.txt, <out>/batches/bNN.txt (one fresh agent each), <out>/verdicts/ (judges write there).
A batch holds a pair once at most: never both orders, never both judges of it."""
import sys, os, json, random, itertools
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import packet
PER = 8
def batches(pairs, ids, judges, rnd):
    """[[prompt name]]: one set of batches per (judge, order slot); inside a slot the order alternates from pair to pair"""
    out = []; n = max(1, round(len(pairs)/PER))
    for j in range(1, judges+1):
        for slot in (0, 1):
            L = [f'{ids[p][(slot+i) % 2]}.{j}' for i, p in enumerate(pairs)]; rnd.shuffle(L); out += [L[c::n] for c in range(n)]
    return out
if __name__ == '__main__':
    out, J, against, names = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:]
    pairs = [(against, n) for n in names if n != against] if against else list(itertools.combinations(names, 2))
    rnd = random.SystemRandom(); key, ids = {}, {}; tpl = open(H + '/judge_prompt.md').read()
    for d in ('packets', 'prompts', 'batches', 'verdicts'): os.makedirs(f'{out}/{d}')
    for num, (a, b) in enumerate(pairs):
        for order, (x, y) in (('ab', (a, b)), ('ba', (b, a))):
            i = '%06x' % rnd.getrandbits(24)
            while i in key: i = '%06x' % rnd.getrandbits(24)
            packet.build(f'{out}/runs/{x}', f'{out}/runs/{y}', f'{out}/packets/{i}')
            key[i] = dict(pair=f'p{num}', order=order, A=x, B=y); ids.setdefault((a, b), []).append(i)
            for j in range(1, J+1):
                open(f'{out}/prompts/{i}.{j}.txt', 'w').write(tpl.replace('{PACKET}', f'{out}/packets/{i}').replace('{VERDICT}', f'{out}/verdicts/{i}.{j}.json').replace('{ID}', f'{i}.{j}'))
    json.dump(key, open(out + '/key.json', 'w'), indent=1)
    bt = open(H + '/batch_prompt.md').read(); S = batches(pairs, ids, J, rnd)
    for k, L in enumerate(S): open(f'{out}/batches/b{k:02d}.txt', 'w').write(bt + '\n'.join(f'{out}/prompts/{p}.txt' for p in L) + '\n')
    print(f'{len(pairs)} pairs x 2 orders x {J} judges = {sum(map(len, S))} prompts in {len(S)} batches: {out}/batches')
    print(f'Start one fresh agent per batch file, all in one message, with the prompt: Read <batch file> and follow it exactly.\nThen: layout.sh judge rank {out}')

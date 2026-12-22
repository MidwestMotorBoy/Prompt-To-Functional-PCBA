"""merge.py <judge dir> <new folder>     (layout.sh merge) the lead engineer's folder, from rank.json and the judged runs."""
import sys, os, json, shutil
H = os.path.dirname(os.path.abspath(__file__)); J, D = sys.argv[1], os.path.abspath(sys.argv[2])
r = json.load(open(J + '/rank.json')); names = [t['run'] for t in r['groups'][0]]; E = os.environ
if len(r['groups']) > 1: raise SystemExit('REFUSED: the runs fall into groups that were never compared: judge them against each other first')
gone = [f'{J}/runs/{n}/{f}' for n in names for f in ('moves.txt', 'look_place/parts.png', 'nets.png', 'nets.txt') if not os.path.exists(f'{J}/runs/{n}/{f}')]
if gone: raise SystemExit('REFUSED: not there (see look.log and nets.log beside): ' + ', '.join(gone))
for k, n in enumerate(names, 1):
    s, c = f'{J}/runs/{n}', f'{D}/candidates/{k}'; os.makedirs(c)
    for f, t in (('moves.txt',)*2, ('look_place/parts.png', 'parts.png'), ('nets.png',)*2, ('nets.txt',)*2): shutil.copy(f'{s}/{f}', f'{c}/{t}')
    if os.path.exists(s + '/NOTES.md'): shutil.copy(s + '/NOTES.md', c)
    open(c + '/reviewers_worst_faults.txt', 'w').write('\n'.join('- ' + x for x in r['faults'].get(n, [])[-16:]) + '\n')
    print(f'candidate {k} = {n}')
for x in ('runs', 'tmp'): os.makedirs(f'{D}/{x}')
word = dict(enumerate('Two Three Four Five Six Seven Eight Nine'.split(), 2)).get(len(names), str(len(names)))
t = open(H + '/merge_prompt.md').read(); B = E['BOARD']; own = os.path.join(os.path.dirname(H), 'boards', os.path.basename(B))
des = os.path.dirname(os.path.dirname(E['BOARD_CONSTRAINTS']))
if not os.path.exists(des + '/README.md'): des = B + ' (board pack; no design folder) with ' + E['BOARD_CONSTRAINTS']
for a, b in dict(COUNT=word, N=len(names), D=D, REPO=E['REPO'], PACK=os.path.basename(B) if os.path.realpath(own) == os.path.realpath(B) else B, DESIGN=des).items(): t = t.replace('{%s}' % a, str(b))
open(D + '/prompt.txt', 'w').write(t)
print(f'Start one fresh agent with the prompt: Read {D}/prompt.txt and follow it exactly.\nIt leaves {D}/final_moves.txt. When all leads are done: layout.sh judge plan --against=<best single run> {D} <folders of the other leads>')

#!/bin/bash
# tests/test_judge.sh [work dir]     judge plan, judge rank and merge on six stored placements of the usbdev board (6-8 min on a
# busy machine; one start-board dump with KiCad). The stored verdicts (60, by fresh judges, 2026-12-22) must give the stored ranking.
set -e -o pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd); L=$HERE/../../layout.sh; W=${1:-$(mktemp -d)}; mkdir -p "$W"; W=$(cd "$W" && pwd)
export LAYOUT_BOARD=usbdev RUNS=$W LAYOUT_RUNS=$W NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1; X=$HERE/usbdev
A=(); for n in A1 A2 A3 C1 C2 C3; do mkdir -p "$W/$n"; cp "$X/$n.txt" "$W/$n/final_moves.txt"; echo "notes of an engineer" > "$W/$n/NOTES.md"; A+=("$n"); done; rm "$W/A2/NOTES.md"
"$L" judge plan --out="$W/j" "${A[@]}"
python3 - "$W/j" "$X/verdicts.json" <<'P'
import sys, os, json, glob, re
d, src = sys.argv[1:]; key = json.load(open(d + '/key.json')); at = {(k['A'], k['B']): i for i, k in key.items()}
assert len(key) == len(at) == 30 and len(glob.glob(d + '/prompts/*')) == 60
seen = []
for b in glob.glob(d + '/batches/*'):
    P = [os.path.basename(l.strip())[:-4] for l in open(b) if l.strip().endswith('.txt')]; seen += P; pr = [key[p.split('.')[0]]['pair'] for p in P]
    assert len(set(pr)) == len(pr) and 7 <= len(P) <= 8, b                        # a pair at most once in a batch
assert sorted(seen) == sorted(os.path.basename(p)[:-4] for p in glob.glob(d + '/prompts/*'))
for i in key:                                                                     # complete, and nothing names a run or a path
    F = sorted(os.listdir(f'{d}/packets/{i}')); assert F == ['A_nets.png', 'A_parts.png', 'B_nets.png', 'B_parts.png', 'README.md', 'constraints.md', 'facts.md'], F
    for f in F:
        t = open(f'{d}/packets/{i}/{f}', 'rb').read()
        if f != 'README.md': assert d.encode() not in t and b'/runs/' not in t, (i, f)
        if f in ('facts.md', 'constraints.md'): assert not re.search(rb'\b(A[123]|C[123])\b', t), (i, f)
for v in json.load(open(src)):
    n = f"{at[v.pop('A'), v.pop('B')]}.{v.pop('judge')}"; json.dump(dict(v, id=n), open(f'{d}/verdicts/{n}.json', 'w'))
print('plan ok')
P
"$L" judge rank "$W/j" | tee "$W/rank.txt"
python3 - "$W/j/rank.json" <<'P'
import sys, json
T = json.load(open(sys.argv[1]))['groups']; assert len(T) == 1
got = [(t['run'], t['strength'], t['won'], t['tied'], t['lost']) for t in T[0]]
want = [('A1', .94, 6, 3, 1), ('A2', .94, 6, 3, 1), ('C1', .76, 6, 2, 2), ('A3', .23, 3, 5, 2), ('C3', -1.09, 1, 2, 7), ('C2', -1.78, 0, 1, 9)]
assert got == want, got; print('rank ok')
P
grep -q '^30 judged pairs, 8 ties (7 order flips)' "$W/rank.txt"
"$L" merge "$W/j" M1
for k in 1 2 3 4 5 6; do for f in moves.txt parts.png nets.png nets.txt reviewers_worst_faults.txt; do [ -s "$W/M1/candidates/$k/$f" ] || { echo "MISSING candidates/$k/$f"; exit 1; }; done; done
cmp "$W/M1/candidates/3/moves.txt" "$X/C1.txt"; [ -f "$W/M1/candidates/1/NOTES.md" ] && [ ! -f "$W/M1/candidates/2/NOTES.md" ]
[ -d "$W/M1/runs" ] && [ -d "$W/M1/tmp" ] && ! grep -qE '\{[A-Z]+\}' "$W/M1/prompt.txt"; echo "merge ok"
mkdir -p "$W/bad"; grep -v '^C2' "$X/A1.txt" > "$W/bad/moves.txt"                 # parts left beside the board
if "$L" judge plan --out="$W/j2" A1 bad > "$W/bad.txt" 2>&1; then echo "a run with FAIL was taken"; exit 1; fi
grep -q 'FAIL UNPLACED' "$W/bad.txt" && [ ! -e "$W/j2" ]; echo "refusal ok"
"$L" judge plan --out="$W/j3" --against=A1 A1 M=C1 K="$W/C2/final_moves.txt" > /dev/null 2>&1; python3 -c "
import json,sys; K=json.load(open(sys.argv[1])).values(); assert len(K)==4 and all('A1' in (k['A'],k['B']) for k in K) and {'M','K'} < {k[s] for k in K for s in 'AB'}; print('against ok')" "$W/j3/key.json"
echo "ALL OK ($W)"

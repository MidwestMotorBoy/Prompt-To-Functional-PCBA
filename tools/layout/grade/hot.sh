#!/bin/bash
# hot.sh <run> [board] [loop name part ...]      hot loops only, about 1 minute, no KiCad, not counted in any cap
#   3-D loop solve of the hot loops on <run>/<board>.kicad_pcb with its own copper (default board: the latest of
#   clean, rt, cu). The placement and the copper plan set the floor: solve on `cu` after `layout.sh place` and
#   work on the loops there; solve again on `rt`, since signal routes across loop copper can add 0.1 to 0.2 nH. Prints per loop the total, the tier-1 limit,
#   the best a bench board reached (HOT_REF of the board pack), the change since this run's last solve, and each
#   capacitor's own loop (the first one carries the loop; a far second capacitor adds little help).
#   Results: <run>/hot_<board>/ (hot.json, hot_gate.json, hot_gate.log). `layout.sh grade --hot` does the same solve
#   inside the full grade. --jobs N (default 2). Loops: full names or a part that ends at '/' or the end of the
#   name, e.g. "Port 1" or HL_OUT (never a plain substring: HL_B does not select HL_BUCK).
{
set -o pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[ -f "$HERE/../env.sh" ] && . "$HERE/../env.sh" >/dev/null 2>&1
REPO=${REPO:-$(cd "$HERE/../../.." && pwd)}; T=$REPO/tools
C=${BOARD_CONSTRAINTS:-}; NETLIST=${BOARD_NETLIST:-}; TPL=${BOARD_TEMPLATE_DIR:-}; LIMITS=${GRADE_LIMITS:-}
[ -f "$C" ] && [ -f "$NETLIST" ] || { echo "hot: the board pack must give BOARD_CONSTRAINTS and BOARD_NETLIST (${PACK_NOTE:-no pack})"; exit 2; }
PY=${PYTHON:-python3}; RUNS=${RUNS:-${LAYOUT_RUNS:-$(cd "$REPO/.." && pwd)/runs}}
JOBS=2; POS=()
while [ $# -gt 0 ]; do case $1 in --jobs) JOBS=$2; shift;; -h|--help) sed -n '2,10p' "$0"; exit 2;; *) POS+=("$1");; esac; shift; done
[ ${#POS[@]} -ge 1 ] || { sed -n '2,10p' "$0"; exit 2; }
case ${POS[0]} in */*) R=${POS[0]};; *) R=$RUNS/${POS[0]};; esac
[ -d "$R" ] || { echo "no run folder ${POS[0]}"; exit 2; }
NAME=""; ONLY=("${POS[@]:1}")
if [ ${#ONLY[@]} -gt 0 ] && [ -f "$R/${ONLY[0]}.kicad_pcb" ]; then NAME=${ONLY[0]}; ONLY=("${ONLY[@]:1}"); fi
if [ -z "$NAME" ]; then for b in clean pn rt cu; do [ -f "$R/$b.kicad_pcb" ] && { NAME=$b; break; }; done; fi
IN=$(readlink -f "$R/$NAME.kicad_pcb"); [ -f "$IN" ] || { echo "no board in $R (run layout.sh place first)"; exit 2; }
OUT=$R/hot_$NAME; mkdir -p "$OUT"; cd "$OUT" || exit 2; T0=$(date +%s)
[ -f hot_gate.json ] && cp hot_gate.json hot_gate.prev.json
rm -f hot_part_*.log hot_part_*.out hot.json hot_gate.json hot_gate.log
mapfile -t LOOPS < <($PY -c "
import json,sys
sys.path.insert(0, sys.argv[2]); import hotpath
only=sys.argv[3:]
print('\n'.join(l for l in json.load(open(sys.argv[1])).get('hot_loops', {}) if not only or any(hotpath.name_matches(o, l) for o in only)))" "$C" "$T/floorplan" "${ONLY[@]}")
if [ ${#ONLY[@]} -eq 0 ] && { [ ${#LOOPS[@]} -eq 0 ] || [ -z "${LOOPS[0]}" ]; }; then echo "HOT $NAME: no hot loops declared for this board (the constraints' hot_loops is empty): nothing to solve"; exit 0; fi
[ ${#LOOPS[@]} -gt 0 ] && [ -n "${LOOPS[0]}" ] || { echo "no hot loop matches: ${ONLY[*]}"; exit 2; }
i=0
for L in "${LOOPS[@]}"; do
  i=$((i+1))
  ( PCB=$IN OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 $PY "$T/floorplan/hot_score.py" "$C" "$L" > hot_part_$i.out 2>&1; grep -F -- "$L {" hot_part_$i.out | tail -1 > hot_part_$i.log ) &
  while [ "$(jobs -rp | wc -l)" -ge "$JOBS" ]; do sleep 1; done
done
wait
for f in hot_part_*.out; do [ -s "${f%.out}.log" ] || { echo "loop solve failed for one loop ($f):"; tail -3 "$f"; }; done
$PY - <<'P'
import json, glob
out = {}
for f in sorted(glob.glob('hot_part_*.log')):
    for l in open(f):
        if ' {' in l:
            k, v = l.split(' {', 1); out[k] = json.loads('{' + v)
json.dump(out, open('hot.json', 'w'), indent=1)
P
HREF=""; [ -s "$TPL/hand_hot.json" ] && HREF=$TPL/hand_hot.json     # reference loops of the pack (optional)
[ -n "$LIMITS" ] && [ -f "${LIMITS%/}map.json" ] || { echo "hot: no part limits (board pack GRADE_LIMITS '$LIMITS' with <dir>map.json beside it)"; exit 1; }
(cd "$REPO" && $PY tools/floorplan/power_gate.py "$C" "$NETLIST" "${LIMITS%/}" "${LIMITS%/}map.json" "$OUT/hot.json" $HREF) > hot_gate.log 2>&1
[ -s hot_gate.json ] || { echo "loop solve failed:"; tail -5 hot_gate.log; exit 1; }
$PY - "$NAME" "$(( $(date +%s) - T0 ))" <<'P'
import json, os, sys
G = json.load(open('hot_gate.json')); H = json.load(open('hot.json'))
prev = {x['loop']: x for x in json.load(open('hot_gate.prev.json'))} if os.path.exists('hot_gate.prev.json') else {}
ref = dict(kv.split('=') for kv in os.environ.get('HOT_REF', '').split())
tot = 0; over = []
print("HOT %s: loop total nH (tier-1 limit) | best bench board | since last solve | each capacitor alone" % sys.argv[1])
if not ref: print("  (no bench reference for this board: HOT_REF is not set in its pack; the target is the tier-1 limit in brackets, from the part limits files, and lower is better)")
for x in G:
    lp = x['loop']; t = x.get('loop_total_nH'); kind = lp.split('/')[-1]; r = float(ref[kind]) if kind in ref else None
    tot += t if isinstance(t, (int, float)) else 0
    d = "%+.2f" % (t - prev[lp]['loop_total_nH']) if lp in prev and isinstance(prev[lp].get('loop_total_nH'), (int, float)) else "  -  "
    caps = "  ".join("%s %.2f" % (c, v) if isinstance(v, (int, float)) else "%s %s" % (c, v) for c, v in H.get(lp, {}).get('per_cap_nH', {}).items())
    mark = ""
    if x.get('tier1') != 'pass': mark = "  FAIL tier 1"
    elif r is not None and t > r + 0.1: mark = "  <- %.2f over the best" % (t - r); over.append(lp)
    if t is None: mark = "  FAIL tier 1: " + x.get('tier1', '').replace('FAIL: ', '')
    print("  %-20s %5s (%5.2f) | %s | %s | %s%s" % (lp, "%.2f" % t if t is not None else "open", x.get('limit_total_nH', 0), "%.2f" % r if r is not None else " -  ", d, caps, mark))
n = sum(1 for x in G if x.get('tier1') == 'pass')
best = sum(float(ref[x['loop'].split('/')[-1]]) for x in G if x['loop'].split('/')[-1] in ref)
print("HOT sum %.2f nH over %d loop(s) (best per loop adds to %.2f), %d of %d tier 1, %s s" % (tot, len(G), best, n, len(G), sys.argv[2]))
if over: print("  work on: " + ", ".join(over) + "  (skills/layout-power-and-routing, 'Hot loops on the planned copper')")
P
exit 0
}

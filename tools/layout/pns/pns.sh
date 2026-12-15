#!/bin/bash
# pns.sh <run dir> [board, default rt]     open-net closer: KiCad 10's push-and-shove router (PNS) on the connections a
#   routed board still leaves open (`layout.sh pns`). Opt-in, after `route` and before `clean`.
#   1. <run>/pns/work.kicad_pcb = a copy of <board>; its .kicad_pro copy draws every signal class (all classes but
#      PNS_PROTECT_CLASSES) at the kit's one signal width (PNS_W, default the --w of EROUTE_OPTS_DEFAULT, 0.15 mm),
#      so a GateDrive net (0.4 mm class width) can still be laid where only a 0.15 mm track fits.
#   2. pcbnew (docker, host Xvfb, IPC API) in Walk around mode: pns_close.py takes every open connection KiCad's DRC
#      lists on a signal net (nets of PNS_PROTECT_CLASSES, nets with a zone and the plane nets are skipped), selects
#      one end and presses Shift+F ("Attempt Finish Selected"), then the other end; a stuck router gets Escape after
#      PNS_TIMEOUT s. Each change is kept only when it touches no protected copper and kicad-cli DRC shows fewer open
#      connections, fewer on that net, and no error or warning type grown; otherwise the board is reverted.
#   3. The connections still open get a second session in Shove mode under the same rule (PNS_SHOVE=0 skips it).
#   3b. Then a via session (PNS_VIA=0 skips it): vsites.py finds legal via sites next to each boxed pad with the kit
#      router's rules and escape search (route/er.py, eroute.escape_cands; not in other nets' pours, PNS_VIA_POURS=1
#      allows them, nor in hot-loop areas) and asks the router's search whether the far end is reachable from there
#      (one via, or a via at both ends). Per plan, best first (PNS_VIA_TRIES, 4): stub + via over the API, Shift+F
#      from the via on the layer the search took; since Attempt Finish follows the ratsnest edge between the two
#      pieces' nearest anchors (rarely the new via), the router's path is then laid without its middle (PNS_VIA_GAP,
#      80 % then 50 %) and PNS closes the gap; last the router's own whole path (PNS_VIA_KIT=1). Same accept rule plus
#      the hot loops of each kept change at once (1 min). A pad with no site prints 'NOSITE ...: needs placement change
#      near REF'; one whose sites only other nets' routes take prints 'FENCED ...' with those nets.
#   3c. Then a fence session (PNS_FENCE=0 skips it) for the connections still open whose pins are FENCED (sites on the
#      placement that other signal nets' routes take): fence.py builds the kit router's world on the board, makes the
#      fence nets' routes loose (signal nets only: never power / plane / protected-class / Kelvin nets, nets with a
#      pour, nor nets with a tap, join or power join in <board>.routes.json) and closes the boxed connection with the
#      router's negotiated rip-up (eroute.negotiate, then its escape step), from the board or from a stub + via at a
#      site; groups tried: each fence net alone, least pulled copper first, then the first two, three, ... all
#      (PNS_FENCE_GROUPS, 7). A group the world closes with every pulled net laid again is a plan. On the board, per
#      plan (PNS_FENCE_TRIES, 2): the pulled copper off, the boxed route laid, the pulled nets laid again by PNS Attempt
#      Finish from the cut ends and the router for what PNS leaves open (rip-up among them; PNS_FENCE_PNS=0: the
#      router's own routes at once; when PNS's version is rejected the router's is tried), then one check for the
#      whole group: fewer opens, no pulled net more open, nothing outside the group moved, no new DRC type, loss within
#      PNS_LOSS_TOL, no hot loop up by more than PNS_HOT_TOL; else the whole group is reverted.
#   4. Result <run>/pn.kicad_pcb with the run's own .kicad_pro/.kicad_dru (class widths as before), scored like
#      every board (pn.score.json, DC loss) and its hot loops solved (pn hot_pn/, PNS_HOT=0 skips). If the loss rose
#      more than PNS_LOSS_TOL (1 %) or any hot loop rose (by more than PNS_HOT_TOL, 0.005 nH: the solve reports 0.01 steps), the closed nets are dropped one
#      at a time, last first, and the closing is run again without them until both hold.
#   `layout.sh clean <run>` then takes pn (it takes pn when pn is newer than rt), and `grade` the clean board.
# Setup (once per container): pns/setup.sh (venv with kicad-python and python-xlib; Xvfb on the host; docker image).
# Environment: PNS_DISPLAY (X display number, 95), PNS_CPUS (2), PNS_TIMEOUT (8 s), PNS_W, PNS_SHOVE, PNS_HOT,
#   PNS_PROTECT_CLASSES (HighCurrent,Power,GND), PNS_MODES (walk,shove,via,fence), PNS_VIA, PNS_VIA_TRIES, PNS_VIA_GAP,
#   PNS_FENCE, PNS_FENCE_GROUPS, PNS_FENCE_TRIES, PNS_FENCE_PNS, PNS_FENCE_S (world search s per group, 120),
#   PNS_VIA_KIT, PNS_VIA_POURS, PNS_SHOTS=1 (screenshot after each Shift+F, needs pillow in the venv),
#   PNS_VENV (~/.cache/layout-pns/venv), PNS_KEEP_X=1 leaves pcbnew running.
set -o pipefail
HERE=$(cd "$(dirname "$0")" && pwd); . "$HERE/../env.sh"
R=$(cd "$1" && pwd) || exit 1; B=${2:-rt}; cd "$R"
[ -f "$B.kicad_pcb" ] || { echo "no $R/$B.kicad_pcb: run layout.sh route first"; exit 1; }
: "${PNS_VENV:=$HOME/.cache/layout-pns/venv}"; PY=$PNS_VENV/bin/python
[ -x "$PY" ] || bash "$HERE/setup.sh" || exit 1
N=${PNS_DISPLAY:-95}; export PNS_CPUS=${PNS_CPUS:-2}
PW=${PNS_W:-$(echo "${EROUTE_OPTS-$EROUTE_OPTS_DEFAULT}" | grep -o -- '--w=[0-9.]*' | cut -d= -f2)}; PW=${PW:-0.15}
PC=${PNS_PROTECT_CLASSES:-HighCurrent,Power,GND}
PROT=$(python3 -c "import json,sys,os; print(json.dumps(sorted(set(os.environ.get('SOFTNETS','').split(',')) | set(json.load(open(sys.argv[1])) if os.path.exists(sys.argv[1]) else []) - {''})))" "$R/terms.json")
t0=$(date +%s)

prep() {   # prep <skip nets json>: fresh work folder from <board>
  rm -rf pns; mkdir -p pns; cp $B.kicad_pcb pns/work.kicad_pcb
  for e in kicad_pro kicad_dru; do if [ -f $B.$e ]; then cp $B.$e pns/orig.$e; else cp $BOARD_TEMPLATE_DIR/board.$e pns/orig.$e; fi; done
  cp pns/orig.kicad_dru pns/work.kicad_dru
  echo "$PROT" > pns/protect.json; echo "$1" > pns/skip.json
  python3 - pns/orig.kicad_pro pns/work.kicad_pro "$PW" "$PC" <<'P'
import json, sys
d = json.load(open(sys.argv[1])); w = float(sys.argv[3]); prot = set(sys.argv[4].split(','))
for c in d['net_settings']['classes']:
    if c.get('name') not in prot and c.get('track_width', 0) > w: c['track_width'] = w
json.dump(d, open(sys.argv[2], 'w'), indent=2)
P
}
session() {   # session <walk|shove>: one pcbnew, pns_close.py over the open connections of the work board
  local S; S=$(bash "$HERE/pcbnew_ipc.sh" start "$R/pns" work.kicad_pcb $N $1 | tail -1)
  case $S in ipc://*) ;; *) echo "pcbnew did not start: $S"; bash "$HERE/pcbnew_ipc.sh" stop $N; return 1;; esac
  DISPLAY=:$N "$PY" "$HERE/pns_close.py" --sock=$S --dir="$R/pns" --board=work.kicad_pcb --pro="$R/pns/orig.kicad_pro" \
    --mode=$1 --protect="$R/pns/protect.json" --skip="$R/pns/skip.json" --protect-classes=$PC --constraints="$BOARD_CONSTRAINTS" --loss-ref=$LREF --loss-tol=${PNS_LOSS_TOL:-0.01} --hot-ref="$([ "${PNS_HOT:-1}" != 0 ] && echo "$R/hot_$B/hot_gate.json")" --routes="$([ -f "$R/$B.routes.json" ] && echo "$R/$B.routes.json" || echo "$R/rt.routes.json")" --out="$R/pns/$1.json" 2>&1 | tee -a pns/pns.log | grep -v "^  .*skipped"
  local rc=$?; [ "$PNS_KEEP_X" = 1 ] || bash "$HERE/pcbnew_ipc.sh" stop $N; return $rc
}
closeall() {   # closeall <skip nets json>
  prep "$1"
  # the via step checks each change's hot loops at once (a via or an inner track under a loop): the reference first
  if [ "${PNS_HOT:-1}" != 0 ] && [ ! -f hot_$B/hot_gate.json ]; then bash $LAYOUT/grade/hot.sh "$R" $B > /dev/null 2>&1; fi
  local M=${PNS_MODES:-walk,shove,via,fence} last=""
  [ "${PNS_SHOVE:-1}" = 0 ] && M=${M//shove/}; [ "${PNS_VIA:-1}" = 0 ] && M=${M//via/}; [ "${PNS_FENCE:-1}" = 0 ] && M=${M//fence/}
  for m in ${M//,/ }; do
    if [ -z "$last" ] || stillopen $last; then session $m || return 1; last=$m; fi
  done
  cp pns/work.kicad_pcb pn.kicad_pcb; cp pns/orig.kicad_pro pn.kicad_pro; cp pns/orig.kicad_dru pn.kicad_dru
  bash $LAYOUT/copper/score.sh "$R" pn --render > pns/score.log 2>&1
}
stillopen() { python3 -c "import json,sys; d=json.load(open('pns/$1.json')); sys.exit(0 if any(r['result']=='open' for r in d['results']) else 1)"; }
closed() { python3 -c "
import json, os
r = []
for m in ('walk', 'shove', 'via', 'fence'):
    p = 'pns/%s.json' % m
    if os.path.exists(p): r += [x['net'] for x in json.load(open(p))['results'] if x['result'] == 'closed']
print(json.dumps(r))"; }
check() {   # loss and hot loops of pn against <board>; prints the verdict line, exit 1 when worse
  [ -f $B.score.json ] || bash $LAYOUT/copper/score.sh "$R" $B > /dev/null 2>&1
  if [ "${PNS_HOT:-1}" != 0 ]; then
    [ -f hot_$B/hot_gate.json ] || bash $LAYOUT/grade/hot.sh "$R" $B > /dev/null 2>&1
    bash $LAYOUT/grade/hot.sh "$R" pn > pns/hot.log 2>&1; fi
  python3 - $B "${PNS_LOSS_TOL:-0.01}" "${PNS_HOT_TOL:-0.005}" "${PNS_HOT:-1}" <<'P'
import json, sys, os
b, ltol, htol, hot = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4] != '0'
s0 = json.load(open(b + '.score.json')); s1 = json.load(open('pn.score.json'))
bad = []
if s1['loss_W'] > s0['loss_W'] * (1 + ltol) + 1e-9: bad.append('loss %.3f -> %.3f W' % (s0['loss_W'], s1['loss_W']))
h = ''
if hot and os.path.exists('hot_%s/hot_gate.json' % b) and os.path.exists('hot_pn/hot_gate.json'):
    g0 = {x['loop']: x['loop_total_nH'] for x in json.load(open('hot_%s/hot_gate.json' % b))}
    g1 = {x['loop']: x['loop_total_nH'] for x in json.load(open('hot_pn/hot_gate.json'))}
    up = ['%s %+.3f' % (l, g1[l] - g0[l]) for l in g1 if l in g0 and isinstance(g1[l], (int, float)) and g1[l] - g0[l] > htol + 1e-6]
    h = 'hot sum %.2f -> %.2f nH' % (sum(v for v in g0.values() if isinstance(v, (int, float))), sum(v for v in g1.values() if isinstance(v, (int, float))))
    if up: bad.append('hot loops up: ' + ', '.join(up))
json.dump(dict(loss0=s0['loss_W'], loss1=s1['loss_W'], hot=h, bad=bad), open('pns/check.json', 'w'))
print('check: loss %.3f -> %.3f W, %s%s' % (s0['loss_W'], s1['loss_W'], h or 'hot loops not solved', ('; WORSE: ' + '; '.join(bad)) if bad else ''))
sys.exit(1 if bad else 0)
P
}

[ -f $B.score.json ] || bash $LAYOUT/copper/score.sh "$R" $B > /dev/null 2>&1
LREF=$(python3 -c "import json; print(json.load(open('$B.score.json'))['loss_W'])")
echo "pns: $B -> pn, signal width $PW mm, protected classes $PC"
SKIP='[]'
closeall "$SKIP" || exit 1
until check; do
  C=$(closed); [ "$C" = "[]" ] && break
  SKIP=$(python3 -c "import json,sys; s=json.loads(sys.argv[1]); c=json.loads(sys.argv[2]); print(json.dumps(s+[c[-1]]))" "$SKIP" "$C")
  echo "dropping $(python3 -c "import json,sys; print(json.loads(sys.argv[1])[-1])" "$SKIP") and closing again"
  closeall "$SKIP" || exit 1
done
[ "$PNS_KEEP_X" = 1 ] || bash "$HERE/pcbnew_ipc.sh" stopx $N
python3 - $B $(( $(date +%s) - t0 )) <<'P'
import json, sys, os
b, dt = sys.argv[1], int(sys.argv[2])
s0 = json.load(open(b + '.score.json')); s1 = json.load(open('pn.score.json')); ck = json.load(open('pns/check.json'))
res = []
for m in ('walk', 'shove', 'via', 'fence'):
    p = 'pns/%s.json' % m
    if os.path.exists(p): res += json.load(open(p))['results']
done = [r for r in res if r['result'] == 'closed']; still = sorted({r['net'] for r in res if r['result'] == 'open'} - {r['net'] for r in done})
print('PNS %s -> pn: unconnected %d -> %d, DRC errors %d -> %d, loss %.3f -> %.3f W%s, %d min %d s' % (
    b, s0['unconnected'], s1['unconnected'], s0['drc_errors'], s1['drc_errors'], s0['loss_W'], s1['loss_W'],
    (', ' + ck['hot']) if ck.get('hot') else '', dt // 60, dt % 60))
for r in done: print('  closed %-34s %-5s %s segs %s mm%s%s' % (r['net'], r['mode'], r.get('segs'), r.get('len_mm'), (', %d via' % r['vias']) if r.get('vias') else '', (', moved ' + ','.join(r['moved_nets'])) if r.get('moved_nets') else ''))
for n in still: print('  open   %s' % n)
fnd = []
for r in res:
    for f in r.get('findings', []):
        if f not in fnd and r['net'] in still: fnd.append(f)
for f in fnd: print('  ' + f)
if ck.get('bad'): print('  WORSE: ' + '; '.join(ck['bad']))
json.dump(dict(board=b, unconnected=[s0['unconnected'], s1['unconnected']], drc_errors=[s0['drc_errors'], s1['drc_errors']],
               loss_W=[s0['loss_W'], s1['loss_W']], hot=ck.get('hot'), closed=[r['net'] for r in done], open=still, findings=fnd, seconds=dt, results=res),
          open('pn.pns.json', 'w'), indent=1)
P
echo "next: layout.sh clean $(basename "$R")   (takes pn)"

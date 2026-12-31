#!/bin/bash
# layout.sh <subcommand> <run> ...      the layout kit's one entry point. A run is a folder $RUNS/<run> (or a path
# containing '/'). Environment: tools/layout/env.sh (REPO, RUNS, KICAD_MODE, BOARD); board values: $BOARD/board.sh.
#
#   init  <run> [example dir]     new run folder for the board pack; dumps the template board (base.e.json) for
#                                 eplace.py; copies moves.txt/copper.txt/routes.txt/plan.env from the example dir if given
#                                 ("example" = the board pack's worked example; full repository only)
#   fork  <old run> <new run>     a new run from an old one's text inputs and nothing else: moves.txt, copper.txt,
#                                 routes.txt, route_plan.txt, plan.env, constraints_plan*.json, route_env.sh, the board pack, and the
#                                 old run's last routes as <new>/keep_<old>.routes.json (for route --keep=). No
#                                 boards, no results: edit the files in the new run, then moves / place it
#   moves <run> [moves.txt]       placement screen in seconds: moves -> placement.json, the placement check and
#                                 <run>/place.png. No KiCad, no copper. Use it for every placement step; "place" when
#                                 the check is clean
#   place <run> <moves.txt> [--copper=FILE] [--routes=FILE]
#                                 moves -> placement.json -> bare board -> power copper plan (+ hand copper.txt) ->
#                                 cu.kicad_pcb -> DRC -> DC loss -> cu.e.json + terms.json for the router.
#                                 copper.txt / routes.txt / plan.env (copper recipe overrides) default to the
#                                 files beside moves.txt
#   route <run> [last pass] [--keep[=routes.json] [--drop=NET,NET]] [--no-improve] [--no-quiet] [--no-retree] [--no-rrr] [--no-esc]
#                                 Kelvin taps, power pieces, signals, then passes with real fills (default 4); the
#                                 improve step (tracks that cut the loaded ground / supply sheets laid again, 2 min);
#                                 etidy; result rt.kicad_pcb, scored with its own copper (rt.score.json).
#                                 --keep: start from this run's last routes (or the named rt.routes.json of another
#                                 run with the same placement): what still fits is kept, the rest is routed;
#                                 --drop=NET,NET: throw the kept routes of these nets away and route them afresh
#   sites <run> [--trial] [--cu]  via-site check of the placement with the router's rules, 1 min, no KiCad: nets with
#                                 no path at all (FAIL SHUTIN), pins whose via sites their neighbours use up
#                                 (WARN NOSITE); --trial adds a trial route of the signals (WARN BOXED); --cu tests
#                                 the planned board with its hand copper
#   pads <run> REF... | win <run> x0 y0 x1 y1 | free <run> W H [x0 y0 x1 y1] [REF,..]
#                                 where things are in the placement: pad boxes, courtyards in a window, free spots
#   nets  <run> [REF | x0 y0 x1 y1] [--all] [--nopng]
#                                 the connections of the placement, seconds, no KiCad: worst first over all classes, then
#                                 by class (gate, switch node, hot loop, sense, feedback, quiet, clock, data, supply) with
#                                 mm and the board's own limit; crossings, pin order at chip edges, stray parts; pictures
#                                 nets.png and nets_<chip>.png with the connections drawn. After every moves (place/nets.py)
#   hcheck <run> [copper.txt]     clearance pre-check of hand tracks and vias before a copper rebuild (seconds)
#   pair <run> <spec> [--write] [--tune]  a differential pair from its centre line: both lines, via pairs, crossover vias, skew (helpers/pairdraw.py)
#   viapad <run> [REF ...] [--board=B]  vias with their hole in a small SMD pad (they drain the solder); copper/viaout.py moves them
#   pieces <run> NET... [--board=B]   the pieces a net is in on a routed board
#   prox <run> VICTIM AGGR,AGGR [gap] [--board=B]   where a quiet net runs close to switching copper
#   joins <run> [x0 y0 x1 y1]     dry run of routes.txt on cu.kicad_pcb, about 2 min, no KiCad: lays the taps and joins,
#                                 then tests every signal net on its own and prints the nets a tap or join shuts in
#                                 (SHUT IN lines name the join to move). Picture <run>/joins.png (window optional)
#   pns   <run> [board]           opt-in open-net closer: KiCad's push-and-shove router (live pcbnew over the IPC API) on
#                                 the signal connections <board> (default rt) leaves open, each kept only when KiCad's DRC
#                                 finds fewer opens and nothing new; walk around, shove, then a via session (router's via
#                                 sites next to boxed pads, NOSITE/FENCED lines for pads it cannot serve);
#                                 -> pn.kicad_pcb, scored, hot loops checked (pns/pns.sh).
#                                 ROUTE_PNS=1 runs it at the end of route when nets are still open
#   close <run> [--tries=N] [--fast]   after route, when nets stay open: up to N (4) tries <run>_c<k>, each a fork of
#                                 the best so far routed with --keep and --drop of the open nets, then their neighbours,
#                                 more passes, pns; keeps the best; one 'ERROR OPEN net pad at x,y: class -> fix' line per
#                                 connection left; last line 'CLOSE best=..'; logs in <run>/close/ (route/close.sh)
#   rtry  <run> <route_plan file> [--metric=loss|quiet|opens|tidy] [--keep]   (route/rtry.sh) try per-board router prices
#                                 (route/eplan.py) on a routed run: fork, re-route only the nets the plan names, compare;
#                                 one line RTRY KEEP|REVERT, exit 0 for KEEP; --keep copies a KEEP plan into <run>
#   clean <run> [board]           shared trace cleanup on rt.kicad_pcb (pn.kicad_pcb when pns made a newer one)
#                                 -> clean.kicad_pcb, scored (clean.score.json)
#   view  <run> x0 y0 x1 y1 [nets] [--board=NAME] [--layers=F,In2,B] [--scale=PX_PER_MM] (default: the non-plane layers)
#                                 picture of a window with net names: <run>/view_<board>_<x0>_<y0>.png
#   hot   <run> [board] [loop]    hot loops only (3-D loop solve), 1 min, no KiCad: per loop nH, limit, best bench
#                                 board, change since the last solve (grade/hot.sh)
#   look  <run> [board] [--place] [--check] [--prev=look.json]
#                                 picture review, seconds, no KiCad: draws the review pictures and packet.md into
#                                 <run>/look_<board>/ (--place: placement only, after `moves`, into look_place/); a
#                                 reviewer that did not lay the board out writes findings.json there; --check tests
#                                 the findings and writes look.json + todo.md. The grade reads look.json (grade/look.sh)
#   rules <run> [board] [--stage placed|routed]
#                                 the layout rules of the design's budgets.json (pairs, crystal, clearance, keep-outs,
#                                 lengths, decoupling), one text line per rule, seconds, no KiCad. On cu / bare only
#                                 near, keepout and decouple distances are judged (grade/rules.sh, docs/budgets.md)
#   loss  <run> [board]           copper loss per power net beside the best a bench board reached (after place or
#                                 score; free): the nets marked are long or narrow because of where their parts sit
#   score <run> [board]           DRC + DC loss of <run>/<board>.kicad_pcb with its own copper (default: latest)
#   status <run>                  one line per stage that has run
#   team init|next|run|status <W> [options]   placement by a team run by code (team/team.py, skills/layout-placement-team):
#                                 opaque run names, judges in jails outside W with a leak scan, both orders checked,
#                                 caps for placers and leads, ranking only when every verdict is in, the winner picked;
#                                 `next` prints 'TASK <id> <role> NEW AGENT: Read <file> ...' lines, `run` starts the agents
#   review <run> [board] [--place] [--backend=print|claude|cmd:..]   picture review by a fresh agent in a jail; run again
#                                 to collect: findings copied back and stamped (review.json), then look --check
#   judge plan [--against=RUN] [--out=DIR] RUN RUN ... | judge rank DIR | merge DIR NEW
#                                 several placements of one board: blind pairwise judging, the ranking with the faults
#                                 named, and the folder for the lead engineer who merges them (judge/judge.sh,
#                                 skills/layout-placement-team)
#   state <run>                   the run state in at most 10 lines: stage, counts, caps, placecheck / score / gate / look
#   freeze <run> [off]            freeze a run you keep: init, moves, place, route, clean, pns, apply-place on it refuse
#                                 with 'ERROR FROZEN <run>' (fork it to go on; 'off' unfreezes)
# Other subcommands are looked up as tools/layout/{grade,place}/<subcommand>.sh (grade, pinmap, render-place).
#
# Run state (tools/layout/state.py). Every subcommand on a run (not help, fork, status, pinmap, judge, merge) logs its
# whole output to <run>/logs/<sub>.<n>.log and then writes <run>/state.json, which the agent reads and never writes:
# stage (last completed of placed/planned/routed/cleaned/graded), counts (runs that exited 0, per subcommand), failed,
# last {sub, exit, seconds, at}, caps, facts (placecheck fail/warn, opens/drc/loss of the newest <board>.score.json,
# gate of the newest grade_*/gate.json, verdict of the newest look_*/look.json), frozen.
# Caps: LAYOUT_CAPS="place=4,block=2,route=6" and/or caps.txt (same syntax) in the folder holding the run ($RUNS);
# LAYOUT_CAPS wins per key. A cap counts the runs of that subcommand that exited 0 over every run in the folder
# ($RUNS/caps_used.json); when it is used up the subcommand refuses with 'ERROR CAP place 4/4 used: ...', exit 3.
# LAYOUT_TERSE=1: print only ERROR/FAIL/REFUSED/WARN lines (12 at most), the summary lines (PLACECHECK, SITES, SCORE,
# LOSS, HOT, LOOK, Gate, '[sub] N min' ...) and a last line 'OK <sub> <run> <secs>s log=<log>'. A failed subcommand,
# terse or not, ends with 'ERROR <sub> exit <n>: <last line> log=<log>' and exits with its code.
set -o pipefail
LAYOUT=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
case $1 in judge|merge) unset LAYOUT_TERSE; exec bash "$LAYOUT/judge/judge.sh" "$@";; team|review) unset LAYOUT_TERSE; exec python3 "$LAYOUT/team/team.py" "$@";; esac      # many runs, own environment
if [ "$1" != init ] && [ -n "$2" ]; then export LAYOUT_RUN=$2; fi   # the run's own board pack (env.sh)
if [ "$1" = pinmap ]; then              # pinmap <REF...> [run]: the run is the argument that names a run folder
  _rr=${LAYOUT_RUNS:-$(cd "$LAYOUT/../../.." && pwd)/runs}; unset LAYOUT_RUN
  for _a in "${@:2}"; do if [ -d "${RUNS:-$_rr}/$_a" ] || [[ $_a == */* && -d $_a ]]; then export LAYOUT_RUN=$_a; fi; done
fi
. "$LAYOUT/env.sh"
SUB=$1; shift
if [ -n "$PACK_CONFLICT" ]; then echo "REFUSED: $PACK_CONFLICT" >&2; exit 1; fi
usage() { awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$LAYOUT/layout.sh"; exit 1; }   # the whole header comment
[ -z "$SUB" ] && usage
rundir() { case $1 in */*) mkdir -p "$1" && (cd "$1" && pwd);; "") echo "no run name" >&2; exit 1;; *) echo "$RUNS/$1";; esac; }
useboard() {   # a run keeps the board pack it was made with
  if [ -z "$LAYOUT_BOARD_FIXED" ] && [ -f "$1/board.path" ] && [ "$(cat "$1/board.path")" != "$BOARD" ]; then
    export BOARD=$(cat "$1/board.path"); . "$LAYOUT/env.sh"; fi; }
latest() { for b in clean pn rt cu bare; do [ -f "$1/$b.kicad_pcb" ] && { echo $b; return; }; done; }
t0=$(date +%s); took() { echo "[$SUB] $(( ($(date +%s) - t0) / 60 )) min $(( ($(date +%s) - t0) % 60 )) s"; }

do_init() {
  local R; R=$(rundir "$1")
  [ -f "$BOARD/board.sh" ] || { echo "REFUSED: no board pack at $BOARD (LAYOUT_BOARD=<name of a folder in $LAYOUT/boards> or a path)"; exit 1; }
  # one run, one board pack: a run folder made with another pack is never reused for this one
  if [ -f "$R/board.path" ] && [ "$(cat "$R/board.path")" != "$BOARD" ]; then
    echo "REFUSED: $R was made with board pack $(cat "$R/board.path"), not $BOARD: pick a new run name"; exit 1; fi
  mkdir -p "$R"; echo "$BOARD" > "$R/board.path"
  echo "=== $PACK_NOTE: $BOARD"
  [ -z "$LAYOUT_BOARD" ] && [ -z "$LAYOUT_BOARD_FIXED" ] && echo "=== LAYOUT_BOARD is not set: this run takes the DEFAULT pack $(basename "$BOARD"). For another board: LAYOUT_BOARD=<pack> layout.sh init <new run>"
  local TPL=$BOARD_TEMPLATE_DIR
  cp $TPL/board.kicad_pcb "$R/base.kicad_pcb"; for e in kicad_pro kicad_dru; do cp $TPL/board.$e "$R/base.$e"; done
  cp $LAYOUT/route/edump.py "$R/"
  kicad_run "$R" "python3 edump.py base.kicad_pcb base.e.json 2>&1 | grep -v swig" | tail -1
  local EX=$2; [ "$EX" = example ] && EX=$BOARD_EXAMPLE
  if [ -n "$EX" ] && [ ! -d "$EX" ]; then echo "no example folder $EX (a clean-start checkout carries none): the run starts with no moves.txt"; EX=""; fi
  if [ -n "$EX" ]; then for f in moves.txt copper.txt routes.txt plan.env; do [ -f "$EX/$f" ] && cp "$EX/$f" "$R/$f"; done; cp "$EX"/constraints_plan*.json "$R/" 2>/dev/null; echo "copied $(cd "$R" && ls moves.txt copper.txt routes.txt plan.env 2>/dev/null | tr '\n' ' ')from $EX"; fi
  echo "run $R, board pack $(basename "$BOARD") (board $BOARD_NAME; $BOARD)"
}

do_fork() {    # a new run from an old run's text inputs (a new run name for each real change, without copying by hand)
  [ -n "$1" ] && [ -n "$2" ] || { echo "usage: layout.sh fork <old run> <new run>"; exit 1; }
  local O N; O=$(rundir "$1"); [ -f "$O/moves.txt" ] || { echo "no run with a moves.txt at $O"; exit 1; }
  case $2 in */*) N=$2;; *) N=$RUNS/$2;; esac
  [ -e "$N/moves.txt" ] && { echo "$N already has a moves.txt: pick a new run name"; exit 1; }
  mkdir -p "$N" && N=$(cd "$N" && pwd); local got=""
  for f in moves.txt copper.txt routes.txt route_plan.txt plan.env route_env.sh board.path; do [ -f "$O/$f" ] && cp "$O/$f" "$N/$f" && got="$got $f"; done
  for f in "$O"/constraints_plan*.json; do [ -f "$f" ] && cp "$f" "$N/" && got="$got $(basename "$f")"; done
  # a plan.env that names a file inside the old run folder now names the copy in the new one
  if [ -f "$N/plan.env" ] && grep -qF "$O/" "$N/plan.env"; then sed -i "s|$O/|$N/|g" "$N/plan.env"; echo "plan.env: paths into $O now point into $N"; fi
  local K=""; if [ -f "$O/rt.routes.json" ]; then K=$O/rt.routes.json; else K=$(ls -t "$O"/r[0-9]*.routes.json 2>/dev/null | head -1); fi
  local KN=keep_$(basename "$O").routes.json
  if [ -n "$K" ]; then cp "$K" "$N/$KN"; got="$got $KN (from $(basename "$K"))"; fi
  echo "fork $O -> $N:$got"
  [ -f "$N/board.path" ] || echo "  the old run records no board pack: the new run takes the default pack"
  [ -n "$K" ] && echo "  earlier routes: layout.sh route $2 --keep=$N/$KN   (what still fits the new placement and copper is kept)"
  echo "  next: edit $N/moves.txt (copper.txt, routes.txt), then layout.sh moves $2, layout.sh place $2 $N/moves.txt"
}

do_place() {
  local RN=$1 R; R=$(rundir "$1"); local M=$2; shift 2; [ -f "$M" ] || { echo "no moves file $M"; exit 1; }
  M=$(readlink -f "$M"); local MD; MD=$(dirname "$M"); local CF="$MD/copper.txt" RF="$MD/routes.txt"
  for a in "$@"; do case $a in --copper=*) CF=${a#*=};; --routes=*) RF=${a#*=};; *) echo "unknown option $a"; exit 1;; esac; done
  [ -f "$R/base.e.json" ] || do_init "$RN" > /dev/null; useboard "$R"
  [ "$M" = "$R/moves.txt" ] || cp "$M" "$R/moves.txt"
  if [ -f "$MD/plan.env" ]; then [ "$MD" = "$R" ] || cp "$MD/plan.env" "$R/plan.env"; else rm -f "$R/plan.env"; fi
  [ "$MD" = "$R" ] || cp "$MD"/constraints_plan*.json "$R/" 2>/dev/null   # a planner constraints file the plan.env names ($PWD/...)
  for p in "$CF:copper.txt" "$RF:routes.txt"; do local src=${p%%:*} dst=$R/${p##*:}
    if [ -f "$src" ]; then [ "$(readlink -f "$src")" = "$(readlink -f "$dst")" ] || cp "$src" "$dst"; else : > "$dst"; fi; done
  if [ "$MD" != "$R" ]; then if [ -f "$MD/route_plan.txt" ]; then cp "$MD/route_plan.txt" "$R/"; else rm -f "$R/route_plan.txt"; fi; fi   # the router's optional plan (route/eplan.py)
  local PL=$LAYOUT/place/eplace.py
  python3 $PL "$R/base.e.json" "$R/moves.txt" "$R/placement.json" | tee "$R/place.log" | tail -15 || { echo "eplace failed"; exit 1; }
  local CK; CK=$(bash $LAYOUT/place/place.sh check-place "$R" 2>&1)
  grep '^FAIL' <<< "$CK"; grep -v '^FAIL' <<< "$CK" | tail -6      # every FAIL line, however many WARN lines follow
  if grep -q '"kind": "UNPLACED"' "$R/placecheck.json" 2>/dev/null; then
    echo "parts are still beside the board (UNPLACED): no copper planned. Screen with: layout.sh moves $RN"; exit 1; fi
  if grep -q '"kind": "BOTTOM"' "$R/placecheck.json" 2>/dev/null && ! grep -q '^ALLOW_BOTTOM=1' "$R/plan.env" 2>/dev/null; then
    echo "movable parts on the bottom side (BOTTOM): no copper planned. Every part that is not fixed goes on top."; exit 1; fi
  if grep -q '"kind": "OVERLAP"' "$R/placecheck.json" 2>/dev/null && ! grep -q '^ALLOW_OVERLAP=1' "$R/plan.env" 2>/dev/null; then
    echo "parts overlap (FAIL OVERLAP above): no copper planned, a plan on it is wasted. Move them apart, screen with: layout.sh moves $RN"; exit 1; fi
  bash $LAYOUT/place/place.sh sites "$R" 2>&1 | tail -8      # via sites with the router's rules (1 min)
  rm -f "$R/cu.e.json"                                       # the last plan's dump: never read it as this one's
  bash $LAYOUT/copper/plan.sh "$R" || exit 1
  bash $LAYOUT/copper/score.sh "$R" cu --render | tail -1
  cp $LAYOUT/route/edump.py "$R/"; kicad_run "$R" "python3 edump.py cu.kicad_pcb cu.e.json 2>&1 | grep -v swig" > /dev/null   # before losstab: its empty-pour check reads it
  python3 $LAYOUT/copper/losstab.py "$R" cu 2>&1 | tail -30      # loss per net beside the best bench board
  python3 $LAYOUT/place/loose.py "$R" 2>&1 | tail -8
  python3 - "$R" "$BOARD_CONSTRAINTS" <<'P'
import sys, os, json
sys.path.insert(0, os.environ["REPO"] + "/tools/copper")
from roles import Design
D = Design(sys.argv[1] + "/bare.json", sys.argv[2]); T = {}
for w in D.declaration_warnings(): print(w)
for net in list(D.power) + list(D.ret):
    T[net] = [dict(ref=g["ref"], pads=[p["num"] for p in g["pads"]], kind=g["kind"], current_a=(g["current_a"] if g["current_a"] != float("inf") else 10.0)) for g in D.terminals(net)]
json.dump(T, open(sys.argv[1] + "/terms.json", "w"), indent=0)
print("terms.json: %d power/return nets for the router's power pass" % len(T))
P
  echo "pictures: $R/cu.F.png $R/cu.B.png"; took
}

do_moves() {   # the seconds-fast placement screen: moves -> placement.json -> check -> picture, no KiCad, no copper
  local RN=$1 R; R=$(rundir "$1"); local M=${2:-$R/moves.txt}; [ -f "$M" ] || { echo "no moves file $M"; exit 1; }
  shift; [ $# -gt 0 ] && shift
  [ -f "$R/base.e.json" ] || do_init "$RN" > /dev/null; useboard "$R"
  [ "$(readlink -f "$M")" = "$R/moves.txt" ] || cp "$M" "$R/moves.txt"
  python3 $LAYOUT/place/eplace.py "$R/base.e.json" "$R/moves.txt" "$R/placement.json" | tee "$R/place.log" | tail -${MOVES_LINES:-25} || { echo "eplace failed"; exit 1; }
  bash $LAYOUT/place/place.sh check-place "$R" 2>&1 | tail -${MOVES_LINES:-25}
  # the room the copper needs and the macro flow, as text (every warning in room.txt; the map in flow.txt)
  python3 $LAYOUT/place/room.py "$R/base.e.json" "$R/placement.json" --json="$R/room.json" > "$R/room.txt" 2>&1 \
    && { grep '^WARN' "$R/room.txt" | head -${ROOM_LINES:-6}; tail -1 "$R/room.txt"; echo "  all room warnings: $R/room.txt"; }
  bash $LAYOUT/place/place.sh flow "$R" > /dev/null 2>&1 \
    && { grep '^WARN' "$R/flow.txt" | head -6; tail -1 "$R/flow.txt"; echo "  macro map, power trees, data links as text: $R/flow.txt"; }
  bash $LAYOUT/place/place.sh render-place "$R" "$@" > /dev/null 2>&1 && echo "picture: $R/place.png (render-place --window=x0,y0,x1,y1 zooms; room overlay drawn), $R/flow.png"
}

do_try() {     # what-if of a few move lines: local trial route, room and placement checks, before / after (about 30 s)
  local R; R=$(rundir "$1"); shift; local S=$1; shift
  [ -f "$S" ] || { echo "usage: layout.sh try <run> <snippet moves file> [--window=x0,y0,x1,y1] [--keep]"; exit 1; }
  [ -f "$R/base.e.json" ] || { echo "run layout.sh moves first"; exit 1; }
  useboard "$R"; python3 $LAYOUT/place/try.py "$R" "$S" "$@"
}

do_route() {
  local R; R=$(rundir "$1"); useboard "$R"; shift
  if [ -f "$R/route_env.sh" ]; then   # the run's own router settings (QUIET_NETS, EROUTE_* ...) after the pack's
    set -a; . "$R/route_env.sh"; set +a
    echo "route_env.sh applied: $(grep -oE '^[[:space:]]*(export[[:space:]]+)?[A-Z_][A-Z0-9_]*=' "$R/route_env.sh" | sed -E 's/export|=|[[:space:]]//g' | tr '\n' ' ')"
  fi
  local N=4; for a in "$@"; do case $a in --keep) export KEEP=1;; --keep=*) export KEEP=$(readlink -f "${a#*=}");; --drop=*) export KEEP_DROP=${a#*=};; --no-improve) export IMPROVE=0;; --no-quiet) export QUIET=0;; --no-retree) export RETREE=0;; --no-rrr) export EROUTE_RRR=0;; --rrr) export EROUTE_RRR=1;; --no-esc) export EROUTE_ESC=0;;
    [0-9]*) N=$a;; *) echo "unknown option $a"; exit 1;; esac; done
  [ -n "$KEEP_DROP" ] && [ -z "$KEEP" ] && { echo "--drop works on kept routes: use it with --keep"; exit 1; }
  bash $LAYOUT/route/route.sh "$R" "$N" || exit 1
  [ -f "$R/rt.kicad_pcb" ] || { echo "no rt.kicad_pcb"; exit 1; }
  bash $LAYOUT/copper/score.sh "$R" rt --render | tail -1; python3 $LAYOUT/copper/losscmp.py "$R" rt
  if [ "${ROUTE_PNS:-0}" = 1 ] && ! grep -q '"unconnected": 0' "$R/rt.score.json"; then bash $LAYOUT/pns/pns.sh "$R" rt || exit 1; fi; took
}

do_joins() {
  local R; R=$(rundir "$1"); useboard "$R"; shift
  [ -f "$R/cu.kicad_pcb" ] && [ -f "$R/cu.e.json" ] || { echo "no cu board: run layout.sh place first"; exit 1; }
  [ -f "$R/routes.txt" ] || : > "$R/routes.txt"
  local SK=""; [ -n "$ROUTE_SKIP" ] && SK="--skip=$ROUTE_SKIP"
  (cd "$R" && python3 $LAYOUT/route/eroute.py . cu jn --taps="$R/routes.txt" --alone $SK ${EROUTE_OPTS-$EROUTE_OPTS_DEFAULT} --noapply > joins.log 2>&1)
  grep -h "^taps\|^  tap\|^  join\|NO PATH\|SHUT IN\|^alone\|Error\|Traceback" "$R/joins.log"
  bash $LAYOUT/place/place.sh sites "$R" --cu $([ "$JOINS_TRIAL" = 0 ] || echo --trial) 2>&1 | tail -${SITES_LINES:-14}  # via sites again, now with the planned and hand copper, and a trial route of the signals
  local WIN=-; [ $# -ge 4 ] && WIN="$1,$2,$3,$4"
  python3 $LAYOUT/route/eview.py "$R/cu.e.json" "$R/joins.png" "$WIN" $([ "$WIN" = - ] && echo 22 || echo 40) --routes="$R/jn.routes.json" > /dev/null && echo "picture: $R/joins.png"; took
}

do_clean() {
  local R; R=$(rundir "$1"); useboard "$R"
  local B=${2:-rt}; [ -z "$2" ] && [ -f "$R/pn.kicad_pcb" ] && [ "$R/pn.kicad_pcb" -nt "$R/rt.kicad_pcb" ] && { B=pn; echo "clean: taking pn (layout.sh pns result; layout.sh clean <run> rt for the router's board)"; }
  bash $LAYOUT/clean/clean.sh "$R" "$B" || exit 1
  bash $LAYOUT/copper/score.sh "$R" clean --render | tail -1; python3 $LAYOUT/copper/losscmp.py "$R" clean; took
}

do_score() {
  local R; R=$(rundir "$1"); useboard "$R"; local B=${2:-$(latest "$R")}
  bash $LAYOUT/copper/score.sh "$R" "$B" | tail -1 || exit 1; took
}

do_view() {
  local R; R=$(rundir "$1"); useboard "$R"; shift
  local POS=() B="" LY="" S=""; for a in "$@"; do case $a in --board=*) B=${a#*=};; --layers=*) LY=${a#*=};; --scale=*) S=${a#*=};; *) POS+=("$a");; esac; done
  [ ${#POS[@]} -ge 4 ] || { echo "view <run> x0 y0 x1 y1 [nets]"; exit 1; }
  [ -n "$B" ] || B=$(latest "$R"); [ "$B" = bare ] && B=base
  if [ ! -f "$R/$B.e.json" ] || [ "$R/$B.e.json" -ot "$R/$B.kicad_pcb" ]; then
    cp $LAYOUT/route/edump.py "$R/"; kicad_run "$R" "python3 edump.py $B.kicad_pcb $B.e.json 2>&1 | grep -v swig" > /dev/null; fi
  local x0=${POS[0]} y0=${POS[1]} x1=${POS[2]} y1=${POS[3]} NETS=${POS[4]}
  local w; w=$(python3 -c "print(max($x1-$x0,$y1-$y0))"); [ -n "$S" ] || S=$(python3 -c "print(max(8, min(60, int(1600/$w))))")
  local OUT=$R/view_${B}_${x0}_${y0}.png DRC=""; [ -f "$R/$B.drc.json" ] && DRC="--drc=$R/$B.drc.json"
  python3 $LAYOUT/route/eview.py "$R/$B.e.json" "$OUT" "$x0,$y0,$x1,$y1" "$S" ${LY:+--layers=$LY} $DRC ${NETS:+--nets=$NETS} && echo "$OUT"
}

do_status() {
  local R; R=$(rundir "$1")
  for b in cu rt clean; do [ -f "$R/$b.score.json" ] && echo "$b: $(tr -d '\n ' < "$R/$b.score.json" | cut -c1-300)"; done
  ls "$R"/route[0-9].log 2>/dev/null | while read l; do echo "$(basename $l): $(grep -h '^routed\|^DRC' $l | tr '\n' ' ')"; done
}

do_helper() {   # the bench agents' own helpers (tools/layout/helpers)
  local R; R=$(rundir "$1"); useboard "$R"; shift
  local B="" POS=(); for a in "$@"; do case $a in --board=*) B=${a#*=};; *) POS+=("$a");; esac; done
  [ -n "$B" ] || B=$(latest "$R")
  case $SUB in
    pads|win|free) python3 $LAYOUT/helpers/where.py "$R" $SUB "${POS[@]}";;
    hcheck) [ -f "$R/cu.e.json" ] || { echo "no cu.e.json: run layout.sh place first"; exit 1; }; python3 $LAYOUT/helpers/hcheck.py "$R" "${POS[@]}";;
    pair) [ -f "$R/cu.e.json" ] || { echo "no cu.e.json: run layout.sh place first"; exit 1; }; python3 $LAYOUT/helpers/pairdraw.py "$R" "${POS[@]}";;
    pieces|prox|viapad) [ -f "$R/$B.e.json" ] || { echo "no $R/$B.e.json"; exit 1; }; python3 $LAYOUT/helpers/$SUB.py "$R" "$B" "${POS[@]}";;
  esac
}

dispatch() {
case $SUB in
  pads|win|free|hcheck|pieces|prox|pair|viapad) do_helper "$@";;
  pns) R=$(rundir "$1"); useboard "$R"; bash $LAYOUT/pns/pns.sh "$R" "${2:-rt}"; RC=$?; took; exit $RC;;
  init) do_init "$@";; fork) do_fork "$@";; moves) do_moves "$@";; try) do_try "$@";; place) do_place "$@";; route) do_route "$@";; joins) do_joins "$@";; clean) do_clean "$@";;
  view) do_view "$@";; score) do_score "$@";; loss) R=$(rundir "$1"); useboard "$R"; python3 $LAYOUT/copper/losstab.py "$R" ${2:-cu} || exit 1;; status) do_status "$@";;
  -h|--help|help) usage;;
  *) for d in grade place copper route clean; do [ -f "$LAYOUT/$d/$SUB.sh" ] && exec bash "$LAYOUT/$d/$SUB.sh" "$@"; done
     echo "unknown subcommand $SUB"; usage;;
esac
}

# run state (state.py): caps and the frozen flag before, state.json and the log after every subcommand on a run
case $SUB in
  state) [ -n "$1" ] || { echo "usage: layout.sh state <run>"; exit 1; }; python3 "$LAYOUT/state.py" show "$(rundir "$1")"; exit;;
  freeze) [ -n "$1" ] || { echo "usage: layout.sh freeze <run> [off]"; exit 1; }; [ -d "$(rundir "$1")" ] || { echo "ERROR no run $1"; exit 1; }
    python3 "$LAYOUT/state.py" freeze "$(rundir "$1")" "${2:-on}"; exit;;
  ""|-h|--help|help|pinmap|fork|status) dispatch "$@"; exit;;
esac
if [ -z "$1" ] || [[ $1 == -* ]]; then dispatch "$@"; exit; fi
case $1 in */*.kicad_pcb) SR=$(dirname "$(readlink -m "$1")");; */*) SR=$(readlink -m "$1");; *) SR=$RUNS/$1;; esac
if [ -d "$SR" ]; then
  python3 "$LAYOUT/state.py" frozen "$SR" "$SUB" || exit $?
  python3 "$LAYOUT/state.py" cap "$SR" "$SUB" || exit $?
fi
SLOG=$(mktemp /tmp/layout_${SUB}_XXXXXX.log)
if [ "${LAYOUT_TERSE:-0}" = 1 ] && [[ ! " pads win free pieces prox hcheck view parts " == *" $SUB "* ]]; then
  ( dispatch "$@" ) > "$SLOG" 2>&1; RC=$?
else ( dispatch "$@" ) 2>&1 | tee "$SLOG"; RC=${PIPESTATUS[0]}; fi
SEC=$(( $(date +%s) - t0 ))
if [ -d "$SR" ]; then
  mkdir -p "$SR/logs"; SN=1; while [ -e "$SR/logs/$SUB.$SN.log" ]; do SN=$((SN + 1)); done
  mv "$SLOG" "$SR/logs/$SUB.$SN.log"; SLOG=$SR/logs/$SUB.$SN.log
  python3 "$LAYOUT/state.py" update "$SR" "$SUB" "$RC" "$SEC" || echo "WARN state.json not written"
fi
if [ "${LAYOUT_TERSE:-0}" = 1 ] && [[ ! " pads win free pieces prox hcheck view parts " == *" $SUB "* ]]; then
  python3 "$LAYOUT/state.py" terse "$SLOG" "$SUB" "$SR" "$SEC" "$RC"
elif [ "$RC" != 0 ]; then python3 "$LAYOUT/state.py" tail "$SLOG" "$SUB" "$RC"; fi
exit $RC

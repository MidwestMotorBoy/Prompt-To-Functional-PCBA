#!/bin/bash
# route.sh <run dir> [last pass, default 4]    full route of <run>/cu.kicad_pcb (made by layout.sh place):
#   pass 1: Kelvin taps and joins (<run>/routes.txt), power pieces with wide pinned tracks (terms.json), coupled
#           differential pairs (pairs.py: net class diff_pair_width/gap, P/N names; EROUTE_PAIRS=0 off, =P:N,P:N a
#           list), then every signal (plane nets ROUTE_SKIP left to pass 2);
#   pass 2..: every net again, plane nets included, starting from the routes before and with all pours as KiCad
#           filled them after the pass before (--fills). Where KiCad reported a connection open that the router
#           counted as joined, the routes ending there are pulled and laid again (--reopen).
#   improve: on the last pass's board, the loose routes that cut most across the current the copper plan carries
#           (cu.jmap.npz, written by layout.sh place) are pulled one at a time and laid again with that current
#           priced; a route is replaced only when the new one cuts clearly less, and the result is taken only when
#           KiCad finds it no worse (unconnected, DRC errors) than the board before. About 2 min. IMPROVE=0 skips it,
#           IMPROVE=2 runs it twice.
#   retree:  nets with stair steps, or that ended with three or more routes (a branch laid before its trunk, detours
#           round routes that have since moved), are pulled whole and joined again as one tree with the staircase
#           price on; kept when shorter with fewer vias, bends and steps, as whole as before and no dearer under
#           the sheet prices. RETREE=0 skips it.
#   quiet:   then the quiet nets of the board pack (QUIET_NETS: sense, feedback, I2C) are pulled and laid again with a
#           price on every cell near switching copper (QUIET_AGG nets), same layer and the layer above or below;
#           taken under the same rule. About 1 min. QUIET=0 skips it.
# Stops early when KiCad reports nothing unconnected, or when two passes in a row leave the same nets open. Results r1, r2, ... (.kicad_pcb, .drc.json, .e.json,
# .routes.json, route<i>.log), ri/rk (improve), rq0/rq (quiet), then rt: the last one with rip-up stubs trimmed (etidy.py).
# rt.kicad_pcb is the result.
# EROUTE_OPTS: router options for every pass (default board.sh EROUTE_OPTS_DEFAULT).
# IMPROVE_OPTS: router options for the improve step only, after EROUTE_OPTS (board.sh; e.g. a higher --softpen: a
#   price that would leave nets open in a routing pass is safe here, because a route that finds no better way stays).
# Prices by environment (read by the router in every step):
#   EROUTE_STAIR=price:mm   (12:1.0)  a bend less than 1 mm after the bend before it pays 12, so no staircases or
#                                      jogs where a straight or one 45 degree run will do. On in the improve, retree
#                                      and quiet steps; retree draws every net with stair steps again under it.
#                                      "0" = off. EROUTE_STAIR_PASSES=1 turns it on in the passes too (fewest stairs,
#                                      but it left one or two nets open on a bench board that closes without it).
#   EROUTE_EXIT=price (10)  within 0.2 mm of a pad of its own net a track pays this per cell for leaving over a corner,
#                                      over the long side of a pin or slanted (padexit.py). On in the improve and retree
#                                      steps; EROUTE_EXIT_PASSES=1 turns it on in the passes too, "0" = off.
#   EROUTE_HOTPEN=price[:margin] (0)  tracks through the area between a hot loop's switch and its capacitors pay per
#                                      cell on every layer, vias 4 times that (loops from BOARD_CONSTRAINTS). Off in
#                                      the passes (at 6 it left a net open on a bench board); the retree and quiet
#                                      steps get it through LOOK_OPTS (--hotpen=6), and retree draws again every net
#                                      that pays it.
#   EROUTE_QUIETPEN=scale   (0)       the quiet nets pay scale times the quiet step's prices near switching pads and
#                                      planned copper from the first pass on. Off by default for the same reason
#                                      (0.5 left an I2C line open); the quiet step does this work after routing.
# EROUTE_RRR (1; layout.sh route --no-rrr sets 0): the nets a pass leaves open after rip-up, swap and knots go to the
#   negotiated rip-up loop (eroute.negotiate): routes in the way are pulled and laid again under a growing price on
#   fought-over room; pinned power and routes.txt joins may move, but only between their own two ends, and a guard
#   undoes any step after which a terminal, hot-loop pad or join end is cut off ("RRR GUARD FAIL" in the log). A board
#   that closes without it is not touched. On since 2026-12-11: it closed four of the five bench boards with no hand
#   copper, loss at most 1 % over the old default and loops equal (docs/layout-bench/RESULTS.md "Route closure").
# EROUTE_ESC (1; --no-esc sets 0; acts only with EROUTE_RRR=1): when the loop still leaves nets open, the fine-pitch IC pins (pitch <= 0.65 mm)
#   of those nets and their neighbours within 2.5 mm get escapes (a short track out of the pad and a via site) solved
#   together per chip; round 1 reserves them, round 2 lays them as pinned copper with exact clearances. Boards that
#   close without it are not touched. 0 = off. Lines: "escapes: ..." in route<i>.log.
# route_plan.txt in the run folder (optional): net order, preferred layers, corridors and boxes to avoid, as order and
#   prices in every step, never blocks (format: head of eplan.py). Without the file nothing changes.
# FLOW=<prices>: the --flow values K:CAP:KVIA:PAR for the improve step (default: the router's own, 10:60:30:0.25).
# FLOW_FROM_START=1: price the planned current in every pass too. Wins a little more loss on a board that routes
#   easily; on a tight board it leaves more nets open (nets that fail are retried without the flow prices). Off by default.
# KEEP=<routes.json | 1>: pass 1 lays the loose routes of that earlier result again wherever they still fit and still
#   join their net (1 = this run's own last result, rt.routes.json); only the rest is routed. For a small change.
# KEEP_DROP=NET,NET (layout.sh route --keep --drop=NET,NET): the kept routes of these nets are thrown away.
HERE=$(cd "$(dirname "$0")" && pwd); . "$HERE/../env.sh"
: "${EROUTE_OPTS=$EROUTE_OPTS_DEFAULT}"
: "${EROUTE_RRR=1}"; : "${EROUTE_ESC=1}"; export EROUTE_RRR EROUTE_ESC
D=$(cd "$1" && pwd) || exit 1; cd "$D"; [ -f cu.kicad_pcb ] || { echo "no cu.kicad_pcb: run layout.sh place first"; exit 1; }
KP=""; DROP=(); [ -n "$KEEP_DROP" ] && DROP=("--drop=$KEEP_DROP"); if [ -n "$KEEP" ]; then [ "$KEEP" = 1 ] && KEEP=$D/rt.routes.json
  if [ -f "$KEEP" ]; then cp "$KEEP" keep.routes.json; KP="--keep=$D/keep.routes.json"; else echo "no earlier routes $KEEP: routing from nothing"; fi; fi
if [ -n "$KEEP_DROP" ]; then      # a mistyped net name stops here, before the last result is removed
  python3 -c "
import sys, json; sys.path.insert(0, sys.argv[1]); from eroute import drop_nets
drop_nets({p['net'] for p in json.load(open('cu.e.json'))['pads'] if p.get('net')}, sys.argv[2])" "$HERE" "$KEEP_DROP" || exit 1; fi
rm -f r[0-9]*.routes.json ri.* rk.* rq0.* rq.* rt.*; TAPS=""; [ -s routes.txt ] && TAPS="--taps=$D/routes.txt"
SK=""; [ -n "$ROUTE_SKIP" ] && SK="--skip=$ROUTE_SKIP"
FL="--flow=cu.jmap.npz${FLOW:+:$FLOW}"; FS=""; [ "$FLOW_FROM_START" = 1 ] && [ -f cu.jmap.npz ] && FS=$FL
python3 $HERE/eroute.py . cu r1 $TAPS --power $KP "${DROP[@]}" $SK $EROUTE_OPTS $FS > route1.log 2>&1 || { [ -f r1.routes.json ] || { echo "pass 1 failed:"; tail -3 route1.log; exit 1; }; }
grep -h "^taps\|^power pass\|^pairs\|^  pair .*: \(coupled\|not coupled\|power\)\|^kept\|^  one signal\|^  dropped\|^  not kept\|^escapes\|^  rrr: done\|^RRR GUARD\|^routed\|^  open\|^DRC" route1.log
for i in $(seq 2 ${2:-4}); do
  grep -q "unconnected 0$" route$((i-1)).log && break
  # two passes in a row that leave the same nets open and the same DRC line: a further pass rarely changes it
  if [ $i -gt 2 ] && [ "${STALL_STOP:-1}" != 0 ] && [ "$(grep -h '^  open\|^DRC' route$((i-1)).log)" = "$(grep -h '^  open\|^DRC' route$((i-2)).log)" ]; then
    echo "passes $((i-2)) and $((i-1)) left the same nets open: no further pass (STALL_STOP=0 runs them all)"; break; fi
  python3 $HERE/eroute.py . cu r$i --routes=r$((i-1)).routes.json --fills=r$((i-1)).e.json --reopen=r$((i-1)).drc.json $EROUTE_OPTS $FS > route$i.log 2>&1
  grep -h "^  reopen\|^escapes\|^  rrr: done\|^RRR GUARD\|^routed\|^  open\|^DRC" route$i.log
done
L=$(ls r[0-9]*.routes.json | sort -V | tail -1); L=${L%.routes.json}
# improve and quiet: only a result KiCad finds no worse replaces the board before
stat() { python3 -c "
import json,sys
d=json.load(open(sys.argv[1])); print(len(d.get('unconnected_items',[])), sum(1 for v in d['violations'] if v['severity']=='error'))" "$1" 2>/dev/null || echo "999 999"; }
take() {   # take <step name> <new board> <kept-as name>: L moves on when KiCad finds the new board no worse
  read u0 e0 <<< "$(stat $L.drc.json)"; read u1 e1 <<< "$(stat $2.drc.json)"
  if [ -f $2.kicad_pcb ] && [ "$u1" -le "$u0" ] && [ "$e1" -le "$e0" ]; then
    for x in kicad_pcb drc.json e.json routes.json; do cp $2.$x $3.$x; done; L=$3
    echo "$1: taken (unconnected $u0 -> $u1, DRC errors $e0 -> $e1)"; return 0
  else echo "$1: not taken (unconnected $u0 -> $u1, DRC errors $e0 -> $e1); the board before stands"; return 1; fi; }
if [ "${IMPROVE:-1}" != 0 ] && [ -f cu.jmap.npz ]; then
  for k in $(seq 1 ${IMPROVE:-1}); do
    python3 $HERE/eroute.py . cu ri --routes=$L.routes.json --fills=$L.e.json $EROUTE_OPTS $IMPROVE_OPTS $FL --improve > improve.log 2>&1
    grep -h "^improve: [0-9]" improve.log
    take improve ri rk || break
  done
elif [ "${IMPROVE:-1}" != 0 ]; then echo "improve: skipped, no cu.jmap.npz (made by layout.sh place)"; fi
if [ "${RETREE:-1}" != 0 ]; then     # nets with three or more routes drawn again as one tree (RETREE=0 or --no-retree skips)
  RF=""; [ -f cu.jmap.npz ] && RF=$FL
  python3 $HERE/eroute.py . cu rw0 --routes=$L.routes.json --fills=$L.e.json $EROUTE_OPTS $IMPROVE_OPTS $LOOK_OPTS $RF --retree > retree.log 2>&1
  grep -h "^retree: [0-9]" retree.log
  take retree rw0 rw
fi
if [ "${QUIET:-1}" != 0 ] && [ -n "$QUIET_AGG" ] && [ -n "$QUIET_NETS" ]; then
  QF=""; [ -f cu.jmap.npz ] && QF=$FL
  python3 $HERE/eroute.py . cu rq0 --routes=$L.routes.json --fills=$L.e.json $EROUTE_OPTS $IMPROVE_OPTS $LOOK_OPTS $QF "--quiet=$QUIET_AGG;;$QUIET_NETS" > quiet.log 2>&1
  grep -h "^quiet: [0-9]" quiet.log
  take quiet rq0 rq
fi
python3 $HERE/etidy.py cu.e.json $L.e.json $L.routes.json rt.routes.json && bash $HERE/eapply.sh . cu rt.routes.json rt | tail -1

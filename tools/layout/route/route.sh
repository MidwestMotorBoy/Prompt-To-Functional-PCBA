#!/bin/bash
# route.sh <run dir> [last pass, default 4]    full route of <run>/cu.kicad_pcb (made by layout.sh place):
#   pass 1: Kelvin taps and joins (<run>/routes.txt), power pieces with wide pinned tracks (terms.json), then every
#           signal (plane nets ROUTE_SKIP left to pass 2);
#   pass 2..: every net again, plane nets included, starting from the routes before and with all pours as KiCad
#           filled them after the pass before (--fills).
# Stops early when KiCad reports nothing unconnected. Results r1, r2, ... (.kicad_pcb, .drc.json, .e.json,
# .routes.json, route<i>.log), then rt: the last pass with rip-up stubs trimmed (etidy.py). rt.kicad_pcb is the result.
# EROUTE_OPTS: router options for every pass (default board.sh EROUTE_OPTS_DEFAULT).
HERE=$(cd "$(dirname "$0")" && pwd); . "$HERE/../env.sh"
: "${EROUTE_OPTS=$EROUTE_OPTS_DEFAULT}"
D=$(cd "$1" && pwd) || exit 1; cd "$D"; [ -f cu.kicad_pcb ] || { echo "no cu.kicad_pcb: run layout.sh place first"; exit 1; }
rm -f r[0-9]*.routes.json rt.*; TAPS=""; [ -s routes.txt ] && TAPS="--taps=$D/routes.txt"
SK=""; [ -n "$ROUTE_SKIP" ] && SK="--skip=$ROUTE_SKIP"
python3 $HERE/eroute.py . cu r1 $TAPS --power $SK $EROUTE_OPTS > route1.log 2>&1
grep -h "^taps\|^power pass\|^routed\|^  open\|^DRC" route1.log
for i in $(seq 2 ${2:-4}); do
  grep -q "unconnected 0$" route$((i-1)).log && break
  python3 $HERE/eroute.py . cu r$i --routes=r$((i-1)).routes.json --fills=r$((i-1)).e.json $EROUTE_OPTS > route$i.log 2>&1
  grep -h "^routed\|^  open\|^DRC" route$i.log
done
L=$(ls r[0-9]*.routes.json | sort -V | tail -1); L=${L%.routes.json}
python3 $HERE/etidy.py cu.e.json $L.e.json $L.routes.json rt.routes.json && bash $HERE/eapply.sh . cu rt.routes.json rt | tail -1

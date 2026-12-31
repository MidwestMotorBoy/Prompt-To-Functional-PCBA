#!/bin/bash
# rebuild.sh <run name> [out dir]: sensor.kicad_pcb from its text inputs (moves.txt, copper.txt, plan.env, ../labels.json).
# Needs Docker (kicad/kicad:10.0) and `pip install -r tools/layout/requirements.txt`. First, after a circuit change:
# SYMBOL_DIRS=<KiCad symbols> ../build.sh && ../make_start_board.sh. Runs go to $LAYOUT_RUNS. About 5 minutes.
# HEAVY=<wrapper> may hold a queue command that the two heavy steps are run through.
set -e
[ -n "$1" ] || { sed -n 2,5p "$0"; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd); N=$1
export LAYOUT_BOARD=sensor LAYOUT_RUNS=${LAYOUT_RUNS:-$HOME/layout-runs/sensor}; mkdir -p "$LAYOUT_RUNS"
L=$REPO/tools/layout/layout.sh; R=$LAYOUT_RUNS/$N; OUT=${2:-$R/out}; mkdir -p "$OUT"
$L init $N "$HERE"
$L place $N "$HERE/moves.txt"
$HEAVY $L route $N
$HEAVY $L clean $N
$L rules $N clean || true        # one soft rule fails (esd_path J601 > D601, 2.55 mm for 2 mm): see the README
# labels last, on the cleaned board; refcheck.py hides references that would name a neighbour and checks the function texts
python3 "$REPO/tools/fab/labels.py" "$R/clean.kicad_pcb" "$HERE/../labels.json" "$OUT/lab0.kicad_pcb"
cp "$REPO/tools/fab/refcheck.py" "$HERE/../labels.json" "$OUT/"
for e in pro dru; do cp "$R/clean.kicad_$e" "$OUT/lab0.kicad_$e"; done
K="docker run --rm -u 0 -v $OUT:/w -w /w kicad/kicad:10.0 sh -c"
$K "python3 refcheck.py lab0.kicad_pcb labels.json sensor.kicad_pcb && rm -f lab0.* refcheck.py labels.json"
for e in pro dru; do cp "$R/clean.kicad_$e" "$OUT/sensor.kicad_$e"; done
$K "kicad-cli pcb drc --refill-zones --severity-error --exit-code-violations -o drc.rpt sensor.kicad_pcb
kicad-cli pcb export pdf --mode-single --exclude-value --sketch-pads-on-fab-layers --layers F.Fab,Edge.Cuts --black-and-white -o sensor-assembly.pdf sensor.kicad_pcb
kicad-cli pcb render --side top --width 2400 --height 1650 -o top.png sensor.kicad_pcb
kicad-cli pcb render --side bottom --width 2400 --height 1650 -o bottom.png sensor.kicad_pcb; chmod -R a+rwX ."
echo "board, assembly drawing (every reference on its part) and pictures: $OUT"

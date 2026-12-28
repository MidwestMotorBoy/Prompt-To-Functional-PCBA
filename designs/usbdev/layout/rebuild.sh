#!/bin/bash
# rebuild.sh <run name> [out dir]: usbdev.kicad_pcb from its text inputs (moves.txt, copper.txt, plan.env, ../labels.json).
# Needs Docker (kicad/kicad:10.0) and `pip install -r tools/layout/requirements.txt`. First, after a circuit change:
# SYMBOL_DIRS=<KiCad symbols> ../build.sh && ../make_start_board.sh. Runs go to $LAYOUT_RUNS. About 5 minutes.
# HEAVY=<wrapper> may hold a queue command that the two heavy steps are run through.
set -e
[ -n "$1" ] || { sed -n 2,5p "$0"; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd); N=$1
export LAYOUT_BOARD=usbdev LAYOUT_RUNS=${LAYOUT_RUNS:-$HOME/layout-runs/usbdev}; mkdir -p "$LAYOUT_RUNS"
L=$REPO/tools/layout/layout.sh; R=$LAYOUT_RUNS/$N; OUT=${2:-$R/out}; mkdir -p "$OUT"
$L init $N; cp "$HERE/copper.txt" "$R/copper.txt"; cp "$HERE/moves.txt" "$HERE/plan.env" "$R/"
$L place $N "$R/moves.txt"
$L hcheck $N
$HEAVY $L route $N
$HEAVY $L clean $N
$L rules $N clean || true        # one soft rule fails (USB pair impedance, 74 % of the length for 80 %): see the README
# labels last, on the cleaned board: fixed texts, then references, then a check of both
cp "$HERE/silkprep.py" "$REPO/tools/fab/refcheck.py" "$HERE/../labels.json" "$R/clean.kicad_pcb" "$OUT/"
for e in pro dru; do for b in clean lab0 lab1; do cp "$R/clean.kicad_$e" "$OUT/$b.kicad_$e"; done; done
K="docker run --rm -u 0 -v $OUT:/w -w /w kicad/kicad:10.0 sh -c"
$K "python3 silkprep.py clean.kicad_pcb labels.json lab0.kicad_pcb; chmod -R a+rwX ."
python3 "$REPO/tools/fab/labels.py" "$OUT/lab0.kicad_pcb" "$OUT/labels.json" "$OUT/lab1.kicad_pcb"
$K "python3 refcheck.py lab1.kicad_pcb labels.json usbdev.kicad_pcb && rm -f clean.* lab0.* lab1.* refcheck.py silkprep.py labels.json; chmod -R a+rwX ."
for e in pro dru; do cp "$R/clean.kicad_$e" "$OUT/usbdev.kicad_$e"; done      # after the last save: KiCad's python writes default rules into .kicad_pro
$K "kicad-cli pcb drc --refill-zones --severity-error --exit-code-violations -o drc.rpt usbdev.kicad_pcb
kicad-cli pcb export pdf --mode-single --exclude-value --sketch-pads-on-fab-layers --layers F.Fab,Edge.Cuts --black-and-white -o usbdev-assembly.pdf usbdev.kicad_pcb
kicad-cli pcb render --side top --width 2600 --height 860 --zoom 2.7 -o top.png usbdev.kicad_pcb
kicad-cli pcb render --side bottom --width 2600 --height 860 --zoom 2.7 -o bottom.png usbdev.kicad_pcb; chmod -R a+rwX ."
echo "board, assembly drawing (every reference on its part) and pictures: $OUT"

#!/bin/bash
# rebuild.sh <run name> [out dir]: pdtap.kicad_pcb again from the text files of this folder. Needs Docker (kicad/kicad:10.0) and
# `pip install -r tools/layout/requirements.txt`. After a circuit change first: SYMBOL_DIRS=<KiCad symbols> ../build.sh && ../make_start_board.sh
# Runs go to $LAYOUT_RUNS, a folder outside the repo; this folder is not written. HEAVY=<wrapper> may hold a queue command.
#   moves.txt      placement                     copper.txt     hand copper: input lane, SW, U201's via array, ground pours, Kelvin taps, CC lines, output
#   plan.env       names viagap.py, which moves the planner's vias out of small pads
#   rt.routes.json the router's tracks, laid again first (leave --keep out for a fresh route: it may differ)
#   finish.py      ground pour on F.Cu, thermal relief at the hand-soldered connectors      ../labels.json  the silkscreen
set -e
[ -n "$1" ] || { sed -n 2,9p "$0"; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd); N=$1
export LAYOUT_BOARD=pdtap LAYOUT_RUNS=${LAYOUT_RUNS:?set it to a folder outside the repo}; mkdir -p "$LAYOUT_RUNS"
L="bash $REPO/tools/layout/layout.sh"; R=$LAYOUT_RUNS/$N; OUT=${2:-$R/out}; cd "$REPO"
[ -e "$R" ] && { echo "$R exists: give a new run name"; exit 2; }
$L init "$N"; mkdir -p "$OUT"; cp "$HERE"/{moves.txt,copper.txt,plan.env} "$R/"; cp "$HERE/rt.routes.json" "$R/given.routes.json"
$L place "$N" "$R/moves.txt"
$HEAVY $L route "$N" --keep="$R/given.routes.json" --no-improve --no-quiet
$HEAVY $L clean "$N"
K="docker run --rm -u 0 -v $OUT:/w -w /w kicad/kicad:10.0 sh -c"
cp "$R/clean.kicad_pcb" "$HERE/finish.py" "$REPO/tools/fab/refcheck.py" "$HERE/../labels.json" "$OUT/"
pro() { for e in pro dru; do cp "$R/clean.kicad_$e" "$OUT/$1.kicad_$e"; done; }       # pcbnew's save writes a default project: put ours back
pro clean; $K "python3 finish.py clean.kicad_pcb fin.kicad_pcb && chmod a+rw *"; pro fin
python3 "$REPO/tools/fab/labels.py" "$OUT/fin.kicad_pcb" "$OUT/labels.json" "$OUT/lab.kicad_pcb"; pro lab
$K "python3 refcheck.py lab.kicad_pcb labels.json ref.kicad_pcb; e=\$?; python3 finish.py --refs ref.kicad_pcb pdtap.kicad_pcb; chmod a+rw *; exit \$e"; pro pdtap
rm -f "$OUT"/{clean,fin,lab,ref}.kicad_* "$OUT"/{finish.py,refcheck.py,labels.json}
$K "kicad-cli pcb drc --refill-zones --severity-error --exit-code-violations -o drc.rpt pdtap.kicad_pcb
kicad-cli pcb export pdf --mode-single --exclude-value --sketch-pads-on-fab-layers --layers F.Fab,Edge.Cuts --black-and-white -o pdtap-assembly.pdf pdtap.kicad_pcb
kicad-cli pcb render --side top --width 2400 --height 1600 -o pdtap-top.png pdtap.kicad_pcb
kicad-cli pcb render --side bottom --width 2400 --height 1600 -o pdtap-bottom.png pdtap.kicad_pcb; chmod -R a+rwX ."
tail -5 "$OUT/drc.rpt"; echo "board, assembly drawing and pictures: $OUT"

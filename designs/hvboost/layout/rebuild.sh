#!/bin/bash
# rebuild.sh <run folder outside the repo>: hvboost.kicad_pcb from the text files in this folder (Docker with kicad/kicad:10.0; 15-40 min).
# Inputs here: moves.txt, copper.txt, plan.env (names viagap.py), keep.routes.json (signal tracks of the last run, laid again as they were;
# delete it for a fresh route), finish.py, hvlinks.py, refcheck.py; ../labels.json. There is no routes.txt: no Kelvin tap needs one, the taps are hand tracks.
set -e
D=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$D/../../.." && pwd); cd "$REPO"
export LAYOUT_RUNS=${1:?run folder}; mkdir -p "$LAYOUT_RUNS"; LAYOUT_RUNS=$(cd "$LAYOUT_RUNS" && pwd)
export LAYOUT_BOARD=hvboost; L=tools/layout/layout.sh; R=$LAYOUT_RUNS/rebuild; K=${KICAD_PY_IMAGE:-kicad/kicad:10.0}
# circuit and start board, only when the circuit changed: SYMBOL_DIRS=<symbols> bash designs/hvboost/build.sh; bash designs/hvboost/make_board.sh
$L init rebuild
cp "$D/copper.txt" "$R/copper.txt"
$L place rebuild "$D/moves.txt"
if [ -f "$D/keep.routes.json" ]; then $L route rebuild --keep="$D/keep.routes.json"; else $L route rebuild; fi
$L clean rebuild
$L grade rebuild --hot
F=$R/finish; mkdir -p "$F"; cp "$R/clean.kicad_pcb" "$F/c.kicad_pcb"; cp "$D/finish.py" "$D/hvlinks.py" tools/fab/refcheck.py designs/hvboost/labels.json "$F/"
for e in pro dru; do cp "$R/clean.kicad_$e" "$F/c.kicad_$e"; cp "$R/clean.kicad_$e" "$F/f.kicad_$e"; cp "$R/clean.kicad_$e" "$F/hvboost.kicad_$e"; done
docker run --rm -u 0 -v "$F:/w" -w /w $K sh -c "python3 finish.py c.kicad_pcb f.kicad_pcb; chmod a+rw *"
python3 tools/fab/labels.py "$F/f.kicad_pcb" designs/hvboost/labels.json "$F/l.kicad_pcb"
docker run --rm -u 0 -v "$F:/w" -w /w $K sh -c "python3 refcheck.py l.kicad_pcb labels.json hvboost.kicad_pcb; e=\$?; chmod a+rw *; exit \$e"
for e in pro dru; do cp "$R/clean.kicad_$e" "$F/hvboost.kicad_$e"; done   # the save in refcheck.py writes a default project: put the design rules back
docker run --rm -u 0 -v "$F:/w" -w /w $K sh -c "kicad-cli pcb drc --refill-zones --severity-error --exit-code-violations --format json -o drc.json hvboost.kicad_pcb && python3 hvlinks.py hvboost.kicad_pcb; e=\$?; chmod a+rw *; exit \$e"
python3 tools/review/usecheck.py "$F/hvboost.kicad_pcb" --design designs/hvboost
echo "board: $F/hvboost.kicad_pcb"

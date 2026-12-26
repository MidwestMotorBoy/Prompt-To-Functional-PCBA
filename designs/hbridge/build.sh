#!/bin/bash
# build.sh [outdir]: code -> netlist.json + constraints.json -> intent gate -> KiCad sheets -> sheets' netlist must equal the code's -> ERC + PDF
# needs SYMBOL_DIRS (KiCad symbols folder; this design's own symbols/ is added here) and Docker with kicad/kicad:10.0
set -e
cd "$(dirname "$0")"; OUT=${1:-out}; S=../../spikes
export SYMBOL_DIRS=${SYMBOL_DIRS:?set SYMBOL_DIRS to the KiCad symbol folder}:$PWD/symbols
export PYTHONPATH=$PWD/$S/01-blocks-as-code/design
python3 top.py $OUT
python3 $S/02-seeded-faults/intent_check.py check $OUT limits limitsmap.json $S/01-blocks-as-code/design
# DRAW_KEEP=1 keeps edits made to out/sheets in KiCad (spikes/09-drawer-reconcile)
[ -n "$DRAW_KEEP" ] || rm -rf $OUT/sheets; HERE=$PWD; (cd $S/01-blocks-as-code/design && python3 draw.py $HERE/$OUT $HERE/$OUT/sheets hbridge)
bash $S/01-blocks-as-code/tools/check.sh $OUT/sheets hbridge $OUT/netlist.json
docker run --rm -u 0 -v "$PWD/$OUT/sheets":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "kicad-cli sch erc --severity-error --format json -o erc.json hbridge.kicad_sch | tail -1; kicad-cli sch export pdf -o hbridge.pdf hbridge.kicad_sch | tail -1; chmod a+rw *"

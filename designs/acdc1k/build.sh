#!/bin/bash
# build.sh [outdir]: code -> netlist.json + constraints.json -> intent gate -> KiCad sheets (sheets/build_sheets.sh) -> sheets' netlist must equal the code's -> ERC + PDF
# needs SYMBOL_DIRS (KiCad symbols folder; this design's own symbols/ is added here) and Docker with kicad/kicad:10.0
set -e
cd "$(dirname "$0")"; OUT=${1:-out}; S=../../spikes
export SYMBOL_DIRS=${SYMBOL_DIRS:?set SYMBOL_DIRS to the KiCad symbol folder}:$PWD/symbols
export PYTHONPATH=$PWD/$S/01-blocks-as-code/design
python3 top.py $OUT
python3 $S/02-seeded-faults/intent_check.py check $OUT limits limitsmap.json $S/01-blocks-as-code/design
# voltage spacing gate (IEC 60664-1; until PR 44 is merged point SPACING at that branch's spacing.py): every net over 30 V sits in a voltage domain of spacing.json that covers its max_v (or is waived)
python3 ${SPACING:-../../tools/spacing/spacing.py} spacing.json --constraints $OUT/constraints.json --check
# the sheets are placed by hand in sheets/*.py (one file per page); this rebuilds them and compares their netlist with netlist.json, then ERC and PDF
bash sheets/build_sheets.sh $OUT

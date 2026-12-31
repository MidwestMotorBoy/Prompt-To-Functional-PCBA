#!/bin/bash
# build.sh: code -> netlist.json + constraints.json -> intent gate -> hand-placed KiCad pages with their checks, ERC and PDF
# needs SYMBOL_DIRS (KiCad symbols folder; this design's own symbols/ is added here) and Docker with kicad/kicad:10.0
set -e
cd "$(dirname "$0")"; OUT=out; S=../../spikes
[ -n "$SYMBOL_DIRS" ] || { [ -d /tmp/kisym ] && SYMBOL_DIRS=/tmp/kisym; }; export SYMBOL_DIRS=${SYMBOL_DIRS:?set SYMBOL_DIRS to the KiCad symbol folder}:$PWD/symbols
export PYTHONPATH=$PWD/$S/01-blocks-as-code/design
python3 top.py $OUT
python3 $S/02-seeded-faults/intent_check.py check $OUT limits limitsmap.json $S/01-blocks-as-code/design
[ -n "$NODRAW" ] || bash ../../tools/schematic/sheets.sh "$PWD"

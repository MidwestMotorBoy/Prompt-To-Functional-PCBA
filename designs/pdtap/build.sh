#!/bin/bash
# build.sh: code -> netlist.json + constraints.json -> intent gate -> readable KiCad pages with their checks, ERC and PDF
# needs SYMBOL_DIRS (KiCad symbols folder; this design's own symbols/ is added here) and Docker with kicad/kicad:10.0
set -e
cd "$(dirname "$0")"; OUT=out; S=../../spikes
export SYMBOL_DIRS=${SYMBOL_DIRS:?set SYMBOL_DIRS to the KiCad symbol folder}:$PWD/symbols
export PYTHONPATH=$PWD/$S/01-blocks-as-code/design
python3 top.py $OUT
python3 $S/02-seeded-faults/intent_check.py check $OUT limits limitsmap.json $S/01-blocks-as-code/design
# the pages are placed by hand in sheets/ (skills/schematic-drawing); wiring, overlaps, readability, KiCad netlist and ERC are checked here
bash ../../tools/schematic/sheets.sh "$PWD"

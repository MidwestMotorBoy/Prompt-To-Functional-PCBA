#!/bin/bash
# rebuild.sh <empty work folder>: circuit files -> start board -> layout, as made 2026-12-28. Needs Docker, SYMBOL_DIRS, about 15 min.
# routes.txt is empty (no hand taps: they are in copper.txt). rt.routes.json is the router's result, for `L route --keep=`.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/../../.." && pwd); W=${1:?work folder}; mkdir -p "$W"; W=$(cd "$W" && pwd); cd "$REPO"
export LAYOUT_RUNS=$W LAYOUT_BOARD=hbridge; L=tools/layout/layout.sh
# only after a circuit change (they rewrite designs/hbridge/out and the pack's template):
# bash designs/hbridge/build.sh; bash designs/hbridge/make_start_board.sh
$L init r; cp "$HERE"/{moves,copper,routes}.txt "$HERE/plan.env" "$W/r/"
$L place r "$W/r/moves.txt"
$L route r
$L clean r
$L grade r --hot --jobs 2
# labels last; refcheck.py hides references that would name a neighbour and fails if a function text is not nearest to its own part
python3 tools/fab/labels.py "$W/r/clean.kicad_pcb" designs/hbridge/labels.json "$W/lab0.kicad_pcb"
cp tools/fab/refcheck.py designs/hbridge/labels.json "$W/"
docker run --rm -u 0 -v "$W":/w -w /w kicad/kicad:10.0 python3 refcheck.py lab0.kicad_pcb labels.json hbridge.kicad_pcb
for e in pro dru; do cp "$W/r/clean.kicad_$e" "$W/hbridge.kicad_$e"; done   # after refcheck.py: KiCad writes a default .kicad_pro on save
docker run --rm -u 0 -v "$W":/w -w /w kicad/kicad:10.0 kicad-cli pcb drc --severity-error --refill-zones --exit-code-violations -o drc.txt hbridge.kicad_pcb
python3 tools/review/usecheck.py "$W/hbridge.kicad_pcb" --design designs/hbridge
tools/fab/make_fab.sh "$W/hbridge.kicad_pcb" designs/hbridge/out/netlist.json "$W/fab" hbridge

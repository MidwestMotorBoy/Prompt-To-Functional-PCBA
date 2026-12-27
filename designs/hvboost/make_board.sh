#!/bin/bash
# make_board.sh [work dir]: the start board of the layout pack (tools/layout/boards/hvboost/template/board.kicad_pcb)
# from out/netlist.json and mech.json: board setup and 4-layer stack-up from the PD Tap template (JLC04161H-7628, 1 oz
# outer, 0.5 oz inner; In1.Cu typed power = GND plane, In2.Cu mixed), outline, holes and fixed connectors from mech.json,
# every other part parked east of the outline (place/park.py), hole-land keep-outs (keepouts.py).
# Run after ./build.sh whenever the circuit or mech.json changes. Needs Docker with kicad/kicad:10.0.
set -e
cd "$(dirname "$0")"; D=$PWD; REPO=$(cd ../.. && pwd); PACK=$REPO/tools/layout/boards/hvboost
W=${1:-$(mktemp -d)}; mkdir -p "$W"
cp $REPO/tools/import/netlist_to_board.py $REPO/tools/layout/place/fpdump.py $REPO/tools/layout/place/apply.py $D/keepouts.py $D/out/netlist.json $D/mech.json "$W/"
cp $REPO/tools/layout/boards/pdtap/template/board.kicad_pcb "$W/settings.kicad_pcb"
K="docker run --rm -u 0 -v $W:/w -w /w ${KICAD_PY_IMAGE:-${KICAD_IMAGE:-kicad/kicad:10.0}} sh -c"
$K "python3 netlist_to_board.py netlist.json mech.json settings.kicad_pcb raw.kicad_pcb 2>&1 | grep -v swig; python3 fpdump.py raw.kicad_pcb dump.json 2>&1 | tail -1; chmod a+rw *"
PLACE_RULES=$PACK/place_rules.json python3 $REPO/tools/layout/place/park.py "$W/dump.json" "$W/park.json"
$K "python3 apply.py raw.kicad_pcb parked.kicad_pcb park.json 2>&1 | grep -v swig | tail -2; python3 keepouts.py parked.kicad_pcb mech.json board.kicad_pcb 2>&1 | grep -v swig; chmod a+rw *"
mkdir -p $PACK/template; cp "$W/board.kicad_pcb" $PACK/template/board.kicad_pcb
echo "start board -> $PACK/template/board.kicad_pcb"

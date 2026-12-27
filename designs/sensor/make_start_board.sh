#!/bin/bash
# make_start_board.sh: the board pack's start board (tools/layout/boards/sensor/template/board.kicad_pcb) from
# out/netlist.json + mech.json: outline, holes and the mechanically fixed connectors placed, every other part parked
# east of the outline at 0 degrees. Board setup, stack-up (JLC04161H-7628) and design rules come from the PD Tap
# template (the settings board). Run after ./build.sh whenever the netlist or mech.json changes. Needs Docker.
set -e
cd "$(dirname "$0")"; REPO=$(cd ../.. && pwd); PACK=$REPO/tools/layout/boards/sensor; T=$(mktemp -d)
cp out/netlist.json mech.json $REPO/tools/import/netlist_to_board.py $REPO/tools/layout/place/{fpdump.py,apply.py,park.py,plib.py} "$T/"
cp $REPO/tools/layout/boards/pdtap/template/board.kicad_pcb "$T/settings.kicad_pcb"
K="docker run --rm -u 0 -v $T:/w -w /w ${KICAD_PY_IMAGE:-${KICAD_IMAGE:-kicad/kicad:10.0}} sh -c"
$K "python3 netlist_to_board.py netlist.json mech.json settings.kicad_pcb first.kicad_pcb 2>&1 | grep -v swig; python3 fpdump.py first.kicad_pcb first.json 2>&1 | grep -v swig"
cp board_extras.py "$T/"
$K "python3 board_extras.py first.kicad_pcb"
PLACE_RULES=$PACK/place_rules.json BOARD_CONSTRAINTS=$PWD/out/constraints.json BOARD_NETLIST=$PWD/out/netlist.json \
  python3 $REPO/tools/layout/place/park.py "$T/first.json" "$T/park.json"
$K "python3 apply.py first.kicad_pcb board.kicad_pcb park.json 2>&1 | grep -v swig; chmod a+rw *"
cp "$T/board.kicad_pcb" "$PACK/template/board.kicad_pcb"; rm -rf "$T"
echo "start board: $PACK/template/board.kicad_pcb"

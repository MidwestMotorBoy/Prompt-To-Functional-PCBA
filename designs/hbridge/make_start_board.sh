#!/bin/bash
# make_start_board.sh [work dir]: the pack's start board (tools/layout/boards/hbridge/template/board.kicad_pcb) from
# out/netlist.json and mech.json: footprints and nets (tools/import/netlist_to_board.py), then every part that is not
# mechanically fixed parked east of the outline at 0 degrees (tools/layout/place/park.py + apply.py).
# Board setup and stack-up come from the settings board: the pack's own template when it exists, else PD Tap's
# (the same JLC04161H-7628 stack). Run build.sh first. Needs Docker with kicad/kicad:10.0.
set -e
cd "$(dirname "$0")"; HERE=$PWD; REPO=$(cd ../.. && pwd); PACK=$REPO/tools/layout/boards/hbridge
W=${1:-$(mktemp -d)}; mkdir -p "$W"
SET=$PACK/template/board.kicad_pcb; [ -f "$SET" ] || SET=$REPO/tools/layout/boards/pdtap/template/board.kicad_pcb
cp "$SET" "$W/settings.kicad_pcb"; cp out/netlist.json mech.json "$W/"
cp $REPO/tools/import/netlist_to_board.py $REPO/tools/layout/route/edump.py $REPO/tools/layout/place/apply.py "$W/"
cp $PACK/template/board.kicad_pro "$W/b0.kicad_pro"; cp $PACK/template/board.kicad_dru "$W/b0.kicad_dru"
run() { docker run --rm -u 0 -v "$W":/w -w /w kicad/kicad:10.0 sh -c "$*; chmod -R a+rw ."; }
run "python3 netlist_to_board.py netlist.json mech.json settings.kicad_pcb b0.kicad_pcb 2>&1 | grep -v swig | tail -8; python3 edump.py b0.kicad_pcb b0.e.json 2>&1 | grep -v swig | tail -1"
PLACE_RULES=$PACK/place_rules.json python3 $REPO/tools/layout/place/park.py "$W/b0.e.json" "$W/park.json"
cp "$W/b0.kicad_pro" "$W/board.kicad_pro"; cp "$W/b0.kicad_dru" "$W/board.kicad_dru"
run "python3 apply.py b0.kicad_pcb board.kicad_pcb park.json 2>&1 | grep -v swig | tail -3"
# ground pins that a person solders (CAN, encoder and SWD connectors, the clip hole) join planes and pours by four 0.5 mm spokes
cat > "$W/relief.py" <<'E'
import pcbnew
b = pcbnew.LoadBoard("board.kicad_pcb"); n = 0
for f in b.GetFootprints():
    if f.GetReference() in ("J401", "J402", "J403", "J404", "TP1"):
        for p in f.Pads():
            if p.GetNetname() == "GND":
                p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL); p.SetLocalThermalSpokeWidthOverride(pcbnew.FromMM(0.5)); p.SetThermalGap(pcbnew.FromMM(0.3)); n += 1
pcbnew.SaveBoard("board.kicad_pcb", b); print("thermal relief on", n, "hand-soldered ground pins")
E
run "python3 relief.py 2>&1 | grep -v swig"
cp "$W/board.kicad_pcb" $PACK/template/board.kicad_pcb
echo "start board: $PACK/template/board.kicad_pcb (work files in $W)"

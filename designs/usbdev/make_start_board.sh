#!/bin/bash
# make_start_board.sh [work dir]: the pack's start board (tools/layout/boards/usbdev/template/board.kicad_pcb) from
# out/netlist.json and mech.json: footprints and nets (tools/import/netlist_to_board.py), then every part that is not
# mechanically fixed parked east of the outline at 0 degrees (tools/layout/place/park.py + apply.py).
# Board setup and stack-up come from the settings board: the pack's own template when it exists, else PD Tap's
# (the same JLC04161H-7628 stack). Run build.sh first. Needs Docker with kicad/kicad:10.0.
set -e
cd "$(dirname "$0")"; HERE=$PWD; REPO=$(cd ../.. && pwd); PACK=$REPO/tools/layout/boards/usbdev
W=${1:-$(mktemp -d)}; mkdir -p "$W"
SET=$PACK/template/board.kicad_pcb; [ -f "$SET" ] || SET=$REPO/tools/layout/boards/pdtap/template/board.kicad_pcb
cp "$SET" "$W/settings.kicad_pcb"; cp out/netlist.json mech.json "$W/"
cp $REPO/tools/import/netlist_to_board.py $REPO/tools/layout/route/edump.py $REPO/tools/layout/place/apply.py "$W/"
cp $PACK/template/board.kicad_pro "$W/b0.kicad_pro"; cp $PACK/template/board.kicad_dru "$W/b0.kicad_dru"
run() { docker run --rm -u 0 -v "$W":/w -w /w ${KICAD_PY_IMAGE:-${KICAD_IMAGE:-kicad/kicad:10.0}} sh -c "$*; chmod -R a+rw ."; }
run "python3 netlist_to_board.py netlist.json mech.json settings.kicad_pcb b0.kicad_pcb 2>&1 | grep -v swig | tail -8; python3 edump.py b0.kicad_pcb b0.e.json 2>&1 | grep -v swig | tail -1"
PLACE_RULES=$PACK/place_rules.json python3 $REPO/tools/layout/place/park.py "$W/b0.e.json" "$W/park.json"
cp "$W/b0.kicad_pro" "$W/board.kicad_pro"; cp "$W/b0.kicad_dru" "$W/board.kicad_dru"
run "python3 apply.py b0.kicad_pcb board.kicad_pcb park.json 2>&1 | grep -v swig | tail -3"
cat > "$W/relief.py" <<'EOF'
# header pins, all hand-soldered: thermal relief (0.4 mm spokes, 0.25 mm gap) in every pour and plane; everything else stays solid
import pcbnew
b = pcbnew.LoadBoard("board.kicad_pcb"); n = 0
for f in b.GetFootprints():
    if f.GetReference() in ("J301", "J302", "J303"):
        for p in f.Pads():
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL); n += 1
    if f.GetReference() in ("J301", "J302"):               # the plastic is under the board: on top only the pad strip is taken
        for g in [g for g in f.GraphicalItems() if g.GetLayer() == pcbnew.F_CrtYd]: f.Delete(g)
        P = [p.GetPosition() for p in f.Pads()]; M, E = pcbnew.FromMM(1.1), pcbnew.FromMM(0.8); r = pcbnew.PCB_SHAPE(f, pcbnew.SHAPE_T_RECT)
        r.SetLayer(pcbnew.F_CrtYd); r.SetWidth(pcbnew.FromMM(0.05)); f.Add(r)
        r.SetStart(pcbnew.VECTOR2I(min(p.x for p in P) - E, min(p.y for p in P) - M)); r.SetEnd(pcbnew.VECTOR2I(max(p.x for p in P) + E, max(p.y for p in P) + M))
b.Save("board.kicad_pcb")
t = open("board.kicad_pcb", encoding="utf-8").read()      # KiCad 10's python cannot set the spoke width and gap of a pad
assert t.count("(zone_connect 1)") == n, (t.count("(zone_connect 1)"), n)
open("board.kicad_pcb", "w", encoding="utf-8").write(t.replace("(zone_connect 1)", "(zone_connect 1)\n\t\t\t(thermal_bridge_width 0.4)\n\t\t\t(thermal_gap 0.25)"))
pcbnew.LoadBoard("board.kicad_pcb"); print("thermal relief set on", n, "header pads")
EOF
run "python3 relief.py 2>&1 | grep -v swig | tail -2"
cp "$W/board.kicad_pcb" $PACK/template/board.kicad_pcb
echo "start board: $PACK/template/board.kicad_pcb (work files in $W)"

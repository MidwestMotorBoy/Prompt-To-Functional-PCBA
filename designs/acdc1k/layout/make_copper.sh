#!/bin/bash
# make_copper.sh <work dir>: netlist + placement + copper.py -> <work dir>/cu.kicad_pcb with rules, filled zones and KiCad's DRC report. The work dir holds raw.kicad_pcb/.kicad_pro/dump.json (make_raw.sh).
set -e
cd "$(dirname "$0")/.."; W=$1; SP=${SPACING:-../../tools/spacing/spacing.py}
cp layout/copper.py layout/placement.json layout/ground_vias.json "$W/"; cp "$W/raw.kicad_pro" "$W/cu.kicad_pro"
printf '(version 1)\n(rule "Pad hole spacing"\n\t(constraint hole_to_hole (min 0.45mm))\n\t(condition "(A.Type == '"'Pad'"' && A.Hole_Size_X >= 0.5mm) || (B.Type == '"'Pad'"' && B.Hole_Size_X >= 0.5mm)"))\n' > "$W/cu.kicad_dru"
python3 $SP spacing.json --constraints out/constraints.json --pro "$W/cu.kicad_pro" --dru "$W/cu.kicad_dru" | tail -1
python3 layout/rules.py "$W/cu.kicad_pro" "$W/cu.kicad_dru" layout/sides.json; cp "$W/cu.kicad_pro" "$W/keep.pro"
docker run --rm -u 0 -v "$W":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "python3 copper.py raw.kicad_pcb placement.json cu.kicad_pcb 2>&1 | grep -v swig; cp keep.pro cu.kicad_pro; kicad-cli pcb drc --refill-zones --save-board --severity-all --format json -o drc.json cu.kicad_pcb | tail -2; cp keep.pro cu.kicad_pro; chmod a+rw *"

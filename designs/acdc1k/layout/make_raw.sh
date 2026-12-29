#!/bin/bash
# make_raw.sh <work dir>: the empty start board of the main board (raw.kicad_pcb, dump.json) from out/netlist.json and mech.json. 4 layers, 2 oz outer and 1 oz inner copper; run after build.sh.
set -e
cd "$(dirname "$0")/.."; R=../..; W=$1; mkdir -p "$W/fp"; cp -r acdc1k.pretty "$W/fp/" 2>/dev/null || true
cp $R/tools/import/netlist_to_board.py $R/tools/layout/place/fpdump.py $R/tools/copper/cu_dump.py $R/tools/copper/sx.py out/netlist.json mech.json "$W/"
sed 's/(thickness 0.035)/(thickness 0.070)/; s/(thickness 0.0152)/(thickness 0.035)/; s/(thickness 1.065)/(thickness 1.0)/' $R/tools/layout/boards/pdtap/template/board.kicad_pcb > "$W/settings.kicad_pcb"
docker run --rm -u 0 -v "$W":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "python3 netlist_to_board.py netlist.json mech.json settings.kicad_pcb raw.kicad_pcb --fplib=/usr/share/kicad/footprints:/w/fp 2>&1 | grep -v swig | tail -1; python3 fpdump.py raw.kicad_pcb dump.json 2>&1 | tail -1; chmod -R a+rw ."

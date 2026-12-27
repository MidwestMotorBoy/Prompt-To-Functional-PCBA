#!/bin/bash
# make_fab.sh <board.kicad_pcb> <netlist.json> <outdir> [name]
# Fab package for JLCPCB from one saved board: pre-fab gate (DRC on a refilled copy, board pads against the code
# netlist), gerbers + drill (zipped), BOM and CPL built from the board's position file and the netlist's LCSC / MPN
# fields, and ORDER-NOTES.md with the board file's hash. It makes files only: it never contacts a fab, and nobody
# but the owner places an order. Needs Docker with kicad/kicad:10.0 (the .kicad_pro / .kicad_dru beside the board are used).
set -e
PCB=$(readlink -f "$1"); NL=$(readlink -f "$2"); OUT=$(mkdir -p "$3" && cd "$3" && pwd); NAME=${4:-$(basename "$PCB" .kicad_pcb)}
HERE=$(cd "$(dirname "$0")" && pwd); W=$OUT/work; rm -rf "$W" "$OUT/gerbers"; mkdir -p "$W" "$OUT/gerbers"
for e in kicad_pcb kicad_pro kicad_dru; do [ -f "${PCB%.kicad_pcb}.$e" ] && cp "${PCB%.kicad_pcb}.$e" "$W/$NAME.$e"; done
cp "$HERE/../layout/route/edump.py" "$W/"
LAYERS=$(grep -oE '\([0-9]+ "(F|In[0-9]+|B)\.Cu"' "$PCB" | grep -oE '(F|In[0-9]+|B)\.Cu' | tr '\n' ',')
docker run --rm -u 0 -v "$W":/w -v "$OUT":/o -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "
  kicad-cli pcb drc --refill-zones --schematic-parity=false --severity-all --format json -o drc.json $NAME.kicad_pcb >/dev/null 2>&1 || kicad-cli pcb drc --refill-zones --severity-all --format json -o drc.json $NAME.kicad_pcb >/dev/null 2>&1
  python3 edump.py $NAME.kicad_pcb board.e.json 2>&1 | grep -v swig | tail -1
  kicad-cli pcb export gerbers -o /o/gerbers/ --layers ${LAYERS}F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts $NAME.kicad_pcb | tail -1
  kicad-cli pcb export drill -o /o/gerbers/ --format excellon --excellon-units mm --excellon-separate-th $NAME.kicad_pcb | tail -1
  kicad-cli pcb export pos -o pos.csv --format csv --units mm --side both $NAME.kicad_pcb | tail -1
  kicad-cli pcb render --side top --width 2000 --height 1300 -o /o/$NAME-top.png $NAME.kicad_pcb | tail -1
  chmod -R a+rwX /w /o"
python3 "$HERE/bom_cpl.py" "$W" "$NL" "$OUT" "$NAME" "$PCB"
(cd "$OUT" && rm -f "$NAME-gerbers.zip" && python3 -c "
import zipfile, os, sys
z = zipfile.ZipFile('$NAME-gerbers.zip', 'w', zipfile.ZIP_DEFLATED)
for f in sorted(os.listdir('gerbers')): z.write(os.path.join('gerbers', f), f.replace(' ', '_'))
print('$NAME-gerbers.zip:', len(z.namelist()), 'files')")
# Sourcing gate (tools/sourcing): stock, part class, sold-out history, wrong codes and an assembly-fee estimate, offline.
# Skipped with a note when the catalogue snapshot has not been fetched (tools/sourcing/fetch_data.sh).
if [ -f "${SOURCING_DATA:-$HOME/.cache/pcb-sourcing}/parts.db" ]; then
  python3 "$HERE/../sourcing/gate.py" "$NL" --out "$OUT" --name "$NAME" --boards "${BOARDS:-5}" || echo "sourcing gate FAIL: read $OUT/sourcing.md before ordering"
else echo "sourcing gate skipped: run tools/sourcing/fetch_data.sh first"; fi

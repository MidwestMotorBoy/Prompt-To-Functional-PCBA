#!/bin/bash
# rebuild.sh [run name]: the layout of this folder again, from its text files. Needs Docker with kicad/kicad:10.0.
# LAYOUT_RUNS = a folder outside the repo for the runs. Writes <run>/usbhub.kicad_pcb and leaves this folder alone.
#   moves.txt        placement                      gen_copper.py + ground.txt -> copper.txt (pairs, power lanes, ground vias)
#   rt.routes.json   the router's last tracks, laid again first (drop --keep for a fresh route: it may differ)
#   finish.py        thermal relief at the connector legs, two small copper edits      ../labels.json  the silkscreen
#   refcheck.py      hides a reference that stands nearer to another part (from designs/sensor)
set -e
H=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$H/../../.." && pwd); R=${1:-rebuild}
export LAYOUT_BOARD=usbhub LAYOUT_RUNS=${LAYOUT_RUNS:?set it to a folder outside the repo}
L="bash $REPO/tools/layout/layout.sh"; W=$LAYOUT_RUNS/$R; HEAVY=${HEAVY:-}
cd "$REPO"; $L init "$R"
python3 "$H/gen_copper.py" > "$W/copper.txt"; cp "$H/moves.txt" "$W/moves.txt"; cp "$H/rt.routes.json" "$W/given.routes.json"
$L place "$R" "$W/moves.txt"
$HEAVY $L route "$R" --keep="$W/given.routes.json"
$HEAVY $L clean "$R"
cp "$H/finish.py" "$W/"
docker run --rm -u 0 -v "$W":/w -w /w kicad/kicad:10.0 sh -c "python3 finish.py clean.kicad_pcb finish.kicad_pcb; chmod a+rw finish.kicad_pcb"
cp "$W/clean.kicad_pro" "$W/finish.kicad_pro"
python3 tools/fab/labels.py "$W/finish.kicad_pcb" "$H/../labels.json" "$W/labels.kicad_pcb"
cp "$H/refcheck.py" "$H/../labels.json" "$W/"; cp "$W/clean.kicad_pro" "$W/labels.kicad_pro"
docker run --rm -u 0 -v "$W":/w -w /w kicad/kicad:10.0 sh -c "python3 refcheck.py labels.kicad_pcb labels.json usbhub.kicad_pcb; e=\$?; chmod a+rw usbhub.kicad_pcb; exit \$e"
for e in pro dru; do cp "$W/clean.kicad_$e" "$W/usbhub.kicad_$e"; done
docker run --rm -u 0 -v "$W":/w -w /w kicad/kicad:10.0 sh -c "kicad-cli pcb drc --refill-zones --severity-all --format json -o usbhub.drc.json usbhub.kicad_pcb"

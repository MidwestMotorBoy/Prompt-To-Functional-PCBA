#!/bin/bash
# heat.sh [ambient C] [h W/m2K]: 3-D temperature of the finished board at full load, 42 and 56 V in, cores included (tools/planar/heat3d.py). About 1 min.
set -e
cd "$(dirname "$0")"; R=$(cd ../../.. && pwd); T=$(mktemp -d); chmod 777 "$T"; TA=${1:-25}; H=${2:-13.7}
cp planarllc8.kicad_pcb $R/tools/planar/copper_dump.py "$T/"
docker run --rm -u 0 -v "$T":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c 'python3 copper_dump.py planarllc8.kicad_pcb copper.json 2>&1 | grep -v -i swig; chmod a+rw *'
python3 heat_job.py "$T"
for v in 42 56; do ( python3 $R/tools/planar/heat3d.py "$T/copper.json" "$T/job$v.json" --ta=$TA --h=$H --json=heat$v.json --png=pics/heat$v.png > "$T/$v.txt" 2>&1 || echo failed >> "$T/$v.txt" ) & done; wait
for v in 42 56; do echo "== $v V in, 10 A out, $TA C, h $H"; cat "$T/$v.txt"; done
[ -z "$KEEP" ] || cp "$T"/*.json "$KEEP"/; rm -rf "$T"

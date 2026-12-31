#!/bin/bash
# build.sh: geom.py -> KiCad board -> design rule check -> pictures. Needs shapely, matplotlib and Docker.
set -e; cd "$(dirname "$0")"; python3 geom.py; mkdir -p out; chmod 777 out
docker run --rm -u 0 -v "$PWD":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c 'python3 make_board.py geom.json out/xfmr.kicad_pcb 2>&1 | grep -vi swig; kicad-cli pcb drc --severity-all --format json -o out/drc.json out/xfmr.kicad_pcb | tail -2
kicad-cli pcb render -o out/top.png --side top -w 1100 -h 2200 --background opaque out/xfmr.kicad_pcb | tail -1; chmod -R a+rw out'
python3 -c "
import json,collections; d=json.load(open('out/drc.json')); print('DRC', collections.Counter((v['severity'],v['type']) for v in d['violations']), 'unconnected', len(d['unconnected_items']))"

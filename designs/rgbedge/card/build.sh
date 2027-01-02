#!/bin/bash
# build.sh: the gold card's board file, KiCad's rule check, gerbers and two pictures. Needs Docker.
set -e; cd "$(dirname "$0")"; T=$(mktemp -d); chmod 777 "$T"; cp make_card.py "$T"; echo '{"board":{"design_settings":{"rules":{"min_clearance":0.1524,"min_copper_edge_clearance":0.381,"min_through_hole_diameter":0.254,"min_via_annular_width":0.127}}},"meta":{"filename":"p.kicad_pro","version":3}}' > "$T/p.kicad_pro"
docker run --rm -u 0 -v "$T":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "python3 make_card.py rgbcard.kicad_pcb 2>&1 | grep -v -i swig; cp p.kicad_pro rgbcard.kicad_pro; kicad-cli pcb drc --severity-all --format json -o drc.json rgbcard.kicad_pcb | tail -1
mkdir g; kicad-cli pcb export gerbers -o g/ -l F.Cu,B.Cu,F.Mask,B.Mask,Edge.Cuts rgbcard.kicad_pcb >/dev/null; kicad-cli pcb export drill -o g/ rgbcard.kicad_pcb >/dev/null
kicad-cli pcb render --side top -w 1200 -h 700 --zoom 1 --quality basic -o card.png rgbcard.kicad_pcb >/dev/null 2>&1; chmod -R a+rw /w"
(cd "$T/g" && zip -q ../rgbcard-gerbers.zip *); cp "$T"/rgbcard.kicad_pcb "$T"/rgbcard-gerbers.zip "$T"/card.png .
python3 -c "
import json,sys,collections; d=json.load(open('$T/drc.json')); print('DRC', collections.Counter((v['severity'],v['type'],v['description'][-60:]) for v in d['violations']), 'open', len(d['unconnected_items']))"; rm -rf "$T"

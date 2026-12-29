#!/bin/bash
# make_board.sh: netlist + make_board.py -> planarbuck.kicad_pcb, then KiCad's rule check. Needs Docker with kicad/kicad:10.0. Run ../build.sh first.
set -e
cd "$(dirname "$0")"; R=$(cd ../../.. && pwd); T=$(mktemp -d); chmod 777 "$T"
cp ../out/netlist.json make_board.py $R/tools/import/netlist_to_board.py $R/tools/planar/copper_items.py "$T/"; cp -r ../planarbuck.pretty "$T/"
S=$R/tools/layout/boards/sensor/template
# settings from the sensor board (4 layers, 1.6 mm), copper changed to 2 oz outside and 1 oz inside
python3 - $S/board.kicad_pcb "$T/settings.kicad_pcb" <<'P'
import sys,re
s=open(sys.argv[1]).read(); s=s.replace("(thickness 0.035)","(thickness 0.07)").replace("(thickness 0.0152)","(thickness 0.035)").replace("(thickness 1.065)","(thickness 0.95)")
open(sys.argv[2],"w").write(s)
P
cp $S/board.kicad_pro "$T/planarbuck.kicad_pro"; cp planarbuck.kicad_dru "$T/planarbuck.kicad_dru"
python3 - "$T/planarbuck.kicad_pro" <<'P'
import json,sys
d=json.load(open(sys.argv[1])); r=d["board"]["design_settings"]["rules"]; r["min_clearance"]=0.2; r["min_track_width"]=0.2; r["min_connection"]=0.2
c=[x for x in d["net_settings"]["classes"] if x["name"]=="Default"]; c[0]["clearance"]=0.2; d["net_settings"]["classes"]=c; d["net_settings"]["netclass_patterns"]=[]; d["net_settings"]["netclass_assignments"]=None
json.dump(d,open(sys.argv[1],"w"),indent=1)
P
docker run --rm -u 0 -v "$T":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c '
mkdir /fp; ln -s /usr/share/kicad/footprints/*.pretty /fp/; ln -s /w/planarbuck.pretty /fp/planarbuck.pretty
(python3 make_board.py mech mech.json; python3 netlist_to_board.py netlist.json mech.json settings.kicad_pcb first.kicad_pcb --fplib=/fp
cp planarbuck.kicad_pro keep.pro; cp planarbuck.kicad_dru keep.dru
python3 make_board.py board first.kicad_pcb planarbuck.kicad_pcb) 2>&1 | grep -v -i swig
cp keep.pro planarbuck.kicad_pro; cp keep.dru planarbuck.kicad_dru
kicad-cli pcb drc --severity-all --refill-zones --save-board --format json -o drc.json planarbuck.kicad_pcb | tail -2
python3 copper_items.py planarbuck.kicad_pcb items.json 2>&1 | grep -v -i swig
for s in top bottom; do kicad-cli pcb render --side $s -w 1800 -h 1200 --quality basic -o $s.png planarbuck.kicad_pcb >/dev/null 2>&1; done
for l in F.Cu In1.Cu In2.Cu B.Cu; do kicad-cli pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet -l $l,Edge.Cuts,F.Mask -o $l.svg planarbuck.kicad_pcb >/dev/null 2>&1; done
chmod -R a+rw /w'
cp "$T"/mech.json ..; SC=0; python3 $R/tools/planar/short_check.py "$T/items.json" || SC=1; cp "$T"/planarbuck.kicad_{pcb,pro,dru} "$T"/drc.json .; mkdir -p pics; cp "$T"/*.png "$T"/*.svg pics/; rm -rf "$T"
python3 - <<'P'
import json,collections
d=json.load(open("drc.json")); v=d["violations"]; print("DRC:",collections.Counter((x["severity"],x["type"]) for x in v),"open:",len(d["unconnected_items"]))
bad=[y for y in v if y["type"] in ("courtyards_overlap","via_dangling","silk_overlap","silk_over_copper","silk_edge_clearance","connection_width")]
for x in [y for y in v if y["severity"]=="error"][:25]+d["unconnected_items"][:15]+[y for y in bad if y["severity"]!="error"][:12]: print(x["type"],"|",x["description"][:110],"|"," ; ".join("%s @%.2f,%.2f"%(i["description"][:60],i["pos"]["x"]-126,i["pos"]["y"]-110.5) for i in x["items"]))
P
exit $SC

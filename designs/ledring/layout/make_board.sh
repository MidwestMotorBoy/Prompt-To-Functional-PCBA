#!/bin/bash
# make_board.sh: geometry.py + make_board.py -> ledring.kicad_pcb, KiCad's rule check, pictures. Run ../build.sh first. Needs Docker, python3 with shapely. About 30 s.
set -e
cd "$(dirname "$0")"; R=$(cd ../../.. && pwd); T=$(mktemp -d); chmod 777 "$T"
python3 geometry.py "$T/geo.json"; cp ../out/netlist.json make_board.py "$T/"; cp ledring.kicad_dru "$T/"
python3 - $R/tools/layout/boards/sensor/template/board.kicad_pro "$T/keep.pro" <<'P'
import json,sys
d=json.load(open(sys.argv[1])); r=d["board"]["design_settings"]["rules"]; r.update(min_clearance=0.2,min_track_width=0.2,min_connection=0.2,min_copper_edge_clearance=0.3)
c=[x for x in d["net_settings"]["classes"] if x["name"]=="Default"]; c[0]["clearance"]=0.2; d["net_settings"].update(classes=c,netclass_patterns=[],netclass_assignments=None); d["meta"]["filename"]="ledring.kicad_pro"
json.dump(d,open(sys.argv[2],"w"),indent=1)
P
docker run --rm -u 0 -v "$T":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "
python3 make_board.py netlist.json geo.json ledring.kicad_pcb $* 2>&1 | grep -v -i swig; cp keep.pro ledring.kicad_pro
kicad-cli pcb drc --severity-all --refill-zones --save-board --format json -o drc.json ledring.kicad_pcb | tail -2
(kicad-cli pcb render --use-board-stackup-colors --side top -w 1600 -h 1600 --quality basic -o top.png ledring.kicad_pcb >/dev/null 2>&1 &
for l in F.Cu B.Cu; do kicad-cli pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet -l \$l,Edge.Cuts,F.Mask,F.SilkS -o \$l.svg ledring.kicad_pcb >/dev/null 2>&1; done; wait)
chmod -R a+rw /w"
cp "$T"/ledring.kicad_{pcb,pro} "$T"/drc.json "$T"/geo.json .; cp "$T"/*.png "$T"/*.svg pics/ || true; rm -rf "$T"
python3 - <<'P'
import json,collections
d=json.load(open("drc.json")); v=d["violations"]; print("DRC:",collections.Counter((x["severity"],x["type"]) for x in v),"open:",len(d["unconnected_items"]))
sh=lambda x:print(x["severity"][:4],x["type"],"|",x["description"][-70:],"|"," ; ".join("%s @%.2f,%.2f"%(i["description"][:50],i["pos"]["x"]-150,i["pos"]["y"]-100) for i in x["items"]))
for x in d["unconnected_items"][:12]+[y for y in v if y["severity"]=="error"][:25]: sh(x)
c=collections.Counter()
for x in v:
    if x["severity"]!="error":
        c[x["type"]]+=1
        if c[x["type"]]<=6 and x["type"]!="lib_footprint_issues": sh(x)
P

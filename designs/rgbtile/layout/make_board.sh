#!/bin/bash
# make_board.sh <rgbtile|rgbedge|rgbpower>: geometry.py + make_board.py -> board file, KiCad's rule check, pictures. Run the design's build.sh first. Needs Docker and python3 with shapely.
# MODELS=<folder with KiCad's 3dshapes folders> puts the standard parts into the pictures too; the KiCad image has none
set -e
H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd); B=$1; cd "$R/designs/$B/layout"; mkdir -p pics; T=$(mktemp -d); chmod 777 "$T"
PYTHONPATH="$H" python3 geometry.py geo.json; cp geo.json ../out/netlist.json "$H/make_board.py" "$T/"; cp "$H/rgbset.kicad_dru" "$T/$B.kicad_dru"; cp -r ../../rgbedge/rgbset.pretty "$T/"; mkdir -p 3d; cp ../../rgbedge/3d/{SidePlug,USB_C,SW_TS24CA}*.step 3d/; cp -r 3d "$T/"; [ ! -d "$MODELS" ] || cp -r "$MODELS" "$T/models"; cp "$H/rgbset.kicad_dru" "$B.kicad_dru"
python3 - $R/tools/layout/boards/sensor/template/board.kicad_pro "$T/keep.pro" $B <<'P'
import json,sys
d=json.load(open(sys.argv[1])); r=d["board"]["design_settings"]["rules"]; r.update(min_clearance=0.15,min_track_width=0.2,min_connection=0.2,min_copper_edge_clearance=0.2)
c=[x for x in d["net_settings"]["classes"] if x["name"]=="Default"]; c[0]["clearance"]=0.15; d["net_settings"].update(classes=c,netclass_patterns=[],netclass_assignments=None); d["meta"]["filename"]=sys.argv[3]+".kicad_pro"
json.dump(d,open(sys.argv[2],"w"),indent=1)
P
docker run --rm -u 0 -e KICAD10_3DMODEL_DIR=/w/models -v "$T":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "
python3 make_board.py netlist.json geo.json $B.kicad_pcb 2>&1 | grep -v -i swig; cp keep.pro $B.kicad_pro
kicad-cli pcb drc --severity-all --refill-zones --save-board --format json -o drc.json $B.kicad_pcb | tail -2
[ -n \"$NOPICS\" ] || { for s in top bottom; do kicad-cli pcb render --use-board-stackup-colors --side \$s -w 1600 -h 1600 --quality basic -o \$s.png $B.kicad_pcb >/dev/null 2>&1 & done
for l in F.Cu B.Cu; do kicad-cli pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet -l \$l,Edge.Cuts,F.Mask,F.SilkS -o \$l.svg $B.kicad_pcb >/dev/null 2>&1 & done; wait; }
chmod -R a+rw /w"
cp "$T"/$B.kicad_{pcb,pro} "$T"/drc.json .; cp "$T"/*.png "$T"/*.svg pics/ 2>/dev/null || true; rm -rf "$T"
python3 - <<'P'
import json,collections
d=json.load(open("drc.json")); v=d["violations"]; print("DRC:",collections.Counter((x["severity"],x["type"]) for x in v),"open:",len(d["unconnected_items"]))
sh=lambda x:print(x["severity"][:4],x["type"],"|",x["description"][-60:],"|"," ; ".join("%s @%.2f,%.2f"%(i["description"][:48],i["pos"]["x"]-150,i["pos"]["y"]-100) for i in x["items"]))
for x in d["unconnected_items"][:30]+[y for y in v if y["severity"]=="error"][:45]: sh(x)
c=collections.Counter()
for x in v:
    if x["severity"]!="error":
        c[x["type"]]+=1
        if c[x["type"]]<=6 and x["type"]!="lib_footprint_issues": sh(x)
P

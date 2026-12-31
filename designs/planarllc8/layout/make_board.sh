#!/bin/bash
# make_board.sh: netlist + make_board.py -> planarllc8.kicad_pcb, then KiCad's rule check. Needs Docker with kicad/kicad:10.0. Run ../build.sh first.
set -e
cd "$(dirname "$0")"; R=$(cd ../../.. && pwd); T=$(mktemp -d); chmod 777 "$T"
cp ../out/netlist.json make_board.py $R/tools/import/netlist_to_board.py $R/tools/planar/copper_items.py "$T/"; cp -r ../planarllc8.pretty "$T/"
S=$R/tools/layout/boards/monolith-clean/template
# settings from the monolith-clean board (6 layers) with two more layers, copper 2 oz everywhere, 1.6 mm in all
python3 - $S/board.kicad_pcb "$T/settings.kicad_pcb" <<'P'
import sys,re
s=open(sys.argv[1]).read(); C=["F.Cu"]+["In%d.Cu"%i for i in range(1,7)]+["B.Cu"]
s=s.replace('\t\t(2 "B.Cu" signal)\n','\t\t(12 "In5.Cu" signal)\n\t\t(14 "In6.Cu" signal)\n\t\t(2 "B.Cu" signal)\n',1)
q="".join('\t\t\t(layer "%s"\n\t\t\t\t(type "copper")\n\t\t\t\t(thickness 0.07)\n\t\t\t)\n'%c+('' if c=="B.Cu" else '\t\t\t(layer "dielectric %d"\n\t\t\t\t(type "%s")\n\t\t\t\t(thickness 0.1486)\n\t\t\t\t(material "FR4")\n\t\t\t\t(epsilon_r 4.4)\n\t\t\t\t(loss_tangent 0.02)\n\t\t\t)\n'%(i+1,"core" if i%2 else "prepreg")) for i,c in enumerate(C))
i=s.index('\t\t\t(layer "F.Cu"\n'); j=s.index('\t\t\t(layer "B.Mask"\n',i); open(sys.argv[2],"w").write(s[:i]+q+s[j:])
P
cp $S/board.kicad_pro "$T/planarllc8.kicad_pro"; cp planarllc8.kicad_dru "$T/planarllc8.kicad_dru"
python3 - "$T/planarllc8.kicad_pro" <<'P'
import json,sys
d=json.load(open(sys.argv[1])); r=d["board"]["design_settings"]["rules"]; r["min_clearance"]=0.2; r["min_track_width"]=0.2; r["min_connection"]=0.2
c=[x for x in d["net_settings"]["classes"] if x["name"]=="Default"]; c[0]["clearance"]=0.2; n=dict(c[0]); n["name"]="Secondary"; n["priority"]=0; d["net_settings"]["classes"]=c+[n]
sec="GND 12V SR1_D SR2_D REG VG1 VG2 G3 G4 SNUB1 SNUB2 LED_A VSENSE V_LED OPTO_A TL_K TL_REF FF COMP OVP_Z OVP_LED".split()
d["net_settings"]["netclass_patterns"]=[{"netclass":"Secondary","pattern":x} for x in sec]; d["net_settings"]["netclass_assignments"]=None
json.dump(d,open(sys.argv[1],"w"),indent=1)
P
docker run --rm -u 0 -v "$T":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c '
mkdir /fp; ln -s /usr/share/kicad/footprints/*.pretty /fp/; ln -s /w/planarllc8.pretty /fp/planarllc8.pretty
(python3 make_board.py mech mech.json; python3 netlist_to_board.py netlist.json mech.json settings.kicad_pcb first.kicad_pcb --fplib=/fp
cp planarllc8.kicad_pro keep.pro; cp planarllc8.kicad_dru keep.dru
python3 make_board.py board first.kicad_pcb planarllc8.kicad_pcb) 2>&1 | grep -v -i swig
cp keep.pro planarllc8.kicad_pro; cp keep.dru planarllc8.kicad_dru
kicad-cli pcb drc --severity-all --refill-zones --save-board --format json -o drc.json planarllc8.kicad_pcb | tail -2
python3 copper_items.py planarllc8.kicad_pcb items.json 2>&1 | grep -v -i swig
for s in top bottom; do kicad-cli pcb render --side $s -w 2000 -h 1200 --quality basic -o $s.png planarllc8.kicad_pcb >/dev/null 2>&1; done
for l in F.Cu In1.Cu In2.Cu In3.Cu In4.Cu In5.Cu In6.Cu B.Cu; do kicad-cli pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet -l $l,Edge.Cuts,F.Mask -o $l.svg planarllc8.kicad_pcb >/dev/null 2>&1; done
chmod -R a+rw /w'
cp "$T"/mech.json ..; SC=0; python3 $R/tools/planar/short_check.py "$T/items.json" || SC=1; cp "$T"/planarllc8.kicad_{pcb,pro,dru} "$T"/drc.json .; mkdir -p pics; cp "$T"/*.png "$T"/*.svg pics/; rm -rf "$T"
python3 - <<'P'
import json,collections
d=json.load(open("drc.json")); v=d["violations"]; print("DRC:",collections.Counter((x["severity"],x["type"]) for x in v),"open:",len(d["unconnected_items"]))
bad=[y for y in v if y["type"] in ("courtyards_overlap","via_dangling","silk_overlap","silk_over_copper","silk_edge_clearance","connection_width")]
for x in [y for y in v if y["severity"]=="error"][:25]+d["unconnected_items"][:15]+[y for y in bad if y["severity"]!="error"][:12]: print(x["type"],"|",x["description"][:110],"|"," ; ".join("%s @%.2f,%.2f"%(i["description"][:60],i["pos"]["x"]-150,i["pos"]["y"]-110) for i in x["items"]))
P
exit $SC

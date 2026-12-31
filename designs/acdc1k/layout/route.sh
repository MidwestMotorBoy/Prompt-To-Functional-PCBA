#!/bin/bash
# route.sh <copper dir> <work dir>: <copper dir>/cu.* from make_copper.sh -> routed board in layout/board, routes.json. About 9 minutes and 11 GB. First run ground_vias.py on the dump and make_copper.sh again.
set -eo pipefail
L=$(cd "$(dirname "$0")" && pwd); W=$(readlink -f "$1"); mkdir -p "$2"; R=$(readlink -f "$2")
cp $W/cu.kicad_pcb $R/; cp $W/keep.pro $R/cu.kicad_pro; cp $L/../../../tools/layout/route/edump.py $R/
sed 's/ && A.Net != B.Net//' $W/cu.kicad_dru > $R/cu.kicad_dru      # the router reads classes only; between two nets the clause is always true
docker run --rm -u 0 -v $R:/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "python3 edump.py cu.kicad_pcb cu.e.json 2>&1 | grep -v swig; chmod a+rw *"
python3 $L/route_prep.py $R/cu.e.json
cd $R; export EROUTE_G=0.1 EROUTE_RRR=1 EROUTE_ESC=0 LAYOUT_SOFTNETS=GND,PGND,UGND LAYOUT_BOARD=pdtap PLANE_LAYERS=In1.Cu EROUTE_PAIRS=0 EROUTE_RRR_S=900
G='^(GH_|GL_|OH_|OL_|GOFF|BOOT_[AC]$|PFC_G|PFC_DRV|PFC_GOFF)'
if [ -n "$SEED" ]; then cp "$SEED" s0.routes.json; else      # SEED=<routes.json>: keep finished routes, lay only what is missing
python3 $L/route.py . cu s0 --rips=0 --w=0.5 --neck=0.2 --noapply "--only=$G" > s0.log 2>&1
fi
python3 $L/route.py . cu s1 --routes=s0.routes.json --rips=0 --neck=0.16 --noapply '--skip=^(GND|PGND|UGND)$' > s1.log 2>&1
python3 - <<'P'
import json
r=json.load(open('s1.routes.json'))
r['routes']=[q for q in r['routes'] if q['net']!='N']; json.dump(r,open('s1.routes.json','w'))
P
python3 $L/route.py . cu s2 --routes=s1.routes.json --rips=0 --neck=0.16 --noapply '--skip=^N$' > s2.log 2>&1
python3 - <<'P'
import json
r=json.load(open('s2.routes.json'))
for q in r['routes']:
    for i in q['items']:
        if i[0]=='T' and q['net'] in('CT_A','PGND'):
            for k in (2,4):
                if abs(i[k]-197.1)<.02 and 137<i[k+1]<144: i[k]=197.2
json.dump(r,open('s3.routes.json','w'))
P
bash $L/../../../tools/layout/route/eapply.sh . cu s3.routes.json s3 > s3.log 2>&1
python3 $L/whole.py cu.e.json s3.e.json; tail -1 s3.log; cp s3.routes.json $L/routes.json; cp s3.kicad_pcb $L/board/acdc1k.kicad_pcb; cp cu.kicad_pro $L/board/acdc1k.kicad_pro
echo ROUTE_DONE

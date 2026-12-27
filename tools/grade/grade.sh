#!/bin/bash
# grade.sh <tag> <routed.kicad_pcb> : the same checks on every team's routed board.
#   Board copper kept as is; netclasses and custom DRC rules always from the scorecard template (tools/score/template).
#   Writes /home/claude/grade/run_<tag>/ : drc.json (saved fills), drc_refill.json (zones refilled), dc.json, thermal.json,
#   hot.json + hot_gate.log, png per layer, tidy/coupling via grade/compare.
set -o pipefail
TAG=$1; IN=$(readlink -f "$2"); R=/home/claude/repo; T=$R/tools; S=$T/score; E=$T/floorplan/example/monolith; C=$E/constraints.json
OUT=/home/claude/grade/run_$TAG; mkdir -p $OUT; cd $OUT
cp $IN cu.kicad_pcb; cp $S/template/board.kicad_pro cu.kicad_pro; cp $S/template/board.kicad_dru cu.kicad_dru
cp cu.kicad_pcb rf.kicad_pcb; cp cu.kicad_pro rf.kicad_pro; cp cu.kicad_dru rf.kicad_dru
cp $T/copper/cu_dump.py .
K="docker run --rm -u 0 -v $OUT:/w -w /w ${KICAD_PY_IMAGE:-${KICAD_IMAGE:-kicad/kicad:10.0}}"
log() { echo "[grade $TAG] $(date +%H:%M:%S) $*"; }
log drc
$K sh -c "kicad-cli pcb drc --severity-all --format json -o drc.json cu.kicad_pcb >/dev/null 2>&1; \
          kicad-cli pcb drc --refill-zones --save-board --severity-all --format json -o drc_refill.json rf.kicad_pcb >/dev/null 2>&1; \
          python3 cu_dump.py cu.kicad_pcb cu.json 2>&1 | grep -v swig"
log dc+thermal
python3 $T/copper/dc_score.py cu.kicad_pcb cu.json $C dc.json --lossmap=loss.npz > dc.log 2>&1
python3 $T/copper/thermal.py cu.kicad_pcb cu.json $C loss.npz thermal.json > thermal.log 2>&1
for L in F.Cu In1.Cu In2.Cu In3.Cu In4.Cu B.Cu; do python3 $T/copper/render.py cu.kicad_pcb cu.json ${L%%.*}.png $L - 10 > /dev/null 2>&1; done
log hot
rm -f hot_parts.log
for L in HL_3V3 "Port 1/HL_5V" "Port 1/HL_IN" "Port 1/HL_OUT" "Port 2/HL_5V" "Port 2/HL_IN" "Port 2/HL_OUT"; do
  PCB=cu.kicad_pcb python3 $T/floorplan/hot_score.py $C "$L" 2>&1 | grep "HL_" | tail -1 >> hot_parts.log
done
python3 - <<'P'
import json; out={}
for l in open('hot_parts.log'):
    k,v=l.split(' {',1); out[k]=json.loads('{'+v)
json.dump(out,open('hot.json','w'),indent=1)
P
(cd $R && python3 tools/floorplan/power_gate.py $E/constraints.json $E/netlist.json spikes/02-seeded-faults/limits spikes/02-seeded-faults/limitsmap.json $OUT/hot.json $S/template/hand_hot.json) > hot_gate.log 2>&1
log tidy
(cd /home/claude/grade/compare && PCB=$OUT/cu.kicad_pcb TAG=$TAG python3 tidy.py 40 > $OUT/tidy.log 2>&1)
log done

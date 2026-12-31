#!/bin/bash
# heat.sh [ambient C] [other board]: copper loss and board temperature at full brightness, bare board in still air
set -e
cd "$(dirname "$0")"; R=$(cd ../../.. && pwd); T=$(mktemp -d); chmod 777 "$T"; TA=${1:-25}; C=../out/constraints.json; B=${2:-rgbpower.kicad_pcb}; O=${3:-heat}
cp "$B" "$T/th.kicad_pcb"; cp $R/tools/copper/cu_dump.py "$T/"
docker run --rm -u 0 -v "$T":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c '(python3 cu_dump.py th.kicad_pcb cu.json) 2>&1 | grep -v -i swig; chmod a+rw *'
python3 $R/tools/copper/dc_score.py "$T/th.kicad_pcb" "$T/cu.json" $C "$T/dc.json" --lossmap="$T/loss.npz" --budgets= | cut -c1-200
python3 $R/tools/copper/thermal.py "$T/th.kicad_pcb" "$T/cu.json" $C "$T/loss.npz" $O.json --png=pics/$O.png --ta=$TA | cut -c1-600; rm -rf "$T"

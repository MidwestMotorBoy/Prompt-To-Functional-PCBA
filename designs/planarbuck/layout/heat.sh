#!/bin/bash
# heat.sh [ambient C]: copper loss of the power nets and board temperature at full load, on planarbuck.kicad_pcb (winding included). About 20 s.
set -e
cd "$(dirname "$0")"; R=$(cd ../../.. && pwd); T=$(mktemp -d); chmod 777 "$T"; TA=${1:-25}; C=../out/constraints.json
cp planarbuck.kicad_pcb planarbuck.kicad_pro make_board.py $R/tools/copper/cu_dump.py "$T/"
docker run --rm -u 0 -v "$T":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c '(python3 make_board.py thermal planarbuck.kicad_pcb th.kicad_pcb; python3 cu_dump.py th.kicad_pcb cu.json) 2>&1 | grep -v -i swig; chmod a+rw *'
python3 $R/tools/copper/dc_score.py "$T/th.kicad_pcb" "$T/cu.json" $C "$T/dc.json" --lossmap="$T/loss.npz" --budgets=
python3 $R/tools/copper/thermal.py "$T/th.kicad_pcb" "$T/cu.json" $C "$T/loss.npz" heat.json --png=pics/heat.png --ta=$TA | cut -c1-230; rm -rf "$T"

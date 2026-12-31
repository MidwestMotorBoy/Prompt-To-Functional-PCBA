#!/bin/bash
# heat.sh <routed.kicad_pcb, filled> <work dir>: board temperature rise from the copper's own loss and the parts that give their heat to the board.
# Left out, because their heat goes elsewhere: transistors, input bridge and rectifier diodes (heatsinks), chokes, common-mode chokes and T302 (own surface).
# Still air, 25 C, bare board; the model's error is 19 % (tools/thermal-cal).
set -e
L=$(cd "$(dirname "$0")" && pwd); T=$L/../../../tools/copper; mkdir -p "$2"; W=$(readlink -f "$2"); cp "$1" $W/heat.kicad_pcb; cp $T/cu_dump.py $W/
docker run --rm -u 0 -v $W:/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "python3 cu_dump.py heat.kicad_pcb heat_dump.json 2>&1 | grep -v swig | tail -1; chmod a+rw *"
python3 - $L/../out/constraints.json $W/heat_con.json <<'P'
import json, sys
c = json.load(open(sys.argv[1])); c["heat"] = {r: h for r, h in c["heat"].items() if r[0] in "RUC"}; json.dump(c, open(sys.argv[2], "w"))
print("heat into the board from", len(c["heat"]), "parts,", round(sum(h["w"] for h in c["heat"].values()), 1), "W")
P
python3 $T/dc_score.py $W/heat.kicad_pcb $W/heat_dump.json $W/heat_con.json $W/heat_dc.json --res=0.3 --budgets= --lossmap=$W/heat_loss.npz | tail -1
python3 $T/thermal.py $W/heat.kicad_pcb $W/heat_dump.json $W/heat_con.json $W/heat_loss.npz $W/heat_out.json --png=$W/heat_map.png

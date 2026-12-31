#!/bin/bash
# plan.sh <run dir>      placement + power copper: <run>/placement.json (moved parts) -> bare.kicad_pcb (template board,
#   parts moved, all copper stripped) -> planner (board.sh PLANNER, PLAN_C, PLAN_OPTS) -> split_spec -> BUS4/BUS4B
#   copper steps (all overridable per run in <run>/plan.env) -> hand copper (<run>/copper.txt, ecopper.py) -> ortho -> merge_spec -> cu.kicad_pcb (zones filled). Logs: plan.log, write.log.
set -o pipefail
HERE=$(cd "$(dirname "$0")" && pwd); . "$HERE/../env.sh"
O=$(cd "$1" && pwd) || exit 1; cd "$O"
# per-run copper recipe: <run>/plan.env (plain bash assignments of PLAN_C, PLAN_OPTS, BUS4, BUS4B, PLANNER, SPEC_STEPS)
# overrides board.sh for this run; layout.sh place copies it from beside moves.txt
[ -f plan.env ] && . ./plan.env
 T=$REPO/tools; TPL=$BOARD_TEMPLATE_DIR
for e in kicad_pro kicad_dru; do cp $TPL/board.$e bare.$e; cp $TPL/board.$e cu.$e; done
cp $TPL/board.kicad_pcb in.kicad_pcb; [ -f placement.json ] || echo '{}' > placement.json
cp $LAYOUT/place/apply.py $T/copper/cu_dump.py $T/copper/write_copper.py .
kicad_run "$O" "python3 apply.py in.kicad_pcb bare.kicad_pcb placement.json --strip" > apply.log 2>&1 || { echo "apply_placement failed:"; grep -v swig apply.log | tail -3; exit 1; }
kicad_run "$O" "python3 cu_dump.py bare.kicad_pcb bare.json 2>&1 | grep -v swig" > /dev/null
python3 ${PLANNER:-$HERE/planner/plan_copper_p.py} bare.json ${PLAN_C:-$BOARD_CONSTRAINTS} spec.json $PLAN_OPTS > plan.log 2>&1 || { echo "planner failed:"; tail -5 plan.log; exit 1; }
python3 $HERE/planner/split_spec.py spec.json >> plan.log 2>&1
if [ -n "$BUS4" ]; then BOARD_CONSTRAINTS=$BOARD_CONSTRAINTS python3 $HERE/planner/bus4.py spec.json bare.json $BUS4 >> plan.log 2>&1 || { echo "bus copy step failed (BUS4):"; tail -3 plan.log; exit 1; }; fi
if [ -n "$BUS4B" ]; then BOARD_CONSTRAINTS=$BOARD_CONSTRAINTS python3 $HERE/planner/bus4.py spec.json bare.json $BUS4B >> plan.log 2>&1 || { echo "bus copy step failed (BUS4B):"; tail -3 plan.log; exit 1; }; fi
if [ -s copper.txt ]; then ECOPPER=$O/copper.txt python3 $HERE/ecopper.py spec.json bare.json >> plan.log 2>&1 || { echo "ecopper failed:"; tail -3 plan.log; exit 1; }; fi
for st in $SPEC_STEPS; do python3 $st spec.json bare.json >> plan.log 2>&1; done
# hand-made look: planned tracks and pour outlines on 0/45/90 (ORTHO=0 skips, ORTHO_OPTS e.g. "--tol=0.3 --zones=0")
if [ "${ORTHO:-1}" != 0 ]; then python3 $HERE/planner/ortho.py spec.json bare.json $ORTHO_OPTS 2>> plan.log | tee -a plan.log | grep "^ortho:" || echo "ortho: failed, copper left as planned (see plan.log)"; fi
python3 $HERE/planner/merge_spec.py spec.json >> plan.log 2>&1 || { echo "merge_spec failed:"; tail -3 plan.log; exit 1; }      # same-net pours that touch: one zone
kicad_run "$O" "python3 write_copper.py bare.kicad_pcb spec.json cu.kicad_pcb" > write.log 2>&1 || { echo "write_copper failed:"; grep -v swig write.log | tail -3; exit 1; }
grep -h "^viaout" plan.log | cut -c1-900   # vias moved out of small pads (SPEC_STEPS)
grep -h "^ecopper" plan.log | cut -c1-200
grep -h "^ecopper" plan.log | grep -o 'unvia [^"]*MISSED[^"]*' | sed 's/^/hand copper: /'   # an unvia line that removed nothing
exit 0

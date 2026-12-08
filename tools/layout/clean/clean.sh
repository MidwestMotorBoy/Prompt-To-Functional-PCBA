#!/bin/bash
# clean.sh <run dir> [board name, default rt]    shared trace cleanup (tools/cleanup/clean_board.sh, not forked) on
#   <run>/<board>.kicad_pcb with the board pack's template rules. Work folder <run>/clean/ (report.json, drc_*.json,
#   revert.txt, log.txt); the result is copied to <run>/clean.kicad_pcb (+ .kicad_pro/.kicad_dru) and dumped to
#   clean.e.json for layout.sh view. clean_board.sh always uses docker (kicad/kicad:10.0).
set -o pipefail
HERE=$(cd "$(dirname "$0")" && pwd); . "$HERE/../env.sh"
D=$(cd "$1" && pwd) || exit 1; B=${2:-rt}; cd "$D"; [ -f $B.kicad_pcb ] || { echo "no $D/$B.kicad_pcb: run layout.sh route first"; exit 1; }
rm -rf clean; bash $REPO/tools/cleanup/clean_board.sh $D/$B.kicad_pcb $D/clean $BOARD_TEMPLATE_DIR > clean.log 2>&1 || { echo "clean_board.sh failed:"; tail -5 clean.log; exit 1; }
cp clean/clean.kicad_pcb clean.kicad_pcb; for e in kicad_pro kicad_dru; do cp clean/clean.$e clean.$e 2>/dev/null || cp $BOARD_TEMPLATE_DIR/board.$e clean.$e; done
cp $HERE/../route/edump.py .; kicad_run "$D" "python3 edump.py clean.kicad_pcb clean.e.json 2>&1 | grep -v swig" > /dev/null
grep -h "^tclean:" clean.log | tail -1; grep -h "^before\|^after\|hold back" clean.log | tail -3

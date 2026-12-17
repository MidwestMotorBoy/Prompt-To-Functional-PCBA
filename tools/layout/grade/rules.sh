#!/bin/bash
# rules.sh <run> [board] [--stage placed|routed] [--only kind,kind]      (this is `layout.sh rules`)
# rules.sh <board.kicad_pcb> [--stage placed|routed] [--only kind,kind]
# The layout rules of the design's budgets.json (`rules`: diff_pair, near, no_cross, clearance, keepout, len, decouple;
# tools/layout/docs/budgets.md) checked on a board, one text line per rule. Seconds, no KiCad.
#   board: the latest of clean, pn, rt, cu, bare (or the one named). On cu and bare (placed, not routed) only near,
#   keepout and the distance part of decouple are judged (--stage placed); the other rules print n/a until the
#   board is routed. Use it after `layout.sh place` to find a crystal, a decoupling capacitor or a part in a keep-out
#   before any routing time is spent; `layout.sh grade` runs the same check on the routed board (rules.txt, rules.json).
# Lines: RULE <ok|FAIL|n/a|ERROR> <hard|soft> <id>: each measured value (limit) | at (x, y) layer   (why)
#   hard rules are gate lines of the grade, soft rules are the line Rules /10. ERROR: the rule cannot be checked
#   (a net or part that is not on the board, a misspelled key): it counts as not met.
# Writes <run>/rules_<board>.json. Exit 1 when a hard rule fails, 2 when there is nothing to check with.
set -o pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
[ -z "$LAYOUT_RUN" ] && [ -n "$1" ] && [ ! -f "$1" ] && export LAYOUT_RUN=$1
[ -f "$HERE/../env.sh" ] && . "$HERE/../env.sh" >/dev/null 2>&1
PY=${PYTHON:-python3}
POS=(); OPTS=(); STAGE=""
while [ $# -gt 0 ]; do case $1 in --stage) STAGE=$2; shift;; --stage=*) STAGE=${1#*=};; --only) OPTS+=(--only "$2"); shift;; --only=*) OPTS+=(--only "${1#*=}");;
  -h|--help) sed -n '2,13p' "$0"; exit 2;; --*) echo "unknown option $1"; exit 2;; *) POS+=("$1");; esac; shift; done
[ ${#POS[@]} -ge 1 ] || { sed -n '2,13p' "$0"; exit 2; }
BUD=$($PY -c "import sys; sys.path.insert(0, sys.argv[1]); import boardpack; print(boardpack.budgets_path() or '')" "$HERE/../../copper")
[ -n "$BUD" ] || { echo "rules: no budgets.json for this board (${PACK_NOTE:-no pack}; BOARD_BUDGETS, or budgets.json beside the design's out/ folder)"; exit 2; }
if [ -f "${POS[0]}" ] && [[ ${POS[0]} == *.kicad_pcb ]]; then IN=$(readlink -f "${POS[0]}"); NAME=$(basename "$IN" .kicad_pcb); OUTJ=$(dirname "$IN")/rules_$NAME.json
else
  case ${POS[0]} in */*) R=${POS[0]};; *) R=${RUNS:-.}/${POS[0]};; esac
  [ -d "$R" ] || { echo "no board file or run folder: ${POS[0]}"; exit 2; }
  NAME=${POS[1]:-}; if [ -z "$NAME" ]; then for b in clean pn rt cu bare; do [ -f "$R/$b.kicad_pcb" ] && { NAME=$b; break; }; done; fi
  IN=$R/$NAME.kicad_pcb; [ -f "$IN" ] || { echo "no board in $R (run layout.sh place first)"; exit 2; }; OUTJ=$R/rules_$NAME.json
fi
if [ -z "$STAGE" ]; then case $NAME in cu|bare|base) STAGE=placed;; *) STAGE=routed;; esac; fi
echo "RULES of $BUD on $NAME ($STAGE)"
exec $PY "$HERE/rules_check.py" "$IN" "$BUD" --stage "$STAGE" --out "$OUTJ" ${BOARD_CONSTRAINTS:+--constraints "$BOARD_CONSTRAINTS"} "${OPTS[@]}"

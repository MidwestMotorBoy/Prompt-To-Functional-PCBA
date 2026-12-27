# source this (bash): the layout kit's environment. Every variable can be set beforehand to override it.
#   REPO        repository root (default: two folders above this file)
#   LAYOUT      this folder (tools/layout)
#   RUNS        where run folders go (default $LAYOUT_RUNS, else $REPO/../runs)
#   KICAD_MODE  docker (default: image $KICAD_IMAGE, default kicad/kicad:10.0) or native (kicad-cli and a python3
#               that can import pcbnew on PATH; set KICAD_PY to that python if it is not python3)
#   KICAD_PY_IMAGE  docker image for the steps that use KiCad's python (pcbnew) or save a board for them. KiCad 11 has
#               no pcbnew module (the SWIG bindings are gone), so with a KiCad 11 KICAD_IMAGE the default is
#               kicad/kicad:10.0: kicad-cli DRC/ERC runs on 11, the pcbnew steps on 10. Else the default is KICAD_IMAGE
#   BOARD       board pack folder: LAYOUT_BOARD=<name> picks boards/<name>; without it the run's own pack
#               (<run>/board.path), else the default pack $LAYOUT_DEFAULT_BOARD (boards/default.txt), and every
#               subcommand says which (PACK_NOTE). Its board.sh is sourced, then the defaults below fill what it
#               leaves unset (tools/layout/docs/board-pack.md lists every value)
LAYOUT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
: "${REPO:=$(cd "$LAYOUT/../.." && pwd)}"
: "${RUNS:=${LAYOUT_RUNS:-$(cd "$REPO/.." && pwd)/runs}}"
: "${KICAD_MODE:=docker}"
: "${KICAD_IMAGE:=kicad/kicad:10.0}"
: "${KICAD_PY:=python3}"
if [ -z "$KICAD_PY_IMAGE" ]; then
  case ${KICAD_IMAGE##*:} in 1[1-9]*|[2-9][0-9]*) KICAD_PY_IMAGE=kicad/kicad:10.0;; *) KICAD_PY_IMAGE=$KICAD_IMAGE;; esac; fi
# a run keeps the board pack it was made with: LAYOUT_RUN=<run name or folder> (layout.sh sets it for every subcommand
# but init) picks the pack recorded in <run>/board.path, unless LAYOUT_BOARD_FIXED is set
PACK_NOTE=""; PACK_CONFLICT=""
if [ -z "$LAYOUT_BOARD_FIXED" ] && [ -n "$LAYOUT_RUN" ]; then
  for _d in "$LAYOUT_RUN" "$RUNS/$LAYOUT_RUN"; do
    if [ -f "$_d/board.path" ] && [ -f "$(cat "$_d/board.path")/board.sh" ]; then
      BOARD=$(cat "$_d/board.path")
      # a run never changes pack: LAYOUT_BOARD naming another pack than the run's is an error (layout.sh stops)
      if [ -n "$LAYOUT_BOARD" ] && [ "$(basename "$BOARD")" != "$LAYOUT_BOARD" ] && [ "$(cd "$BOARD" && pwd)" != "$(cd "$LAYOUT_BOARD" 2>/dev/null && pwd)" ]; then
        PACK_CONFLICT="run $_d was made with board pack $(basename "$BOARD") ($BOARD), LAYOUT_BOARD=$LAYOUT_BOARD names another: use a new run for the other board"; fi
      PACK_NOTE="board pack $(basename "$BOARD") (recorded in the run)"; break; fi
  done
fi
: "${LAYOUT_DEFAULT_BOARD:=$(cat "$LAYOUT/boards/default.txt" 2>/dev/null || echo monolith)}"
if [ -z "$BOARD" ]; then
  if [ -n "$LAYOUT_BOARD" ]; then
    case $LAYOUT_BOARD in */*) BOARD=$(cd "$LAYOUT_BOARD" 2>/dev/null && pwd || echo "$LAYOUT_BOARD");; *) BOARD=$LAYOUT/boards/$LAYOUT_BOARD;; esac
    PACK_NOTE="board pack $(basename "$BOARD") (LAYOUT_BOARD)"
  else BOARD=$LAYOUT/boards/$LAYOUT_DEFAULT_BOARD; PACK_NOTE="board pack $LAYOUT_DEFAULT_BOARD (DEFAULT: LAYOUT_BOARD is not set)"; fi
elif [ -z "$PACK_NOTE" ]; then PACK_NOTE="board pack $(basename "$BOARD") (BOARD)"; fi
export REPO LAYOUT RUNS KICAD_MODE KICAD_IMAGE KICAD_PY KICAD_PY_IMAGE BOARD
# kicad_run <dir> <shell command>: run a command with KiCad's python (pcbnew) and kicad-cli, working directory <dir>.
#   In docker mode only <dir> is visible (mounted at /w): copy the helper scripts and boards into it first.
#   "python3" in the command means KiCad's python in both modes.
#   In docker mode a command with python3 or --save-board runs on KICAD_PY_IMAGE (KiCad 10 cannot read a board KiCad
#   11 saved), any other on KICAD_IMAGE. kicad_steps <dir> <cmd> <cmd>...: the commands in order, in one container
#   when both images are the same, else each on its own image.
kicad_run() {
  local dir img; dir=$(cd "$1" && pwd); shift
  if [ "$KICAD_MODE" = native ]; then
    (cd "$dir" && PATH="$(dirname "$(command -v "$KICAD_PY")"):$PATH" sh -c "${*//python3 /$KICAD_PY }")
  else
    case "$*" in *python3*|*--save-board*) img=$KICAD_PY_IMAGE;; *) img=$KICAD_IMAGE;; esac
    docker run --rm -u "${KICAD_DOCKER_USER:-0}" -v "$dir":/w -w /w "$img" sh -c "$*"
  fi
}
kicad_steps() {
  local dir=$1 c; shift
  if [ "$KICAD_MODE" = native ] || [ "$KICAD_PY_IMAGE" = "$KICAD_IMAGE" ]; then local IFS=';'; kicad_run "$dir" "$*"; return; fi
  for c in "$@"; do kicad_run "$dir" "$c"; done
}
[ -f "$BOARD/board.sh" ] && . "$BOARD/board.sh"
# ---- board pack defaults: what a pack's board.sh leaves unset. None of them names a board; files are taken from the
# pack folder when it has them (tools/layout/docs/board-pack.md)
_pf() { [ -f "$BOARD/$1" ] && echo "$BOARD/$1"; }
: "${BOARD_NAME:=$(basename "$BOARD")}"
: "${BOARD_TEMPLATE_DIR:=$BOARD/template}"
: "${PLAN_C:=$BOARD_CONSTRAINTS}"
: "${PLANNER:=$LAYOUT/copper/planner/plan_copper_p.py}"
: "${SOFTNETS:=GND}"
# copper recipe: the planner's rule switches that hold on any board (team E's set without the Monolith part list);
# no bus copy; a soft fill of the return net on B.Cu under everything else
: "${PLAN_OPTS=--sealed=1 --taps=1 --joinfix=1 --epstrip=1 --directjoin=1 --nogrow_dead=1 --gndesc=1 --connesc=1 --gndpair=1}"
: "${SPEC_STEPS=$LAYOUT/copper/viaout.py}"        # after the hand copper: planner vias out of small SMD pads (empty: leave them in)
: "${BUS4=}"
: "${BUS4B=--net=${RETURN_NET:-GND} --layer=B.Cu --mode=fill --prio=0 --soft=1}"
: "${EROUTE_OPTS_DEFAULT=--w=0.15 --neck=0.15}"
[ -n "${ROUTE_SKIP+x}" ] || ROUTE_SKIP="^(${SOFTNETS//,/|})\$"
# the grade's limits for the hot-loop gate: a design keeps them in designs/<x>/limits beside designs/<x>/out/constraints.json
if [ -z "${GRADE_LIMITS+x}" ] && [ -n "$BOARD_CONSTRAINTS" ]; then
  _ld=$(dirname "$(dirname "$BOARD_CONSTRAINTS")")/limits; [ -d "$_ld" ] && GRADE_LIMITS=$_ld; fi
# the design's own budgets (docs/budgets.md): budgets.json in the design folder designs/<x> that holds out/constraints.json.
# BOARD_BUDGETS set to nothing: grade without budgets (the pack's rubric.json or the derived scales)
if [ -z "${BOARD_BUDGETS+x}" ] && [ -n "$BOARD_CONSTRAINTS" ] && [ "$(basename "$(dirname "$BOARD_CONSTRAINTS")")" = out ]; then
  _bd=$(dirname "$(dirname "$BOARD_CONSTRAINTS")")/budgets.json; [ -f "$_bd" ] && BOARD_BUDGETS=$_bd; fi
: "${PLACE_RULES:=$(_pf place_rules.json)}"
: "${GRADE_PAIRS:=$(_pf grade_pairs.json)}"
: "${RUBRIC:=$(_pf rubric.json)}"
: "${COUP_GROUPS:=$(_pf coup_groups.json)}"
: "${COUP_VICTIMS:=$(_pf coup_victims.json)}"
export LAYOUT_SOFTNETS="${SOFTNETS:-GND}" NET_AT_FMT="${NET_AT_FMT:-%s/%s}"
export BOARD_CONSTRAINTS BOARD_NETLIST BOARD_NAME BOARD_TEMPLATE_DIR GRADE_LIMITS GRADE_PAIRS PLACE_RULES RUBRIC COUP_GROUPS COUP_VICTIMS
[ -n "${BOARD_BUDGETS+x}" ] && export BOARD_BUDGETS
[ -n "${RETURN_NET+x}" ] && export RETURN_NET      # roles.py: the return net of a board that declares no hot loop
export HOT_LOOPS QUIET_AGG QUIET_NETS GRADE_ALLOW_OPEN PLANE_LAYERS ROUTE_LAYERS ROUTE_RULES POWER_PARTS PACK_NOTE PACK_CONFLICT
true

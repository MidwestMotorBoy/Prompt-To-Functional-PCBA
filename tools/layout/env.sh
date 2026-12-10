# source this (bash): the layout kit's environment. Every variable can be set beforehand to override it.
#   REPO        repository root (default: two folders above this file)
#   LAYOUT      this folder (tools/layout)
#   RUNS        where run folders go (default $LAYOUT_RUNS, else $REPO/../runs)
#   KICAD_MODE  docker (default: image $KICAD_IMAGE, default kicad/kicad:10.0) or native (kicad-cli and a python3
#               that can import pcbnew on PATH; set KICAD_PY to that python if it is not python3)
#   BOARD       board pack folder (default $LAYOUT/boards/monolith; LAYOUT_BOARD=<name> picks boards/<name>);
#               its board.sh is sourced last and sets the board-specific values (template, constraints, recipe)
LAYOUT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
: "${REPO:=$(cd "$LAYOUT/../.." && pwd)}"
: "${RUNS:=${LAYOUT_RUNS:-$(cd "$REPO/.." && pwd)/runs}}"
: "${KICAD_MODE:=docker}"
: "${KICAD_IMAGE:=kicad/kicad:10.0}"
: "${KICAD_PY:=python3}"
# a run keeps the board pack it was made with: LAYOUT_RUN=<run name or folder> (layout.sh sets it for every subcommand
# but init) picks the pack recorded in <run>/board.path, unless LAYOUT_BOARD_FIXED is set
if [ -z "$LAYOUT_BOARD_FIXED" ] && [ -n "$LAYOUT_RUN" ]; then
  for _d in "$LAYOUT_RUN" "$RUNS/$LAYOUT_RUN"; do
    if [ -f "$_d/board.path" ] && [ -f "$(cat "$_d/board.path")/board.sh" ]; then BOARD=$(cat "$_d/board.path"); break; fi
  done
fi
if [ -z "$BOARD" ]; then BOARD=$LAYOUT/boards/${LAYOUT_BOARD:-monolith}; fi
export REPO LAYOUT RUNS KICAD_MODE KICAD_IMAGE KICAD_PY BOARD
# kicad_run <dir> <shell command>: run a command with KiCad's python (pcbnew) and kicad-cli, working directory <dir>.
#   In docker mode only <dir> is visible (mounted at /w): copy the helper scripts and boards into it first.
#   "python3" in the command means KiCad's python in both modes.
kicad_run() {
  local dir; dir=$(cd "$1" && pwd); shift
  if [ "$KICAD_MODE" = native ]; then
    (cd "$dir" && PATH="$(dirname "$(command -v "$KICAD_PY")"):$PATH" sh -c "${*//python3 /$KICAD_PY }")
  else
    docker run --rm -u "${KICAD_DOCKER_USER:-0}" -v "$dir":/w -w /w "$KICAD_IMAGE" sh -c "$*"
  fi
}
[ -f "$BOARD/board.sh" ] && . "$BOARD/board.sh"
export LAYOUT_SOFTNETS="${SOFTNETS:-GND}" NET_AT_FMT="${NET_AT_FMT:-%s/%s}"
export BOARD_CONSTRAINTS
true

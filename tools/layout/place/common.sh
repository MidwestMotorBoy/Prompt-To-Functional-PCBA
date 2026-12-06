# source this (bash): helpers shared by the placement subcommands. Needs env.sh sourced first.
# PLACE        this folder
# PLACE_RULES  board placement rules (default $BOARD/place_rules.json, else place/rules/$BOARD_NAME.json)
PLACE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
if [ -z "$PLACE_RULES" ]; then
  if [ -f "$BOARD/place_rules.json" ]; then PLACE_RULES=$BOARD/place_rules.json; else PLACE_RULES=$PLACE/rules/${BOARD_NAME:-monolith}.json; fi
fi
export PLACE PLACE_RULES BOARD_CONSTRAINTS BOARD_NETLIST
# place_dump <board.kicad_pcb> <out.json>: footprints, pads, outline of a board (fpdump.py with KiCad's python)
place_dump() {
  local b o tmp; b=$(readlink -f "$1"); o=$(readlink -m "$2"); tmp=$(mktemp -d "${RUNS:-/tmp}/.pdump.XXXX" 2>/dev/null || mktemp -d)
  cp "$b" "$tmp/in.kicad_pcb"; cp "$PLACE/fpdump.py" "$tmp/"
  kicad_run "$tmp" "python3 fpdump.py in.kicad_pcb out.json 2>&1 | grep -v swig" >&2 && cp "$tmp/out.json" "$o"
  rm -rf "$tmp"; [ -s "$o" ]
}
# place_base: prints the path of the template board's dump ($RUNS/_base/<board>.place.json), made once per template
place_base() {
  local t=$BOARD_TEMPLATE_DIR/board.kicad_pcb o=$RUNS/_base/${BOARD_NAME:-board}.place.json
  if [ -n "$PLACE_BASE" ]; then echo "$PLACE_BASE"; return; fi
  mkdir -p "$RUNS/_base"
  if [ ! -s "$o" ] || [ "$t" -nt "$o" ]; then place_dump "$t" "$o" || { echo "place_base: dump of $t failed" >&2; return 1; }; fi
  echo "$o"
}

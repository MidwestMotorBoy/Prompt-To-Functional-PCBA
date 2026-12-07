# Board pack: Monolith from a clean start. The start board (template/board.kicad_pcb) holds only the mechanically
# fixed parts (connectors, holes, wire pads, test points, thermistors, the radio module, the stage inductors and the
# back-side capacitors the enclosure expects where they are); the other 245 parts are parked east of the outline at
# 0 degrees (made by place/park.py from the monolith pack's board). A placement names every one of them.
# Everything else (constraints, rules, copper recipe, router options) is the monolith pack's.
# Use: LAYOUT_BOARD=monolith-clean layout.sh init <run>     (a run remembers its pack)
: "${BOARD_TEMPLATE_DIR=$BOARD/template}"
: "${PLAN_C=$LAYOUT/boards/monolith/constraints_plan.json}"
: "${BOARD_EXAMPLE=$BOARD/examples/team-b}"
. "$LAYOUT/boards/monolith/board.sh"

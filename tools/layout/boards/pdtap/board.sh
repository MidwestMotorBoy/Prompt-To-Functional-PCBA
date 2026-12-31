# Board pack: PD Tap (designs/pdtap): USB-C PD sink, 5 V 3 A buck, measured and switched output, STM32G030. 75 parts
# (nine are test pads), 58 x 36 mm, 4 layers (JLC04161H-7628: F.Cu 1 oz, In1.Cu GND plane, In2.Cu power + signal, B.Cu 1 oz; 1.6 mm).
# Clean start: the template holds only the connectors, the button and the holes; the other 70 parts are parked east
# of the outline. The template is written by designs/pdtap/make_start_board.sh (circuit of 2026-12-28: CH224A, TPS22965).
# Second board through the kit (2026-12-10); a pack of data only since 2026-12-16
# (tools/layout/docs/board-pack.md lists every value and its default).
#   stack, plane layers, rules: template/board.kicad_pcb (layer table: In1.Cu "power" = the plane), .kicad_pro, .kicad_dru
#   placement rules: place_rules.json; grade pairs: grade_pairs.json (taken from this folder by name)
#   coupling groups, victims, rubric scales: derived from the constraints (no coup_groups.json / rubric.json here)
#   hot-loop limits: designs/pdtap/limits (found beside designs/pdtap/out/constraints.json)
: "${BOARD_NAME=pdtap}"
: "${BOARD_CONSTRAINTS=$REPO/designs/pdtap/out/constraints.json}"
: "${BOARD_NETLIST=$REPO/designs/pdtap/out/netlist.json}"
: "${HOT_LOOPS=HL_BUCK}"
: "${SOFTNETS=GND}"
# the switching nets and the nets to keep away from them (route quiet step; the coupling grade's groups and victims)
[ -n "${QUIET_AGG+x}" ] || QUIET_AGG='^(SW|BOOT)$'
[ -n "${QUIET_NETS+x}" ] || QUIET_NETS='^(FB|SNS_P|SNS_N|INA_OUT|ISENSE|VIN_SNS|VOUT_SNS|NTC|SDA|SCL|CC1|CC2)$'
# examples/p1: the inputs of designs/pdtap/layout (2026-12-28); the first board's own are in git history
: "${BOARD_EXAMPLE=$BOARD/examples/p1}"

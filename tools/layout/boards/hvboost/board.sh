# Board pack: HV Boost (designs/hvboost): 12 V in, 171 V 25 mA boost (LT3757 + 500 V FET, discontinuous conduction),
# two open-collector high-voltage outputs, 3.3 V LDO and STM32G030. 64 parts, 66 x 40 mm, 4 layers (JLC04161H-7628:
# F.Cu 1 oz, In1.Cu GND plane, In2.Cu mixed, B.Cu 1 oz). Fourth board through the kit (2026-12-16), a clean start:
# the template holds the two screw terminals, the two headers and the four holes (with their land keep-outs); the
# other 60 parts are parked east of the outline at 0 degrees (place/park.py). There is no worked example.
#   What is new on this board: spacing by voltage. Net classes HV (1.25 mm to every other net) and HVmid (0.6 mm) in
#   template/board.kicad_pro, repeated as custom rules in template/board.kicad_dru; the numbers and their source are in
#   designs/hvboost/budgets.json (rules of kind clearance). The hot loop is on the OUTPUT side (HL_BOOST: D201, Q201,
#   R207, C208).
#   stack, plane layers, rules: template/board.kicad_pcb (layer table: In1.Cu "power" = the plane), .kicad_pro, .kicad_dru
#   placement rules: place_rules.json; grade pairs: grade_pairs.json (taken from this folder by name)
#   coupling groups, victims, rubric scales: derived from the constraints
#   hot-loop limits: designs/hvboost/limits (found beside designs/hvboost/out/constraints.json)
: "${BOARD_NAME=hvboost}"
: "${BOARD_CONSTRAINTS=$REPO/designs/hvboost/out/constraints.json}"
: "${BOARD_NETLIST=$REPO/designs/hvboost/out/netlist.json}"
: "${BOARD_BUDGETS=$REPO/designs/hvboost/budgets.json}"
export BOARD_BUDGETS
: "${HOT_LOOPS=HL_BOOST}"
: "${SOFTNETS=GND}"
[ -n "${NET_AT_FMT+x}" ] || NET_AT_FMT='%.0s%s'
# the switching nets and the nets to keep away from them (route quiet step; the coupling grade's groups and victims)
[ -n "${QUIET_AGG+x}" ] || QUIET_AGG='^(HV_SW|GATE|G_SW)$'
[ -n "${QUIET_NETS+x}" ] || QUIET_NETS='^(FBX|CS_P|HV_MON|VC|VC_RC|RT|SS|SDA|SCL|NRST)$'
export QUIET_AGG QUIET_NETS
: "${BOARD_EXAMPLE=$BOARD/examples/none}"   # clean start: no worked example exists for this board

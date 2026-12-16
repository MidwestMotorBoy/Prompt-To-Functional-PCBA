# Board pack: Sensor (designs/sensor): mixed-signal load-cell board. 12-24 V in, LMR16006X buck to 5 V (one hot loop),
# LP5907 analog 3.3 V and AP2112K digital 3.3 V, ADS1220 24-bit ADC on a 4-wire bridge (ratiometric, reference sensed
# at the connector), STM32G030, RS-485. 69 parts, 54 x 36 mm, 4 layers (JLC04161H-7628: F.Cu 1 oz, In1.Cu GND plane,
# In2.Cu power + signal, B.Cu 1 oz; 1.6 mm). Test-set board (2026-12-16): the hard part is quiet analog beside a
# switcher and digital, not power.
# Clean start: the template holds only the four connectors and the four holes; the other 65 parts are parked east of
# the outline at 0 degrees (place/park.py). There is no worked example: a placement names every movable part.
#   stack, plane layers, rules: template/board.kicad_pcb (layer table: In1.Cu "power" = the plane), .kicad_pro, .kicad_dru
#   placement rules: place_rules.json; grade pairs: grade_pairs.json (taken from this folder by name)
#   coupling groups, victims, rubric scales: derived from the constraints (no coup_groups.json / rubric.json here)
#   what the layout must reach (loss, rise, pickup per sensitive net, analog rules): designs/sensor/budgets.json
: "${BOARD_NAME=sensor}"
: "${BOARD_CONSTRAINTS=$REPO/designs/sensor/out/constraints.json}"
: "${BOARD_NETLIST=$REPO/designs/sensor/out/netlist.json}"
: "${BOARD_BUDGETS=$REPO/designs/sensor/budgets.json}"
export BOARD_BUDGETS
: "${HOT_LOOPS=HL_BUCK}"
: "${SOFTNETS=GND}"
# the switching nets and the nets to keep away from them (route quiet step; the coupling grade's groups and victims)
[ -n "${QUIET_AGG+x}" ] || QUIET_AGG='^(SW|BOOT)$'
[ -n "${QUIET_NETS+x}" ] || QUIET_NETS='^(FB|EXC_P|EXC_N|SIG_P|SIG_N|REFP|REFN|AIN_P|AIN_N)$'
export QUIET_AGG QUIET_NETS
: "${BOARD_EXAMPLE=$BOARD/examples/none}"   # clean start: no worked example exists for this board

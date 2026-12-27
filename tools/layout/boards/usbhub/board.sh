# Board pack: USB Hub (designs/usbhub): bus-powered four-port USB 2.0 high-speed hub. USB-C upstream, USB2514B (QFN-36,
# 0.5 mm pitch), 24 MHz crystal, AP7361C 3.3 V LDO, TPS2054 quad port power switch, four USB-A receptacles along the
# top edge, a USBLC6-2SC6 ESD array at every connector. 58 parts, 72 x 42 mm, 4 layers (JLC04161H-7628: F.Cu 1 oz,
# In1.Cu GND plane, In2.Cu power + signal, B.Cu 1 oz; 1.6 mm). Test-set board (2026-12-27): the hard part is five
# 90 ohm high-speed pairs (480 Mbit/s) from five connectors into one QFN.
# Clean start: the template holds only the five connectors and the four holes; the other 53 parts are parked east of
# the outline at 0 degrees. There is no worked example.
#   NO HOT LOOPS: the board has no switching converter. HOT_LOOPS is empty on purpose.
#   stack, plane layers, rules: template/board.kicad_pcb (layer table: In1.Cu "power" = the plane), .kicad_pro
#     (net classes Power, GND and USB: 0.25 mm tracks with a 0.15 mm gap for the 90 ohm pairs), .kicad_dru
#   placement rules: place_rules.json; grade pairs: grade_pairs.json (taken from this folder by name)
#   the design's budgets and layout rules (pairs, impedance, pair spacing, crystal, filters): designs/usbhub/budgets.json
#   part limits: designs/usbhub/limits (found beside designs/usbhub/out/constraints.json)
: "${BOARD_NAME=usbhub}"
: "${BOARD_CONSTRAINTS=$REPO/designs/usbhub/out/constraints.json}"
: "${BOARD_NETLIST=$REPO/designs/usbhub/out/netlist.json}"
: "${BOARD_BUDGETS=$REPO/designs/usbhub/budgets.json}"
: "${HOT_LOOPS=}"
: "${SOFTNETS=GND}"
# no net is declared kind "switching"; the crystal nodes and RBIAS are the quiet nets
[ -n "${QUIET_AGG+x}" ] || QUIET_AGG='^$'
[ -n "${QUIET_NETS+x}" ] || QUIET_NETS='^(XTALIN|XTALOUT|RBIAS|PLLFILT)$'
export BOARD_BUDGETS
: "${IC_PASS_TERMINALS=1}"; export IC_PASS_TERMINALS   # the port switch U301 and the LDO U102 carry current between power nets (tools/copper/roles.py)
: "${EROUTE_PAIR_VIAS=1}"; export EROUTE_PAIR_VIAS   # pairs U-turn from the hub to the ports: runs change layer through via pairs (route/pairs.py)
: "${EROUTE_PAIR_LINKS=1}"; export EROUTE_PAIR_LINKS   # the pair pass lays the connector-to-ESD links first (flow-through, no via)
: "${ROUTE_LAYERS=0,3}"; export ROUTE_LAYERS   # signals on the outer layers only: In2 is the B.Cu pairs' reference (the router's 3V3 and OCS_N3/N4 there cut it under DN2-4)
: "${SPEC_STEPS=$LAYOUT/copper/viaout.py}"; export SPEC_STEPS   # the planner's ground vias go beside small pads, not in them

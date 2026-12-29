# Board pack: H-Bridge (designs/hbridge): 12-24 V brushed DC motor controller, 10 A, DRV8701P + four 5x6 mm N-FETs,
# low-side shunt, 3.3 V buck, STM32G0B1 with CAN and encoder input. 103 parts, 76 x 46 mm, 4 layers (F.Cu, In1.Cu GND,
# In2.Cu power and signals, B.Cu), 2 oz outer / 1 oz inner. Third board through the kit (2026-12-15).
# Clean start: the template holds only the screw terminals, the CAN, encoder and SWD connectors and the four holes; the
# other 97 parts are parked east of the outline at 0 degrees (place/park.py). There is no worked example: a placement
# names every movable part.
: "${BOARD_NAME=hbridge}"
: "${BOARD_TEMPLATE_DIR=$BOARD/template}"
: "${BOARD_CONSTRAINTS=$REPO/designs/hbridge/out/constraints.json}"
: "${BOARD_NETLIST=$REPO/designs/hbridge/out/netlist.json}"
: "${HOT_LOOPS=HL_HB_A;HL_HB_B;HL_BUCK}"
: "${SOFTNETS=GND}"
[ -n "${ROUTE_SKIP+x}" ] || ROUTE_SKIP='^(GND)$'
[ -n "${NET_AT_FMT+x}" ] || NET_AT_FMT='%.0s%s'
: "${PLANNER=$LAYOUT/copper/planner/plan_copper_p.py}"
: "${PLAN_C=$BOARD/constraints_plan.json}"   # = designs/hbridge/out/constraints.json + copper.terminals for SW_3V3 (remake after a schematic change)
# the planner's rule switches as PD Tap used them (team E's Monolith set minus --pinesc_refs); untested choices for this board
: "${PLAN_OPTS=--sealed=1 --taps=1 --joinfix=1 --epstrip=1 --directjoin=1 --nogrow_dead=1 --gndesc=1 --connesc=1 --gndpair=1}"
: "${BUS4=}"
: "${BUS4B=--net=GND --layer=B.Cu --mode=fill --prio=0 --soft=1}"
: "${EROUTE_OPTS_DEFAULT=}"
: "${IMPROVE_OPTS=}"
export IMPROVE_OPTS
# switching copper (aggressors) and the nets to keep away from it (victims)
[ -n "${QUIET_AGG+x}" ] || QUIET_AGG='^(MOT_A|MOT_B|SW_3V3|GH1|GH2|G_HS1|G_HS2|GL1|GL2|G_LS1|G_LS2|CPH|CPL)$'
[ -n "${QUIET_NETS+x}" ] || QUIET_NETS='^(SNS_P|SNS_N|SO|ISENSE|VREF|VM_SNS|FB_3V3|ENC_A|ENC_B|ENC_I|ENC_A_IN|ENC_B_IN|ENC_I_IN|CANH|CANL|CAN_TX|CAN_RX)$'
export QUIET_AGG QUIET_NETS
: "${BOARD_EXAMPLE=$BOARD/examples/none}"   # clean start: no worked example exists for this board
# grading: placement-proxy pairs of this board; the hot-loop gate's reference file (template/hand_hot.json) is empty
# because there is no hand-routed H-Bridge to compare with. LIMITS: the part limits the hot-loop gate reads.
: "${GRADE_PAIRS=$BOARD/grade_pairs.json}"
: "${GRADE_LIMITS=$REPO/designs/hbridge/limits}"
export GRADE_PAIRS GRADE_LIMITS
export HOT_LOOPS_N=3   # grade/score.py: how many hot loops must pass tier 1

# Board pack: PD Tap (designs/pdtap): USB-C PD sink, 5 V 3 A buck, measured and switched output, STM32G030. 60 parts,
# 58 x 36 mm. Clean start: the template holds only the connectors, the button and the holes; the other 54 parts are
# parked east of the outline. Second board through the kit (2026-12-10): everything here that copies Monolith is marked.
: "${BOARD_NAME=pdtap}"
: "${BOARD_TEMPLATE_DIR=$BOARD/template}"
: "${BOARD_CONSTRAINTS=$REPO/designs/pdtap/out/constraints.json}"
: "${BOARD_NETLIST=$REPO/designs/pdtap/out/netlist.json}"
: "${HOT_LOOPS=HL_BUCK}"
: "${SOFTNETS=GND}"
[ -n "${ROUTE_SKIP+x}" ] || ROUTE_SKIP='^(GND)$'
[ -n "${NET_AT_FMT+x}" ] || NET_AT_FMT='%.0s%s'
: "${PLANNER=$LAYOUT/copper/planner/plan_copper_p.py}"
: "${PLAN_C=$BOARD/constraints_plan.json}"   # = designs/pdtap/out/constraints.json + copper.terminals for SW (remake after a schematic change)
# MONOLITH: the planner's rule switches as team E used them, minus --pinesc_refs (a Monolith part)
: "${PLAN_OPTS=--sealed=1 --taps=1 --joinfix=1 --epstrip=1 --directjoin=1 --nogrow_dead=1 --gndesc=1 --connesc=1 --gndpair=1}"
: "${BUS4=}"
: "${BUS4B=--net=GND --layer=B.Cu --mode=fill --prio=0 --soft=1}"
: "${EROUTE_OPTS_DEFAULT=}"
: "${IMPROVE_OPTS=}"
export IMPROVE_OPTS
[ -n "${QUIET_AGG+x}" ] || QUIET_AGG='^(SW|BOOT)$'
[ -n "${QUIET_NETS+x}" ] || QUIET_NETS='^(FB|SNS_P|SNS_N|INA_OUT|ISENSE|VIN_SNS|VOUT_SNS|NTC|SDA|SCL|CC1|CC2)$'
export QUIET_AGG QUIET_NETS
: "${BOARD_EXAMPLE=$BOARD/examples/p1}"
# grading: the placement-proxy pairs of this board; the hot-loop gate's reference file (template/hand_hot.json) is
# empty because there is no hand-routed PD Tap to compare with. LIMITS: the part limits the hot-loop gate reads.
: "${GRADE_PAIRS=$BOARD/grade_pairs.json}"
: "${GRADE_LIMITS=$REPO/designs/pdtap/limits}"
export GRADE_PAIRS GRADE_LIMITS
export HOT_LOOPS_N=1   # grade/score.py: how many hot loops must pass tier 1

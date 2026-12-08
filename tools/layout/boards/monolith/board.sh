# Board pack: Monolith (6-layer USB-PD power bank, two mirrored ports). Sourced by tools/layout/env.sh after REPO,
# LAYOUT and BOARD are set. Another board supplies its own folder with the same variables. Each value can be
# overridden by setting the variable in the environment first (empty counts as set).
: "${BOARD_NAME=monolith}"
# template board: board.kicad_pcb (hand placement, no routing), board.kicad_pro (net classes), board.kicad_dru (rules)
: "${BOARD_TEMPLATE_DIR=$REPO/tools/score/template}"
# terminals, currents, power nets, hot loops: the scoring constraints (dc_score.py, hot_score.py, roles.py)
: "${BOARD_CONSTRAINTS=$REPO/tools/floorplan/example/monolith/constraints.json}"
: "${BOARD_NETLIST=$REPO/tools/floorplan/example/monolith/netlist.json}"
# the seven switching hot loops (names in BOARD_CONSTRAINTS), ';'-separated, for grading
: "${HOT_LOOPS=HL_3V3;Port 1/HL_5V;Port 1/HL_IN;Port 1/HL_OUT;Port 2/HL_5V;Port 2/HL_IN;Port 2/HL_OUT}"
# plane / soft-pour nets: the router may cross their soft pours and lands on them by via; etidy and pass 1 skip them
: "${SOFTNETS=GND,PACK_P,3V3}"
[ -n "${ROUTE_SKIP+x}" ] || ROUTE_SKIP='^(GND|PACK_P|3V3)$'
# short net names in copper.txt / routes.txt: NAME@N -> printf(NET_AT_FMT, N, NAME)
[ -n "${NET_AT_FMT+x}" ] || NET_AT_FMT='/USB Port %s/%s'
# --- copper recipe (planner P + hand copper), as team E used it
: "${PLANNER=$LAYOUT/copper/planner/plan_copper_p.py}"
# planner-only constraints (terminal overrides: PPHV pours only at the PD pin, the shunt and its capacitor)
: "${PLAN_C=$BOARD/constraints_plan.json}"
: "${PLAN_OPTS=--sealed=1 --taps=1 --joinfix=1 --epstrip=1 --directjoin=1 --nogrow_dead=1 --gndesc=1 --connesc=1 --pinesc=1 --pinesc_refs=U501 --pinesc_near=1 --gndpair=1}"
# PACK_P second copy on In4 (strip tree + full copy inside the box round the pack switch), soft GND fill on B.Cu
: "${BUS4=--mode=strip+copy --w=3 --box=88,100,122,140}"
: "${BUS4B=--net=GND --layer=B.Cu --mode=fill --prio=0 --soft=1}"
# router options for every pass: signal tracks pay 1.0 per cell to cross the soft PACK_P pour on In2 (layer index 2)
: "${EROUTE_OPTS_DEFAULT=--softpen=PACK_P:2:1.0}"
# worked example (team E placement, hand copper, Kelvin taps)
: "${BOARD_EXAMPLE=$BOARD/examples/team-e}"

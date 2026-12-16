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
: "${PLAN_OPTS=--sealed=1 --taps=1 --joinfix=1 --epstrip=1 --directjoin=1 --nogrow_dead=1 --gndesc=1 --connesc=1 --pinesc=1 --pinesc_refs=U501 --pinesc_near=1 --gndpair=1 --latejoin=1}"
# PACK_P second copy on In4 (strip tree + full copy inside the box round the pack switch), soft GND fill on B.Cu
: "${BUS4=--net=PACK_P --from=In2.Cu --layer=In4.Cu --mode=strip+copy --w=3 --box=88,100,122,140 --min_a=2}"
: "${BUS4B=--net=GND --layer=B.Cu --mode=fill --prio=0 --soft=1}"
# router options for every pass: signal tracks pay 1.0 per cell to cross the soft PACK_P pour on In2 (layer index 2);
# one signal width (0.15 mm everywhere instead of 0.2 with 0.15 necks: no width steps along a track)
: "${EROUTE_OPTS_DEFAULT=--softpen=PACK_P:2:1.0 --w=0.15 --neck=0.15}"
# improve step only: the pack sheet on In2 is the dearest copper on the board to cut (measured: the signal tracks on
# it cost 0.07 to 0.08 W; at 6 per cell the step moves about half of them off it, 15 buys no more)
# the pack sheet price for the improve step, as above
: "${IMPROVE_OPTS=--softpen=PACK_P:2:6}"
# retree and quiet steps only: a track through a hot loop's area pays 6 per cell on every layer, a via 4 times that.
# (In the routing passes that price left a net open; inside improve it made a route cut a switch-node pour and the
# whole step was refused. Retree puts a net back when the new tree is not better.)
: "${LOOK_OPTS=--hotpen=6}"
export LOOK_OPTS
export IMPROVE_OPTS
# quiet step of the route (regular expressions on full net names): the nets that switch, and the nets to keep away
# from their copper (charger analog, feedback, gauge analog, I2C: the grade's Noise victims without the current-sense
# nets, which sit on 100 nF and more and pick up microvolts)
[ -n "${QUIET_AGG+x}" ] || QUIET_AGG='/(SW1|SW2|BTST1|BTST2|HIDRV1|HIDRV2|HG1|HG2|SW_5V|BST_5V|SW_3V3)$'
[ -n "${QUIET_NETS+x}" ] || QUIET_NETS='/(ILIM|FSW|TS|TS[1-4]|SS_5V|SCL|SDA|I2CC_SCL|I2CC_SDA)$|^(SCL|SDA)$|Net-\(U[45]03-(FB|FBG|ICHG|ACOV|ACUV)\)|Net-\(U[45]0[46]-FB\)|Net-\(U101-(VC[1-4]|PBI|BAT|PACK|SMB[CD])\)|Net-\(U102-V[1-4]\)'
export QUIET_AGG QUIET_NETS
# worked example (team E placement, hand copper, Kelvin taps)
: "${BOARD_EXAMPLE=$BOARD/examples/team-e}"
# lowest loop total a bench board has reached, per kind of hot loop (nH): the target `layout.sh hot` prints beside each loop
# (re-solved 2026-12-15 with the fixed solver over 10 bench boards; before: HL_3V3=0.99 HL_5V=0.71 HL_IN=0.71 HL_OUT=0.72)
: "${HOT_REF=HL_3V3=0.91 HL_5V=0.59 HL_IN=0.66 HL_OUT=0.68}"
export HOT_REF
# lowest planned copper loss a bench board has reached, per kind of power net (W, last part of the net name): the
# target `layout.sh place` and `layout.sh loss` print beside each net (five bench placements, 2026-12-10)
: "${LOSS_REF=CELL_P=0.068 CELL_P_RAW=0.021 FET_MID=0.004 AC_SNS_N=0.005 BAT_SNS_P=0.006 PP5V=0.003 PPHV=0.003 SW1=0.010 SW2=0.009 VBUS=0.036 CELL_N=0.007 PACK_P=0.167 GND=0.190}"
export LOSS_REF
# power nets (short names) that may still show in power_open after the copper plan: they land on their planes by via
# in the route (GND at the cell connectors) or are a known false alarm of the scorecard (3V3 at L201). Any other
# power net open after `layout.sh place` gets a WARN POWEROPEN line: hand copper before routing
: "${POWER_OPEN_OK=GND 3V3}"
export POWER_OPEN_OK
# return-net terminals of small parts (capacitors, IC ground pins, LEDs) at 1 A each, the rule every Monolith bench
# board was scored with; new packs leave it unset and get currents derived from the declared nets (copper/roles.py)
: "${RETURN_TERMINAL_A=1}"
export RETURN_TERMINAL_A
# --- grading and checks: every file the kit reads for this board comes from here (nothing in the kit falls back to it)
# placement rules (fixed parts, clearances, top_only, plane nets ...), the placement-proxy pairs of the grade
: "${PLACE_RULES=$LAYOUT/boards/monolith/place_rules.json}"
: "${GRADE_PAIRS=$LAYOUT/boards/monolith/grade_pairs.json}"
# the hot-loop gate's part limits (limits/<part>.json + limitsmap.json beside the folder)
: "${GRADE_LIMITS=$REPO/spikes/02-seeded-faults/limits}"
# power opens the gate allows: the 3V3 scorecard false alarm at L201
: "${GRADE_ALLOW_OPEN=3V3:L201}"
# rubric point scales (set on this board), the coupling solve's seven switch groups and its victim categories
: "${RUBRIC=$LAYOUT/boards/monolith/rubric.json}"
: "${COUP_GROUPS=$LAYOUT/boards/monolith/coup_groups.json}"
: "${COUP_VICTIMS=$LAYOUT/boards/monolith/coup_victims.json}"
# power-path parts coloured in the grade's place.png
: "${POWER_PARTS=U401,U501,U403,U503,J401,J501,L401,L501,Q401,Q402,Q403,Q404,Q501,Q502,Q503,Q504,R424,R427,R524,R527,U404,U504,L402,L502,U201,U204,L201,Q101,Q102,RS101,J113,F102,U101}"

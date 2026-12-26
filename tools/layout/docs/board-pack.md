# Board packs: what the kit needs to know about a board

A board pack is a folder `tools/layout/boards/<name>/` of data files. The kit's code names no board, part, net or
layer of any board: everything board-specific comes from the pack, from the circuit code's `constraints.json` and
`netlist.json` the pack points to, and from the pack's template board files. A new board needs a new pack, not code
edits. Packs in this repository: `monolith` (the hand placement), `monolith-clean` (clean start; sources `monolith`),
`pdtap` (4 layers, a pack of data only), `hbridge` (4 layers, discrete H-bridge, clean start).

Pick a pack with `LAYOUT_BOARD=<name>` (or a path) at `layout.sh init`. A run records its pack (`<run>/board.path`) and
every later subcommand uses it; `LAYOUT_BOARD` naming another pack for an existing run is refused, and so is `init`
on a run folder made with another pack. Without `LAYOUT_BOARD`, `init` takes the default pack
(`boards/default.txt`, `monolith` in the full repository, the checkout's pack in a bench checkout) and says so in a
line that starts with `===`.

## Files of a pack

| File | Needed | What it holds | Without it |
|---|---|---|---|
| `board.sh` | yes | the variables below (bash, `: "${VAR=value}"` so the environment can override) | not a pack |
| `template/board.kicad_pcb` | yes | the start board: outline, holes, fixed parts placed, every other part parked beside the outline. **Its layer table and stack-up are the board's stack** (see "Stack") | - |
| `template/board.kicad_pro` | yes | net classes and their patterns, board minimums: the router's clearance, via size and drill, hole to hole, edge clearance | - |
| `template/board.kicad_dru` | yes | custom rules: `edge_clearance`, the `clearance` rule whose condition names `HighCurrent` (the router's HighCurrent-to-signal clearance), other `clearance` rules by net class (held by planner, router and cleanup, core.md), pad-hole spacing, footprint exceptions | rule values from the `.kicad_pro` only |
| `template/hand_hot.json` | no | reference loop inductances (`hot_score.py` output of a known-good board) for the hot-loop table | no reference column |
| `place_rules.json` | no | placement rules: `fixed`, `fixed_prefix`, `top_only`, `plane_nets`, `pour_nets`, `power_parts`, `near`, check limits (`place/pcheck.py`, `room.py`, `flow.py`, the grade's `top_side_only` line) | checks with built-in limits, no fixed-part list, no `top_side_only` line (said once) |
| `grade_pairs.json` | no | placement-proxy pairs `[[refA, refB, limit_mm, why], ...]`, `ports` (block digits, `{p}` in a ref), `mirror_parts` | no pair lines; mirror lines only with two or more ports |
| `coup_groups.json` | no | coupling aggressor groups `[[name, [board nets], volts], ...]` | derived (see "Derived") |
| `coup_victims.json` | no | victim categories `{"categories": [[cat, regex on the last part of the net name], ...], "scored": [...], "ports": {...}, "labels": {...}}` | derived |
| `rubric.json` | no | point scales: `ringing {on: sum or mean, ref_nH, slope}`, `losses {ref_W, slope, rise_K, rise_slope}`, `noise {an_mV or an_mV_per_victim, i2c_mV, n10_mV, n10_points, cross_points}` | derived |
| `examples/<x>/` | no | worked example: `moves.txt`, `copper.txt`, `routes.txt`, `plan.env` (`init <run> example`); full repository only | `init` starts with no moves |

The file names above are found in the pack folder by name; `board.sh` can point any of them elsewhere with the
variable in the next table (a pack that sources another pack's `board.sh` must, since lookups are in its own folder).

## Variables of `board.sh` and their defaults (`env.sh` fills what the pack leaves unset)

| Variable | Default | Used for |
|---|---|---|
| `BOARD_NAME` | the folder name | names in outputs |
| `BOARD_TEMPLATE_DIR` | `$BOARD/template` | start board, net classes, rules, stack |
| `BOARD_CONSTRAINTS` | none (required) | circuit code's constraints: nets with `current_a`, `kind` (`power`, `switching`, `sensitive`), `swing_v`, `max_v`; `hot_loops`; `kelvin`; `draw` (converters: `sw`, `fb`, `inductor`, ...); `pin_pads`; `heat`; `serves` |
| `BOARD_NETLIST` | none (required) | netlist.json (part values and libraries for the hot-loop gate) |
| `HOT_LOOPS` | every `hot_loops` entry of the constraints | the loops the grade solves, `;`-separated; the gate wants all of them to pass tier 1 (`HOT_LOOPS_N` overrides the count) |
| `GRADE_LIMITS` | `designs/<x>/limits` beside `designs/<x>/out/constraints.json` | part limits of the hot-loop gate (`<dir>map.json` beside the folder) |
| `BOARD_BUDGETS` | `budgets.json` in the design folder that holds `out/constraints.json` (`designs/<x>/budgets.json`), when it exists | the design's own budgets and layout rules (`docs/budgets.md`): budget points and `margins` in the grade, operating modes of the DC loss, `rules_check.py`. Set to nothing to grade on the rubric scales |
| `GRADE_ALLOW_OPEN` | empty | power opens the gate allows, `NET:REF[+REF],...` (Monolith `3V3:L201`) |
| `PLACE_RULES`, `GRADE_PAIRS`, `RUBRIC`, `COUP_GROUPS`, `COUP_VICTIMS` | the pack's file of that name, else none | as in the table of files |
| `POWER_PARTS` | from the constraints: drawn converters and their inductors, output FETs, sense resistors; hot-loop switches; Kelvin shunts; parts with heat | parts coloured in the grade's `place.png` |
| `SOFTNETS` | `GND` | plane and soft-pour nets (router, tidy, view, coupling's plane total, placement `plane_nets` default) |
| `ROUTE_SKIP` | `^(<SOFTNETS>)$` | nets left out of route pass 1 |
| `RETURN_NET` | `GND` | the net of the default `BUS4B` fill |
| `PLANE_LAYERS` | the layers the template's layer table types `power` | plane layers (router does not route on them; planner pours the return net there). Comma list of names |
| `ROUTE_LAYERS` | every layer that is not a plane | router layers, names or indices |
| `ROUTE_RULES` | from `.kicad_pro` / `.kicad_dru` | override any rule value: `clr=0.15,hc_clr=0.25,edge=0.25,via_d=0.45,via_drill=0.3,hole_to_hole=0.2,zclr=0.2` |
| `PLANNER`, `PLAN_C` | `copper/planner/plan_copper_p.py`, `BOARD_CONSTRAINTS` | copper planner and its constraints (a pack may add `copper.terminals` / `copper.late` in its own constraints file) |
| `PLAN_OPTS` | `--sealed=1 --taps=1 --joinfix=1 --epstrip=1 --directjoin=1 --nogrow_dead=1 --gndesc=1 --connesc=1 --gndpair=1` | planner rule switches (Monolith adds `--pinesc=1 --pinesc_refs=U501 --pinesc_near=1 --latejoin=1`) |
| `BUS4` | empty | a second copy of a bus net on a plane layer (`bus4.py`; `--net` required, `--from` defaults to the net's largest inner pour, `--layer` to the last plane layer). Monolith: `--net=PACK_P --from=In2.Cu --layer=In4.Cu --mode=strip+copy --w=3 --box=88,100,122,140 --min_a=2` |
| `BUS4B` | `--net=$RETURN_NET --layer=B.Cu --mode=fill --prio=0 --soft=1` | soft return-net fill on the bottom |
| `EROUTE_OPTS_DEFAULT` | `--w=0.15 --neck=0.15` | router options of every pass (`--softpen=NET:LAYER:PRICE`: LAYER an index or a name) |
| `IMPROVE_OPTS`, `LOOK_OPTS` | empty | router options of the improve step; of the retree and quiet steps (`--hotpen=6`) |
| `QUIET_AGG`, `QUIET_NETS` | empty | regexes on full net names: switching nets and the nets to keep away from them (route quiet step, cleanup, coupling groups and victims when derived) |
| `NET_AT_FMT` | `%s/%s` | `NAME@N` short names in `copper.txt` / `routes.txt` (Monolith `/USB Port %s/%s`) |
| `HOT_REF`, `LOSS_REF` | empty | best bench values per loop kind / power net, printed beside the results |
| `RETURN_TERMINAL_A` | `derived` | current of a small part's return-net pads in the DC score: the largest declared current on its own or a neighbour's power net, at most 1 A (`1`: 1 A each, Monolith's older rule) |
| `POWER_OPEN_OK` | the `SOFTNETS` nets | power nets that may stay open after the copper plan without `WARN POWEROPEN` |
| `BOARD_EXAMPLE` | none | the worked example folder |

## Stack

The router, the copper planner, the DC and thermal scores, the loop and coupling solvers and the pictures read the
board's own copper layers and stack-up from the template board (and every board made from it):

- copper layers: the layer table (`(layers (0 "F.Cu" signal) (4 "In1.Cu" power) ...)`);
- plane layers: the inner layers typed `power` there (Board Setup > Board Stackup > Physical Stackup... and the
  layer type in Board Setup > Layers), or `PLANE_LAYERS`. A board of 4 or more layers with no plane gets
  `WARN NOPLANE` from the planner;
- thickness and height of each copper layer: the `(stackup)` block (copper `thickness`, dielectric thickness);
- routing layers: every layer that is not a plane, with prices top 1.25, bottom 1.35, inner 1.0, planes 9, and
  alternating preferred directions when there are two or more inner routing layers. Kelvin taps arrive on the last
  inner routing layer (B.Cu on a 2-layer board); `routes.txt` may name layers (`In2`, `B`) or give indices.

Tested: Monolith 6 layers (F, In1 GND, In2, In3, In4 GND, B; 2 oz outer); PD Tap 4 layers (F, In1 GND, In2 power and
signal typed `mixed`, B; 1 oz outer, 0.5 oz inner). A 2-layer board has no plane: GND is the soft `BUS4B` fill.

## Derived when the pack has no file

- **Coupling groups** (`tools/copper/boardpack.py switch_groups`): one group per net of kind `switching` in the
  constraints, at its `swing_v` (else `max_v`), with the `QUIET_AGG` nets tied to it through a small part (boot
  capacitor, gate resistor, the switch FET's gate); never through an IC, an inductor or a connector, never to another
  switching net. On Monolith this gives exactly the seven typed-in groups (net for net); the pack keeps its file
  because its typed voltages (20 V, 16.8 V) are not the constraints' swings (22 V, 17 V).
- **Victims**: Current sense (Kelvin `pos`/`neg`), Regulator feedback (the converters' `fb`/`sense` pins: by pin
  name, or by net name on a board made from the netlist), I2C / SMBus (SCL, SDA, SMBC, SMBD by name), Analog (other
  `QUIET_NETS` matches and nets of kind `sensitive`); all scored; aggressors are never victims.
- **Budgets come first**: with a `budgets.json` (`BOARD_BUDGETS`) Ringing, Losses and Noise are points against the
  design's own limits and the scales below are used only for a line the file gives no budget for.
- **Rubric**: Ringing on the mean loop: `20 - (mean nH - 5.5/7) * 35` (Monolith's `20 - (sum - 5.5) * 5` over seven
  loops, per loop); loops whose switch is several parts (a discrete half bridge) take that reference times the mean
  number of parts on their paths and the slope divided by it (H-Bridge: 2.10 nH, 13.1 per nH). Losses: `ref_W = 0.074 x declared heat` (Monolith 1.1 W on 14.85 W), slope `16.5 / ref_W`. Noise:
  `an_mV = 8.8 mV x scored victims` (Monolith 150 mV on 17). The grade's `score.json` has the scales used
  (`scales`).
- **Switch-node copper**: a converter with built-in switches (`draw[REF].sw` on an IC) has its switch pin as a
  current terminal when the switch node declares `current_a`; `place` prints `WARN NOCURRENT` for a net between a
  switch pin and an inductor that declares none.

## Checklist for a new board

1. Circuit code: every power net with `current_a` and `kind`; switch nodes `kind: switching` with `current_a`,
   `swing_v`, `edge_ns`; `hot_loops`, `kelvin`, `draw` for each converter; `heat` per hot part. A hot loop's
   `switch_pins` are the pins its current passes from supply to return, in order: `["U1.VIN", "U1.PGND"]` for one
   package; for a switch of several parts each part's way in and way out, e.g. a discrete half bridge with a
   low-side shunt `["Q1.D", "Q1.S", "Q2.D", "Q2.S", "R1.1", "R1.2"]`, a buck with a catch diode
   `["U1.VIN", "U1.SW", "D1.K", "D1.A"]` (`tools/floorplan/hotpath.py`; the kernel checks the path). The loop solve
   (`hot`, `grade --hot`) takes the first part as the switch and the others as conducting; the gate takes the first
   part's limits and the switch node's current and edge time. Build
   `out/constraints.json` and `out/netlist.json`; `limits/` + `limitsmap.json` for the hot-loop gate.
   `budgets.json` beside them (`docs/budgets.md`): the operating point, the copper-loss budget and rise limit with
   their reasons, `modes` when current paths exclude each other (a bridge), a limit for each loop that matters,
   pickup limits for the victims, and the layout rules the circuit really has (pairs, crystal, clearances,
   keep-outs, lengths, decoupling). Without it the board is graded on scales derived from Monolith.
2. Start board (`tools/import/netlist_to_board.py` with `mech.json`), then `park.py`: fixed parts placed, the rest
   parked. Set the stack in it: layer count, layer types (`power` for each GND plane, `mixed` for an inner layer that
   carries power pours and signals), the stack-up thicknesses of your fab.
3. `board.kicad_pro`: net classes `HighCurrent`, `Power`, `GND`, `GateDrive`, `Kelvin` (the kit reads these names)
   and their patterns; Default clearance, via size and drill. `board.kicad_dru`: edge clearance, the HighCurrent
   clearance rule, footprint exceptions (check every chosen footprint against the fab rules).
4. `board.sh`: `BOARD_CONSTRAINTS`, `BOARD_NETLIST`, `HOT_LOOPS` (or leave it to the constraints), `SOFTNETS`,
   `QUIET_AGG`, `QUIET_NETS`; anything else only when the default does not fit.
5. `place_rules.json` (fixed parts, top only, `near` list) and `grade_pairs.json`; `rubric.json` only to pin scales.
6. `LAYOUT_BOARD=<name> layout.sh init <run>`: check the `===` line names your pack, then `moves`, `place` (read
   `WARN NOCURRENT`, `WARN NOPLANE`, `POWEROPEN`), `route` (the first log line `stack:` names layers, planes, routing
   layers and rule values: check them), `clean`, `grade --hot`. With a budgets file: `rules <run> cu` after
   `place` (an `ERROR` line is a rule that names a net or part the board does not have: fix the file).
7. Bench checkout for the board: `docs/layout-bench/make_checkout.sh <dest> [ref] --board=<name>`.

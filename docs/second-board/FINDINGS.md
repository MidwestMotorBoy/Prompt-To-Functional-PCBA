# Second board through the flow: what held, what broke (2026-12-10)

Board: PD Tap (`designs/pdtap`), 60 parts, one buck, one shunt, one MCU. One agent, one cloud session, about 30
minutes of wall time from an empty folder to gerbers, the two missing tools included. The point was to find what is tied to
Monolith. Numbers are from the tools; nothing was built or ordered.

## Short version

- The layout kit carried over far better than its own README says. With a board pack of five small files the
  placement check, via-site check, copper planner, router, cleanup and gate all ran unchanged, and the board routed
  to 0 unconnected / 0 DRC errors on the first route, in 1 minute (Monolith: 10 to 45).
- The flow had two missing links, not weak ones: nothing turned a netlist into a first board, and nothing made fab
  files. Both are now small tools (`tools/import/netlist_to_board.py`, `tools/fab/make_fab.sh`).
- What is really Monolith-only: the layer stack in the router, the coupling (noise) solve, the rubric's point
  scale, and several defaults in the grade. They are listed below with the file and line of each.
- The weakest stage on a new design is not layout. It is getting datasheet facts and stock: this session could not
  download a single datasheet PDF, and has no distributor access.

## Broke: needed new code or a fix

| # | Stage | What happened | What I did | Proper fix |
|---|---|---|---|---|
| 1 | Schematic to board | No tool makes the first `.kicad_pcb` from the code netlist; `kicad-cli` cannot run "Update PCB from Schematic" | Wrote `tools/import/netlist_to_board.py`: settings from a template board, outline, holes and fixed parts from `mech.json`, a footprint per part, nets by pad number, a pin/pad check that stops the build | Keep; add net classes from the constraints so `.kicad_pro` is generated too (I edited Monolith's by hand) |
| 2 | Sheet drawing | A two-pin connector (screw terminal) was drawn as if it were a capacitor and left unconnected; the netlist check caught it (4 differences) | Fix in `spikes/01-blocks-as-code/design/draw.py`: a two-pad part whose pins are not in line is drawn as an IC | Done. Not re-run on Monolith (its symbol library is not in the repo) |
| 3 | Grade gate | `grade/score.py` passes the hot-loop line only if exactly 7 loops pass | `HOT_LOOPS_N` environment value, default 7, set to 1 in the pack | Count the loops in `HOT_LOOPS` |
| 4 | Grade, hot loops | `grade.sh` always passes `template/hand_hot.json` (the hand board's loops) to the gate and dies without it | Empty `{}` file in the pack | Make the reference optional |
| 5 | Grade, limits | The hot-loop gate reads Monolith's limits folder unless `GRADE_LIMITS` is set; with the wrong folder it fails with "no rating, supply voltage or current", which reads like a design fault | `GRADE_LIMITS` in the pack's `board.sh` | Take it from the board pack by default |
| 6 | Grade, noise | `compare/coup.py` has Monolith's seven switch groups typed in (`GROUPS`, line 27) and crashes on any other board (`min() of empty`) | Graded with `--no-coup`; the Noise line is missing | Build the groups from `constraints.json` (`kind: switching` nets) and the victims from `QUIET_NETS` |
| 7 | Fab files | No tool; the skill describes the steps for Monolith's folder | Wrote `tools/fab/make_fab.sh` + `bom_cpl.py`: refilled DRC, board pads against the netlist, gerbers, drill, BOM, CPL, order notes with the board's hash | Keep; add a rotation table per footprint for JLC, and a silkscreen pass |

## Monolith-specific hacks I had to use

| # | Where | Hack |
|---|---|---|
| 8 | Router `route/er.py` line 27 | Six layers with In1/In4 as ground are fixed in the code. PD Tap is naturally a 4-layer board; I gave it Monolith's 6-layer 2 oz stack so the router would run. A 4-layer run was not tried |
| 9 | Board setup | Stack-up, design rules, `.kicad_pro` net classes and `.kicad_dru` were copied from Monolith's template and edited by hand (net class patterns, the USB-C connector's name in two rules) |
| 10 | Planner options | `PLAN_OPTS` are team E's switches for Monolith minus `--pinesc_refs`. They worked unchanged; nobody knows which of them matter here |
| 11 | Copper terminals `tools/copper/roles.py` | A buck with built-in switches has its SW pin on a small IC pad, which the terminal rule does not take as a current terminal, so the planner laid no switch-node copper. Needed `copper.terminals` in a planner constraints file plus one hand `box` in `copper.txt` (the node passes under the input capacitor). Monolith's small bucks have the same gap: their SW nets carry no declared current and are routed as signal tracks |
| 12 | Rubric | Ringing points are `20 - (nH - 5.5) * 5`, a scale set by Monolith's seven loops; Losses likewise. PD Tap scores 20 and 15 without meaning anything. Only the gate and the raw numbers transfer |
| 13 | Placement proxies | `grade/place_proxy.py` wants two ports (`p1, p2 = cfg['ports']`) and crashes after printing the pair table when a board has one |
| 14 | DC score roles | GND "terminals" got 1 A each for LEDs, the button and the gate FET; SW is missing from the loss table. Harmless here (0.017 W), wrong in principle |
| 15 | Kelvin taps | `routes.txt` taps arrive by via on an inner layer, built for Monolith's shunts. Here the filter resistors sit next to the shunt on the top side, so the taps are two `dropz` + `track` lines by hand. The planner printed `taps null` and nothing checks the result |

## Held without change

`layout.sh init / parts / pinmap / moves / sites / place / route / clean / view / pads / hcheck`, the placement
check with a new rules file (it found a real overlap and three walled MCU pins on my first try), `park.py`, the copper
planner's pours and hot-loop hull, the improve and quiet steps, the cleanup pass, the hot-loop solver and its tier-1
gate, the intent gate, the review packet, the kernel and the buck drawing template.

## Things the flow does not have at all

1. **Datasheets.** Vendor hosts are blocked from the cloud container and page summaries lose tables. Limits files
   for this board carry "UNVERIFIED" quotes; `intent_check.py verify` could not run. The flow needs a datasheet
   fetch step that runs where the network allows it (Logan's PC or an allowed host list) and stores the PDFs.
2. **Sourcing.** No stock or price lookup ran. Five part numbers were confirmed by web search, the rest are from
   memory, seven BOM lines have none, and one chosen part (the inductor) turned out to be under-rated only because a
   search result happened to show its current. A sourcing gate should fail the build on "no stock data".
3. **Requirements stage.** The prompt's open questions were answered by assumption; there is no tool or template
   that asks them and records the answers.
4. **Mechanical input.** `mech.json` (outline, holes, fixed parts and turns) was written by hand, with the turns found
   by trial. Connector orientation against a board edge should be derived from the footprint.
5. **Declaration checks.** I forgot `current_a` on the switch node and the planner silently treated a 3 A net as a
   signal. The kernel could flag a net between a switch pin and an inductor that has no current.
6. **Silkscreen and assembly outputs.** Reference text overlaps (131 silk warnings); CPL rotations for JLC are
   unchecked; planner vias sit in power pads.
7. **Review by a second agent, bring-up plan, firmware stub.** Not run or not present.

## Small kit notes

- `layout.sh init` silently uses the `monolith` pack when `LAYOUT_BOARD` is not set in the shell; I started a
  PD Tap run on the Monolith template that way. Print the pack in a line that is hard to miss, or refuse when the
  run folder holds files of another board.
- The placement check's `DECAP` rule treats every `serves=` capacitor as decoupling (it flagged a gate timing
  capacitor).
- `pinmap` on a SOT-23-6 names the corner pins "N" and "S" sides; fine once you know.
- The stock KiCad NexFET footprint has pads 0.14 mm apart, under the 0.15 mm rule: one pad-pair DRC rule in the
  pack. A generated board needs a "footprint against fab rules" check when the part is chosen, not at DRC.
- This branch is cut from `main`, so it does not have the hand-made-look work of PR 9; the PD Tap tracks show the
  planner's fat diagonal stubs that work removes.

## Status (2026-12-16, branch gen-kit: the kit made board-agnostic)

PD Tap is now a 4-layer board pack of data only (`tools/layout/boards/pdtap`: F.Cu, In1.Cu GND plane, In2.Cu power
and signal, B.Cu; JLC 1.6 mm, 1 oz outer). It went init, place, route, clean, grade --hot with no code edit: 0
unconnected, 0 DRC errors, gate pass, a Noise line, points on scales derived from the board. What was done per item
(`tools/layout/docs/board-pack.md` has every pack value and its default):

| # | Status |
|---|---|
| 3 | Fixed: the gate counts the loops of `HOT_LOOPS` (else the constraints' `hot_loops`); `HOT_LOOPS_N` only overrides |
| 4 | Fixed: `template/hand_hot.json` is optional (`grade.sh`, `hot.sh`); the PD Tap pack has none |
| 5 | Fixed: `GRADE_LIMITS` defaults to `designs/<x>/limits` beside the pack's constraints; no Monolith fallback |
| 6 | Fixed: switch groups from `COUP_GROUPS` (pack file) or from the constraints' switching nets with the `QUIET_AGG` nets tied to them; victims from `COUP_VICTIMS` or derived (Kelvin, feedback pins, I2C names, `QUIET_NETS`). Derived groups on Monolith are its seven groups net for net; Monolith keeps a file for its typed voltages |
| 8 | Fixed: router stack from the board (layer table, plane layers typed `power` or `PLANE_LAYERS`, routing layers = the rest), rule values from `.kicad_pro`/`.kicad_dru`; the loop and coupling solvers read the stack-up too |
| 9 | Partly: the 4-layer `.kicad_pro`/`.kicad_dru`/stack-up of PD Tap were made by hand once; net classes from the constraints are still not generated |
| 10 | Fixed: `PLAN_OPTS`, `BUS4`, `BUS4B` defaults in `env.sh` that name no board; `bus4.py` needs `--net`, takes the plane layer from the stack |
| 11 | Fixed: a converter's switch pin (`draw[REF].sw` on an IC; by net and inductor when the board has no pin names) is a current terminal when the node declares `current_a`; the PD Tap pack has no `copper.terminals` override any more |
| 12 | Fixed: rubric scales per board (`rubric.json`, else derived from loop count, declared heat and victim count; Monolith's file keeps its points) |
| 13 | Fixed: `place_proxy.py` takes any number of ports (none: no mirror lines) and no pairs file |
| 14 | SW is in the loss table now (item 11); the 1 A GND terminals for small parts are unchanged |
| 15 | Open (nice-to-have): the tap default layer is now the last inner routing layer of the stack, but surface Kelvin taps are still hand `dropz` + `track` |
| kit note | Fixed: `layout.sh init` prints the pack in a `===` line and says when it is the default; a run of one pack is refused for another (`init` and every subcommand) |
| decl. 5 | Fixed: `place` prints `WARN NOCURRENT` for a net between a switch pin and an inductor with no `current_a` (it names Monolith's SW_5V and SW_3V3) |

## Suggested next steps

1. Stack from the board file in the router (4 and 2 layers), then route PD Tap on 4 layers.
2. Coupling groups and rubric scales from `constraints.json`, so a second board gets a Noise line and points.
3. Datasheet and stock steps that run on Logan's PC, with the "no data" case failing the build.
4. A harder second board (two rails, a fine-pitch QFN) once 1 and 2 are in: PD Tap was easy for the router.

# Taking the layout kit off Monolith (2026-12-15/16)

Goal (Logan): Monolith is only a board to learn on; the aim is layout strategies that carry over to any board.
Work: strip Monolith-only code from the kit, design a third board Opus had never seen, run Opus 5.5 from a clean start
on PD Tap and the new board with only the skills and kit, and list what did not carry over. Nothing was ordered or built.

## Result in short

- The kit now takes every board fact from a board pack (`tools/layout/docs/board-pack.md`): layer stack and rules from
  the board files, planner options, coupling groups and victims from the constraints, rubric scales, limits, rule and
  pair files. Monolith is unchanged to the last digit (eleventh-opus regrade 71.04, 5.32 nH, 0.822 W, noise 7.12; a
  full Monolith route on the new code 0/0, same numbers). 4-layer and 2-layer boards route.
- Third board, `designs/hbridge`: 12-24 V 10 A brushed DC motor controller, discrete H-bridge (DRV8701E, four
  CSD18540Q5B, 3 mOhm shunt), LMR16006 3.3 V buck, STM32G0B1 with CAN. 80 parts, 54 nets, 62 x 46 mm, 4 layers.
  Clean-start pack: 6 connectors and 4 holes fixed, 70 parts parked.
- Both clean-start Opus 5.5 runs passed the gate on the first attempt, with no help (leak scan 0 hits, audit clean):

| Board | Gate | Unconn / DRC | Hot loops | Copper loss | Noise | Auto points | Wall time | Effort used |
|---|---|---|---|---|---|---|---|---|
| PD Tap (4 layers, 60 parts) | pass | 0 / 0 | 0.72 nH (limit 3.75) | 0.040 W | FB 14 mV from SW | 73.6 / 75 | 21 min | 2 screens, 5 place, 2 routes |
| H-bridge (4 layers, 80 parts) | pass | 0 / 0 | HB_A 2.24, HB_B 2.11, buck 1.55 nH | 0.452 W | 0 lines over 10 mV | 58.8 / 75 | 1 h 15 | 7 screens, 11 place, 5 routes |

  For scale: the kit author's own rough H-bridge placement (to prove the kit ran) got 9.6 nH and 0.84 W; PD Tap's
  hand-guided example 0.69-0.70 nH and 0.038-0.043 W. The H-bridge's 0 loss points are the rubric's fault, not the
  board's (strategy 3).
- Regraded after merging main's fixed hot-loop solver (PR 17): both still pass; H-bridge loop sum 5.5 nH (was 5.9),
  PD Tap 0.67 nH (was 0.72), other lines unchanged. Monolith's ringing scale moved with the solver (4.87 nH, 5.65).
- Boards and grades: `/mnt/project-files/generalize/bench-{pdtap,hbridge}/`.

## What broke or did not carry over, as strategies to generalize

Ordered by how much each would help the next unseen board.

1. **Hot loops are current paths, not a switch package.** The solver, power gate, placement checks and router prices
   all assumed the switch of a loop is one IC. A discrete half bridge (HS FET, LS FET, shunt) gave "no closed loop"
   and then a crash. Fixed: a loop is declared as the ordered path its current takes (`switch_pins` path,
   `tools/floorplan/hotpath.py`). Strategy: declare every physics object (loops, Kelvin pairs, sense paths) as
   paths through pins, never by part type.
2. **Copper sizing must follow declared current per pin, not part-type rules.** Seen on both boards: a small IC's SW
   pin was not a current terminal (PD Tap, H-bridge buck), nets under the planner's 1 A threshold got no pour even when
   they are switch nodes, every capacitor was treated as a 1 A terminal (a wide 12 mm pour arm to a 50 mA LDO), the
   planner put no vias in hand zones (VM loss halved, 0.38 -> 0.19 W, once the agent added 31 vias by hand), and left a
   FET's VM pins as an island. Partly fixed (SW pins, NOCURRENT warn, return-net currents). Next: switch nodes always
   get copper, terminal width from the pin's declared current, stitching vias in every zone sized by current.
3. **Grade against the design's own budgets, not a bench reference.** Points scaled from Monolith's loops and losses
   gave PD Tap full marks for nothing and the H-bridge 0 of 15 for a reasonable 0.45 W at 10 A. Derived scales do not
   fix this. Strategy: loss budget from the design (share of output power or a thermal limit), ringing against each
   loop's limit, both stated in the design folder. The DC model also needs operating modes: it ran both H-bridge high
   sides at 10 A at once, which overstates VM and motor-net loss.
4. **Fixed review thresholds must scale with the board.** The picture review's "power link over 20 mm is a reject"
   could not be met on the H-bridge (input FET pinned near its terminal, mirrored legs 29 mm apart); the agent had to
   downgrade it by judgement. Proxy pairs contradicted the placement rules (U402 to J401 when J402 is allowed).
   Strategy: thresholds as functions of current, edge rate and board size, and a pack lint that cross-checks
   rules against pairs.
5. **Local patterns by package pinout.** The PD Tap buck (SOT-23-6, SW between VIN and GND) needs SW run under the
   input capacitor; nothing in the skills knows this, only HOTFIT/MOUTH warnings hinted. Strategy: a small library of
   per-package hot-loop recipes (where the first cap goes, how SW and BOOT leave), selected from the footprint, which
   carries over to any board using the same package.
6. **Kelvin taps need a general check.** Taps were built for Monolith's inner-layer via taps; both boards needed
   hand surface taps and nothing verified them. Strategy: check any declared Kelvin pair for current sharing
   whatever the layer.
7. **The design folder is part of the input.** The bench checkout shipped only constraints, netlist and limits, no
   README or mech.json, though the flow skill asks for them (fixed in `make_checkout.sh`). The declaration review in
   stage 0 found real gaps: an EN pin left "nc", a DNP part still placed, bridge legs missing from draw data, GND with
   no current. Strategy: a declaration lint before layout (every switch pin to inductor net has a current, every IC
   enable pin is driven, every loop path is closed).
8. **Independent review must come from outside the agent.** Both agents could only review their own pictures and the
   gate's picture line passes on self-review. Strategy: the harness (not the agent) runs the reviewer between stages.
9. **Tools the agents wrote for themselves.** `L view` draws no pours (H-bridge agent wrote its own zone renderer),
   shows the newest board, not the one just planned; two overlapping hand zones of one net give a DRC error with no
   hint in the format docs. Adopt the renderer and auto-merge same-net hand zones.
10. **Effort scales with the board.** Run caps never bound on these boards: routes took 40 s and 1.5 min, a hot grade 1
    to 6 min (coupling solve most of it). The skills now give times by board size.

Still Monolith-flavoured but harmless: net class names are a convention the template must follow; a few doc lines
("normal on a six-layer board" in the review packet, Monolith distances in `place.md`'s FAR rule).

## Open design items on the new board

Listed in `designs/hbridge/README.md`: DRV8701 uses a charge pump not bootstraps; reverse-protection FET margin
(-40 V against a 38.9 V clamp); CAN pin choice and DRV8701 pad size unconfirmed; 2 oz outer copper against 0.15 mm
rules; five BOM lines without LCSC numbers; no stock check, no schematic review, no firmware.

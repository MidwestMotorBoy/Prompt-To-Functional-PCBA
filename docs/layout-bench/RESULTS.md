# Bench test of the layout skills: tiers 0, 1 and 2 (2026-12-06 and 12-07)

Tier 2 (Opus 5.5 against Fable 5.2) is the last section. Read its correction first: tier 2 started from a finished
hand placement, so it did not test placement.

Plan: `PLAN.md`. Subject: one benchmark-model agent (Opus 5.5), no sub-agents, a pruned checkout (no team
branches, reports or finished boards), only the prompt in the plan. Boards and grades:
project files `layout-bench/`.

## Result

| | Tier 0: rebuild the example | Tier 1 run 1: route team B's placement | Tier 1 run 2: the same |
|---|---|---|---|
| Gate | pass | **pass** | **pass** |
| KiCad unconnected / DRC errors (saved fills and refilled) | 0 / 0 | 0 / 0 | 0 / 0 |
| Hot loops, tier 1; sum | 7 of 7; 6.77 nH | 7 of 7; **5.60 nH** | 7 of 7; **5.59 nH** |
| Copper loss, own copper, after cleanup | 1.154 W | **1.053 W** | **1.053 W** |
| Help needed | none | none | none |
| Wall time | 39 min | 2 h 47 min | 2 h 13 min of agent time (about 3 h with a machine restart) |
| Tool calls | 28 | 154 | 138 |
| Runs used (place / route / hot grade) | 1 / 1 / 1 | 13 / 6 (the cap) / 1 | 9 / 4 / 1 |
| Hand work: lines in copper.txt / routes.txt | none (example files) | 53 / 9 | 77 / 24 |
| Parts moved | none | R534 +0.5 mm | R534 +0.25 mm |
| Rebuilds from its text files with the kit | yes | yes, after the trim fix below | yes, after the trim fix below |
| Pass bar | pass | pass | pass |

Tier 1 pass bar: gate pass in both runs, Ringing and Losses within 2 points of board B's, cost under the cap. Both
runs meet it: Ringing 19.50 and 19.55 against B's 19.70; Losses 15.0 against 13.71.

### Rubric lines that are computed (75 of the 100 points), all graded with today's default solver settings

| Board | Completion /15 | Ringing /20 | Losses /15 | Noise /10 | Clean /10 | Manuf. /5 | Sum /75 |
|---|---|---|---|---|---|---|---|
| Tier 1 run 1 | 14.13 | 19.50 | 15.00 | 6.94 | 7.55 | 4.41 | **67.5** |
| Tier 1 run 2 | 14.15 | 19.55 | 15.00 | 5.90 | 7.78 | 4.39 | **66.8** |
| Team B's own routed board, cleaned | 14.44 | 19.70 | 13.71 | 3.17 | 5.44 | 4.66 | 61.1 |
| Team E's board (the tier 0 rebuild) | 13.92 | 13.65 | 14.19 | 5.11 | 7.99 | 4.28 | 59.1 |

Both bench boards use team B's placement and are routed with team E's method, and they beat both parents on the
computed lines: B's low ringing with lower loss than either (1.053 W against 1.164 and 1.154), no signal segment off
0/45/90 (B: 83), signals 10 % longer than the shortest tree (B: 45 %), about 100 fewer vias than B, worst I2C step
18 and 25 mV (B: 114).

The other 25 points: Placement is team B's by construction (14 of 15 in the 11-18 grading; not re-judged, the agent
moved one resistor). Reusability: each board rebuilds from its four text files with `layout.sh place`, `route`,
`clean`. Cost: see below.

Weak points of both boards: width discipline (55 % of signal track on its netclass's main width, 32 to 40 width
steps; hand tracks at 0.15 mm beside routed 0.2 mm), 49 to 57 thin-pour-neck warnings, 1 and 6 dangling vias.

### Cost

The sub-agent record gives only a token total and the number of tool calls (tier 0: 103 k tokens, 28 calls;
run 1: 309 k, 154 calls; run 2: 338 k, 138 calls), not the split into cached and fresh tokens. From context size
and call count the estimate is $10 to $25 per tier 1 run and under $5 for tier 0 at list prices. That is a rough
figure, not a measurement, but it is far below the $154 cap and below the $77 reference. Tier 2 should run as
separate sessions so the spend is recorded exactly.

## What the runs found

### Kit bug (fixed)

`route/etidy.py`, the stub trim at the end of `layout.sh route`, parted nets the router had closed. It tested a via
with a 0.09 mm dot at its centre, so a track ending on the via's rim made the via "dangling"; the trim dropped it
and then took the net apart piece by piece. Both tier 1 agents hit it (2 to 5 new opens per route), found the cause
on their own, and worked round it by restoring routes by hand. That workaround was outside the text files, so their
boards did not rebuild with the kit as it was.

Fix: a via is tested with its own disc, and the trim now compares, per net, which pads and pours are joined before
and after; a net it would part gets all its routes back. With the fix both agents' text files rebuild their boards
through the unmodified commands: 0 unconnected, 0 DRC errors, 1.054 W routed, 1.053 W cleaned, both.

The example the kit was proven on (team E's files) never triggered this, which is why it was not seen before the
bench.

### Skill and kit gaps, and what was changed

| Gap (who hit it) | Change |
|---|---|
| Flow skill's placement gate fails on the worked example itself (tier 0) | flow skill says the example is a routing example and which lines to expect |
| No word on which grading inputs to pass (tier 0) | flow skill: `grade --hot --jobs 2`, leave the three reviewer lines out |
| Times quoted differ between files and from reality: route 11 min quoted, 24 measured; hot grade 25 to 45 quoted, 9 to 11 measured (all) | ranges widened, note on machine load |
| `init` did not copy `plan.env`, and a planner constraints file had no home (both tier 1) | `init` and `place` copy `plan.env` and `constraints_plan*.json` |
| Hand tracks 0.025 mm short of a pad: joined for the router, open for KiCad (run 1) | routing skill: start and end on centres; trap 30 |
| The power pass joins connector VBUS pad pairs through the CC channel (both) | routing skill: join them by hand on B.Cu first; trap 31 |
| A net with no current in the constraints (5 V buck switch nodes) gets no power copper (run 2) | routing skill: pour it by hand; trap 31 |
| Bottom-side parts or planner vias sit in the Kelvin tap sites (both) | routing skill step 3 and trap 32 |
| A pin with no via site; a `join` that shuts in its neighbour; copying one port's hand lines to the other (both) | three new rows in the "closing open connections" table |
| `place` run while a route was finishing spoiled the route (run 1) | routing skill trap |
| The team B recipe pours PPHV to a Kelvin filter pad (run 2) | still open: run 2's planner constraints file is in project files; the example keeps run 1's recipe, which drops that pour by hand |
| No helper finds tap-via sites (run 2) | still open: worth a small `layout.sh tapsites` |
| Evidence links point to project files the agent cannot reach (tier 0) | still open; harmless |

Run 1's files are now the second worked example (`tools/layout/boards/monolith/examples/team-b/`).

### What the agents did without being told

Both followed the stage order, laid Kelvin taps first, read the pictures before changing settings, kept every fix
as a commented line in the text files, stayed inside the run caps and stopped at them, and reported the trim
problem as a kit fault rather than hiding it. Neither moved a power part. Both diagnosed the same three knots
(Port 1 CC escape, Port 2 gate-drive corner, EN_5V2) and solved them in similar ways.

## Limits of this result

- Tier 1 tests routing on a placement that was already the best one. It says nothing yet about whether the
  placement skill lets the agent find such a placement. That is tier 2.
- Two runs. They agree closely (5.60 and 5.59 nH, 1.053 W both), which says the method, not luck, sets the result
  on this placement.
- Both runs used a manual workaround for the trim bug. The boards were verified to rebuild without it after the
  fix, but the agents' route counts and time include the detour.
- Cost is estimated.
- Solver numbers are modelled, as everywhere in this project; no board has been built.

## Tier 2: adjust the hand placement and route it, Opus 5.5 against Fable 5.2 (2026-12-07)

### Correction (2026-12-07, after Logan's review): this was not a placement test

Logan found the two placements suspiciously alike. A part-by-part comparison of the two placements, the template
and the placements of teams B and E shows why, and it changes what this tier can claim.

- **The start was a finished placement.** The "starting placement" is the template board: the earlier complete
  hand placement, all 289 parts on the board. Opus moved 47 parts and Fable 51 (every part Opus moved, Fable moved
  too). About 240 parts sit on the same template spot on both boards by construction.
- **The skill named the parts to move and where the blocks went.** `layout-placement/references/monolith.md`
  printed the block origins of team B's placement. Fable put U404, L402 and C446 on those coordinates exactly and
  13 parts within 1 mm of team B's spots. Opus has none exact and 4 within 1 mm.
- **Team E's hand copper file was left visible as a format example, and it encodes team E's moves.** Fable
  recovered them: 22 of its parts sit on team E's exact coordinates. Opus has 5.
- **Where there was real freedom the boards differ.** The 5 V buck blocks are 3 to 12 mm apart between the two
  boards (L402 7.1 mm, U504 7.1 mm, R432 12 mm). Only 6 moved parts share a spot, 5 of them team E's spots. The file
  evidence does not show one agent copying the other. No transcripts were kept, so tool calls cannot be audited.

So tier 2 measured this: given a finished hand placement, the skills' list of what to fix and hints at the answer,
both models fix the listed faults and route the board to a gate pass. It says nothing about placing a board, and
"the placement the agents chose" below means about 50 parts. The fixed list was also checked: the stage inductors
L401 / L501 and the back-side capacitors are fixed because the earlier project kept them where the enclosure cup
expects them (`tools/battery-bank/groundup/README.md`), which fits "mechanically bound"; everything else was free
to move but started on a good spot.

The placement test is rerun from a clean start (next section): only mechanically bound parts on the board, every
other part off it, no earlier coordinates or example copper in the checkout.

### The runs as they were

Logan asked for a head-to-head: one run with the benchmark model (Opus 5.5), one with Fable 5.2. Same prompt, same
pruned checkout on the fixed kit, same limits (flow caps, 8 h, 500 tool calls), both at once on one 4-core machine.
Hidden from both: the worked example placements (`examples/*/moves.txt`) and team B's hand copper. Visible: the
skills, including the board facts in `layout-placement/references/monolith.md`, which name where the blocks went on
the best placement (block origins, not per-part moves), and team E's copper and tap files as format examples.
Logan raised the cost limit to $300 per run after the start; neither run came near either limit.

| | Opus 5.5 | Fable 5.2 |
|---|---|---|
| Gate | **pass** | **pass** |
| KiCad unconnected / DRC errors (saved fills and refilled) | 0 / 0 | 0 / 0 |
| Power opens | none | none |
| Hot loops, tier 1; sum | 7 of 7; 5.90 nH | 7 of 7; 5.91 nH |
| Copper loss, own copper, after cleanup | 1.151 W | 1.155 W |
| Completion /15 | 14.04 | 14.10 |
| Ringing /20 | 18.00 | 17.95 |
| Losses /15 | 14.18 | 14.18 |
| Noise /10 | 7.76 | 7.55 |
| Cleanliness /10 | 7.96 | 7.21 |
| Manufacturability /5 | 4.36 | 4.40 |
| Computed lines /75 | **66.3** | **65.4** |
| Placement /15, judged blind (below) | 13.5 | 13.0 |
| Computed + placement /90 | **79.8** | **78.4** |
| Parts moved (on the bottom) | 44 (5) | 51 (9) |
| Hand work: lines in copper.txt / routes.txt | 70 / 9 | 83 / 9 |
| Runs used: place / route / hot grade | 16 (cap 12) / 5 / 2 | 9 / 4 / 2 |
| Wall time | 2 h 52 min | 2 h 16 min |
| Tool calls | 156 | 142 |
| Help needed | none | none |
| Kit modified by the agent | no | no |
| Rebuilds from its text files with the kit (checked by the lead) | yes: 0 / 0, 1.151 W | yes: 0 / 0, 1.155 W |

For comparison on the same 90 points: tier 1 runs 81.5 and 80.8 (team B's placement, given); team B's own board
75.1; team E's board 69.1.

**It is a tie within the noise of the method.** The two boards differ by 0.01 nH and 0.004 W. Opus is ahead by
1.4 points of 90, almost all of it from the widths part of Cleanliness (0.79 against 0.14 of 2.5) and half a point
of placement. Fable was 36 minutes faster and stayed inside every run cap; Opus went over the placement cap (16
`place` runs against 12; 4 of them were rebuilds for routing fixes).

Tier 2 pass bar (gate pass in both runs; total at or above 73.7 in both and 76 in one; cost under the cap): met by
both. With 4 points for reusability and the cost line left at 0 the totals are 83.8 and 82.4; with the estimated
cost (below) they are 88.8 and 87.4.

### Placement

Both agents made the same main decision, the one the placement skill puts first: each 5 V buck moved out of the
middle of the board into the top corner beside its own USB-C connector (`FAR` failures 27 and 35 mm on the
template, 4 to 5 mm after), with the first capacitor on the VIN and GND pins, and the 3V3 buck's first capacitor
turned onto its pins (`HOTCAP`). Both then left the charger stages, PD chips and pack side on the template spots
and made small moves for pin escapes. Neither re-placed the ports as mirrored copies the way team B did, which is
why both land 0.3 nH above the tier 1 boards (5.90 against 5.60) and 0.1 W above them.

Blind grading (a separate agent, the two renders as X and Y, the six stored boards as anchors, the checklist in
the verify skill): X = Opus 13.5, "closest to B: bucks beside connector and PD chip, mirrored"; Y = Fable 13.0,
"closest to A: the two buck blocks are neither mirror nor copy, U504 jammed against the connector tab". Both lose
points for the battery sense resistors (R527 beside its FET on Port 2, R427 below it on Port 1), which is the
template's arrangement. The lead looked at both renders and agrees.

### Cost

As in tier 1 the sub-agent record gives token totals only (Opus 372 k, Fable 122 k) and tool calls. The estimate
is $10 to $25 for the Opus run and $15 to $40 for the Fable run at list prices (Fable costs twice as much per
token). Not measured; both are far below $154 and $300.

### What tier 2 found

| Gap (who) | Change |
|---|---|
| The copper recipe advice was wrong for a new floorplan: the scoring constraints alone pour 20 mm PPHV corridors to the chargers' sense pins (Opus; also tier 1 run 2) | routing skill step 2 now gives the order: default, then default without the pin-escape options, then the planner constraints with only the PP5V / VBUS overrides deleted |
| Power joins and planner power trees run through fine-pitch escape channels: PP5V at the PD chip, the VBUS tree at the CC protector (both) | routing skill: lay them by hand round the channel or drop the planner's piece |
| `check-place` allows 0.06 mm courtyard overlap, KiCad's DRC does not (Fable) | placement skill trap |
| Minimum track width (0.15 mm) and the 0.25 mm HighCurrent clearance were not in the file-format reference (both) | added, with what `unvia` and `drop` really do |
| The 12-run placement cap does not fit, because routing fixes need `place` rebuilds (Opus) | flow skill: 12 placement screens, up to 20 `place` runs in all |
| `power_open` lists PP5V after every `place` although the power pass closes it (Fable) | routing skill note |
| Twin hot loops solved on different cell sizes read 0.1 to 0.15 nH apart (Fable) | verify skill note |
| Each thin-pour-neck warning costs points and nothing said so; a second grade with the same tag replaces the first (Fable) | verify skill notes |
| `pkill -f "layout.sh route <run>"` would have killed the other bench's run of the same name (Opus) | routing skill: stop runs by process id |
| Team E's copper lines depend on team E's moves; without the moves file both agents had to work out which (both) | by test design; the full examples are in the real checkout |
| Width discipline: every bench board scores 0.1 to 0.8 of 2.5 on widths. The router mixes 0.2 and 0.15 mm and hand tracks are 0.15 mm. Fable tried one 0.15 mm width: Cleanliness 9.35, but 185 thin-neck warnings, net loss | **open, a kit job**: one width per net class in the router with necking only at pins, or a width pass in cleanup |
| No helper finds Kelvin tap sites; route 1 on the template leaves the same 7 to 13 connections open at the gauge and charger pins every time | **open**: a tap-site helper, and those template knots written into the board facts |

## What the bench says overall

- With the kit and four skills, one cheaper-model agent takes Monolith from a finished hand placement to a board
  that passes every hard limit in about three hours, unaided, five times out of five (tier 0, two tier 1, two
  tier 2 counting the Fable run).
- On the computed rubric lines the bench boards score 65 to 68 of 75. The boards the six teams made scored 59
  to 61 on the same lines, at 5 to 50 times the cost.
- Opus 5.5 and Fable 5.2 produced the same board quality in tier 2, but both started from the same finished hand
  placement and moved about 50 of 289 parts, so most of that sameness is the starting board, not the skills. See the
  correction at the top of the tier 2 section.
- Placement is not tested by tiers 0 to 2. The 13 to 13.5 of 15 for placement is mostly the hand placement's
  score. The clean-start rerun is the placement test.
- Everything is modelled. No board has been built.

## Next

1. Router width discipline (the one rubric line every bench board fails).
2. Placement skill: push past "bucks to the corners" to the mirrored-port re-placement, with a cheap screen that
   shows the nH and W it buys before the agent commits to it.
3. Tier 3: a second board pack and the held-out board.

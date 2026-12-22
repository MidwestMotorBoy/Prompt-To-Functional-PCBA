# Bench test of the layout skills: tiers 0, 1, 2 and the clean-start placement tests (2026-12-06 to 12-08)

Tier 2 started from a finished hand placement, so it did not test placement (correction at the top of its section).
The placement test is the clean-start section after it: Fable 5.2 passed the gate from nothing, Opus 5.5 did not.
Both passed in the rerun (top side only), and in the third run the two are about level (63.8 and 62.4 of 75).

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

## Clean-start placement test, Opus 5.5 against Fable 5.2 (2026-12-07)

Plan: `PLAN.md`, last section. Start board: only the 44 mechanically fixed parts on the board, the other 245 parked
beside it. Checkout: the four skills, the kit and the files the kit calls; no hand board, no examples, no earlier
coordinates (`make_checkout.sh`; `leakscan.py` found 0 of 589 earlier part spots in its 165 files). Same prompt and
commit for both, each in its own folder, both at once on one 4-core machine, cap $300 each.

| | Fable 5.2 | Opus 5.5 |
|---|---|---|
| Gate | **pass** | **FAIL** |
| Parts placed | 245 of 245 | 245 of 245 |
| KiCad unconnected / DRC errors (saved fills and refilled) | 0 / 0 | **7** / 0 |
| Power opens | none | none |
| Hot loops, tier 1; sum | 7 of 7; **5.55 nH** | 7 of 7; 6.12 nH |
| Copper loss, own copper, after cleanup | **1.012 W** | 1.065 W |
| Completion /15 | 13.90 | 12.86 |
| Ringing /20 | 19.75 | 16.90 |
| Losses /15 | 15.00 | 15.00 |
| Noise /10 | 6.79 | 1.16 |
| Cleanliness /10 | 8.13 | 7.49 |
| Manufacturability /5 | 4.22 | 4.50 |
| Computed lines /75 | **67.8** | 57.9 |
| Placement /15, judged blind | 13 | 12.5 |
| Movable parts on the bottom side | 47 | 50 |
| Hand work: lines in moves / copper / routes | 257 / 298 / 9 | 207 / 146 / 37 |
| Runs used: place / route / hot grade | 11 / 6 (cap) / 2 | 20 (cap) / 6 (cap) / 2 |
| Wall time | 3 h 28 min to the final board | 6 h 05 min |
| Help needed | none | none |
| Kit modified by the agent | no | no |
| Rebuilds from its text files with the lead's kit | yes: 0 / 0, 1.013 W | not finished (a machine restart stopped the rebuild's route; the board fails the gate either way) |

For comparison on the computed lines, same solver settings: tier 1 (team B's placement given) 67.5 and 66.8; tier 2
(hand placement adjusted) 66.3 and 65.4; team B's own board 61.1; team E's 59.1.

**Fable's board from nothing is the best bench board so far**: lower ringing than any tier 2 board, the lowest
loss of any board graded in this project, and it passes every hard limit. **Opus's board does not pass**: it placed
every part legally and closed power, but after six routes five nets were still open (both ports' I2CC_SCL, a
charger ACUV pin, Port 2 DRV9_OFF and C_CC2), each a fine-pitch pin its own hand copper or a planner via had boxed
in. It reached the place cap (20) and the route cap (6) and stopped as told.

So with a real placement job the two models are no longer level, which tier 2 had hidden.

### Are the two placements independent?

Part by part (`compare_placements.py`, all 245 movable parts):

| Pair | Median distance | Same spot (0.05 mm) | Within 1 mm | Within 3 mm |
|---|---|---|---|---|
| clean Opus and clean Fable | 4.2 mm | 0 | 12 | 81 |
| clean Opus and the hand board / team B / team E | 7.8 / 7.2 / 7.8 mm | 0 / 0 / 0 | 7 / 6 / 7 | 29 / 31 / 29 |
| clean Fable and the hand board / team B / team E | 8.0 / 7.6 / 8.2 mm | 0 / 0 / 0 | 11 / 9 / 11 | 32 / 59 / 32 |
| tier 2 Opus and tier 2 Fable (for scale) | 0.0 mm | 200 | 221 | 225 |

Neither board copies an earlier placement, and no part sits on the same spot on the two boards. The read audit
(file and folder access times armed on every folder that holds an earlier placement, both before the run and at
the resume) shows nothing opened in either window. It cannot show whether one run read the other's folder; the
table above is the evidence there.

The two boards do share a concept that no earlier team used: charger FETs either side of the fixed inductor
(Q401 west, Q402 east) instead of side by side below it, pack FETs stacked in the centre bottom, gauge at lower
left by the PACK- pad, the same stage and buck output capacitors on the back. Both follow from the fixed parts
plus the placement skill's rules (FETs at the inductor pads, pack FETs facing the pack pads, gauge by the shunt),
so the skill steers the floorplan strongly. They differ where the skill leaves room: PD chip turned 90 degrees on
Fable's board, 5 V bucks in the top corners (Opus) against beside the PD chips (Fable), the 9 V supplies, the
EEPROMs, the 3V3 buck.

### Blind placement grading

One grader agent, the two renders as X and Y, the six stored boards as anchors. X = Fable **13**: "both ports a
clean copy; bucks right beside their PD chips and connectors; charger legs straddle the inductor; nothing stranded".
Y = Opus **12.5**: "the same straddle; buck inductors jammed into the top corners by the USB-C shells; more power
parts on the back". Both read as A-level (13), below team B's 14. The lead looked at both renders and agrees.

What the grader flagged that no proxy checks, and the lead confirms:

- **About 50 parts on the bottom side on both boards** (25 to 27 capacitors, about 20 resistors, the EEPROMs or the
  9 V supply chips, and stage and buck output capacitors C424, C427, C441 to C443 and their Port 2 twins). The hand
  board has none beyond the fixed back-side capacitors and team B has 18. This is two-sided assembly, or 50 parts
  on the hand-solder list. The skill allows small-signal blocks on the bottom "when the top is full" and both agents
  used that freely. **Logan to decide the rule.**
- Gauge U101 sits 14 to 18 mm from the protection FETs it drives.
- The FET-to-FET proxy (9 mm limit) assumes side-by-side FETs and flags the straddle layout on both boards.

### What happened in the runs

- A session restart at about 09:30 UTC killed both agents. Fable's final board was already routed and cleaned and
  its grade finished in the background, so its numbers are complete but it never wrote its final report; its notes
  (`PROGRESS.md`) carry the skill gaps. Opus was resumed from its notes with the same prompt and its counters.
  A machine restart at 08:53 UTC had already killed one route of each (both restarted it from their notes).
- Token records exist only for the resumed Opus segment (248 k tokens, 116 tool calls in 2 h 16 min). Cost is not
  measured; from the earlier tiers' scale both runs are far below the $300 cap.
- Fable: placed in 5 screens, hot screen 7 of 7 at 5.49 nH before routing, then 6 routes closing 10, 4, 2, 6, 2, 0
  connections. Opus: placed in 8 screens, first hot screen 6 of 7 (a Port 2 buck capacitor off the loop copper),
  then routes leaving 17, 14, 14, 13, 11, 7 open.

### Gaps found (from both runs' notes)

| Gap (who) | Change |
|---|---|
| The skill lets small parts go to the bottom freely; both boards carry about 50 there | open: Logan's rule, then a check line (`BOTTOM n` over a limit) |
| The `L place` cap counts every `copper.txt` change, so the last routes cannot fix copper once the cap is hit (Opus) | open: separate caps for placement screens and copper rebuilds |
| A `join` takes the first legal path and can shut neighbouring pins in; a dry run of the joins exists but is undocumented (Opus) | open: document the dry run; keep joins off pin-access strips |
| `L moves` does not check hand vias against back-side pads, or parts against the tooling holes of other footprints (both) | open: add to the check |
| `twin` with a glob includes fixed parts; `beside` on a hot-loop capacitor picked a turn that fails `HOTCAP`; `routes.txt` has no `shift` (Fable) | open |
| Turn direction in `moves.txt` is not explained (`r90` is -90 in the board dump) (Opus) | open: one line in the tool reference |
| The planner moves its vias when a nearby part moves, so an `unvia` misses (both) | open |
| Skills and README point to `examples/` folders the bench checkout does not have; `init` prints "board monolith" for the clean pack (both) | by test design; wording to fix |
| The thermal figure (about 295 K rise) looks implausible (Opus) | it is the same on every board (15.8 W of part losses on a bare board in free air); a relative figure, to be said in the verify skill |

## Clean-start rerun, top side only, Opus 5.5 against Fable 5.2 (2026-12-07 to 12-08)

Logan's rule after the first clean-start test: every part the mechanics do not fix goes on the top side. Plan:
`PLAN.md`, last section. Same start board, prompt and limits as the first clean-start test; checkout at commit
c78d7ee (`leakscan.py`: 0 of 1079 earlier part spots in its 165 files, now including both first-run placements).

Changed between the two tests (this is a rerun with changed skills and kit, not a repeat):

- **The rule**: `BOTTOM` is a hard failure in the placement check, `L place` plans no copper for such a board, and
  the grade gate has a `top_side_only` line. The skills say so and give the area budget for one side.
- **`L joins`**: a 1 to 2 minute dry run of `routes.txt` that lays the taps and joins, routes every signal net on
  its own and names the tap or join that shuts a net in. On the first test's failed Opus board it names three of
  the nets that stayed open.
- `HOLE` check (pads at drilled pads of other parts); `twin` globs leave out fixed parts; a missed `unvia` names
  the nearest via; `routes.txt` takes `shift`; turn direction explained.
- Caps: 12 placement screens and 15 copper rebuilds counted apart (was 20 `L place` in all), 8 routes (was 6),
  3 hot grades.

| | Fable 5.2 | Opus 5.5 |
|---|---|---|
| Gate (with the top-side line) | **pass** | **pass** |
| Movable parts on the bottom side | 0 | 0 |
| KiCad unconnected / DRC errors (saved fills and refilled) | 0 / 0 | 0 / 0 |
| Power opens | none | none |
| Hot loops, tier 1; sum | 7 of 7; **5.51 nH** | 7 of 7; 6.64 nH |
| Copper loss, own copper, after cleanup (planned) | **0.934 W** (0.671) | 1.529 W (1.167) |
| Completion /15 | 14.23 | 13.75 |
| Ringing /20 | 19.95 | 14.30 |
| Losses /15 | 15.00 | 8.14 |
| Noise /10 | 5.45 | 6.72 |
| Cleanliness /10 | 7.14 | 7.60 |
| Manufacturability /5 | 4.47 | 4.08 |
| Computed lines /75 | **66.2** | 54.6 |
| Placement /15, judged blind | 12 | 13 |
| Hand work: lines in moves / copper / routes | 224 / 223 / 11 | 225 / 85 / 9 |
| Runs used: placement screens / copper rebuilds / routes / hot grades | 7 / 3 / 7 / 3 (cap) | 9 / 8 / 8 (cap) / 2 |
| Wall time: first board through the gate / final board | 4 h 17 min / 5 h 35 min | 2 h 55 min routed, 4 h 16 min graded / the same board |
| Help needed | none | none |
| Kit modified by the agent | no | no |
| Rebuilds from its text files with the lead's kit | yes: 0 / 0, 0.934 W | yes: 0 / 0, 1.530 W |

The lead's own grade of both boards (same kit commit, `--hot`, default solver) gives the same numbers as the
agents reported, line for line.

What it shows:

- **Both models now take the board from nothing to a gate pass, on one side.** Opus 5.5, which stopped 7
  connections short in the first test, closed the board on its third route. One run each, so this is a result, not
  a rate.
- **The boards are not equal.** Fable's is close to its first clean-start board (66.2 against 67.8) with all 245
  parts on top. Opus's passes the gate but is the weakest passing bench board: 6.64 nH (every converter loop 0.85
  to 1.0 nH against 0.71 to 0.79 on Fable's) and 1.53 W, of which 0.36 W came in routing (signals on B.Cu and In2
  cut the GND and PACK_P sheets) and 0.36 W is a thin CELL_P path in its copper plan. It spent its last five
  routes trying to price the pours and never got a closed board that way.
- **The top-side rule cost little.** Fable: ringing unchanged (5.51 against 5.55 nH), loss lower (0.934 against
  1.012 W), Noise and Cleanliness each about a point lower. The area is there, as the hand board showed.
- **The join dry run did its job and no more.** Both agents used it before every route. It caught joins and taps
  that shut nets in (Opus: the three cell taps and a Port 2 gate net; Fable: a feedback net, a CC net and a tap with
  no path), and after it read "0 shut in" neither board lost a net to a join. It does not predict congestion:
  Fable's routes still left 11, 2, 5 and 5 connections open after a clean dry run, each a fine-pitch pin boxed by
  router order.

### Are the placements independent?

| Pair | Median distance | Same spot (0.05 mm) | Within 1 mm | Within 3 mm |
|---|---|---|---|---|
| rerun Opus and rerun Fable | 7.1 mm | 0 | 7 | 41 |
| rerun Opus and its first clean-start board | 2.9 mm | 0 | 28 | 126 |
| rerun Fable and its first clean-start board | 6.1 mm | 0 | 22 | 47 |
| rerun Opus and the hand board / team B / team E | 10.0 / 7.5 / 10.1 mm | 0 / 0 / 0 | 4 / 2 / 4 | 12 / 21 / 13 |
| rerun Fable and the hand board / team B / team E | 7.5 / 6.4 / 7.1 mm | 0 / 0 / 0 | 9 / 10 / 12 | 39 / 36 / 34 |

No part sits on the same spot as on any earlier board. Opus's second placement is close to its first (same
concept again: FETs either side of the inductor, bucks in the top corners), although the first run's folder was
not readable: the read audit shows no file of either first-run folder, of the lead's repo examples or of any
team board opened during the run. Fable changed its stage (output FET below the inductor pad instead of east of
it) and its bucks.

Read audit, in full: two files of the lead's repo were opened at 22:18 and 22:19 UTC while the agents ran,
`tools/layout/boards/monolith-clean/board.sh` and `tools/layout/copper/plan.sh`. Both are byte for byte the same
as the copies in the agents' own checkouts and hold no placement; most likely one agent read them by a relative
path from the session's default folder. It is a breach of the "stay in your folder" rule with no effect on the
result. The audit records only the first read of a file, and it cannot show whether one run read the other's
folder; the table above is the evidence there.

### Blind placement grading

One grader agent, the two renders with their run names cropped off, the six stored boards as anchors.
Opus **13**: "both 5 V bucks right beside their connectors and PD chips; ports a clean copy; each FET pair either
side of its inductor, not side by side (flagged); rest orderly". Fable **12**: "no flags and PD chips under their
connectors, but the bucks are placed differently, U404/L402 in the top-right corner and U504/L502 squeezed between
the PD chips; U406 in the middle while U506 is bottom-left; FET pairs diagonal; rest orderly". The lead looked at
both renders and agrees with the order: Opus's board is the more regular picture, Fable's has the better numbers.
So the by-eye line and the computed lines disagree about these two boards, which is worth knowing: the proxies and
the grader reward symmetry, the solvers reward tight loops and wide copper.

### What happened in the runs

- A restart of the session's worker at 21:43 UTC (1 h 40 min in) ended both agents; their routes kept running and
  both were resumed from their notes with the same prompt. Two machine restarts later (about 00:23 and 01:02 UTC)
  cost Fable one route; both agents brought docker back themselves.
- Opus: all parts placed and screened in 4 screens, hot screen 7 of 7 at 6.63 nH, then routes leaving 13 and 6
  connections open and the third closed (2 h 55 min). Routes 4 to 8 tried priced GND and PACK_P pours to win back
  loss: 1.36 to 1.50 W each, but 2 to 4 nets open every time, so the third route's board is the final one.
- Fable: all parts placed with the free screen before the first `L place`, hot screen 7 of 7 at 5.50 nH, routes
  leaving 11, 2 and 5 open, the fourth closed (3 h 45 min; graded 62.5 with Noise 1.6). It then laid Port 2's I2C
  pair by hand on a quiet inner path: Noise 1.6 to 5.45 and the final 66.2, with one failed attempt between.
- Token records exist only for the resumed segments: Opus 257 k tokens and 186 tool calls in 2 h 40 min, Fable
  315 k tokens and 195 tool calls in 3 h 53 min. Cost is not measured; both are far below the $300 cap.

### Gaps found (from both runs' notes), all open

| Gap (who) | Note |
|---|---|
| Routing cuts the GND and PACK_P sheets and the loss rises 0.26 to 0.36 W over the plan; the router takes one `--softpen` only, and changing which pours are free breaks routability (Opus; Fable's rise is the same kind) | the largest loss item on both boards; needs a router that prices every plane net, and a known-good setting in the skill |
| The placement check does not see routability faults: no via site for a small pad at the board edge, a part under a connector signal pin, gaps too narrow for a via row, fixed back-side parts that remove via sites under a fine-pitch corner, a Tag-Connect footprint boxed by its own holes (both) | these caused the open connections of routes 1 to 3 on both boards |
| The router's result changes with small edits and `L route` has no way to keep the routes of the last pass; the workaround was copying router escapes into `copper.txt` (Fable) | about three routes |
| The router ignores noise: I2C 0.2 to 0.3 mm from switch-node vias, no keep-away option (Fable) | Noise 1.6 until laid by hand |
| `copper.txt` does not take full net names with spaces, although the format reference says so; `NAME@N` cannot name `Net-(U403-...)` nets (both) | one rebuild |
| The format reference says `unvia` cannot remove ground-escape vias; it can (Fable). Twin ports get different ground-escape vias, so a `shift` copy of hand copper is not safe (Fable) | reference to correct |
| `L view` does not draw inner-layer pours (Opus); `view` options missing from the README (Fable) | |
| No guidance on which inner layer is safe for long hand lanes (In2 is the PACK_P sheet, In3 the 3V3 sheet) (Fable) | one failed route |
| Six helper scripts written by Fable in its own folder: absolute pad coordinates, free-space search, open pieces of a net, a clearance pre-check of hand copper, victim-to-aggressor proximity | candidates for the kit; with the clearance pre-check every later rebuild was DRC-clean at the first try |
| Route time quoted as 11 to 25 min, seen 3.5 to 45 min; the stage 1 gate spends one of three hot grades; plain `L grade` (coupling, no hot loops) is not capped and the skill does not say so (Fable) | wording |
| The stage 3 target "routed loss within about 0.25 W of the plan" was not met by either board (Opus +0.36 W, Fable +0.26 W) | see the first row |
| The new `unvia` message worked: Opus read "MISSED" and fixed the line; `L joins` found shut-in nets on both boards | closed gaps from the first test |

## Third clean-start run: routing-loss and via-site fixes, Opus 5.5 against Fable 5.2 (2026-12-08)

Plan: last section of `PLAN.md`. Same prompt, caps and clean start as the rerun; checkouts at e22291a
(`leakscan.py`: 0 of 1569 earlier part spots, now including the rerun's two placements). Boards, text files,
keep-routes files, grades, notes and the agents' own helper scripts: project files `layout-bench/third-fable` and
`third-opus`; pictures in `third/`.

Changed since the rerun (again a run with changed skills and kit, not a repeat): `L sites` (via-site and shut-in
check with the router's own rules, run by `L place` and `L joins`); an improve step at the end of `L route` that
lays again the routes that cut across the planned current; `L route --keep`; joins KiCad reports open are laid
again in the next pass; net names with spaces in `copper.txt` and `routes.txt`; six helper commands from Fable's
rerun; the `unvia` reference corrected.

| | Fable 5.2 | Opus 5.5 | Rerun: Fable / Opus |
|---|---|---|---|
| Gate (with the top-side line) | **pass** | **pass** | pass / pass |
| KiCad unconnected / DRC errors (saved fills and refilled) | 0 / 0 | 0 / 0 | 0 / 0 both |
| Hot loops, tier 1; sum | 7 of 7; 5.89 nH | 7 of 7; **5.84 nH** | 5.51 / 6.64 nH |
| Copper loss after cleanup (planned) | **1.072 W** (0.772) | 1.190 W (0.940) | 0.934 (0.671) / 1.529 (1.167) |
| Completion /15 | 14.77 | 14.13 | 14.23 / 13.75 |
| Ringing /20 | 18.05 | 18.30 | 19.95 / 14.30 |
| Losses /15 | 14.85 | 13.44 | 15.00 / 8.14 |
| Noise /10 | 1.45 | 6.55 | 5.45 / 6.72 |
| Cleanliness /10 | 8.41 | 6.98 | 7.14 / 7.60 |
| Manufacturability /5 | 4.83 | 4.42 | 4.47 / 4.08 |
| Computed lines /75 | 62.4 | **63.8** | 66.2 / 54.6 |
| Placement /15, judged blind | 12 | 13 | 12 / 13 |
| Hand work: lines in moves / copper / routes | 240 / 56 by hand + 282 generated stubs / 12 | 245 / 81 / 8 | 224 / 223 / 11 and 225 / 85 / 9 |
| Runs used: placement screens / copper rebuilds / routes / hot grades | 5 / 13 / 8 (cap) / 3 (cap) | 2 / 7 / 7 / 3 (cap) | 7 / 3 / 7 / 3 and 9 / 8 / 8 / 2 |
| Clock time: first board through the gate / final board | 3 h 53 min / 4 h 58 min | 3 h 05 min / 4 h 08 min | 4 h 17 / 5 h 35 and 4 h 16 |
| Help needed | none | none | none |
| Kit modified by the agent | no | no | no |
| Lead's regrade (`--hot`, same commit) | same numbers, line for line | same numbers, line for line | |
| Rebuilds with the lead's kit | yes, from its text files and its keep-routes file: 0 / 0, 1.074 W | yes, from its text files and its last routes: 0 / 0, 1.178 W (see below) | |

What it shows:

- **The gap between the two models closed: 63.8 against 62.4 of 75, where the rerun had 54.6 against 66.2.**
  Opus 5.5 gained 9 points, nearly all on Ringing (6.64 to 5.84 nH) and Losses (1.53 to 1.19 W). Fable 5.2 lost
  4, on Noise (5.45 to 1.45), Ringing (5.51 to 5.89 nH) and loss (0.93 to 1.07 W). One run each: the swing of
  Fable's own score between two runs (4 points) is as large as the difference between the models now, so this says
  "about equal", not "Opus ahead".
- **Most of Opus's gain is in its placement and copper plan, not in routing.** Its planned loss fell from 1.167 to
  0.940 W (no thin CELL_P path this time) and its converter loops are 0.72 to 0.98 nH (0.85 to 1.0 before). It
  placed the whole board in one go and used 2 placement screens of 12.
- **The routed loss is still 0.25 to 0.30 W over the plan** (Opus +0.25, Fable +0.30; rerun +0.36 and +0.26). By
  net it is the same on both boards: PACK_P +0.11 W (signals and vias in the In2 pack sheet), GND +0.06 to
  0.08 W, and 0.05 to 0.09 W that is not a cut at all but the PP5V joins, which the plan counts as 0 W because
  PP5V is open until it is routed. The improve step ran in every route and was taken every time (its price sum
  fell 1 to 55 %), but on new boards it bought far less than on the two proof boards (0.06 to 0.09 W there). The
  PACK_P sheet is the open item: Fable priced it (`--softpen=PACK_P:2:1.0`) and still lost 0.11 W in it.
- **The via-site check did not cut the open connections of the first routes.** Both placements passed it
  (0 fail), and the first routes still left 17 and 16 connections open on Fable's board and 13 and 10 on Opus's.
  The opens were knots at the CC protectors, walled charger pins and pull-up rows under the PD chips: congestion
  by router order, which the check does not model (`--trial` is the nearest it has). Opus closed its board on
  route 3, Fable on route 5.
- **Keep-routes changed how the agents work.** After the first closed board every route kept the last one's
  tracks: 2 to 6 minutes a route instead of 12 to 45, and both agents used the freed runs for score work (Opus:
  three hand lanes took Noise 0.6 to 6.55; Fable: one signal width, Cleanliness widths 0.10 to 2.23 of 2.5).
- **Fable's low Noise is one net it could not mend.** It wrote its own pass on the kit's router library
  (`quiet.py`, below) that took the analog and I2C pickup from 943 to 590 mV, but the last route did not keep one
  of its routes (Port 1 I2CC_SDA, laid again beside a gate via: 95 mV) and no route was left.

### Are the placements independent?

| Pair | Median distance | Same spot (0.05 mm) | Within 1 mm |
|---|---|---|---|
| third Opus and third Fable | 10.9 mm | 0 | 7 |
| third Opus and its rerun board / its first board | 4.4 / 6.9 mm | 0 / 1 | 22 / 19 |
| third Fable and its rerun board / its first board | 10.0 / 10.0 mm | 0 / 1 | 10 / 5 |
| third Opus and team B / rerun Fable | 7.1 / 6.6 mm | 0 / 0 | 8 / 12 |
| third Fable and team B / rerun Opus | 13.6 / 10.4 mm | 1 / 0 | 10 / 3 |

The two boards are further apart than in any earlier pair. Opus kept its concept a third time (FETs either side
of the inductor, bucks in the top corners) without being able to read its earlier boards; Fable's is a new
arrangement (FET pairs side by side above the inductors, Port 2's buck between the PD chips).

Read audit: no file of the lead's run folders, earlier placements or project files was opened during the runs.
Nine kit files of the lead's repo were (`layout.sh`, `boards/monolith/board.sh`, `grade/grade.sh`,
`grade/score.py`, `route/route.sh`, `route/edbg.py`, `copper/ecopper.py`, `helpers/hcheck.py`,
`tools/floorplan/hot_score.py`): the same files as in the checkouts, read by a relative path from the session's
default folder, no placement in them. As before the audit records only a file's first read and cannot show
whether one run read the other's folder; the table is the evidence there.

### Blind placement grading

One grader agent (Opus 5.5), the two renders with run names cropped off, the six stored boards as anchors.
Opus **13**: "each 5 V buck beside its own connector and PD chip, mirrored at the outer edges; the most orderly
board of the eight; FET pairs either side of the inductor, flagged at 10.4 mm against 9, and the charger ICs
8.1 mm from their FETs". Fable **12**: "FET pairs textbook side by side, but U503 sits 11.1 mm from Q501 while
U403 is 3.7 mm from Q401; U504/L502 between the PD chips; the centre column is crowded". The grader put its own
confidence in the order at about 65 %. The lead looked at both renders and agrees: Opus's is the more regular
picture.

### What happened in the runs

- Two restarts of the session's worker ended the agents (06:30 and 09:01 UTC). The Opus agent of the first launch
  ended at once without doing anything, so Opus's run starts at 06:37; Fable's at 04:12. Fable lost a running
  route at the first restart (started again, not counted); both were resumed from their notes with the same
  prompt. Times in the table are clock times and include about ten minutes of restart per run.
- Fable: all parts placed before the first screen; hot screen on planned copper 6 of 7 loops (one solve killed
  for memory, solved singly later); routes leaving 17, 16, then fewer connections open, route 5 closed the board
  (gate pass 57.8, Noise 0); then one signal width, generated pad-centre stubs for the connection-width
  warnings (127 to 13) and `quiet.py`: 62.4.
- Opus: one placement, routes leaving 13 and 10 open, hand CC lanes and via escapes, route 3 closed it (gate pass
  55.2); two ground vias for isolated copper, then three hand lanes for TS and I2C on inner layers: 63.8. A
  narrow-width try lost 2 points (pickup moved to another net) and was dropped. It left the eighth route unused
  because no hot grade was left to gate a new board.
- Fable's `quiet.py` is outside the kit's commands but not outside its rules: it reads a run's routes, prices
  cells near switching copper, lays the named quiet nets again with the kit's own `connect`, and writes a routes
  file that goes back in through `L route --keep`, so the router and KiCad check everything. It is the missing
  noise keep-away, written by the subject.
- Token records exist only for the last segments (Opus 79 k tokens and 154 tool calls in 1 h 43 min; Fable's
  last segment 100 k and 16 calls). Cost is not measured; both are far below the $300 cap.

### Gaps found

| Gap (who) | Note |
|---|---|
| PACK_P on In2 loses 0.11 W to signals and vias on both boards even when priced; GND 0.06 to 0.08 W | the remaining routing loss; a pack sheet the router may not enter except at named crossings is the next thing to try |
| The plan's loss leaves out PP5V (open until routed), so "routed minus planned" overstates the cut by 0.05 to 0.09 W | count the joins' loss in the plan or state the target without them |
| The first routes still leave 10 to 17 connections open on a placement that passes `L sites`: CC protector knots, walled charger pins, pull-up rows | congestion by router order; a default `--trial` and a rule for the CC protector block in the placement skill |
| The router gives different results on the same input: the same keep file kept 323 routes in the agent's run and 326 in the lead's rebuild, and the lead's rebuild of Opus's board through its second-to-last routes left SDA open; from its last routes it closes (0 / 0, 1.178 W) | find the unordered step; until then a board is rebuilt from its last `rt.routes.json` |
| `L route --keep` stops with an error when a kept route has no items, and removes `rt.*` (Fable) | kit bug, small |
| `--keep` drops some kept routes without saying which (5 of 360 on Fable's last route, one of them its quiet I2C route) | print the dropped nets; let a file mark routes as fixed |
| No noise keep-away in the router (both; Fable wrote `quiet.py`, Opus hand lanes) | take `quiet.py` into the kit as a route step |
| 0.05 mm grid ends tracks on pad corners: 55 to 127 connection-width warnings, more at 0.15 mm width (both; Fable generated 282 stub tracks) | end routes on pad centres in the router or the tidy pass |
| `L hcheck` flags rounded pads by their box (Opus) and does not take quoted net names (Fable) | small |
| The planner leaves the ground pins of the pack-leg FETs (Q402, Q502) without copper or a via site (Fable) | hand copper each time; planner rule |
| The hot-loop solver was killed for memory on one loop of planned copper (Fable) | one loop, solved singly |

## After the third run: the fixes it asked for, measured on its two boards (2026-12-08)

Logan: "Keep going." This is kit work by the lead on the third run's two finished boards (their text files and
last routes, rebuilt with the changed kit), not a new bench run. Boards after the fixes: project files
`layout-bench/third/after-fixes/`.

| Same placement, copper plan and hand copper; route laid again with `--keep` | Opus's board | Fable's board |
|---|---|---|
| Copper loss after cleanup, before / after | 1.190 / **1.105 W** | 1.072 / **1.022 W** |
| Taken out of planned copper by tracks and via holes, before / after | 0.19 / 0.11 W | 0.21 / 0.16 W |
| Unconnected / DRC errors | 0 / 0 | 0 / 0 |
| Losses /15 | 13.44 / 14.77 | 14.85 / 15.00 |
| Noise /10 (analog and sense pickup, worst I2C) | 6.55 / 7.76 (178 / 90 mV, 27 / 25 mV) | 1.45 / 2.92 (590 / 581 mV, 95 / 76 mV) |
| Cleanliness /10 | 6.98 / 6.60 | 8.41 / 8.18 |
| Computed lines without Ringing /55 | 45.5 / **47.9** | 44.3 / **45.7** |

Ringing was not solved again: no power copper moved. With the third run's ringing the boards would read 66.2
and 63.8 of 75.

What was wrong and what changed:

- **Where the pack-sheet loss comes from** (measured by taking copper off the routed boards and solving again):
  of the 0.11 W the pack net lost in routing on each board, signal tracks on In2 cost 0.07 to 0.08 W and via holes
  0.05 to 0.07 W (they overlap). The In2 sheet loses 20 to 27 % of its area and the current moves to the smaller
  In4 copy, whose loss doubles.
- **The improve step had two faults.** A route that joins three or more pieces of its net was never laid again
  (it printed as "no path"), and a cheaper route was thrown away whenever it parted the 3V3 sheet on In3, which
  nearly every move off In2 does. Both fixed: many-piece routes are laid again, and a parted plane sheet is joined
  again as part of the new route's price; a new route must also leave every other pour it crosses whole (the first
  try cut a small power pour in two and KiCad refused the step). The price sum of the cutting routes now falls
  by 45 % in the step, where it fell 1 to 5 % in the third run.
- **A higher price on the pack sheet in the improve step only** (`IMPROVE_OPTS`, 6 per cell; 15 buys nothing
  more). In a routing pass such a price leaves nets open, as the rerun showed; in the improve step a route that
  finds no better way simply stays.
- **What is left** in the pack sheet is mostly via holes under the top-side parts (0.05 to 0.10 W). That is
  placement and plan: parts whose signals must leave by via, standing on the sheet's loaded part.
- **`LOSS` line** after `route` and `clean`: routed minus planned loss, split into what tracks and via holes took
  out of planned copper and what the router's joins of nets the plan left open cost (PP5V: 0.05 to 0.09 W that
  was never a cut). The skill's target is now on the first figure.
- **Quiet step** (new, 15 to 45 s, after improve): the stronger model's own `quiet.py` taken into the router.
  Quiet nets of the board pack are laid again with a price near switching copper and kept only when quieter and
  nothing opens. On Opus's board the pickup halves. On Fable's the price it works on falls by three quarters but
  the solver's sum hardly moves: one net, Port 1 TS, takes 259 mV from the pack-leg switch node where the
  thermistor's parts stand, and I2C improves from 95 to 76 mV. The step cannot fix a quiet part placed at a
  switch node.
- **Routes repeat now.** Two builds of the same text files gave different boards because KiCad breaks ties
  between pours of equal priority by item ids, which are random (20 of 92 pours filled differently between the
  agent's build and the lead's), and hands copper to the router in id order. The three scripts that write boards
  now seed the id generator and the dump is sorted. Two fresh builds of Opus's text files, side by side: the same
  planned board to the last vertex, the same routing passes and the same routed loss (1.097 W). One wall-clock
  budget is left in the router (60 s per knot in the last passes); under different machine load a late pass can
  still differ by a rip-up.
- **`--keep`**: an empty route in the file no longer stops the run; a route whose trunk comes later in the file is
  tried again; every net that lost a kept route is printed with the reason.
- **Track ends inside the copper.** The router ended a track on the first cell of a pad, often a corner, and KiCad
  warned that the connection is narrower than the track (53 to 58 warnings on Opus's boards, 127 on Fable's before
  its 282 hand stubs). Stubs added afterwards do not clear the warning (tried). Tracks now start and end two cells
  inside the copper where it is that wide. The same fresh route of Opus's text files with and without it, side
  by side: 10 warnings and 3 connections open with it, 50 warnings and 4 open without. It costs no connections.
- **Trial route in the join dry run.** Both third-run placements passed the bare via-site check and the first
  routes left 10 to 17 connections open. On the planned board the same check, with its trial route, names them:
  for Opus's first placement three `SHUTIN` nets and one `NOSITE` pin at the Port 2 CC protector (four of the
  nets its first two routes left open), in 2 minutes. `L joins` now runs it; the placement skill has a rule for
  the CC protector block.

Not done: the fresh route of Opus's final text files from nothing leaves 3 connections open (its board was closed
through a chain of kept routes and hand lanes), so "rebuild" still means text files plus the last routes file;
thermistor and feedback parts beside switch nodes are not caught by the placement check; the knot step's time
budget.

## Fourth clean-start run: a repeat with the changed kit (2026-12-08)

Logan: "Merge and then keep going." PR 7 was merged and the clean-start run repeated on the merged commit
(72b90c4): same prompt, limits and checkout method as the third run, one Opus 5.5 agent and one Fable 5.2 agent
side by side on one machine. The leak scan covers every earlier placement including the third run's (0 hits).
Boards, text files, routes, grades and notes: project files `layout-bench/fourth-opus` and `fourth-fable`.

| | Opus 5.5 (run p1) | Fable 5.2 (run m2) |
|---|---|---|
| Gate | **pass**, unaided | **pass**, unaided |
| Unconnected / DRC errors | 0 / 0 | 0 / 0 |
| Hot loops, sum | 6.18 nH (7 of 7 tier 1) | 5.50 nH (7 of 7 tier 1) |
| Copper loss after cleanup (planned) | 1.028 W (0.927) | 0.859 W (0.765) |
| Taken out of planned copper by routing | 0.098 W | 0.060 W |
| Completion /15 | 14.35 | 14.91 |
| Ringing /20 | 16.6 | 20 |
| Losses /15 | 15 | 15 |
| Noise /10 (analog and sense sum, worst I2C) | 6.98 (270 mV, 17 mV) | 7.41 (148 mV, 24 mV) |
| Cleanliness /10 | 7.11 | 6.94 |
| Manufacturability /5 | 4.59 | 4.92 |
| **Computed lines /75** | **64.6** | **69.2** |
| Placement by eye, blind /15 | 12.5 | 13 |
| Placement screens / copper rebuilds / routes / hot grades | 1 / 14 / 4 / 2 | 9 / 8 / 6 / 3 (cap) |
| First route left open | 7 connections | 8 connections |
| First gate pass / final board | 4 h 01 / 4 h 01 | 3 h 22 / 3 h 55 |
| Lead regrade | equal line for line | equal line for line |

What it shows:

- **Both pass again, and both boards are better than any earlier clean-start board of the same model.** Fable's
  69.2 is the best computed score of any bench board (clean start 67.8, rerun 66.2, third run 62.4). Opus's 64.6
  follows 63.8 in the third run, 54.6 in the rerun and a failed gate in the first test.
- **The agents got the routing-loss gain the lead measured.** Routing took 0.098 and 0.060 W out of the planned
  copper, against 0.19 and 0.21 W on the third run's boards and 0.26 to 0.36 W before that. Both now score 15 of
  15 on Losses, and both read the new `LOSS` line and worked to its 0.15 W target.
- **Noise is no longer a model difference**: 7.0 and 7.4 of 10, where the third run had 6.55 and 1.45. The quiet
  step ran in every route of both.
- **First routes left 7 and 8 connections open** (third run 10 to 17, with the same check passing). What was left
  is fine-pitch pins of the PD chips (pins 9, 10 and 16 to 18 of U401/U501) and feedback nets, closed by hand
  escapes one or two nets per route. Fable said a list of pins with no escape before the first route would have
  saved three or four routes.
- **The gap that is left is ringing and it is placement**: Opus 6.18 nH against Fable 5.50 nH, 3.4 points. Opus
  fixed its placement after one screen and did everything else in copper (14 of 15 rebuilds); Fable used 9
  screens. The other lines are within half a point either way.
- **Run-to-run spread**: Fable's four clean-start scores are 67.8, 66.2, 62.4, 69.2, with skills and kit changing
  between each. Four runs of each model, eight in all, seven gate passes; the one failure was the first.
- **Same text files, same board, across checkouts**: the lead's rebuild of each board gives the subject's planned
  board byte for byte (the third run's could not be compared this way).

What did not hold:

- **Rebuild from the last routes file is not exact.** With `--no-improve --no-quiet` (the skill's rebuild line)
  the kept-routes step lays 9 to 11 nets again that it should keep ("joins nothing as the board stands"; the same
  nets on both boards: CELL2, CELL_1N, DRV_SUP, CHG_INH, EN_5V2, IRQ_N). Fable's board still closes (0 / 0,
  0.876 W against 0.859 W). Opus's is left with 1 connection open (Port 2 SW1, which its own run closed in the
  improve step) at 1.088 W; with the improve and quiet steps left on it closes: 0 / 0, 1.035 W against 1.028 W.
  Both boards rebuild to a passing board, neither to the same board. Fixed the same day (below).
- **Read audit: one folder was blind.** Arming the audit, the lead ran `git status` in its own repository after
  resetting the file times, which reads every file; with the file system's access-time rule later reads no longer
  show. The folders that hold earlier boards and placements (the lead's runs and scratch, the third run's two
  folders, project files) show no read at all. The lead's repository holds no clean-start placement, only the kit,
  the skills and the older team examples.
- **Placement distance**: the two boards are 4.9 mm apart at the median with no movable part on the same spot.
  Each is closest to an earlier board of Opus (median 3.8 to 4.4 mm; 40 parts within 1 mm): the concept the
  skills steer to is settling. Fable's two charger FETs Q402 and Q502 stand on the exact spot Opus's third board
  used (117.95, 92.6: the inductor's centre line and a round number); that board's folder shows no read.

What the subjects reported about the kit and skills (their words shortened):

- `L route` keeps running passes after nothing changes; Fable stopped four routes by hand and each still counted.
- The skills point to worked examples that a bench checkout does not have.
- The planner joins PP5V only from the buck inductor to its output capacitors; Opus had to write its own planner
  constraints to add the PD chip's pin and capacitor. It also drops a hand via now and then and leaves the hand
  track dangling.
- The planner's own copper walls pins in (PP5V join over U405 pins 9 and 10; CELL_P inner zones over SDA and
  NRST); `L joins` saw the second, not the first.
- `--keep` keeps a route that has a DRC error of its own.
- Two different hot-loop sums (5.5 nH in the gate, 4.1 nH adding another field); the thermal rise of about 290 K
  is not explained anywhere; `plan.env` is in the hand-over list though optional; a cap of 3 hot grades leaves one
  try after the first graded board.
- Cleanliness is the weakest line on both (58 and 63 width steps, mostly hand copper at 0.15 mm beside the
  router's 0.2 mm).

### Fixed straight after the fourth run (lead, same day)

- **Keep-routes.** The improve, quiet and knot steps store a route they lay again in parts, and no part alone
  joins two pieces of its net, so the kept-routes step dropped all of them. It now tries a net's leftover parts
  together. Rebuilds of both boards from their text files and last routes file, without improve and quiet:
  nothing open, 0 DRC errors, 0.858 W against Fable's 0.859 W (376 of 381 routes kept) and 1.033 W against Opus's
  1.028 W (372 of 383). The boards are not identical track for track.
- **The router stops** when two passes in a row leave the same nets open (`STALL_STOP=0` runs all passes).
- **Fine-pitch pins before the first route.** No new check was needed: Fable's two dry runs had named four of the
  nets (`BOXED` at U401 pin 10, U501 pin 17 and the gauge filter) that its routes then left open one per route.
  The placement skill now says to treat each such line, with the nets it lists, as open and to give the group
  its escapes before the first route, and to look for planner copper over signal pins.
- **Skills**: which nH sum is meant, a routes file and any constraints file in the hand-over, how to spend three
  hot grades, examples only where the checkout has them.

### Why the cheaper model's boards ring more, and a one-minute loop screen (lead, 2026-12-08)

Logan: "Go for it" (the hot-loop gap). What was found on the bench boards:

- **Routing did not move the hot loops on the fourth run's boards** (planned copper against the finished board:
  0.01 nH, one loop 0.05). Corrected by the fifth run: there routing added 0.08 and 0.23 nH. The placement and
  the copper plan set the floor; signal routes across loop copper can add to it.
- **The loop solve takes one minute, not 5 to 45.** All seven loops solve in 49 to 78 s on a free machine with no
  KiCad. The skills quoted the times of a loaded bench machine and capped hot grades at three, so the agents
  treated loops as something to look at once or twice. Opus screened its loops once (6.1 nH), did nothing about
  them and froze the placement.
- **New `L hot <run>`**: the loops alone, outside every cap, each beside the best a bench board reached, with the
  change since the last solve and every capacitor's own loop.
- **The cause of Opus's weak loops is one placement fault, on both of its weak boards.** Its pack-leg FETs (fourth
  run) and its port-leg FETs (rerun) stand with their ground pins over the non-ground pad of a fixed back-side
  capacitor (C421, C521; C456, C556), so no ground via fits in or beside those pins and the loop closes the long
  way round. Those four loops solve 0.92 to 0.97 nH; the FET loops without the fault 0.71 to 0.85 nH, except
  two (0.91 and 0.98 nH) that have another cause. On Opus's fourth board, moving FET and first capacitor 1.4 mm so that the planner's vias
  fit: 0.97 to 0.79 nH and 0.95 to 0.80 nH (trial on its planned copper, 0.33 nH of the 0.68 nH between the two
  boards; its hand copper was not redrawn for the move, so this is not a finished board).
- **New check `HOTVIA`** in `L moves` (seconds): names a hot-loop switch or first capacitor whose return pad has no
  via site. Over the eight solved bench placements it fires on exactly those four loops.
- **The eye is not enough**: centring the first capacitor on its FET made that loop worse (0.97 to 1.04 nH); a via at
  the capacitor alone gained 0.02 nH; two vias in the FET's ground pins 0.19 nH (not legal there, hence the move).
- **A loop estimate from pad distances alone** (fitted on 56 solved loops) follows the second capacitor's distance
  but not much else (0.07 nH rms on loops that span 0.71 to 1.13 nH): not put in the kit. With a one-minute solve
  it is not needed.
- The rest of the gap is the 5 V bucks (0.83 and 0.89 nH against 0.72 and 0.76 nH): second capacitor 10 mm from
  the chip, and copper round the first one. Not worked through.

## Fifth clean-start run: with the loop screen and the return-via check (2026-12-08 to 09)

Logan: "Sounds good keep going." Same prompt, limits and checkout method as the fourth run, on the commit with
`L hot`, `HOTVIA`, the keep-routes fix and the stall stop (a5b5a48). Leak scan against every earlier placement
including the fourth run's: 0 hits. Read audit armed last, with no command of the lead's after it: no read of any
folder with earlier boards (16 files of the lead's own `.claude/skills` were read by the lead's session at its
restart). Boards and files: project files `layout-bench/fifth-opus` and `fifth-fable`.

| | Opus 5.5 (run p1) | Fable 5.2 (run p8) |
|---|---|---|
| Gate | **pass**, unaided | **pass**, unaided |
| Unconnected / DRC errors | 0 / 0 | 0 / 0 |
| Hot loops, sum (on the planned copper) | 5.97 nH (5.74) | 5.54 nH (5.46) |
| Copper loss after cleanup (planned) | 1.145 W (0.979) | 0.918 W (0.846) |
| Taken out of planned copper by routing | 0.119 W | 0.073 W |
| Completion /15 | 14.87 | 14.92 |
| Ringing /20 | 17.65 | 19.80 |
| Losses /15 | 14.31 | 15 |
| Noise /10 (analog and sense sum, worst I2C) | 6.24 (246 mV, 37 mV) | 5.29 (291 mV, 23 mV) |
| Cleanliness /10 | 6.71 | 8.98 |
| Manufacturability /5 | 4.91 | 4.94 |
| **Computed lines /75** | **64.7** | **68.9** |
| Placement by eye, blind /15 | 13.5 | 12 |
| Placement screens / copper rebuilds / routes / hot grades | 8 / 7 / 5 / 2 | 8 / 6 / 7 / 3 (cap) |
| First gate pass / final board | 3 h 30 / 4 h 15 | 3 h 39 / 5 h 01 |
| Lead regrade | equal line for line | equal line for line |
| Lead rebuild from text files and last routes file | 0 / 0, 1.145 W | 0 / 0, 0.919 W |

What it shows:

- **Both pass again**: five clean-start runs each, nine of ten gate passes. The scores repeat the fourth run's
  almost exactly (64.6 and 69.2 then). The order by eye is again the other way round.
- **The return-via fault did not come back.** Neither placement has a `HOTVIA` line; both put the pack-leg FETs
  clear of the fixed back-side capacitors, as the placement skill now says. Opus's FET loops on the planned copper
  are 0.74 to 0.79 nH (fourth run: two at 0.95 and 0.97 nH).
- **Both used `L hot` after their placement screens and each changed a part by it**: Fable moved the 3V3 buck's
  first capacitor (1.17 to 0.97 nH), Opus turned a 5 V buck's first capacitor (1.04 to 0.89 nH). Opus used 8
  placement screens where it had used 1.
- **Opus's ringing gap is half closed, and the lead's claim about routing was wrong.** On the planned copper Opus
  is at 5.74 nH against Fable's 5.46 nH (fourth run 6.10 against 5.49 nH). But routing then added 0.23 nH on
  Opus's board and 0.08 nH on Fable's (lead's own solves: 5.74 to 5.97 nH, 5.46 to 5.54 nH); the lead had
  measured 0.01 nH on the fourth run's boards and written that into the skills. Opus traced it: a sense route on
  In3 between the port-leg FET's ground pins and its second capacitor, and two filter routes across the same
  loop, take the second and third capacitors' own loops from 0.82 to 1.46 nH. The router has no price for
  crossing a hot loop's copper and the text files have no way to keep it out.
- **One signal width is worth 2 points of Cleanliness.** Fable took its closed routes file, set every 0.2 mm router
  track to 0.15 mm and laid it again with `--w=0.15 --neck=0.15`: width steps 89 to 0, Cleanliness 6.8 to 9.0. A
  fresh route at one width left a net open; narrowing closed routes did not. The router's default mixes two widths
  on most nets, which the Widths line scores as 0.
- **Rebuilds are now exact in loss** (keep-routes fix): 408 of 409 and 422 of 425 routes kept, nothing open.
- **Noise** went down on Fable's board (5.3 against 7.4 in the fourth run): one feedback divider beside a switch
  node carries 140 of its 291 mV. The quiet step cannot move a part.

Run incidents: two restarts of the lead's worker stopped both agents (resumed from their notes) and one machine
restart cut a grade. Fable's first agent, stopping its own route by name pattern, also killed the wrapper script of
Opus's route (same run name `p1`); Opus's router carried on and only lost two summary lines. No file of the other
run was read or written. The skill already says to stop a run by process id.

What the subjects reported about the kit and skills:

- No way to keep the router out of an area, and no router price on hot-loop copper (Opus).
- Nothing in the kit improves the Widths line; the default router widths score 0 there; no option to re-width kept
  routes (both).
- `L place <run>` needs the moves file path every time; `L grade` wipes the last grade at its start, so a cut
  grade leaves nothing; `L hot U404` matches no loop (name parts only).
- Planner: PP5V pin 34 of the PD chips left unjoined, VBUS pad pairs joined across the CC channels, no via strip
  at one chip column, a shunt pad boxed in (Fable's notes); planner vias on top of tap vias (Opus).
- How a run cut by a restart counts against the caps; what to do when docker is gone.

## Boards that look drawn by hand: 45/90 everywhere, simpler pours (lead, 2026-12-09)

Logan's request after the fifth run: the tracks should be on 45 and 90 degrees basically everywhere, and the wide
complex pours look odd. He would withdraw it if it made the boards worse, so everything below is measured before
and after on the two fifth-run boards, rebuilt from the same text files and the same kept routes.

What was off, measured:

- Signal tracks were already on 45/90. The odd angles were all in the planned copper: about 100 to 120 fat
  pad-to-via stubs per board at any angle (2.4 % and 3.5 % of all track length).
- Pour outlines were grown blobs: 21,700 and 24,500 outline points per board, 46 % of the outline length off
  45/90, nine edges in ten shorter than 0.3 mm. The inner-layer sheets were hulls with long odd diagonals.
- Opus's board changed track width 90 times along its signal tracks (the router laid 0.2 mm with 0.15 mm necks).

What changed in the kit:

- `tools/layout/copper/planner/ortho.py`, the last step of the copper plan (on by default, `ORTHO=0` skips,
  `ORTHO_OPTS` tunes). An odd-angle track becomes a two-piece dogleg in the order that keeps clearance. A pour
  outline is simplified, short or nearly straight edges turn about their middle onto the nearest of the eight
  directions, longer ones get one corner, and a pad or via of the pour's own net that would fall outside is added
  back as a box. Big sheets turn the corner outward where an inward corner would drop their own pads.
- One signal width: the router default is now `--w=0.15 --neck=0.15`, and `route --keep` narrows the two-width
  tracks of an older result to it (`one signal width: N tracks ... narrowed`).

| | Fable's board before | after | Opus's board before | after | after, one width |
|---|---|---|---|---|---|
| Tracks off 45/90 (share of length) | 3.5 % | 0.02 % | 2.4 % | 0.03 % | 0.03 % |
| Pour outline points | 24,474 | 1,739 | 21,656 | 2,236 | 2,236 |
| Width steps along tracks | 0 | 0 | 90 | 90 | 3 |
| Unconnected / DRC errors | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Loss, routed | 0.918 W | 0.922 W | 1.145 W | 1.148 W | 1.147 W |
| Loss, planned copper only | 0.846 W | 0.845 W | 0.979 W | 0.984 W | 0.984 W |
| Hot loops, sum of 7 | 5.54 nH | 5.51 nH | 5.97 nH | 5.92 nH | 5.92 nH |
| Noise line /10 | 5.3 | 5.5 | 6.2 | 6.2 | 6.2 |
| Clean line /10 | 9.0 | 9.0 | 6.7 | 6.7 | 8.9 |
| Computed lines /75 | 68.9 | 69.1 | 64.7 | 64.8 | 66.9 |

So the look costs nothing that the solvers can see: loss within 0.005 W, loops and noise the same or slightly
better, both boards still pass the gate. Fable's board was already on one width (its agent had done by hand what
the kit now does by default).

Honest limits:

- The first version pulled every long odd edge inward and cost 0.012 to 0.022 W of planned loss. Letting short
  edges turn about their middle (up to 0.4 mm either way) took that back; the numbers above are the tuned step.
- 1 and 5 outlines per board keep their old shape (a redraw would drop too much area or a pad of their own), and
  one stub per board keeps its angle because neither dogleg clears its neighbours. The wide hand-drawn bus
  tracks on In4 still have round ends.
- The Clean score does not reward any of this (it never counted planned stubs or outlines), so the pictures are
  the evidence: `handmade/top_fable.png`, `handmade/top_opus.png` in the project files.
- 31 to 35 short stair runs remain in the signal routing, and no agent has run with the new defaults yet. A fresh
  route at one width was only shown by Fable's fifth run; Opus's board here was narrowed from kept routes.
- The big In2 sheet on Fable's board grew outward on its west side, where signal tracks run on In2. With kept
  routes that cost nothing; a fresh route will pay the sheet price there.

## Router changes after the hand-made look: stairs, hot-loop areas, quiet nets, trees (lead, 2026-12-09 to 10)

Logan asked whether the router can be made to avoid stair steps instead of cleaning them up, then approved a list:
a price on hot-loop copper, nets with several pads as one tree, quiet signals away from switch nodes while routing,
one signal width, square ends on the In4 bus. All measured on fresh routes (no kept routes) of the two fifth-run
placements, one change at a time where the machine time allowed. A fresh route differs from run to run in ways a
kept route does not, so single-route differences under about 1 point of Noise or 0.05 nH are not findings.

**What was built** (`tools/layout/route`): a staircase price in the path search (a bend less than 1 mm after the
bend before it pays 12, `EROUTE_STAIR`); a price on the area between every hot loop's switch and its capacitors,
on every layer, vias four times (`--hotpen`, `EROUTE_HOTPEN`); the quiet step's prices for the quiet nets from the
first pass (`EROUTE_QUIETPEN`); a `retree` step that pulls a whole net and joins it again as one tree; the In4 bus
bands as square-ended doglegs on 45/90 (`bus4.py`, `--round=1` gives the old shape).

**What the first fresh routes showed before any of that**: with yesterday's one-width default the improve step was
refused on every fresh route and the boards lost about 0.11 W more than Fable's own fifth-run route. Three causes,
all in how the router's 0.05 mm grid decides that copper is joined, all fixed: a via within a cell of a pad of
its net counted as joined; two 0.15 mm track ends that only touch (left when the via between them is pulled)
counted as joined; and improve dropped a route it judged spare where that route was the pad's only real link (it
now puts such a route back). With the fixes improve is taken again (GND share of the routed loss 0.14 W to 0.05 W).

**Prices in the routing passes cost connections.** Fable's placement, fresh routes:

| Route | Open at the end | Stair runs | Track mm | Loss W | Loops nH | Noise /10 |
|---|---|---|---|---|---|---|
| Baseline, new prices off | 0 | 41 | 3140 | 0.949 | 5.49 | 4.6 |
| Stair price in the passes (before the fixes) | 6 | 10 | 2992 | - | - | - |
| Stair price in the passes (after the fixes) | 2 | - | - | - | - | - |
| Stair + hot-loop price in the passes (before the fixes) | 0 | 9 | 3032 | - | 5.48 | 7.2 |
| Stair + quiet price in the passes (before the fixes) | 1 | 8 | 3007 | - | 5.49 | 9.6 |
| Everything in the passes | 2 | 11 | 3219 | 0.946 | 5.49 | 7.0 |
| Everything but the hot-loop price | 1 | - | - | - | - | - |
| **Safe defaults: all of it after routing** | **0** | **21** | **3133** | **0.940** | **5.51** | **4.9** |

The stair price in the passes does what Logan asked (41 runs to about 10, for 1 to 3 % more track), and the
quiet price can lift Noise a lot (9.6 once). But the same board that closes without them ends with one or two
connections open with them, the same nets on every try (an I2C line with the quiet price, a gate drive with the
hot-loop price, a bootstrap net with the stair price), and letting failed nets retry without the prices did not
close them. An open connection is a hard failure, so none of the three is on in the passes by default.

**The safe form** does the same work after routing, where a net is put back when the new tree is not as whole as
before: retree draws again every net that has stair steps, three or more routes, or tracks through a hot loop's
area, with the staircase and hot-loop prices on, and KiCad has to find the board no worse. On Fable's board:
88 nets tried, 38 kept, stair steps 281 to 224, paid in hot-loop areas 11,220 to 3,024; stair runs in the grade
41 to 21. On Opus's board: 80 tried, 42 kept, steps 338 to 274, hot-loop pay 18,600 to 7,098; stair runs 32 to 24.

| | Fable's board baseline | safe defaults | Opus's board baseline | safe defaults |
|---|---|---|---|---|
| Open connections | 0 | 0 | 1 | 1 |
| Stair runs | 41 | 21 | 32 | 24 |
| Loss | 0.949 W | 0.940 W | 1.151 W | 1.156 W |
| Hot loops | 5.49 nH | 5.51 nH | 5.88 nH | 5.87 nH |
| Noise /10 | 4.6 | 4.9 | 6.1 | 6.0 |
| Clean /10 | 8.8 | 9.1 | 9.0 | 9.0 |
| Computed lines /75 | 68.2 | 68.7 | fails the gate | fails the gate |

Honest reading:

- **Stairs: halved safely, quartered at a price.** `EROUTE_STAIR_PASSES=1` is there for an agent to try first and
  keep when the route closes.
- **Hot-loop price: no measured gain yet.** Tracks left the loop areas (pay down by 60 to 75 %), but the loop sums
  did not move (5.88 to 5.87 nH on Opus's board; 5.83 with the price in the passes, 5.79 with it inside improve,
  where it cut a switch-node pour and the step was refused). The fresh baseline route of Opus's placement is
  itself at 5.88 nH, not the 5.97 nH of Opus's own route, so most of the 0.23 nH seen in the fifth run was that
  route, and what is left is via holes more than tracks.
- **Quiet nets: the after-routing quiet step stays the tool.** Noise moved between 4.6 and 6.4 on the same
  placement with the same settings, so it is route luck more than any switch here.
- **Trees:** the first version (only nets with three or more routes) kept 1 to 4 nets of 50. Its use is as the
  carrier of the stair and hot-loop redraws.
- **Opus's placement does not close on a fresh route** with or without the changes: one ground pad of C502
  stays open (its own fifth-run route closed it at two widths). Not diagnosed.
- **In4 bus:** square-ended doglegs; no change in routing or planned loss on either board. Not looked at in a
  picture yet.
- Lead's own slip, for the fourth time: editing a kit shell script while routes were running broke two of them.

## Power planner and placement screens: supply-pin joins, converter loops, loss per net (lead, 2026-12-10)

Logan approved the improvement list on 2026-12-09. This part covers the copper planner's PP5V terminals, the 5 V buck
loops, and what a weaker agent needs at the placement screen. The router belongs to another thread and is not
touched. Everything is measured on the two fifth-run boards rebuilt from their own text files and kept routes
(before = the "hand-made look" state above). Boards and pictures: project files `layout-bench/planner-placement`.

What was found:

- **PP5V at the PD chip.** The planner's PP5V terminals were the buck's inductor and output capacitors only; the PD
  chip's pin 34, its capacitor and the second VBUS pin 32 were left to the router's power pass, which joined them
  on F.Cu through the CC and SBU lanes. Every bench agent redrew them by hand. New planner rule (`latejoin.py`):
  the pads named in the planner constraints get a checked 0/45/90 track to the net's copper after all pours and
  ground vias are placed, over the top, the inner signal layers and the bottom, with a price on the room in front
  of signal pins so a via wins there. On the two placements it joins 5 of 8 such pads; the other 3 are boxed in by
  the placement itself (a capacitor of another net in front of the pin) and are now named instead of silently
  left open.
- **5 V buck loops.** The gap to the best board was the first capacitor's position along the pin row. With one
  pad level with its pin (the other 0.5 mm off): 0.88 and 0.74 nH. Centred on the VIN / GND pin pair with the
  courtyards touching: 0.76 and 0.68 nH (0.68 is the lowest 5 V loop on any bench board). Centred but 0.12 mm
  further out: 0.83 nH. On Fable's board, already centred, 0.09 mm closer changed nothing (+0.03 nH), and centring
  the 3V3 buck's capacitor by 0.2 mm changed nothing (0.97 nH). The second capacitor is not the cause. The
  placement check now prints `HOTFIT` with the move line for converter chips (not for FETs, where centring
  measured worse).
- **Opus's loss gap is placement, net by net.** Planned loss per net over five bench placements spreads widely:
  fuse to charge FET 0.068 to 0.150 W, PD chip to input shunt 0.003 to 0.077 W, shunt to FET 0.005 to 0.054 W,
  connector to PD chip 0.036 to 0.110 W. Opus's fifth board is 0.365 W over the per-net bests on six nets, Fable's
  0.20 W on four. `layout.sh place` now prints that table (`layout.sh loss`), each net beside the best a bench
  board reached, as `layout.sh hot` does for loops.
- **The In4 PACK_P copy.** Its thin arms to capacitors and small loads (flagged in 8 of 8 picture reviews) are
  gone: bands only between terminals of 2 A or more. Cost 0.001 W on Fable's board and 0.011 W on Opus's. A
  crashed bus-copy step used to be skipped silently; without the In4 copy the pack net loses 0.15 W more, so
  `place` now stops on it.

| | Fable's board before | after | Opus's board before | after (with the two `HOTFIT` moves) |
|---|---|---|---|---|
| Unconnected / DRC errors | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Hot loops on planned copper | 5.43 nH | 5.43 nH | 5.74 nH | 5.55 nH |
| Hot loops, routed | 5.51 nH | 5.51 nH | 5.92 nH | 5.65 nH |
| Loss, planned copper | 0.845 W | 0.848 W | 0.984 W | 1.015 W |
| Loss, routed | 0.922 W | 0.925 W | 1.147 W | 1.159 W |
| Ringing /20 | 20.0 | 20.0 | 17.9 | 19.2 |
| Noise /10 (analog sum, worst I2C) | 5.5 | 5.6 (287 mV, 16 mV) | 6.2 (246 mV, 37 mV) | 5.5 (276 mV, 52 mV) |
| Completion /15 | 14.8 | 14.8 | 14.8 | 14.3 |
| Computed lines /75 | 69.1 | 69.2 | 66.9 | 66.7 |

Honest reading:

- Fable's board is unchanged within noise: its agent had already done by hand what the planner now does.
- Opus's board gains 1.3 points of Ringing and loses them again elsewhere. Its planned loss rises 0.03 W because
  Port 1's PP5V is now joined and counted in the plan (it was an open net before, counted only after routing) and
  the In4 arms are gone. Twelve of 410 kept routes had to be laid again round the new copper; one I2C net now runs
  nearer a switch node (37 to 52 mV) and two stubs dangle (Completion). That is the router's spread on re-laid
  routes, not a planner effect, but the board is not better overall.
- The loss table and the `HOTFIT` line change nothing on a finished board. They are there for the agent that is
  still placing, and no agent has run with them. The 0.2 to 0.4 W they point at is larger than what routing
  costs, so that is where the next bench run should show a difference or not.

Tried and dropped:

- A loss estimate at the placement screen from pad distances alone (a tree over the series terminals, squares of
  copper per link): correlation 0.65 to 0.78 with the solved loss on five placements, and it missed the worst
  nets, where the pour has to wind round other parts. The two-minute copper plan stays the measure.
- Checks for stray parts (distance to the rest of the schematic section; long nets inside one block): 16 to 22
  hits per board, most of them legitimate (cell wires, I2C, thermistors). The picture review covers scatter.

Still open from the picture review: the 3V3 sheet on In3 in five or six pieces on Fable's board; the VBUS pour
that wraps the 5 V capacitors.

## Sixth and seventh clean-start runs: the hand-made-look defaults, then the combined kit, and a cheaper model (2026-12-10)

Logan approved the improvement list ("Yep, I approve all. Get to it."). This thread ran the benches for it. Same
prompt, limits, checkout method and measures as the fifth run; run names now carry a prefix per subject. Leak scans
against every earlier board (22, then 24): 0 hits. Read audits armed last: no read of any folder with earlier
boards in either window (only the lead's own session files and, in the last part of the seventh run, the lead's
own regrade jobs).

**Sixth run**: commit ca0b7ab (PR 9 with the ortho step and one signal width as defaults), Opus 5.5 and Fable 5.2.
**Seventh run**: a bench branch of PR 9 at 801db44 (retree after routing, stair / hot-loop / quiet prices off in the
passes) merged with PR 10 (picture review, `grade --need-look`) and PR 12 (PP5V late joins, `HOTFIT`, loss per
net), plus one routing-skill line on `EROUTE_STAIR_PASSES=1`. Three subjects at once on the 4-core machine: Opus 5.5,
Fable 5.2 and, as the cheaper-model test, Sonnet 5.5. Boards and files: project files `layout-bench/sixth-*`,
`seventh-*`, pictures in `sixth/` and `seventh/`.

| | Opus 5.5, sixth (o61) | Fable 5.2, sixth (f61) | Opus 5.5, seventh (o73) | Fable 5.2, seventh (f75) | Sonnet 5.5, seventh (s75) |
|---|---|---|---|---|---|
| Gate | **pass**, unaided | **pass**, unaided | **pass**, unaided | **pass**, unaided | **fail**: 11 connections open |
| Unconnected / DRC errors | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 11 / 0 |
| Hot loops, sum | 5.60 nH | 5.67 nH | 5.63 nH | 5.59 nH | 5.73 nH |
| Copper loss after cleanup | 0.832 W | 0.918 W | 1.160 W | 0.916 W | 1.451 W |
| Completion /15 | 14.8 | 14.8 | 14.9 | 14.9 | 12.6 |
| Ringing /20 | 19.5 | 19.1 | 19.4 | 19.6 | 18.9 |
| Losses /15 | 15 | 15 | 14.0 | 15 | 9.4 |
| Noise /10 (analog and sense sum, worst I2C) | 4.3 (325 mV, 52 mV) | 9.0 (73 mV, 6 mV) | 5.0 (220 mV, 88 mV) | 6.4 (404 mV, 5 mV) | 6.5 (185 mV, 42 mV) |
| Cleanliness /10 (stair runs, width steps) | 9.0 (30, 1) | 9.1 (28, 2) | 9.2 (9, 7) | 9.2 (18, 3) | 9.1 (28, 1) |
| Manufacturability /5 | 4.8 | 4.9 | 4.9 | 4.9 | 4.9 |
| **Computed lines /75** | **67.5** | **71.8** | **67.3** | **69.9** | 61.3 (gate fail) |
| Placement by eye, blind /15 | 13 | 12 | 12.5 | 13 | 11.5 |
| Placement screens / copper rebuilds / routes / hot grades | 4 / 9 / 8 (cap) / 2 | 6 / 11 / 6 / 2 | 1 / 11 / 5 / 1 | 2 / 12 / 8 (cap) / 2 | 2 / 5 / 4 / 1 |
| Wall time | 5 h 15 | 4 h 16 | 3 h 39 | 4 h 14 | 7 h 00 |
| Lead regrade | equal line for line | equal line for line | equal (67.3) | equal (69.9) | equal (61.3, gate fail) |
| Lead rebuild from text files and last routes file | 0 / 0, 0.832 W | 0 / 0, 0.918 W | 0 / 0, 1.159 W | 0 / 0, 0.917 W | not rebuilt |

What the sixth run shows (hand-made look and one width as defaults):

- **Best scores so far, both models**: 67.5 and 71.8 against 64.7 and 68.9 in the fifth run. Both unaided. Six
  clean-start runs each: eleven of twelve gate passes.
- **Cleanliness is 9 on both boards with no hand work on widths** (fifth run: 6.7 for Opus; Fable reached 9.0 only
  by re-widthing its routes file). Width steps 1 and 2. This is the one-width default doing what it was built for.
- **Opus's ringing gap is gone**: 5.60 nH against Fable's 5.67 nH (fifth run 5.97 against 5.54). Its loss is the
  lowest of any bench board (0.832 W; 0.049 W taken out of planned copper by routing).
- **What separates the two is Noise**, 4.3 against 9.0. Opus spent its last three routes on it (3.4 to 4.3: a
  bootstrap net moved off In3 beside an enable line, thermistor tap vias moved clear of switch pours). Fable's 9.0
  came with its first closed route. On the fifth run it was the other way round (6.2 against 5.3), so most of this
  is where the router happened to put the sense nets, as the router thread also found.
- **First routes still do not close.** Opus's first route left 18 connections open, Fable's 6; both needed four to
  five `--keep` routes with hand copper at the PD-chip pin rows (CC, I2C, CHG_INT) and the charger's north pin row.
  Opus used all 8 routes.
- Fable lost 4.8 points to six isolated fill islands left by its own `dropz` lines until it wrote a helper to find
  them; nothing in `place` or `route` prints them.

What the seventh run shows (router changes, picture review, planner changes, all at once):

- **No gain in the totals**: 67.3 and 69.9 against 67.5 and 71.8. Fable's own score has moved by up to 4 points
  between runs on the same kit, so neither difference is a finding. Seven clean-start runs each: thirteen of
  fourteen gate passes.
- **Stair runs went down**: 9 on Opus's board and 18 on Fable's against 30 and 28 in the sixth run. That is the
  retree step; neither notes file records a route with `EROUTE_STAIR_PASSES=1`. The Clean line hardly moves (9.0 to
  9.2) because it was already near its top.
- **Opus's loss went up to 1.160 W** (planned 1.00 W, routing took 0.159 W, 0.104 W of it in the pack sheet). It
  used one placement screen and froze; the per-net loss table was on its screen, and it did not act on it. Fable's
  loss is unchanged (0.916 W).
- **The picture review ran only as a self-review.** A bench subject is itself a sub-agent and has no tool to start
  a reviewer, so all three used the skill's fallback (same agent, one sitting). Each found 3 to 6 `fix` items and
  no `reject`; Fable closed two of five and lost a 147 mm2 piece of its 3V3 sheet doing it. The independent
  reviewer, which is the point of that stage, is not tested by this run.
- **Planner late joins**: Fable's notes name one late PP5V join on In3 that crossed a hand strip and had to be
  re-laid; Opus's board has no PP5V loss left to the router (+0.000 W in joined nets, 0.05 W in the sixth run).

The cheaper model (Sonnet 5.5, same prompt, same kit, same limits):

- **It placed all 245 parts legally on the top side in two placement screens, with every hot loop at tier 1
  (5.73 nH)**, and its placement scored 11.5 by eye, between the earlier hand teams and the two stronger models.
  The tools carried it through placement and copper planning without help.
- **It could not close the route.** Four routes: 16, 12, 11 and 12 connections open. The knot is the same on every
  try: the CC protector of Port 2 sits 6 mm off its connector pins and over the PD chip's pin row, with the wide
  VBUS join between them. It named the cause correctly after the third route, said a placement change was needed,
  and judged there was no time for another cycle (each route took 30 to 60 min with three jobs on the machine). It
  stopped at 7 h with 4 routes, 10 screens and 10 rebuilds unused.
- Its loss (1.451 W) is the open VBUS and the unfinished copper, not a placement result.
- This is where Opus 5.5 stood in the first clean-start test (all parts placed, 7 connections open). What moved
  Opus from there to thirteen passes was `L sites`, the join dry run with `BOXED` lines and the stall stop. Sonnet
  had those and read them (its notes quote the `BOXED` line for the PD chip's pin 8) but moved the capacitors
  rather than the protector chip. One run: a result, not a rate.

Run incidents: three restarts of the lead's worker stopped the agents (resumed from their notes each time); docker
had to be restarted once by a subject. Three jobs on four cores slowed every route. Costs are not measured (the
sub-agent record gives tokens for the last segment only: 60 k to 285 k tokens, 35 to 156 tool calls); all runs are
far below the $300 cap.

What the subjects reported about the kit and skills (sixth and seventh run):

- A lane that fits one 0.15 mm track only off the router's grid is reported as "open" with no hint (Fable).
- `dropz` / `drop` leave isolated fill islands that only the grade counts (Fable).
- A ground pad ringed by other nets' escapes gets no via in the pad and no `NOSITE` line at route time (Fable;
  this is the C502 pad the router thread also saw).
- `L hcheck` checks against planned copper only and flags rounded pads by their box (Opus).
- `L grade` wipes the last grade at its start; `--tag` is not explained (Opus, again).
- The skills do not say that a grade without `--hot` is uncapped, and noise is only visible after a 4-minute
  grade; `L prox` shows 0 mm for coupling through vias and the next layer (Opus).
- `route --keep` re-lays any net a hand line blocks without saying where it went (Opus).
- `L place` on a run folder made by hand fails on a missing `base.e.json` with no pointer to `L init`; `NO PATH`
  from `L joins` does not name the obstacle (Sonnet).
- No tool to start the picture reviewer from inside a bench subject (all three).

## Route closure: rip-up loop and escape reservation (lead, 2026-12-11)

The question: can the router close a board from a sound placement with no hand copper? Before this, every bench
board needed hand tracks to close the last 2 to 11 connections. Two steps were added to each route pass. Both run
only on nets the pass still leaves open, so a board that closes without them is not touched.

- **Rip-up loop** (`EROUTE_RRR`). An open net finds its cheapest way through other nets' loose routes. Those
  routes are pulled and laid again. Room that nets fight over gets dearer each round. Pinned power joins and
  `routes.txt` joins may move, but only between the pieces that hold their own two ends. A guard checks after each
  step that every terminal pad, hot-loop pad and join end is still joined, and undoes the step if not.
- **Escapes** (`EROUTE_ESC`). If the loop still leaves nets open, the fine-pitch pins of those nets (pitch up to
  0.65 mm) and their neighbours within 2.5 mm get a short track out of the pad and a via site, solved together per
  chip. Round 1 only reserves them. Round 2 lays them as pinned copper with exact clearances, off the 0.05 mm grid.
  The loop then runs again. A round that leaves more open is undone.

Inputs: the five L0 boards of the closure spike (bench placements and copper plans with the hand signal closures
taken out). Same code for all rows (commit b7b9733), kit defaults otherwise, then `layout.sh clean`, `layout.sh hot`.
Baseline: the kit before this change, same inputs (`baseline.md` of the spike). Shared 4-core box, three routes at
a time, so minutes are inflated for both.

| board | open (nets): baseline -> now | DRC err | route min (base) | loss W clean (base) | hot nH clean (base), tier 1 | stair runs (base) |
|---|---|---|---|---|---|---|
| sixth-opus | 7 -> **0** | 0 | 39 (48.6) | 0.870 (0.866, +0.5 %) | 5.57 (5.58), 7 of 7 | 13 (19) |
| sixth-fable | 2 -> **0** | 0 | 28 (23.7) | 0.945 (0.956, -1.2 %) | 5.67 (5.67), 7 of 7 | 21 (20) |
| seventh-opus | 5 -> **0** | 0 | 25 (32.8) | 1.053 (1.094, -3.7 %) | 5.59 (5.59), 7 of 7 | 10 (11) |
| seventh-fable | 4 -> **0** | 0 | 21 (26.6) | 0.905 (0.898, +0.8 %) | 5.60 (5.59), 7 of 7 | 28 (28) |
| seventh-sonnet | 11 -> 2 (Port 2 CC1, Port 2 I2CC_SCL) | 0 | 82 (67.1) | 1.471 (1.451, +1.4 %) | 5.73 (5.73), 7 of 7 | 29 (28) |

Open = KiCad unconnected on the cleaned board. Loss = `SCORE clean`. nH = sum of the 7 hot loops; every hot-loop
capacitor is still joined (each has its own loop figure). Stairs = `grade/clean.py` on `clean.kicad_pcb`. 0
off-angle segments and one signal width on every board.

**Pass on the four Opus and Fable boards.** All four close to 0 open and 0 DRC errors with no hand copper. Loss is
at most 0.8 % over baseline (sixth-opus +0.5 %, seventh-fable +0.8 %) and lower on the other two. Loop sums equal
baseline to 0.01 nH. Stair runs are fewer or equal (one more on sixth-fable). Route time is about the same. The
loop and escapes are now on by default; `route --no-rrr` and `--no-esc` turn them off.

**seventh-sonnet does not close by routing.** It goes from 11 open to 2, the same two after every pass. This is a
placement fault. The router prints it in the last `escapes:` line of each pass:
`21 fine-pitch pins: 17 escapes reserved, 4 without a site (U501.8(507) U501.16(368) U501.19(0) U505.12(0))`. The
number after a pin is how many legal escapes it had; `(0)` means none fits at all. The Port 2 PD cluster was copied
from Port 1 shifted (-18, -4.8) mm, but its connector J501 sits only 13 mm west of J401. So the CC protector U505
landed west of hole H102, 3 mm in front of U501's north pin row, with the VBUS join and PP5V copper between them.
U505.12 (CC1) has no way out. The fix is to move U505, not to route by hand. The hot-loop capacitor C544 stays
joined (its own loop 2.85 nH, baseline 2.22 nH; the Port 2 5 V loop 0.84 against 0.83 nH). The loss is 1.4 %
(0.02 W) up.

Regression on the two worked examples (old kit against new defaults, same placed board):

| example | old kit: open, DRC, W clean, nH | new defaults: open, DRC, W clean, nH |
|---|---|---|
| monolith-clean team-b | 3 (EN_5V1 x2, Net-(U102-V2)), 0, 0.979, 5.68 | 2 (EN_5V1 x2), 0, 0.986, 5.68 |
| monolith team-e (README quick start) | 5 (Port 2 LG1, Port 2 CHG_INT, CELL_1N, SCL, GND), 1 zones_intersect, 1.189, 6.77 | 1 (Port 2 LG1), 1 zones_intersect, 1.211, 6.75 |

Neither example closes on today's kit, old or new. The new defaults leave fewer nets open (team-e loss +1.9 %,
from the four nets it now routes). In both, the net left open has no way even through other nets' routes ("0
routes pulled" every round): it is walled by planned copper (team-b: U404.2, between the planned GND and PACK_P
copper). The zones_intersect error is in the planned board before routing. Both examples are older than the
planner changes and need their copper.txt brought up to date. That is not router work.

What it took on the way:

- A pulled power join used to be laid again between any two pieces of its net. On seventh-sonnet that cut the
  Port 2 5 V capacitor C544 out of its hot loop. Now a join goes back only between its own two ends, on hard copper
  first, and the guard undoes the step otherwise.
- The kit's second chance in `route_all` dropped nets pulled while another pulled net was laid again. The pass said
  0 failed while KiCad found the net open. Fixed.
- Escapes reserved for every fine-pitch pin from the start made things worse (pass 1 on sixth-opus left 5 open
  where the loop alone left 0): about 90 reservations wall in too much. They now run only after the loop has left
  nets open, and only at those nets' chips.
- Laid escapes were first checked against the grid only. DRC clearance errors followed (laid escapes inside the
  0.25 mm rule to high-current copper). Every laid escape is now checked on its exact shape against pinned copper and reservations,
  with the high-current rule where it applies.

Freerouting was the other way tried (spike arm 2, Freerouting 2.5 as a finisher). It closed 1 of 29 open connections
on the five boards and no board reached 0. KiCad's DSN export writes zone outlines as planes, and real fills crash it
at load. Routing all signals itself, it left 34 connections open and 27 DRC errors on sixth-opus, against our 7 and 0.
A second router is a dead end here.

## Eighth clean-start run: Opus 5.5 alone on main with the rip-up router (2026-12-13)

Logan asked for one run of the merged kit (main b411d99: hand-made look, picture review, planner changes, rip-up
loop and escapes on by default), Opus 5.5 only (no Fable tokens left, so no Fable subject and no Fable grader).
Same prompt, limits and checkout method as the seventh run, prefix o8, alone on the 4-core machine. Leak scan
against 25 earlier boards and both worked examples: 0 hits. Read audit: no read of any folder with earlier boards
(only the lead session's own skill files). One worker restart at 3 h 50 min; resumed from PROGRESS.md, the
running route job carried on.

| run | gate | total /75 | Ringing | Losses | Noise | Clean | nH sum | loss W | time | place / rebuilds / routes / hot |
|---|---|---|---|---|---|---|---|---|---|---|
| eighth-opus (o82) | pass | 63.6 | 17.3 | 15.0 | 2.8 | 9.0 | 6.03 | 1.016 | 4 h 20 | 5 / 7 / 4 / 2 |
| seventh-opus (o73) | pass | 67.3 | 19.4 | 14.0 | 5.0 | 9.2 | 5.63 | 1.160 | 3 h 39 | 1 / 11 / 5 / 1 |
| sixth-opus (o61) | pass | 67.5 | 19.5 | 15.0 | 4.3 | 9.0 | 5.60 | 0.832 | 5 h 15 | 4 / 9 / 8 / 2 |

- Lead regrade equals the subject's grade line for line. Rebuild from the text files (moves, copper, routes,
  plan.env, route_env.sh, `route --keep` on rt.routes.json): 0 unconnected, 0 DRC, 1.020 W.
- **Route closure worked as intended.** Route 1 left 8 open (charger gate-drive strip, CHG_INT, I2CC_SCL); the
  agent spread the strip in moves.txt and route 2 closed 0 open / 0 DRC with no hand signal tracks. Sixth and
  seventh runs both needed hand closures at PD-chip pins.
- **The board is 4 points lower**: Ringing (6.03 nH; the 3V3 buck loop 1.26 nH against about 1.0 on both earlier
  Opus boards, its HOTFIT spot blocked by fixed TP113; Port 1 5 V loop 0.88 against 0.65-0.74) and Noise (2.8;
  the In3 3V3 sheet cut by signal bundles; a quiet-price reroute took Noise 2.2 to 2.8 for +0.03 W). Q401/Q402
  and Q501/Q502 10.5 mm apart against the 9 mm proxy. One run: within the spread seen before (Fable 62.4-71.8).
- Picture review ran only as self-review again (the subject had no sub-agent tool); the gate counts it.
- Placement independence: median 4.1-9.0 mm from every earlier board, at most 4 parts within 0.1 mm of any one.

Two open faults from the combined-kit check (fresh routes of the fifth-run placements on main, same day):

- Fifth-opus placement: planned Port 1 PP5V late join crosses the CC1 track from its copper.txt. Still there:
  3 DRC errors (1 tracks_crossing, 2 clearance) in planned copper, routed 0 open. Planner fault, not router.
- Fifth-fable placement: Port 1 CC2 (U401) stays open (2 pieces) after the rip-up loop and escapes. 0 DRC, 0.940 W.
- Neither appears on the eighth-run board (0 open, 0 DRC).

Files: project files `layout-bench/eighth-opus`, pictures `layout-bench/eighth/`.

## Thirteenth run: Opus 5.6 against Opus 5.5 on the same kit (2026-12-22)

**Question** (Logan): how does Opus 5.6 do against the earlier models?

**Setup.** Three Opus 5.6 agents (claude-opus-5-6, every call checked in the transcript) on the clean start, side by
side on a 4-core machine. Kit commit 616747e, medium effort, prompt, run caps, 12 hours, 700 tool calls and $300 are
those of the twelfth run (three Opus 5.5 agents, 2026-12-15); only folder names, run names and the deadline differ.
The prompt was taken word for word from that run's transcript. Prompts: `/mnt/project-files/layout-bench/prompts/`.
All boards below were graded again by the lead with one grader (main at 6649808), because the hot-loop solver changed
in PR 17: nH figures are lower than the ones the runs reported.

| Board | Gate | Total /75 | Ringing /20 | Losses /15 | Noise /10 | Clean /10 | Loops nH | Loss W | Analog pickup mV |
|---|---|---|---|---|---|---|---|---|---|
| Opus 5.6 a | pass | 71.5 | 19.7 | 15 | 7.9 | 9.2 | 4.93 | 0.779 | 85 |
| Opus 5.6 b | pass | 72.6 | 19.8 | 15 | 8.8 | 9.3 | 4.90 | 0.730 | 60 |
| Opus 5.6 c | pass | 72.0 | 19.0 | 15 | 8.8 | 9.4 | 5.04 | 0.743 | 60 |
| Opus 5.5 12a | pass | 70.6 | 19.7 | 15 | 7.2 | 9.1 | 4.92 | 0.974 | 128 |
| Opus 5.5 12b | pass | 65.8 | 16.9 | 15 | 5.1 | 8.9 | 5.41 | 0.923 | 351 |
| Opus 5.5 12c | pass | 65.1 | 19.3 | 15 | 2.1 | 8.9 | 5.00 | 0.933 | 563 |
| Opus 5.5, eleventh run (slightly older kit) | pass | 70.8 | 19.8 | 15 | 7.1 | 9.1 | 4.91 | 0.822 | 161 |
| Fable 5.2, sixth run (older kit) | pass | 71.8 | 19.1 | 15 | 9.0 | 9.1 | 5.03 | 0.918 | 73 |
| Fable 5.2, seventh run (older kit) | pass | 69.6 | 19.2 | 15 | 6.4 | 9.2 | 5.01 | 0.916 | 404 |

Sonnet 5.5 (seventh run, older kit) did not pass the gate: 11 connections stayed open. It was not run again.

- Mean 72.0 against 67.2, and the spread fell from 5.5 points to 1.1. The worst 5.6 board beats the best of the
  three matched 5.5 boards. With three runs each this is a clear direction, not a precise size.
- Most of the gain is Noise (8.5 against 4.8 on average): the 5.6 agents read the per-net pickup list and moved
  the worst nets one at a time. Loss is about 20 % lower (0.75 against 0.94 W), which the rubric does not reward:
  Losses is full below 1.1 W.
- Time: 3 h 0, 3 h 46 and 3 h 56, against about 3 h 20, 6 h 25 and 8 h 25. Routes also ran faster on this machine
  (7 to 20 min; one 12c route took 75 min), so do not credit all of the time to the model.
- Used: 4 to 6 placement screens, 3 to 7 rebuilds, 4 to 8 routes, 1 to 3 hot grades. Two of three never ran `L block`.
- The whole session had cost about $89 when the third run ended, setup included: under $30 per board.
- Read audit clean. By eye (lead, not blind): Port 2 is a shifted copy of Port 1 on all three, more regular than on
  the 5.5 boards. Picture reviews inside the runs were self-reviews.
- The board is close to used up as a test: 3 points are left, about 1.5 of them Noise.
- Kit faults the runs named: `route_env.sh` not sourced (fixed since, PR 19); `route --keep` lays kept nets again in
  the improve step; a hand zone in `copper.txt` deletes hand tracks above it; `L hot` drops a loop whose solve failed;
  route times in the skill are far too long; DRV9_OFF at 164 mV and CHG_INT cost no points.

Boards: `/mnt/project-files/layout-bench/thirteenth-opus56-{a,b,c}`. The small-board round is in `suite/RESULTS.md`.

## What the bench says overall

- With the kit and four skills, one cheaper-model agent takes Monolith from a finished hand placement to a board
  that passes every hard limit in about three hours, unaided, five times out of five (tier 0, two tier 1, two
  tier 2 counting the Fable run).
- On the computed rubric lines the bench boards score 65 to 68 of 75. The boards the six teams made scored 59
  to 61 on the same lines, at 5 to 50 times the cost.
- Opus 5.5 and Fable 5.2 produced the same board quality in tier 2, but both started from the same finished hand
  placement and moved about 50 of 289 parts, so most of that sameness is the starting board, not the skills. See the
  correction at the top of the tier 2 section.
- Placement is not tested by tiers 0 to 2. The 13 to 13.5 of 15 for placement there is mostly the hand
  placement's score.
- From a clean start (only the mechanically fixed parts placed) Fable 5.2 reached a gate pass with the best
  computed score of any bench board (67.8 of 75, 5.55 nH, 1.012 W) in three and a half hours. Opus 5.5 placed
  every part but could not close the last 7 connections inside the run caps (first clean-start test).
- Both first clean-start boards put about 50 parts on the bottom side, which no rule stopped. Logan ruled top side
  only; it is now a hard failure in the check, in copper planning and in the grade gate.
- Rerun under that rule, with a dry run for forced joins and separate run caps: **both models reach the gate from
  nothing with every part on top.** Fable 5.2: 66.2 of 75, 5.51 nH, 0.934 W. Opus 5.5: 54.6 of 75, 6.64 nH,
  1.529 W, a passing board in under three hours but a weak one on ringing and loss. The cheaper model can now
  place and finish the board with these skills; it does not yet make a good one. One run each.
- By eye the order is the other way (Opus 13, Fable 12 for placement): the grader rewards the more symmetric
  picture, the solvers the tighter loops and wider copper.
- Third run, after work on routing loss, via sites and keep-routes: **the two models are about level** (Opus 5.5
  63.8, Fable 5.2 62.4 of 75; both 5.8 to 5.9 nH and 1.07 to 1.19 W, both unaided, both in about four to five
  hours). Opus's gain came mostly from a better placement and copper plan; the routed loss is still 0.25 to 0.30 W
  over the plan, 0.11 W of it in the pack sheet on both boards. Fable's own score moved 4 points between two runs,
  so differences of that size are spread, not model.
- After the third run the lead fixed what it named and laid the routes of its two boards again: loss 1.190 to
  1.105 W and 1.072 to 1.022 W with nothing open, pickup on quiet nets halved on one board, the same text files
  now give the same board twice, and the join dry run names most of the nets a first route leaves open. What
  routing still costs over the plan (0.11 to 0.16 W) is mostly via holes in the pack sheet, which is placement
  and plan. Kit work on finished boards, not a bench result: no agent has used these changes yet.
- Fourth run, a repeat on the merged kit: **both pass again, Opus 5.5 at 64.6 and Fable 5.2 at 69.2 of 75**, both
  with 15 of 15 on Losses and 7 or more of 10 on Noise. The routing-loss and noise gains the lead measured reached
  the agents. Over four clean-start runs each, seven of eight pass the gate. What separates the two now is
  hot-loop inductance (6.2 against 5.5 nH), which is placement.
- Fifth run, with a one-minute loop solve and a check for return vias in the kit: **64.7 and 68.9 of 75**, the
  fourth run's result again. The placement fault behind Opus's weak loops is gone; half of its ringing gap is left
  on the planned copper and the other half is signal routes the router lays across hot-loop copper.
- Sixth run, with the hand-made look and one signal width as defaults: **67.5 and 71.8 of 75**, the best of both
  models, Cleanliness 9 on both without hand work, Opus's ringing gap closed. Seventh run, with the router, picture
  review and planner changes together: 67.3 and 69.9, fewer stair runs (9 and 18 against 30 and 28), no gain in
  the totals. Thirteen of fourteen clean-start runs pass the gate.
- A cheaper model (Sonnet 5.5) on the same kit places the whole board legally with every hot loop at tier 1, and
  does not close the route (11 connections open after four routes, one knot at a CC protector chip). One run.
- Route closure (2026-12-11): with the rip-up loop and escapes on, the router closes the four Opus and Fable
  bench placements with no hand copper, loss and loops as before. Sonnet's placement stays at 2 open: a CC
  protector in front of the PD chip's pin row, which the router names.
- Thirteenth run: **Opus 5.6 passes three of three at 71.5 to 72.6 of 75**, against 65.1 to 70.6 for Opus 5.5 on the
  same kit, prompt and grader, with less spread and about 20 % less copper loss.
- Everything is modelled. No board has been built.

## Next

1. Done 2026-12-09 (section above): boards that look hand-made. Left from it: the last stair runs in signal
   routing, round ends on hand-drawn bus tracks, and a bench run with the new defaults.
2. Router (section above): why a price in the passes costs the same one or two nets every time (then the stair
   price could go on by default); via holes in hot-loop areas; Opus's placement's open ground pad on a fresh
   route; a bench run with the new defaults.
3. Planner: PP5V terminals at the PD chip; hand vias it drops; vias on tap vias; its copper over signal pins.
4. Quiet parts beside switch nodes (a placement check); the 5 V buck loops (0.87 nH against 0.71 nH best).

2. Router: a price or keep-out on hot-loop copper (0.15 to 0.23 nH on Opus's board).
3. Done 2026-12-10 (section "Power planner and placement screens"): PP5V terminals at the PD chip, the 5 V buck
   loops, loss per net at the placement screen. Left: hand vias the planner drops; vias on tap vias; its copper
   over signal pins; the 3V3 sheet in pieces; the VBUS pour round the 5 V capacitors.
4. Quiet parts beside switch nodes (a placement check).
5. Small: `L place <run>` without the path; keep the last grade until the new one is done; `L hot` by part name.
6. A second board pack and the held-out board (PR 11 has a first second board). Cheaper model: done once (Sonnet 5.5,
   seventh run): get the CC protector placement into a check or the placement skill, then run it again alone on
   the machine.

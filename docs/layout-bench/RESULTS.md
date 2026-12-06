# Bench test of the layout skills: tiers 0 and 1 (2026-12-06)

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

## Next

Tier 2 (two whole-board runs from the template, example placements hidden), on the fixed kit, as separate sessions
so cost is measured. Expected $80 to $154 each at the cap.

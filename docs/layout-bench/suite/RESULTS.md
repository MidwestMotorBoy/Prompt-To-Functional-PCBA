# Small-board test set: baseline (2026-12-17)

What this is: five small boards the kit was not tuned on, each graded against budgets written into its own design
(`designs/<board>/budgets.json`, see `tools/layout/docs/budgets.md`), laid out from a clean start by Opus 5.5 three
times each. One round of all five takes 1 to 2 hours of wall time with the five subjects sharing four cores. The same
on Monolith is 3 to 5 hours for one board.

| board | what it tests | parts | size, layers |
|---|---|---|---|
| pdtap | small buck, USB-C sink | about 60 | 58 x 36, 4 layers |
| hbridge | 10 A motor bridge, three hot loops, Kelvin shunt | 80 | 62 x 46, 4 layers |
| sensor | ADS1220 bridge front end, differential analog, small buck | 69 | 54 x 36, 4 layers |
| usbdev | RP2040, USB pair, crystal, QSPI, no hot loop | 53 | 55 x 30, 4 layers |
| hvboost | LT3757 12 V to 171 V, two clearance classes, keep-outs | 64 | 66 x 40, 4 layers |

sensor, usbdev and hvboost are new paper designs. Nobody has reviewed their schematics and none is meant to be built.
hvboost carries a hazardous voltage on paper: it needs a full safety review before anyone treats it as a real design.

## How a round runs

`make_suite.sh <dest> <round>` makes one leak-free checkout per board and a prompt from `prompt.txt` (caps: 12
placement screens, 15 copper rebuilds, 8 routes, 3 hot grades, 3 hours). Each subject is one Opus 5.5 agent that reads
its prompt and works alone. Afterwards the lead regrades each final board with the full repository kit
(`lead_grade.sh`), may run an outside picture reviewer on it, and `collect.py` prints the table.

## Result

15 of 15 runs pass the gate (0 unconnected, 0 DRC, every hard design rule met), by the lead's regrade.

| round | board | gate | unconnected | drc | hard | soft | loop | loss | rise | noise | pct | review | minutes | tokens_k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| r1 | hbridge | pass | 0 | 0 | 0/0 | 7/7 | 0.53 | 0.43 | 0.78 | 0.59 | 97.21 | rework (0 reject, 6 fix) | 87 | 113 |
| r1 | hvboost | pass | 0 | 0 | 11/11 | 9/9 | 0.39 | 0.25 | 0.88 | 0.83 | 91.82 | rework (0 reject, 3 fix) | 74 | 134 |
| r1 | pdtap | pass | 0 | 0 | 0/0 | 4/4 | 0.18 | 0.49 | 0.74 | 0.47 | 99.55 | rework (0 reject, 5 fix) | 22 | 256 |
| r1 | sensor | pass | 0 | 0 | 5/5 | 16/20 | 0.26 | 0.00 | 0.49 | 0.31 | 97.11 | rework (0 reject, 4 fix) | 52 | 356 |
| r1 | usbdev | pass | 0 | 0 | 7/7 | 18/24 | - | 0.35 | 0.68 | - | 95.56 | rework (0 reject, 2 fix) | 46 | 360 |
| r2 | hbridge | pass | 0 | 0 | 0/0 | 7/7 | 0.60 | 0.54 | 0.76 | 0.63 | 95.62 | reject (3 reject, 3 fix) | 122 | 76 |
| r2 | hvboost | pass | 0 | 0 | 11/11 | 9/9 | 0.18 | 0.23 | 0.87 | 0.80 | 95.08 | rework (0 reject, 4 fix) | 73 | 213 |
| r2 | pdtap | pass | 0 | 0 | 0/0 | 4/4 | 0.17 | 0.48 | 0.72 | 0.42 | 99.55 | rework (0 reject, 4 fix) | 42 | 326 |
| r2 | sensor | pass | 0 | 0 | 5/5 | 16/20 | 0.30 | 0.00 | 0.55 | 0.23 | 97.01 | rework (0 reject, 4 fix) | 45 | 376 |
| r2 | usbdev | pass | 0 | 0 | 7/7 | 21/24 | - | 0.15 | 0.64 | - | 97.57 | rework (0 reject, 3 fix) | 56 | 328 |
| r3 | hbridge | pass | 0 | 0 | 0/0 | 7/7 | 0.44 | 0.67 | 0.79 | 0.83 | 92.85 | - | 96 | 130 |
| r3 | hvboost | pass | 0 | 0 | 11/11 | 9/9 | 0.24 | 0.20 | 0.85 | 0.86 | 90.91 | - | 58 | 121 |
| r3 | pdtap | pass | 0 | 0 | 0/0 | 4/4 | 0.24 | 0.41 | 0.70 | 0.83 | 97.62 | - | 64 | 386 |
| r3 | sensor | pass | 0 | 0 | 5/5 | 16/20 | 0.26 | 0.25 | 0.53 | 0.26 | 97.39 | - | 47 | 338 |
| r3 | usbdev | pass | 0 | 0 | 7/7 | 20/24 | - | 0.35 | 0.67 | - | 96.76 | - | 53 | 349 |

loop, loss, rise, noise: worst measured / budget (1.00 or less meets). hard, soft: layout rules met. pct: automatic points as a share of their maximum.

Kit versions: r1 a7c2888, r2 51227b4, r3 6cf407f (no layout-kit change between them; r1's sensor checkout had one
soft rule on C407 written as `decouple` that later became `near`). Round 3 had no outside review.

Spread of the automatic share over three runs: pdtap 97.6 to 99.6, hbridge 92.9 to 97.2, sensor 97.0 to 97.4, usbdev
95.6 to 97.6, hvboost 90.9 to 95.1. Minutes per run: pdtap 22 to 64, usbdev 46 to 56, sensor 45 to 52, hvboost 58 to
74, hbridge 87 to 122.

## What the baseline says

1. Opus 5.5 with today's kit closes every one of these boards from a clean start, including boards with rules the
   kit has no tools for (differential pairs, two clearance classes, keep-outs). It does so by hand copper: the
   subjects drew the nets the kit could not handle in `copper.txt`.
2. The budget grade cannot rank these boards. Every run sits between 91 and 99.6 % and every margin is under 0.9.
   As a pass/fail screen it works; as a measure of improvement it has almost no room. The useful signals for the
   next kit change are: the hard and soft rule counts, the minutes, the number of nets drawn by hand, and the outside
   reviewer.
3. The outside reviewer sees what the numbers miss. All ten reviewed boards came back "rework" or worse, with 2 to 6
   fix findings each, and r2 hbridge was rejected (four bridge FETs in one column, VM carried 27 mm through inner
   layers, shunt 12 to 15 mm from half-bridge A's capacitor) although its worst loop sits at 0.60 of budget and it
   scores 95.6 %. The subjects' own reviews let every one of these boards through. Self-review is not a gate.
4. The soft rules that fail are the same in every round: sensor's four pair-gap rules (16/20 three times) and three
   or more of usbdev's decoupling distances (18, 21, 20 of 24). These are either unreachable as written or need a
   pair-routing step the kit lacks.
5. The Noise line is partly blind: on usbdev no budgeted victim is measured in any round and Noise scores full marks
   by default; on sensor 7 of 9 victims come back unmeasured. See gap 4.

## Round r4: Opus 5.6 (2026-12-22)

One round on the kit (6cf407f), prompt and caps of r3, with claude-opus-5-6 agents, all five boards at once. The Monolith
regrades ran on the same machine at the time. Graded by the lead with main at 6649808. No outside reviewer ran.

| round | board | gate | unconnected | drc | hard | soft | loop | loss | rise | noise | pct | review | minutes | tokens_k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| r4 | hbridge | pass | 0 | 0 | 0/0 | 7/7 | 0.47 | 0.47 | 0.77 | 0.39 | 99.72 | - | 77 | 306 |
| r4 | hvboost | pass | 0 | 0 | 11/11 | 9/9 | 0.19 | 0.10 | 0.92 | 0.74 | 94.24 | - | 52 | 297 |
| r4 | pdtap | pass | 0 | 0 | 0/0 | 4/4 | 0.18 | 0.49 | 0.73 | 0.56 | 98.82 | - | 47 | 247 |
| r4 | sensor | pass | 0 | 0 | 5/5 | 20/20 | 0.37 | 0.25 | 0.56 | 0.18 | 99.29 | - | 39 | 272 |
| r4 | usbdev | pass | 0 | 0 | 7/7 | 24/24 | - | 0.30 | 0.69 | - | 99.28 | - | 41 | 297 |

- 5 of 5 pass, and for the first time every soft rule is met: sensor 20/20 (16/20 in all three 5.5 rounds) and
  usbdev 24/24 (18, 21, 20). So those rules are reachable as written; the agents drew the pairs by hand.
- Points sit inside or just above the 5.5 range; this set still cannot rank by points. One round only.
- hbridge has the arrangement the outside reviewer rejected in r2: four bridge FETs in one column and VM carried 27 mm
  from Q101 to Q201 (lead's own look at the placement, and the agent's report). A high score does not clear it.
- Noise is still partly blind: no budgeted victim is measured on usbdev, 7 of 9 are unmeasured on sensor.
- New kit faults: hand zones delete hand tracks written above them, with no warning (pdtap, hvboost); `hcheck` misses
  overlapping hand pours; the coupling grade steps the gate nets by the full HV swing on hvboost; `L hot` took over
  8 min per bridge loop on hbridge (`HOT_AVG=0` helps).

Boards, GAPS.md and notes per board: `/mnt/project-files/testset/suite/r4-opus56/`.

## Kit gaps, ranked by how many boards hit them

From the subjects' GAPS.md files (15 files, kept beside the boards) and the lead's own runs.

1. **Planner skips every net under 1 A** (`ROUTER_A = 1.0`), then warns POWEROPEN and reports the buck loop open.
   Hit on pdtap, hbridge, sensor, usbdev, hvboost, every round. A small board's whole power tree is unplanned; the
   buck switch node of a small regulator is never a planner terminal. Subjects draw it by hand.
2. **Router and planner know one clearance.** All high-voltage copper on hvboost and anything near it is hand work;
   the power pass laid 3V3 0.19 mm from a mid-voltage node. `rules` and DRC catch it, nothing prevents it.
3. **No differential-pair routing.** USB pair laid by hand every round; sensor's pair rules fail every round.
4. **Coupling solve covers only a box round the aggressors.** Budget victims outside it are unmeasured and score as
   full marks. Gate and driver nets are counted at the switch node's swing (172 V on hvboost for a 10 V gate). The
   report gives one number per victim, not which segment or via couples; one subject spent three full cycles finding
   a 54 mV pickup.
5. **Self-review passes the picture gate.** The harness, not the agent, has to run the reviewer and feed findings back.
6. **Kelvin taps.** Router taps wandered or shut the sense nets in (hbridge); where the sense point is a connector
   pin nothing checks that drive and sense leave it separately (sensor).
7. **Keep and redo.** `route --keep` cannot drop named nets and re-lays a kept bad link; any hand-copper change costs
   place + route + clean again; `clean` redraws hand tracks; a hand via left on one layer is not flagged.
8. **Hot solve cost and failure.** 8 to 15 minutes on hbridge on a shared machine, killed for memory without a clear
   failure line (coup.py too). Tier-1 loop limits mean nothing on small boards.
9. **Planner treats no-net pads as free space** (pdtap: SW track across the EN pin, a DRC short).
10. **Rule checker edges.** Pair rule counts stub vias and measures to the farthest pads; a track ending in the
    notch of an interlocking jumper pad reads as not connected; `apply.py --strip` drops keep-outs that are not on
    every copper layer.
11. **Loss model picks odd sources and sinks** on usbdev (an LED as the 5 V source).
12. Small things: `route` and `place` reject `--jobs`; `look --prev` needs `=`; `hcheck` compares against the last
    placed board including old hand tracks; `grade --tag` still writes to the same folder; `pinmap` and `pads`
    disagree on SOT-23 sides; `beside` stacks parts on neighbouring fine-pitch pins; `route_env.sh applied` prints an
    empty value.

## Limits of this baseline

- Model only. Nothing here is measured on a built board.
- Cost is not metered: the agent tool reports a token figure that is not a run total. The `tokens_k` column is that
  figure and should not be read as cost. Wall minutes are real but inflated by five subjects sharing four cores.
- Three runs per board gives a range, not a distribution.
- Budgets for the three new boards are my own first numbers, set so a sensible layout meets them. They are loose.
- The reviewer is one Opus 5.5 pass per board; its verdicts were not checked by a person.

## Suggested next use

Fix gaps 1, 2 and 5 (they cost the most hand work and hide the most), rerun one round, and compare hand-drawn nets,
minutes and reviewer findings rather than points. Tighten the budgets or add a reviewer-findings line to the score so
the grade has room to move.

Boards, placement and copper files, GAPS.md and PROGRESS.md of every run: project files `testset/suite/<round>/<board>/`.

# Picture review: a reviewer that looks at the board (2026-12-09)

The owner has rejected boards on sight that every score passed: the seed 9 power copper (Port 2's PD chip 69 mm
from its connector), pours with fingers and arms, stair-step tracks. This step puts purpose-drawn pictures of a
board in front of a reviewer that did not lay it out, with a rubric, and turns what it finds into a gate line and
a to-do list for the layout agent. Tool `tools/layout/grade/look.py` (`layout.sh look`); rubric
`skills/layout-verify-and-grade/references/picture-review.md`.

## What was built

- `layout.sh look <run> [--place]`: `parts.png` (parts by schematic block, every power-path link drawn part to
  part with its length; a supply bus dashed), `copper_<layer>.png` (pours per net with outline), `tracks*.png`
  (signal tracks by layer, halves zoomed), and `packet.md` (ten questions, 18 finding kinds, severity rules,
  findings format). 5 to 10 s, no KiCad. `--place` works from `placement.json` right after `layout.sh moves`.
- `layout.sh look <run> --check`: validates `findings.json`, measures what a machine can (pad gap for a stranded
  part, off-45 pieces, widths, short pieces, a pour at the place), cuts a marked crop per finding, writes
  `look.json` and `todo.md` with the kit action for each kind.
- `layout.sh grade`: reads `look_<board>/look.json`; gate line `picture_review` fails on an open reject, is "not
  run" for a review of another version of the board file; `--need-look` requires a review.
- Skills: a placement review after `moves` (stage 1b) and a board review before the final grade (stage 6) in
  `layout-flow`; how to run it and what to do with each finding in `layout-verify-and-grade` and
  `layout-placement`.

## Test: eight past boards, reviewed blind

Each board was copied under a coded name (`b1` to `b8`), pictures drawn, and a fresh agent given only that folder:
no scores, no history, no board file. Reviewers: Opus 5.5 on all eight, a second Opus 5.5 and a Sonnet 5.5 on
three. Two rounds: the first packet, then the packet as it is now. Files: `/mnt/project-files/layout-bench/
picture-review/` (`key.txt`, per review the pictures, `findings.json`, `look.json`, `todo.md`, crops; first-round
findings in `round1/`).

| Board | What the owner or the grading said | Scores said | Round 1 | Round 2 (current packet) |
|---|---|---|---|---|
| b1: early placer, seed 3 (same placer as the rejected seed 9) | power paths sprawl; rejected on sight | loops and DC passed | reject x3 | **reject x3**: VBUS J501 to U501 36 mm through Port 1, PP5V inductors 49 and 23 mm out; also "not routed" (true: a copper-plan board) |
| b2: team E, cleaned | both 5 V bucks away from their connectors (placement 10 of 15) | best total of the six teams (76.9) | reject | **reject**: L502 43 mm and L402 28 mm from their PD chips |
| b3: team D, before cleanup | one port's buck in the middle (11 of 15); staircases, mixed widths | 59.5 | reject | **reject**: L402 23 mm out against 10 mm on the other port; then pours, wandering tracks, width steps |
| b4: team B, cleaned | best placement of the six (14 of 15) | 75.7 | reject (pack bus drawn as a path) | **rework**: L402 16 mm against 8 mm; a 35 mm bottom-side pack track; U-shaped PPHV pours |
| b5: fifth run, Fable | pours "very odd", tracks need work | 68.9 of 75, Clean 9.0 | reject x3 | **rework x3**: In4 pack pour with long arms; 3V3 sheet on In3 cut by tracks; U506/Q509 45 mm from their port |
| b6: fifth run, Opus | same | 64.7 of 75 | reject | **rework**: R524 to Q501 11 mm against 4 mm on Port 1; ports not laid out alike; In4 pack pour arms |
| b7: b5 after the hand-made-look pass | not yet seen by the owner | 69.1 | rework, reject, reject | **rework x3**: VBUS pours go round the 5 V capacitors (25 mm of copper for a 10 mm link); In4 pack pour arms; In3 3V3 sheet in pieces |
| b8: b6 after the pass | not yet seen | 66.9 | reject | **rework**: as b6, plus a wide top-layer track looping near U406 |

Round 2: scattered boards rejected in 5 of 5 reviews, sound placements never rejected in 9 of 9, Sonnet 5.5
agreeing with Opus 5.5 on all three boards it saw. Round 1 rejected 13 of 14. What changed between the rounds:

1. **Severity rules tied to the owner's priorities.** Reject is for placement that makes a power path sprawl
   (a link over about 20 mm or three times its twin's, a switch chip away from its connector, a path through
   another block). Odd pours and untidy tracks are `fix`. Round 1 reviewers rejected for pour shapes.
2. **The pack bus drawn as a bus.** `parts.png` first joined every power net's parts by the shortest tree, so the
   pack net, which lives on a sheet, showed a 23 mm "path" across Port 1 and every reviewer rejected it. Nets
   with four or more series parts are now dashed and unlabelled.
3. **Fill seams.** KiCad joins a hole to a pour's outline by a slit; drawn as edges, the slits looked like a
   ground plane cut into strips (Sonnet reported 25 cuts). Only edges that occur once are drawn now.
4. **A cap of 8 findings.** Round 1 reviews ran to 20.

The check's measurements agreed with every stranded-part finding (pad gaps 19 to 41 mm on the rejects). No finding
in round 2 pointed off the board or at a part that does not exist; three reviews wrote PP5V as PPSV.

## What the reviewers see on today's boards that the scores do not

Read across the eight reviews of b5 to b8 (the current kit's boards), the same things come up:

- **The pack pour on In4 has long thin arms** (to about (120, 65), (99, 76) and (81, 121)) that cut the In4 ground
  sheet into regions. 8 of 8 reviews. This is the planner's second pack copy (`BUS4 --mode=strip+copy`); the
  hand-made-look pass straightened its edges but kept the shape.
- **The 3V3 sheet on In3 is in five or six pieces**, slotted by signal tracks. All 6 reviews of Fable's board; on Opus's board the reviewers named the In2 pack sheet cut by a long track instead.
- **VBUS copper runs round the 5 V capacitors** on top and bottom: about 25 mm of copper for a 10 mm link. All 3 reviews of b7, 1 of 3 of b5.
- **U506 and Q509 sit 35 to 55 mm from Port 2** while their twins sit beside J401 (Fable's board). 4 of 6; the reviewer of b8 named the same pair on Opus's board.
- **R524 to Q501 is 11 mm on Port 2 against 4 mm on Port 1** (Opus's board), with a bottom-side jumper Port 1
  does not need. 2 of 2.
- A wide top-layer track that loops round each VBUS pour; a stair run above C542; pad entries at about 70
  degrees on the bottom connectors.

None of these moves a score line today. The first three are planner work; the next two are placement the
`look --place` review would have caught in seconds.

## Limits

- One board design. The severity numbers (20 mm, three times the twin) are fitted to it.
- Reviewers fill all 8 slots on every board; no board here was clean enough to test `accept`.
- The loop is not closed yet: no layout agent has fixed a board from `todo.md` and been reviewed again, and no
  bench run has used stages 1b and 6. The seed 9 board itself is not stored; b1 is its sibling from the same placer.
- A review costs about 70 to 80 thousand tokens and one to two minutes per reviewer.

## Next

1. A bench run with the review in the flow, to see whether findings get fixed and what a fix costs in loss and loops.
2. Planner: the In4 pack copy as a plain shape; 3V3 sheet kept whole; VBUS pour direct.
3. Rules from findings: a twin-ratio check on power-path links (R524/Q501, U506/Q509) in the placement check.

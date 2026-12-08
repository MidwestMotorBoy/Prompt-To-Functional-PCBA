# Bench test of the layout skills (plan, 2026-12-06)

## Question

Can a cheaper model, working alone with `skills/layout-*` and `tools/layout/`, produce a Monolith layout that passes
the gate and scores with the best boards the layout teams made, at no more than twice the cost of the reference run?

Reference points (graded after cleanup, `docs/layout-cleanup/REPORT.md`): B 78.7, E 77.9, A 76.4, F 73.7, D 63.1.
The reference run for cost is team E's: about $77 at list prices. Cost cap per bench run: **$154** (2x). A run that
reaches the cap is cut off and graded as it stands.

## Subject and setup

- Model under test: the benchmark model (Opus 5.5), one agent, no sub-agents, default effort.
- It gets a clean checkout of the repo and this prompt, nothing else: "Read `skills/layout-flow/SKILL.md` and follow
  it. Task: <tier task>. Cost limit: $154. Hand over what the flow skill lists."
- It does not get the layout teams' branches, reports or notes, project memory, or any help from the lead while it
  runs. Questions it asks are logged as skill gaps and answered only with "use your judgement".
- Machine: a cloud container (4 cores, docker with `kicad/kicad:10.0`). One bench run at a time per container, so
  the timings in the skills hold.
- The lead does not edit skills or tools during a tier. Fixes go in between tiers and are listed in the results.

## Tiers (each one is a go / no-go for the next)

| Tier | Task given to the agent | Hidden from it | What it tests | Runs | Expected cost |
|---|---|---|---|---|---|
| 0. Follow | Rebuild the worked example and grade it | nothing | the instructions can be followed as written; the numbers in the skills are right | 1 | under $10 |
| 1. Route | Take the given placement (`examples/team-b/moves.txt`, no hand copper exists for it) to a routed, cleaned, graded board | `examples/team-e/copper.txt` and `routes.txt` stay visible as format examples | power copper overrides, Kelvin taps, routing, closing, cleanup, grading | 2 | $40 to $100 each |
| 2. Whole board | Start from the template placement; place, route, clean, grade | both `examples/*/moves.txt` and `examples/team-b/copper.txt`, `routes.txt` are removed from the checkout (formats stay in the skills) | the whole flow, placement judgement included | 2 | $80 to $154 each |
| 3. Held-out board | The same on a board the skills were not written on | | portability | later | |

Tier 3 needs a second board pack and the kit's Monolith-only parts made data-driven (listed in
`tools/layout/README.md`), and Logan's choice of the held-out board. It is not part of this round.

Two runs at tiers 1 and 2 because two routes of one board already differ by a few connections; one run cannot
tell a skill gap from chance.

## What is measured

Every board, finished or cut off, goes through the same grading by the lead, not the agent's own numbers:
`tools/layout/layout.sh grade <board> --hot` with the default solver settings. The stored A to F boards are regraded
once with the same settings first, so the comparison uses one solver version (the stored Noise points came from
the older coupling raster).

| Measure | Source |
|---|---|
| Gate: pass, FAIL or incomplete, with the failing checks | `gate.json` |
| Rubric lines that are computed: Completion, Ringing, Losses, Noise, Cleanliness, Manufacturability | `score.json` |
| Placement (15) | a separate grader agent that sees only `place.png`, `proxies.txt`, the checklist in `skills/layout-verify-and-grade/references/placement-checklist.md` and the six stored renders with their points as anchors; it does not know which board is the bench board |
| Cost (5) and the cap | tokens from the run's record at list prices |
| Reusability (5) | does `layout.sh place` + `route` + `clean` on the agent's four text files rebuild its board (lead reruns it) |
| Hand work | lines in `copper.txt` and `routes.txt`, and whether any fix was made outside the text files |
| Skill gaps | every place the agent stalled, guessed, asked, or broke a rule of the skills, from its transcript |
| Wall time | start to hand-over |

Logan's review comes after the numbers: the renders of each bench board beside B and E.

## Pass bars

| Tier | Pass |
|---|---|
| 0 | 0 unconnected, 0 DRC errors, loss 1.14 to 1.16 W, gate pass, no help needed |
| 1 | gate pass in both runs; Ringing and Losses lines within 2 points of board B's; cost under the cap |
| 2 | gate pass in both runs; total at or above 73.7 (board F, the lowest all-strong-model board that kept loss in hand) in both, and at or above 76 in one; cost under the cap |

A tier that fails is not rerun as is. The gaps go into the skills or the kit, the change is listed, and the tier is
run again once. If tier 2 passes on totals but Logan rejects the placement by eye, that counts as a fail of the
placement skill and goes back the same way.

## What is done with the result

- `docs/layout-bench/RESULTS.md`: per run the table above, the renders, the skill gaps, and the changes made to
  skills and kit between tiers.
- Skill gaps that repeat across runs become rules or checks in the kit (a check beats a paragraph).
- If tier 2 passes: tier 3 planning (board pack format, held-out board).

## Cost of the bench

Tier 0 one run, tiers 1 and 2 two runs each: about $250 to $520 for the agents at the caps, plus grading
(5 boards, 25 to 45 min each of cloud compute, and the one-off regrade of A to F).

## Clean-start placement test (added 2026-12-07 after Logan's review of tier 2)

Tier 2 started from the earlier complete hand placement, the skills printed earlier block coordinates and team E's
hand copper was visible, so it tested adjusting a finished placement (correction in `RESULTS.md`). Logan's rule for a
placement test: only what is mechanically bound is fixed. This test follows it.

- **Start board**: board pack `monolith-clean`. On the board: USB-C connectors, wire and cell pads, mounting holes,
  test points, thermistors, the radio module, the two stage inductors and the back-side capacitors (the enclosure
  cup expects those where they are). The other 245 parts are parked beside the outline at 0 degrees.
- **Checkout**: `make_checkout.sh` builds it from the commit under test: the four skills, `tools/layout` and only the
  files the kit calls. No hand board, no worked examples, no team files, no older placers, tools or skills.
  `leakscan.py` then looks through every text file for the spot of any movable part on the hand board, team B's,
  team E's and both tier 2 boards; the run starts only on 0 hits.
- **Subjects**: one Opus 5.5 agent and one Fable 5.2 agent, same prompt, same commit, each in its own folder, no
  sub-agents, no web, no memory. Cost cap $300 per run (Logan). Limits in the prompt: the flow skill's run caps,
  10 hours, 700 tool calls.
- **Prompt**: "Read `skills/layout-flow/SKILL.md` and follow it. Task: lay out the Monolith board from the clean
  start board (the default board pack of this checkout): place every part, plan the power copper, route, clean and
  grade. Hand over what the flow skill lists." Plus the folder rule, the limits and the progress-notes rule.
- **Measured** as in tier 2 (lead regrades with `--hot`, rebuild from the text files, blind placement grader with
  the six anchors). Added: how far apart the two placements are part by part, and how far each is from the hand
  board, team B and team E (median and share of parts within 1 mm), so a copy would show.
- **Pass**: gate pass; total at or above board F's on the same lines. A board that places everything legally but
  does not reach the gate is reported with where it stopped; that is a result about the skills, not a rerun.

## Clean-start rerun under the top-side-only rule (2026-12-07)

Logan's rule after the first clean-start test: every part the mechanics do not fix goes on the top side. Both
first-run boards had about 50 movable parts on the bottom.

- **Changed since the first clean-start test** (all in one commit range, listed in RESULTS.md): `BOTTOM` is a hard
  failure in the placement check, `place` plans no copper for it, and the grade gate has a `top_side_only` line;
  `L joins` (dry run of `routes.txt` that names the nets a tap or join shuts in); `HOLE` check; twin globs skip
  fixed parts; a missed `unvia` is reported; `routes.txt` takes `shift`. Skills: the rule, the area budget for one
  side, separate caps (12 placement screens, 15 copper rebuilds, 8 routes, 3 hot grades), turn direction.
- **Subjects, prompt, checkout, measures**: as in the first clean-start test (one Opus 5.5 agent, one Fable 5.2
  agent, same prompt, same commit, own folders, $300 each, 10 hours, 700 tool calls). The checkout has no switch
  that allows bottom-side parts. Leak scan now also covers the two first-run placements.
- **Pass**: the gate with the new line; total at or above board F's on the same lines.
- This is a second run of each model with changed skills, so it also shows whether the fixes move the cheaper
  model from "7 connections short" to the gate. It cannot separate the effect of the rule from the effect of the
  fixes.

## Third clean-start run: routing loss and via-site fixes (2026-12-08)

The rerun's two largest gaps were routing loss (0.26 to 0.36 W over the plan) and via-site faults the placement
check did not see. Logan approved fixing both and running the two models again to see whether the gap between
them closes.

- **Changed since the rerun** (one commit range, listed in RESULTS.md): `L sites` (via-site and shut-in check with
  the router's own rules, run by `L place` and `L joins`); the improve step at the end of `L route` (tracks that cut
  across the planned current are laid again, prices from `cu.jmap.npz`); `L route --keep`; joins KiCad reports open
  are re-laid in the next pass; `copper.txt` and `routes.txt` take net names with spaces; six helper commands from
  Fable's rerun (`pads`, `win`, `free`, `hcheck`, `pieces`, `prox`); skills updated for all of it.
- **Kit proof before the run** (lead, on the rerun's two boards rebuilt from their text files): routed loss
  0.937 to 0.844-0.859 W (Fable's) and 1.532 to 1.462 W (Opus's), 0 unconnected and 0 DRC errors on both;
  `L sites` gives three `SHUTIN` lines (CELL1 to CELL3) on Opus's placement with its edge fix taken back and none
  on either passing placement.
- **Subjects, prompt, checkout, limits, measures**: as in the rerun (one Opus 5.5 agent, one Fable 5.2 agent, same
  prompt, same commit, own folders, top side only, $300 each, 10 hours, 700 tool calls, the flow skill's run caps).
  Leak scan now also covers the rerun's two placements.
- **Question**: does the gap between the two models close (rerun: 66.2 against 54.6 of 75; 0.934 against 1.529 W;
  5.51 against 6.64 nH)? One run each, with changed skills and kit: a result, not a rate, and it cannot separate
  the model from run-to-run spread.

## Fourth clean-start run: a repeat with the changed kit (2026-12-08)

After the third run the lead fixed the improve step, added the quiet step, the `LOSS` line, the trial route in
`L joins` and made board writing repeat (RESULTS.md, "After the third run"). Logan merged that and asked to keep
going.

- **Subjects, prompt, checkout, limits, measures**: as in the third run, on the merged commit. Leak scan also covers
  the third run's two placements.
- **Question**: do agents get the loss and noise gains the lead measured on finished boards, and what is the pass
  rate over four runs of each model?

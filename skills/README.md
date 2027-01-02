# Project skills: prompt to a board that can be ordered

Plain-markdown skills for the whole way, in the order of the table: requirements, circuit, review, layout, fab files,
bring-up. The layout skills use the kit in `tools/layout/`; they were learned on Monolith (289 parts, 6 layers) and
checked on smaller boards; Monolith's own facts are worked examples in `layout-placement/references/monolith.md`. The
circuit, review, pair and fab skills come from seven prototype designs and their reviews (2026-12-27). None of those
boards has been built yet. All are written for a cheaper
model working alone, and for any agent framework: each `SKILL.md` has a `name` and `description` header and exact
commands. New board: start at the top. Layout only: start with `layout-flow`.

| Skill | Covers |
|---|---|
| `requirements-dialogue` | the first stage, before any layout: prompt to a signed `requirements.yaml` by one multiple-choice question at a time, budgets checked in code (`tools/requirements`) |
| `circuit-as-code` | parts, `top.py`, limits and budgets files, the circuit gates in order, block recipes with numbers, the first start board |
| `schematic-drawing` | the drawing people see: pages placed by hand, wires in place of names, checks that stop an unreadable page (`tools/schematic`), looking at every page. **Before any schematic is delivered** |
| `circuit-sim` | simulation of the circuit's power and control parts with `tools/sim`, tolerances, reading a failure |
| `design-review` | fresh reviewers, a sceptic, questions list and `tools/review/usecheck.py`: the circuit before layout, the routed board before the fab package |
| `layout-flow` | reading a board you have not seen, the stages, the gate after each, budget by board size, hand-over |
| `layout-placement` | placing every part from a clean start board (only the mechanically fixed parts on it) as a moves file; placement check, render, screen; adjusting an existing placement |
| `layout-placement-team` | for the coordinating agent of a board worth more than an hour of placement: independent placers, blind pairwise judging, a merge by a lead engineer |
| `layout-power-and-routing` | power copper plan and hand overrides, Kelvin taps, routing, closing, cleanup |
| `high-speed-pairs` | USB 2.0, USB 3 and HDMI pairs: pin order, stack, rules, who draws them, checks |
| `layout-verify-and-grade` | the gate, the 100-point rubric, the picture review by a reviewer that did not lay the board out, solver caveats |
| `planar-magnetics` | inductors and transformers wound in the board's copper around a bought ferrite core: core, turns, gap, winding from a JSON spec, inductance, loss and heat (`tools/planar`), shorted-turn proof on the finished board |
| `fab-package` | gerbers, BOM, CPL, order notes, the DFM and sourcing gates, what the owner checks by hand |
| `bringup-stage` | after the schematic gate: the bring-up plan from `tools/bringup` (safe supply limits, power states, staged checks, hazards), board hints, and recording bench readings against the predictions |

To use them as Claude skills, copy or link the folders into `.claude/skills/`. The older Battery-Bank skills in
`.claude/skills/pcb-*` stay as background reading; where they differ, these win for the layout stage.

Proven so far (2026-12-07): the kit rebuilds the reference routed boards from their text files (0 unconnected,
0 DRC errors) and regrades stored boards to the stored points; from a clean start board the same placement rebuilds
pad for pad. A cheaper model following these skills took a finished hand placement to a board that passes every
hard limit five times out of five. From a clean start one model of two reached a
board that passes the earlier gate; both used the bottom side, which the owner has since ruled out (top side only,
a hard failure in the check and the grade). In the rerun under that rule both models reached a board that
passes every hard limit with all parts on top, one run each; the cheaper model's board is the weaker one on
ringing and loss. (The bench record these figures come from, `docs/layout-bench/RESULTS.md`, is in the full
repository only; a bench checkout does not carry it and the skills do not need it.)

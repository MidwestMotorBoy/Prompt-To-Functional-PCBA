# Layout skills

Plain-markdown skills for laying out a power board with the kit in `tools/layout/`. They are written for a cheaper
model working alone, and for any agent framework: each `SKILL.md` has a `name` and `description` header and exact
commands. Start with `layout-flow`.

| Skill | Covers |
|---|---|
| `layout-flow` | the stages, the gate after each, budget, hand-over |
| `layout-placement` | re-placing parts as a moves file; placement check, render, screen |
| `layout-power-and-routing` | power copper plan and hand overrides, Kelvin taps, routing, closing, cleanup |
| `layout-verify-and-grade` | the gate, the 100-point rubric, renders, solver caveats |

To use them as Claude skills, copy or link the four folders into `.claude/skills/`. The older Battery-Bank skills in
`.claude/skills/pcb-*` stay as background reading; where they differ, these win for the layout stage.

Proven so far (2026-12-06): the kit rebuilds the reference routed board from its three text files (0 unconnected,
0 DRC errors, 1.144 W) and regrades stored boards to the stored points. The bench test of a cheaper model following
these skills is planned in `docs/layout-bench/PLAN.md`.

# testset-grading: progress (agent worktree /home/wt/grading, branch testset-grading)

Task: grade against the design's own budgets (`designs/<board>/budgets.json`, spec
`/mnt/project-files/testset/BUDGETS-SPEC.md`), operating modes in the DC loss model, grade-time layout rules
(`tools/layout/grade/rules_check.py`), budgets for hbridge and pdtap, proof by regrading three stored boards.
Scratch: `/home/scratch-grading/` (boards copied from /mnt/project-files, `base-kit/` = the kit at 4c2b2ee for the
"before" grades, `<board>/before/`, `<board>/after/`). Outputs: `/mnt/project-files/testset/grading/`.

## Done (committed)
- BOARD_BUDGETS (env.sh, boardpack.budgets); score.py budget points, margins, Rules /10, gate line design_rules;
  boards with no hot loop (score.py, grade.sh, hot.sh, roles.py return net fallback).
- dc_score.py modes (dc.modes.json), metrics.py loss_modes.
- grade/rules_check.py, grade/rules.sh (`layout.sh rules`), grade/tests/ (11 tests pass).
- designs/hbridge/budgets.json, designs/pdtap/budgets.json. Monolith: no designs/ folder, stays on rubric.json.
- Docs: tools/layout/docs/budgets.md, grade.md, board-pack.md, skills/layout-verify-and-grade/SKILL.md, layout.sh usage.
- "before" grades done (kit at 4c2b2ee): /home/scratch-grading/<board>/before/. Note: Monolith at HEAD is 70.82,
  4.91 nH, 0.822 W (the 71.04 / 5.32 nH figure is from before the loop-solver fix merged in a67eee2).
- No-hot-loops check: /home/scratch-grading/noloops (PD Tap pack with hot_loops emptied): init, moves, place, hot,
  rules, grade --hot --no-coup all run.

- "after" grades done: /home/scratch-grading/<board>/after/. Monolith before = after (70.82, 4.91 nH, 0.822 W;
  differences only in the coupling solve at the 10th digit, which is not bit-repeatable). H-bridge 58.81/75 ->
  76.53/85 (loss 0.452 -> 0.280 W with modes, Losses 0 -> 15). PD Tap 73.63/75 -> 79.14/85 (Noise 8.99 -> 5.0: FB
  14.3 mV over its 12 mV limit).
- Results and grade files: /mnt/project-files/testset/grading/ (RESULTS.md, <board>/before, <board>/after,
  noloops/, whatif/).

## Running
- nothing.

## Not done / open
- `layout.sh place` / `score` on the H-bridge with modes was not run end to end (dc_score.py with modes, loss map
  and current map was run by hand on the stored board; the grade ran it in full).
- No run of a layout agent has used `layout.sh rules` yet.

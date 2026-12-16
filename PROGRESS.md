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

## Running
- "after" grades with the worktree kit: `/home/scratch-grading/run_after.sh` (status `after.status`; pdtap, hbridge,
  monolith in turn, `<board>/after/`). If the container restarted: `BOARDS="<the ones missing>" run_after.sh`.

## Next
1. Compare before / after (Monolith score.json must be identical), write
   `/mnt/project-files/testset/grading/RESULTS.md`, copy before/after grade folders there (small files only).
2. Final report.

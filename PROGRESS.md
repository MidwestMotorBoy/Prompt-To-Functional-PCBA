# testset-grading: progress (agent worktree /home/wt/grading, branch testset-grading)

Task: grade against the design's own budgets (`designs/<board>/budgets.json`, spec
`/mnt/project-files/testset/BUDGETS-SPEC.md`), operating modes in the DC loss model, grade-time layout rules
(`tools/layout/grade/rules_check.py`), budgets for hbridge and pdtap, proof by regrading three stored boards.
Scratch: `/home/scratch-grading/` (boards copied from /mnt/project-files, `base-kit/` = the kit at 4c2b2ee for the
"before" grades, `<board>/before/`, `<board>/after/`). Outputs: `/mnt/project-files/testset/grading/`.

## Done
- (nothing committed yet)

## Running
- "before" grades of pdtap, hbridge, monolith with the kit at 4c2b2ee: `/home/scratch-grading/run_before.sh`
  (status in `/home/scratch-grading/before.status`).

## Next
1. BOARD_BUDGETS in env.sh / boardpack.py; score.py budget points + margins; no-hot-loops boards.
2. dc_score.py modes.
3. rules_check.py, rules.sh, tests.
4. budgets.json for designs/hbridge and designs/pdtap (Monolith has no designs/ folder: stays on its rubric.json).
5. "after" grades, RESULTS.md, docs (budgets.md, grade.md, board-pack.md, SKILL.md).

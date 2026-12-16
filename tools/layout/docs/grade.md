# tools/layout/grade: grading

One command grades a routed board with its own copper: gate (hard limits), every measured number, rubric points,
renders and placement proxies. Skill: `skills/layout-verify-and-grade/SKILL.md`.

## Commands

| Command | What it does | Output | Time (4 cores, shared) |
|---|---|---|---|
| `layout.sh grade <run> [board] [opts]` | grades `$RUNS/<run>/<board>.kicad_pcb` (default latest of clean, rt, cu) | `$RUNS/<run>/grade_<board>/` | as below |
| `grade/grade.sh <board.kicad_pcb> [outdir] [opts]` | same for any board file (outdir default `<board dir>/grade_<name>`) | `<outdir>/` | |
| `--no-coup` | DRC saved fills + refilled, cu_dump, DC loss, thermal, renders, clean/stairs/tidy, expo, proxies | | 63 s idle, 93 s loaded |
| (default) | + coupling field solve, one per switch group (Monolith 7) | | 476 s (coupling 417 s; 600 s under load) |
| `--hot` | + 7 hot loops (`hot_score.py`) and the tier-1 gate (`power_gate.py`) | | E 1603 s, B 1376 s (loops 929 / 689 s), both at once on a loaded box |

| `layout.sh look <run> [board] [--place] [--prev=look.json]` | picture review packet: `parts.png` (blocks, power-path links with mm), `copper_<layer>.png`, `tracks*.png`, `packet.md` (questions, kinds, severity, findings format) | `$RUNS/<run>/look_<board>/` or `look_place/` | 5 to 10 s, no KiCad |
| `layout.sh look <run> [board] [--place] --check` | tests the reviewer's `findings.json` against the board; exit 1 while a reject is open, 2 when the file is unusable | `look.json`, `todo.md`, `f_<id>.png` crops | 2 s |

The grade reads `<board dir>/look_<name>/look.json` when it is there (`--look FILE` names another): gate line
`picture_review`, failed by an open reject, "not run" when the review is of another version of the board file
(sha1) or of the placement only. `--need-look` adds the line as "not run" when there is no review. Rubric and the
blind test on eight past boards: `skills/layout-verify-and-grade/references/picture-review.md`.

Options: `--tag NAME`, `--jobs N` (hot loops in parallel, at most 2 on a shared box), `--placement-points P`,
`--cost-usd USD` (against `--ref-usd`, default 77), `--reuse-points R`, `--allow-open NET:REF+REF,...`
(default `3V3:L201`).

Outputs in the outdir: `gate.json` (pass / FAIL / incomplete, each check with its reason), `metrics.json` (every
number, the single-board form of `tools/grade/collect.py`), `score.json` + `score.md` (points per line, facts,
`auto_total`, `missing`), `timing.json`, `place.png`, `tracks.png`, `cu_<layer>.png`, `proxies.txt` /
`proxies.json`, and the raw files (`drc.json`, `drc_refill.json`, `dc.json`, `thermal.json`, `hot.json`,
`hot_gate.json`, `hot_gate.log`, `clean_/tidy_/expo_/coup_/coup_sum_<tag>.json`, logs; with a budgets file `dc.modes.json`, `rules.txt`,
`rules.json`). The outdir's old results are deleted first.

## Budgets and rules (`docs/budgets.md`)

When the design has a `budgets.json` (board pack `BOARD_BUDGETS`, default beside the design's `out/` folder) the
grade scores against the design's own limits: Ringing against each loop's limit (its `nH_max`, else the tier-1
limit of the hot-loop gate), Losses against `loss.copper_w_max` and `rise_k_max`, Noise against a pickup limit per
victim. `score.json` then has `scales.source: "budgets"` and `margins` (measured / budget for every loop, the
loss, the rise, every victim and every rule), and `score.md` lists them under the table. `modes` in the file make
the DC loss a sum over operating modes (`dc.modes.json`). `rules` are checked by `grade/rules_check.py` on the
board file (`rules.txt`, one line per rule; `rules.json`): hard rules are the gate line `design_rules`, soft rules
the line `Rules /10` (total out of 110). A board with no hot loop declared passes `hot_loops_tier1` as "no loops
declared" and has no Ringing line (total out of 80). Without a budgets file every number is as before.

| Command | What it does | Time |
|---|---|---|
| `layout.sh rules <run> [board] [--stage placed\|routed]` | the rules of budgets.json on a board of the run, one text line per rule; on `cu` / `bare` only `near`, `keepout` and the distance of `decouple` | seconds, no KiCad |
| `python3 tools/layout/grade/tests/test_rules.py` | the checker and the budget points against hand-made boards and hand-worked numbers | seconds |

## Files

| File | From | Change |
|---|---|---|
| `grade.sh` | `tools/grade/grade.sh` | paths from the script location / env.sh / board.sh; run mode; coupling, metrics, score, proxies added; whole script in one block (safe to edit while a grade runs) |
| `clean.py`, `expo.py`, `stairs.py` | `tools/grade/` | template path from `$PRO` (clean.py); otherwise unchanged |
| `tidy.py` | `tools/battery-bank/groundup/compare/tidy.py` | writes `tidy_<tag>.json` to the current folder instead of the compare folder |
| `render2.py` | `tools/grade/render2.py` | `POWER_PARTS` env override; U204 (3V3 buck) added to the power list |
| `metrics.py` | `tools/grade/collect.py` | one board, reads the outdir; adds unconnected/DRC item lists and a full hot-loop table |
| `score.py` | `tools/grade/score.py` | same formulas; Placement/Cost/Reuse are arguments; writes gate.json with reasons |
| `look.py`, `look.sh` | new | picture review: pictures and packet, findings check, crops, verdict; `look.py kinds` prints the finding kinds and the kit action for each |
| `rules_check.py`, `rules.sh`, `tests/` | new | layout rules of the design's budgets.json (diff_pair, near, no_cross, clearance, keepout, len, decouple) measured on the board file with shapely; `layout.sh rules`; test boards |
| `place_proxy.py`, the pack's `grade_pairs.json` | new | power-pair pad gaps with limits (FLAGS) and the symmetry error of repeated port blocks (any number of ports) |

The solvers are used in place, not copied: `tools/copper/{cu_dump,dc_score,thermal,render}.py`,
`tools/floorplan/{hot_score,power_gate}.py`, `tools/battery-bank/groundup/compare/{coup,coup_post,board,peec,
loops,victims,sx}.py` (on `PYTHONPATH`).

## Environment

`env.sh` and the board pack's `board.sh` are sourced when present. Used: `REPO`, `RUNS`, `KICAD_MODE`
(docker | native), `KICAD_IMAGE`, `KICAD_PY`, `BOARD_CONSTRAINTS`, `BOARD_NETLIST`, `BOARD_TEMPLATE_DIR`,
`HOT_LOOPS`, and the pack values `GRADE_LIMITS` (hot-loop limits dir, map = `<dir>map.json`), `GRADE_PAIRS`,
`PLACE_RULES`, `RUBRIC`, `BOARD_BUDGETS`, `COUP_GROUPS`, `COUP_VICTIMS`, `GRADE_ALLOW_OPEN`, `POWER_PARTS` (`docs/board-pack.md`; the
solvers read the board's own layer stack). Own: `GRADE_COMPARE` (solver folder), `COUP_RASTER` (default `edge`; `peec` reproduces grades stored before
2026-12-06), `PYTHON`. Host python needs numpy, scipy, shapely, pyamg, pillow, matplotlib.

## Check against the stored grades (2026-12-06)

`COUP_RASTER=peec grade.sh /mnt/project-files/layout-cleanup/{E,B}_clean.kicad_pcb <out> --hot --placement-points
10|14 --cost-usd 77|524 --reuse-points 4|3.5`, against `docs/layout-cleanup/scores_clean.json`:

| Line | E stored | E kit | B stored | B kit | B kit, old coupling box |
|---|---|---|---|---|---|
| Gate | pass | pass | pass | pass | pass |
| Completion /15 | 13.92 | 13.92 | 14.44 | 14.44 | 14.44 |
| Ringing /20 (nH) | 13.65 (6.77) | 13.65 (6.77) | 19.70 (5.56) | 19.70 (5.56) | 19.70 |
| Losses /15 (W, K) | 14.19 (1.154, 290.0) | 14.19 (1.154, 290.0) | 13.71 (1.164, 296.6) | 13.71 | 13.71 |
| Noise /10 | 4.908 | 4.908 | 3.257 | 3.414 | 3.257 |
| Clean /10 | 7.957 | 7.957 | 5.439 | 5.439 | 5.439 |
| Manuf. /5 | 4.28 | 4.28 | 4.66 | 4.66 | 4.66 |
| Total /100 | 77.905 | 77.905 | 78.706 | 78.863 | 78.706 |

Every fact (unconnected, DRC both ways, warnings, clean/tidy/expo fields, hot_gate.log table) is identical.
B's Noise difference: the stored grades used `coup.py` from before commit 274cc5f, whose solve box ignored track
half-widths. B's P2 SW1 group box edge is a track, so that one group moves (I2CC_SDA 104.9 vs 109.8 mV); rerun
with the old box line it gives the stored 14.975 pF / 193.4 fF and the stored score exactly (`B kit, old box`).
With the default `edge` raster E's Noise is 5.11 (total 78.10).

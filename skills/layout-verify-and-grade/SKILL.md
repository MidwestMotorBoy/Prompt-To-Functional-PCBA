---
name: layout-verify-and-grade
description: Verify and grade a routed board of any board pack with one command (KiCad unconnected and DRC both ways, power opens, every hot loop of the board, DC loss, thermal, coupling, cleanliness, placement proxies), have its pictures reviewed by a reviewer that did not lay it out, and turn the numbers into the 100-point rubric. Use after every routing or cleanup pass you might keep, before calling a board done, and when comparing two boards.
---

# Verify and grade a routed board

One command measures everything the rubric scores. Read `gate.json` first, then `score.json`, then look at the
renders. A board is done only when the gate passes and the renders look orderly. What reads the board's own values
(hot-loop list, limits, plane nets, coupling groups, rubric scales, placement pairs) comes from the board pack;
where the pack lacks one, that line is missing or meaningless (sections 3 and 5). Monolith's grading facts:
`skills/layout-placement/references/monolith.md`.

The grade does not look at labels, plugs, connector edges, screw heads or probe points. Run
`python3 tools/review/usecheck.py <board>.kicad_pcb --design designs/<board>` as well; a board with an unwaived `FAIL` there is
not done, whatever it scores.

## 1. Run it

```
tools/layout/layout.sh grade <run> [board name] [--hot] ...       # grades $RUNS/<run>/<latest of clean, rt, cu>
                                                                  #   into $RUNS/<run>/grade_<board>/
tools/layout/grade/grade.sh <board.kicad_pcb> [outdir] [--hot] [--no-coup] [--tag NAME] [--jobs N] \
    [--placement-points P] [--cost-usd USD] [--reuse-points R] [--allow-open 3V3:L201]
```

Use a fresh outdir (or `--tag`) per board version: a second grade into the same folder replaces the first.

| Mode | What runs | Time on Monolith (4-core box, shared); a small board takes minutes |
|---|---|---|
| `--no-coup` | DRC both ways, DC loss, thermal, renders, cleanliness, exposure, placement proxies | 1 to 1.5 min |
| default (quick grade) | the above + coupling field solve, one per switch group | 8 min for 7 groups (coupling 7 min; 10 under load) |
| `--hot` | the above + every hot loop of `HOT_LOOPS` on the 3-D loop solver | 23 to 27 min for 7 loops (loops 12 to 16 min); up to 45 on a busy box |

- Use `--no-coup` inside a loop (after each routing pass). Use the default before keeping a pass. Use `--hot`
  before you call the board done and after anything that moved power copper, hot-loop capacitors or their vias.
- Hot loops: at most 2 jobs (`--jobs 2`) on a shared machine; each loop takes up to a few GB of memory.
- If the coupling solve does not run on this board (no switch groups for it), grade with `--no-coup` and report
  Noise as missing; do not quote another board's Noise.
- Noise counts only the victim categories the board pack scores (`coup_victims.json` `scored`; Monolith: current
  sense, charger analog, regulator feedback, gauge analog, I2C / SMBus). The metrics line names the worst scored
  victims and, apart, the worst unscored ones (control nets such as CHG_INT, DRV9_OFF): those cost no points, so
  do not spend routes on them. `L route` applies the run's `route_env.sh` (for example a wider `QUIET_NETS`).
- The board is graded with its own copper and saved fills, against the net classes and DRC rules of the board
  pack's template (`board.kicad_pro`, `board.kicad_dru`); check which template the grade names.
- Never grade the file you are editing in KiCad: the script copies it into `<outdir>` first; do the same by hand.
- Env overrides: `KICAD_MODE=native` (kicad-cli and KiCad's python on PATH instead of docker), `KICAD_IMAGE`,
  `GRADE_PACK` (constraints.json + netlist.json), `GRADE_TEMPLATE`, `GRADE_COMPARE` (solver folder), `REPO`,
  `COUP_RASTER` (default `edge`; `peec` reproduces grades stored before 2026-12-06, see section 5).

## 2. Read gate.json (hard limits, in this order)

`gate` is `pass`, `FAIL` or `incomplete` (a check not run: hot loops without `--hot`). Each entry of `checks`
has `ok` and a `detail` with the reason.

1. `kicad_unconnected`: KiCad's own unconnected list, saved fills and refilled, must be 0 and 0. Not the router's
   count of failed connections. `metrics.json: unconnected_items` lists the first 20.
2. `drc_errors_saved_fills` and `drc_errors_refilled`: 0 errors with the template rules, both ways. A board can
   pass with saved fills and fail after a refill (a fill that was stale when saved), or the other way round.
   The fab refills, so the refilled run is the one that matters; both must be 0.
3. `power_opens`: every power-net terminal has a copper path to its source in the DC solver. Allowed: only what
   `--allow-open NET:REF+REF,...` names (Monolith's default `3V3:L201` is a known false alarm there; on another
   board check the default the grade prints and allow nothing you have not seen connected in KiCad).
4. `hot_loops_tier1`: every loop of the board passes tier 1 (first capacitor closes its loop; switch peak voltage under
   its rating). The per-loop table is `hot_gate.log`.
5. `top_side_only` (boards whose placement rules say `top_only`): no part outside the fixed list on the bottom
   side. The detail names the parts. Boards placed before the rule (the earlier team boards) fail this line.
6. `picture_review` (when `<run>/look_<board>/look.json` exists, or always with `--need-look`): no open reject
   finding in the picture review of this exact board file (section 4). A review of an older version of the board
   counts as not run.

7. `design_rules` (designs with a `budgets.json` that lists hard rules): every hard layout rule is met. The detail
   names the failing rules; `rules.txt` has the line of each.

**Rules lines.** A design may state layout rules that are not switching power in its `budgets.json`
(`tools/layout/docs/budgets.md`): differential pairs, a crystal at its pins, high-voltage clearance, keep-outs,
net lengths, decoupling. The grade writes one line per rule to `rules.txt`, and `layout.sh rules <run> [board]`
prints the same lines in seconds without KiCad: run it on `cu` right after `place` (there only `near`, `keepout`
and the distance of `decouple` are judged, which is when moving a part is still cheap) and on `rt` before a full
grade. A line reads `RULE <ok|FAIL|n/a|ERROR> <hard|soft> <id>: <each check: measured (limit) ok|FAIL [what was
measured]> | at (x, y) layer (why)`. The place is where to look (`layout.sh view <run> x0 y0 x1 y1`). A failing
`hard` rule fails the gate and must be fixed before anything else is polished; each `soft` rule met is its share
of `Rules /10`. `ERROR` means the rule could not be checked (a net that is not routed yet, a name the board does
not have) and counts as not met: never read it as a pass. Fix by kind: `near` and the distance of `decouple` in
`moves.txt`; `diff_pair` skew, gap, layers and vias in `routes.txt` (route the two nets together, same layers,
same via count); a `plane` failure means the pair crosses a gap in the plane under it, so move the pair or the
track that cut the plane; `clearance` by moving the named copper at the place given; `no_cross` and `keepout` by
moving the other net's track or the part out. Each kind's blind spots are in `docs/budgets.md`: a rule that
passes says only what it measured.

## 3. Read score.json (rubric, 100 points)

Lines and formulas: `references/rubric.md`. `score.json` has each line's points, `clean_parts`, `facts` (the
measured numbers behind the points), `auto_total` / `auto_max` and `missing` (lines with no input yet).
`total` is set only when every line has a value. Placement, Cost and Reusability are inputs:

- `--placement-points` (0 to 15): judge it from `place.png` with `references/placement-checklist.md` (general list first, Monolith anchors after), reading
  `proxies.txt` beside it. The proxies make the judgement repeatable; the points still come from the picture.
- `--cost-usd`: session spend at list prices. 5 points at or under the $77 reference, 2.5 at 2x, 0 at 4x.
- `--reuse-points` (0 to 5): how much of the method a cheaper model could rerun (rubric.md).

The point scales (Ringing, Losses, the cost reference) were set on Monolith. A design with a `budgets.json` is
scored against its own limits instead (`scales.source` is `budgets`): Ringing per loop against its limit, Losses
against the copper-loss budget and rise limit, Noise per victim against its pickup limit, and `margins` gives
measured / budget for each (1.00 or less meets it; `score.md` lists them under the table). Report the margins,
not only the points. On a board with neither budgets nor its own scales, report the raw numbers (nH per loop and
sum, loss W) and compare boards of the same design only.

Priorities when two boards compete: gate first, then Ringing (nH), then Losses. Loop area and power paths
matter more than wire length.

## 4. Picture review (always, before calling anything good)

The numbers passed boards the owner rejected on sight. So the pictures are reviewed by someone who did not lay
the board out, against a rubric, and the findings come back to you as a to-do list. Rubric, reviewer prompt,
what to do with each kind of finding: `references/picture-review.md`.

```
tools/layout/layout.sh review <run> [board]          # preferred: pictures, a jail with only the packet, one TASK line for
#   a new reviewer agent; run the same command again when it ended: findings copied back, stamped, checked
tools/layout/layout.sh look <run> [board]            # pictures + packet.md -> <run>/look_<board>/ (seconds)
#   a fresh reviewer (no scores, no notes, only that folder) writes <run>/look_<board>/findings.json
tools/layout/layout.sh look <run> [board] --check    # tests the findings -> look.json (verdict), todo.md, crops
tools/layout/layout.sh grade <run> --hot --need-look # the gate now has the line picture_review
```

- `reject` findings (power parts scattered, a power path that sprawls) fail the gate: go back to placement.
- `fix` findings (odd pours, cut sheets, stairs) get one honest try each; undo a fix that costs loss or loops.
- After changes, `look` again with `--prev=<old look.json>` and a fresh reviewer; the board is done when the
  verdict is `accept`, or `rework` with every remaining finding tried and reported.
- The review is of one board file: any rebuild makes it stale, and the grade says so.

Your own look at the grade's renders still applies:


- `place.png`: parts top and bottom, power-path parts in colour (orange = ICs and connectors, blue = inductors,
  FETs, shunts). Check: each converter beside the load it feeds, each connector's controller at its connector;
  parallel blocks a mirror or clean copy of each other; FET pairs and inductors tight; nothing stranded far from
  its partner. A board whose power parts sprawl is rejected even if every number passes.
- `tracks.png`: tracks only, one panel per layer, coloured by width. Look for width changes mid-run, off-45
  pieces, staircases, snakes on the pack trunk (the "random widths, squiggly" look that costs Cleanliness).
- `cu_<layer>.png`: all copper per layer with pours (from the copper renderer). Look for pours cut by tracks,
  thin necks (`connection_width` warnings), isolated islands.
- `proxies.txt`: placement proxies and FLAGS (section 3); `hot_gate.log`: per-loop nH and limit.

## 5. Solver regimes and caveats

Details and evidence: `references/solvers.md`.

- Coupling (`coup.py`) is electric-field only: capacitance from each switch group to every net. No magnetic
  coupling, no inductor field. Calibrated against FastCap2 and a 2-D FEM: within 3 % on side-by-side outer
  copper, 5 to 7 % low on inner neighbours, up to +9 % on vias and +13 % on pad corners. Compare boards only
  when they differ by more than about 15 %.
- The mV steps are relative: the victim's node capacitance is estimated from its parts, not measured.
- `COUP_RASTER=edge` is the default and the calibrated one. Grades stored in `docs/layout-cleanup/` and the
  11-18 grading used the coupling solver before spike 07 (old raster, and a solve box that ignored track
  width). On board E Noise reads 5.1 with `edge` against 4.9 stored. `COUP_RASTER=peec` reproduces the stored
  numbers exactly except where a group's box edge is a track (board B, P2 SW1 group: Noise 3.41 against 3.26).
  Compare a new board with a stored one only after regrading both with the same solver; use the default.
- Hot loops: shared 3-D partial-inductance solver on the routed copper, 0.2 mm cells (0.3 then 0.2 for big
  loops). Loops under about 1 nH carry roughly +/-20 %; rank two boards only when they differ by more.
- A big loop box is solved on 0.3 mm cells first and 0.2 mm after; twin loops of two ports can land on different
  cell sizes and then read 0.1 to 0.15 nH apart with the same copper. Do not chase that difference.
- Each `connection_width` warning (thin pour neck) costs 0.015 Completion and 0.01 Manufacturability points; the
  widths part of Cleanliness needs one width per run, which the router keeps by laying every signal at 0.15 mm
  (hand signal tracks at another width break it).
- Thermal is a sealed-box steady state: compare boards, never quote the K as a real temperature. When every board
  of a design reads about the same rise (Monolith: about 295 K), the number does not separate them.
- DC loss uses the saved fills; KiCad refilling can move it by about 0.01 W.
- Score a routed board with its own copper. Do not re-plan its pours before grading.

## 6. Common false alarms

- A plane net open in the DC solver while KiCad says connected: the router rejoins sheet pieces with thin tracks
  the loss raster misses (Monolith: `3V3 at L201`). Allow it only after KiCad shows it connected. Any other open
  is real until shown otherwise.
- Plane-net opens in the placement scorecard (planned copper, before routing; the pack's `POWER_OPEN_OK`) must be
  gone on the routed board; if not, check in KiCad.
- DRC clean with saved fills but errors after refill (or the reverse): a stale fill. Refill, fix, regrade.
- A zone-to-zone unconnected item names zone corners, not the gap. List the filled islands of the net and the vias
  in each; the real gap can be 15 mm from the named corner.
- Two zones of one net that overlap after refill are not connected. Join them via to via or pad to via.
- `connection_width` warnings (thin pour necks) are warnings, not gate failures; they cost Completion and
  Manufacturability (0.015 and 0.01 points each).
- A hot loop with thousands of nH means no closed path inside the solver box: either the box cut the return or
  the copper is cut. Check the first capacitor's vias before blaming the solver.
- A node that is badly coupled on every board of a design because of the chip's pinout (Monolith: the charger TS
  pins) does not separate boards.

## 7. Evidence

Provenance only: these files are in the full repository or the owner's project files, not in a bench checkout,
and no step of this skill reads them.

- Grading method and placement points: `/mnt/project-files/layout-grading/REPORT.md` (11-18 grading).
- Cleanup regrade and the staircase line: `docs/layout-cleanup/REPORT.md`, `scores_clean.*`, `summary_clean.json`.
- Coupling calibration: `spikes/07-coupling-calibration/README.md`. Loop and DC calibration:
  `spikes/04-solver-calibration/README.md`.
- This kit reproduces the stored E grade line by line: `references/rubric.md` ("Check against stored grades").

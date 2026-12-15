---
name: layout-flow
description: Entry point for laying out a power board with the layout kit - the stages from a clean start board (only the mechanically fixed parts placed) to a routed, cleaned, graded KiCad board, the gate after each stage, the time and iteration budget, and which skill covers each stage. Use when asked to lay out, re-lay or finish a board end to end, or when unsure which layout skill to read next.
---

# Layout flow: clean start board to graded board

One agent does the whole board. You edit three text files in a run folder; the kit turns them into a board and tells
you what is wrong. All commands run from the repo root as `tools/layout/layout.sh ...` (`L` below). Setup, every
subcommand and the board pack: `tools/layout/README.md`.

| File | What it holds | Skill |
|---|---|---|
| `moves.txt` | where every part goes on the start board, one line per part or group with its reason | `skills/layout-placement` |
| `copper.txt` | hand copper that overrides the planner (zones, tracks, vias, drops) | `skills/layout-power-and-routing` |
| `routes.txt` | Kelvin taps and forced joins laid before the router runs | `skills/layout-power-and-routing` |
| `plan.env` (optional) | copper recipe overrides for this placement | `skills/layout-power-and-routing` |

These files plus the kit rebuild the board from nothing. Keep them tidy: they are the deliverable beside the board.

## What "good" means, in this order

1. **Hard limits** (the gate): KiCad reports 0 unconnected and 0 DRC errors (saved fills and refilled), every power
   path joined, every hot loop passes tier 1, and every part that is not mechanically fixed sits on the top side
   (boards whose rules say `top_only`; Monolith does). A violation means the board does not work; nothing else counts until
   the gate passes.
2. **Ringing**: sum of hot-loop inductances (nH), lower is better. The sum is the one the gate prints (per-loop
   totals in `hot_gate.json`), not any other field added up.
3. **Losses and heat**: copper loss (W) of the routed board with its own copper.
4. Then placement order, noise coupling, cleanliness, manufacturability (the rubric in
   `skills/layout-verify-and-grade`).

Loop area and power paths matter more than wire length. The owner judges by eye as well as by number: **look at the
render before you call anything good**, and never report a stage as passed from numbers alone. Your own eye is
not enough either: you laid the board out and you will see what you meant. The picture review (stages 1b and 6)
puts the pictures in front of a reviewer that did not, and its findings are work for you, not opinions
(`skills/layout-verify-and-grade/references/picture-review.md`).

## Stages and gates

| # | Stage | Commands | Gate to pass before moving on | Typical time |
|---|---|---|---|---|
| 0 | Set up | `L init <run>`; `L parts <run>`; read the board pack and constraints | start board renders, the power paths and the floorplan are written down | 30-45 min |
| 1 | Placement | edit `moves.txt`; `L moves` (seconds, as often as needed), `L sites` (1 min) when a block is done, then `L place` | nothing `UNPLACED`, nothing movable on the bottom (`BOTTOM`), no FAIL in the check, no `SHUTIN` from `L sites` and every `NOSITE` line read; `power_open` clean; 0 DRC; `L loose` prints none; hot loops tier 1; picture orderly | 1-2 h; 12 `L place` screens at most |
| 1b | Placement review | `L look <run> --place`; a fresh reviewer writes `findings.json`; `L look <run> --place --check` | no open `reject` (a power part away from its partner, a path through another block); each `fix` tried | 5 min |
| 2 | Power copper | edit `copper.txt`, `plan.env`; `L place` | every current-carrying pad on copper; loss near the best known plan; Kelvin tap vias in place | 2-3 min per try |
| 3 | Route | edit `routes.txt`; `L joins` (4 min dry run with a trial route: no `SHUT IN` or `SHUTIN` line, every `BOXED` and `NOSITE` line read); `L route` (`--keep` after a small change) | 0 unconnected, 0 DRC; `LOSS rt` line: about 0.15 W or less taken out of planned copper | 50 min to 2 h per full route |
| 4 | Close | `L fork <old> <new>`; `L view`, hand lines in `copper.txt` / small moves; `L place`, `L route <new> --keep=...` | same as 3 | 8 routes at most |
| 5 | Clean | `L clean` | still 0 / 0; loss within 0.01 W | 2-6 min |
| 6 | Picture review | `L look <run>`; a fresh reviewer writes `findings.json`; `L look <run> --check`; work through `todo.md`, then review again with `--prev` | verdict `accept`, or `rework` with every finding tried; no open `reject` | 5 min per review; 3 reviews at most |
| 7 | Grade | `L grade <run> --hot --need-look`; read `gate.json`, `score.json`, renders | gate `pass` including `picture_review`; report the points | 8-15 min, more on a shared machine |

The start board decides the job. A clean-start pack (`monolith-clean`) has only the mechanically fixed parts on the
board and every other part parked beside it: you place them all. A pack whose start board is already placed
(`monolith`) is for adjusting that placement. A clean-start checkout carries no worked examples and no earlier
board (`L init <run> example` finds nothing there): the file formats, each with a short example, are in
`skills/layout-power-and-routing/references/file-formats.md` and `skills/layout-placement/references/tools.md`.

Rules of the road:
- Go back, not forward, on a failed gate. A connection that will not close after two honest tries at stage 4 is
  usually a placement fault 0.1 to 1 mm in size: fix it in `moves.txt` and re-run from `L place` (1 to 2 h with the route).
- Quick checks inside a loop, slow checks at the end: `L grade <run> --no-coup` (1 min) after a route you might keep;
  `--hot` once before placement is frozen (when a stage part moved) and once on the final board.
- At most two CPU-heavy jobs at once (router, hot loops). Never edit a script or the text files while a run reads them.
- Use a new run name for each real change of direction, so the last good board is never overwritten:
  `L fork <old> <new>` copies the text inputs and nothing else (`moves.txt`, `copper.txt`, `routes.txt`,
  `plan.env`, any `constraints_plan*.json`, `route_env.sh`, the board pack, and the old run's last routes as
  `<new>/keep_<old>.routes.json`). Edit the copies, then `L moves <new>`, `L place <new> $RUNS/<new>/moves.txt`,
  and `L route <new> --keep=$RUNS/<new>/keep_<old>.routes.json` to start from the old routes. `L place` reads
  `copper.txt`, `routes.txt` and `plan.env` from beside the moves file you name, so name the one in the new run.
- Never hand-edit the `.kicad_pcb`. Every fix is a line in one of the text files, with its reason.

## Budget and stopping

- Placement screens: 12 `L place` runs while parts still move (stage 1). Copper rebuilds: 15 more `L place` runs
  once the placement is frozen (stages 2 to 4: a `copper.txt` or `plan.env` change, or a small move of one small
  part to open a connection). Keep the two counts apart in your notes.
- How to count: every `L place` that finishes counts once, by the stage you are in and not by which file changed.
  Until you write "placement frozen" in your notes it is a placement screen, also when the only change was
  `plan.env` or `copper.txt` (you were still judging the placement with it). After that line it is a copper
  rebuild, also when one small part moved. A run that stops before the copper plan (`UNPLACED`, `BOTTOM`, a
  failed `eplace`) counts as nothing. Unfreezing the placement (a block moves again) puts you back on the
  placement count; say so in your notes.
- `L moves`, `L sites`, `L joins`, `L hcheck`, `L fork` and `L hot` (hot loops only, 1 min) are free: use them to
  settle a change before you spend a rebuild or a route on it.
- Routing: 8 `L route` runs. Plan the session round them: a full route of a clean-start Monolith placement took
  50 min to 2 h 10 min on the 4-core bench machine (tenth run: 131 and about 125 min from nothing, about 2 h with
  `--keep` after a copper change), so eight routes do not fit a working day and three or four are usual. A route
  with nets still open after pass 1 runs all four passes and is the slow case; `L joins` and `L block` are how
  you find those nets in minutes instead. Grading with `--hot`: 3 runs (the first finished board and two improved ones; loops on the
  planned copper are screened with `L hot`, which is not a grade and not capped). If you hit a cap, stop and report where the board
  stands rather than widening the search.
- Stop when the gate passes, the renders are orderly, and the last two changes moved the total by less than a point.
- If a cost limit was given for the job, check spend at each stage gate and stop at the limit with the best board so
  far graded.

Grading inputs: run `L grade <run> --hot --jobs 2`. Leave `--placement-points`, `--cost-usd` and `--reuse-points`
out unless you were given them (the reviewer sets those three lines); report `auto_total` and the points per line.
Times quoted in the skills were measured on a busy 4-core machine; an idle one is up to three times faster.

## What to hand over

1. `clean.kicad_pcb` (the graded board), the `grade_clean/` folder: `gate.json`, `score.json`, `place.png`,
   `tracks.png`, `cu_<layer>.png`, and the `look_clean/` folder: pictures, `findings.json`, `look.json`, `todo.md`
   (say for each finding what you did).
2. `moves.txt`, `copper.txt`, `routes.txt`, `plan.env` if you wrote one (with any constraints file it names), and
   the last `rt.routes.json`: the rebuild recipe.
3. A short report: gate result, nH sum, routed loss, open items if any, what was done by hand and why, what you would
   change next. Real numbers from the kit only; say when a run timed out or was skipped.

## Which skill when

- Moving parts, a pin that cannot escape, power parts that sprawl: `skills/layout-placement`.
- Planner copper wrong, Kelvin taps, open connections, loss jumped after routing, untidy tracks:
  `skills/layout-power-and-routing`.
- Is it done, how good is it, comparing two boards, what a solver number means: `skills/layout-verify-and-grade`.

## Hard rules

- Never order boards or call any fab order, quote or cart endpoint. The owner places every order.
- No secrets in files or reports.
- Report failures as failures. A board with one open connection fails the gate.

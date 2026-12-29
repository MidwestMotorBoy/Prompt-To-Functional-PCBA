---
name: layout-flow
description: Entry point for laying out a power board with the layout kit - reading a board you have not seen, the stages from a clean start board (only the mechanically fixed parts placed) to a routed, cleaned, graded KiCad board, the gate after each stage, the time and iteration budget scaled to board size, and which skill covers each stage. Use when asked to lay out, re-lay or finish a board end to end, or when unsure which layout skill to read next.
---

# Layout flow: clean start board to graded board

One agent does the whole board, except where you can start other agents and the board is worth more than one hour of
placement: then stage 1 goes to a team (`skills/layout-placement-team`: several placers, blind judging, a merge). You
edit three text files in a run folder; the kit turns them into a board and tells you what is wrong. All commands run
from the repo root as `tools/layout/layout.sh ...` (`L` below). Setup, every subcommand and the board pack:
`tools/layout/README.md` (and `tools/layout/docs/board-pack.md` where it exists). The board is chosen by its pack:
`LAYOUT_BOARD=<pack> L init <run>`; a run remembers its pack. Without `LAYOUT_BOARD` the kit falls back to a default
pack, so set it every time and check the pack the run names.

| File | What it holds | Skill |
|---|---|---|
| `moves.txt` | where every part goes on the start board, one line per part or group with its reason | `skills/layout-placement` |
| `copper.txt` | hand copper that overrides the planner (zones, tracks, vias, drops) | `skills/layout-power-and-routing` |
| `routes.txt` | Kelvin taps and forced joins laid before the router runs | `skills/layout-power-and-routing` |
| `plan.env` (optional) | copper recipe overrides for this placement | `skills/layout-power-and-routing` |

These files plus the kit rebuild the board from nothing. Keep them tidy: they are the deliverable beside the board.

The skills were worked out on Monolith (a 289-part, 6-layer USB-PD battery bank) and checked on PD Tap (60 parts,
one buck). The method is general; a Monolith part, net or number in the text is a worked example, marked as such.
Monolith's own facts are in `skills/layout-placement/references/monolith.md`: read it only when the board is
Monolith, or to see what a finished answer to a step looked like.

## What "good" means, in this order (the owner's priorities)

1. **Hard limits** (the gate): a violation means the board does not work, and nothing else counts until it passes.
   KiCad reports 0 unconnected and 0 DRC errors (saved fills and refilled), every power path joined, every hot loop
   of the board passes tier 1, and, on a board whose rules say `top_only`, every part that is not mechanically
   fixed sits on the top side.
2. **Ringing**: hot-loop area, measured as the sum of hot-loop inductances (nH) the gate prints (per-loop totals in
   `hot_gate.json`), lower is better.
3. **Losses and heat** (they go together: copper that spreads current also spreads heat): copper loss (W) of the
   routed board with its own copper.
4. Then placement order, noise coupling, cleanliness, manufacturability (`skills/layout-verify-and-grade`).

Loop area and power paths matter more than wire length. The owner judges by eye as well as by number: **look at the
render before you call anything good**, and never report a stage as passed from numbers alone. Your own eye is
not enough either: the picture review (stages 1b and 6) puts the pictures in front of a reviewer that did not lay
the board out, and its findings are work for you (`skills/layout-verify-and-grade/references/picture-review.md`).

## Starting a board you have not seen (stage 0)

Read before any move, and write the answers as comment lines at the top of `moves.txt`.

1. **The design folder** (`designs/<board>/`: README, circuit source, `limits/`, `mech.json`): what the board does,
   its currents and voltages, the open items, which parts the mechanics fix and why.
2. **The board pack** (`tools/layout/boards/<pack>/board.sh` and the files it names): constraints
   (`$BOARD_CONSTRAINTS`: `nets`, `hot_loops`, `kelvin`, `serves`, `draw`), placement rules (`place_rules.json` or
   `place/rules/<board>.json`: `fixed`, `top_only`, `near`, `power_parts`, a twin offset if the board repeats a
   block), `HOT_LOOPS`, plane nets (`SOFTNETS`, `POWER_OPEN_OK`), switching and quiet nets (`QUIET_AGG`,
   `QUIET_NETS`), and the template's `.kicad_pcb` / `.kicad_pro` / `.kicad_dru` (stack-up, net classes, rules).
   `HOT_REF` / `LOSS_REF` (the best a bench board reached) exist only for a board that has been laid out before;
   without them `L hot` and `L loss` print no target: compare with your own earlier runs.
   Then check the start board before you place anything on it: `python3 tools/review/usecheck.py <start board> --design
   designs/<board>`. A `FAIL` of `gender`, `edge` or `pitch` is a wrong fixed part: stop and report it, because every
   route you make round it is lost (two of seven reviewed boards had to be laid out again for their connectors).
   Fast pairs on the board: read `skills/high-speed-pairs` before placement.
3. **Find, and write down:**
   - *Layer stack*: how many copper layers, which are ground planes, which carry a power pour, copper weights. Read
     it from the template board and the pack; do not assume Monolith's six layers.
   - *Fixed parts*: `L init`, `L render-place`, `L parts <run>` (`=` fixed). They anchor the floorplan.
   - *Hot loops*: `hot_loops` in the constraints (switch pins, first capacitor). Check every switching node of the
     schematic has one: each half-bridge leg (high FET, low FET, its input ceramic), each buck chip (VIN, PGND, input
     capacitor), each boost (output capacitor). A switch node without a loop, or a net between a switch and an
     inductor without `current_a`, is a declaration gap: the planner treats it as a signal. Say so in your report.
   - *High-current nets*: `nets` with `kind: power`, sorted by current, and their terminals (`L parts <run> REF`).
     These become the power tree that `L flow` draws.
   - *Quiet nets*: `QUIET_NETS`, `kelvin` pairs, feedback, current-sense, gate-drive and analog pins. They stay
     away from switch nodes and inductors.
4. **Decide the macro floorplan** from where the connectors sit: power flows in at one connector and out at
   another (or to a motor, a load, a pack), and it should run one way between them without doubling back. Data
   flows between the controller and the blocks it reads or drives. Parallel circuits (two ports, the legs of an
   H-bridge, phases) are laid out in parallel: the same arrangement shifted or mirrored, not always symmetric when
   the fixed parts are not. Budget each block's area, then place (`skills/layout-placement`, section 1).

## Board size sets the clock

Every stage scales with parts, nets and loops; the route grows much faster than the part count.

| | PD Tap (60 parts, 1 hot loop) | Monolith (289 parts, 7 hot loops) |
|---|---|---|
| `L place` (copper plan, DRC, loss) | seconds | 2-3 min |
| `L route` (full) | about 1 min | 50 min to 2 h 10 min |
| `L place` + `L route` + `L clean` | about 2 min in all | 1 to 2.5 h |
| `L grade --hot` | minutes (one loop) | 23 to 45 min |

Time your first `L place` and first `L route` and plan the session from them. Times were measured on a busy
4-core machine; an idle one is up to three times faster.

## Stages and gates

| # | Stage | Commands | Gate to pass before moving on | Effort |
|---|---|---|---|---|
| 0 | Set up | `L init <run>`; `L parts <run>`; read the design folder and board pack | start board renders; stack, fixed parts, hot loops, power and quiet nets, floorplan written down | 30-45 min |
| 1 | Placement | edit `moves.txt`; `L moves` (seconds, as often as needed), `L sites` when a block is done, then `L place` | nothing `UNPLACED`, nothing movable on the bottom (`BOTTOM`), no FAIL, no `SHUTIN` from `L sites` and every `NOSITE` line read; `power_open` clean apart from nets `L loose` names as left to the router on purpose; 0 DRC; no `pads not joined` line from `L loose`; hot loops tier 1; picture orderly | the longest stage; 12 `L place` screens at most |
| 1b | Placement review | `L look <run> --place`; a fresh reviewer writes `findings.json`; `L look <run> --place --check` | no open `reject` (a power part away from its partner, a path through another block); each `fix` tried | minutes |
| 2 | Power copper | edit `copper.txt`, `plan.env`; `L place` | every current-carrying pad on copper; loss near the best known plan (or your best so far); Kelvin taps in place | one `L place` per try |
| 3 | Route | edit `routes.txt`; `L joins` (dry run: no `SHUT IN` or `SHUTIN` line, every `BOXED` and `NOSITE` line read); `L route` (`--keep` after a small change) | 0 unconnected, 0 DRC; `LOSS rt`: a small share of the planned loss taken out by tracks and via holes | one route |
| 4 | Close | `L close <run>` first (its `ERROR OPEN` lines name class and fix); then `L fork <best> <new>`; `L view`, hand lines in `copper.txt` / small moves; `L place`, `L route <new> --keep=...` | same as 3 | 8 routes at most |
| 5 | Clean | `L clean` | still 0 / 0; loss within about 1 % | minutes |
| 6 | Picture review | `L look <run>`; a fresh reviewer writes `findings.json`; `L look <run> --check`; work through `todo.md`, then review again with `--prev` | verdict `accept`, or `rework` with every finding tried; no open `reject` | 3 reviews at most |
| 7 | Grade | `L grade <run> --hot --need-look`; read `gate.json`, `score.json`, renders | gate `pass` including `picture_review`; report the raw numbers and the points | one `--hot` grade |

The start board decides the job. A clean-start pack has only the mechanically fixed parts on the board and every
other part parked beside it: you place them all. A pack whose start board is already placed is for adjusting that
placement (Monolith has one of each: `monolith-clean`, `monolith`). A clean-start checkout carries no worked
examples (`L init <run> example` finds nothing): the file formats, each with a short example, are in
`skills/layout-power-and-routing/references/file-formats.md` and `skills/layout-placement/references/tools.md`.

After stage 7 run `python3 tools/review/usecheck.py <graded board> --design designs/<board>` and clear its `FAIL` lines: labels,
screw heads, connectors. No other gate looks at them. Then `skills/design-review` (layout role) and `skills/fab-package`.

Rules of the road:
- Go back, not forward, on a failed gate. A connection that will not close after two honest tries at stage 4 is
  usually a placement fault 0.1 to 1 mm in size: fix it in `moves.txt` and re-run from `L place`.
- Quick checks inside a loop, slow checks at the end: `L grade <run> --no-coup` after a route you might keep;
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

The caps are counts and hold on any board. On a small board where each run takes a minute the caps, not time, end
the search; on a Monolith-sized board time ends it first, and three or four routes in a day are usual.

- Placement screens: 12 `L place` runs while parts still move (stage 1). Copper rebuilds: 15 more `L place` runs
  once the placement is frozen (stages 2 to 4: a `copper.txt` or `plan.env` change, or a small move of one small
  part to open a connection). Keep the two counts apart in your notes.
- How to count: every `L place` that finishes counts once, by the stage you are in and not by which file changed.
  Until you write "placement frozen" in your notes it is a placement screen, also when the only change was
  `plan.env` or `copper.txt`. After that line it is a copper rebuild, also when one small part moved. A run that
  stops before the copper plan (`UNPLACED`, `BOTTOM`, a failed `eplace`) counts as nothing. Unfreezing the
  placement (a block moves again) puts you back on the placement count; say so in your notes.
- `L moves`, `L sites`, `L joins`, `L hcheck`, `L fork`, `L flow`, `L try`, `L block` and `L hot` are free: use them
  to settle a change before you spend a rebuild or a route on it.
- Routing: 8 `L route` runs. A route with nets still open after pass 1 runs all four passes and is the slow case;
  `L joins` and `L block` find those nets in minutes instead. Grading with `--hot`: 3 runs (the first finished
  board and two improved ones; `L hot` on the planned copper is not a grade and not capped). If you hit a cap, stop
  and report where the board stands rather than widening the search.
- Stop when the gate passes, the renders are orderly, and the last two changes moved ringing and loss by less than
  the solver noise (about 0.1 nH per loop, 0.01 W).
- If a cost limit was given for the job, check spend at each stage gate and stop at the limit with the best board so
  far graded.

**Run state and caps.** Do not keep counts in your notes: the kit keeps them. After every subcommand on a run,
`L` writes `<run>/state.json` (stage, runs per subcommand, caps used, placecheck fail/warn, opens / DRC / loss of
the newest score, gate, look verdict, frozen) and the whole output to `<run>/logs/<sub>.<n>.log`; `L state <run>`
prints it in ten lines. Read it, never write it. Caps are enforced by code: `LAYOUT_CAPS="place=12,route=8"` (or
the same text in `caps.txt` in the runs folder) makes the 13th `L place` in that folder refuse with
`ERROR CAP place 12/12 used`, exit 3 (a cap counts runs that exited 0, over every run in `$RUNS`, in
`$RUNS/caps_used.json`). `L freeze <run>` protects a run you keep: anything that would rewrite its boards refuses
with `ERROR FROZEN`; go on in `L fork`. `LAYOUT_TERSE=1` prints only ERROR / FAIL / WARN lines, the summary lines
and `OK <sub> <run> <secs>s log=<path>`; any failure ends with one `ERROR <sub> exit <n>: ... log=<path>` line:
grep for `^ERROR` and open the log only then.

Grading inputs: run `L grade <run> --hot --jobs 2`. Leave `--placement-points`, `--cost-usd` and `--reuse-points`
out unless you were given them (the reviewer sets those three lines). Report the raw numbers (nH per loop and sum,
loss W, gate lines) first: the points are on a scale set per board, and where the pack gives none they mean little.

## What to hand over

1. `clean.kicad_pcb` (the graded board), the `grade_clean/` folder: `gate.json`, `score.json`, `place.png`,
   `tracks.png`, `cu_<layer>.png`, and the `look_clean/` folder: pictures, `findings.json`, `look.json`, `todo.md`
   (say for each finding what you did).
2. `moves.txt`, `copper.txt`, `routes.txt`, `plan.env` if you wrote one (with any constraints file it names), and
   the last `rt.routes.json`: the rebuild recipe.
3. A short report: gate result, nH per loop and sum, routed loss, open items if any, declaration gaps found in
   stage 0, what was done by hand and why, what you would change next. Real numbers from the kit only; say when a
   run timed out or was skipped, and when a kit step did not run on this board.

## Which skill when

- Moving parts, a pin that cannot escape, power parts that sprawl: `skills/layout-placement`.
- Placement on a board worth more than an hour, by an agent that can start others: `skills/layout-placement-team`.
- Planner copper wrong, Kelvin taps, open connections, loss jumped after routing, untidy tracks:
  `skills/layout-power-and-routing`.
- 90 or 100 ohm pairs: `skills/high-speed-pairs`.
- Would I pay for this board: `skills/design-review`. Order files: `skills/fab-package`.
- Is it done, how good is it, comparing two boards, what a solver number means: `skills/layout-verify-and-grade`.

## Hard rules

- Never order boards or call any fab order, quote or cart endpoint. The owner places every order.
- No secrets in files or reports.
- Report failures as failures. A board with one open connection fails the gate.

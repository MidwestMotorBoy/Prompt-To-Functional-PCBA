# tools/layout: the layout kit

Takes a board from its starting placement to a routed, cleaned and graded KiCad board. One entry point,
`tools/layout/layout.sh`, and four plain-text input files per run. The method is in `skills/` (start with
`skills/layout-flow/SKILL.md`).

## Quick start (Monolith worked example; full repository only)

A clean-start (bench) checkout has no example folder and no earlier board: there, start with `$L init <run>` and
`skills/layout-flow/SKILL.md`. In the full repository:

```
pip install -r tools/layout/requirements.txt        # host python; KiCad 10 runs in docker (kicad/kicad:10.0)
export LAYOUT_RUNS=$HOME/runs                        # where run folders go (default: ../runs beside the repo)
L=tools/layout/layout.sh
$L init e1 example          # run folder with the example's moves.txt, copper.txt, routes.txt
$L place e1 $LAYOUT_RUNS/e1/moves.txt    # 2-3 min   parts moved, power copper planned: 0.923 W, 0 DRC errors
$L route e1                 # 15-40 min on the example (50 min to 2 h for a clean-start placement)  0 unconnected, 0 DRC errors, 1.144 W
$L clean e1                 # 2 min      tracks redrawn at 0/45/90: still 0 / 0, 1.154 W
$L hot e1 cu                # 1 min      hot loops only on the planned copper, no KiCad (grade/hot.sh)
$L grade e1 --hot           # 8-15 min   gate.json, score.json, renders in e1/grade_clean/
```

The figures in the comments are from when the example was made. On the kit of 2026-12-11 the example plans with one
zones_intersect error and routes with one net open (Port 2 LG1, walled by planned copper; five with the old defaults): its
copper.txt needs updating (bench record, "Route closure").

Files named in this folder's docs that only the full repository has: `docs/layout-bench/` (the bench record:
RESULTS.md, PICTURE-REVIEW.md), `docs/layout-teams/`, `docs/layout-cleanup/`, `boards/*/examples/`, the older tools
the kit's scripts were ported from (`tools/grade/`, `tools/score/score_board.sh`, `tools/floorplan/apply_placement.py`)
and the spike READMEs. They are named as provenance; nothing the kit runs needs them.

## Subcommands

| Command | Does | Details |
|---|---|---|
| `init <run> [example dir]` | new run folder for the board pack | `docs/core.md` |
| `fork <old run> <new run>` | new run from an old run's text inputs only (moves, copper, routes, plan.env, planner constraints, route_env.sh, board pack, last routes as a keep file) | `docs/core.md` |
| `place <run> <moves.txt>` | moves, placement check, copper plan, DRC, DC loss, loose-pad check | `docs/core.md` |
| `route <run> [passes] [--keep[=routes.json]] [--no-improve] [--no-quiet] [--no-rrr] [--no-esc]` | Kelvin taps, power pieces, signals, rip-up loop and escapes for nets still open, passes with real fills, the improve step (tracks that cut the loaded ground and supply sheets laid again), the quiet step (sense, feedback and I2C nets laid again away from switching copper), stub trim; `LOSS` line: loss against the plan, cuts apart from joins | `docs/core.md` |
| `sites <run> [--trial] [--cu]` | via-site check with the router's rules (1 min, no KiCad): nets with no path, pins whose via sites their neighbours use up | `docs/place.md` |
| `pads`, `win`, `free`, `hcheck`, `pieces`, `prox` | helpers the bench agents wrote for themselves: pad boxes, courtyards in a window, free spots, a clearance pre-check of hand copper, the pieces of an open net, quiet nets beside switching copper | `docs/core.md` |
| `joins <run> [x0 y0 x1 y1]` | dry run of `routes.txt` (4 min, no KiCad): lays the taps and joins, tests every signal net on its own, prints the nets a tap or join shuts in; then the via-site check and a trial route on the planned board | `docs/core.md` |
| `loss <run> [board]` | copper loss per power net beside the lowest a bench board reached (`LOSS_REF` of the board pack); `place` prints it; a marked net is long or narrow because of where its parts sit | `copper/losstab.py` |
| `clean <run>` | shared trace cleanup (`tools/cleanup`) | `docs/core.md` |
| `score <run> [board]`, `status <run>` | DRC and loss with the board's own copper; one line per stage | `docs/core.md` |
| `view <run> x0 y0 x1 y1 [nets]` | picture of a window with net names and open connections | `docs/core.md` |
| `moves <run> [moves.txt]` | placement screen in seconds: moves -> placement, check, picture (no KiCad, no copper) | `docs/place.md` |
| `try <run> <snippet>` | what-if of a few move lines in 6-30 s: local trial route (nets boxed / freed), room check (`place/room.py`), new FAIL lines; `--keep` appends the snippet when nothing got worse | `place/try.py` |
| `flow <run>` | macro view in 1 s: sections, power trees between them (width = current), data links between blocks -> `<run>/flow.png`; WARN CROSS when two power trees cross | `place/flow.py` |
| `block <run> <REF/section/box>` | trial route of one block in 1-3 min: OPEN per pin left open (routes and parts in its way), FIX / SPREAD moves the trial tested | `place/block.py` |
| `parts <run> [section \| REF \| --unplaced]` | the schematic for placing: sections, parts, what each pad connects to, what is not placed yet | `docs/place.md` |
| `pinmap <ref>`, `check-place <run>`, `render-place <run>`, `yard`, `loose`, `apply-place` | placement helpers | `docs/place.md` |
| `grade <run or board> [--hot]` | gate, metrics, rubric points, renders | `docs/grade.md` |
| `look <run> [board] [--place] [--check]` | picture review: pictures and packet for a reviewer that did not lay the board out; `--check` turns its findings into a verdict and a to-do list the grade reads | `docs/grade.md` |

## Inputs per run

`moves.txt` (placement), `copper.txt` (hand copper), `routes.txt` (Kelvin taps and joins), optional `plan.env`
(copper recipe overrides). Formats: `skills/layout-power-and-routing/references/file-formats.md` and
`skills/layout-placement/references/tools.md`. Worked examples: `boards/monolith/examples/` (full repository only).

## Layout of this folder

`layout.sh`, `env.sh` (paths, docker or native KiCad), `place/`, `copper/` (planner and recipe), `route/` (router),
`clean/`, `grade/`, `boards/<name>/` (board pack: template, constraints, recipe; examples in the full repository only).

Two Monolith packs. `boards/monolith-clean` is the clean start: its start board holds only the 44 mechanically fixed
parts, the other 245 are parked east of the outline at 0 degrees (`place/park.py` made it from the hand board), and
a placement names every one of them (`LAYOUT_BOARD=monolith-clean layout.sh init <run>`; a run remembers its pack).
`boards/monolith` starts from the earlier complete hand placement and is for adjusting it; the proofs and worked
examples were made on it. In the full repository `boards/monolith-clean/examples/team-b` is the same team B board
carried over as absolute moves: it rebuilds pad for pad (0.903 W planned, 0 DRC).

Top side only (owner's rule, 2026-12-07; `top_only` in the pack's `place_rules.json`): a movable part on the bottom side
is `FAIL BOTTOM` in the placement check, `place` plans no copper for it, and the grade's gate has a `top_side_only`
line.
The examples are older than the rule (team B: 18 parts on the bottom): `ALLOW_BOTTOM=1` in their `plan.env` lets `place` build them, the check and the gate still report the parts; never set it on new work.
The kit calls these shared tools where they are: `tools/score/template`, `tools/copper`, `tools/floorplan`,
`tools/cleanup`, `tools/battery-bank/groundup/compare` (solvers).

## The hand-made look

Two defaults make a board read as drawn by a person. The copper plan ends with `copper/planner/ortho.py`: planned
and hand tracks and every pour outline go onto 0, 45 and 90 degrees (`ORTHO=0` skips it, `ORTHO_OPTS` tunes it,
one `ortho:` line in the `place` output says what was redrawn and what was kept). The router lays every signal at
one width (`EROUTE_OPTS_DEFAULT` has `--w=0.15 --neck=0.15`), and `route --keep` narrows the tracks of an older
two-width result. Measured on two bench boards: loss within 0.005 W, loops and noise unchanged.

## What the router is asked to avoid

In the passes the router prices length, vias, bends and the soft pack sheet (`--softpen`): closing every net
comes first. The rest is done after routing, where a route with no better way simply stays: improve (loss), retree (nets with stair steps, several routes or tracks through a hot loop's area drawn again as
one tree, with a price on a bend within 1 mm of the bend before it, `EROUTE_STAIR`, and on the loop areas of every
layer, `--hotpen` in `LOOK_OPTS`)
and quiet (quiet nets away from switching copper). Each of these prices can be switched on in the passes too
(`EROUTE_STAIR_PASSES=1`, `EROUTE_HOTPEN`, `EROUTE_QUIETPEN`); each then left one or two nets open on a bench board. `route/route.sh` has the switches.

## Route closure: rip-up loop and escapes (2026-12-11)

Two steps run in every route pass when nets are still open after rip-up, swap and knots. Both are on by default;
`route --no-rrr` and `route --no-esc` (or `EROUTE_RRR=0`, `EROUTE_ESC=0`) turn them off.

- The rip-up loop (`eroute.negotiate`, `EROUTE_RRR`): an open net finds its cheapest way through other nets' loose
  routes, those are pulled and laid again, and room that nets fight over gets dearer each round. Pinned power joins
  and `routes.txt` joins may move, but only between the pieces that hold their own two ends. A guard checks that
  every terminal pad, hot-loop pad and join end is still joined after each step; a step that cuts one off is undone.
  The log has one `rrr guard:` line per pass, and `RRR GUARD FAIL` if the whole loop had to be undone.
- Escapes (`eroute.escape_step`, `EROUTE_ESC`, only with the loop on): if the loop leaves nets open, the fine-pitch
  IC pins of those nets (pitch up to 0.65 mm) and their neighbours within 2.5 mm get a short track out of the pad and
  a via site, solved together per chip. The first round only reserves them; the second lays them as pinned copper
  with exact clearances (off the 0.05 mm grid, so two lanes 0.3 mm apart fit). The loop then runs again. A board
  that closes without escapes is not touched, and a round that leaves more open is undone. `escapes:` lines in
  `route<i>.log` name every pin left without a site.
- Planner copper: next to a pin with no escape, a plane-net stub that ends on nothing or a plane via with another
  via of its net within 1.2 mm may be taken out (`drop_vias`, `drop_tracks` in routes.json), only when the pins then
  get more escapes and the net is in no more pieces. `EROUTE_ESC_TRIM=0` keeps all planner copper.

Measured on the five bench boards from L0 (no hand copper): the four Opus and Fable boards close to 0 open and
0 DRC errors, loss at most 0.8 % over the old default, loop sums equal; seventh-sonnet does not close, because its
CC protector U505 sits in front of the PD chip's pin row.
When a net stays open, read the last `escapes:` line: a pin "without a site" is a placement fault at that chip.
Move the part in front of the row, then route again; a hand track should be the last resort.

## Planner rules added 2026-12-10

- Late joins (`copper/planner/latejoin.py`, `--latejoin=1` in `PLAN_OPTS`): the pads named under `copper` / `late`
  in the planner constraints (the PD chips' PP5V pin 34 with its capacitor, their second VBUS pin 32) get a checked
  0/45/90 track to the net's planned copper over the top, the inner signal layers and the bottom, with a price on
  the room in front of signal pins so a via wins there. One `late joins` line per net in the `place` output; a pad
  it cannot free is named `boxed in` and left to the router as before.
- The second PACK_P copy on In4 (`BUS4 ... --min_a=2`) runs its bands only between the via groups of terminals that
  carry 2 A or more. The thin arms to capacitors and small loads cut the In4 ground sheet for nothing the solvers
  could see (0.001 and 0.011 W on two bench boards).
- A failing bus-copy step now stops `place` with its error instead of leaving the copy out silently (measured once
  by accident: without the In4 copy the pack net lost 0.15 W more).
- Placement check `HOTFIT` (first capacitor of a converter chip centred on its supply / ground pin pair; `place/pcheck.py`) and the `LOSS` table (`layout.sh loss`).

## What a board pack holds

The kit names no board: every board-specific fact comes from the board pack `boards/<name>/` (all of it is listed,
with defaults, in `docs/board-pack.md`):

- `board.sh`: where the circuit code's `constraints.json` and `netlist.json` are, the hot loops, the plane nets
  (`SOFTNETS`), the switching and quiet net patterns (`QUIET_AGG`, `QUIET_NETS`), and only those copper recipe and
  router values that differ from the defaults (`PLAN_OPTS`, `BUS4`, `BUS4B`, `EROUTE_OPTS_DEFAULT`, ...).
- `template/board.kicad_pcb`, `.kicad_pro`, `.kicad_dru`: the start board and, from them, the **layer stack** (copper
  layers, plane layers = the layers typed `power`, thicknesses), the net classes and the rule values the router,
  cleanup and checks use. 6, 4 and 2 layers route; PD Tap is the 4-layer proof (F, In1 GND, In2 power + signal, B).
- `place_rules.json`, `grade_pairs.json`: placement rules and the grade's proxy pairs.
- optional `coup_groups.json`, `coup_victims.json`, `rubric.json`: the coupling solve's switch groups and victims and
  the rubric's point scales. Without them they are derived from the constraints (switching nets, Kelvin nets,
  converter feedback pins, heat, loop count); Monolith keeps files that reproduce its earlier numbers exactly.
- the hot-loop gate's part limits: `GRADE_LIMITS`, found by default in `designs/<x>/limits` beside the constraints.

`layout.sh init` prints the pack in a line starting `===`, and says so when it is the default pack because
`LAYOUT_BOARD` is not set; a run keeps its pack, and a run of one pack is never reused for another.

# tools/layout: the layout kit

Takes a board from its starting placement to a routed, cleaned and graded KiCad board. One entry point,
`tools/layout/layout.sh`, and four plain-text input files per run. The method is in `skills/` (start with
`skills/layout-flow/SKILL.md`).

## Quick start (Monolith worked example, about 45 min on 4 cores)

```
pip install -r tools/layout/requirements.txt        # host python; KiCad 10 runs in docker (kicad/kicad:10.0)
export LAYOUT_RUNS=$HOME/runs                        # where run folders go (default: ../runs beside the repo)
L=tools/layout/layout.sh
$L init e1 example          # run folder with the example's moves.txt, copper.txt, routes.txt
$L place e1 $LAYOUT_RUNS/e1/moves.txt    # 2-3 min   parts moved, power copper planned: 0.923 W, 0 DRC errors
$L route e1                 # 11-25 min  0 unconnected, 0 DRC errors, 1.144 W with its own copper
$L clean e1                 # 2 min      tracks redrawn at 0/45/90: still 0 / 0, 1.154 W
$L hot e1 cu                # 1 min      hot loops only on the planned copper, no KiCad (grade/hot.sh)
$L grade e1 --hot           # 8-15 min   gate.json, score.json, renders in e1/grade_clean/
```

## Subcommands

| Command | Does | Details |
|---|---|---|
| `init <run> [example dir]` | new run folder for the board pack | `docs/core.md` |
| `place <run> <moves.txt>` | moves, placement check, copper plan, DRC, DC loss, loose-pad check | `docs/core.md` |
| `route <run> [passes] [--keep[=routes.json]] [--no-improve] [--no-quiet]` | Kelvin taps, power pieces, signals, passes with real fills, the improve step (tracks that cut the loaded ground and supply sheets laid again), the quiet step (sense, feedback and I2C nets laid again away from switching copper), stub trim; `LOSS` line: loss against the plan, cuts apart from joins | `docs/core.md` |
| `sites <run> [--trial] [--cu]` | via-site check with the router's rules (1 min, no KiCad): nets with no path, pins whose via sites their neighbours use up | `docs/place.md` |
| `pads`, `win`, `free`, `hcheck`, `pieces`, `prox` | helpers the bench agents wrote for themselves: pad boxes, courtyards in a window, free spots, a clearance pre-check of hand copper, the pieces of an open net, quiet nets beside switching copper | `docs/core.md` |
| `joins <run> [x0 y0 x1 y1]` | dry run of `routes.txt` (4 min, no KiCad): lays the taps and joins, tests every signal net on its own, prints the nets a tap or join shuts in; then the via-site check and a trial route on the planned board | `docs/core.md` |
| `loss <run> [board]` | copper loss per power net beside the lowest a bench board reached (`LOSS_REF` of the board pack); `place` prints it; a marked net is long or narrow because of where its parts sit | `copper/losstab.py` |
| `clean <run>` | shared trace cleanup (`tools/cleanup`) | `docs/core.md` |
| `score <run> [board]`, `status <run>` | DRC and loss with the board's own copper; one line per stage | `docs/core.md` |
| `view <run> x0 y0 x1 y1 [nets]` | picture of a window with net names and open connections | `docs/core.md` |
| `moves <run> [moves.txt]` | placement screen in seconds: moves -> placement, check, picture (no KiCad, no copper) | `docs/place.md` |
| `parts <run> [section \| REF \| --unplaced]` | the schematic for placing: sections, parts, what each pad connects to, what is not placed yet | `docs/place.md` |
| `pinmap <ref>`, `check-place <run>`, `render-place <run>`, `yard`, `loose`, `apply-place` | placement helpers | `docs/place.md` |
| `grade <run or board> [--hot]` | gate, metrics, rubric points, renders | `docs/grade.md` |
| `look <run> [board] [--place] [--check]` | picture review: pictures and packet for a reviewer that did not lay the board out; `--check` turns its findings into a verdict and a to-do list the grade reads | `docs/grade.md` |

## Inputs per run

`moves.txt` (placement), `copper.txt` (hand copper), `routes.txt` (Kelvin taps and joins), optional `plan.env`
(copper recipe overrides). Formats: `skills/layout-power-and-routing/references/file-formats.md` and
`skills/layout-placement/references/tools.md`. Worked examples: `boards/monolith/examples/`.

## Layout of this folder

`layout.sh`, `env.sh` (paths, docker or native KiCad), `place/`, `copper/` (planner and recipe), `route/` (router),
`clean/`, `grade/`, `boards/<name>/` (board pack: template, constraints, recipe, examples).

Two Monolith packs. `boards/monolith-clean` is the clean start: its start board holds only the 44 mechanically fixed
parts, the other 245 are parked east of the outline at 0 degrees (`place/park.py` made it from the hand board), and
a placement names every one of them (`LAYOUT_BOARD=monolith-clean layout.sh init <run>`; a run remembers its pack).
`boards/monolith` starts from the earlier complete hand placement and is for adjusting it; the proofs and worked
examples were made on it. `boards/monolith-clean/examples/team-b` is the same team B board carried over as absolute
moves: it rebuilds pad for pad (0.903 W planned, 0 DRC).

Top side only (owner's rule, 2026-12-07; `place/rules/monolith.json` `top_only`): a movable part on the bottom side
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
two-width result. Measured on two bench boards: loss within 0.005 W, loops and noise unchanged
(`docs/layout-bench/RESULTS.md`).

## What the router is asked to avoid

In the passes the router prices length, vias, bends and the soft pack sheet (`--softpen`): closing every net
comes first. The rest is done after routing, where a route with no better way simply stays: improve (loss), retree (nets with stair steps, several routes or tracks through a hot loop's area drawn again as
one tree, with a price on a bend within 1 mm of the bend before it, `EROUTE_STAIR`, and on the loop areas of every
layer, `--hotpen` in `LOOK_OPTS`)
and quiet (quiet nets away from switching copper). Each of these prices can be switched on in the passes too
(`EROUTE_STAIR_PASSES=1`, `EROUTE_HOTPEN`, `EROUTE_QUIETPEN`); each then left one or two nets open on a bench board. `route/route.sh` has the switches; measured effects
are in `docs/layout-bench/RESULTS.md`.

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

## What is still tied to Monolith

The router's layer stack and rule values (`route/er.py`), the copper planner's options and the In4 bus box, the
placement rules (`place/rules/monolith.json`) and the grading pair list (`grade/monolith_pairs.json`). A second board
needs its own board pack and these four made data-driven.

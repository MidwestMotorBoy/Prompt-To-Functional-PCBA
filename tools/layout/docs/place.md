# tools/layout/place: placement tools

Placement is a text file of moves on the template (hand) board. Everything here runs on the host in seconds, without
KiCad, except `apply-place` and the dump of a board file (KiCad through `kicad_run`, see `env.sh`). Python: numpy,
matplotlib, shapely (`yard` only).

| File | What it does |
|---|---|
| `eplace.py` | moves file -> `placement.json` (+ overlap / off-board / keep-out lines). Called by `layout.sh place`. |
| `plib.py` | geometry library: base dump + placement -> courtyards, pads, nets; turns and flips; `beside` / `row` helpers |
| `pcheck.py` | the placement check (FAIL / WARN lines, `placecheck.json`) |
| `render.py` | placement picture, power-path parts in colour, FAIL parts red |
| `nets.py` | connections of a placement by class (from constraints, budgets, pack, names), worst first; crossings; pin order at chip edges; pictures |
| `pinmap.py` | which pad of a part is on which side, with nets |
| `yard.py` | can planned power copper leak into an escape yard in front of a pin row |
| `loose.py` | power pads off the planned copper although `power_open` is empty (reads the run's dc.json); then the power nets still open, and which of them the planner left to the router on purpose |
| `apply.py` | KiCad python: placement -> board, with flips (same call form as `tools/floorplan/apply_placement.py`) |
| `fpdump.py`, `fromboard.py` | KiCad python: board -> footprint dump; board dump -> placement relative to the template |
| `parts.py` | the schematic for placing: sections and parts, per-pad neighbours, served pins, hot loops, what is still unplaced (`layout.sh parts`) |
| `park.py` | clean start: a placement that parks every movable part beside the board at 0 degrees (apply with `apply.py` to make a pack's start board) |
| `tomoves.py` | placement file -> absolute moves file (with `fromboard.py`: carry a placement to another start board) |
| `place.sh` | the subcommands below; `pinmap.sh`, `check-place.sh`, ... are one-line wrappers so `layout.sh` finds them |
| `boards/<pack>/place_rules.json` | board placement rules (the pack's; Monolith: `boards/monolith/place_rules.json`): fixed parts, port twin offset, power parts, the `near` list, check limits |
| `common.sh` | `place_base` (template dump, cached in `$RUNS/_base/`), `place_dump` |

Base dump: the run's `base.e.json` (made by `layout.sh init`) when the run has one, else `$RUNS/_base/<board>.place.json`
(made once from `$BOARD_TEMPLATE_DIR/board.kicad_pcb`). Rules: `$PLACE_RULES`, else `$BOARD/place_rules.json`, else
the pack's `place_rules.json` (`PLACE_RULES`). Hot loops, served pins, pin names: `$BOARD_CONSTRAINTS`; values: `$BOARD_NETLIST`.

## Subcommands (through `layout.sh`; each writes into `$RUNS/<run>/`)

```
layout.sh pinmap <REF|glob...> [run]       # pads by side with nets, in <run>'s placement (else the template)
layout.sh check-place <run|board.kicad_pcb> [--refs=U401,U403]
                                           # -> placecheck.txt / placecheck.json; prints FAIL lines, 15 WARN lines,
                                           #    and 'PLACECHECK fail n warn m | ...' (PLACE_WARN_LINES=N for more).
                                           #    WALLED and FRONT print as one count line each when there are 10 or
                                           #    more of the kind (PLACE_FEW=N moves the limit); the lines stay in
                                           #    placecheck.txt
layout.sh nets <run> [REF | x0 y0 x1 y1]      # connections as text and pictures: <run>/nets.txt, nets_all.txt, nets.png, nets_<chip>.png
layout.sh render-place <run|board.kicad_pcb> [--window=x0,y0,x1,y1] [--out=file.png]
                                           # -> place.png (window: place_<x0>_<y0>_<x1>_<y1>.png); runs the check first
layout.sh yard <run> x0,y0,x1,y1 [--side=F] [--png=out.png]
layout.sh loose <run>                      # after layout.sh place (needs dc.json / cu.dc.json)
layout.sh apply-place <run>                # placement.json -> bare.kicad_pcb (moved, flipped, copper stripped)
bash place/place.sh moves <run> <moves.txt> # moves -> placement.json only (layout.sh place does this and more)
```
For a board file the outputs go beside it: `<name>.placecheck.*`, `<name>.place.png`, `<name>.placement.json`.

## Moves file (team E's format, extended; old files work unchanged)

```
REF x y [rN] [B|F]          origin at x, y; rN = N degrees from the template orientation; B/F = bottom/top (flip)
REF +dx -dy [rN]            shift from the TEMPLATE spot (a sign on both numbers)
REF1,REF2 +dx +dy           shift a group (globs work: C45*)
REF @OTHER +dx +dy [rN]     at OTHER's current origin plus an offset
nudge REFS dx dy            shift from where the part is NOW
twin REFS [dx dy]           Port 2 copy: R424 -> R524 at R424's spot + the rules' port offset (-23.02577, +0.006368),
                            same turn and side ('mirror' is the same word)
beside REF TARGET SIDE [gap] [rN] [pad=N] [shift=S]
                            REF on side N/E/S/W of TARGET (a part, or a pin 'U401.38': REF's pad on that net lines up
                            with the pin); courtyards gap mm apart (default 0.15); no rN = best of the four turns
row REF1,REF2,... START SIDE [gap] [rN]
```
Lines run in order. Turns: one quarter turn maps a local offset (lx, ly) to (-ly, lx), y down (90 = clockwise as
drawn). A flip mirrors local x first, then turns. `placement.json` holds only parts that differ from the template:
`[x, y, turn]`, or `[x, y, turn, "B"]` when the side changed.

## The check (`pcheck.py`)

FAIL: `BOTTOM` (rules `top_only`: a movable part on the bottom side; `layout.sh place` plans no copper), `UNPLACED` (clean start:
parts still parked beside the board), `HOLE` (a moved part's pad within `hole_clear_mm`, 0.2, of a drilled pad of
another part on another net: tooling holes and wire pads outside a courtyard), `SPACING` (two pads of different nets closer than
their net classes ask for, read from the template's `.kicad_pro` / `.kicad_dru` by `tools/copper/clearance.py`: the pairs KiCad's DRC
reports as clearance errors after `layout.sh place`), `OVERLAP` (courtyards on one side, > 0.06 mm both ways, at least one part moved; the template's own 24 are
counted apart), `OFFBOARD` (outline polygon), `KEEPOUT`, `FIXED`, `HOTCAP` (first capacitor of each hot loop: supply
and return pads within 1.5 mm of the switch pads, same side), `FAR` (rules `near`: PD chip within 11 mm of its USB-C
connector, 5 V buck within 8 mm of its connector or PD chip, FETs within 3 mm of the inductor, shunts, charger, pack
parts; courtyard gaps). WARN: `NOVIA` (fine-pitch pin whose net leaves, or GND/3V3 pin not on the exposed pad, with
no own via spot within 1.6 mm: clear of pads by 0.45/2 + 0.15, out of courtyards and of other pins' 0.7 mm access
strips, one spot per pin), `WALLED` (no 1 mm straight escape past other nets' pads), `FRONT` (a two-pad part within
1 mm in front of a pin row on none of the faced pins' nets), `DECAP` (served decoupling capacitor, other pad on a plane or
return net, beyond 2 / 4 / 10 mm for <= 1 uF / <= 10 uF / larger; not a filter capacitor on a net declared `sensitive`), `SERVE` (any other served part beyond
`serve_other_mm`, 3). `HOTCAP` for a switch of several parts (switch_pins a path, `tools/floorplan/hotpath.py`):
supply pad to the first pin as above, return pad to the last pin a WARN beyond `hot_cap_ret_mm` (6) on a plane net. Info: twin count, parts on the bottom, the near gaps (in the JSON).
The examples older than the top-side-only rule carry `ALLOW_BOTTOM=1` in their `plan.env` so that `place` still builds them; never set it on new work.
`place` also stops on an `OVERLAP` line before it plans copper (`ALLOW_OVERLAP=1` in `plan.env` lets it through).

Reference numbers (`PLACECHECK` line):

| Placement | fail | warn | notes |
|---|---|---|---|
| template (hand) | 4: HOTCAP C206, C546; FAR U404 27.3 mm, U504 34.5 mm | 87 (WALLED 61, FRONT 15, DECAP 11) | |
| team E moves (`examples/team-e`, full repository only) | 4: same | 64 | E kept the hand bucks (graded 10/15 for placement) |
| team B r5 (`examples/team-b`) | 1: BOTTOM (18 parts; 0 before the top-side-only rule) | 63 (WALLED 50, FRONT 11, DECAP 2) | 33 twins written as `twin` lines |

## Worked examples (`boards/monolith/examples/`, full repository only; a clean-start checkout has none)

- `team-e/moves.txt` (the routing example): 27 moves on the hand board.
- `team-b/moves.txt`: team B's best placement (layout-team-B `docs/layout-teams/B/best_placement.json` = r5), 244 parts,
  18 flipped to the bottom, Port 2 twins as `twin` lines. `eplace.py` reproduces B's file to 1e-6 mm; KiCad
  (`apply.py`) lands every pad and courtyard where `plib.py` computes them (0 mismatches). Shared scorecard on it
  (`tools/score/score_board.sh <out> bare.kicad_pcb --no-hot --route=0`, the board from `apply-place`, 6.6 min):
  loss 1.124 W, power_open only GND at J301/J302, DRC 0, blocked edges 21 of 436 -- identical to B's own screen of r5
  (`runs/p2a-r5src`). Through the kit's copper recipe see item 4 below.

## Via sites (`layout.sh sites <run> [--trial] [--cu] [--jobs=N]`, `place/sites.py`)

The placement check above works on boxes. `sites` lays the placement on the board as pads only and asks the
router's own masks (`route/er.py`: 0.15 mm to every pad on every layer, 0.25 mm to the edge, drilled pads and
holes, keep-outs, via 0.45/0.3). About 1 min on 4 cores, no KiCad. `layout.sh place` runs it after the placement
check; `layout.sh joins` runs it with `--cu` on the planned board, where planned and hand copper count too.

- `FAIL SHUTIN <net>`: routed on its own on the bare board the net has no path. No routing order fixes it. The
  line names the pad with no via site in reach and what blocks the cells its track can reach (percent per blocker,
  overlapping), plus the distance to the board edge or to a drilled pad when that is close.
- `WARN NOSITE <pin>`: every net is routed on its own; each via such a route uses within 2 mm of a pad counts as
  that pin's need for a site. Sites are then handed out one per pin (fewest choices first, 0.6 mm apart): a pin left
  without one shares a gap with more pins than the gap has room for.
- `--trial`: all signal nets one after another with a small rip-up budget (2 more minutes). `WARN BOXED <net> ...
  in its way: A, B`: where routing order will decide. Both passing bench placements of December still show 4 to 8.
- Power and pour nets are not routed here (nor by `layout.sh block`): the summary names them. A net under 1 A that the
  copper planner leaves to the router needs its lane checked by eye.
- Output: `<run>/sites.txt`, `sites.json` (every pin's site). Summary line `SITES fail n warn m | ...`.

Test: a placement that passed the December bench, with one of its own fixes taken back (a column of filter
resistors moved to 0.6 mm from the board edge), gives three `SHUTIN` lines, the three nets that placement's first
route had left open; the passing placement gives none.

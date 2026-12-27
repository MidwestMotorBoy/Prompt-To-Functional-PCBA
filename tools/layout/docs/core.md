# tools/layout: core, power copper, routing, cleanup

One entry point: `tools/layout/layout.sh <subcommand> <run> ...`. A run is the folder `$RUNS/<run>` (or any path with
a `/`). Every subcommand writes only into the run folder and ends with a one-line summary and the minutes it took.

## Environment (`env.sh`)

| Variable | Default | Meaning |
|---|---|---|
| `REPO` | two folders above `tools/layout` | repository root (shared tools under `tools/`) |
| `RUNS` | `$LAYOUT_RUNS`, else `$REPO/../runs` | where run folders go |
| `KICAD_MODE` | `docker` | `docker`: image `$KICAD_IMAGE` (default `kicad/kicad:10.0`), run folder mounted at `/w`. `native`: `kicad-cli` and a python that imports `pcbnew` on PATH (`KICAD_PY`) |
| `BOARD` | `$LAYOUT/boards/$LAYOUT_BOARD`, else the run's own pack, else `boards/default.txt` (said in a `===` line) | board pack; its `board.sh` is sourced, then the pack defaults (`docs/board-pack.md`) |

`kicad.sh <dir> "<command>"` runs one command with KiCad's python / kicad-cli in `<dir>` (used by the python tools).
`tools/cleanup/clean_board.sh` is called as is and always uses docker.
Host python needs numpy, scipy, shapely 2, numba, pillow (`requirements.txt`).

## Board pack (`boards/<name>/board.sh`)

Everything board-specific. Each value can be overridden from the environment. The full list with the defaults a
pack gets when it leaves a value out, and the checklist for a new board: `docs/board-pack.md`.

| Variable | Monolith value | Used by |
|---|---|---|
| `BOARD_TEMPLATE_DIR` | `tools/score/template` | template `board.kicad_pcb/.kicad_pro/.kicad_dru` (start placement, net classes, DRC rules) |
| `BOARD_CONSTRAINTS` | `tools/floorplan/example/monolith/constraints.json` | terminals and currents: DC loss, power pass terminals, hot loops |
| `BOARD_NETLIST`, `HOT_LOOPS` | netlist.json; 7 loops `;`-separated | grading |
| `SOFTNETS` | `GND,PACK_P,3V3` | plane / soft-pour nets (router `er.py`, `etidy.py`, `eview.py` via `LAYOUT_SOFTNETS`) |
| `ROUTE_SKIP` | `^(GND|PACK_P|3V3)$` | nets left out of route pass 1 |
| `NET_AT_FMT` | `/USB Port %s/%s` | short names `NAME@N` in copper.txt / routes.txt |
| `PLANNER`, `PLAN_C`, `PLAN_OPTS` | planner P, `constraints_plan.json`, rule switches | power copper plan |
| `BUS4`, `BUS4B` | `--net=PACK_P --from=In2.Cu --layer=In4.Cu` strip+copy with box `88,100,122,140`; soft GND fill on B.Cu | extra copper steps (`copper/planner/bus4.py`) |
| `EROUTE_OPTS_DEFAULT` | `--softpen=PACK_P:2:1.0 --w=0.15 --neck=0.15` | router options for every pass, one signal width (override with `EROUTE_OPTS`) |
| `POWER_OPEN_OK` | `GND 3V3` | power nets (short names) that may stay in `power_open` after the copper plan; any other open power net gets `WARN POWEROPEN` from `place` / `loss` |
| `QUIET_AGG`, `QUIET_NETS` | switch-node and quiet net patterns | the quiet step after routing (and `EROUTE_QUIETPEN` in the passes, off by default) |
| `LOOK_OPTS` | `--hotpen=6` | retree and quiet steps: price on every hot loop's area (`hot_loops` in `BOARD_CONSTRAINTS`) |
| `BOARD_EXAMPLE` | `$BOARD/examples/team-e` | worked example for `init <run> example` (moves.txt, copper.txt, routes.txt); the folder is in the full repository only, a clean-start checkout has none |

A new board: `docs/board-pack.md` (checklist at the end). `boards/pdtap` is a pack of data only: its `board.sh` sets
six values.

## Subcommands

| Command | Does | Writes | Time (Monolith, 4 cores) |
|---|---|---|---|
| `init <run> [example\|dir]` | records the board pack, dumps the template board (`base.e.json`, the reference for moves); copies moves/copper/routes.txt from the example | `board.path`, `base.*` | 2 s |
| `fork <old run> <new run>` | a new run from an old one's text inputs and nothing else: `moves.txt`, `copper.txt`, `routes.txt`, `route_plan.txt`, `plan.env` (a path into the old run folder inside it is rewritten to the new one; `$PWD/...` needs nothing), `constraints_plan*.json`, `route_env.sh`, `board.path`, and the old run's `rt.routes.json` (else its newest `r<i>.routes.json`) as `keep_<old>.routes.json` for `route <new> --keep=`. Refuses a new run that already has a `moves.txt`. Then `moves <new>`, `place <new> <new run>/moves.txt` | the files named | 1 s |
| `place <run> <moves.txt> [--copper=F] [--routes=F]` | `eplace.py` (moves -> `placement.json`, overlap check) -> `copper/plan.sh` (bare board, planner, BUS4, hand copper, write) -> `copper/score.sh cu` (DRC, DC loss, F/B pictures) -> `cu.e.json` + `terms.json`. copper.txt/routes.txt default to the files beside moves.txt (empty if none) and are copied into the run | `placement.json`, `bare.*`, `spec.json`, `cu.kicad_pcb`, `cu.score.json`, `cu.F.png`, `cu.B.png`, `cu.e.json`, `terms.json`, `plan.log` | 2.3 min |
| `joins <run> [x0 y0 x1 y1]` | dry run of `routes.txt` on `cu`: `eroute.py --taps= --alone --noapply` lays the taps and joins, then routes every signal net on its own (no rip-up) and prints `SHUT IN` for each net with no path, with the tap or join whose lifting opens it; then `sites --cu --trial` (via sites and a trial route of the signals on the planned board; `JOINS_TRIAL=0` leaves the trial out); about 4 min, no KiCad | `joins.log`, `jn.routes.json`, `joins.png` |
| `route <run> [last pass] [--keep[=routes.json] [--drop=NET,NET]] [--no-improve] [--no-quiet] [--no-retree] [--no-rrr] [--no-esc]` | `route/route.sh` (a `route_env.sh` in the run folder is sourced first, after the board pack, so its QUIET_NETS / EROUTE_* settings apply; the line `route_env.sh applied: ...` names them): pass 1 taps + power + signals, passes 2.. everything with real fills (default up to 4, stops at 0 unconnected; `--reopen` pulls joins KiCad reports open), the improve step (`eroute.py --improve` with `--flow=cu.jmap.npz`: routes that cut most across the planned current are laid again one at a time, with `IMPROVE_OPTS` of the board pack after `EROUTE_OPTS`; a new route must leave every pour it crosses whole, a parted plane sheet is joined again; taken only when KiCad finds the board no worse), the quiet step (`eroute.py --quiet=QUIET_AGG;;QUIET_NETS`, two regular expressions of the board pack: quiet nets laid again with a price near switching copper, taken under the same rule), `etidy.py`, `eapply.sh` -> `rt`; then scored with its own copper. `--keep`: the routes of this run's last result (or of the named `rt.routes.json`) that are still legal and still join their net are laid again first. In every pass, nets still open after rip-up go to the rip-up loop (`EROUTE_RRR`, `--no-rrr` turns it off) and then to escapes for their fine-pitch pins (`EROUTE_ESC`, `--no-esc`); see README "Route closure" | `r<i>.*`, `route<i>.log`, `ri.*`, `improve.log`, `rt.kicad_pcb`, `rt.drc.json`, `rt.e.json`, `rt.score.json`, `rt.F.png`, `rt.B.png` | 12-40 min on the worked example; 50 min to 2 h on a clean-start placement (tenth bench run: 131 min) |
| `route <run> [last pass] [--keep[=routes.json] [--drop=NET,NET]] [--no-improve] [--no-quiet] [--no-retree] [--no-rrr] [--no-esc]` | `route/route.sh`: pass 1 taps + power + signals, passes 2.. everything with real fills (default up to 4, stops at 0 unconnected; `--reopen` pulls joins KiCad reports open), the improve step (`eroute.py --improve` with `--flow=cu.jmap.npz`: routes that cut most across the planned current are laid again one at a time, with `IMPROVE_OPTS` of the board pack after `EROUTE_OPTS`; a new route must leave every pour it crosses whole, a parted plane sheet is joined again; taken only when KiCad finds the board no worse), the quiet step (`eroute.py --quiet=QUIET_AGG;;QUIET_NETS`, two regular expressions of the board pack: quiet nets laid again with a price near switching copper, taken under the same rule), `etidy.py`, `eapply.sh` -> `rt`; then scored with its own copper. `--keep`: the routes of this run's last result (or of the named `rt.routes.json`) that are still legal and still join their net are laid again first. In every pass, nets still open after rip-up go to the rip-up loop (`EROUTE_RRR`, `--no-rrr` turns it off) and then to escapes for their fine-pitch pins (`EROUTE_ESC`, `--no-esc`); see README "Route closure" | `r<i>.*`, `route<i>.log`, `ri.*`, `improve.log`, `rt.kicad_pcb`, `rt.drc.json`, `rt.e.json`, `rt.score.json`, `rt.F.png`, `rt.B.png` | 5-45 min |
| `pns <run> [board]` | `pns/pns.sh`, opt-in: KiCad's push-and-shove router (live pcbnew in docker on a host Xvfb, IPC API, `pns/pns_close.py`) on the open signal connections of `<board>` (default `rt`): Walk around session, then Shove for what is left, then a via session (`pns/vsites.py`: via sites next to each boxed pad from the kit router's rules and escape search, reach of the far end by the router's search; stub + via over the API, then Shift+F from the via, then the router's path with its middle left for PNS (`PNS_VIA_GAP` 0.8,0.5), then the router's whole path (`PNS_VIA_KIT`); hot loops checked per kept via change; `NOSITE ... needs placement change near REF` / `FENCED ... the routes of <nets>` lines for pads it cannot serve); signal classes at `PNS_W` (0.15 mm) in a `.kicad_pro` copy; each change saved, refilled the kit's way (pcbnew python ZONE_FILLER, not the GUI's refill), then kept only if no power/plane copper moved, kicad-cli DRC finds fewer opens and no grown error or warning type, and loss <= routed loss + `PNS_LOSS_TOL` (1 %); then score and hot loops (any loop up, more than `PNS_HOT_TOL` 0.005 nH, drops the last closed net and runs again). `ROUTE_PNS=1` runs it at the end of `route`. Setup `pns/setup.sh` (kicad-python 0.9.3, python-xlib in `~/.cache/layout-pns/venv`) | `pns/` (work board, per-session DRC, `walk.json`, `shove.json`, `via.json`, `vsites.txt`/`vsites.json`, `rejected/`, `pns.log`), `pn.kicad_pcb`, `pn.score.json`, `pn.pns.json`, `hot_pn/` | 35 s per connection tried + 40 s per pcbnew start + 1 min hot; via session 1.5-3 min per connection |
| `clean <run> [board]` | `clean/clean.sh` (board default: `pn` when it is newer than `rt`, else `rt`): `tools/cleanup/clean_board.sh` on `rt.kicad_pcb` with the template rules, then scored | `clean/` (report, DRC before/after, log), `clean.kicad_pcb`, `clean.e.json`, `clean.score.json` | 3-6 min |
| `score <run> [board]` | DRC + DC loss with the board's own copper (no re-plan) | `<board>.score.json`, `.dc.json`, `.drc.json` | 25 s |
| `view <run> x0 y0 x1 y1 [nets] [--board=B] [--layers=F,In2,B] [--scale=N]` (default: every layer that is not a plane) | `eview.py` crop: pours, pads with numbers, tracks by layer, part refs, net names, open connections from DRC; `nets` = comma list of substrings to label/highlight | `view_<board>_<x0>_<y0>.png` | 2 s |
| `status <run>` | one line per scored stage and per route pass | | |

Helpers (from the bench agents' own scripts, `helpers/`): `pads <run> REF...`, `win <run> x0 y0 x1 y1`,
`free <run> W H [x0 y0 x1 y1] [REF,..]` read the placement; `hcheck <run> [copper.txt]` tests hand tracks and vias
against `cu.e.json` (the board of the last `place`) before a rebuild: it first applies the file's `drop`, `dropz`,
`unvia` lines as `ecopper.py` does, measures to the pads' real outlines, and uses the net class clearances of the
run's `cu.kicad_pro` and the net class clearance rules of `cu.kicad_dru` (Monolith: 0.15 mm, 0.25 mm HighCurrent
to small-signal tracks and vias), which it prints;
`pair <run> <spec> [--write] [--tune]` draws a differential pair from its centre line (`helpers/pairdraw.py`, spec lines `pair P N from=REF.p/REF.n to=REF.p/REF.n [w= gap= chamfer= stitch=0] LAYER x,y ... [LAYER x,y ...]`): both lines at the class width and gap, a via pair at each layer change, vias at an end off the pads' layer, the staggered crossover vias when the pads come in the mirror order of the lines, ground stitch vias, optional skew bumps; it writes the pair's block into copper.txt between `# pairdraw P/N` markers and reports lengths, skew and vias (run `hcheck` after it);
`viapad <run> [REF ...]` lists vias whose hole sits in a small SMD pad (they drain the solder); the planner step `copper/viaout.py` moves the planner's beside the pad on every board, with the board's own clearances (`SPEC_STEPS=` in a pack or plan.env turns it off; `VIAOUT_AVOID=<routes.json>` keeps clear of routes to be kept; what it prints under `no_room` or `hand_copper` is yours to fix in copper.txt with `unvia` and `via`);
`pieces <run> NET... [--board=B]` lists the pieces of a net on a routed board; `prox <run> VICTIM AGGR,AGGR [gap]
[--board=B]` lists where a net runs within `gap` mm of the named nets' copper.

After `route` and `clean` a `LOSS` line (`copper/losscmp.py`) splits routed loss minus planned loss into what
tracks and via holes took out of planned copper and what the router's joins of nets the plan left open cost.
`--keep --drop=NET,NET` throws the kept routes of those nets away (names as in copper.txt; a name that fits no net
stops the run before anything is removed) and routes them afresh.
`--keep` prints `not kept, routed again: NET (reason)` for every net that lost a route of the file. Tracks start
and end inside copper (two cells from a pad's rim where the pad is that wide; `EROUTE_INNER_ENDS=0` for the old
rim ends). `route/edump.py` sorts zones, tracks and vias: KiCad returns them in the order of their random ids, and
the router's result depends on that order.

Coupled pairs: pass 1 lays each differential pair of a non-standard net class (`_P`/`_N`, `+`/`-`, `DP`/`DM` names)
as a coupled run at the class width and gap, after taps and power and before signals (`route/pairs.py`, pinned, locked
in `rt`). `EROUTE_PAIRS=0` turns it off, `EROUTE_PAIRS=P:N,...` names pairs. `route/pairdrc.py <board>` runs KiCad's
pair gap, uncoupled length and skew checks on a renamed copy. See README "Differential pairs".

Route environment: `IMPROVE=0|1|2` (improve rounds, default 1), `QUIET=0` (no quiet step), `FLOW=K:CAP:KVIA:PAR` (prices of the improve step,
default 10:60:30:0.25), `FLOW_FROM_START=1` (price the planned current in every pass), `KEEP=<routes.json|1>`.
`place` writes `cu.jmap.npz` (`tools/copper/dc_score.py --jmap`): per power net and layer the planned current per
mm of width, in x and in y; the improve step needs it.

Latest board of a run (used by `view`/`score` without `--board`): `clean` > `pn` > `rt` > `cu` > `bare` (`grade`, `hot`, `look`: `clean` > `pn` > `rt` > `cu`).
Unknown subcommands go to `{grade,place}/<name>.sh` (grade, pinmap, render-place).

After `place` (and `loss <run> [board]`) the LOSS table ends with one `WARN POWEROPEN` line per power net left open
other than the pack's `POWER_OPEN_OK` nets (Monolith `GND 3V3`): the open part's pads, the source's pads, the island.
On the planned board that net needs hand copper before routing (the router would close it with a 0.15 mm track).

`<run>.score.json` keys: `loss_W` (DC loss, all power nets), `power_open` (net -> parts the copper leaves
unjoined; `3V3: [L201]` is a known scorecard false alarm, KiCad shows it connected), `drc_errors`,
`drc_error_types`, `drc_warnings`, `unconnected`.

## File formats (run folder, edit these; each line keeps its reason as a `#` comment)

**moves.txt** (eplace.py; see docs/place.md): `REF x y [rN]`, `REF +dx -dy`,
`REF1,REF2 +dx +dy`, `REF @OTHER +dx +dy [rN]`. Rotation is relative to the template board.

**copper.txt** (hand copper, `copper/ecopper.py`, applied after the planner and before `write_copper.py`):

```
zone  NET LAYER PRIO  x,y x,y x,y ...      pour outline (KiCad fills it with clearances)
box   NET LAYER PRIO  x0,y0,x1,y1          rectangle pour
track NET LAYER W     x,y x,y ...          hard track (pinned; the router routes round it)
via   NET x,y [x,y ...]                    0.45/0.3 through via
drop  NET LAYER|*  x0,y0,x1,y1             remove the planner's tracks of NET touching the box AND its vias inside
                                           the box (on every layer: LAYER picks tracks and pours only); zones clipped
dropz NET LAYER|*  x0,y0,x1,y1             same, but the planner's vias stay (the pads they feed stay joined)
unvia NET x,y ...                          remove the planner via at the point (one a hand via replaces)
shift dx dy                                add to every coordinate below (shift 0 0 ends it): mirrored ports
```

NET: full name (spaces allowed, with or without quotes) or the end of it; `NAME@N` = `printf(NET_AT_FMT, N, NAME)`. Planner tracks of other nets crossing a
hand zone on its layer are removed (the router reconnects them). Priority 40+ beats planner pours. `drop`, `dropz`
and `unvia` remove planner and bus-copy copper only, never the tracks and vias of the same file. Hand tracks and vias are
written locked: `clean` leaves every chain that holds one as drawn and still cleans the net's other chains.

**route_plan.txt** (optional, beside moves.txt): net order, preferred layers, corridors and boxes to avoid, as prices for the
router, never blocks; syntax in `route/eplan.py`. Plans written net by net by an agent routed no better than none on the test
boards; use it for one net you can name a reason for. `pns` does not read it, and picks its own via sites with the board
clearance only (a class that asks for more is left to the DRC).

**routes.txt** (router pre-pass, `eroute.py --taps=`):

```
NET x,y REF.PAD [layers]   Kelvin tap: thin track from the pad to the tap via at x,y (put the via in copper.txt),
                           arriving on an inner layer, every other piece of its own net treated as an obstacle; pinned;
                           a 0.52 mm pour void (rule area, all layers) is written round each tap via
join NET x,y LAYERS W      join the piece with copper at x,y to the rest of its net on those layer indices, width W
void x,y [r]               extra pour void (default r 0.52 mm) round a hand tap via
shift dx dy                add dx, dy to every x,y on the lines below; `shift 0 0` ends it
```

Layers: an index into the board's own stack (0 = F.Cu, last = B.Cu; Monolith 0 F, 1 In1, 2 In2, 3 In3, 4 In4, 5 B) or a
name (`F`, `In2`, `B.Cu`). The router routes every layer that is not a plane (Monolith 0,2,3,5; PD Tap F, In2, B);
a tap's default arrival layer is the last inner routing layer (`docs/board-pack.md`, Stack).

**routes.json** (router output, `eapply.py` input): `{"routes": [{"net", "items": [["T", L, ax, ay, bx, by, w] |
["V", -1, x, y, size, drill]], "meta": {"tap"|"pin"|"esc"|...}}], "voids": [{"x","y","r"}]}`, and with escapes on:
`"escapes"` (reserved escapes per net, kept by the next pass), `"drop_vias"` / `"drop_tracks"` (planner copper taken
out for escapes; `eapply.py` removes it from the board).

**terms.json** (from `place`): power/return net -> terminals `{ref, pads, kind, current_a}`; the power pass joins
pieces holding these pads with 0.4 mm (<= 1 A), 0.8 mm (<= 2 A) or 1.2 mm tracks, widest current first, pinned.

## Lower-level tools (route/, copper/)

| Tool | Use |
|---|---|
| `route/eroute.py <dir> <base> <out> [--taps= --power --routes= --fills= --reopen= --keep= --only= --skip= --softpen=NET:L:PRICE,... --flow=FILE[:K:CAP:KVIA:PAR] --improve --pin --rips= --layers=]` | one router pass (see its docstring) |
| `route/er.py` | router core (grid 0.05 mm, exact clearances, pour crossing price, pin access price) |
| `route/etidy.py base.e.json routed.e.json routes.json out.routes.json` | trim rip-up stubs and dead vias |
| `route/eapply.sh <dir> <base> <routes.json> <out>` | routes -> board, refill, DRC, dump |
| `route/edump.py` (KiCad python) | exact board geometry dump used by router and viewer |
| `route/eview.py <e.json> <png> [x0,y0,x1,y1] [px/mm] [--drc= --routes= --layers= --nets= --fill=B]` | picture |
| `route/edbg.py <dir> <board> <net> <png> [window] [px/mm] [--routes= --layer=]` | why a net cannot route: legal cells, blockers, via sites |
| `copper/plan.sh <run>`, `copper/score.sh <dir> <name> [--render]` | the copper and scoring halves of `place` |
| `copper/planner/plan_copper_p.py` (+ `_a`, `_f`), `bus4.py`, `straps.py`, `split_spec.py` | planner P and copper steps |

## A board with more than one clearance (high voltage)

When some pair of nets needs more than the Default clearance (beyond the HighCurrent-to-signal rule), the copper planner,
the router with all its steps, the via-site check, the cleanup and `hcheck` keep every pair's own clearance, pads, vias
and refilled pours included. The values come from the net classes of the `.kicad_pro` and the clearance rules of the
`.kicad_dru`, read the way KiCad reads them by `tools/copper/clearance.py` (`python3 tools/copper/clearance.py <run>/cu
<run>/cu.e.json` prints them); the logs say `clearances by net class: ...`. Rule conditions on net classes, nets, net
names and item types are understood. One that depends on anything else (an area, a footprint) is not held and is named
in that line; a rule for some layers is held on all. A board with one clearance takes none of this path.
Creepage, slots and a net's voltage are not looked at: the classes and rules have to state the distances.

## A large board, or a board whose copper is mostly given (`route/eroute.py` used directly)

For a board with no pack that is already routed, the router is run by hand on the board as it stands: every track,
via and pour of the base board is fixed copper, `--only` / `--skip` pick the nets, each result is applied with
`eapply.sh` and becomes the next base. Switches for that case (all off by default; the default flow is unchanged):

| Variable | Does |
|---|---|
| `EROUTE_G=0.08` | grid in mm (default 0.05). The stores take about 90 bytes per cell and layer: a 250 x 250 mm six-layer board needs 14 GB at 0.05 and 6 GB at 0.08. The raster margins grow with the grid |
| `EROUTE_ASTAR=1` | A* search (octile distance to the targets' box) instead of plain Dijkstra: same cheapest path, far fewer cells visited on long connections. `EROUTE_MAXN=60000000` raises the cells one search may visit (6 M by default, too few for a 150 mm connection) |
| `EROUTE_CLASS_CLR=0` | switches the clearances by net pair off (they are on by themselves, see below) |
| `EROUTE_POWER_W="1:0.4,2:0.8,4:1.4,8:2.0,1e9:2.6"` | widths of the power pass by current (default 0.4 / 0.8 / 1.2 mm). A width above 1.2 mm also needs `EROUTE_DMAX` (at least half the width plus the largest clearance plus 0.06: 1.4 for 2.0 mm; 1.6 for 2.6 mm with the 0.15 clearance, a board with several clearances raises it by itself to what a 1.2 mm track needs): the distance stores see only that far, and `connect()` refuses a width they cannot check |
| `EROUTE_POWER_LCOST="3,9,6,9,6,1"` | price per layer for the power pass (here: bottom first, so wide joins do not wall in pins on the component side) |
| `PLANE_LAYERS=In1.Cu,In3.Cu` | plane layers when the board's layer table types every layer `signal` |
| `EROUTE_POWER_VIAS=1` | after the power pass, put parallel vias beside every via of a power join of 1.4 mm or wider (`route/evias.py`: one 0.45/0.3 via per 1.5 A, at most 8, only inside the copper both layers' tracks share). It prints the joins that stay short and the joins whose copper necks at the via. The same file runs alone on a routes file: `evias.py base.e.json routes.json out.routes.json [--min-w --amps-per-via --max]` |

The rip-up loop stops after two rounds in which it finds no loose route to pull (everything in the way is fixed copper).
`EROUTE_STOPFILE=<path>`: touch that file and the pass ends between two nets, keeps and writes what is routed and
skips the second-chance steps. Without it a pass can grind an hour on its last few nets; stop it, look at what is
open and fix the cause (usually room at a pin).

What went wrong on a 250 mm, 600-part board routed this way from its placement, and what to do:

- `EROUTE_G` and `EROUTE_DMAX` are compiled into the cached numba code. `er.py` now keeps one cache folder per pair
  (`~/.cache/layout-numba/g<G>_d<DMAX>`). Before that fix a run with another grid reused code with the old grid: fixed
  tracks were painted at the wrong scale, pieces never merged and the power pass laid the same join again and again.
  If a power pass prints the same "piece joined" line twice, suspect a stale cache.
- Order: hand copper at the converters and Kelvin taps first, then the short local nets (`--only` on the nets whose
  pads span a few mm, `--pin`), then power. Power laid first on the component side walls in two-pad local nets and
  SMD relay pads; the rip-up loop cannot pull power joins that an earlier run applied (they are fixed copper by
  then). Run power and signals in one `eroute.py` call (`--power=terms.json` without `--only`) when the rip-up loop
  must be able to move a power join.
- The power pass joins two layers with one via whatever the width; use `EROUTE_POWER_VIAS=1` and read its list.
- A clearance rule that holds only inside rule areas (a `.kicad_dru` rule with `intersectsArea`) is not seen: the
  router keeps the class clearance there and KiCad reports a few tracks some microns short. Narrow those tracks
  afterwards, or give the nets a class with the larger clearance for the routing run only.
- A connection of a plane net (a pad that needs a via to its plane) takes far longer than a signal on a board this
  size (about 45 s each: every connect masks the whole net's window); put the plane vias in or beside the pads by
  script before the router runs: `route/etaps.py base.e.json out.routes.json GND,+3V3` (about 490 pads in 10 s).
- Order that closed the same board placed from scratch with no open net: hand copper at the converters, short local
  nets (pads within 7 mm, power nets left out), `etaps.py`, power and signals in one call, then one call on a plane
  net that still has pour islands. With fan-out room at the fine-pitch chips the pass ends by itself in about 25 min.
- Fan-out room is a placement matter: support parts packed against a fine-pitch chip left pins the router could
  not reach in any order. Keeping them 0.5 to 1.4 mm further out (more for more pins per side) closed every net.
- After placing a converter by script, check each capacitor's pads against the pins they serve, not its centre:
  input and boot capacitors that sat mirrored gave 2.3 and 4.3 nH hot loops; turned round, 0.55 and 0.61 nH.
- `clean_board.sh` redraws a power net whose class is Default at the signal width (wide tracks became 0.2 mm).
  Look at the cleaned board's pictures and take those nets from the board before cleanup. Not fixed in the kit.
- `kicad-cli pcb drc` lists at most 499 unconnected items: a board with more open connections shows 499.

Gaps seen on that board that the kit does not close yet:

- There is no entry point for "finish this routed board": `layout.sh` needs a pack and a run, so the steps above are
  run by hand (`edump`, `eroute.py`, `eapply.sh`).
- One `eroute.py` call lays one signal width; nets that need 0.8 mm or 2 mm outside the power pass take a call each.
- No via-in-pad option: a pad with no room for a via beside it has to be done by hand.
- The power pass joins a piece to the nearest other piece of its net, not to the one the current comes from: on a
  long supply net this lays a wide track between two loads. Check the joins against the power tree.
- `pieces.py` does not count pours, so a net that a pour joins is reported in pieces.
- `eview` draws part bodies over bottom-layer copper; look at the bottom layer with `--layers=B`.
- `kicad-cli pcb drc` rewrites the `.kicad_pro` beside the board (run it on a copy of someone else's project).
- Delivering a routed board back as a patch (new tracks and vias, removed ones, part moves) applied to the designer's
  own file keeps everything else in that file byte-exact; compare with zone fills stripped, they always differ.

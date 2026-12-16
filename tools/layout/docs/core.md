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
| `fork <old run> <new run>` | a new run from an old one's text inputs and nothing else: `moves.txt`, `copper.txt`, `routes.txt`, `plan.env` (a path into the old run folder inside it is rewritten to the new one; `$PWD/...` needs nothing), `constraints_plan*.json`, `route_env.sh`, `board.path`, and the old run's `rt.routes.json` (else its newest `r<i>.routes.json`) as `keep_<old>.routes.json` for `route <new> --keep=`. Refuses a new run that already has a `moves.txt`. Then `moves <new>`, `place <new> <new run>/moves.txt` | the files named | 1 s |
| `place <run> <moves.txt> [--copper=F] [--routes=F]` | `eplace.py` (moves -> `placement.json`, overlap check) -> `copper/plan.sh` (bare board, planner, BUS4, hand copper, write) -> `copper/score.sh cu` (DRC, DC loss, F/B pictures) -> `cu.e.json` + `terms.json`. copper.txt/routes.txt default to the files beside moves.txt (empty if none) and are copied into the run | `placement.json`, `bare.*`, `spec.json`, `cu.kicad_pcb`, `cu.score.json`, `cu.F.png`, `cu.B.png`, `cu.e.json`, `terms.json`, `plan.log` | 2.3 min |
| `joins <run> [x0 y0 x1 y1]` | dry run of `routes.txt` on `cu`: `eroute.py --taps= --alone --noapply` lays the taps and joins, then routes every signal net on its own (no rip-up) and prints `SHUT IN` for each net with no path, with the tap or join whose lifting opens it; then `sites --cu --trial` (via sites and a trial route of the signals on the planned board; `JOINS_TRIAL=0` leaves the trial out); about 4 min, no KiCad | `joins.log`, `jn.routes.json`, `joins.png` |
| `route <run> [last pass] [--keep[=routes.json]] [--no-improve] [--no-quiet] [--no-retree] [--no-rrr] [--no-esc]` | `route/route.sh` (a `route_env.sh` in the run folder is sourced first, after the board pack, so its QUIET_NETS / EROUTE_* settings apply; the line `route_env.sh applied: ...` names them): pass 1 taps + power + signals, passes 2.. everything with real fills (default up to 4, stops at 0 unconnected; `--reopen` pulls joins KiCad reports open), the improve step (`eroute.py --improve` with `--flow=cu.jmap.npz`: routes that cut most across the planned current are laid again one at a time, with `IMPROVE_OPTS` of the board pack after `EROUTE_OPTS`; a new route must leave every pour it crosses whole, a parted plane sheet is joined again; taken only when KiCad finds the board no worse), the quiet step (`eroute.py --quiet=QUIET_AGG;;QUIET_NETS`, two regular expressions of the board pack: quiet nets laid again with a price near switching copper, taken under the same rule), `etidy.py`, `eapply.sh` -> `rt`; then scored with its own copper. `--keep`: the routes of this run's last result (or of the named `rt.routes.json`) that are still legal and still join their net are laid again first. In every pass, nets still open after rip-up go to the rip-up loop (`EROUTE_RRR`, `--no-rrr` turns it off) and then to escapes for their fine-pitch pins (`EROUTE_ESC`, `--no-esc`); see README "Route closure" | `r<i>.*`, `route<i>.log`, `ri.*`, `improve.log`, `rt.kicad_pcb`, `rt.drc.json`, `rt.e.json`, `rt.score.json`, `rt.F.png`, `rt.B.png` | 12-40 min on the worked example; 50 min to 2 h on a clean-start placement (tenth bench run: 131 min) |
| `route <run> [last pass] [--keep[=routes.json]] [--no-improve] [--no-quiet] [--no-retree] [--no-rrr] [--no-esc]` | `route/route.sh`: pass 1 taps + power + signals, passes 2.. everything with real fills (default up to 4, stops at 0 unconnected; `--reopen` pulls joins KiCad reports open), the improve step (`eroute.py --improve` with `--flow=cu.jmap.npz`: routes that cut most across the planned current are laid again one at a time, with `IMPROVE_OPTS` of the board pack after `EROUTE_OPTS`; a new route must leave every pour it crosses whole, a parted plane sheet is joined again; taken only when KiCad finds the board no worse), the quiet step (`eroute.py --quiet=QUIET_AGG;;QUIET_NETS`, two regular expressions of the board pack: quiet nets laid again with a price near switching copper, taken under the same rule), `etidy.py`, `eapply.sh` -> `rt`; then scored with its own copper. `--keep`: the routes of this run's last result (or of the named `rt.routes.json`) that are still legal and still join their net are laid again first. In every pass, nets still open after rip-up go to the rip-up loop (`EROUTE_RRR`, `--no-rrr` turns it off) and then to escapes for their fine-pitch pins (`EROUTE_ESC`, `--no-esc`); see README "Route closure" | `r<i>.*`, `route<i>.log`, `ri.*`, `improve.log`, `rt.kicad_pcb`, `rt.drc.json`, `rt.e.json`, `rt.score.json`, `rt.F.png`, `rt.B.png` | 5-45 min |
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
`pieces <run> NET... [--board=B]` lists the pieces of a net on a routed board; `prox <run> VICTIM AGGR,AGGR [gap]
[--board=B]` lists where a net runs within `gap` mm of the named nets' copper.

After `route` and `clean` a `LOSS` line (`copper/losscmp.py`) splits routed loss minus planned loss into what
tracks and via holes took out of planned copper and what the router's joins of nets the plan left open cost.
`--keep` prints `not kept, routed again: NET (reason)` for every net that lost a route of the file. Tracks start
and end inside copper (two cells from a pad's rim where the pad is that wide; `EROUTE_INNER_ENDS=0` for the old
rim ends). `route/edump.py` sorts zones, tracks and vias: KiCad returns them in the order of their random ids, and
the router's result depends on that order.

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
and `unvia` remove planner and bus-copy copper only, never the tracks and vias of the same file.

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

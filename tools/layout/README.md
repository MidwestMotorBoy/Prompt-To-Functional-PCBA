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

## KiCad 11 (tested on 11.0.0-rc1, 2026-12-26)

KiCad 10 stays the default. KiCad 11 has no `pcbnew` python module, and KiCad 10 cannot read a board KiCad 11 saved.
`KICAD_IMAGE=kicad/kicad:11.0.0-rc1` runs every kicad-cli DRC on 11 and the pcbnew-python steps (and any
`--save-board`) on `KICAD_PY_IMAGE`, which then defaults to `kicad/kicad:10.0` (`env.sh`, `kicad_run`, `kicad_steps`).
`layout.sh pns` uses `PNS_IMAGE`, else `KICAD_PY_IMAGE`. Place, route, clean and grade on the pdtap example gave the same
boards and scores as on 10.0.9; DRC on 11 adds 175 `line_width` silk warnings and one `connection_width` warning.
Full results: `/mnt/project-files/kicad11-readiness/RESULTS.md`.

## Subcommands

| Command | Does | Details |
|---|---|---|
| `init <run> [example dir]` | new run folder for the board pack | `docs/core.md` |
| `fork <old run> <new run>` | new run from an old run's text inputs only (moves, copper, routes, plan.env, planner constraints, route_env.sh, board pack, last routes as a keep file) | `docs/core.md` |
| `place <run> <moves.txt>` | moves, placement check, copper plan, DRC, DC loss, loose-pad check | `docs/core.md` |
| `route <run> [passes] [--keep[=routes.json] [--drop=NET,NET]] [--no-improve] [--no-quiet] [--no-rrr] [--no-esc]` | Kelvin taps, power pieces, signals, rip-up loop and escapes for nets still open, passes with real fills, the improve step (tracks that cut the loaded ground and supply sheets laid again), the quiet step (sense, feedback and I2C nets laid again away from switching copper), stub trim; `LOSS` line: loss against the plan, cuts apart from joins | `docs/core.md` |
| `sites <run> [--trial] [--cu]` | via-site check with the router's rules (1 min, no KiCad): nets with no path, pins whose via sites their neighbours use up | `docs/place.md` |
| `pads`, `win`, `free`, `hcheck`, `pieces`, `prox` | helpers the bench agents wrote for themselves: pad boxes, courtyards in a window, free spots, a clearance pre-check of hand copper, the pieces of an open net, quiet nets beside switching copper | `docs/core.md` |
| `joins <run> [x0 y0 x1 y1]` | dry run of `routes.txt` (4 min, no KiCad): lays the taps and joins, tests every signal net on its own, prints the nets a tap or join shuts in; then the via-site check and a trial route on the planned board | `docs/core.md` |
| `loss <run> [board]` | copper loss per power net beside the lowest a bench board reached (`LOSS_REF` of the board pack); `place` prints it; a marked net is long or narrow because of where its parts sit | `copper/losstab.py` |
| `pns <run> [board]` | opt-in open-net closer: KiCad 10's push-and-shove router in a live pcbnew (IPC API) on the signal connections the router left open, each kept only when KiCad's DRC finds fewer opens and nothing new and the loss holds; `pn.kicad_pcb`, which `clean` then takes (`ROUTE_PNS=1` runs it at the end of `route`) | README "Open-net closer", `docs/core.md` |
| `clean <run>` | shared trace cleanup (`tools/cleanup`); takes `pn` when `pns` made one newer than `rt` | `docs/core.md` |
| `score <run> [board]`, `status <run>` | DRC and loss with the board's own copper; one line per stage | `docs/core.md` |
| `view <run> x0 y0 x1 y1 [nets]` | picture of a window with net names and open connections | `docs/core.md` |
| `moves <run> [moves.txt]` | placement screen in seconds: moves -> placement, check, picture (no KiCad, no copper) | `docs/place.md` |
| `try <run> <snippet>` | what-if of a few move lines in 6-30 s: local trial route (nets boxed / freed), room check (`place/room.py`), new FAIL lines; `--keep` appends the snippet when nothing got worse | `place/try.py` |
| `flow <run>` | macro view in 1 s: sections, power trees between them (width = current), data links between blocks -> `<run>/flow.png`; WARN CROSS when two power trees cross | `place/flow.py` |
| `block <run> <REF/section/box>` | trial route of one block in 1-3 min: OPEN per pin left open (routes and parts in its way), FIX / SPREAD moves the trial tested | `place/block.py` |
| `parts <run> [section \| REF \| --unplaced]` | the schematic for placing: sections, parts, what each pad connects to, what is not placed yet | `docs/place.md` |
| `nets <run> [REF or window]` | the placement's connections: worst first, by class, crossings, pin order at chip edges, stray parts; pictures with the connections drawn (seconds) | `docs/place.md` |
| `pinmap <ref>`, `check-place <run>`, `render-place <run>`, `yard`, `loose`, `apply-place` | placement helpers | `docs/place.md` |
| `grade <run or board> [--hot]` | gate, metrics, rubric points, renders | `docs/grade.md` |
| `look <run> [board] [--place] [--check]` | picture review: pictures and packet for a reviewer that did not lay the board out; `--check` turns its findings into a verdict and a to-do list the grade reads | `docs/grade.md` |
| `judge plan [--against=RUN] <runs...>`, `judge rank <dir>` | blind pairwise judging of several placements of one board: packets (pictures and measured facts, no names), prompts and batch files for fresh agents; then the ranking with order flips, uncertainty and the faults named per run | `skills/layout-placement-team`, `judge/judge.sh` |
| `merge <dir> <new>` | folder and prompt for the lead engineer who merges the ranked placements | the same |

## Inputs per run

`moves.txt` (placement), `copper.txt` (hand copper), `routes.txt` (Kelvin taps and joins), optional `plan.env`
(copper recipe overrides). Formats: `skills/layout-power-and-routing/references/file-formats.md` and
`skills/layout-placement/references/tools.md`. Worked examples: `boards/monolith/examples/` (full repository only).

## Layout of this folder

`layout.sh`, `env.sh` (paths, docker or native KiCad), `place/`, `copper/` (planner and recipe), `route/` (router),
`clean/`, `grade/`, `judge/` (test: `judge/tests/test_judge.sh`), `boards/<name>/` (board pack: template, constraints, recipe; examples in the full repository only).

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
one `ortho:` line in the `place` output says what was redrawn and what was kept); `merge_spec.py` then joins pours
of one net, layer and priority that touch into one zone (KiCad's zones_intersect). The router lays every signal at
one width (`EROUTE_OPTS_DEFAULT` has `--w=0.15 --neck=0.15`), and `route --keep` narrows the tracks of an older
two-width result. Measured on two bench boards: loss within 0.005 W, loops and noise unchanged.

## What the router is asked to avoid

In the passes the router prices length, vias, bends and the soft pack sheet (`--softpen`): closing every net
comes first. The rest is done after routing, where a route with no better way simply stays: improve (loss), retree (nets with stair steps, several routes or tracks through a hot loop's area drawn again as
one tree, with a price on a bend within 1 mm of the bend before it, `EROUTE_STAIR`, and on the loop areas of every
layer, `--hotpen` in `LOOK_OPTS`)
and quiet (quiet nets away from switching copper). The improve and retree steps also price how a track leaves a pad (`route/padexit.py`, `EROUTE_EXIT`, default 10, 0 = off): out over
the middle of an edge and out of the end of a long pin is free, over a corner, over the long side or slanted costs extra. `cleanup` and the
grade use the same rule and report the bad exits that are left.
Each of these prices can be switched on in the passes too
(`EROUTE_STAIR_PASSES=1`, `EROUTE_EXIT_PASSES=1`, `EROUTE_HOTPEN`, `EROUTE_QUIETPEN`); each then left one or two nets open on a bench board. `route/route.sh` has the switches.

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

## Differential pairs (2026-12-26)

The router lays coupled pairs in its own pass (`route/pairs.py`). It runs in pass 1 after taps and power, before
kept routes and signals. Its routes are pinned, so the rip-up loop, improve, retree and quiet leave them alone, and
`eapply` locks the tracks so `clean` leaves them as drawn.

- Which nets. A pair is two nets of one non-standard net class in the `.kicad_pro` (not Default, GND, Power,
  HighCurrent, GateDrive or Kelvin) whose names differ only by `_P`/`_N`, `+`/`-`, `DP`/`DM` or `P`/`N`. Width and
  gap come from the class (usbdev USB class: 0.25 / 0.15 mm). A gap below the board clearance is raised to it.
  `EROUTE_PAIRS=0` turns the pass off; `EROUTE_PAIRS=P:N,P:N` names the pairs; `EROUTE_PAIR_W`, `EROUTE_PAIR_GAP`
  override width and gap.
- Sections. Pads of a pair are grouped into ports: one P pad and one N pad of one part, near each other. A series
  part (R202/R203) or a flow-through ESD chip (U101) ends a section, and each section is laid on its own. A
  connector with doubled pins (USB-C A6/B6, A7/B7) gives several port choices; the pass keeps only choices where P
  and N stay on the same sides all along, so the pair never has to cross.
- How. A centre line of width 2w+g is found on one layer by a search that prices bends, stair steps and
  pours. It is offset into exact P and N tracks, checked against every other net's copper with the router's own
  clearances, and joined to the pads by short breakouts (up to 3 mm from the port, at most 4 mm long). If the run
  has no room, power joins nearby that may move are laid again round it (`power joins laid again round the run`).
  If it still fails, the section is left to the signal pass as before.
- The log. `pair NAME A -> B: coupled X mm on L ...; P .. N .. mm (skew ..)` or `not coupled (why)`, and one
  `pairs:` line. `route.sh` shows them in its pass-1 summary.
- Checking. `route/pairdrc.py <board>` copies the board, renames each pair to `<P>_P` / `<P>_N` (KiCad finds pairs
  by name only, and `USB_DP` / `USB_DM` do not count), adds diff_pair_gap, diff_pair_uncoupled (3 mm) and skew
  (1 mm) rules, and runs KiCad DRC. It prints the pair errors and exits 1 if there are any.

Measured on four usbdev placements, each routed with the pass off (`EROUTE_PAIRS=0`) and on. The DRC and
unconnected counts are from the routed board. The gap and impedance shares are from `rules_check.py` with the
constraints file. Uncoupled is KiCad's figure for `USB_DP`/`USB_DM` from `pairdrc.py`.

| Placement | DRC errors / open | Route time | Gap share in range | Impedance share in range | Uncoupled (KiCad) | Hard rules |
|---|---|---|---|---|---|---|
| D2 off / on | 0 / 0 both | 248 / 240 s | 0 / 56 % | 0 / 55 % | 11.6 / 5.2 mm | 7 of 7 both |
| E3 off / on | 0 / 0 both | 178 / 177 s | 0 / 53 % | 0 / 52 % | 16.4 / 8.3 mm | 7 of 7 both |
| E2 off / on | 0 / 0 both | 155 / 95 s | 0 / 39 % | 0 / 40 % | 15.0 / 11.4 mm | 7 of 7 both |
| D3 off / on | 0 / 0 both | 90 / 84 s | 0 / 46 % | 0 / 47 % | 12.1 / 8.0 mm | 7 of 7 both |

The soft rule count did not change on any of the four. The hand-drawn suite boards score 36 to 68 % on the same
impedance check. The pass itself takes under 5 s. A board with no pair class routes exactly as before (checked on
PD Tap: same routes with the pass on and off).

Not done yet:

- The MCU section (`USB_DP_MCU` / `USB_DM_MCU`, U201 to R202/R203) is never coupled on these placements. There is no
  room between the decoupling caps. That is a placement matter.
- No pair vias: a run stays on one layer. No crossing of P and N.
- No length tuning. Skew is left to KiCad 11's tuning pattern. The coupled runs themselves have skew under 0.2 mm;
  most of what is left comes from the uncoupled parts.
- `pairdrc.py` still flags gap errors on short fan-outs near pads and on the uncoupled parts, so its error count is
  not a score. Read the uncoupled length and skew lines.

## Open-net closer: KiCad's push-and-shove router (`layout.sh pns`, 2026-12-14)

Opt-in, after `route` and before `clean`, for a board that still has open signal connections. It runs KiCad 10
pcbnew in docker on a host Xvfb, talks to it over the IPC API (kicad-python) and uses KiCad's own interactive router
(PNS), which respects every DRC rule and can walk round or shove other tracks:

- For each open connection KiCad's DRC lists on a signal net (nets of the HighCurrent, Power and GND classes, nets
  with a copper pour and the plane nets are left to the planner), one end is selected over the API and Shift+F
  ("Attempt Finish Selected") is pressed through XTEST; then the other end. A stuck router gets Escape after 8 s.
  Walk around first; what stays open gets a second session in Shove mode, then a via session (below).
- Signal classes are drawn at the kit's one width (0.15 mm, the `--w` of `EROUTE_OPTS`) through a `.kicad_pro` copy;
  the result keeps the run's own project (class widths unchanged).
- PNS does not route round copper pours (KiCad refills after routing), so each change is saved, refilled the way the
  kit fills (pcbnew python; pcbnew's own refill over the API gave other fills, a loop 0.07 nH up) and then kept
  only when it touches no power copper, kicad-cli DRC shows fewer open connections (fewer on that net) and no error
  or warning type grown, and the DC loss stays within 1 % of the routed board's. Otherwise pcbnew reverts it.
- Result `pn.kicad_pcb`, scored, hot loops solved; any loop up (0.01 nH, the solve's step) drops the last closed net
  and runs again. One `PNS` line: opens before and after, DRC, loss, loop sum, minutes; `pn.pns.json` per net.

- Via session (`PNS_VIA=0` skips it): "Attempt Finish" never changes layer, so for what is still open
  `pns/vsites.py` takes the via sites next to each boxed pad from the kit router (`route/er.py` rules,
  `eroute.escape_cands` laid exact as `EROUTE_ESC` lays them, every side of the pad; no via in another net's pour or
  in a hot-loop area) and asks the router's own search whether the far end is reachable from each site, or from a
  via at both ends. Per plan, best first: stub + via over the API, Shift+F from the via on the layer the search
  took. Attempt Finish routes the ratsnest edge between the two pieces' nearest anchors, which is rarely the new
  via (that is why the old experimental bridge closed nothing), so next the router's path is laid without its
  middle 80 % (then 50 %) and PNS closes the gap; last the router's whole path. Same accept rule, plus the hot loops
  of each kept change (1 min). A pad with no site prints `NOSITE <pin> ...: needs placement change near <REF>`; a
  pad whose sites exist on the placement but are taken by other nets' routes prints `FENCED <pin> ... the routes of
  <nets>` (a rip-up case, not a placement one). `PNS_MODES=via` runs only this session.
- Fence session (`PNS_FENCE=0` skips it), for the connections the via session called FENCED: `pns/fence.py` builds
  the kit router's world on the board, makes the fence nets' routes loose (one route per branch: the chain of tracks
  and vias between pads and junctions) and lets the router's own negotiated rip-up (`eroute.negotiate`, then its
  escape step) close the boxed connection, from the board as it stands or from a stub + via at a site of the fenced
  pad. Never pulled: power, plane and protected-class nets, Kelvin nets, nets with a pour, nets with a tap, join or
  power join in `<board>.routes.json`; planner copper never moves (`EROUTE_ESC_TRIM=0`). Groups, cheapest first:
  each fence net alone (least copper in the pin's room first), then the first two, three, ..., then every pullable
  signal net within 3 mm and 6 mm of the pin (`PNS_FENCE_GROUPS`, `PNS_FENCE_WIDE`). A group is a plan only when
  the boxed net has fewer pieces and every pulled net is whole again in the world. On the board, per plan
  (`PNS_FENCE_TRIES`, 2): the branches the router pulled (and what dangles after them) and their teardrops come off,
  the boxed route goes in, then PNS Attempt Finish from every cut end of the pulled nets, the router (rip-up among
  the pulled nets' new copper) for what PNS left open; if that version is rejected, the router's own routes. One
  check for the whole group: fewer opens, the boxed net fewer, no pulled net more, nothing outside the group moved,
  no DRC type grown, loss within 1 %, no hot loop up (`PNS_HOT_TOL`); otherwise the whole group is reverted. Prints
  per pin: `FENCE <net> <pins>: fence <nets> (mm in the pin's room)`, one `pull <group>: ...` line per group (what
  it pulled and laid again, or why the router could not: "boxed net still open", "<net> not laid again", no via
  site), then `try ...` and the kept or `not kept (...)` verdict per plan.

What it closes and what not (`kicad-integrations/pns/RESULTS.md` in the project files): short single-layer gaps,
including GateDrive nets at 0.15 mm (13 of 15 ripped connections on eighth-opus; team-e's last open net, Port 2 LG1;
0 new DRC, loss and loops equal); with the via session the last 2 of eighth-opus's ripped connections (SWDIO,
UART_TX: 15 -> 0 open); with the fence session 3 more on seventh-sonnet (13 -> 10, two groups: 4 FSW tracks, 7 CC2
tracks/vias pulled and laid again; +1 % loss from one 56 mm route). On a board our router routed (eighth-opus with
`--no-rrr --no-esc`) the fence session closes nothing that `route` with rip-up and escapes does not close from the
start (0 open there): use it on boards whose routes are a given. Pins fenced on F.Cu by power copper stay open and
are named. Shove mode does not shove planner power copper (refused). About 35 s per connection tried (refill, DRC
and loss on each), 40 s per pcbnew start, 1.5-3 min per connection in the via session, 1-7 min of world search per
fenced connection plus 1.5-3 min per plan tried on the board in the fence session.
Setup: `pns/setup.sh` (venv with kicad-python and python-xlib, Xvfb on the host); `PNS_*` variables in `pns/pns.sh`.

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

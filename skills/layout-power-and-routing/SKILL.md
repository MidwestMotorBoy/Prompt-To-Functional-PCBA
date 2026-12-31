---
name: layout-power-and-routing
description: Take a placed KiCad board to a fully routed, DRC-clean, tidied board with the layout kit - power copper plan plus hand overrides, Kelvin taps first, wide pinned power tracks, router passes with real fills, hand copper for knots and via windows, cleanup, and scoring with the board's own copper. Use after placement is accepted, when routing, when connections stay open, or when routed loss is above the plan's.
---

# Power copper and routing

All commands run from the repo root as `tools/layout/layout.sh ...` (call it `L` below). A run is the folder
`$RUNS/<run>`. Board-specific settings live in the board pack (`tools/layout/boards/<board>/board.sh` and the files
it names). File formats: `references/file-formats.md`. Traps with their evidence: `references/traps.md`. The
worked examples below are from Monolith (6 layers, 289 parts) unless marked; its copper and routing facts are in
`skills/layout-placement/references/monolith.md`.

The files you edit, one line per change with its reason as a `#` comment:
`moves.txt` (placement, see layout-placement), `copper.txt` (hand copper), `routes.txt` (Kelvin taps and joins).
Keep them in the run folder and re-run from there: `L place <run> $RUNS/<run>/moves.txt` picks up the
`copper.txt` and `routes.txt` beside it.

Know the board before you draw copper: which layers are ground planes, which carry a power pour or a soft sheet
(`SOFTNETS`), which nets carry current (constraints `nets`, `kind: power`), which are quiet (`QUIET_NETS`,
`kelvin`). The same rules apply on 4 or 6 layers; what changes is how many layers you have to spread current on and
to cross under a sheet.

## Order of work

1. **Plan the power copper.** `L place <run> <moves.txt>`. It moves the parts, runs the copper planner, adds any
   bus copy of the pack and your `copper.txt`, then KiCad DRC and the DC loss. Read the `SCORE cu` line:
   - `drc_errors` must be 0. `unconnected` is high here (no signals yet), that is normal.
   - The planner draws every net of 1 A or more, and below that switching nodes, nets named in the constraints'
     `copper.terminals`, and hops of 15 mm or less. A long low-current supply tree is left to the router's power pass.
   - `power_open`: every net listed must be closed by copper before routing. The only ones to leave are the board
     pack's plane nets (`POWER_OPEN_OK`: nets that land on their planes by via in the route). For any other power
     net left open, `L place` prints under the LOSS table
     `WARN POWEROPEN <net>: <part> pad N at x,y (A) has no copper path to <source> pad M at x,y; island ...`.
     That is hand-copper work now: a `box` / `zone` on a layer with room between the two pads (with vias in or
     beside each pad), or a wide `track`, in `copper.txt`; `L place` again until the line is gone. Do not leave
     it to the route: the power pass joins the pieces with one signal-width track (Monolith: 10 A through a
     0.15 mm track, +0.23 W).
   - The `late joins` lines: the pads the planner constraints list under `copper` / `late` (small supply pins of a
     controller and their capacitors) are joined by the planner with checked tracks. `in the pour` or a length
     means joined: do not draw that join by hand as well. `boxed in ...: left to the router` means it is still open:
     free the pin in the placement, or lay that one join by hand in `copper.txt`.
   - The `LOSS` table under the score: high nets are long or narrow because of where their parts sit
     (layout-placement, section 6). Hand copper rarely wins that back; a move does.
   - Look at `cu.F.png` and `cu.B.png`. Power parts sprawling or a pour wandering 20 mm to a pad that carries no
     current is a planning fault even when the numbers look fine.
2. **Override the planner where it is wrong**, in this order of preference:
   - Which pads carry current: planner-only terminal overrides in `PLAN_C` (the pack's `constraints_plan.json`).
     Without them the planner pours to every pad of a net (Monolith: a 28 mm corridor to a sense pin, a VBUS tree
     through the CC escape channel). A switch pin on a small IC pad is not taken as a current terminal: name it
     under `copper.terminals` (PD Tap's buck SW node needed this plus one hand `box`).
   - The recipe itself, per placement: a `plan.env` beside `moves.txt` (plain bash assignments of `PLAN_C`,
     `PLAN_OPTS`, `BUS4`, `BUS4B`) overrides `board.sh` for that run. The pack's recipe was tuned on one
     placement; on a new floorplan try, in order, and keep the first that joins every power pad (`power_open`,
     `L loose`): (1) the default; (2) the default without placement-specific options (any that name parts, such as
     `--pinesc_refs`, and the `--pinesc*` family); (3) a copy of the planner constraints with the overrides for the
     nets that stay open deleted. `PLAN_C=$BOARD_CONSTRAINTS` alone pours to every pad (sense pins, Kelvin filter
     pads): `dropz` those if you use it. Any box in the recipe (`BUS4 --box`) must hold the parts it was written for.
   - Hand copper in `copper.txt`: `zone`/`box` at priority 40+ beats planner pours; `drop`/`dropz` removes planner
     copper in a box (`drop` also deletes the planner's vias inside the box, whatever layer you name; `dropz`
     keeps them: use `dropz` unless the vias must go); `unvia` removes a planner via that a hand via replaces;
     `shift dx dy` repeats a block for a parallel copy. Planner tracks of other nets crossing a hand zone are
     removed and re-routed later.
   - A net with no current in the constraints gets no planner copper and no power-pass track (Monolith's 5 V buck
     switch nodes): pour it by hand between the switch pins and the inductor pad, and report the missing
     `current_a`.
   - Connector pad pairs of one power net (USB-C VBUS, a terminal block's two pins): join them by hand on a far
     layer before routing. Left to the power pass they go straight through the escape channel between them. The
     same goes for any power join or planner power tree that would cross a fine-pitch escape channel: lay it by
     hand round the channel, or `drop` the planner's piece.
   - Check capacitors by eye: they are not scored terminals, so the score does not see a bulk capacitor column or a
     shunt left off the FET drain. Join them with hand copper.
3. **Kelvin taps first.** For each current-sense shunt: put a tap via at the inner edge of the shunt pad in
   `copper.txt` (`via NET x,y`), and a tap line in `routes.txt` (`NET x,y REF.PAD`) from the filter resistor pad to
   that via. The router lays taps before anything else, on an inner layer, treating every other piece of the same
   net as an obstacle, pins them, and writes a 0.52 mm pour void round each tap via. Keep the net's own pour off the
   filter resistor pad (`dropz NET LAYER box`) so the tap is the only way in. Where no via site exists next to the
   pad, place the via by hand and add `void x,y`. Before choosing a tap site, check what is under the shunt: a
   bottom-side part or a planner via in the site blocks it (`L view` with the bottom layer; `unvia` the planner via).
   When the sense amplifier or filter sits right beside the shunt on the top side (PD Tap), the tap needs no via:
   lay it as a `dropz` of the pour off the sense pads plus a hand `track` pair on top, and check it by eye
   (nothing checks a hand tap; the planner prints `taps null`).
   **Dry-run every change to `routes.txt` with `L joins <run>`** (no KiCad). A join takes the first legal
   path, and that path can wall in a neighbour's pin: the dry run lays the taps and joins, tries every signal net on
   its own, and prints `SHUT IN <net> ... opens when lifted: join NET x,y` for each net that can no longer get
   out. Move or re-lay that join (a hand `track` in `copper.txt` along the far side of the channel) until no
   `SHUT IN` line names a tap or join, then route. A net shut in "with every tap and join lifted" is boxed by parts
   or planned copper: look at the spot (`L view`), it is a placement or copper-plan fault.
4. **Route.** `L route <run>` (about 1 min at PD Tap's size, 20 min to 2 h at Monolith's). Pass 1: taps, then the
   power pass joins every piece that holds current-carrying pads with pinned tracks sized from current (0.4 mm to
   1 A, 0.8 mm to 2 A, else 1.2 mm), widest current first, then all signals with rip-up, swap and knot re-ordering
   (plane nets wait). Passes 2..4: every net again, starting from the routes before, with every pour as KiCad
   filled it after the last pass; a connection KiCad reports open that the router counted as joined is pulled and
   laid again. Stops at 0 unconnected, and also when two passes in a row leave the same nets open (`STALL_STOP=0`
   runs them all), so there is no need to stop a route by hand. A route you do stop counts as a route. In each
   pass, nets still open after rip-up go to the **rip-up loop** (routes in the way are pulled and laid again under
   a growing price; pinned power and `routes.txt` joins may move, but only between their own two ends, and a guard
   undoes any step that cuts a terminal or hot-loop pad off), and if that leaves nets open, to **escapes**: the
   fine-pitch pins of those nets and their neighbours get a track out and a via site solved together per chip,
   reserved first, then laid as copper, and the loop runs again. Read the `rrr: done`, `rrr guard:` and
   `escapes:` lines of `route<i>.log`. `--no-rrr` / `--no-esc` turn them off (for comparison only).
   Then the **improve step**: the loose routes that cut most across the current the copper plan carries are pulled
   one at a time and laid again with that current priced; a new route is kept only when it cuts clearly less and
   leaves every pour it crosses whole, and the whole step is taken only when KiCad finds the board no worse. It
   never opens a net. Then the **quiet step**: the pack's quiet nets (`QUIET_NETS`) are laid again with a price on
   every cell near switching copper (`QUIET_AGG`: same layer within 1.2 mm, straight over or under it on the next
   signal layer), taken under the same rule. Do not lay those nets by hand before you have seen what it leaves.
   Last, rip-up stubs are trimmed (`etidy`) and `rt` is scored with its own copper. Read `route<i>.log`
   (`routed`, `open:`, `DRC errors .., unconnected ..`), the `improve:` and `quiet:` lines (`quiet.log` names
   each net and its price before and after), the `SCORE rt` line and the `LOSS rt` line.
   To redo a legal but bad route, or a net you now draw by hand, add `--drop=NET,NET` to `--keep`.
   After a small change (a hand track, one small part moved) use `L route <run> --keep` (or
   `--keep=$RUNS/<old run>/rt.routes.json` for a new run with the same placement): every earlier route that is still
   legal and still joins its net is laid again as it was, and only the rest is routed. This keeps a board that was
   closed from coming back with different nets open. Every net with a route that was not kept is printed
   (`not kept, routed again: NET (reason)`). A board is rebuilt from its three text files plus its last
   `rt.routes.json` (`--keep=that file --no-improve --no-quiet`: same loss to 0.005 W with nothing open on the
   bench boards); the text files alone give a different route. A kept route is checked for clearance to other nets
   only: if a kept route has a DRC error of its own, take that net out of the file.
   Differential pairs (a non-standard net class with `_P`/`_N`, `DP`/`DM` or `+`/`-` names) are laid as coupled
   runs in pass 1, after power and before signals (`pair ... coupled` / `not coupled (why)` lines). A section left
   uncoupled is routed as plain signals. Check with `route/pairdrc.py rt.kicad_pcb`: read the uncoupled length and
   skew lines. If a section is never coupled, it is a placement fault (no room between the parts). `EROUTE_PAIRS=0`
   turns the pass off.
   A run may change layer: one via of each line side by side across the run, a ground via beside each such pair,
   on the outer layers only (`EROUTE_PAIR_LAYERS`, default the outer routing layers), only with `EROUTE_PAIR_VIAS=1` (off by default; a
   board pack turns it on in `board.sh`, as usbhub does). With via pairs on, a pair whose lines swap sides between its ends
   crosses over at the far end (the run ends on the other layer beside the pins, each line comes up through its own via),
   and `EROUTE_PAIR_LINKS=1` lays connector-to-ESD links first so a flow-through array has no stub. Several pairs into one
   chip edge still crowd each other (the pass plans one pair at a time): there, draw them as one bus by hand with
   `L pair <run> <spec> --write`: give each pair's centre line and layers (nest them: the pair whose chip pins are
   nearest the corner runs outermost; one row of via pairs just past the pins, `stitch=0` when the row is packed),
   and the tool writes both lines, the vias, the crossover where the pads mirror the line order, and the skew; then
   `L hcheck`. On the hub, four centre lines gave the same grade as Opus's hand-drawn tracks (skew 0.04-0.12 mm). After a run is laid the shorter line gets square bumps until the skew is under 0.25 mm
   (`EROUTE_PAIR_SKEW`; `EROUTE_PAIR_TUNE=0` off). The uncoupled pieces of a pair net (connector pins to the ESD
   array, the links under a flow-through array) are laid at the net class `track_width`: set it to the single line
   for half the pair's impedance (`tools/layout/si/zcalc.py <board> --se 45` for 90 ohm), not to the coupled width.
   A pair whose chip pins come in the mirror order of its connector's needs no crossover if it leaves the chip
   away from the connector and turns back on the other outer layer (the U-turn swaps the lines' sides): the router
   finds this itself. A run on B.Cu needs ground on In2 under it (a `box GND In2.Cu` in copper.txt) when In2 is not a
   plane. Pairs that crowd one chip edge are laid in a second order when the first leaves one out. Hand pair tracks
   in copper.txt are left alone (a pair already joined gets no run). Keep the router off the planes with
   `ROUTE_LAYERS=0,3` (board pack or environment) when the inner layers carry pours you want unbroken.
5. **Close what stays open** (section below), then route again. Most fixes are a part or a hand track 0.1 to 1 mm
   from where it should be, not a router setting.
6. **Score with the board's own copper**, never the plan's: `SCORE rt` already does that (`L score <run> rt` to
   repeat). Expect routed loss above the plan. The `LOSS rt` line splits the difference: what tracks and via holes
   took out of planned copper (the figure to hold down: on Monolith 0.11 to 0.13 W of about 0.9 W planned, i.e.
   about 15 %, most of it via holes in the pack sheet), apart from nets the plan left open and the router joined
   (the join's own loss, not a cut). If the cut is well over that share, signals cut a sheet that carries current:
   the line names the nets; look at the inner sheets and the bottom layer.
7. **Clean.** `L clean <run>`: the shared cleanup redraws signal chains at 0/45/90 with one width per run, KiCad DRC
   checks it and anything flagged is put back. Then confirm the `SCORE clean` line still has 0 errors,
   0 unconnected and the same open-path list, and loss within about 0.01 W.
8. Hand `clean.kicad_pcb` to grading (layout-verify-and-grade). Hot loops are graded there, not here.

## Hot loops on the planned copper

`L hot <run> [board] [loop name part]` (about a minute, no KiCad, free): the 3-D loop solve alone, on `cu` unless you
name another board. One line per loop: total nH, tier-1 limit, the best a bench board reached (where the pack has
`HOT_REF`), the change since this run's last solve, and every capacitor's own loop. Use it after each `L place` in
stages 1 and 2, and once more on `rt` after the first closed route: signal routes laid across a loop's copper (a
sense or filter route between the switch's ground pins and the second capacitor, on any layer) added up to
0.23 nH on a bench board, and the router does not price that. A capacitor whose own loop jumped between `cu` and
`rt` names the place: lay that signal by hand in `copper.txt` round the loop, then route with `--keep`. When a
loop is high:
1. `L moves`: a `HOTVIA` line means the return pins have no room for a via (placement; see layout-placement).
2. `L view <run> x0 y0 x1 y1 --board=cu --layers=<top>,<first plane>`: the switch's ground pins and the first
   capacitor's ground pad each need a ground via in or beside the pad, and the top copper between capacitor and
   switch must not be cut by a track or via of another net. Add `via GND x,y` lines in `copper.txt` where the
   planner laid none (a back-side pad of another net under the spot shorts: `L place` then shows a DRC error).
3. Solve again and keep the change only if the loop fell. Two ground vias in the FET's ground pins took a loop from
   0.97 to 0.78 nH; a via at the capacitor alone took 0.02 nH.

On a board with fewer layers the ground plane under the loop is the one thing that keeps it small: keep the layer
right under a hot loop solid ground, with no signal crossing it there.

## Closing open connections

Run `L close <run>` first (`--fast`: one try, about one route's time). It does the hand `route --keep` rounds for
you: each try is a new run `<run>_c<k>` forked from the best so far (no new place), routed with `--keep` and
`--drop=` the open nets, then also the nets beside them (knot lines, pins without a site, routes within 1.5 / 3 mm
of an open pad), more passes, and KiCad push-and-shove; it keeps the try with the fewest open, never one with more
DRC errors. Read only its last lines: `CLOSE best=<run> open=<n>`, and for what is left one
`ERROR OPEN <net> <pad> at x,y: <class> -> <fix>` line, class and fix from the table below (`grep ERROR`). It
never edits moves.txt or copper.txt: make the fix it names in the best run, then `L route <best> --keep`. Logs and
every try: `<run>/close/` (close.log, try<k>.log, close.json).

With the rip-up loop and escapes on, a board from a sound placement should close with no hand copper. When a net
stays open after `L route`: read the last `escapes:` line. A pin named "without a site" has no room for a via next
to it once its neighbours have theirs: that is a placement or copper-plan fault, fix it with the table below (move
the part in front of the row, open a via site), then route again. Do not add a hand track first. If no `escapes:`
line names the net's pins, the net is not boxed at a chip: look at the spot and treat it as below. If the `rrr iter`
lines say `0 routes pulled` round after round, no other net's route is in the way: planned copper or parts wall the
net in (fix the copper plan or move the part). A `RRR GUARD FAIL` line means the loop was undone because a pinned
join could not move without cutting a pad off: look at that join (`L joins`).
The number after a pin is how many legal escapes it had: `(0)` means no track and via site fits next to the pin at
all (boxed by parts or planned copper); a larger number means sites exist but the neighbours' escapes took them.
Worked example (Monolith, `references/monolith.md`): `4 without a site (U501.8(507) U501.16(368) U501.19(0)
U505.12(0))` came from a port protector copied with the wrong offset into the front of the PD chip's pin row; the
fix was to move the protector, not to route by hand.

Look first: `L view <run> x0 y0 x1 y1 [net substrings]` draws the window with pads, pad numbers, net names, tracks
by layer and the DRC's open connections as black-yellow lines. For "why can this net not get through":
`python3 tools/layout/route/edbg.py $RUNS/<run> rt '<net>' out.png x0,y0,x1,y1 40 --layer=0` (white = legal,
orange = blocked only by routes, green dots = via sites).

| What you see | Fix |
|---|---|
| Fine-pitch pins shut in by a two-pad part in front of the row | Move the part so its pads sit on its own nets' pins (moves.txt). A pin between its pads gets a hand via in the band |
| A row of pull-ups 1.5 mm from an IC, four signals need vias | Move the row to 2.5 mm from the pin row |
| A power track running along the channel between an IC and its capacitor row | Re-lay it under the capacitor pads (copper.txt `track`); the channel is for the signals' vias |
| No via fits although the picture shows room | Compute the window: centre range = from (track edge + rule + via radius) to (pad edge - rule - via radius). Under one grid step (0.05 mm) the router cannot find it: narrow the track (0.8 to 0.7 mm) and place the via by hand |
| Three pins in a row going to three targets in the reverse order | One planar solution exists; lay it by hand in copper.txt (outermost target first, on a diagonal, the others leave under it) |
| `L sites` / `L joins` print `NOSITE` for a pin | Its neighbours use up every legal via site near it. The line names what takes the sites: move the named part 0.3 to 0.5 mm, or lay that pin's escape and via by hand first |
| A pin with no via site at all | Move a neighbouring ground or plane via 0.3 to 0.5 mm (`unvia` + `via` in copper.txt) to open one; then a small move of a small part (moves.txt) |
| The same knot on a parallel copy | Copy the first copy's hand lines with `shift dx dy` where the parts are twins; check each against the picture, a part that is not a twin breaks the copy |
| A `join` line closes its net but shuts in a neighbour | `L joins <run>` names the net and the join (`SHUT IN`). Lay the piece by hand (`track`) where the order of nets in a channel matters, or move the join's start point |
| A knot the router reports "knot ... still open" | Usually needs one of the above; the router's knot step already tried every order of up to 5 local nets |
| A pour piece open ("zone to zone" in DRC) | DRC prints zone corners, not the gap: find the filled island with no via of the net and join via-to-via or pad-to-via. Two overlapping zones of one net are not joined |
| Router puts a via in a pour and DRC complains later | Vias are allowed to nick a pour (KiCad refills round them) but never across a pour's only neck |

## Router behaviour you rely on (route/er.py, route/eroute.py)

- Grid 0.05 mm on the signal layers; ground-plane layers are reached by via only. Which layers are which comes from
  the board (Monolith: signals on F, In2, In3, B; In1 / In4 ground). Clearances are the board's rules (Monolith and
  PD Tap: 0.15 mm, 0.25 mm HighCurrent copper to signals, 0.25 mm to edge and bare holes, vias 0.45/0.3);
  `L hcheck` prints them.
- **Generated pours are not walls.** A track may cross a pour of another net at a price that grows with depth;
  KiCad refills round it. A route that would split a pour or cut a pad off it is refused. (50 open signal
  connections became 20 with this alone.)
- **Soft-pour crossing price.** Plane pours (`SOFTNETS`) cost nothing to cross unless priced. A soft pour that
  carries current needs `--softpen=NET:LAYER:PRICE` in `EROUTE_OPTS_DEFAULT` (Monolith `PACK_P:2:1.0`: routed loss
  1.27 W became 1.14 W; at 2.0 one net stayed open). Override per run with `EROUTE_OPTS="..." L route <run>`;
  several sheets: `--softpen=A:2:1.0,GND:5:0.5`. Start near 1.0 on a new board and raise it only while every net
  still closes.
- Fewer stair steps: `EROUTE_STAIR_PASSES=1 L route <run>` prices stair steps while routing (fewer stairs, 1 to 3 %
  more track), but on one bench board it left one or two nets open. Keep it only if that route closes.
- **Price by planned current (the improve step).** `L place` writes `cu.jmap.npz`: for every power net and layer,
  the current per mm of width the planned copper carries. A track step across that flow pays 10 per A/mm (at most
  60 per cell), a step along it a quarter of that, a via 30 per A/mm summed over the layers. So tracks may run
  along a return current nearly free and pay to cut across it, most beside a loaded terminal (Monolith: routed loss
  down 0.07 to 0.09 W per board with every net closed). `IMPROVE_OPTS` in the pack can price one sheet higher
  (Monolith's In2 pack sheet at 6). A second round (`IMPROVE=2`) adds under 0.01 W. `FLOW_FROM_START=1 L route`
  prices every pass as well: lower loss on a board that routes easily, more nets open on a tight one, so it is off
  by default. What the step cannot win back is copper the placement itself spends: a chip's signal vias in a row
  beside a high-current connector pin, or a join you asked for at 0.8 mm. Keep signal lanes off the layer that
  carries the return of the power stage, and run them along the flow, not across.
- **Pin-access price.** The 0.7 mm strip in front of each fine-pitch pin is expensive for other nets, and a foreign
  via within 0.45 mm of it more so (open connections after pass 1: 24 to 14).
- **Real fills between passes**: later passes read pours as KiCad filled them (`--fills`). A raster that says
  "touching" is not KiCad's "connected"; KiCad wants overlap.
- **Knots**: when rip-up and swap fail, the loose routes of the local nets are pulled and laid again in every order
  (60 s cap per knot).

## Board-specific router prices (route_plan.txt, `L rtry`)

The pack's prices fit every board; a board may need one more. Write a route plan line (format: head of
`route/eplan.py`) only for a fault you can name on the routed board:
- a sensitive net (crystal, ADC input, sense, CC, USB pair) running beside an aggressor the pack's `QUIET_NETS` /
  `QUIET_AGG` do not cover (`L prox <run> VICTIM AGGR`): `NET keepaway=AGGR|AGGR2:MM[:PRICE]` (tracks of NET pay
  PRICE, default 4, within MM of the aggressors' pads, pours, planned and already-laid copper, same layer);
- a net that wanders where a corridor is plain: `via=x,y,...`; a box it must stay out of: `avoid=`; a layer it
  should keep to: `layer=`; `price=K` scales the whole line.
Then `L rtry <run> <plan file>` (about 1 min on a 55 x 30 mm board): it forks the run, re-routes only the nets the
plan names with every other route kept, and compares opens, DRC errors, routed loss and the chosen metric (`quiet`,
the default with keepaway lines: mm of the line's nets within MM of the named copper; `loss`, `opens`, `tidy`). Keep
the line only on `RTRY KEEP` (`--keep` copies the plan into the run); on REVERT drop it, do not raise the price
until it passes. A keepaway costs length (USB Dev: GP12 1 mm off the USB pair and XIN took it from 10.7 mm to 0 mm
alongside, and 32.9 to 35.6 mm of track, so under `--metric=tidy` the same line is a REVERT). Never more than a few
lines per board; every line carries a `#` comment naming the fault it cures. A new try on a run that already has a
plan takes the whole plan file (old lines and the new one); the nets of both are re-routed. Prices are never walls: a
net that finds no way is retried without them.

## Traps (short; evidence in references/traps.md)

- Zones with several outlines lose all but the first when KiCad saves again; the kit writes one zone per outline.
  If you write zones yourself, do the same, and compare pour areas before and after a route.
- A signal on a pour layer is a cut in that pour. Signals across a current-carrying sheet (Monolith's In2 pack
  sheet) took routed loss to 2.4 to 2.9 W until it was priced or the path got a solid trunk. A cut pour shows no
  open item, only a loss several times higher: always score with own copper.
- Straps on a thin inner layer keep a path joined but not low in resistance; the high-current path must be a wide
  hard trunk. Keep the trunk one width with straight edges (a 26-width snake was marked down by eye).
- Never leave power paths to the signal router: 0.85 W became 2.5 W.
- Start and end every hand track on a pad or via centre. An end 0.025 mm short of a pad counts as joined in the
  router's model and open in KiCad: the router then never routes it and the route is wasted.
- Do not run `L place` on a run whose route is still trimming or scoring; use a new run name.
- Stop a run by its process id. `pkill -f "layout.sh route <run>"` also kills another user's run of the same name.
- Join pour pieces through hard copper (via-to-via, pad-to-via); a pour-to-pour link is cut again by the next refill.
- A tap via inside a pour of its own net is not a tap (it senses the pour). The kit voids pours round tap vias.
- A hand via beside a planner via passes DRC errors but overlaps drills: read the DRC warnings, `unvia` the planner one.
- Do not edit a shell script or the three text files while a run is reading them.
- Two routes of the same board can differ by a few connections; judge changes of 1 to 3 open as noise. To hold
  a result while you change one thing, route with `--keep`.
- Before a copper rebuild run `L hcheck <run>` (seconds): it tests the hand tracks and vias of `copper.txt` against
  pads, planned copper and each other, with the board's own clearances, pads by their real outline, after applying
  the file's `drop`, `dropz` and `unvia` lines. `L pieces <run> NET` lists the pieces an open net is in after a
  route; `L prox <run> VICTIM AGGR,AGGR` lists where a quiet net runs beside switching copper.
- Do not shrink protected copper for tidiness: the cleanup pass leaves pour nets, switch nodes, Kelvin and
  gate-drive pairs (tidied only within 0.35 mm) alone on purpose.

## Worked examples

A clean-start checkout carries none (`L init <run> example` copies nothing): you do not need them. The file formats
with a short example of every line kind are in `references/file-formats.md`; what a closed board's hand copper has
to hold is the list in this skill (Kelvin taps, connector pad pairs joined on a far layer, switch nodes with no
declared current poured by hand, a hand escape where three fine-pitch pins share one gap, one copy's hand lines
repeated for its parallel copy with `shift`). In the full repository the packs' `examples/` folders hold finished
inputs (Monolith `team-e`, `team-b`, older than the present rules; PD Tap `p1`); their coordinates belong to their
own placements and do not transfer.

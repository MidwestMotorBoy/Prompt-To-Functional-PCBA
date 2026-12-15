---
name: layout-power-and-routing
description: Take a placed KiCad board to a fully routed, DRC-clean, tidied board with the layout kit - power copper plan plus hand overrides, Kelvin taps first, wide pinned power tracks, router passes with real fills, hand copper for knots and via windows, cleanup, and scoring with the board's own copper. Use after placement is accepted, when routing, when connections stay open, or when routed loss is above the plan's.
---

# Power copper and routing

All commands run from the repo root as `tools/layout/layout.sh ...` (call it `L` below). A run is the folder
`$RUNS/<run>`. Board-specific settings live in `tools/layout/boards/<board>/board.sh`. File formats:
`references/file-formats.md`. Traps with their evidence: `references/traps.md`.

The files you edit, one line per change with its reason as a `#` comment:
`moves.txt` (placement, see layout-placement), `copper.txt` (hand copper), `routes.txt` (Kelvin taps and joins).
Keep them in the run folder and re-run from there: `L place <run> $RUNS/<run>/moves.txt` picks up the
`copper.txt` and `routes.txt` beside it.

## Order of work

1. **Plan the power copper.** `L place <run> <moves.txt>` (2-3 min). It moves the parts, runs the copper planner,
   adds the bus copy and your `copper.txt`, then KiCad DRC and the DC loss. Read the `SCORE cu` line:
   - `drc_errors` must be 0. `unconnected` is high here (no signals yet), that is normal.
   - `power_open`: every net listed must be closed by copper before routing, except paths routing will close:
     the power pass closes power nets whose pieces it can join, pass 2 lands ground
     pins on the planes (Monolith: `GND` at J301, J302, U404). `3V3: [L201]` is a known scorecard false alarm.
   - The `late joins` lines: the supply pins of the PD chips and their capacitors (the board pack's
     `constraints_plan.json`, `copper` / `late`) are joined by the planner with checked tracks. `in the pour` or a
     length means joined: do not draw that join by hand as well. `boxed in ...: left to the router` means it is
     still open (it then shows in `power_open` or `L loose`): free the pin in the placement, or lay that one join
     by hand in `copper.txt`.
   - The `LOSS` table under the score: nets marked `over the best` are long or narrow because of where their parts
     sit (layout-placement, section 5). Hand copper rarely wins that back; a move does.
   - Look at `cu.F.png` and `cu.B.png`. Power parts sprawling or a pour wandering 20 mm to a pad that carries no
     current is a planning fault even when the numbers look fine.
2. **Override the planner where it is wrong**, in this order of preference:
   - Which pads carry current: planner-only terminal overrides in `PLAN_C` (`constraints_plan.json`). Without them the
     planner pours to every pad of a net (a 28 mm PPHV corridor to a sense pin, a VBUS tree through the CC escape
     channel).
   - The recipe itself, per placement: a `plan.env` beside `moves.txt` (plain bash assignments of `PLAN_C`,
     `PLAN_OPTS`, `BUS4`, `BUS4B`) overrides `board.sh` for that run. Try in this order and keep the first that
     joins every power pad (`power_open`, `L loose`): (1) the default; (2) the default without the `--pinesc*`
     options, when a 5 V buck or PD chip moved (they are tuned to one placement); (3) a copy of the board's
     `constraints_plan.json` with only its PP5V / VBUS overrides deleted, as `PLAN_C=$PWD/constraints_plan_x.json`.
     Avoid `PLAN_C=$BOARD_CONSTRAINTS` alone: without the planner overrides it pours 20 mm PPHV corridors to the
     chargers' sense pins and onto a Kelvin filter pad (if you use it, `dropz` those). Set the `BUS4 --box` (in `plan.env`) to
     the rectangle that holds your pack FETs, fuse and shunt, where the pack switch's vias land.
   - Hand copper in `copper.txt`: `zone`/`box` at priority 40+ beats planner pours; `drop`/`dropz` removes planner
     copper in a box (`drop` also deletes the planner's vias inside the box, whatever layer you name; `dropz`
     keeps them: use `dropz` unless the vias must go); `unvia` removes a planner via that a hand via replaces;
     `shift dx dy` repeats a block for a mirrored port. Planner tracks of other nets crossing a hand zone are removed and re-routed later.
   - A net with no current in the constraints gets no planner copper and no power-pass track (Monolith: the 5 V
     bucks' switch nodes): pour it by hand between the switch pins and the inductor pad.
   - Connector pad pairs of one power net (USB-C VBUS): join them by hand on the far layer before routing. Left to
     the power pass they are joined straight through the escape channel of the CC pins. The same goes for any power
     join or planner power tree that would cross a fine-pitch escape channel (PP5V at the PD chip, the planner's
     F.Cu VBUS tree at the CC protector): lay it by hand round the channel, or `drop` the planner's piece.
   - Check capacitors by eye: they are not scored terminals, so the score does not see a bulk capacitor column or a
     shunt left off the FET drain. Join them with hand copper.
3. **Kelvin taps first.** For each current-sense shunt: put a tap via at the inner edge of the shunt pad in
   `copper.txt` (`via NET x,y`), and a tap line in `routes.txt` (`NET x,y REF.PAD`) from the filter resistor pad to
   that via. The router lays taps before anything else, on an inner layer, treating every other piece of the same
   net as an obstacle, pins them, and writes a 0.52 mm pour void round each tap via. Keep the net's own pour off the
   filter resistor pad (`dropz NET LAYER box`) so the tap is the only way in. Where no via site exists next to the
   pad, place the via by hand and add `void x,y`. Before choosing a tap site, check what is under the shunt: a
   bottom-side part or a planner via in the site blocks it (`L view` with the B layer; `unvia` the planner via, or
   put the tap via just off the pad with a short stub on the pad's layer).
   **Dry-run every change to `routes.txt` with `L joins <run>`** (2 min, no KiCad). A join takes the first legal
   path, and that path can wall in a neighbour's pin: the dry run lays the taps and joins, tries every signal net on
   its own, and prints `SHUT IN <net> ... opens when lifted: join NET x,y` for each net that can no longer get
   out. Move or re-lay that join (a hand `track` in `copper.txt` along the far side of the channel) until no
   `SHUT IN` line names a tap or join, then route. A net shut in "with every tap and join lifted" is boxed by parts
   or planned copper: look at the spot (`L view`), it is a placement or copper-plan fault.
4. **Route.** `L route <run>` (20 to 40 min on Monolith with the rip-up loop, by placement and machine). Pass 1:
   taps, then the power pass joins every piece that
   holds current-carrying pads with pinned tracks sized from current (0.4 mm to 1 A, 0.8 mm to 2 A, else 1.2 mm),
   widest current first, then all signals with rip-up, swap and knot re-ordering (plane nets wait). Passes 2..4:
   every net again, starting from the routes before, with every pour as KiCad filled it after the last pass; a
   connection KiCad reports open that the router counted as joined is pulled and laid again. Stops at 0
   unconnected, and also when two passes in a row leave the same nets open (a further pass rarely changes that;
   `STALL_STOP=0` runs them all), so there is no need to stop a route by hand. A route you do stop counts as a
   route. In each pass, nets still open after rip-up go to the **rip-up loop** (routes in the way are pulled and
   laid again under a growing price; pinned power and `routes.txt` joins may move, but only between their own two
   ends, and a guard undoes any step that cuts a terminal or hot-loop pad off), and if that leaves nets open, to
   **escapes**: the fine-pitch pins of those nets and their neighbours get a track out and a via site solved
   together per chip, reserved first, then laid as copper, and the loop runs again. Read the `rrr: done`,
   `rrr guard:` and `escapes:` lines of `route<i>.log`. `--no-rrr` / `--no-esc` turn them off (for comparison only).
   Then the **improve step** (4 to 5 min): the loose routes that cut most across the current the copper
   plan carries are pulled one at a time and laid again with that current priced (and the pack sheet priced
   higher than in the passes); a new route is kept only when it cuts clearly less and leaves every pour it crosses
   whole, and the whole step is taken only when KiCad finds the board no worse. It never opens a net.
   Then the **quiet step** (1 min): the sense, feedback and I2C nets of the board pack are laid again with a price
   on every cell near switching copper (same layer within 1.2 mm, straight over or under it on the next signal
   layer), taken under the same rule. Do not lay those nets by hand before you have seen what it leaves.
   Last, rip-up stubs are trimmed (`etidy`) and `rt` is scored with its own copper. Read `route<i>.log`
   (`routed`, `open:`, `DRC errors .., unconnected ..`), the `improve:` and `quiet:` lines (`quiet.log` names
   each net and its price before and after), the `SCORE rt` line and the `LOSS rt` line.
   After a small change (a hand track, one small part moved) use `L route <run> --keep` (or
   `--keep=$RUNS/<old run>/rt.routes.json` for a new run with the same placement): every earlier route that is still
   legal and still joins its net is laid again as it was, and only the rest is routed. This keeps a board that was
   closed from coming back with different nets open. Every net with a route that was not kept is printed
   (`not kept, routed again: NET (reason)`): read those lines when a hand-laid or quiet route matters to you,
   because that net was routed afresh. A board is rebuilt from its three text files plus its last
   `rt.routes.json` (`--keep=that file --no-improve --no-quiet`: on the fourth bench run's boards that gives the
   same loss to 0.005 W with nothing open); the text files alone give a different route. A kept route is checked
   for clearance to other nets only: if a kept route has a DRC error of its own, take that net out of the file.
5. **Close what stays open** (section below), then route again. Most fixes are a part or a hand track 0.1 to 1 mm
   from where it should be, not a router setting.
6. **Score with the board's own copper**, never the plan's: `SCORE rt` already does that (`L score <run> rt` to
   repeat). Expect routed loss above the plan. The `LOSS rt` line splits the difference: what tracks and via holes
   took out of planned copper (the figure to hold down: 0.11 to 0.13 W on the two December boards after the
   improve step, most of it via holes in the pack sheet under the top-side parts), apart from nets the plan left
   open and the router joined (PP5V: the join's own loss, 0.05 to 0.09 W, not a cut). If the first figure is well
   over 0.15 W, signals cut a sheet that carries current: the line names the nets; look at In2 and B.Cu.
7. **Clean.** `L clean <run>` (2-6 min): the shared cleanup redraws signal chains at 0/45/90 with one width per run,
   KiCad DRC checks it and anything flagged is put back. Then confirm the `SCORE clean` line still has 0 errors,
   0 unconnected and the same open-path list, and loss within about 0.01 W.
8. Hand `clean.kicad_pcb` to grading (layout-verify-and-grade). Hot loops are graded there, not here.

## Hot loops on the planned copper

`L hot <run> [board] [loop name part]` (1 min, no KiCad, free): the 3-D loop solve alone, on `cu` unless you name
another board. One line per loop: total nH, tier-1 limit, the best a bench board reached, the change since this
run's last solve, and every capacitor's own loop. Use it after each `L place` in stages 1 and 2, and once more on
`rt` after the first closed route: signal routes laid across a loop's copper (a sense or filter route between
the switch's ground pins and the second capacitor, on any layer) added up to 0.23 nH on a bench board, and the
router does not price that. A capacitor whose own loop jumped between `cu` and `rt` names the place: lay that
signal by hand in `copper.txt` round the loop, then route with `--keep`. When a loop is marked:
1. `L moves`: a `HOTVIA` line means the return pins have no room for a via (placement; see layout-placement).
2. `L view <run> x0 y0 x1 y1 --board=cu --layers=F,In1`: the switch's ground pins and the first capacitor's ground
   pad each need a ground via in or beside the pad, and the top copper between capacitor and switch must not be
   cut by a track or via of another net. Add `via GND x,y` lines in `copper.txt` where the planner laid none
   (a back-side pad of another net under the spot shorts: `L place` then shows a DRC error).
3. Solve again and keep the change only if the loop fell. Two ground vias in the FET's ground pins took a loop from
   0.97 to 0.78 nH; a via at the capacitor alone took 0.02 nH.

## Closing open connections

With the rip-up loop and escapes on, a board from a sound placement should close with no hand copper; hand
closures are now rare. When a net stays open after `L route`: read the last `escapes:` line. A pin named
"without a site" has no room for a via next to it once its neighbours have theirs: that is a placement or
copper-plan fault, fix it with the table below (move the part in front of the row, open a via site), then route
again. Do not add a hand track first. If no `escapes:` line names the net's pins, the net is not boxed at a chip:
look at the spot and treat it as below. If the `rrr iter` lines of `route<i>.log` say `0 routes pulled` round after
round, no other net's route is in the way: planned copper or parts wall the net in (fix the copper plan or move
the part). A `RRR GUARD FAIL` line means the loop was undone because a pinned join
could not move without cutting a pad off: look at that join (`L joins`).
The number after a pin is how many legal escapes it had: `(0)` means no track and via site fits next to the pin at
all (boxed by parts or planned copper); a larger number means sites exist but the neighbours' escapes took them.
Bench example (seventh-sonnet, 2026-12-11): `4 without a site (U501.8(507) U501.16(368) U501.19(0) U505.12(0))`,
with Port 2 CC and I2CC_SCL open after every pass. The Port 2 PD cluster was copied from Port 1 shifted
(-18, -4.8) mm, but its connector J501 sits only 13 mm west of J401. So the CC protector U505 landed west of hole
H102, 3 mm in front of the PD chip U501's north pin row, with the VBUS join and PP5V copper between them. The fix
is to move U505 (to its connector as U405 sits to J401), not to route by hand.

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
| `L sites` / `L joins` print `NOSITE` for a pin | Its neighbours use up every legal via site near it. The line names what takes the sites (board edge, a connector's drilled pads, a back-side part, the parts either side): move the named part 0.3 to 0.5 mm, or lay that pin's escape and via by hand first |
| A pin with no via site at all | Move a neighbouring ground or plane via 0.3 to 0.5 mm (`unvia` + `via` in copper.txt) to open one; then a small move of a small part (moves.txt) |
| The same knot on the second, mirrored port | Copy the first port's hand lines with `shift dx dy` where the parts are twins; check each against the picture, a part that is not a twin breaks the copy |
| A `join` line closes its net but shuts in a neighbour | `L joins <run>` names the net and the join (`SHUT IN`). A join takes the first legal path: lay the piece by hand (`track`) where the order of nets in a channel matters, or move the join's start point |
| A knot the router reports "knot ... still open" | Usually needs one of the above; the router's knot step already tried every order of up to 5 local nets |
| A pour piece open ("zone to zone" in DRC) | DRC prints zone corners, not the gap: find the filled island with no via of the net and join via-to-via or pad-to-via. Two overlapping zones of one net are not joined |
| Router puts a via in a pour and DRC complains later | Vias are allowed to nick a pour (KiCad refills round them) but never across a pour's only neck |

## Router behaviour you rely on (route/er.py, route/eroute.py)

- Grid 0.05 mm on F, In2, In3, B (In1/In4 are ground planes, reached by via only). Exact clearances: 0.15 mm,
  0.25 mm HighCurrent copper to signals, 0.25 mm to edge and bare holes, vias 0.45/0.3.
- **Generated pours are not walls.** A track may cross a pour of another net at a price that grows with depth;
  KiCad refills round it. A route that would split a pour or cut a pad off it is refused. (Hand board: 50 open
  signal connections became 20 with this alone.)
- **Soft-pour crossing price.** Plane pours (board.sh `SOFTNETS`) cost nothing to cross unless priced. A soft pour
  that carries current needs `--softpen=NET:LAYER:PRICE` (Monolith default `PACK_P:2:1.0`, set in
  `EROUTE_OPTS_DEFAULT`): routed loss 1.27 W became 1.14 W. At 2.0 one I2C net stays open in every pass.
  Override per run with `EROUTE_OPTS="..." L route <run>`; several sheets: `--softpen=PACK_P:2:1.0,GND:5:0.5`.
- Fewer stair steps: `EROUTE_STAIR_PASSES=1 L route <run>` prices stair steps while routing (stair runs about 40 to 10
  on one bench board, 1 to 3 % more track), but on that board it left one or two nets open. Try it on one route and
  keep it only if that route closes; otherwise route without it (the retree step after routing halves stairs safely).

- **Price by planned current (the improve step).** `L place` writes `cu.jmap.npz`: for every power net and layer,
  the current per mm of width the planned copper carries, in x and in y. A track step across that flow pays
  10 per A/mm (at most 60 per cell), a step along it a quarter of that (the track and its clearance still take
  0.6 mm of width out of the sheet), a via 30 per A/mm summed over the layers. So tracks may run along the return
  current of the bottom ground sheet nearly free and pay to cut across it, most beside a loaded terminal. On the
  two boards of the December rerun this took the routed loss from 0.937 to 0.844 W and from 1.532 to 1.462 W with
  every net still closed. Since then the step also lays again routes that join three or more pieces, joins a
  plane sheet again when a new route parts it (before, such a route was thrown away), and prices the In2 pack
  sheet at 6 per cell (`IMPROVE_OPTS` in the board pack: signal tracks on that sheet were measured at 0.07 to
  0.08 W on each third-run board, its via holes at 0.05 to 0.07 W): 1.182 to 1.109 W and 1.075 to 1.004 W on
  those boards, nothing open. A second round (`IMPROVE=2`) adds under 0.01 W. `FLOW_FROM_START=1 L route <run>` prices every pass
  as well: 0.81 to 0.86 W on the board that routes easily, but more nets left open on a tight one, so it is off by
  default. What the step cannot win back is copper the placement itself spends: a chip's signal vias in a row beside
  a 10 A connector pin (each via's clearance hole perforates every sheet there), or a join you asked for at 0.8 mm.
  The planned current is the guide for hand work too: keep signal lanes off the bottom layer where it carries the
  return of the stage FETs and the connectors, and run them along the flow, not across.
- **Pin-access price.** The 0.7 mm strip in front of each fine-pitch pin is expensive for other nets, and a foreign
  via within 0.45 mm of it more so (open connections after pass 1: 24 to 14).
- **Real fills between passes**: later passes read pours as KiCad filled them (`--fills`). A raster that says
  "touching" is not KiCad's "connected"; KiCad wants overlap.
- **Knots**: when rip-up and swap fail, the loose routes of the local nets are pulled and laid again in every order
  (60 s cap per knot).

## Traps (short; evidence in references/traps.md)

- Zones with several outlines lose all but the first when KiCad saves again; the kit writes one zone per outline.
  If you write zones yourself, do the same, and compare pour areas before and after a route.
- A signal on a pour layer is a cut in that pour. Signals on In2 cut the PACK_P sheet: routed loss 2.4 to 2.9 W
  until it was priced (and on another board, until the 10 A path got a solid bottom-layer trunk). A cut pour shows
  no open item, only a loss several times higher: always score with own copper.
- Straps on a half-ounce inner layer keep a path joined but not low in resistance; the high-current path must be a
  wide hard trunk. Keep the trunk one width with straight edges (a 26-width snake was marked down by eye).
- Never leave power paths to the signal router: 0.85 W became 2.5 W.
- Start and end every hand track on a pad or via centre. An end 0.025 mm short of a pad counts as joined in the
  router's model and open in KiCad: the router then never routes it and the route is wasted.
- Do not run `L place` on a run whose route is still trimming or scoring; use a new run name.
- `power_open` no longer lists the ports' PP5V after `L place` when the planner's late joins reached the PD chip's
  pin 34 (see step 1). If one is listed, its `late joins` line says why.
- Stop a run by its process id. `pkill -f "layout.sh route <run>"` also kills another user's run of the same name.
- Join pour pieces through hard copper (via-to-via, pad-to-via); a pour-to-pour link is cut again by the next refill.
- A tap via inside a pour of its own net is not a tap (it senses the pour). The kit voids pours round tap vias.
- A hand via beside a planner via passes DRC errors but overlaps drills: read the DRC warnings, `unvia` the planner one.
- Do not edit a shell script or the three text files while a run is reading them.
- Two routes of the same board can differ by a few connections; judge changes of 1 to 3 open as noise. To hold
  a result while you change one thing, route with `--keep`. (Until December two builds of the same text files
  reached the router with their copper in a different order, KiCad's random ids; the dump is sorted now.)
- Before a copper rebuild run `L hcheck <run>` (seconds): it tests the hand tracks and vias of `copper.txt` against
  pads, planned copper and each other, with the board's own clearances (it prints them: Monolith 0.15 mm, 0.25 mm
  HighCurrent to small-signal tracks and vias), pads by their real outline, after applying the file's `drop`,
  `dropz` and `unvia` lines. `L pieces <run> NET` lists the pieces an open net is in after a route;
  `L prox <run> VICTIM AGGR,AGGR` lists where a quiet net runs beside switching copper.
- Do not shrink protected copper for tidiness: the cleanup pass leaves pour nets, switch nodes, Kelvin and
  gate-drive pairs (tidied only within 0.35 mm) alone on purpose.

## Worked examples (in the `monolith` pack, when the checkout carries them; expected numbers)

Both are finished routes on earlier placements. They show the file formats in use and what a closed board's
hand lines look like; their coordinates belong to their own placements and do not transfer to yours.

```
L init e1 example                                     # copies moves/copper/routes.txt into the run
L place e1 $RUNS/e1/moves.txt                         # 2-3 min: loss 0.923 W, 0 DRC errors, PP5V x2 + GND open
L route e1                                            # 11.5 min: 3 passes, 0 unconnected, 0 DRC, 1.144 W
L clean e1                                            # 2 min: 128 chains redrawn, 0 / 0, 1.154 W
```

Pass 1 leaves 2 nets open (SDA, Port 2 I2CC_SCL; 27 KiCad items with pour pieces), pass 2 one, pass 3 none.
304 DRC warnings remain (mostly pour-neck "connection width"); read them before fab.

Both examples are older than the top-side-only rule: the second has 18 small parts on the bottom side, the check
reports `BOTTOM` for it, and its `plan.env` carries a switch so the kit still builds it. Read them for the file
formats and the copper technique, not for where parts go.

A second worked example, on a different placement with no pin-escape recipe (only where the checkout has an
`examples` folder; a clean-start checkout has none and you do not need it):
`tools/layout/boards/monolith/examples/team-b/` (`L init b1 tools/layout/boards/monolith/examples/team-b`, then
place, route, clean: 0 unconnected, 0 DRC, 1.053 W, hot loops 5.60 nH). Its `copper.txt` shows tap vias beside
bottom-side parts, connector VBUS pairs joined on B.Cu, a three-pin CC escape laid in lanes, and one port's hand
lines copied to the other.

---
name: layout-placement
description: Place the parts of a power board (the Monolith USB-PD power bank or a board pack like it) from a clean start board that holds only the mechanically fixed parts, as a moves file checked by script in seconds, rendered, then screened with the copper planner, before any routing. Also covers adjusting an existing placement. Use when asked to place or re-place a board, when a route fails at a part, or when power parts sprawl in the picture.
---

# Placement from a clean start

The start board holds only what the mechanics fix: connectors, holes, wire pads, test points, thermistors, and
whatever the enclosure pins down. Every other part is parked beside the board at 0 degrees. You place all of them,
**on the top side**: the bottom side carries only the fixed parts (owner's rule; assembly is on one side).
You edit one text file, `moves.txt`: one line per part (or one `beside` / `row` / `twin` line for several), each with
its reason in a `#` comment. Tools turn it into `placement.json`, check it and draw it in seconds, and screen it with
the copper planner in minutes. All commands run from the repo root as `tools/layout/layout.sh ...` (shown as `L`).
Tool and syntax reference: `references/tools.md`. Board facts for Monolith: `references/monolith.md`. Evidence for
every rule: `references/evidence.md`.

What a good placement is, in the owner's order: hard limits first (no overlap, every power path joined, 0 DRC, every
hot loop tier 1), then ringing (hot-loop nH), then losses. Loop area and power paths matter more than wire length.
The owner judges placement by eye from the picture and rejects a board whose power parts sprawl, or whose power path
doubles back, even when every number passes. **Look at the render before calling anything good.**

There is no earlier placement to lean on and none to copy. The fixed parts, the schematic and the rules below decide
where things go. A clean-start checkout has no finished examples (no `examples` folder in the board pack); in a
full repository that has them, read them only after your own floorplan is written down, as a cross-check, not as
a source of coordinates.

## 1. Read before you place anything (30 to 45 min, no moves yet)

1. `L init <run>` then `L render-place <run>`: the start board. Read `<run>/place.png`: where the connectors, wire
   pads, fixed inductors and keep-outs are. `L parts <run>` lists every schematic section with its parts (`=` fixed,
   `*` not placed).
2. Read the board's constraints (`$BOARD_CONSTRAINTS`): `hot_loops` (switch pins, first capacitor), `draw` (each
   stage: FETs, inductor, input / output capacitors, shunts), `kelvin`, `serves` (which pin each capacitor serves),
   `nets` with `kind: power` and their currents. Read `references/monolith.md` for this board's fixed parts.
3. `L parts <run> "<section>"` for each section: values, courtyard sizes, what each pad connects to.
   `L parts <run> REF` for one part: per pad the other pads on its net. `L pinmap REF` for every chip: the side a pin
   is on is the side its part goes, and the side its net leaves by (turn the chip in `moves.txt` and run it again).
4. **Trace each power path on paper from terminal to terminal** (connector, switch chip, shunt, input capacitors,
   FETs, inductor, FETs, shunt, pack rail, protection FETs, fuse, pack pads) and write it down with its current.
   The path's order is the order of the parts on the board.
5. **Budget the area.** Add the courtyard areas of each section (sizes are in `L parts`), add 60 to 100 % for
   copper, vias and escapes around power parts and fine-pitch chips, and give each block a rectangle on the board.
   Write the floorplan as comment lines at the top of `moves.txt` before the first move: block rectangles, where
   each power net enters and leaves each block, where each small-signal block goes. Everything has to fit on the
   top side, so add the block rectangles up against the free top area before the first move; if they do not fit,
   shrink the allowances of the small-signal blocks first, never a hot loop's or a fine-pitch chip's.

## 2. Floorplan rules (each one paid for; evidence in `references/evidence.md`)

- **The fixed parts anchor the plan.** A port's parts start at its connector; a stage is built round its fixed
  inductor; the pack side sits at the pack wire pads. Draw the power path as a line between those anchors first:
  it should run one way, without doubling back, and two ports' paths should not cross.
- **Switch chip right at its connector** (USB-PD controller under its USB-C connector, within about 11 mm), port
  protection between the connector's signal pads and the chip.
- **Each small buck beside the load it feeds** (within about 8 mm of the connector / chip that takes its output).
  A converter stranded in the middle of the board is the most visible flaw in the picture, and its output net then
  crosses the board.
- **Input shunt between the switch chip's output pin and the stage's input capacitors**, current pads in line with
  the path; output shunt between the stage and the pack rail. Kelvin taps leave from the inner pad edges as a pair,
  so keep the sense-filter parts on that side and the chip's sense pins facing them.
- **Hot loop first inside every converter** (section 3): switch and first capacitor before any other part.
- **Controller beside its stage with the gate-drive pins facing the FETs**; bootstrap parts and gate resistors
  between them.
- **Protection FETs turned so their output pads face the pack pads**; fuse at pack+, sense shunt at pack-, gauge and
  protector beside them with the cell-sense filters at their pins.
- **Repeated blocks share one design.** Place the first copy, then `twin REFS [dx dy]` the rest. Fixed parts decide
  the offsets: where two anchors of a repeated block are not the same distance apart as two others (connectors
  against inductors, say), the block splits into pieces with different offsets. Give each part that cannot be
  copied its own line with the reason.
- Keep a channel free between large blocks and a via field beside every fine-pitch chip: the cross-block signals
  and the plane vias go there.
- **Top side only.** Every part you place goes on the top side, small-signal parts included. A `B` in `moves.txt`
  is a hard failure (`BOTTOM` in the check, a failed gate line in the grade) and `L place` plans no copper for it.
  When the top looks full, the answer is a tighter floorplan (rows of small parts at 0.1 to 0.15 mm, pull-ups and
  filters stacked at their chip, blocks reshaped round the fixed parts), not the other side.
- Radio modules keep their antenna keep-out; quiet analog (gauge, sense filters) stays away from switch nodes and
  inductors.

### How the owner places, stage by stage, and the picture for each stage

1. **Macro first: power flow and data flow from the connectors.** Find where power enters and leaves (Monolith: cell
   wires at the bottom, USB ports at the top, so power runs bottom to top) and where data links cross between
   blocks. Park each section as a rough cluster of its big parts, then run `L flow <run>` (also part of every
   `L moves`). Read `<run>/flow.txt` first: a character map with one letter per section, then the power tree edges
   with current and length and the data links; `<run>/flow.png` shows
   every section as a shaded area, each power net as a tree between sections as thick as its current, and the data
   links between blocks. Power should run one way, without doubling back or one power tree crossing another
   (`WARN CROSS`). Repeated circuits (Port 1 / Port 2) go in parallel, shifted or mirrored, not necessarily side by
   side (`NOTE REPEAT` says which section breaks the pattern). Fix the macro picture before any small part.
2. **Inside each block, most sensitive to least sensitive, around its core chip**: hot-loop capacitors, then
   decoupling, then sense filters and feedback, then programming resistors and pull-ups.
3. **Route each block before the next one** (`L block <run> <chip>`, 1-3 min). The pins a trial route leaves open
   at a block are where the real route leaves nets open hours later; on the tenth bench board it named the same
   charger and PD-chip pins three real routes left open. Give that chip edge room while the neighbours are not
   placed yet: a `SPREAD` (the whole row in front of the edge pushed out) cleared Port 2's three real opens on that
   board, while single-part `FIX` nudges on a full board mostly moved the trouble to the next block (10 opens
   against 6 to 10 before). Then go on.
4. **Short paths, but budget fan-out room.** The more signals leave one spot, the further the neighbours stand back,
   including parts of the chip's own circuit. `L render-place` draws an amber band in front of each busy chip edge,
   sized for the signals leaving it; it turns red when other parts cover more than a quarter of it. The same findings
   are text: `WARN FANOUT` / `STITCH` / `MOUTH` lines after every `L moves`, all of them in `<run>/room.txt`. Test a "move these
   back" idea with `L try <run> snippet.txt` (a local trial route, about 30 s) before keeping it.
5. **Know what each passive's ends do.** Both ends back to the chip: place it tight, no via. One end on GND or 3V3:
   that end just stitches to the plane, so it needs a via spot beside it (a black dot for GND, blue for 3V3 in the
   picture; a red ring means no via fits there).
6. **Know the pours underneath, planned or present.** Violet areas in the picture are the mouths where a 1 A+ pour
   reaches a chip pin: keep other parts out. After `L place`, read the copper pictures before tightening a block
   that sits over a pour.

## 3. Order of work

Blocks in order of current: the main stages, then the switch chips at the connectors, the pack side, the small
bucks, then controllers and their programming parts, then the small-signal blocks. Inside a block:

1. Main chip or FETs: explicit spot and turn. Power pins face their source or load; pins of nets that leave face
   the side they leave by. Try at most three variants.
2. Hot loop: first capacitor with its supply pad within 1.5 mm of the switch's supply pads and its return pad within
   1.5 mm of the return pads (pad edge to edge), on the same side, no pad of another net between, free room beside the
   return pad for vias. Then the other capacitors of that loop behind it, same orientation.
3. FETs at the inductor pads, bootstrap parts, gate resistors on the driver side, shunts in the current path.
4. The chip's own resistors and capacitors at their pins, most constrained first (`beside REF CHIP.PIN SIDE`), each
   capacitor's pin-net pad facing the pin (`serves` names the pin). GND and the plane nets are never the target pin.
5. `L moves <run>` after every few lines; fix FAIL lines at once. When a block is done, look at its picture
   (`L render-place <run> --window=...`) and copy it to its twin before starting the next block.

Place the big parts of every block first (one pass over the whole board, a dozen lines), look at the picture, and
only then fill in the small parts. A floorplan that does not fit is cheap to change at that point and expensive later.

## 4. Fine-pitch pins (QFN, 0.4 to 0.65 mm pitch)

- Keep 0.4 to 0.5 mm free between a fine-pitch chip and its neighbours, except the one part whose pad faces a pin.
- **No two-pad part in front of a pin row unless its pads are those pins' nets** (`FRONT` warning). A capacitor
  0.6 mm over four gate-drive pins trapped all four; moved 1.7 mm and turned over its own two pins, every pin routed.
- A capacitor that serves a pin may stand 0.3 to 0.5 mm over it, upright (radial). Standing capacitors over a pin row
  also keep power copper from running along the row.
- **Pull-up / pull-down rows 2.5 mm from the pin row**: each signal that leaves needs a via between chip and row.
- **Keep the channel between a chip and its capacitor row free** for the vias of the signals that end there.
- **A free via spot per leaving net, an own via spot per plane-net pad** not tied to the exposed pad (`NOVIA`).
  `L sites <run>` tests this with the router's own rules (1 min): a through via needs 0.15 mm to every pad on
  every layer, 0.25 mm to the board edge and to drilled pads and holes. So these take via sites away and the
  picture does not show it: a column of small parts 1 mm from the board edge, a part under a connector's signal
  pins, a gap between two chips too narrow for a via row (under about 1.1 mm for one row), the fixed back-side
  capacitors under a chip's corner, a connector boxed by its own tooling holes. `FAIL SHUTIN` = a net with no path
  at all, move a part; `WARN NOSITE` = a pin whose neighbours take every site, the line names what is in the way.
  A placement that passes bare can still fail once the copper plan is on it: `L joins` runs the same check on the
  planned board with a trial route of the signals (4 min in all). On the third bench run both placements passed
  bare and the first routes left 10 to 17 connections open; on the planned board the check names them
  (`SHUTIN` for three nets at a CC protector, `BOXED` with the nets in the way for the rest). Fix what it names
  before the first `L route`: a route costs 50 minutes to 2 hours and tells you the same thing. Treat every `BOXED`
  line as a net the full route will leave open, together with the nets it lists as in its way: on the fourth
  bench run the dry runs named four nets at fine-pitch pins of the PD chips and the gauge filter that the routes
  then left open one at a time, each costing a route. Give the whole group its escape at once (a fan of short
  hand tracks and vias off the chip's pin row in `copper.txt`, or 0.5 mm more room between the rows) and run the
  dry run again until the lines are gone. Also look at what the planner's own copper covers after `L place`: a
  power join or inner zone laid over a chip's signal pins walls them in and no check names it (`dropz` or a hand
  join on an inner layer frees them).
- **The CC / SBU protector of each port** (U405, U505: small QFN with drilled thermal vias under it, between the
  connector and the PD chip) knots more nets than any other part: CC1, CC2, C_CC1, C_CC2, SBU and VBIAS all leave
  it on F.Cu through 0.25 mm gaps. Keep 1 mm free on the two sides those pins leave by, keep the planner's PP5V
  and VBUS copper and your own VBUS vias out of those gaps (`L joins` shows it when they are in), and stand its
  capacitors on the far side of the pins they serve.
- **The PD chip's small supply pins** (Monolith: PP5V pin 34 and the second VBUS pin 32 of U401 / U501) are joined
  by the copper plan itself (`late joins` lines in `plan.log`, printed by `L place`): a short checked track from
  the pin to its capacitor or to the net's pour, through a via when the lane in front of the signal pins would be
  crossed. It can only do that if the pin can get out: stand the pin's own capacitor (C407 / C507 for pin 34)
  straight in front of that pin with its pad of the same net toward it, and leave a via-sized gap (0.9 mm) in
  front of pin 32. A line `boxed in by the parts beside it` means the planner found no way out and the router's
  power pass will join the pin across the neighbouring pins' lanes: move the part that stands in front of the pin.
- **Shunts upright beside QFN pins**, never lying across a pin row (a lying shunt walled three pins).
- Escape yard: a strip in front of a pin row kept free of parts and walled by small parts so the planner's power
  copper cannot leak in. Check it with `L yard <run> x0,y0,x1,y1` ("yard closed").

## 5. The loop

```
edit moves.txt (a block or a few parts per round, reason in the comment)
L moves <run>                       # seconds: placement, check, <run>/place.png. FAIL = fix now. WARN = read
L render-place <run> --window=...   # zoom on the block; Read the PNG
... until no part is UNPLACED and there is no FAIL line ...
L look <run> --place                # seconds: parts.png with every power-path link drawn and its length; a fresh
                                    # reviewer writes findings.json; L look <run> --place --check. No open reject
L place <run> <run>/moves.txt       # ~3 min: placement -> copper plan -> DRC -> DC loss; prints SCORE
L loose <run>                       # power pads off the copper although power_open is empty: must print none
```
The placement review (`L look --place`) is where a scattered power path is cheap to catch: a line over about 20 mm,
or three times its twin's, or through another block is a reject, and after routing it costs the whole route. Give
the `look_place/` folder to a reviewer that did not place the board (`skills/layout-verify-and-grade/references/
picture-review.md`); read `parts.png` yourself every round as well.
`L moves` costs nothing: run it as often as you like. `L place` refuses while any part is still beside the board
or on the bottom side.
Budget 12 `L place` screens for placement. Read the SCORE line in this order: `power_open` (empty, or only what the
board allows; any other open power net also prints a `WARN POWEROPEN` line with its pads under the LOSS table),
`drc_errors` 0, then loss. Under it `L place` prints a `LOSS` table: the loss of every power net
beside the lowest a bench board reached, with `<- ... over the best` on the nets more than 0.02 W over
(`L loss <run>` prints it again). A marked net is a placement matter: the two parts its current runs between
(the table names the lossy terminal) sit far apart or have other parts between them, so the planner's copper is
long or narrow. Bring them pad to pad, or clear the lane between them, and plan again. On the bench boards the
spread per net was large (fuse to charge FET 0.07 to 0.15 W, PD chip to input shunt 0.003 to 0.08 W, shunt to
FET 0.005 to 0.05 W, connector to PD chip 0.04 to 0.11 W): the marked nets of one board added up to 0.2 to
0.4 W, more than routing costs. On the first `L place` of a floorplan the copper recipe may not fit it:
read the recipe order in layout-power-and-routing step 2 before judging the placement by `power_open`.

Screen the hot loops after every `L place` while you place, not once at the end: `L hot <run>` solves all seven
on the planned copper in about a minute, needs no KiCad and counts against no cap. It prints each loop beside the
best a bench board reached and marks the ones more than 0.1 nH over it. What `L hot` shows on `cu` is the floor:
the placement and the copper plan set it, and routing can only add to it (0.01 to 0.23 nH on the bench boards).
Do not freeze a placement with a marked loop. What moved loops on the bench boards:
- **Vias in the switch's return pins.** The loop closes through the ground plane under the parts, so the switch's
  ground pins need vias in or right beside them (the planner lays them when there is room). A pack-leg FET whose
  ground pins stood over the non-ground pad of a fixed back-side capacitor (C421, C521) had no room: 0.97 nH
  against 0.79 nH with the block moved 1.4 mm. The check's `HOTVIA` line names this; move the block until it is gone.
- **Do not trust the eye for the first capacitor.** Centring it on the FET made one loop worse (0.97 to 1.04 nH).
  Move, `L place`, `L hot`, and keep what the solver says; one try costs 3 minutes.
- **The first capacitor of a converter chip** (supply and ground pins side by side on one edge: the 5 V and 3V3
  bucks) is the other way round: centred on that pin pair, pads facing the pins, courtyards touching. One pad
  level with its pin and the other 0.5 mm off measured 0.88 and 0.74 nH; centred, 0.76 and 0.68 nH. The check's
  `HOTFIT` line prints the move line for that spot; take it, then confirm with `L hot`.
- **The second capacitor** of a 5 V buck 10 mm from its chip costs about 0.1 nH per loop against 3 to 5 mm.
Before you stop, also screen routability with one trial route (`L route <run>`, 15 to 25 min),
which tells more than any estimate.

Stop placing when (a) the check has no FAIL, (b) power_open is clean, DRC 0, every hot loop tier 1, (c) the trial
route's open connections each have a cause that is copper-plan work and not a part in the way (pins wrapped by their
own stage's pour, QFN ground pins, signal pins under protection chips), and (d) the full picture passes section 2:
the power path reads as one line per port, repeated blocks repeat, nothing sprawls.

For a blocked connection: find the cause first (`L view <run> x0 y0 x1 y1 <net>` on the copper board, `L pinmap`),
then make the smallest move of one small part. Never move a power-stage or hot-loop part to fix a signal.

## 6. Traps (each cost a round)

- The placer's or your eye's "hot loop is tight" is not the planner's. A capacitor 0.27 mm off its spot left no room
  for return vias: the loop and GND at the buck opened. Screen after every hot-loop change.
- A capacitor's ground pad over a bottom-side pad of another net cannot get a return via: the loop does not close.
  The start board's bottom-side fixed parts are in the picture's right half; check under every hot-loop capacitor.
- `power_open` empty does not mean every pad is joined: a 5 A VBUS pad sat off the copper unseen. Run `L loose`.
- More planner escape room (`--plan="--escape=0.8"`) lowered blocked connections and opened a supply at a chip. Not usable.
- "no room for a via" in `plan.log` is not an open; only `power_open` counts.
- The copper recipe is tuned to a placement. A `plan.env` beside `moves.txt` without the `--pinesc*` options is the
  first thing to try on a new floorplan, and the pack-rail copy box (`BUS4 --box`) must enclose your pack switch
  (recipe order: layout-power-and-routing step 2). Read `power_open` and `L loose` after the first `L place`.
- `beside` on the first capacitor of a hot loop can pick a turn that fails `HOTCAP` (it lines one pad up, the loop
  needs both). Give that capacitor its turn yourself (`rN`) and read the check.
- A pad over a tooling hole or a wire pad of a fixed part fails `HOLE`: such holes can lie outside the fixed part's
  courtyard, so no overlap line warns of them.
- Do not round coordinates between runs: a 2 nm pad shift changed the planned copper. Keep the numbers as written.
- Loss has noise in the 4th decimal; compare at 0.01 W. Two trial routes of one board differ by about 4 connections.
- `check-place` allows courtyards to overlap by 0.06 mm; KiCad's DRC does not (`courtyards_overlap` is an error).
  Leave a real gap (0.1 mm or more) between parts.
- `twin` copies spot, turn and side at the moment the line runs: put it after the last line that moves its source,
  and re-run after every change to the first copy. A glob in a `twin` line leaves out fixed parts and parts not
  yet placed (it says how many).
- A turn (`rN`) is counted from the start board's orientation. On a clean start every movable part is parked at
  0 degrees, so `r90` is the footprint turned 90 degrees, clockwise in the picture: a pad on the west side goes to
  the north side. KiCad counts the other way and shows the same part at 270 (or -90) degrees, in the board file and
  in any dump of it. `L pinmap REF <run>` shows which pad then faces where.
- Never pipe a long command into `head`: it is killed before it writes its files.

## 7. Adjusting an existing placement

When the pack's start board is already placed (or you start from a finished `moves.txt`), the same file takes
relative moves (`REF +dx +dy`, `nudge`). Read the picture and the check first, list the FAIL lines, and fix causes in
the order of section 2: a stranded converter, a hot-loop capacitor off its pins, a walled pin row. Keep the reason on
every line. The limits of this mode: about 50 moves change what the check flags, not the floorplan; if the power
path doubles back, place again from the clean start.

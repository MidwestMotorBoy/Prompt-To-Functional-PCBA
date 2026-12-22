---
name: layout-placement
description: Place the parts of a power board (any board pack - USB-PD, converters, motor drivers, battery boards) from a clean start board that holds only the mechanically fixed parts, as a moves file checked by script in seconds, rendered, then screened with the copper planner, before any routing. Also covers adjusting an existing placement. Use when asked to place or re-place a board, when a route fails at a part, or when power parts sprawl in the picture.
---

# Placement from a clean start

The start board holds only what the mechanics fix: connectors, holes, wire pads, test points, thermistors, and
whatever the enclosure pins down. Every other part is parked beside the board at 0 degrees. You place all of them,
on the top side when the board's rules say `top_only` (one-sided assembly: the bottom carries only fixed parts).
You edit one text file, `moves.txt`: one line per part (or one `beside` / `row` / `twin` line for several), each with
its reason in a `#` comment. Tools turn it into `placement.json`, check it and draw it in seconds, and screen it with
the copper planner in minutes. All commands run from the repo root as `tools/layout/layout.sh ...` (shown as `L`).
Tool and syntax reference: `references/tools.md`. Evidence for every rule: `references/evidence.md` (gathered on
Monolith). Monolith's board facts and its board-specific placement lessons: `references/monolith.md` (read it when
the board is Monolith, or to see a worked answer; its refs and numbers do not transfer).

What a good placement is, in the owner's order: first the hard limits, where a violation means the part will not
work (no overlap, every power path joined, 0 DRC, every hot loop tier 1, top side where required); then ringing
(hot-loop area, nH); then losses, which go with thermal spreading. Loop area and power paths matter more than wire
length. The owner judges placement by eye and rejects a board whose power parts sprawl, or whose power path
doubles back, even when every number passes. **Look at the render before calling anything good.**

There is no earlier placement to lean on. The fixed parts, the schematic and the rules below decide where things
go. In a full repository a pack may hold finished examples; read them only after your own floorplan is written
down, as a cross-check, not as a source of coordinates.

## 1. Read before you place anything (no moves yet)

1. `L init <run>` then `L render-place <run>`: the start board. Read `<run>/place.png`: where the connectors, wire
   pads, fixed inductors, holes and keep-outs are. `L parts <run>` lists every schematic section with its parts
   (`=` fixed, `*` not placed).
2. Read the board's constraints (`$BOARD_CONSTRAINTS`): `hot_loops` (switch pins, first capacitor), `draw` (each
   stage: FETs, inductor, input / output capacitors, shunts), `kelvin`, `serves` (which pin each capacitor serves),
   `nets` with `kind: power` and their currents; and the placement rules (`fixed`, `near`, `power_parts`, twin
   offset). Layer stack: the template board (which layers are planes, which carry pours).
3. `L parts <run> "<section>"` for each section: values, courtyard sizes, what each pad connects to.
   `L parts <run> REF` for one part: per pad the other pads on its net. `L pinmap REF` for every chip: the side a pin
   is on is the side its part goes, and the side its net leaves by (turn the chip in `moves.txt` and run it again).
4. **Trace each power path on paper from terminal to terminal** and write it down with its current: input
   connector, protection, switch or controller, sense shunt, input capacitors, switches, inductor, output
   capacitors, output shunt, output switch or fuse, output connector / load / pack. (A motor driver: supply
   connector, reverse protection, bulk capacitors, each half-bridge leg with its ceramics, low-side shunts to
   ground, motor terminals.) The path's order is the order of the parts on the board.
5. **Budget the area.** Add the courtyard areas of each section (sizes are in `L parts`), add 60 to 100 % for
   copper, vias and escapes around power parts and fine-pitch chips, and give each block a rectangle on the board.
   Write the floorplan as comment lines at the top of `moves.txt` before the first move: block rectangles, where
   each power net enters and leaves each block, where each small-signal block goes. Add the block rectangles up
   against the free area of the side you may use; if they do not fit, shrink the allowances of the small-signal
   blocks first, never a hot loop's or a fine-pitch chip's.

## 2. The owner's method, stage by stage

0. **Macro first: power flow and data flow from the connectors.** Find where power enters and leaves and where
   data links cross between blocks. Park each section as a rough cluster of its big parts, then run `L flow <run>`
   (also part of every `L moves`). Read `<run>/flow.txt` first: a character map with one letter per section, then
   the power tree edges with current and length and the data links; `<run>/flow.png` shows each section as an
   area, each power net as a tree between sections as thick as its current, and the data links. Power should run
   one way, without doubling back or one power tree crossing another (`WARN CROSS`). **Parallel circuits are laid
   out in parallel** (two ports, H-bridge legs, phases): the same arrangement shifted or mirrored, not necessarily
   side by side and not always symmetric where the fixed parts are not (`NOTE REPEAT` says which section breaks
   the pattern). Fix the macro picture before any small part.
1. **Inside each block, most sensitive to least sensitive, around its core chip** (or switch pair): hot-loop
   capacitors, then decoupling, then gate drive and bootstrap, then sense filters and feedback, then programming
   resistors and pull-ups. Route each block before the next one (`L block <run> <chip>`, 1-3 min): the pins a
   trial route leaves open at a block are where the real route leaves nets open later. Give that chip edge room
   while the neighbours are not placed yet: a `SPREAD` (the whole row in front of the edge pushed out) cleared
   three real opens on a Monolith port, where single-part `FIX` nudges on a full board mostly moved the trouble.
2. **Short paths, but budget fan-out room.** The more signals leave one spot, the further the neighbours stand
   back, including the chip's own passives: leave room for the chip's own fan-out. `L render-place` draws an amber
   band in front of each busy chip edge, sized for the signals leaving it; it turns red when other parts cover more
   than a quarter of it. The same findings are `WARN FANOUT` / `STITCH` / `MOUTH` lines after every `L moves`, all
   in `<run>/room.txt`. Test a "move these back" idea with `L try <run> snippet.txt` (about 30 s) before keeping it.
3. **Know each passive's two ends.** Both ends back to the chip (feedback divider, bootstrap, filter, gate
   resistor): place it tight, no via. One end on GND or a supply plane: that end just stitches to the plane, so it
   needs a via spot beside it and can stand a little further out (a black dot for GND, blue for another plane net
   in the picture; a red ring means no via fits there). A supply in the rules' `plane_nets` but not in the pack's
   `SOFTNETS` may have no sheet: then that end needs a track like any net.
4. **Know which pours sit, or will sit, underneath.** Violet areas in the picture are the mouths where a 1 A+ pour
   reaches a chip pin: keep other parts out. Ask which plane is under each block (a ground plane under the quiet
   blocks, never a switch node) and, after `L place`, read the copper pictures before tightening a block that sits
   over a pour.

## 3. Floorplan rules that follow (each paid for; evidence in `references/evidence.md`)

- **The fixed parts anchor the plan.** A port's parts start at its connector; a stage is built round its fixed
  inductor or its FETs; an output block sits at its output terminal. Draw the power path as a line between those
  anchors first: it runs one way, and two parallel paths do not cross.
- **A connector's controller right at its connector** (a USB-PD controller within about 11 mm of its USB-C
  connector), port protection (TVS, CC/ESD protector) between the connector's pads and the chip.
- **Each small converter beside the load it feeds** (within about 8 mm of the part that takes its output). It
  stands between its source and its load, so neither rail crosses a switching stage or the analog corner. Low current
  is no excuse: put all taps of a rail (divider tops, clamp, bleeder, LEDs) in one row beside its capacitors.
- **Shunts in line with the path**, current pads facing along it; Kelvin taps leave from the inner pad edges as a
  pair, so keep the sense amplifier or filter parts on that side and the chip's sense pins facing them.
- **Keep a series chain whole**: divider, clamp with its resistor, input filter, bus termination stand part to part in
  electrical order, from the source to the pin that reads it. Parallel chains stand side by side in pin order, with no
  foreign part between.
- **Hot loop first inside every converter or bridge leg** (section 4): switch and first capacitor before any
  other part.
- **Controller or gate driver beside its switches with the gate-drive pins facing them**; bootstrap parts between them.
  Each gate resistor stands at its gate, on the driver's side of the switch, driver pad toward the driver; beyond the
  switch its net crosses the switch node. Turn the switch so its gate faces the driver. No small part between two power
  pads of one net. Gate loop (driver out, gate, source, driver return) as short as the power loop allows.
- **Series switches and fuses turned so current runs straight through** (protection FETs with their output pads
  facing the output, back-to-back pairs side by side). Output clamp and capacitor stand on that line, before the
  terminal, not on a stub past it.
- **Repeated blocks share one design.** Place the first copy, then `twin REFS [dx dy]` the rest. Fixed parts decide
  the offsets: where two anchors of a repeated block are not the same distance apart as two others, the block
  splits into pieces with different offsets. Give each part that cannot be copied its own line with the reason.
- Keep a channel free between large blocks and a via field beside every fine-pitch chip: the cross-block signals
  and the plane vias go there.
- **Top side only** where the rules say `top_only`: a `B` in `moves.txt` is a hard failure (`BOTTOM` in the
  check, a failed gate line in the grade) and `L place` plans no copper for it. When the top looks full, the
  answer is a tighter floorplan (rows of small parts at 0.1 to 0.15 mm, pull-ups and filters stacked at their
  chip, blocks reshaped round the fixed parts), not the other side.
- Radio modules keep their antenna keep-out; quiet analog (gauges, sense filters, feedback, encoder / Hall inputs)
  stays away from switch nodes, inductors, motor terminals and warm regulators, an ADC's input filter by 10 mm or more.

## 4. Order of work

Blocks in order of current: the main power stages, then the controllers at their connectors, the input / output
protection, the small converters, then controllers and their programming parts, then the small-signal blocks.
Inside a block:

1. Main chip or FETs: explicit spot and turn. Power pins face their source or load; pins of nets that leave face
   the side they leave by. Compare the turns of a controller, ADC or crystal with `L nets` (crossings, pin order)
   before placing its small parts.
2. Hot loop: first capacitor with its supply pad within 1.5 mm of the switch's supply pads and its return pad within
   1.5 mm of the return pads (pad edge to edge), on the same side, no pad of another net between, free room beside the
   return pad for vias. Then the other capacitors of that loop behind it, same orientation.
3. FETs at the inductor pads, bootstrap parts, gate resistors on the driver side, shunts in the current path.
4. The chip's own resistors and capacitors at their pins, most constrained first (`beside REF CHIP.PIN SIDE`), each
   capacitor's pin-net pad facing the pin (`serves` names the pin). GND and the plane nets are never the target pin.
   One part per pin: the 100 nF never queues behind the bulk capacitor; use another side of the chip.
5. `L moves <run>` after every few lines; fix FAIL lines at once; cure each `DECAP`, `SERVE` and `HOTCAP` line or
   write why it stays. When a block is done, look at its picture (`L render-place <run> --window=...`) and copy it
   to its twin before starting the next block.

Place the big parts of every block first (one pass over the whole board), look at the picture, and only then fill
in the small parts. A floorplan that does not fit is cheap to change at that point and expensive later.

## 5. Fine-pitch pins (QFN, 0.4 to 0.65 mm pitch)

- Keep 0.4 to 0.5 mm free between a fine-pitch chip and its neighbours, except the one part whose pad faces a pin.
- **No two-pad part in front of a pin row unless its pads are those pins' nets** (`FRONT` warning). A capacitor
  0.6 mm over four gate-drive pins trapped all four; moved 1.7 mm and turned over its own two pins, every pin routed.
- A capacitor that serves a pin may stand 0.3 to 0.5 mm over it, upright (radial). Standing capacitors over a pin row
  also keep power copper from running along the row.
- **Pull-up / pull-down rows 2.5 mm from the pin row**: each signal that leaves needs a via between chip and row.
- **Keep the channel between a chip and its capacitor row free** for the vias of the signals that end there.
- **A free via spot per leaving net, an own via spot per plane-net pad** not tied to the exposed pad (`NOVIA`).
  `L sites <run>` tests this with the router's own rules (1 min): a through via needs clearance to every pad on
  every layer and to the board edge, drilled pads and holes. So these take via sites away and the picture does not
  show it: a column of small parts 1 mm from the board edge, a part under a connector's signal pins, a gap between
  two chips too narrow for a via row (under about 1.1 mm for one row), fixed back-side parts under a chip's corner,
  a connector boxed by its own tooling holes. `FAIL SHUTIN` = a net with no path at all, move a part;
  `WARN NOSITE` = a pin whose neighbours take every site, the line names what is in the way.
- A placement that passes bare can still fail once the copper plan is on it: `L joins` runs the same check on the
  planned board with a trial route of the signals. Treat every `BOXED` line as a net the full route will leave
  open, together with the nets it lists as in its way, and give the whole group its escape at once (a fan of short
  hand tracks and vias off the pin row in `copper.txt`, or 0.5 mm more room between the rows) before the first
  `L route`. Also look at what the planner's own copper covers after `L place`: a power join or inner zone laid over
  a chip's signal pins walls them in and no check names it (`dropz` or a hand join on an inner layer frees them).
- **The most knotted small part** (on a USB board the CC / SBU protector between connector and PD chip; on others
  a small QFN with many leaving nets) needs about 1 mm free on the sides its pins leave by, with power copper and
  vias kept out of those gaps, and its capacitors on the far side of the pins they serve.
- **Small supply pins of a controller** may be joined by the copper plan itself (`late joins` lines in `plan.log`,
  for the pads the planner constraints list under `copper` / `late`). It can only do that if the pin can get out:
  stand the pin's own capacitor straight in front of it with its same-net pad toward it, or leave a via-sized gap
  (0.9 mm). `boxed in by the parts beside it` means move the part in front of the pin.
- **Shunts upright beside QFN pins**, never lying across a pin row (a lying shunt walled three pins).
- Escape yard: a strip in front of a pin row kept free of parts and walled by small parts so the planner's power
  copper cannot leak in. Check it with `L yard <run> x0,y0,x1,y1` ("yard closed").

## 6. The loop

```
edit moves.txt (a block or a few parts per round, reason in the comment)
L moves <run>                       # seconds: placement, check, <run>/place.png. FAIL = fix now. WARN = read
L render-place <run> --window=...   # zoom on the block; Read the PNG
... until no part is UNPLACED and there is no FAIL line ...
L look <run> --place                # seconds: parts.png with every power-path link drawn and its length; a fresh
                                    # reviewer writes findings.json; L look <run> --place --check. No open reject
L place <run> <run>/moves.txt       # placement -> copper plan -> DRC -> DC loss; prints SCORE
L loose <run>                       # power pads off the copper although power_open is empty: no `pads not joined` line;
                                    # then the nets still open, and which of them are the router's on purpose
```
The placement review (`L look --place`) is where a scattered power path is cheap to catch: a line over about 20 mm,
or three times its twin's, or through another block is a reject, and after routing it costs the whole route. Give
the `look_place/` folder to a reviewer that did not place the board (`skills/layout-verify-and-grade/references/
picture-review.md`); read `parts.png` yourself every round as well.
`L moves` costs nothing: run it as often as you like. `L place` refuses while any part is still beside the board
or on the bottom side of a `top_only` board, or while two courtyards overlap.

Budget 12 `L place` screens for placement. Read the SCORE line in this order: `power_open` (empty, or only the
pack's `POWER_OPEN_OK` plane nets, or nets the planner left to the router on purpose: under 1 A and spanning more
than 15 mm, `L loose` says which; keep a lane free for those, a hand pour is not needed; any other open power net also prints a `WARN POWEROPEN` line with its pads
under the LOSS table), `drc_errors` 0, then loss. Under it `L place` prints a `LOSS` table: the loss of every
power net, beside the lowest a bench board reached where the pack has `LOSS_REF`, with `<- ... over the best` on
nets more than 0.02 W over (`L loss <run>` prints it again). On a new board there is no reference: compare each
net with your previous screen and with the net's current squared. A high net is a placement matter: the two parts
its current runs between sit far apart or have other parts between them, so the planner's copper is long or
narrow. Bring them pad to pad, or clear the lane between them, and plan again (on Monolith the marked nets of one
board added up to more than routing costs). On the first `L place` of a floorplan the copper recipe may not fit
it: read the recipe order in layout-power-and-routing step 2 before judging the placement by `power_open`.

Screen the hot loops after every `L place` while you place, not once at the end: `L hot <run>` solves every loop
of the board on the planned copper (about a minute at Monolith's seven), needs no KiCad and counts against no
cap. It prints each loop with its limit (and the best bench value where the pack has `HOT_REF`). What `L hot`
shows on `cu` is the floor: the placement and the copper plan set it, and routing can only add to it (0.01 to
0.23 nH on Monolith bench boards). Do not freeze a placement with a loop over its limit or well above your best.
What moved loops on the bench boards:
- **Vias in the switch's return pins.** The loop closes through the ground plane under the parts, so the switch's
  ground pins need vias in or right beside them. A fixed back-side pad of another net under those pins leaves no
  room: 0.97 nH against 0.79 nH with the block moved 1.4 mm (Monolith). The check's `HOTVIA` line names this; move
  the block until it is gone.
- **Do not trust the eye for the first capacitor.** Centring it on a FET made one loop worse (0.97 to 1.04 nH).
  Move, `L place`, `L hot`, and keep what the solver says.
- **The first capacitor of a converter chip** (supply and ground pins side by side on one edge) is centred on that
  pin pair, pads facing the pins, courtyards touching: one pad level with its pin and the other 0.5 mm off measured
  0.88 and 0.74 nH; centred, 0.76 and 0.68 nH. The check's `HOTFIT` line prints the move line for that spot.
- **The second capacitor** of a loop 10 mm from its chip costs about 0.1 nH against 3 to 5 mm.
Before you stop, also screen routability with one trial route (`L route <run>`), which tells more than any estimate.

Stop placing when (a) the check has no FAIL, (b) power_open is clean, DRC 0, every hot loop tier 1, (c) the trial
route's open connections each have a cause that is copper-plan work and not a part in the way (pins wrapped by their
own stage's pour, QFN ground pins, signal pins under protection chips), and (d) the full picture passes sections 2
and 3: the power path reads as one line per path, parallel blocks repeat, nothing sprawls.

For a blocked connection: find the cause first (`L view <run> x0 y0 x1 y1 <net>` on the copper board, `L pinmap`),
then make the smallest move of one small part. Never move a power-stage or hot-loop part to fix a signal.

## 7. Traps (each cost a round)

- The placer's or your eye's "hot loop is tight" is not the planner's. A capacitor 0.27 mm off its spot left no room
  for return vias: the loop and GND at the buck opened. Screen after every hot-loop change.
- A capacitor's ground pad over a bottom-side pad of another net cannot get a return via: the loop does not close.
  Find the start board's bottom-side fixed parts in the picture and check under every hot-loop capacitor.
- `power_open` empty does not mean every pad is joined: a 5 A pad sat off the copper unseen. Run `L loose`.
- More planner escape room (`--plan="--escape=0.8"`) lowered blocked connections and opened a supply at a chip.
- "no room for a via" in `plan.log` is not an open; only `power_open` counts.
- The copper recipe in the pack was tuned on one placement. On a new floorplan read `power_open` and `L loose`
  after the first `L place` and try the recipe order (layout-power-and-routing step 2) before blaming the
  placement; any box in the recipe (Monolith's `BUS4 --box`) must enclose the parts it was written for.
- `beside` on the first capacitor of a hot loop can pick a turn that fails `HOTCAP` (it lines one pad up, the loop
  needs both). Give that capacitor its turn yourself (`rN`) and read the check.
- A pad over a tooling hole or a wire pad of a fixed part fails `HOLE`: such holes can lie outside the fixed part's
  courtyard, so no overlap line warns of them.
- Do not round coordinates between runs: a 2 nm pad shift changed the planned copper. Keep the numbers as written.
- Loss has noise in the 4th decimal; compare at 0.01 W. Two trial routes of one board differ by a few connections.
- `check-place` allows courtyards to overlap by 0.06 mm; KiCad's DRC does not (`courtyards_overlap` is an error).
  Leave a real gap (0.1 mm or more) between parts.
- `twin` copies spot, turn and side at the moment the line runs: put it after the last line that moves its source,
  and re-run after every change to the first copy. A glob in a `twin` line leaves out fixed parts and parts not
  yet placed (it says how many). Without a twin offset in the rules, give `dx dy` on every `twin` line.
- A turn (`rN`) is counted from the start board's orientation. On a clean start every movable part is parked at
  0 degrees, so `r90` is the footprint turned 90 degrees, clockwise in the picture: a pad on the west side goes to
  the north side. KiCad shows the same part at 270 (or -90) degrees. `L pinmap REF <run>` shows which pad faces where.
- The check's `DECAP` rule is for decoupling capacitors (other pad on a plane or return net, 2 / 4 / 10 mm by
  value); every other `serves=` part (gate resistor, flying, filter or timing capacitor) gets `SERVE` at 3 mm. A
  filter capacitor to ground on a net the constraints call `sensitive` counts as one of these.
- A hot loop whose switch is several parts (a discrete half bridge: high-side FET, low-side FET, shunt) fails
  `HOTCAP` only on the supply side (first capacitor at the high-side drain); its return side closes through the
  ground plane and only warns beyond 6 mm from the shunt's ground pad. Put the shunt's ground end between the
  legs' capacitors, their ground ends toward it; `L hot` measures the whole loop.
- Never pipe a long command into `head`: it is killed before it writes its files.

## 8. Adjusting an existing placement

When the pack's start board is already placed (or you start from a finished `moves.txt`), the same file takes
relative moves (`REF +dx +dy`, `nudge`). Read the picture and the check first, list the FAIL lines, and fix causes in
the order of section 3: a stranded converter, a hot-loop capacitor off its pins, a walled pin row. Keep the reason on
every line. The limits of this mode: about 50 moves change what the check flags, not the floorplan; if the power
path doubles back, place again from the clean start.

### Reviewing someone else's placement (a board with no pack)

A placement that looks tidy can still be the reason a board routes badly. Measure it before routing over it: for
every two-pad part, find the pin it serves from the netlist (the pad that is not on a plane or return net, followed to
the nearest IC or FET pin on that net), and list the distance from the part to that pin. On a 600-part board placed in
neat rows this one table was the whole review: 86 of 91 decoupling capacitors stood more than 6 mm from their pin
(median 30 mm), the buck input capacitors were 50 mm from the converter (no closed hot loop at all), and feedback
and timing resistors were 12 to 23 mm from their pins. Moving 81 passives to their pins, and nothing else (no
connector, relay, IC or inductor), took one hot loop from 10.9 nH to 0.59 nH, feedback runs to 2 to 4 mm, and made
the re-route shorter than the first one. Order of repair: hot-loop capacitors, then decoupling, then feedback / timing
/ bootstrap parts, then filters at the pin that reads them. Leave the large parts where the designer put them unless
the power path doubles back, and write every move down with its reason so the designer can refuse single ones.
Work from the datasheet's layout figure when a converter's orientation looks wrong; the netlist alone does not show it.

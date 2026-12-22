---
name: layout-placement-short
description: Place every part of a small power or mixed-signal board from a clean start board, by reasoning first and writing it down  (current story, what each part serves, three floorplans, block detail, wiring plan, self-attack). Use instead of layout-placement when a strong model places or re-places a board.
---

# Placement, by reasoning first

You place all parts that the mechanics do not fix. Placement decides most of what the finished board can be: the
router adds little length of its own, and copper cannot repair a part in the wrong place. So most of the work is
thinking, and each step leaves a short section in `<run>/plan.md`, written before the next step starts, because later
steps check the board against it. Keep it brief.

This file replaces `skills/layout-placement`; do not read that one first. Notes that `skills/layout-flow` wants at the
top of `moves.txt` go in `plan.md` instead.

## Tools

Run from the repo root, with `RUNS` exported and `L() { tools/layout/layout.sh "$@"; }` defined in each shell.
Coordinates are mm, x to the right, y down. You write `<run>/moves.txt` yourself; `L init` makes none.

|Command|Use|
|---|---|
|`LAYOUT_BOARD=<pack> L init <run>`|make the run folder `$RUNS/<run>` (default `<repo>/../runs`)|
|`L parts <run> ["section" or REF ...]`|sections and parts (`=` fixed, `*` not placed); one part pad by pad, with distances to placed partners|
|`L pads <run> REF ...`|pad positions as placed; trust this over `L pinmap REF <run>`, which can name the wrong side on small packages|
|`L moves <run>`|seconds: applies `<run>/moves.txt`, checks it, draws `place.png`, writes `flow.txt` and `room.txt`|
|`L nets <run>`|signal connections by class, worst first, with pictures; pin order along each chip edge against the order of the partners; `OVER LIMIT` marks a distance the budgets file does not allow. Unplaced parts are left out|
|`L render-place <run> --window=x0,y0,x1,y1`|zoomed picture|
|`L look <run> --place`|`look_place/parts.png`: power links with their lengths, and the review packet|
|`L try <run> snippet.txt`|tests a few move lines before you keep them|
|`L fork <old> <new>`|copy a run's text inputs (copy `plan.md` yourself)|
|`L sites <run>`|about 1 min: pins with no room for a via|
|`L place <run> <run>/moves.txt`|minutes: plans copper, runs DRC and loss; refuses while a part is unplaced|
|`L hot <run> cu`|1 to 10 min: hot-loop inductance on the planned copper; compare it with `loops` in the budgets file yourself, the limit it prints is the kit's|
|`L rules <run> cu`|seconds, after `L place`: the design's own layout rules|

In a file argument write the real path, `$RUNS/<run>/...`.

`moves.txt` holds one move per line, applied top to bottom, with the reason after `#`:

```
REF x y r90                  # part origin at x y; turn from the start board, 90 = clockwise as drawn
REF @OTHER +dx +dy r180      # at OTHER's origin plus an offset; signs required on relative numbers
nudge REF,REF dx dy          # shift from the present spot
beside REF CHIP.8 N 0.3      # REF north of pad 8, its same-net pad lined up with it, courtyards 0.3 mm apart
beside REF OTHER E 0.2       # east of a part, centred on it
row REF,REF START S 0.2      # a row going south from START
```

`beside` takes pad numbers; the constraints file often names pins (`CHIP.VIN`), so look the number up with `L parts`.
Offsets do not turn with the anchor. Write a second copy of a block with the same `REF @ANCHOR` offsets as the first.

## 0. Read

Read only: the design's README, its budgets file if there is one (spacing by voltage, noise limits, lengths), the
pack's `board.sh` and `place_rules.json`, and the constraints file `board.sh` names (`nets`, `hot_loops`, `serves`,
`kelvin`, `heat`). If there is a finished layout (pack `examples/`, design `layout/` or `fab/`), leave it closed until
your floorplan is chosen. Take the layer stack from `board.sh` and the template; they win over the README. Then `L init
<board>-a`, `L parts`, and `L pads` on the fixed connectors. Start `plan.md` in that run with: the layer stack and
what each layer carries, the fixed parts and which pad of each connector carries what, the side parts may use, the
`near` limits (`L moves` enforces them; the budgets file may hold others, which `L nets` shows), and a table of every
net that needs wide spacing with its gap and pads. The check fails two pads that stand closer
than their net classes ask for (`SPACING`); tracks and vias need the same room, so leave more than the pads need, and keep parts of the same voltage together.

## (a) Current story

For each block that carries power or switches, write:

- **The loop in each switch state.** List the pads the current passes, in order, with the switch on and with it off.
  The parts in one list but not in the other carry current that jumps at each edge: they form the hot loop, and its
  area matters more than any other length on the board. Derive it; do not assume it is at the input. A step-down
  converter's is at the input capacitor, a boost's at the output capacitor, a half bridge's at the leg's supply
  capacitor. Compare with `hot_loops`; if they disagree, or a switching node has no entry, write that down.
- **Ground.** Where the return current enters the ground sheet and where it leaves it (pad to pad). Slow current
  spreads over the sheet between them; fast current runs right under its outgoing track.
- **Whose reference it crosses.** Name every circuit that measures against ground (divider bottom, sense amplifier,
  ADC, controller signal ground) and, once parts have places, whether it lies between those two points. If it does,
  one of the two moves. This list is the keep-apart map for step (c).

Blocks that switch no power get one line: what they measure or drive, what would disturb them, and where their return
goes. Also list the parts that make heat, the parts heat would harm, and any sensor meant to sit at a hot part.

## (b) What every part serves

One table row for every movable part, including those no constraint mentions. The checks speak only for declared
parts, so undeclared filter and divider parts are the ones that drift to wherever there was space.

|Part|Kind|Serves (REF.pad)|Weight|Why|Placed at (mm)|
|---|---|---|---|---|---|

- **Kind** says which ends need a track:
  - *two-ended*: both pads go to nearby pins (bootstrap, series gate resistor, compensation, differential filter).
    Place it tight, with no via.
  - *stitch*: one pad on a net that has a plane (`plane_nets` in the placement rules). Only the other end pulls (a supply in `plane_nets` but not in
    `SOFTNETS` may have no sheet: then it needs a track like any net); the
    plane end needs a free via spot beside it, so the part can turn or stand a little further out.
  - *chain*: resistors in series, or a divider. The junction with the high impedance sits at the pin that reads it,
    with its lower resistor and filter capacitor. The far end, on a stiff net, may be long.
  - *path*: carries the block's main current. Its place is its order in the path.
- **Serves**: use `serves` where it exists. Otherwise follow the non-plane pad to the pin that is hurt by distance. A
  filter belongs at the pin that reads it, not at the source; a series termination at the driver; a protection part at
  the connector, before anything it protects; a decoupling capacitor at one named supply pin, not at "the rail".
- **Weight**: A = the circuit misbehaves if it is far (hot loop, feedback node, sense, gate drive, stability
  capacitor); B = it works, but worse; C = anywhere on its net (LED resistor, slow pull-up).

Fill in the last column at step (d) with the pad-to-pad distance. An A part that is not among the nearest parts to its
pin needs a reason or a move.

## (c) Flow, and three floorplans

Work from the connectors inward. Write the power chain from each entry terminal to each exit terminal in order, with
the current in each link, and the data links between blocks. Use this chain rather than `flow.txt`, which prints the
net's full current on every branch and leaves out small currents.

Then draft three floorplans of the big parts only: connectors as fixed, power parts, inductors, chips, and the first
hot-loop capacitor, about 10 to 15 parts. Give each its own run (`<board>-a`, `-b`, `-c`, each made with `L init`),
run `L moves` (it reports `UNPLACED` for the rest, which is expected here), and look at `place.png`. Drafting is
cheap, and floorplans differ by more than later polishing recovers.

They must differ in structure, not by shifts. Vary the order or side of blocks along the power chain, straight through
or folded, converter at its source or at its load, which chip edge faces the power stage, the arrangement of repeated
stages, or where the most sensitive block sits. Test: list the neighbours of each big part. If two plans give the same
list, replace one. If the fixed parts truly leave fewer choices, say which part rules the others out.

Check that each can hold its small parts: work out (free board area - movable courtyards) / movable courtyards, and
give each block its courtyard area plus that share, more where spacing is wide or many signals leave. Then compare them in a table in
`plan.md`, one column per plan, one row for each of:

- Power chain: sum over links of current x length; list high-voltage, low-current links apart, by length
- Hot loop: can its parts sit pad to pad; which way does the switch node leave
- Longest gate-drive run, and longest sense run
- Distance from each switch node and inductor to the nearest sensitive pin
- Return currents that cross a named reference (from a)
- Each small converter: distance to its largest load
- Signal bundles that cross each other or a power path
- Free area left, and where

Take lengths from pad positions along the way the current flows. No single row decides: the shortest chain can come
with the worst loop or the noisiest feedback. Reject a plan for a fault that no later step can cure, choose among the
rest, and write the reason and the price you accept. If a losing plan does one thing clearly better, try it in the
winner. Continue in the winner's run, with `plan.md` in it. If a block later does not fit or a chain doubles back,
return here rather than squeeze.

## (d) Block detail, most sensitive first

Take the blocks in order of what is hardest to place: switching stages, then sensitive measurement, then controllers
and their supplies, then the rest. Around each core chip or switch pair, place from most to least sensitive:

1. Hot-loop capacitor: on the switch's side of the board, a pad facing each end of the loop, nothing of another net
   between except the switch pin itself, and via room beside its ground pad and the switch's ground pins.
   The first capacitor listed in `hot_loops` is the one the check measures.
2. Decoupling at named pins, smallest value nearest.
3. Gate drive and bootstrap; the gate track and its return run together, so think of them as one loop.
4. Sense filters and the feedback node, on the side away from the switch node and inductor. Shunts lie in line with
   the current, sense leads leave from the inner pad edges.
5. Programming, compensation and timing parts.
6. Pull-ups, indicators, and other C parts, wherever they block nothing.

Turn the chip first: power pins toward their source or load, sense pins toward the quiet side, buses toward their
partners.

**Fan-out room.** For each chip edge, count the nets that leave the neighbourhood. They need that many track pitches
of width, or a row of vias (via plus clearance each) in front of the edge. Reserve this strip before you fill the
surroundings, and set the chip's own C parts back behind it, so that A parts stay tight and the signals still get out.
In front of a pin row, stand only parts that serve those pins, small ones end-on to the row. Leave a via spot for each
plane-net pad.

**Copper under and around.** For each block write one sentence per layer: what copper is under it, what current that
copper carries, and what may not cross it. Keep switch-node copper off the layers under sensitive parts, and keep the
mouth of each high-current pin clear for its pour. If you cannot write the sentence, the block is not planned. Give
hot parts copper to spread into.

Run `L moves` after every few lines, and fix each FAIL line at once. Take each WARN line as a question: a part
standing rightly at its pin can trigger one. After each block, look at a zoomed picture, read the block's lines in `L
nets`, run `L sites` (it takes half-placed boards), and fill in its distances in table (b). Copy a repeated block once the first is finished.

## (e) Wiring plan

Do this before you call placement done: it is the last cheap time to change what crosses what. Group signals that
travel together into bundles, one row each:

|Bundle (nets)|Leaves block at (edge)|Arrives at (edge)|Layer and corridor|Crosses|Pin order matches|
|---|---|---|---|---|---|

- Use the pin-order part of `L nets`. If the order is reversed between ends, turn a chip or move the block to the
  other side. If a pin swap would cure it, note that for the schematic owner; do not make it.
- A track on a layer that carries a ground or power pour cuts that pour. Choose one corridor for such tracks, away
  from the return paths of (a), and count how much of the sheet stays whole.
- Keep corridors out from under parts the budgets file marks `no_cross`.
- Lay out differential pairs, sense pairs and clocks first, each with unbroken ground beneath.
- Give each supply net a row too: the pour or wide track that carries it, and its layer. A low-current supply counts,
  because the copper planner may leave it to the router.

If a bundle has no corridor, or two need the same one, move parts now. Then run `L sites`: a `SHUTIN` net has no path
at all, and for each `NOSITE` pin the line names the parts in its way.

## (f) Attack your own placement

Look at `place.png`, `parts.png` from `L look <run> --place`, and the pictures from `L nets`, as if a colleague had
drawn the board and you were asked why it will fail. (`parts.png` draws only nets of 1 A or more; trace the others in `L nets`.)
Compare with your sections (a), (b), (c) and (e), and write the three worst things on the board, worst first, each
with part names and a distance.  Good places to look: a converter far from its load, a gate or sense run longer than
its neighbours, a part far from the pin in table (b), a path that doubles back, a block split in two, a return current
under a reference.

For each, move parts to cure it, and record:

|Fault|Before|Move|After|What got worse|
|---|---|---|---|---|

A fault of distance, order or side is closed only by a move, or by a move you tried and measured that made something
more important worse; then write that number. A wider pour, another layer or an extra track does not close it. Copper
over such a fault hides it: the length, the loop and the crossing are still there, and the pour takes room. A fault
called acceptable or inherent without a tried move is still open.

If you can start a fresh reviewer, give it the `look_place/` folder and nothing else, and treat its findings the same
way (`skills/layout-verify-and-grade/references/picture-review.md`). Otherwise report the review as your own.

Then run `L place` and read `power_open`, `drc_errors` and the loss table, and `L hot <run> cu`. A net with high loss,
or a loop over its limit (the budgets file's, else the kit's), usually points at two parts that sit too far apart or
have something between them: go back to (d). An open supply whose pads are close together is copper work for the next
stage; one whose pads are far apart is a placement fault.

**Stop when** all of these hold:

- no FAIL line, nothing unplaced, no `SHUTIN`, no hard rule failed, no `OVER LIMIT` without a written reason;
- every A part in table (b) is at its pin or has a written reason;
- every bundle in (e) has a corridor;
- the three worst faults are closed as above, and a second list of three holds nothing worth moving a big part for;
- the planned copper has no DRC error, each `power_open` entry is explained as copper work, and every hot loop is
  within its limit.

Also stop when two rounds of (f) in a row change nothing measurable: what remains is another floorplan or done. Try a
change only with a named cause and an expected effect. Keep the best version, not the last. Allow about 12 `L place`
runs. If you stop with something open, report it with its number.

## What else to open, and when

|When|Open|
|---|---|
|A check line you do not understand, or a command option|`skills/layout-placement/references/tools.md`|
|A pin will not get out after one honest try|`skills/layout-placement/SKILL.md`, section 5 only|
|Placement is done; you plan copper and route|`skills/layout-power-and-routing/SKILL.md`|
|Gate, grading, hand-over, run budgets|`skills/layout-flow/SKILL.md`|

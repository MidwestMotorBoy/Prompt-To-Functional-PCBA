# Placement tools: call forms

All under `tools/layout/` (code in `place/`, details in `tools/layout/docs/place.md`). `L` = `tools/layout/layout.sh`.
A run is `$RUNS/<run>` (env.sh: `RUNS` defaults to `$LAYOUT_RUNS`, else `<repo>/../runs`). The board pack is chosen
when the run is made (`LAYOUT_BOARD=<pack> L init <run>`); the run remembers it.

| Command | Time | What you get |
|---|---|---|
| `L init <run> [example dir]` | 5 s | run folder with the pack's start board (`base.e.json`); with an example dir its moves / copper / routes files |
| `L parts <run> [section \| REF... \| --unplaced]` | 1 s | the schematic for placing: sections and parts (`=` fixed, `*` not placed); a section's parts with value, size and nets; one part pad by pad with the other pads on each net, the pin it serves, its hot loop |
| `L pinmap <REF or glob...> [run]` | 1 s | pads by side (N up, S down, W left, E right) with nets, in the run's placement; `centre` = exposed pads |
| `L moves <run> [moves.txt]` | 8 s | the placement screen: `placement.json`, FAIL / WARN lines, `PLACECHECK` summary, then the room check (first WARN lines and the `ROOM` line; all of them in `<run>/room.txt`) and the macro flow (`WARN CROSS` lines and the `FLOW` line; the text map in `<run>/flow.txt`), `place.png` with the room overlay, `flow.png`. No KiCad, no copper |
| `L block <run> <REF or section or x0,y0,x1,y1>` | 1-3 min | trial route of one block right after you place it (the router's own rules, the rest of the board as it stands). `OPEN` per pin the trial leaves open: which routes fill its way out and the movable parts at the pin. `FIX` lines: moves of nearby parts (pushing up to three neighbours out of the way) that the trial tested and that close that pin, with the block's open count before and after; `SPREAD`: the whole row in front of a chip edge pushed out together. Paste a line into `moves.txt` as it is. A fix is local: run `L block` on the neighbour blocks again after taking one. `--nofix` for the open pins only (30-60 s) |
| `L try <run> snippet.txt [--keep]` | 6-30 s | what-if before you commit a few move lines: local trial route of the nets in the window (nets newly boxed in or freed, by name), room warnings (FANOUT band at a busy chip edge, STITCH end with no via spot, MOUTH of a power pin blocked) and new FAIL lines, before / after. Deterministic, so a difference is the move's doing. `--keep` appends the snippet when nothing got worse |
| `L nets <run> [REF \| x0 y0 x1 y1]` | seconds | the placement's signal connections, worst first and by class, crossings, pin order along each chip edge against the order of the partners, `OVER LIMIT` where the budgets file does not allow the distance; `nets.txt`, `nets.png`, `nets_<chip>.png`. Unplaced parts are left out |
| `L look <run> --place` | seconds | `look_place/parts.png`: the power links with their lengths (nets of 1 A or more; the others are in `L nets`), and the review packet |
| `L flow <run>` | 1 s | macro view -> `<run>/flow.txt` (a character map of the board, one letter per section, then each section's centre, every power tree edge with its current and length, data links between blocks) and `<run>/flow.png`: sections as areas, power trees between sections (width = current), data links between blocks, connectors. On a board where no declared power net reaches 0.5 A it draws every declared power net (the last line says so). `WARN CROSS` when two 1 A+ power trees cross; `NOTE THROUGH` / `NOTE REPEAT` for the picture. Works on a half-placed board (parked parts are left out), so use it right after the big parts go down. Last line `FLOW power <A*mm> ...`: lower is shorter power paths (follows graded loss, rank correlation 0.44 on 16 bench boards) |
| `python3 tools/layout/place/room.py <run>/base.e.json <run>/placement.json` | 1 s | the room check on its own: fan-out band per chip edge sized for the signals leaving it, plane-stitched passive ends with no via spot, parts in a power pin's 2.5 mm mouth. A picture of where copper needs room, not a rule: on 17 bench boards it predicted boxed pins only weakly. `L render-place` draws it on the placement picture (amber fan-out bands, violet pour mouths, dots on plane-stitched ends) |
| `L check-place <run>` | 1 s | the check alone; `placecheck.txt`, `placecheck.json` |
| `L render-place <run> [--window=x0,y0,x1,y1]` | 3 s | `place.png`: both sides, power parts coloured, FAIL parts red, failed `near` pairs joined by a red line |
| `L place <run> <moves.txt>` | 2-3 min | placement -> copper plan -> DRC -> DC loss; `SCORE` line, `cu.F.png`, `cu.B.png`. Refuses while parts are `UNPLACED` |
| `L hot <run> cu` | 1-10 min | hot-loop inductance on the planned copper; the limit it prints is the kit's, the design's own is `loops` in the budgets file |
| `L rules <run> cu` | seconds | the design's own layout rules, after `L place` |
| `L fork <old> <new>` | 1 s | a new run from the old one's text inputs |
| `L loose <run>` | 1 s | power pads not on the planned copper (after `L place`) |
| `L yard <run> x0,y0,x1,y1` | 2 s | whether planned power copper can leak into an escape yard |
| `L apply-place <run>` | 5 s | `bare.kicad_pcb`: the start board with the parts moved and flipped, no copper |
| `L view <run> x0 y0 x1 y1 [nets]` | 5 s | copper picture of a window with net names (after `L place`) |
| `L grade <run> cu --hot --no-coup --jobs 2` | 5-25 min | hot loops of the planned copper: `grade_cu/gate.json` check `hot_loops_tier1` (e.g. Monolith "7 of 7 pass tier 1, sum 5.59 nH"), per loop in `metrics.json` `hot_rows`; the unconnected check fails on an unrouted board |

`check-place` and `render-place` also take a board file (`<name>.kicad_pcb`); outputs go beside it.
`python3 tools/layout/place/fromboard.py <start dump> <board dump> out.json` then `place/tomoves.py out.json moves.txt`
turns any placed board into absolute moves on a start board.

## Moves file

The coordinates below only show the form; they are not spots on any board.

```
# reason for the next line(s)
U9 20.25 30.9 r90               # absolute origin; turn from the start board's orientation (0 on a clean start)
C91 18.35 31.2 r180
L9 @U9 +0.53 +5.0 r180          # at U9's current origin + offset
nudge C92 -0.3 0                # shift from the current spot
U12 14.7 46.5 r270 B            # flip to the bottom side (only where the board's rules allow it: BOTTOM fails)
beside C93 U9.38 N              # C93's pad on pin 38's net straight north of that pin, courtyards 0.15 mm apart
beside R91 C93 E 0.1            # east of C93, centred on it
row R92,R93 R91 E               # a row continuing east
twin Q401,Q402,C430,C438,U403   # the parallel copy at the rules' twin offset (Monolith: R4xx -> R5xx)
twin U405,C401,C402 -13 0       # copies at another offset
R402,R403 +0 +1.9               # group shift from the START board's spots (only useful on a placed start board)
```
Turns: 90 = clockwise as drawn (KiCad's own angle for the same part reads 270). B mirrors the part (local x) first, then turns. Lines run top to bottom, so a
`twin` line goes after the lines it copies. Globs: `twin C4[23]?` copies C420..C439, leaving out fixed parts and
parts not yet placed. `beside` picks the turn whose
connecting pad lands nearest the target unless you give `rN`; `pad=N` names the pad, `shift=S` slides along the side.

## Reading the check

- FAIL `UNPLACED`: parts still beside the board. Every other check skips them until they are placed.
- FAIL `BOTTOM`: a movable part on the bottom side on a board whose rules say top side only (`top_only`).
  `L place` plans no copper until it is gone.
- FAIL `OVERLAP`, `OFFBOARD`, `KEEPOUT`, `FIXED`: illegal; fix before anything else. `L place` plans no copper while an
  `OVERLAP` line stands.
- FAIL `SPACING`: two pads closer than their nets' classes allow (high-voltage nets); DRC would fail the same pair.
- FAIL `HOLE`: a pad within 0.2 mm of a drilled pad of another part on another net (tooling hole, wire pad).
- FAIL `HOTCAP`: the first capacitor of a hot loop is not pad to pad with its switch (limit 1.5 mm). For a switch
  of several parts (discrete half bridge) the supply side is measured to the high-side drain; the return side to
  the shunt's ground pad only warns, beyond 6 mm (it closes through the plane).
- WARN `HOTVIA`: the return pins of a hot loop's switch, or its first capacitor's return pad, have no spot for a
  through via (a pad of another net on any layer is in the way, usually a fixed back-side part). About 0.2 nH per
  loop: move the block until the line is gone.
- WARN `HOTFIT`: the first capacitor of a converter chip's loop is not centred on the chip's supply / ground pin
  pair, or its pads do not face them. The line ends with the move line for the best spot.
- FAIL `FAR` (rules `near`): a power part away from its partner; the picture will show it as a sprawl.
- WARN `NOVIA`: a pin with nowhere to drop its via; `WALLED`: a pin with no straight 1 mm way out; `FRONT`: a two-pad
  part parked in front of pins it does not serve; `DECAP`: a served decoupling capacitor too far from its pin; `SERVE`: another served part (gate resistor,
  filter capacitor) more than 3 mm from its pin.
  A finished good placement still shows some tens of `WALLED` lines on pins whose own capacitor stands at them;
  read them for pins whose net has to leave. `L moves` prints `WALLED` and `FRONT` as one count line each when
  there are 10 or more of the kind; the lines are in `<run>/placecheck.txt` (`grep 'WARN WALLED' ...`, or
  `L check-place <run> --refs=U401` for one chip).
- `L sites <run>` (1 min, no KiCad; also run by `L place`, and by `L joins` on the planned board with `--trial`: `WARN BOXED` lines): the router's
  own masks on the bare placement. Every signal net is routed on its own, then the vias those routes want are
  handed out one site per pin. `FAIL SHUTIN <net>`: no path whatever the order, with the boxed pad and what takes
  its sites. `WARN NOSITE <pin>`: its neighbours use up every site within 2 mm, with the share each blocker takes
  (board edge, a part's drilled pads, a back-side part, top-side parts). `--trial` adds a trial route of all
  signals on the bare placement (2 more minutes): `WARN BOXED <net> ... in its way: A, B` are the spots where the
  real router will need rip-up or a hand-laid escape; a good placement still shows a handful, fix the ones at
  pins with one way out.
- `L pads <run> REF...` (pad boxes and centres as placed), `L win <run> x0 y0 x1 y1` (courtyards in a window),
  `L free <run> W H [x0 y0 x1 y1] [REF,..]` (top-side spots where a W x H courtyard fits): seconds.
- `twins n of m`: how many second-copy parts repeat the first at the rules' twin offset (boards with one); `bottom n`: movable parts on the bottom (0 on a top-side-only board).

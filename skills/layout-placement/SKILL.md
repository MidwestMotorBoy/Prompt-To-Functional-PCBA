---
name: layout-placement
description: Re-place the parts of a power board (the Monolith USB-PD power bank or a board pack like it) from its starting hand placement, as a moves file checked by script, rendered and screened, before any routing. Use when asked to improve or redo a placement, when a route fails at a part, or when power parts sprawl in the picture.
---

# Placement from the starting board

You edit one text file, `moves.txt`: one line per part move on the template (hand) board, each with its reason in a
`#` comment. Tools turn it into `placement.json`, check it in a second, draw it, and screen it with the copper planner.
All commands run from the repo root as `tools/layout/layout.sh ...` (shown as `L` below). Full tool and syntax
reference: `references/tools.md`. Board facts for Monolith (blocks, coordinates, offsets): `references/monolith.md`.
Evidence for every rule: `references/evidence.md`.

What a good placement is, in the owner's order: hard limits first (no overlap, every power path joined, 0 DRC, 7/7
hot loops tier 1), then ringing (hot-loop nH), then losses. Loop area and power paths matter more than wire length.
The owner judges placement by eye from the picture and rejects a board whose power parts sprawl even when every
number passes. **Look at the render before calling anything good.**

## 1. Read before you move anything (30 min, no moves yet)

1. `L init <run> example` then `L render-place <run>` and `L check-place <run>`: the template as it is. Read
   `<run>/place.png` (Read the PNG). Note every FAIL line: on Monolith the template fails `HOTCAP` C206 and C546 and
   `FAR` U404 / U504 (both 5 V bucks sit 27 and 35 mm from the PD chip they feed).
2. Read the board's constraints (`$BOARD_CONSTRAINTS`): `hot_loops` (switch pins, first capacitor), `draw` (each
   stage: FETs, inductor, input / output capacitors, shunts), `kelvin`, `serves`, `nets` with `kind: power` and
   their currents. Read `references/monolith.md` for this board's fixed parts and blocks.
3. `L pinmap <chip>` for every chip you will place around (globs work: `L pinmap 'U40?'`). The side a pin is on is
   the side its part goes, and the side its net leaves by.
4. Write the floorplan as comment lines at the top of `moves.txt` before the first move: which block goes where, where
   each power net enters and leaves each block.

## 2. Floorplan decisions that paid off

- **Mirrored ports share one design.** Place Port 1, then copy each finished block to Port 2 with `twin REFS`
  (Port 2 = Port 1 + the rules' offset, -23.026 mm in x). Fix Port 1, re-run the twin line. Copy only what fits;
  give each part that cannot be copied its own line with the reason.
- **Each 5 V buck beside the connector / PD chip it feeds** (the check's `FAR` rule: within 8 mm). A buck in the
  middle of the board is the most visible flaw in the picture.
- **PD chip right under its USB-C connector** (within 11 mm). A Port 2 PD chip far from its connector failed a whole
  placement before.
- **Input shunt feeding the input capacitor column**: shunt between the PD chip's PPHV pin and the stage's input
  capacitors, its current pads in line with the path; Kelvin taps leave from the inner pad edges as a pair.
- **Pack FETs turned so their output pads face the pack connector**; fuse at the pack+ pad, sense shunt at pack-.
- **Hot loop first**: switch + first capacitor of each loop before any other part of the block (section 3).
- Keep the area between the two chargers and the via fields between blocks free of parts: the cross-block signals
  run there.
- Small-signal blocks may go to the bottom side; a hot-loop capacitor, a Kelvin part or a lone stray part may not,
  and nothing goes inside a bottom-side power pour.

## 3. Order of work inside a block

1. Main chip: explicit spot and turn. Power pins face their source or load; pins of nets that leave face the side
   they leave by. Try at most three variants.
2. Hot loop: first capacitor with its supply pad within 1.5 mm of the switch's supply pads and its return pad within
   1.5 mm of the return pads (pad edge to edge), on the same side, no pad of another net between, free room beside the
   return pad for vias. Then the other capacitors of that loop behind it, same orientation.
3. FETs at the inductor pads, bootstrap parts, gate resistors on the driver side, shunts in the current path.
4. The chip's own resistors and capacitors at their pins, most constrained first (`beside REF CHIP.PIN SIDE`), each
   capacitor's pin-net pad facing the pin. GND / PACK_P / 3V3 are never the target pin.
5. Last the rest. Then `L check-place`, `L render-place`, look.

## 4. Fine-pitch pins (QFN, 0.4 to 0.65 mm pitch)

- Keep 0.4 to 0.5 mm free between a fine-pitch chip and its neighbours, except the one part whose pad faces a pin.
- **No two-pad part in front of a pin row unless its pads are those pins' nets** (`FRONT` warning). A capacitor
  0.6 mm over four gate-drive pins trapped all four; moved 1.7 mm and turned over its own two pins, every charger pin
  routed.
- A capacitor that serves a pin may stand 0.3 to 0.5 mm over it, upright (radial). Standing capacitors over a pin row
  also keep power copper from running along the row.
- **Pull-up / pull-down rows 2.5 mm from the pin row**: each signal that leaves needs a via between chip and row.
- **Keep the channel between a chip and its capacitor row free** for the vias of the signals that end there.
- **A free via spot per leaving net, an own via spot per GND / 3V3 pad** not tied to the exposed pad (`NOVIA`).
- **Shunts upright beside QFN pins**, never lying across a pin row (a lying shunt walled three pins).
- Escape yard: a strip in front of a pin row kept free of parts and walled by small parts so the planner's power
  copper cannot leak in. Check it with `L yard <run> x0,y0,x1,y1` ("yard closed").

## 5. The loop (cap: 12 placement screens, then stop and report)

```
edit moves.txt (one change or one block per round, reason in the comment)
L check-place <run>                 # seconds. FAIL = fix now. WARN = read; fix the ones on your block
L render-place <run>                # Read <run>/place.png; zoom: --window=x0,y0,x1,y1
L place <run> <run>/moves.txt       # ~2 min: placement -> copper plan -> DRC -> DC loss; prints SCORE
L loose <run>                       # power pads off the copper although power_open is empty: must print none
```
Read the SCORE line in this order: `power_open` (empty, or only what the board allows: Monolith GND at J301/J302),
`drc_errors` 0, then loss. Every few rounds, and before you stop, screen routability and loops with the shared
scorecard (about 7 min without loops): `tools/score/score_board.sh <out> <run>/bare.kicad_pcb --no-hot --route=0` (blocked edges:
signal connections with no path even alone), with hot loops when a stage part moved (drop `--no-hot`; 7/7 tier 1 and
the nH sum). A trial route (`L route <run>`) tells more and costs 6 to 10 min.

Stop placing when (a) check-place has no FAIL, (b) power_open is clean, DRC 0, hot loops 7/7, (c) blocked edges are
below the starting board's, and (d) every blocked edge that is left has no part in the way (pins wrapped by their own
stage's pour, QFN GND pins, CC pins under protection chips): those are copper-plan work, not placement. Then look at
the full picture once more against section 2.

For a blocked edge: find the cause first (`L view <run> x0 y0 x1 y1 <net>` on the copper board, `L pinmap`), then make
the smallest move of one small part. Never move a power-stage or hot-loop part to fix a signal.

## 6. Traps (each cost a round)

- The placer's or your eye's "hot loop is tight" is not the planner's. A capacitor 0.27 mm off its spot left no room
  for return vias: the loop and GND at the buck opened. Screen after every hot-loop change.
- A capacitor's ground pad over a bottom-side pad of another net cannot get a return via: the loop does not close.
- `power_open` empty does not mean every pad is joined: a 5 A VBUS pad sat off the copper unseen. Run `L loose`.
- More planner escape room (`--plan="--escape=0.8"`) lowered blocked edges and opened PP5V at the PD chip. Not usable.
- "no room for a via" in `plan.log` is not an open; only `power_open` counts.
- The copper recipe is tuned to a placement. Moving both 5 V bucks to their connectors with the default recipe opened
  PP5V at both PD chips; a `plan.env` beside `moves.txt` without the `--pinesc*` options is the first thing to try
  (recipe order: layout-power-and-routing step 2). Read `power_open` and `L loose` after the first `L place` of a new floorplan.
- Bottom-side chips inside the planner's B.Cu VBUS pour were boxed in (18 blocked edges at one PD chip). Back on top.
- Do not round coordinates: a 2 nm pad shift changed the planned copper. Keep the numbers as written (6 decimals).
- Loss has noise in the 4th decimal; compare at 0.01 W. Two trial routes of one board differ by about 4 connections.
- `check-place` allows courtyards to overlap by 0.06 mm; KiCad's DRC does not (`courtyards_overlap` is an error).
  Leave a real gap between parts you move.
- The template's courtyards already touch (24 overlaps over 0.06 mm); the check counts those apart. Your moved
  parts must not overlap anything.
- A flipped part (B) is applied by `L place` (it uses `place/apply.py`); the older
  `tools/floorplan/apply_placement.py` cannot flip.
- Never pipe a long command into `head`: it is killed before it writes its files.

## 7. Worked examples

- `tools/layout/boards/monolith/examples/team-b/moves.txt`: the best placement so far (mirrored ports, bucks at the
  connectors, lowest loops; 0 FAIL, 18 parts on the bottom, Port 2 as `twin` lines). Start here when re-placing.
- `tools/layout/boards/monolith/examples/team-e/moves.txt`: 27 fine-pitch moves on the hand board that let every pin
  route (pull-up rows, REGN capacitor, PD-chip capacitor rows); its bucks are still the hand board's (2 FAIL `FAR`).

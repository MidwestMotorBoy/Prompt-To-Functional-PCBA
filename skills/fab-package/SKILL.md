---
name: fab-package
description: Turn a graded KiCad board into a package the owner can order from - gerbers, BOM, CPL and ORDER-NOTES.md with tools/fab, the offline gerber DFM check on the rule set of the board's own stack-up, the sourcing gate on every order code, the mechanical fit check, how to read each warning, and the list the owner still checks by hand. Use after the layout gate passes, when a part or the board changes late, or when asked "is this ready to order".
---

# Fab package: graded board to order folder

Input: a board that passed `skills/layout-verify-and-grade` and its `designs/<board>/out/netlist.json`. Output: one
folder with the zip, BOM, CPL and an `ORDER-NOTES.md` that a person can order from without opening KiCad. The fab
rules and file formats behind this are in `.claude/skills/jlc-fab-files/SKILL.md`; the numbers per process are in
`.claude/skills/pcb-layout/references/dfm-jlcpcb.md`.

## Hard rules

- **Never order, quote, upload or call any fab endpoint**, cart or price tool. The owner places every order.
- **Never upload a board to JLC, or any other online checker, without asking the owner first.** Everything here runs
  offline. The sourcing data comes from GitHub.
- One package belongs to one board file (its hash is in the notes). Board changed: make the whole set again. Never
  mix files from two runs, never edit the gerbers, BOM or CPL by hand.
- A check that did not run is NOT RUN. It is not a pass, and it is not a fault of the board.

## 1. Set up once

```
pip install --ignore-installed blinker gerbonara shapely matplotlib   # plain "pip install gerbonara" stopped on blinker here
bash tools/sourcing/fetch_data.sh                                     # GitHub only; 1-2 min, about 1 GB; refresh on the day
docker image inspect kicad/kicad:10.0 >/dev/null && echo ok
```

Six board packages in one week said "pre-fab gate FAIL" when the truth was a missing python module, and had no
sourcing check at all because the data had not been fetched.

## 2. Pull the silkscreen inside the board

JLC trims silk past the edge without asking. Work on a copy in a scratch folder; keep the file name, and keep the
`.kicad_pro` and `.kicad_dru` beside it: without them DRC runs with fewer rules and passes more.

```
mkdir -p /tmp/silk; cp <run>/clean.kicad_{pcb,pro,dru} tools/fab/silk_fix.py /tmp/silk/
tools/layout/kicad.sh /tmp/silk "python3 silk_fix.py clean.kicad_pcb"      # add --dry to only list
```

It hides hole and fiducial references, moves other references, and lists larger graphics to fix by hand. It only
touches silk, but the file is now another file: package this one, and store it as the board of record.

**Labels** come last, on the cleaned board. Write the function texts in `designs/<board>/labels.json` (format in the
docstring of `tools/fab/labels.py`), then:

```
python3 tools/fab/labels.py clean.kicad_pcb designs/<board>/labels.json lab.kicad_pcb        # NO ROOM = exit 1
cp tools/fab/refcheck.py designs/<board>/labels.json .; tools/layout/kicad.sh "$PWD" "python3 refcheck.py lab.kicad_pcb labels.json <board>.kicad_pcb"
cp clean.kicad_pro <board>.kicad_pro; cp clean.kicad_dru <board>.kicad_dru                   # the save wrote default rules
```

`labels.py` may move a text up to 6 mm without saying so; `refcheck.py` stops on one that moved over 0.6 mm or stands
nearer to another part, and hides references that would name a neighbour. Look at the render all the same.

## 3. Make the package

```
tools/fab/make_fab.sh <board>.kicad_pcb designs/<board>/out/netlist.json designs/<board>/fab <board>
BOARDS=10 tools/fab/make_fab.sh ...        # order quantity for the stock check, default 5
```

About 20 s. It runs DRC on a refilled copy, compares every pad with the netlist, writes gerbers, drill, BOM and CPL,
runs the gerber DFM on the zip itself, runs the sourcing gate, and writes the notes. Use the netlist in the design
folder, not a copy: `budgets.json` and `README.md` beside it supply the stack-up name and the controlled pairs.

Read the `gates:` line at the end, not the exit code: a sourcing FAIL does not change the exit code.

| Line says | Do |
|---|---|
| `board FAIL` | DRC error, open net, pad against netlist, or a part on the bottom. Fix the layout, not the package |
| `gerber DFM FAIL` | a real limit of the rule set is broken at the coordinates given. Fix the layout |
| `NOT RUN` | install or fetch what the notes name, run again. Do not hand over |
| `pass on STAND-IN rules only` | no rule set fits this board. See section 4 |
| `sourcing FAIL` | read `sourcing.md`, section 5 |

## 4. The DFM rule set must be the board's own

Copper weight decides clearance and ring limits, so a pass on another stack-up means nothing. `make_fab.sh` reads the
layer count and outer copper thickness from the board's stackup block (0.035 mm = 1 oz, 0.07 = 2 oz, 0.0152 = 0.5 oz)
and picks the set in `tools/fab/jlc_rules.json`: `python3 tools/fab/order_notes.py rules <board>.kicad_pcb` shows it.

| Set | State |
|---|---|
| `jlc_6l_2oz`, `jlc_4l_1oz` | in use; a few values are listed in the file as unverified |
| `jlc_4l_2oz` | UNVERIFIED copy of the 6-layer set; our notes of JLC's page have one 2 oz row for all multilayer boards |
| 6 layers 1 oz, 2 layers, others | none: the notes say so and use the nearest copper weight as a hint |

- No set: ask the owner for the capability page's figures for that stack-up, add a set with `copper_layers`,
  `outer_oz` and its source. Never relabel a stand-in as a pass. `DFM_STACKUP=<set>` forces one; the notes say it.
- By hand on a zip: `python3 tools/fab/gerber_dfm.py <zip> --stackup <set>` (without it: the 6-layer 2 oz set).
- Compare the notes' copper weights with the design's README; if they disagree, stop and ask. A 2 oz board ordered on
  the form's 1 oz default loses about twice the power in its outer copper.

## 5. Read every warning

**DRC warnings by kind** (in the notes): `lib_footprint_issues` only says the container has no such
library. Any other kind you cannot explain in one sentence is not accepted.

| Warning | Meaning and what to do |
|---|---|
| `clearance` | under the project's margin. On 2 oz our notes give 0.15 mm as JLC's own minimum, and the set only fails under 0.10: treat 0.10 to 0.15 mm on an outer 2 oz layer as a fault, or name the part whose own pads do it |
| `drill` hole to hole | a via beside a component hole needs 0.45 mm edge to edge. KiCad's DRC can pass it: move the via |
| `ring` | component hole ring under the margin; usual on USB-C shell slots. Name the part and accept, or change the pad |
| `paste` open vias in a pad | solder can run down the hole. Move the via off the pad, or order filled and capped vias; say which in the notes |
| `paste` pad with no paste | right for solder jumpers, test pads and the bottom side of thermal-via footprints; wrong for anything else |
| `paste` openings down to 0.2 mm | stencil limit for fine-pitch parts: accept if the footprint is the maker's |
| `extents` silk past the edge | section 2 was skipped, or a footprint graphic is left |
| `silk` strokes on mask openings | clipped at the pads. Look at the render: polarity marks and pin 1 must survive |

What it does not see: vias inside the **paste windows** of an exposed pad (the pad has 40 to 90 % paste, so it
passes). USB Hub had nine open 0.3 mm vias in nine windows; one hole holds about twice the solder of one window.
Check every exposed pad: vias between the windows, or filled and capped vias on the order. Before moving a via, check
the tracks below it: the first fix proposed on that board would have shorted two USB tracks on the bottom layer.

**Sourcing** (`sourcing.md`). The assembler fits the **order code** and never reads the MPN.

- `code C9006 is X322525MOB4SI, 25MHz, design 24MHz`: the code is another part. FAIL. Correct the code in the
  design's `top.py`, rebuild the netlist, make the package again. This one would have killed a USB hub.
- `two different parts, and the assembler fits the code` (warn): the code meets the written value but the MPN names
  something else. One is wrong: decide which, correct it in **every** design that copied the pair (`grep -rn <code>
  designs/*/top.py`; one such pair stood in four designs).
- `STANDARD ONLY`, `class not read`: open the part's JLCPCB page and read "PCBA Type". One "Standard Only" part turns the
  whole order into Standard assembly (about $56 more, $76 with duty). Write what you read into
  `tools/sourcing/assembly_class.json`. Read it before you quote a price to the owner.
- `no LCSC code`: source it, or put it on the hand-fit list. A code written from memory counts as no code.
- `sold out`, `thin stock`: use a listed replacement for R, C and LED. For anything else read
  `.claude/skills/component-sourcing/SKILL.md` first. Check stock again on the order day.
- The gate compares R, C, LED, crystals and MPNs. Chips whose suffix sets a voltage or pinout, connectors (plug or
  receptacle), inductors (saturation current) and fuses: open the part page yourself. All four USB-A connectors of one
  hub were male plugs; the code was in stock and every gate passed. Hand-fit parts too: one terminal's order number was the
  5.00 mm pitch part, its name and footprint 5.08 mm.

**Rotations.** Flags are families that JLC's preview often shows turned. Never apply a fix from a flag. Only a fix the
owner saw in the preview goes into `tools/fab/cpl_corrections.csv` (code, delta, date, board, who); then rebuild.

## 6. Checks this tool does not make (do them, write the answers in the notes)

`python3 tools/review/usecheck.py <board>.kicad_pcb --design designs/<board>` finds most of the label, screw head, hand-solder
and connector faults below; judge what it prints. No `FAIL` may be left unwaived.

- **Assembly service.** By JLC's page (read 2026-12): Economic takes boards from 10 x 10 mm and needs no rails or
  fiducials; Standard needs 70 x 70 mm (a panel if smaller), rails and fiducials. `grep -c Fiducial: <board>.kicad_pcb`.
  For Standard, name the two rail edges (5 mm rails), three or more 1 mm fiducials, which connectors overhang a rail
  edge, and keep ceramic capacitors 2 mm or more from a V-cut.
- **Hand-soldered pins.** Parts with no code or no CPL row are soldered by hand. `grep -c '(connect_pads yes'` counts
  pours joined solidly to their pads. A header ground pin solid on two planes is hard to solder: ask for relief on
  through-hole pads only, except terminals that carry real current. If it stays, write "preheat" in the notes.
- **Labels.** Every connector a person wires, every button, jumper and LED needs its function on the silk, and + / -
  at power inputs; above 60 V a warning at the terminal. All six boards of the last review lacked some of these. A
  reference printed on the neighbouring part is worse than none: hide it or move it.
- **Screw heads.** No copper of another net under a screw head or washer (4 mm radius for M3) on either outer layer:
  solder mask is not insulation.
- **Fit.** With an enclosure, run `tools/mech/fitcheck.py` (`tools/mech/README.md`). Only PD Tap has a driver
  (`run_pdtap.sh`); another board needs its own enclosure and spec file. A missing 3D model is an ERROR, not a pass:
  the exporter skips it silently. With no enclosure, write "fit not checked" and compare the connector mouths with the
  board edge on the render.

## 7. What ORDER-NOTES.md must say

The tool writes the first four. **It rewrites the file on every run**, so add the rest last, under `## For the owner`.

1. Gates: each one pass, FAIL or NOT RUN, with the rule set used.
2. Board options: layers, size, thickness, outer and inner copper, stack-up name, impedance control with the pairs,
   finish, via covering. "NOT IN THE BOARD FILE" or "not named" is a question for the designer, not a blank to guess.
3. Files, board hash, rotations to check, parts not fitted.
4. Parts with no order code, and parts with no CPL row.
5. By you: assembly service and panel; filled vias yes or no, and why; each accepted warning with its reason; the
   hand-fit list with full part numbers; what was not checked.

## 8. What the owner still does by hand

Put this list at the end of the notes, with the board's own references filled in:
- [ ] Set every board option from the notes on the form; compare the stack-up's thicknesses with JLC's table.
- [ ] If impedance control is YES: order it, and check the track widths in JLC's calculator first. Widths here come
      from our solver on thicknesses that are marked unverified.
- [ ] JLC's own DFM result on the upload page. Ours is an offline approximation.
- [ ] Placement preview, flagged parts first: pin 1, diode and LED cathodes, + of polarised capacitors. A turned diode
      or TVS can short a rail. Send back every correction so it can go into `cpl_corrections.csv`.
- [ ] The part list the page matched: description of each line against the BOM, above all crystals, chips, connectors.
- [ ] Buy or consign the parts with no code.

## Hand over

The folder, the `gates:` line as printed, the open questions, and what was not run. Never write "ready to order" while
a gate is FAIL, NOT RUN or on stand-in rules, or while a question to the designer is open.

# acdc1k: 1000 W isolated supply, 120 V AC in, 0 to 400 V DC out

5 A up to 200 V, 1000 W above. Asked for by the owner on 2026-12-29: 120 V outlet, no hand winding, low losses. The owner chose the 5 A limit the same day.
**Nothing has been built or ordered. This board has lethal voltages on both sides. Every number below is calculated.**

| Stage | What | Main parts |
|---|---|---|
| Input | fuse, two-stage filter, inrush limiter with relay, active bridge | TEA2209T, 4 x IPW60R024CFD7 |
| Power factor | 65 kHz boost to 390 V | UCC28180, C3M0045065D, Wuerth 760801403 |
| Bridge | 150 kHz phase-shifted full bridge, peak current mode | UCC28951, 2 x UCC21520, 4 x C3M0045065D |
| Transformer | 8 : 10 turns (two halves of 5) in the copper of its own 8-layer 2 oz board, bought ferrite | TDK E64 core set, E32 core for the 4 uH inductor |
| Rectifier | one bridge of 1200 V silicon carbide diodes, clamp, 255 uH choke | 4 x IDH10G120C5, Wuerth 760800101 |
| Control | analog voltage and current loops on the output side, demand crosses in an isolated amplifier | TLV9064, AMC1311B, STM32G071 |

`out/sheets/acdc1k.pdf` is the schematic: page 1 the main current path (`docs/power_path.pdf`), page 2 the overview, then every part on 11 pages. Red wires are live mains, blue the isolated output, green USB.
The pages are drawn by hand-set coordinates in `sheets/*.py`, one file per page (`sheets/lib.py` holds the helpers). `sheets/build_sheets.sh` redraws them, fails if a wire joins the wrong pins, if text or parts overlap, or if KiCad's netlist differs from `out/netlist.json`. A part added in `top.py` must be placed in one of these files.

## Results (sim/)

| Output | Lost | Efficiency |
|---|---|---|
| 100 V, 5 A | 60 W | 89.2 % |
| 200 V, 5 A | 84 W | 92.3 % |
| 300 V, 3.3 A | 73 W | 93.2 % |
| 400 V, 2.5 A | 71 W | 93.4 % |

Highest rectifier voltage 892 V (1200 V parts). Output short at 400 V: choke peak 9.3 A (10.5 A for -30 % inductance). Closed-loop runs: `sim/run_system.sh`.

## How the current limit was chosen

The first version gave 10 A with two 650 V bridges and a range switch (parallel under 175 V, series above). It is in commit 133a4a5 with `sim/rectifier_options.py` and `sim/current_tiers.py`, which made this table. Losses in it are before the later clamp change.

| Maximum current | Full 1000 W from | Parts cost against the 10 A split design | Worst loss |
|---|---|---|---|
| 10 A, split bridges | 100 V | 0 | 99 W |
| 10 A, one bridge | 100 V | -$18 | 143 W |
| 7 A | 150 V | -$36 | 101 W |
| **5 A (chosen)** | 200 V | -$36 as built | 87 W |
| 2.5 A | 400 V | about -$48 | 75 W |

Cheaper bridge transistors (another $5) were dropped: Infineon IMZA65R048M1H and Bestirpower BCW65N45 are rated for an 18 V gate; the drivers here give 15 V, which C3M0045065D is made for.

## Insulation, assumed (the owner has not chosen a class)

- Reinforced between mains and output, and between output and USB. Output floats up to 400 V from earth. Class I (earthed), overvoltage category II, pollution degree 2. Pollution degree 2 and a board CTI of at least 175 are confirmed by the owner; the insulation class is not.
- At least 8 mm in air and along the surface across both barriers (the isolators are wide-body parts with at least 8 mm between their pad rows, so no slots), at least 0.4 mm solid laminate in the transformer.
- Inside each side: functional spacing from `spacing.json` by IEC 60664-1 (2.5 mm outside, 1.3 mm inside for the 400 V class nets). Table values are provisional. IEC 60664-4 (over 30 kHz) is not covered.
- No safety approval is claimed.

## Found in the schematic review, 2026-12-29

1. **Current sense ringing (fixed).** 400 nF behind T301 rang against the wiring: the sensed peak could read 15 to 38 A for the 10 A bridge of that time (`sim/ct_ring.py`). Now 10 nF per leg direct, plus 100 nF through 4.7 ohm. Error after 0.5 us at most 0.3 A.
2. **Swapped plugs (fixed).** The live thermostat (J401) and the output-side sensor (J701) had the same 2-pin plug. J701 has three pins now.
3. schcheck: 72 lines, all read, no fault. It opens divider legs one at a time and does not know isolators; bootstrap supplies count as "no capacitor of its own".

## Open

- Not at LCSC: 760801403, 760800101, TEA2209T, the ferrite set. DigiKey or Mouser, fitted by hand.
- The hole pattern of both chokes is provisional: the maker's drawing has not been read.
- IDH10G120C5: 24 in stock at LCSC on the snapshot, five boards need 20.
- T301's dot polarity is not confirmed: check at low voltage first.
- Limits marked UNVERIFIED in `limits/` (`grep -l UNVERIFIED limits/*`), among them both power transistors.
- Transformer board: 0.4 mm insulation layers with 2 oz inner copper must be confirmed with the board maker.
- Firmware is not written: set points, 1000 W limit.
- Heatsinks, transformer board height and how to fit them: `MECHANICAL.md` (Claude's choice). The fan is not chosen, and full power needs one.
- Functional spacing on the mains nets follows the 170 V rms row (0.63 mm). The copper ahead of fuse F101 needs a look by whoever approves the insulation.
- The high-side gate tracks are 0.2 mm wide for part of their way; look at the gate waveform at step 4 of `bringup/PROCEDURE.md`.

## Layout

345 x 217 mm, 4 layers, 2 oz outside and 1 oz inside, all parts on top. L201 and L501 are 61 mm boxes until the maker's drawings are read.

1. `layout/make_raw.sh`: netlist to an unplaced board. `layout/floor.py`: hand-set places of the power parts. `layout/small.py`: every other part at the pin it serves, checks overlaps and the 8 mm barrier.
2. `layout/copper.py`: power copper, supply trunks and driver returns, drawn by hand. `layout/ground_vias.py`: a via to the ground plane beside every ground pad. `layout/rules.py`: insulation rules between the four circuits.
3. `layout/route.sh`: the signals, with the kit's router. Vias are forbidden in the switching copper and nothing may run under the transformer board, where there is no ground plane. Tracks are 0.2 mm, 0.5 mm for gates, 0.16 mm only at fine-pitch pins.
4. `layout/whole.py`: fails when a track or via cut a power pour in two, or took more than 15 % of it. KiCad does not report that while any thin track still joins the halves.
5. `layout/heat.sh`: board temperature from the copper's loss and the parts that heat the board. `labels.json`: names and warnings printed on the board.

`layout/held.json` holds the places `small.py` found, so finished routes stay valid when one part moves. `SEED=<routes.json> layout/route.sh` keeps finished routes and lays only what is missing.

Result on the finished board (`layout/board/`), all calculated:

| Check | Result |
|---|---|
| KiCad rule check | 0 open, 0 errors except 8 intended overlaps: low parts under the raised transformer board |
| Switching loops, board copper only | bridge legs 5.1 and 5.4 nH, power factor stage 7.6 nH |
| Loss in the copper | 5.5 W on the live side; the rectifier side is under 0.5 W by a hand estimate, the solver has no terminals there |
| Hottest spot, still air, +-19 % | 86 K over the room at clamp resistor R502, if all its heat goes into the board; dampers R307 and R308 65 to 67 K, shunts 62 K |

The heat run leaves out what gives its heat to a heatsink or to the air: transistors, input bridge, rectifier diodes, chokes, T302. Fit R501 to R503 5 mm above the board.

First power-up: `bringup/PROCEDURE.md`.

3D pictures: `render/render.sh <work folder> <out folder>`. KiCad's own part models, plus simple bodies from `render/make_models.py`; the bodies of both chokes there are guesses.

Fabrication files (made only, never sent): `tools/fab/make_fab.sh layout/board/acdc1k.kicad_pcb out/netlist.json <dir> acdc1k` and `xfmr/fab.sh <dir>`; what to ask the maker for the transformer board is in `xfmr/ORDER-NOTES.md`. The offline gerber check passes with warnings: test pads without paste (intended) and vias in the pads of R307 and C109 (order filled and capped vias). The board gate stays FAIL because of the 8 intended overlaps, and the sourcing gate because four parts have no LCSC code and because the catalogue lists no voltage for the X2 and Y1 capacitors.

Build: `SYMBOL_DIRS=<KiCad symbols> SPACING=<PR 44>/tools/spacing/spacing.py bash build.sh`

## Cost

`cost/cost.py` makes a workbook with the cost of 1, 5 and 25 supplies from the sourcing gate's output and the prices in `cost/prices.json` (read 2026-12-30). Before import duty: about $1,700 for one, $564 each for five, $365 each for 25. Commands: run `tools/sourcing/gate.py out/netlist.json --boards 2`, then 5 and 25, copy each `sourcing.json` to `g2.json`, `g5.json`, `g25.json` in one folder, then `cost/cost.py <folder> <out.xlsx>`.

## Second transformer board, for JLC

`xfmr/jlc` is a version of the transformer board that fits JLC's standard 2.05 mm stack, kept beside `xfmr` so the owner can compare. The primary uses L1 and L8 only and L2 and L7 stay empty, which leaves 0.51 mm of insulation between mains and output. Pins, holes and cores are the same. It loses 2.7 W more at 200 V 5 A and 0.7 W more at 400 V 2.5 A (`sim/board_compare.py`); five boards cost $238.54 instead of $605.78 before shipping. JLC has not confirmed the stack. Read `xfmr/jlc/ORDER-NOTES.md` first.

## Third version: two 6-layer boards

`xfmr/two6` is the owner's idea of 2026-12-30: two 6-layer boards instead of one 8-layer board. Each carries 4 primary turns, 5 secondary turns and half of the series inductor; the second is the same board turned over under the first. It fits JLC's standard 1.59 mm stack with 0.49 mm between mains and output, loses about as much as the first board (`sim/board_compare.py`), and costs $154.11 for ten boards (five supplies) before shipping. **The main board must swap S2 and S4 first**, or the transformer shorts half of its output winding. It runs as cool as the first board (`sim/xfmr_heat.py`). Read `xfmr/two6/ORDER-NOTES.md` first.

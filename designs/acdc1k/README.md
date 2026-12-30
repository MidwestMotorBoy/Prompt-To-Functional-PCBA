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
- At least 8 mm in air and along the surface across both barriers, slots under the isolators, at least 0.4 mm solid laminate in the transformer.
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
- `sim/plots.py` still draws the design from before the loss work and the 5 A choice.

## Layout, in work

`layout/floor.py` holds the hand-set places of the power parts, `layout/small.py` puts every other part at the pin it serves and checks overlaps and the 8 mm barrier. 345 x 217 mm, all parts on top. L201 and L501 are 61 mm boxes until the maker's drawings are read. `layout/copper.py` draws the power copper (make_raw.sh, small.py, make_copper.sh); `layout/rules.py` adds the insulation rules between the four circuits. Signals are not routed yet. PS101 and PS102 are fed straight after the main fuse since 2026-12-29.

Build: `SYMBOL_DIRS=<KiCad symbols> SPACING=<PR 44>/tools/spacing/spacing.py bash build.sh`

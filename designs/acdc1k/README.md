# acdc1k: 1000 W isolated supply, 120 V AC in, 0 to 400 V DC out

10 A up to 100 V, 1000 W above. Asked for by the owner on 2026-12-29: 120 V outlet, no hand winding, low losses.
**Nothing has been built or ordered. This board has lethal voltages on both sides. Every number below is calculated.**

| Stage | What | Main parts |
|---|---|---|
| Input | fuse, two-stage filter, inrush limiter with relay, active bridge | TEA2209T, 4 x IPW60R024CFD7 |
| Power factor | 65 kHz boost to 390 V | UCC28180, C3M0045065D, Wuerth 760801403 |
| Bridge | 150 kHz phase-shifted full bridge, peak current mode | UCC28951, 2 x UCC21520, 4 x C3M0045065D |
| Transformer | 8 : 5 + 5 turns in the copper of its own 8-layer 2 oz board, bought ferrite | TDK E64 core set, E32 core for the 4 uH inductor |
| Rectifier | two 650 V bridges, in parallel under about 175 V, in series above | 8 x IDH08G65C6, Q501 to Q503 |
| Control | analog voltage and current loops on the output side, demand crosses in an isolated amplifier | TLV9064, AMC1311B, STM32G071 |

`docs/power_path.pdf` is the main current path on one page. `out/sheets/acdc1k.pdf` has every part.

## Results (sim/)

| Output | Lost | Efficiency |
|---|---|---|
| 100 V, 10 A | 98 W | 91.1 % |
| 200 V, 5 A | 99 W | 91 % |
| 400 V, 2.5 A | 80 W | 92.6 % |

Highest rectifier voltage 486 V (650 V parts). Output short: choke peak 20.3 A at 400 V (saturation 23 A for -30 %).

## Why two rectifiers and a range switch

Asked by the owner on 2026-12-29. `sim/rectifier_options.py`; LCSC list prices, no heatsinks or assembly. The 1200 V diode's hot drop is an estimate.

| Option | Parts | Total loss 100 V 10 A | 200 V 5 A | 400 V 2.5 A |
|---|---|---|---|---|
| plain bridge, 1200 V diodes | $21 | 142 W | 87 W | 75 W |
| split with range switch (used) | $39 | 98 W | 99 W | 80 W |
| split, Q502 and Q503 as diodes | $30 | 106 W | 99 W | 80 W |

The gain is in the primary: half the current in transistors and transformer copper under 175 V. Mostly over 175 V the plain bridge is the better choice; the owner has been asked.

## Insulation, assumed (the owner has not chosen a class)

- Reinforced between mains and output, and between output and USB. Output floats up to 400 V from earth. Class I (earthed), overvoltage category II, pollution degree 2.
- At least 8 mm in air and along the surface across both barriers, slots under the isolators, at least 0.4 mm solid laminate in the transformer.
- Inside each side: functional spacing from `spacing.json` by IEC 60664-1 (2.5 mm outside, 1.3 mm inside for the 400 V class nets). Table values are provisional. IEC 60664-4 (over 30 kHz) is not covered.
- No safety approval is claimed.

## Found in the schematic review, 2026-12-29

1. **Current sense ringing (fixed).** 400 nF behind T301 rang against the wiring: the sensed peak could read 15 to 38 A for a 10 A bridge (`sim/ct_ring.py`). Now 10 nF per leg direct, plus 100 nF through 4.7 ohm. Error after 0.5 us at most 0.3 A.
2. **Swapped plugs (fixed).** The live thermostat (J401) and the output-side sensor (J701) had the same 2-pin plug. J701 has three pins now.
3. schcheck: 72 lines, all read, no fault. It opens divider legs one at a time and does not know isolators; bootstrap supplies count as "no capacitor of its own".

## Open

- Not at LCSC: 760801403 (2), TEA2209T, the ferrite set. DigiKey or Mouser, fitted by hand.
- The hole pattern of 760801403 is provisional: the maker's drawing has not been read.
- T301's dot polarity is not confirmed: check at low voltage first.
- Limits marked UNVERIFIED in `limits/` (`grep -l UNVERIFIED limits/*`), among them both power transistors.
- Transformer board: 0.4 mm insulation layers with 2 oz inner copper must be confirmed with the board maker.
- Firmware is not written: set points, 1000 W limit, range switch at 185 V up and 165 V down.
- `sim/plots.py` still draws the design from before the loss work.

Build: `SYMBOL_DIRS=<KiCad symbols> SPACING=<PR 44>/tools/spacing/spacing.py bash build.sh`

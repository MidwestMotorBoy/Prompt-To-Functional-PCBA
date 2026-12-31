# T_FLY: planar flyback transformer, 18-32 V to 5 V 5 A + bias, 250 kHz

All numbers are calculated; nothing has been built or measured. Insulation is **functional only**, not a safety barrier.

**Design.** Ferroxcube E22/6/16/R-3C95 + PLT22/16/2.5/S-3C95 + clamp CLM-E22/PLT22, ungapped, **0.05 mm film under all three legs**. Turns **P 4 : S 1 : bias 3**. Dots: pins 1, 3, 5.

| Layer | Copper | Winding |
|---|---|---|
| F.Cu | 2 oz | P turns 1-2, bias turn 1 (0.25 mm trace in P's slit) |
| In1 + In2 | 1 oz each | S, 1 turn, both layers in parallel |
| B.Cu | 2 oz | P turns 3-4, bias turns 2-3 |

Pins: 1 VIN, 2 switch node, 3 SR FET drain (low side), 4 +5 V, 5 primary ground, 6 to bias diode.

**Why.** E22: 2 % of throughput lost, flux margin at the current limit. 4:1 gives D 0.53 / 0.39 and about 52 V on the FET before the leakage spike (100 V FET). P-S-S-P puts the 2 oz on the primary, puts both S layers in mirror positions, and beats S-P-P-S by 0.05 W at 18 V. 250 kHz kept: core and copper are balanced, so moving it buys little.
**Bias.** 3 turns give 15.3 V; less 0.7 V diode = 14.6 V. **A 47 ohm resistor after the first rectifier capacitor brings it to about 12.2 V at 50 mA.** Unloaded it is 14.6 V or more (leakage peak), so the controller must accept about 18 V or have a Zener. The turns ratio that hits 12 V directly (6:2:5) loses three times as much.
**Worth it?** Core set about EUR 4 at one piece, plus 2 oz copper and slots. Closest bought part seen, Coilcraft POE300F-50LD, is USD 4.18 but made for 36-72 V (7:1). I found no 18-36 V stock part, but the search was short. Board winding is justified by leakage and repeatability, not by price.

## Candidates (W at 18 V / 32 V, copper + typical core)

| Core, turns, order, film | L uH | Leak nH | B at max limit mT | W 18 V | W 32 V | |
|---|---|---|---|---|---|---|
| **E22 4:1:3 P-S-S-P 0.05** | 15.9 | 40 | 291 | **0.51** | 0.51 | chosen |
| E22 4:1:3 S-P-P-S 0.05 | 15.9 | 41 | 292 | 0.56 | 0.49 | S on outer layers is easier to wire |
| E22 4:1:3 S-P-P-S 0.075 | 11.2 | 40 | 231 | 0.61 | 0.57 | fallback if more flux margin is wanted |
| E22 3:1, no bias, 0.075 | 6.3 | 18 | 223 | 0.52 | 0.58 | bias would be 2 turns, 10 V |
| E22 5:1, no bias, 0.05 | 24.7 | 67 | 309 | 0.79 | 0.55 | |
| E22 6:1:5 0.075 | 25.2 | 101 | 254 | 1.09 | 0.69 | bias 25 V |
| E22 6:2:5 0.127 | 16.2 | 101 | 209 | 1.55 | 0.92 | bias 12.0 V directly |
| E18 4:1:3 0.075 (slot sizes guessed) | 6.0 | 36 | 319 | 1.11 | 1.47 | smaller, 2-3x loss |

Coarse grid except the first two rows.

## Results (copper at 80 C; ambient 40 C, still air)

| | 18 V, 5 A (worst copper) | 32 V, 5 A (worst flux swing) |
|---|---|---|
| D; primary valley / peak A | 0.53; 1.56 / 3.96 | 0.39; 0.55 / 3.68 |
| rms P / S A | 2.08 / 7.56 | 1.44 / 7.00 |
| Copper W (P, S) | 0.404 (0.183, 0.219) | 0.298 (0.097, 0.199) |
| Core W typical / maker's limit | 0.10 / 0.21 | 0.21 / 0.41 |
| Flux swing p-p; peak at full load | 121; 217 mT | 158; 201 mT |
| Hottest point, finished board, core typ / limit | 51 / 53 C | 51 / 56 C |
| Hottest point, bare board, core typ | 54 C | 53 C |

Rdc 38.9 / 3.70 / 240 mohm (P / S / bias). Lm 15.9 uH. Leakage 40 nH from P: 0.08 W at 18 V, plus what the clamp takes with it. P-S capacitance 109 pF.
**Current limit:** set 4.85 A nominal. At -10 % (4.36 A) it is 10 % above the full-load peak; at +10 % (5.32 A) flux is 291 mT, or 315 mT if L is 8 % higher. 80 % of Bmax is 328 mT.
**Spacing on the finished board, P or bias to S copper:** 0.90 mm outer, 0.501 mm inner layers. P-core-S sum 0.88 mm.
**Board:** KiCad DRC 0 violations, 0 unconnected, with one check silenced (hole clearance of inside joints J1, J2 to T1's own copper; `wind.py check` covers it). `short_check` passes, and fails as it should when a bridging pour is added.

## Not verified

- L, leakage, losses and temperature on hardware. Heat covers only the transformer: FETs, clamp and SR are absent and will warm the board. Convection 13.7 W/m2K assumes open air.
- Film: 5 um extra at each joint cuts L by roughly 10 %. Core loss exponents are assumed.
- The bias winding uses my extension to `wind.py` (`wind_cowound.diff`). Turn count was confirmed by a separate walk through the drawn copper (`turns.py`); its field model was not checked against anything else.
- P to bias is 0.25 mm with roughly 40-50 V across it. The provisional IPC table in `tools/spacing` asks 0.64 mm for uncoated outer copper over 30 V (0.3 mm coated). The brief sets no limit here: **owner to accept, or widen the slit.** The clamp must also keep spikes within the 60 V insulation limit.
- Vias: 3 inside joints carry 2.1 A rms. No converter simulation. Fab's 2 oz rules not checked.
- Stock: E half 2208 at DigiKey, EUR 1.83 (read today). Plate and clamp stock and price come from `cores.json`, not rechecked.

## Bench list

1. Lay a real core in a 1:1 print. 2. Before power: L at pin 1-2 (15.9 uH expected), leakage with 3-4 shorted, ratios and dots; trim with film. 3. Saturation: current ramp to 5.4 A, core at 100 C. 4. Drain ringing and clamp loss at 18 and 32 V. 5. Bias voltage at 0 and 50 mA, 5 V rail at no load and full load. 6. Core and winding temperature after 1 h at 18 V and 32 V, 5 A.

Files: `T_FLY.json`, `op.json` (18 V), `op_32V.json`, `solve.json`, `loss_*.json`, `heat_*.json` (bare board), `boardheat_*` (finished board), `T_FLY.png`, `board.png`, `T_FLY.pretty/`, `t_fly.kicad_pcb/.pro/.dru`, `drc.txt`, `short_check.txt`. Rebuild the board with `board.sh`.

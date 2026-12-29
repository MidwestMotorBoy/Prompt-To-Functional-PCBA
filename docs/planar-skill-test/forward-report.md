# T_ACF: planar transformer, active-clamp forward, 36-75 V to 12 V / 7 A, 300 kHz

**Every number is calculated; nothing has been measured.**

**Choice.** Ferroxcube E22/6/16/R-3C95 + PLT22/16/2.5/S-3C95 + clip CLM-E22/PLT22. **4 : 3 turns, 3-turn bias**, 0.025 mm film under all three legs, 6 layers all 2 oz, 1.6 mm. Functional insulation only.

| Layer | F | In1 | In2 | In3 | In4 | B |
|---|---|---|---|---|---|---|
| Copper | S turn 3a | S turn 1 | P turns 1-2 + bias | P turns 3-4 + bias | S turn 2 | S turn 3b |

Laminate F to B: 0.104 / 0.434 / 0.104 / 0.434 / 0.104 mm. Pins: 1 VIN (dot), 2 drain, 3 (dot) and 4 secondary, 5 (dot) and 6 bias.

**Why**
- *4:3.* Duty is 45 % at 36 V (2:1 needs 67 %, over the limit). It has the lowest loss of the ratios tried and lets the bias match the secondary turns. Cost: higher FET voltages than 5:3. Ideal stress is 65 to 96 V on the primary FET (use 150 V) and 56 V on the freewheel FET (use 80 to 100 V), before ringing.
- *Primary in the middle.* 0.434 mm core laminate between P and S instead of 0.104 mm, and 49 pF instead of 252 pF, for 2 % more loss. Price: more leakage (76 against 31 nH, turns alone).
- *300 kHz.* 400 kHz would save only 0.15 W here at 36 V, while the FETs would switch a third more often. 200 kHz costs 0.3 W more.
- *Film.* With no film, about 0.5 A of DC offset takes the core to 0.33 T; with 0.025 mm about 2.6 A. The 2.0 A pp magnetising current adds 0.03 W and helps soft switching.

**Bias: possible, with a small choke.** The simple ways fail: peak on-time rectifying follows Vin (2.1 : 1), and with these turns off-time rectifying gives 15 to 21 V. Rectify the on-time, add a freewheel diode and a 1 mH choke: the bias then equals Vout x 3/3 less one diode, **about 11.5 V at 36 and at 75 V**. Below about 16 mA the choke current stops and the voltage climbs towards 56 V at 75 V in, so fit a 13 V zener clamp or a preload. It exists only while the output is regulated, so start-up needs its own supply. Without a choke, the best option is 7:4 with 1 bias turn and a voltage doubler (roughly 11 to 14 V), at 2.8 W instead of 1.7 W.

**Candidates** (300 kHz, quick grid, watts at maker's core-loss limit)

| Core, turns, layers | 36 V | 75 V | Verdict |
|---|---|---|---|
| **E22 4:3+3, 6 layers, P inside** | 1.74 | 1.69 | chosen |
| E22 4:3+3, P S interleaved (A3) | 1.71 | 1.66 | 5 times the capacitance, 0.104 mm P to S |
| E22 5:3, no bias, 6 layers | 1.95 | 1.64 | a 4-turn bias would give 15.6 V |
| E22 5:4+4, 6 layers | 1.95 | 1.38 | more copper loss |
| E22 7:4+1, bias on own layer | 2.84 | 1.68 | hot copper at 36 V |
| E22 4:3, 4 layers | 1.95 | 1.78 | no room for the bias |
| E18 4:3+3, 6 layers | 3.03 | 3.49 | dB 340 mT, core too hot |
| Chosen with 1 oz inner layers | 2.48 | 2.05 | bare board 114 C: 2 oz inside is needed |

**Results** (7 A, 50 C ambient, still air)

| | 36 V (worst copper) | 75 V (worst core) |
|---|---|---|
| Duty; current rms P / S | 0.45; 3.6 / 4.7 A | 0.22; 2.5 / 3.3 A |
| Copper W | 0.86 | 0.45 |
| Core W, typical / limit | 0.45 / 0.91 | 0.63 / 1.26 |
| Total W, typical / limit | 1.31 / **1.77** (2.1 % of output) | 1.08 / 1.71 |
| Flux swing pp / peak | 171 / 94 mT | 171 / 94 mT |
| Hottest point, 70x60 board with pours, h = 13.7 | 81 C | **83 C** |
| The same with weaker cooling, h = 10 | 88 C | 90 C |

Bare board (`wind.py heat`): 94 C at 36 V. These figures have no other heat source on the board; the FETs will add to them.

| From the finished board's copper | P | S | Bias |
|---|---|---|---|
| Inductance uH (spec model) | 28.5 (26.5) | 16.0 (14.9) | 16.1 (15.0) |
| DC mohm at 100 C | 41.8 | 11.3 | 264 |

Leakage seen from P with S shorted: **123 nH** on the board. KiCad DRC: 0 violations, 0 unconnected. Short check and drawn-copper check pass. Both were seen to fail on a copy with a bridged slit, and DRC failed on a 0.35 mm P-S gap (`board/neg/`).

**Requirements.** Duty, bias range, stack-up, 0.5 mm P-S on a layer and 0.1 mm laminate: met on paper. Three limits:
- P to core to S is only 0.28 mm (0.25 + solder mask 0.03): the ferrite must count as a floating conductor.
- Bias to primary is 0.30 mm with up to about 96 V peak across it. That fits the provisional table's coated column to 100 V, not its bare outer-layer figure (0.64 mm), and leaves nothing for ringing.
- **The controller must limit volt-seconds to about 85 V.us** (normal 54). One 65 % pulse at 75 V would be 162 V.us, 0.56 T: saturated.

**Buy instead?** Coilcraft POE120PL-12L (2:1:1, 200 kHz, 18.9 / 6.8 mohm, 0.37 uH leakage, 8.09 USD at 1, 6.93 at 100) has about half the copper resistance, but needs 67 % duty at 36 V. If 70 % were allowed, buying it would be the simpler choice.

**Cores** (DigiKey, web page read 2026-12-29): E half 2,208 in stock, 3.19 CAD at 1; plate 1,862, 28.50 ZAR at 1. Clip 0.83 CAD; its stock comes from `cores.json`, not rechecked.

**Not verified:** core loss at 300 kHz (exponents borrowed from 3C96, no 3C95 data at this frequency); the inductance model on E22 (`coretest` reads 6 to 12 % high and fails its own 10 % limit); film and joint thickness (5 um is about 10 % of L); 0.104 mm prepreg between 2 oz layers (ask the fab); core tolerance fit; clamp and bias waveforms (no circuit simulation); spacing table values (provisional).

**Bench list:** 1. Lay a real core on a 1:1 print. 2. Section or measure the stack-up. 3. Resistance of each winding. 4. Inductance 26 to 29 uH at pins 1-2, then trim with film; leakage at 300 kHz with 3-4 shorted. 5. Polarity of the dots. 6. P-S capacitance and insulation test at the level you choose. 7. Saturation current by single pulses. 8. Power up at 36, 48 and 75 V: drain ringing, bias at 0, 16 and 30 mA, output steps. 9. Core and winding temperature after 1 h at 50 C.

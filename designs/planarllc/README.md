# planarllc: isolated 48 V to 12 V converter with its transformer in the board copper

42 to 56 V in, 12 V at 10 A out (120 W). Half-bridge LLC at 150 to 230 kHz with a synchronous rectifier. The transformer (4 turns to 2 + 2) and the
resonant inductor (2 turns) are both board copper around bought Ferroxcube E22 cores. 100 x 57 mm, 6 layers, 2 oz on every layer, 92 parts on top.
**Nothing has been ordered, built or measured.** Every number below is calculated.

**Assumptions made by Claude** (Logan's request named none): the topology, 42 to 56 V in, 12 V 10 A out, still air at 25 C, and functional insulation only.
It is not a safety barrier: do not feed it from the mains side of anything.

![windings](layout/pics/windings.png)
![heat](layout/pics/heat42.png)

## Cores to buy, two sets (read 2026-12-29, recheck)

| Part | Stock | Price |
|---|---|---|
| E22/6/16/R-3C95, E half without gap | 2,208 (DigiKey 1779-1015-ND) | 3.19 CAD at 1 |
| PLT22/16/2.5/S-3C95, plate | 1,862 (DigiKey 1779-1147-ND) | 28.50 ZAR at 1 |
| CLM-E22/PLT22, clamp | 163,044 (DigiKey), 5,852 (Farnell 926541) | 0.48 EUR at 1 |

The gap is one layer of 0.127 mm (5 mil) Kapton film without adhesive between E half and plate, under all three legs, the same for both parts. No gapped version was in stock.

## Inductance

| | Ideal winding (sim/inductance.py) | Copper as drawn on the finished board (tools/planar/drawn.sh) |
|---|---|---|
| Transformer magnetising inductance | 7.25 uH | 7.25 uH |
| Leakage, primary to either secondary, seen from the primary | 46 nH | 110 nH |
| Leakage, secondary to secondary | 12 nH | 37 nH |
| Resonant inductor | 1.81 uH | 1.82 uH |
| Resistance at 80 C: primary, each secondary, inductor | 31.4, 8.8, 2.6 mohm | 31.2, 8.6, 2.7 mohm |

The drawn copper has more leakage because the ideal model leaves out the terminals and the steps between layers. The simulation uses 1.93 uH in series (inductor plus leakage) and 7.0 uH magnetising.
The ideal model gives the maker's AL for five gapped E22 cores within +2 to +8 %. The drawn-copper solve agrees within 2 % with a second method (a Neumann sum in air, no core). The film thickness matters more than either: it is the whole gap.
The first version of this board, with the shorted turn, reads 0.005 uH and 0.34 turns in the same solve.

## Operation at 10 A (sim/operating.py, closed loop)

| Input | Frequency | Loss | Efficiency | Ripple |
|---|---|---|---|---|
| 42 V | 149 kHz | 6.8 W | 94.6 % | 132 mVpp |
| 48 V | 176 kHz | 6.3 W | 95.0 % | 84 mVpp |
| 56 V | 217 kHz | 6.7 W | 94.7 % | 56 mVpp |

The bridge switches at zero voltage at every point tried. At 42 V the transformer loses 3.1 W in copper and 0.2 W in the core, the inductor 0.6 and 0.3 W. Core loss is the typical curve; the maker's limit is about twice that.
Loop: phase margin 72 degrees or more and gain margin 15 dB or more at the corners tried (42 to 56 V, 1 to 10 A, opto gain 0.9 to 2.4). A 5 to 10 A step moves the output by 0.19 to 0.34 V peak to peak, ripple included.
Primary switching loop: 0.79 nH, solved on the board with the short fixed, two grid positions. The rectifier loops did not fit in this machine's memory and are not solved.

## Cold start (sim/start.py, 13 corners, 42 to 56 V)

| | First version | This version | Limit |
|---|---|---|---|
| Highest output during start | 12.95 V | 12.47 V | over-voltage trip, 13 V at the lowest (was about 12.5 V) |
| Peak tank current | 48 to 88 A | 19 to 31 A | about 33 A, where L1's core saturates hot |
| Resonant capacitor | 110 to 199 V | 54 to 77 V | 100 V rating |
| Over-current pin | up to 2.1 V | up to 0.85 V | stops at 0.9 to 1.1 V, latches off at 1.8 to 2.2 V |

The first version would most likely have tripped its own protection at power-up. An earlier model hid the current surge because it fed the opto LED from a fixed 12 V; on the board the LED is fed from the output, which starts at zero.
The UCC25600 then starts at only 224 kHz, too close to the 181 kHz resonance for an empty output capacitor. Fixes: Q5 with R28 and R29 raises the first frequency to about 335 kHz and fades out as the soft-start pin passes 2.5 V;
C8 went from 47 to 470 nF (about 0.3 s soft start); D4 went from 12 to 13 V, so the over-voltage trip lies between about 13 and 15.4 V.
Not known: whether the controller's burst mode (above 300 to 400 kHz) also acts during soft start. If it does, it delays the start until the frequency has come down. L1's saturation is not in the simulation. Watch the tank current on the first power-up.

## Heat at 10 A, 25 C still air (tools/planar/heat3d.py: every copper layer, every via, both cores)

| | 42 V in | 56 V in |
|---|---|---|
| Transformer winding, hottest point | 87 C | 80 C |
| Transformer ferrite | 83 C | 77 C |
| Inductor winding | 63 C | 63 C |
| Rectifier FETs | 76 C | 74 C |
| Bridge FETs | 64 C | 69 C |

What moves it, transformer winding (tried on the board one revision earlier, which read 84 C): core loss at twice typical 87 C, worse surface cooling (10 instead of 13.7 W/m2K) 98 C, a light fan (25 W/m2K) 66 C, half the board's own heat conduction 88 C. It rises one for one with ambient:
55 C ambient would put it near 117 C, so plan air flow above about 45 C. Part temperatures are at their pads; junctions sit a little higher.

Changed because of these sums:
- Rectifier FETs: BSC014N04LS to BSC026N04LS. The first pair wanted 42 mA of gate current at 222 kHz; the UCC24624 is only sure to give 41 mA.
- Snubber resistors 0805 to 1206 (0.13 W each at 56 V, the 0805 is rated 0.125 W). Gate resistors 0603 to 0805.
- Copper on the bottom layer, tied by vias, under the rectifiers.

**Shorted turn, found by Logan 2026-12-29 and fixed:** in the first version the SW pour ran 0.3 mm past the inductor's terminal and bridged the slit to the
other end of turn 1 on the top layer (`layout/pics/short-fixed.png`); the LX pour was 0.05 mm from it on three layers. KiCad cannot see this, because the winding is a net-tie footprint.
`tools/planar/short_check.py` now looks for it on the finished copper and `make_board.sh` stops on it. Files made before that fix must not be used.

## Open

- Q5's data sheet could not be opened here. The pins follow the standard BC847BPDW1 order; check them against LRC's sheet before ordering.
1. Measure both inductances on the first board before applying power; trim with film thickness.
2. Unread: Infineon and Lite-On sheets (blocked here). FET and opto numbers come from the JLC parts table; the opto's bandwidth (30 kHz), the FETs' 6 ns turn-off overlap and the core-loss exponents are assumed. The frequency exponent (1.45) is probably low: a sister grade, 3C96, suggests about 1.9, which would add 20 to 40 % to the core loss, or 0.1 to 0.2 W in all. The heat check at twice the core loss (3 C hotter) covers that. The solver also reads thin-gap inductance a few % high because it uses a flat permeability of 3000; PR 48 has a better value.
3. The core cut-outs follow the E22 sheet read as text, not its drawing. Check the fit with a 1:1 print and a real core. Terminal blocks: Phoenix footprint, WJ500V part of the same pitch.
4. Plates and clamps stand about 3 mm below the board, so use standoffs. All soldered parts are on top.
5. Below about 0.5 A at 56 V the converter runs at its top frequency and the simulation had not settled. Check light load.
6. Snubbers are a first guess, made before the 37 nH between the secondaries was known. Look at the drain ringing first. 2 oz on inner layers costs more; with 1 oz inside, transformer copper loss rises from 3.1 to about 4.4 W.
7. T1 and L1 show as "FAIL" in the sourcing report because their cores have no LCSC number. That is expected: they are bought separately and fitted by hand.
8. 48 V side and 12 V side copper: 3 mm apart on every layer, except at C36 (1.8 mm between its own pads) and inside the transformer (0.1 mm of prepreg between primary and secondary layers).

## Rebuild

`SYMBOL_DIRS=<KiCad symbols> ./build.sh`, `python3 sim/inductance.py`, `python3 sim/operating.py`, `python3 sim/start.py`, `layout/make_board.sh`, `layout/heat.sh`, `tools/planar/drawn.sh layout/planarllc.kicad_pcb layout/drawn_job.json`, then `tools/fab/make_fab.sh`.

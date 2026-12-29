# planarllc: isolated 48 V to 12 V converter with its transformer in the board copper

42 to 56 V in, 12 V at 10 A out (120 W). Half-bridge LLC at 150 to 230 kHz with a synchronous rectifier. The transformer (4 turns to 2 + 2) and the
resonant inductor (2 turns) are both board copper around bought Ferroxcube E22 cores. 100 x 57 mm, 6 layers, 2 oz on every layer, 89 parts on top.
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

| | Value | From |
|---|---|---|
| Transformer magnetising inductance | 7.25 uH (7.0 used in the simulation) | sim/inductance.py, 3-D field model |
| Leakage, primary to either secondary | 46 nH | same |
| Leakage, secondary to secondary | 12 nH | same |
| Resonant inductor | 1.81 uH | same |
| Resistance at 80 C | primary 31.4, each secondary 8.8, inductor 2.6 mohm | tools/planar/winding6.py |

Check of the field model: it gives the maker's AL for five gapped E22 cores within +2 to +8 %, always high. The film thickness matters more: it is the whole gap.

## Operation at 10 A (sim/operating.py, closed loop)

| Input | Frequency | Loss | Efficiency | Ripple |
|---|---|---|---|---|
| 42 V | 151 kHz | 6.8 W | 94.6 % | 132 mVpp |
| 48 V | 179 kHz | 6.3 W | 95.0 % | 82 mVpp |
| 56 V | 222 kHz | 6.7 W | 94.7 % | 53 mVpp |

The bridge switches at zero voltage at every point tried. At 42 V the transformer loses 3.1 W in copper and 0.2 W in the core, the inductor 0.6 and 0.3 W. Core loss is the typical curve; the maker's limit is about twice that.
Loop: phase margin 76 degrees or more and gain margin 16 dB or more at the corners tried (42 to 56 V, 1 to 10 A, opto gain 0.9 to 2.4). A 5 to 10 A step moves the output by 0.21 to 0.37 V peak to peak, ripple included.
Primary switching loop: 0.79 nH (one grid position). The rectifier loops did not fit in this machine's memory and are not solved.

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

1. Measure both inductances on the first board before applying power; trim with film thickness.
2. Unread: Infineon and Lite-On sheets (blocked here). FET and opto numbers come from the JLC parts table; the opto's bandwidth (30 kHz), the FETs' 6 ns turn-off overlap and the core-loss exponents are assumed.
3. The core cut-outs follow the E22 sheet read as text, not its drawing. Check the fit with a 1:1 print and a real core. Terminal blocks: Phoenix footprint, WJ500V part of the same pitch.
4. Plates and clamps stand about 3 mm below the board, so use standoffs. All soldered parts are on top.
5. Below about 0.5 A at 56 V the converter runs at its top frequency and the simulation had not settled. Check light load.
6. Snubbers are a first guess. 2 oz on inner layers costs more; with 1 oz inside, transformer copper loss rises from 3.1 to about 4.4 W.
7. T1 and L1 show as "FAIL" in the sourcing report because their cores have no LCSC number. That is expected: they are bought separately and fitted by hand.
8. 48 V side and 12 V side copper: 3 mm apart on every layer, except at C36 (1.8 mm between its own pads) and inside the transformer (0.1 mm of prepreg between primary and secondary layers).

## Rebuild

`SYMBOL_DIRS=<KiCad symbols> ./build.sh`, `python3 sim/inductance.py`, `python3 sim/operating.py`, `layout/make_board.sh`, `layout/heat.sh`, then `tools/fab/make_fab.sh`.

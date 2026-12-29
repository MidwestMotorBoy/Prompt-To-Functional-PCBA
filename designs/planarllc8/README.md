# planarllc8: the 48 V to 12 V planar converter, made for lower loss

42 to 56 V in, 12 V at 10 A out (120 W). A second version of `designs/planarllc`, which stays as the reference. **96.3 % at 48 V and 10 A by the same loss model that gives the reference 95.0 %.**
109 x 66 mm, 8 layers, 2 oz on every layer, 92 parts, all on top. **Nothing has been ordered, built or measured.** Every number below is calculated.

As in the reference, Claude chose the topology and the ratings, and the insulation is functional only: do not feed it from the mains side of anything.

![windings](layout/pics/windings.png)
![heat](layout/pics/heat42.png)

## Result (sim/operating.py, closed loop; the reference by the same sums is `python3 sim/operating.py reference`)

| Input, output | Loss before | Loss now | Efficiency before | Efficiency now | Now, core loss at the maker's limit |
|---|---|---|---|---|---|
| 42 V, 10 A | 6.8 W | 5.3 W | 94.6 % | 95.8 % | 95.6 % |
| 48 V, 10 A | 6.4 W | 4.7 W | 95.0 % | 96.3 % | 96.0 % |
| 56 V, 10 A | 6.9 W | 5.1 W | 94.6 % | 95.9 % | 95.6 % |
| 48 V, 5 A | 3.3 W | 2.3 W | 94.8 % | 96.3 % | 96.0 % |
| 48 V, 2.5 A | 2.5 W | 1.8 W | 92.3 % | 94.5 % | 94.0 % |
| 48 V, 1 A | 2.1 W | 1.5 W | 84.9 % | 88.8 % | 87.8 % |

Where the 48 V, 10 A watts go, before and now: transformer copper 2.62 and 1.67, transformer core 0.31 and 0.21, inductor 0.89 and 0.61, bridge FETs 0.77 and 0.61, rectifier FETs 0.77 and 0.69, the rest 1.04 and 0.89.
Copper is taken at 80 C, and the board runs cooler than that. The fuse and the terminal blocks are not in either sum.

## What was tried (transformer copper plus core, 48 V, 10 A, 177 kHz, 2 oz)

| 4 turns to 2 + 2 | 6 layers | 8 layers | 10 layers | 12 layers |
|---|---|---|---|---|
| E22 core | 2.8 W (reference) | 2.2 W | 2.2 W | 1.7 W |
| E32 core | 2.1 W | **1.8 W** | 1.8 W | 1.3 W |

- 12 layers would bring the converter to about 96.7 % (estimate). It costs more and was not laid out.
- E32 on 6 layers with a mixed inductor winding: about 96.1 % (estimate). The cheaper board, if 8 layers of 2 oz turn out dear.
- 8 layers of 1 oz: 3.2 W instead of 1.8 W in the transformer, which gives most of the gain back.
- 2 turns to 1 + 1: 1.5 W with E32, but 1.1 W of it is core loss, which can be 1.7 times higher by the maker's limit.
- Inductor with its two turns mixed through the stack (1-2-2-1-1-2-2-1) instead of grouped: 20 to 30 % less AC resistance.
- FETs with less resistance: no gain, their extra gate drive eats it. Frequency: within 0.1 % from 110 to 170 kHz.

These come from quick studies with `tools/planar/window.py`; only the chosen version was solved as drawn.

## Magnetics

| Part | Stock 2026-12-29 | Price at 1 |
|---|---|---|
| T1: E32/6/20/R-3C95, E half | 2,308 (DigiKey 1779-1025-ND) | 3.13 USD |
| T1: PLT32/20/3.2/R-3C95, plate | 1,906 (DigiKey 1779-1152-ND) | 2.39 USD |
| L1: E22/6/16/R-3C95 + PLT22/16/2.5/S-3C95 + CLM-E22/PLT22 | as in the reference | |

Kapton film under all legs: **0.127 mm (5 mil) under T1, 0.102 mm (4 mil, two layers of 2 mil) under L1.** Swapping them is an easy mistake; the board says which is which.
T1 has no clamp in stock: hold it with tape or a drop of epoxy on the outer legs.

| | Ideal winding (sim/inductance.py) | Copper as drawn (tools/planar/drawn.sh) |
|---|---|---|
| T1 magnetising inductance | 11.68 uH | 11.67 uH |
| T1 leakage, primary to either secondary, seen from the primary | 24 nH | 114 nH |
| T1 leakage, secondary to secondary | 4 nH | 37 nH |
| L1 | 2.18 uH | 2.19 uH |
| DC resistance at 80 C: primary, secondaries, inductor | 13.2, 7.2 and 7.3, 2.0 mohm | 13.1, 7.1, 2.0 mohm |

The drawn copper includes the terminals and vias, which the ideal model leaves out, and they dominate the leakage: about the same as the reference (110 and 37 nH) in spite of the better layered winding.
The simulation uses the drawn values: 2.31 uH in series, 11.67 uH magnetising. The film is the whole gap, so its thickness matters more than either model.

## Circuit changes

- Resonant capacitor 0.6 uF (six 100 nF), so full load runs at 104 to 170 kHz. R7 2.2k, R8 620R.
- Over-current trip R11 12k: about 13 A out at 42 V.
- Second 470 uF output capacitor. Ripple 141, 87, 55 mVpp at 42, 48, 56 V. A 5 to 10 A step moves the output 0.31, 0.22, 0.39 V peak to peak.
- Loop, at 42, 48, 56 V with 10 A and 42 V with 1 A: phase margin 80 degrees or more, gain margin 21 dB or more. At 56 V and 1 A no crossover was found above 300 Hz, so the margin there is unknown.
- Bridge at zero voltage at every point tried. At 56 V it regulates by frequency down to 0.5 A; at 0.05 A it relies on the UCC25600's burst mode.
- **Start-up, which matters for the reference too:** with 47 nF soft start the reference peaks at 13.0 V when starting at 42 V and full load, and its over-voltage latch trips anywhere from 12.5 to 14.5 V, so it could latch off at start.
  Here soft start is 100 nF (peak 12.8 V) and the zener 13 V (trips at 13.5 V or more). `designs/planarllc` has not been changed.

## Heat at 10 A, 25 C still air (tools/planar/heat3d.py)

| | 42 V in | 56 V in | Reference, 42 V |
|---|---|---|---|
| Transformer winding, hottest point | 57 C | 53 C | 87 C |
| Transformer ferrite | 55 C | 52 C | 83 C |
| Inductor winding | 49 C | 49 C | 63 C |
| Rectifier FETs | 57 C | 55 C | 76 C |
| Bridge FETs | 52 C | 55 C | 64 C |

Less loss accounts for part of it, a board and core with more surface for the rest.

## Checks

- Shorted turns (`tools/planar/short_check.py`) and turns, inductance and resistance from the finished copper (`drawn.sh`): pass, no closed rings. Every layer also looked at by eye around the winding terminals.
- KiCad: 0 errors, 0 open. Netlist equal to the code. Intent gate: no findings.
- Pours between the parts, solved as drawn (`sim/board_copper.py`): 0.13 to 0.17 W at 10 A; the loss table assumes 0.20 to 0.23 W.
- Fab files and offline gerber check: pass, but with the 6-layer 2 oz rule set; there is none for 8 layers yet.

## Open

1. The stack-up is assumed: 1.6 mm, 0.149 mm between layers. [JLCPCB lists 2 oz inner copper](https://jlcpcb.com/capabilities/pcb-capabilities) but says it [depends on layer count and thickness](https://jlcpcb.com/help/article/jlcpcb-copper-weight). Ask before ordering. A different spacing changes leakage and loss a little, the inductances hardly.
2. The E32 sheet gives no board cut-out. Ours is the largest core plus about 0.15 mm a side: check with a 1:1 print and a real core.
3. Measure both inductances before applying power, and trim with film thickness.
4. Guesses in the loss model, the same for both boards: 6 ns turn-off overlap, 175 ns of body diode a cycle, snubber values (chosen before the 37 nH between the secondaries was known: look at the drain ringing first). The difference between the boards is firmer than either number.
5. Switching loops were not solved for this layout. The bridge placement is the reference's, moved.
6. Stock was not run through the sourcing gate here.

## Rebuild

`SYMBOL_DIRS=<KiCad symbols> ./build.sh`, `python3 windings.py footprints planarllc8.pretty`, `python3 sim/inductance.py` (3 min), `layout/make_board.sh`, `../../tools/planar/drawn.sh layout/planarllc8.kicad_pcb layout/drawn_job.json --json=layout/drawn.json`, `python3 sim/operating.py`, `layout/heat.sh`, then `tools/fab/make_fab.sh`.

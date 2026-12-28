# PD Tap: the second board through the flow

> **State 2026-12-28:** circuit and layout agree, the layout is new (4 layers, `layout/`), and the design gates pass. The converter is now
> an LMR33630 with a thermal pad: the kit's thermal model reads 46 K against the 60 K budget (see Heat). Several facts about the CH224A could not be read. Nothing was tested on hardware.

Made 2026-12-10, circuit changed 2026-12-27 and 28, laid out again 2026-12-28, to find out how much of the prompt-to-PCBA flow is tied to the Monolith board. Everything here was
produced in one cloud session with the repo's own tools. **Nothing has been ordered and nothing has been built.**
Where the flow broke or needed a Monolith-specific workaround: `docs/second-board/FINDINGS.md`.

## The prompt

> I want a small board I can plug a USB-C PD charger into and get a solid 5 V at 3 A on a screw terminal. A
> microcontroller should measure input voltage, output voltage, output current and temperature, be able to switch the
> output off, and talk over I2C or UART. Status LEDs and a button. JLCPCB assembly, parts on one side.

Answers assumed for the questions a requirements stage would ask (nobody was asked; change them in `top.py`):
PD request 9 V (resistor option for 12 / 15 / 20 V); output switched by the MCU and off at reset; no protection against
reverse feed; safe on a plain 5 V source (output stays off); 58 x 36 mm, four M2.5 holes, connectors on the edges.

**Charger:** 9 V at 2 A or more, sold as a 20 W charger. The first version asked for 20 V. On the CH224A that is
R103 = 120k, and then the charger must list 20 V, which is guaranteed only from 45 W. Do not leave R103 out: what the CH224A then asks for is not documented.

## Circuit (75 parts, C209 not fitted, with 9 test points, 40 nets, five blocks in `top.py`)

| Block | Parts |
|---|---|
| PD input | USB-C 16-pin receptacle, TVS2200 flat-clamp TVS, CH224A sink controller (R103 6.8k on CFG1 = 9 V) |
| Buck | LMR33630ADDAR (400 kHz, C841384), 10 uH (MWSA1004S-100MT), 10 uF + 220 nF in, 4 x 22 uF out, 100k / 24.9k = 5.02 V, 1 uF on VCC, 100 nF boot, C209 an empty place for a feed-forward capacitor; EN on VBUS, PG open |
| Output | 10 mohm shunt + INA180A2 (1.5 V at 3 A), TPS22965 load switch with a 9 ms rise, screw terminal, dividers and NTC to the ADC |
| MCU | AP2112K-3.3, STM32G030F6P6, SWD header, I2C/UART header, button, two LEDs for firmware, two that need none (3V3, PD contract) |
| Test points | GND x 2, VBUS, 5V, 5V_OUT, 3V3, PD_OK_N, ISENSE, OUT_EN |

### Output switch: what it can start

TPS22965 (SLVSBJ0F), C308 = 4700 pF. Computed, not measured.

| Quantity | Value | From |
|---|---|---|
| Rise time, 10 to 90 % | 9.1 ms; 7.4 ms fastest | Equation 1: (0.38 x 4700 + 34) us/V x 5.02 V. Fastest: C308 at -10 %, and TI's measured table is 10 % quicker than the equation |
| Inrush into C304 (22 uF) alone | 0.01 A | Equation 2: C x 5.02 V / 9.1 ms |
| with 470 uF outside | 0.26 A (0.32 A fastest) | C304 adds 0.01 A |
| Current the weakest buck gives | 3.37 A | (2.9 A valley + 3.85 A peak limit) / 2, SNVSAN3F eq. 1 and 7.5; 0.02 A goes to the 3.3 V rail |
| Largest load capacitance, 3 A drawn during the rise | **500 uF** | 0.355 A x 7.4 ms / 5.02 V, less C304 |
| Largest load capacitance, no load current | **880 uF** | Set by TI's 1000 uF limit on the buck's total output capacitance (9.2.2.5), less the 111 uF on the board. The current alone would allow some 4900 uF |
| Loss at 3 A | 0.225 W, about 16 K at the chip | 25 mohm, the maximum to 105 C (7.5); 72.3 K/W (7.4) |

- It has **no current limit**: the buck's limit (3.85 to 5.05 A peak) and hiccup remain. In a hard short C204, C205, C207, C208 and C309 (89 uF, twice as much as before) empty through it, over
  its 8 A pulse rating.
- Its body diode conducts from the output back to 5 V when it is off (requirement GEN-002 allows that). Do not feed J301.
- When off it discharges the output through 225 ohm.
- During a start into a 3 A constant-current load it loses up to 15 W for some milliseconds. TI gives no safe-operating-area curve: unverified.

### Heat at 9 V in, 3 A out

TI's curve for this package at 5 V out, 400 kHz (SNVSAN3F figure 9-7), read from the PDF picture at 400 dpi, +-0.3 % (+-0.05 W): 93.1 % at 8 V in, 92.8 % at
12 V in. Between them 93.0 % at 9 V, so 15 / 0.930 - 15 = **1.13 W**, TI's inductor included. Less that inductor (0.126 W in 14 mohm, 0.03 W core assumed):
**0.98 W in U201**. If both FETs are at their maximum resistance, hot, it is 1.48 W.

Board: U201 0.98, L201 0.30, U302 0.225, R301 0.09, U401 0.036, U101 0.11 and copper 0.075 (budget) = 1.82 W, 89.2 % (EFF-001 asks 89 %). Input at 3 A:
1.88 A at 9 V, 1.98 A at 8.55 V, so a 9 V 2 A charger has almost no margin.

**On this layout** (`tools/copper/thermal.py`, bare board, still air, +-19 %; `layout/die.py` prints the table). Rise over ambient, budget 60 K:

| U201's heat goes into | Hottest pad | Thermal pad, mean |
|---|---|---|
| the thermal pad (`constraints.json`; the die sits on it: 4.3 K/W down, 54 K/W to the top) | **46 K** | 45 K |
| all connected pads by area (the kit's default) | **48 K** (BOOT) | 42 K |
| the thermal pad two thirds, the other pins one third | 46 K | 42 K |
| the thermal pad, FETs at their hot maximum (1.48 W) | **63 K** | 61 K |

The budget is met with the typical loss and missed by 3 K with the worst part. Old board with the TPS54302: 73 K (94 K before the tool left open pins out).
Others: L201 40 K, U302 36 K, U101 34 K, R301 34 K; board mean 27 K.

| Junction of U201 (125 C allowed) | 25 C ambient | 40 C ambient |
|---|---|---|
| 0.98 W | 74 to 85 C | 89 to 100 C |
| 1.48 W | 92 to 108 C | 107 to 123 C |

Low figure: 4.3 K/W from the pad to the junction (RthJC, bottom). High figure: 13.8 K/W (psi-JB). Old board: 110 to 131 C at 25 C. An enclosure is not in these numbers.

**The thermistor reads low.** TH301 stands on U201's ground pour, 1.9 mm from the thermal pad's copper: 34 to 35 K where the pad has 45 K, so about 10 K less (15 K with the worst
part). Firmware must add that to its limit, after it is measured. Its old place, south-west of the converter, read 32 K.

**Against TI's figures** (9-3, DDA, 4 layers, read from the picture): about 42 K/W at 7 cm2 of copper, 28 at 20 cm2, 24.5 at 58 cm2. This board has 20.9 cm2, so 28 K/W by TI.
The kit's model with U201 alone gives 34.2 K/W to the pad and 38.5 K/W to the junction. TI's board has 2 oz outside and 1 oz inside, this one 1 oz and 0.5 oz, so the
higher figure is plausible; it is not a check of the model. TI's JEDEC board gives 42.9 K/W.

### Output voltage at 3 A (LOAD-001: 4.7 to 5.35 V at the terminal)

| | Typical | Lowest | Highest |
|---|---|---|---|
| Buck at the sense point, between C204 and C205 (VFB 0.985 / 1 / 1.015 V, 1 % resistors) | 5.02 V | 4.86 V | 5.17 V |
| R301, 10 mohm 1 % | -30 mV | -30 mV | 0 (no load) |
| U302, 16 mohm typical, 25 mohm maximum | -48 mV | -75 mV | 0 |
| Copper from the sense point to J301, 2.6 mohm by the solver | -8 mV | -8 mV | 0 |
| **At J301** | **4.93 V** | **4.75 V** | **5.17 V** |

Not in the sum: the buck's own load regulation, up to 1 % more at light load (PFM), ripple (3 mV from the capacitance, 7 mV worst, computed), and the cable behind the terminal. The prompt gives no tolerance; 4.7 to 5.35 V is assumed.

## Layout (`layout/`)

58 x 36 mm, 4 layers (JLC04161H-7628, 1 oz outside, 0.5 oz inside), all parts on top. `layout/rebuild.sh <run>` makes the board again from its text files.

- Power runs one way, left to right: J101, D101, C202 / C201 / U201, L201, C204 / C205 / C207 / C208, R301, U302, J301. C201 (220 nF) sits at U201's VIN and PGND
  pins, C202 (10 uF) behind it, as in TI's layout. SW is one short pour from the pin to L201 (0.3 mohm). VCC and boot capacitors stand at their pins.
- U201's thermal pad has 18 vias (3 x 6, 0.3 mm) to In1 and to the B.Cu ground pour; 12 more stand in the ground pour beside it. TI asks for 12 at least.
  **Order epoxy filled and capped vias (via-in-pad): U201's pad needs them.** 12 of the 18 are in the solder window.
  If a fab cannot do that, a reviewer tested another via set: 10 vias in the pad's copper outside the window (x 115.5 and 119.5; y 114.5, 115.03, 115.56, 116.09, 116.62). DRC was clean;
  the rise is 51 K, and 70 K with the worst part, over the budget. It needs a changed board file.
- BOOT and VCC run to their capacitors 0.5 mm wide. C209 (0603, empty) lies straight across R201: after the load step on the bench it can take 33 pF first, about 58 pF at most (eq. 9).
- R302 and R303 take the inner edges of R301's pads with their own tracks. TH301's ground pad sits on the pour that takes U201's heat; its signal crosses on In2, under the ground plane.
- J101 stands 1.01 mm further out than before (x = 103.19), J301's wire entry is flush with the edge (x = 153.4). Outline and holes did not change.
- The 5 V feedback is sensed between C204 and C205 (x = 136) and runs to R201 on B.Cu in one piece, with two vias at each end: one open via
  does not open the loop, which would lift 5 V towards VBUS.
- 149 vias; five in U101's thermal pad. C204 and C205 have three ground vias each. Ground pads of the power parts are solid in the pour
  (`SOLID` in `finish.py`); small parts and hand-soldered pins keep their relief.
- D101, C204, C208, TH301 and many small parts have no printed reference: no spot at a readable size stands nearer to them than to another part. Test points carry the net name.

## What was run, and the result

| Stage | Result |
|---|---|
| Circuit as code, intent gate (`SYMBOL_DIRS=... ./build.sh`) | 75 parts, 40 nets, no findings; 3 waivers (C209 on the feedback node; D301 working voltage; D301 clamp against U302) |
| Drawn sheets | KiCad's netlist of the sheets equals the code netlist, 0 differences; `out/sheets/pdtap.pdf` |
| ERC | 5 errors, all "power pin not driven" (the drawer puts no power flags on the sheets) |
| Requirements (`--draft`) | pass; 19 assumed answers still unsigned |
| Sourcing | pass, 0 FAIL, 18 warnings (snapshot of 2026-12-26). J301, J401 and J402 have no code and are hand-fitted |
| Order code against part (`second_source.py`) | 55 codes, 0 mismatched |
| Simulation; schcheck | pass (tolerances, rise time, inrush, ripple, inductor peak 3.45 A worst against 3.85 A limit and 8.5 A saturation); 0 findings |
| Bring-up plan (`bringup/plan.md`) | regenerated, gate pass; nothing measured |
| KiCad DRC, zones refilled | 0 errors, 0 unconnected |
| Layout grade (`layout.sh grade --hot`) | gate pass; hot loop 0.60 nH (limit 8.42); copper loss 0.043 W (budget 0.075); 10 of 10 soft rules; pickup on the feedback net 0.74 mV (budget 15 mV); no hard rules are declared |
| Thermal budget 60 K | met: 46 K (48 K with the heat on all pads; 63 K for the worst part, see Heat) |
| `tools/review/usecheck.py` | pass, 0 fail, 1 warning (nets without a probe point) |
| Fab package (`tools/fab/make_fab.sh`) | board gate pass, gerber DFM pass with 14 warnings; `fab/` holds order notes, BOM and CPL without the hand-fitted parts and test points (`fab/hand_parts.py`). 12 rotations flagged to check in the preview, and U201, which the tool does not flag |

## Changes 2026-12-27 and 28 after review

| Finding | What was done |
|---|---|
| C1 20 V request | 9 V: R103 = 6.8k. VBUS 2 A; its 21 V ceiling stays, so the 12, 15 and 20 V options stay legal |
| C2 no feed-forward capacitor | Was added for the TPS54302 (75 pF); gone again: TI's table 9-2 leaves it out for the LMR33630 with these capacitors. C209 is an empty place for one |
| C3 no real soft start | TPS22965 load switch for Q301, Q302, R305, R306 and C308; numbers above |
| C4 PD chip | CH224A (owner's choice, 2026-12-28): the CH224K has no stock. Pin 1 is VHV on VBUS: R101 = R102 = 0 ohm, C102 1 uF 50 V 0805, own limits file, waiver on the VBUS pin dropped. To fit a CH224K instead: R101 = 1k, R102 = 10k, 9 V only |
| C5 heat too low | From TI's curve at 9 V in, above. EFF-001 is 89 % at 9 V (was 91 % at 20 V). L201 is MWSA1004S-100MT |
| C6 no light, no test points | D403 on 3V3, D404 on PD_OK_N, nine test points |
| C7 CFG1 limit | 3.8 V on the CH224A |
| J101 1 mm too deep; overlapping references; vias in pads; 6-layer stack | New layout, above |
| Layout review 2026-12-28 | Solid ground pads, feedback path, sense point, ground vias, references, LOAD-001 tolerance, hand-fitted parts: above |
| U201 too hot (2026-12-28) | LMR33630ADDAR with a thermal pad for the TPS54302, converter laid out again; four output capacitors. Numbers in Heat |
| Order codes | C403 16 V part, R202, TH301, L201 and SW401 have real codes. SW401 is the B3U-1000P without the locating boss: same pads, no peg hole |
| Limits | LMR33630, TPS22965, AP2112 (VIN), INA180 and STM32G030 now quote the PDF with its page |
| 5 V tolerance | The stated +-2 % was narrower than the parts: +-3.5 % (4.86 to 5.17 V) is their worst case |

The first board (6 layers, 20 V, P-FET switch, 2026-12-10 to 26) and its fab files are in the git history.

## Open items before anyone builds this

1. **CH224A, read as text only** (WCH V2.1 through a web fetch; no drawings): not found are PG's sink current limit (here 1.0 to 1.6 mA, R104 plus D404),
   what it does when the charger does not list 9 V, whether DP and DM should be tied for PD only (they are, as on the CH224K), which supply figure
   applies (1.8 or 12 mA; 12 is budgeted), and the size of the exposed pad (KiCad's CH224K footprint is used). Look at the drawing before ordering.
2. **U201's temperature**: see Heat. Computed only. Measure it at 9 V in, 3 A out before trusting 3 A for long, above all in an enclosure. J101's position comes from public footprints, not the maker's drawing.
3. **D301 does not protect U302.** The SMAJ5.0A clamps from 6.4 V up, 9.2 V at full surge; U302's output pin stands 6 V. Do not hot-plug motors, relays or
   long cables on J301. The old P-FET stood 20 V.
4. **U302 in a hard short** and in a start into full load: see "Output switch". Unverified until tested.
5. L201's ratings are catalogue values; Sunlord's own sheet was not read. It is 10 uH where TI's table has 8 uH: the ripple is 0.55 A, inside TI's
   range, but the loop was not simulated. Check the load step at bring-up; C209 is there to correct it.
6. U302's symbol is made here from TI's pin table. The KiCad footprint's name and thermal pad (DSG0008A, 0.9 x 1.6 mm) agree with TI's drawing; its other
   pads were not measured against it.
7. No second schematic review of the changed circuit; a second reviewer went over the first layout, not over its corrections; no firmware, nothing tested on hardware.

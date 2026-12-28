# PD Tap: the second board through the flow

> **State 2026-12-28:** circuit and layout agree, the layout is new (4 layers, `layout/`), and the design gates pass. The kit's thermal model
> does not meet the 60 K budget for U201 (see Heat), and several facts about the CH224A could not be read. Nothing was tested on hardware.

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

## Circuit (72 parts with 9 test points, 39 nets, five blocks in `top.py`)

| Block | Parts |
|---|---|
| PD input | USB-C 16-pin receptacle, TVS2200 flat-clamp TVS, CH224A sink controller (R103 6.8k on CFG1 = 9 V) |
| Buck | TPS54302, 10 uH (MWSA1004S-100MT), 10 uF + 100 nF in, 2 x 22 uF out, 100k / 13.3k = 5.08 V, 75 pF feed-forward |
| Output | 10 mohm shunt + INA180A2 (1.5 V at 3 A), TPS22965 load switch with a 9 ms rise, screw terminal, dividers and NTC to the ADC |
| MCU | AP2112K-3.3, STM32G030F6P6, SWD header, I2C/UART header, button, two LEDs for firmware, two that need none (3V3, PD contract) |
| Test points | GND x 2, VBUS, 5V, 5V_OUT, 3V3, PD_OK_N, ISENSE, OUT_EN |

### Output switch: what it can start

TPS22965 (SLVSBJ0F), C308 = 4700 pF. Computed, not measured.

| Quantity | Value | From |
|---|---|---|
| Rise time, 10 to 90 % | 9.2 ms; 7.5 ms fastest | Equation 1: (0.38 x 4700 + 34) us/V x 5.08 V. Fastest: C308 at -10 %, and TI's measured table is 10 % quicker than the equation |
| Inrush into C304 (22 uF) alone | 0.01 A | Equation 2: C x 5.08 V / 9.2 ms |
| with 470 uF outside | 0.27 A (0.33 A fastest) | |
| with 1000 uF outside | 0.56 A (0.69 A fastest) | |
| Current the weakest buck gives | 3.38 A | Valley limit 3.1 A minimum + half the 0.55 A ripple at 9 V in (SLVSDG6C 5.5); 0.02 A goes to the 3.3 V rail |
| Largest load capacitance, no load current | 4900 uF | 3.36 A x 7.5 ms / 5.08 V, less C304 |
| Largest load capacitance, 3 A drawn during the rise | **500 uF** | 0.36 A x 7.5 ms / 5.08 V, less C304 |
| Loss at 3 A | 0.225 W, about 16 K at the chip | 25 mohm, the maximum to 105 C (7.5); 72.3 K/W (7.4) |

- It has **no current limit**: the buck's limit (4 to 6 A peak) and hiccup remain. In a hard short C204, C205 and C309 empty through it, over
  its 8 A pulse rating.
- Its body diode conducts from the output back to 5 V when it is off (requirement GEN-002 allows that). Do not feed J301.
- When off it discharges the output through 225 ohm.
- During a start into a 3 A constant-current load it loses up to 15 W for some milliseconds. TI gives no safe-operating-area curve: unverified.

### Heat at 9 V in, 3 A out

TI's efficiency curve (SLVSDG6C figure 7-2, read from the picture) gives 1.25 W at 12 V in and 1.57 W at 24 V in, TI's inductor included.

| Step | 12 V | 24 V | 9 V |
|---|---|---|---|
| FET conduction, 9 A2 x (D x 85 + (1 - D) x 40 mohm) | 0.53 W | 0.45 W | 0.59 W |
| The rest: 0.30 W + 0.034 W per volt of input | 0.72 W | 1.13 W | 0.61 W |
| Sum | 1.25 W | 1.57 W | **1.20 W** (92.6 %) |

Less 0.25 W assumed for TI's inductor, that is **0.95 W in U201**. Board: U201 0.95, L201 0.30, U302 0.225, R301 0.09, U401 0.036, U101 0.11 and
copper 0.075 (budget) = 1.79 W, 89.4 % (EFF-001 asks 89 %). Input at 3 A: 1.88 A at 9 V, 1.98 A at 8.55 V, so a 9 V 2 A charger has almost no margin.
TI gives 57.2 K/W for U201 on its EVM (79 C at the junction) and 118.9 K/W on the JEDEC board (138 C, too hot). The copper decides it.

**On this layout** (`tools/copper/thermal.py`, bare board, still air, 25 C, +-19 %; board mean 27 K; `layout/die.py` prints the table):

| U201's 0.95 W shared as | GND | SW | VIN | FB | EN (open) | BOOT |
|---|---|---|---|---|---|---|
| a sixth into each pin, also the open one (the tool did this until 2026-12-28; it now leaves open pins out and reads 74 K) | 45 K | 58 K | 44 K | 71 K | **94 K** | 64 K |
| a fifth into each connected pin | 46 K | 60 K | 46 K | **73 K** | 48 K | 65 K |
| a third each into GND, SW and VIN | 53 K | **73 K** | 53 K | 35 K | 39 K | 38 K |
| one die that joins all pins, leads without resistance | **52 K** | 52 K | 52 K | 52 K | 52 K | 52 K |

The budget is 60 K. **It is missed, 73 K, even without the 94 K at the open pin.** Only the last row, the best case, meets it. The real figure lies between them
and only a measurement settles it. With 52 K at the pins and TI's 35 K/W from junction to board the junction comes to 110 C at 25 C ambient (125 C allowed),
with 73 K to 131 C, too hot. U302 36 K, L201 40 K, R301 33 K.
The first version of this board had thin thermal-relief spokes from the F.Cu ground pour to U201's and the capacitors' ground pads. They are solid now. The table hardly moved
(its 0.5 mm cells are coarse against the spokes, and U201's ground pin had its own vias), so do not read it as proof that the change cooled the chip.

### Output voltage at 3 A (LOAD-001: 4.7 to 5.35 V at the terminal)

| | Typical | Lowest | Highest |
|---|---|---|---|
| Buck at the sense point, C204 / C205 (VFB 0.581 / 0.596 / 0.611 V, 1 % resistors) | 5.08 V | 4.86 V | 5.30 V |
| R301, 10 mohm 1 % | -30 mV | -30 mV | 0 (no load) |
| U302, 16 mohm typical, 25 mohm maximum | -48 mV | -75 mV | 0 |
| Copper from the sense point to J301, 2.6 mohm by the solver | -8 mV | -8 mV | 0 |
| **At J301** | **4.99 V** | **4.75 V** | **5.30 V** |

Not in the sum: the buck's own load regulation and ripple, and the cable behind the terminal. The prompt gives no tolerance; 4.7 to 5.35 V is assumed.

## Layout (`layout/`)

58 x 36 mm, 4 layers (JLC04161H-7628, 1 oz outside, 0.5 oz inside), all parts on top. `layout/rebuild.sh <run>` makes the board again from its text files.

- Power runs one way, left to right: J101, D101, C201 / C202 / U201, L201, C204 / C205, R301, U302, J301. C202 spans U201's VIN and GND pins, SW passes
  between its pads. GND of U201 has 21 vias of its own, VIN 12 into a patch on In2.
- R302 and R303 take the inner edges of R301's pads with their own tracks. TH301 sits on the ground copper that cools U201.
- J101 stands 1.01 mm further out than before (x = 103.19), J301's wire entry is flush with the edge (x = 153.4). Outline and holes did not change.
- The 5 V feedback is sensed between C204 and C205 (x = 136) and runs to R201 and C206 on B.Cu in one piece, with two vias at each end: one open via
  does not open the loop, which would lift 5 V towards VBUS.
- 133 vias; five in U101's thermal pad. C204 and C205 have three ground vias each. Ground pads of the power parts are solid in the pour
  (`SOLID` in `finish.py`); small parts and hand-soldered pins keep their relief.
- U201 and C204 have no printed reference: no spot at a readable size stands nearer to them than to another part. Test points carry the net name.

## What was run, and the result

| Stage | Result |
|---|---|
| Circuit as code, intent gate (`SYMBOL_DIRS=... ./build.sh`) | 72 parts, 39 nets, no findings; 3 waivers (C206 on the feedback node; D301 working voltage; D301 clamp against U302) |
| Drawn sheets | KiCad's netlist of the sheets equals the code netlist, 0 differences; `out/sheets/pdtap.pdf` |
| ERC | 5 errors, all "power pin not driven" (the drawer puts no power flags on the sheets) |
| Requirements (`--draft`) | pass; 19 assumed answers still unsigned |
| Sourcing | pass, 0 FAIL, 18 warnings (snapshot of 2026-12-26). J301, J401 and J402 have no code and are hand-fitted |
| Order code against part (`second_source.py`) | 56 codes, 0 mismatched |
| Simulation; schcheck | pass (tolerances, rise time, inrush); 0 findings |
| Bring-up plan (`bringup/plan.md`) | regenerated, gate pass; nothing measured |
| KiCad DRC, zones refilled | 0 errors, 0 unconnected |
| Layout grade (`layout.sh grade --hot`) | gate pass; hot loop 0.70 nH (limit 3.75); copper loss 0.052 W (budget 0.075); feedback noise 0.84 of 12 mV; 9 of 9 soft rules; no hard rules are declared |
| Thermal budget 60 K | **not met**: 94 K at the open pin, 73 K without it (see Heat) |
| `tools/review/usecheck.py` | pass, 0 fail, 1 warning (nets without a probe point) |
| Fab package (`tools/fab/make_fab.sh`) | board gate pass, gerber DFM pass with 14 warnings; `fab/` holds order notes, BOM and CPL without the hand-fitted parts and test points (`fab/hand_parts.py`). 13 rotations to check in the preview |

## Changes 2026-12-27 and 28 after review

| Finding | What was done |
|---|---|
| C1 20 V request | 9 V: R103 = 6.8k. VBUS 2 A; its 21 V ceiling stays, so the 12, 15 and 20 V options stay legal |
| C2 no feed-forward capacitor | C206, 75 pF C0G across R201 (TI table 7-2) |
| C3 no real soft start | TPS22965 load switch for Q301, Q302, R305, R306 and C308; numbers above |
| C4 PD chip | CH224A (owner's choice, 2026-12-28): the CH224K has no stock. Pin 1 is VHV on VBUS: R101 = R102 = 0 ohm, C102 1 uF 50 V 0805, own limits file, waiver on the VBUS pin dropped. To fit a CH224K instead: R101 = 1k, R102 = 10k, 9 V only |
| C5 heat too low | From TI's curve at 9 V in, above. EFF-001 is 89 % at 9 V (was 91 % at 20 V). L201 is MWSA1004S-100MT |
| C6 no light, no test points | D403 on 3V3, D404 on PD_OK_N, nine test points |
| C7 CFG1 limit | 3.8 V on the CH224A |
| J101 1 mm too deep; overlapping references; vias in pads; 6-layer stack | New layout, above |
| Layout review 2026-12-28 | Solid ground pads, feedback path, sense point, ground vias, references, LOAD-001 tolerance, hand-fitted parts: above |
| Order codes | C403 16 V part, R202, TH301, L201 and SW401 have real codes. SW401 is the B3U-1000P without the locating boss: same pads, no peg hole |
| Limits | TPS54302, TPS22965, AP2112 (VIN), INA180 and STM32G030 now quote the PDF with its page |
| 5 V tolerance | The stated +-2 % was narrower than the parts: +-4.5 % (4.86 to 5.30 V) is their worst case |

The first board (6 layers, 20 V, P-FET switch, 2026-12-10 to 26) and its fab files are in the git history.

## Open items before anyone builds this

1. **CH224A, read as text only** (WCH V2.1 through a web fetch; no drawings): not found are PG's sink current limit (here 1.0 to 1.6 mA, R104 plus D404),
   what it does when the charger does not list 9 V, whether DP and DM should be tied for PD only (they are, as on the CH224K), which supply figure
   applies (1.8 or 12 mA; 12 is budgeted), and the size of the exposed pad (KiCad's CH224K footprint is used). Look at the drawing before ordering.
2. **U201's temperature**: see Heat. Measure it at 9 V in, 3 A out before trusting 3 A for long. J101's position comes from public footprints, not the maker's drawing.
3. **D301 does not protect U302.** The SMAJ5.0A clamps from 6.4 V up, 9.2 V at full surge; U302's output pin stands 6 V. Do not hot-plug motors, relays or
   long cables on J301. The old P-FET stood 20 V.
4. **U302 in a hard short** and in a start into full load: see "Output switch". Unverified until tested.
5. L201's ratings are catalogue values; Sunlord's own sheet was not read. The 0.25 W for TI's inductor is assumed.
6. U302's symbol is made here from TI's pin table. The KiCad footprint's name and thermal pad (DSG0008A, 0.9 x 1.6 mm) agree with TI's drawing; its other
   pads were not measured against it.
7. No second schematic review of the changed circuit; a second reviewer went over the first layout, not over its corrections; no firmware, nothing tested on hardware.

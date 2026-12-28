# PD Tap: the second board through the flow

> **Do not build `layout/` or `fab/`.** They belong to the older circuit (20 V request, P-FET switch, small inductor). The circuit
> in `top.py` changed on 2026-12-27 and has no layout yet: that waits for the owner's decision on the PD chip (open item 1).

Made 2026-12-10, circuit changed 2026-12-27, to find out how much of the prompt-to-PCBA flow is tied to the Monolith board. Everything here was
produced in one cloud session with the repo's own tools. **Nothing has been ordered and nothing has been built.**
Where the flow broke or needed a Monolith-specific workaround: `docs/second-board/FINDINGS.md`.

## The prompt

> I want a small board I can plug a USB-C PD charger into and get a solid 5 V at 3 A on a screw terminal. A
> microcontroller should measure input voltage, output voltage, output current and temperature, be able to switch the
> output off, and talk over I2C or UART. Status LEDs and a button. JLCPCB assembly, parts on one side.

Answers assumed for the questions a requirements stage would ask (nobody was asked; change them in `top.py`):
PD request 9 V (resistor option for 12 / 15 / 20 V); output switched by the MCU and off at reset; no protection against
reverse feed; safe on a plain 5 V source (output stays off); 58 x 36 mm, four M2.5 holes, connectors on the edges.

**Charger:** 9 V at 2 A or more, sold as a 20 W charger. The first version asked for 20 V; leaving R103 out brings that back, and then
the charger must list 20 V, which is guaranteed only from 45 W.

## Circuit (72 parts with 9 test points, 39 nets, five blocks in `top.py`)

| Block | Parts |
|---|---|
| PD input | USB-C 16-pin receptacle, TVS2200 flat-clamp TVS, CH224K sink controller (R103 6.8k on CFG1 = 9 V) |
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

Less 0.25 W assumed for TI's inductor, that is **0.95 W in U201**. Board: U201 0.95, L201 0.30, U302 0.225, R301 0.09, U401 0.036, R101 0.032 and
copper 0.075 = 1.71 W, 89.8 % (EFF-001 asks 89 %). Input at 3 A: 1.88 A at 9 V, 1.98 A at 8.55 V, so a 9 V 2 A charger has almost no margin.
U201's junction: 110 C with the budget's 90 K/W; TI gives 57.2 K/W on its EVM (79 C) and 118.9 K/W on the JEDEC board (138 C, too hot). The
copper decides it.

## What was run on this circuit, and the result

| Stage | Result |
|---|---|
| Circuit as code, intent gate (`SYMBOL_DIRS=... ./build.sh`) | 72 parts, 39 nets, no findings; 4 waivers (CH224K VBUS pin; C206 on the feedback node; D301 working voltage; D301 clamp against U302) |
| Drawn sheets | KiCad's netlist of the sheets equals the code netlist, 0 differences; `out/sheets/pdtap.pdf` |
| ERC | 5 errors, all "power pin not driven" (the drawer puts no power flags on the sheets) |
| Requirements (`--draft`) | pass; 19 assumed answers still unsigned |
| Sourcing | FAIL on one line: CH224K, not in stock. J301, J401 and J402 have no code and are hand-fitted |
| Order code against part (`second_source.py`) | 56 codes, 0 mismatched, CH224K not in the snapshot |
| Simulation | pass (tolerances, rise time, inrush) |
| schcheck | 0 findings (its `designs.json` lacks this design's symbols folder: add it to `SYMBOL_DIRS`) |
| Bring-up plan (`bringup/plan.md`) | regenerated, gate pass; nothing measured |

## Changes 2026-12-27 after review

| Finding | What was done |
|---|---|
| C1 20 V request | 9 V: R103 = 6.8k, the same value on the CH224K and CH224A. VBUS 2 A; its 21 V ceiling stays, so the 12, 15 and 20 V options stay legal |
| C2 no feed-forward capacitor | C206, 75 pF C0G across R201 (TI table 7-2) |
| C3 no real soft start | TPS22965 load switch for Q301, Q302, R305, R306 and C308; numbers above |
| C4 PD chip | **Not changed: the owner decides.** U101, R101, R102 and C102 are as they were |
| C5 heat too low | From TI's curve at 9 V in, above. EFF-001 is 89 % at 9 V (was 91 % at 20 V). L201 is MWSA1004S-100MT |
| C6 no light, no test points | D403 on 3V3, D404 on PD_OK_N, nine test points |
| C7 CFG1 limit | 8 V, with CC1 and CC2 (V2.1 section 8.1.3) |
| Order codes | C403 16 V part, R202, TH301, L201 and SW401 have real codes. SW401 is the B3U-1000P without the locating boss: same pads, no peg hole |
| Limits | TPS54302, TPS22965, AP2112 (VIN), INA180 and STM32G030 now quote the PDF with its page |
| 5 V tolerance | The stated +-2 % was narrower than the parts: +-4.5 % (4.86 to 5.30 V) is their worst case |

## For the next layout

- L201's body is 11 x 10 mm (pads 13.6 mm across), against 7.3 x 6.6 mm: place it first.
- U201 needs GND and VIN copper with vias comparable to TI's EVM: the old layout reached 76 K rise in the review, against a 60 K budget.
- Place C309 and C308 at U302, C206 at U201.FB, away from SW. `labels.json` holds the texts.
- `tools/layout/boards/pdtap` (template, `place_rules.json`, `grade_pairs.json`) still names Q301 and has the old parts.
- J101 sits 1 mm too deep (`mech.json`, x = 104.2): the review asks for the maker's drawing first.

## The older board (`layout/`, `fab/`), for the record

Made 2026-12-10 to 12-26 from the first circuit; none of these results hold for the circuit above.

| Stage | Command | Result |
|---|---|---|
| First board | `tools/import/netlist_to_board.py` + `place/park.py` | 5 fixed parts and 4 holes placed, 55 parts parked; pin/pad check clean |
| Placement | `layout.sh moves`, `place` (pack `tools/layout/boards/pdtap`) | check 0 FAIL, 3 WARN; 0 DRC errors |
| Route, cleanup | `layout.sh route`, `clean` | 0 unconnected, 0 DRC errors |
| Grade | `layout.sh grade --hot --no-coup` | gate pass; hot loop 0.69 nH (limit 3.75), first capacitor 0.27 nH |
| Fab files | `tools/fab/make_fab.sh` | pre-fab gate pass; gerbers, BOM, CPL, order notes in `fab/` |

It uses a 6-layer, 2 oz stack copied from Monolith; this board would be a 4-layer board. Its silkscreen references overlap, power pads have vias
in them, and its CPL rotations are unchecked.

## Open items before anyone builds this

1. **PD chip.** CH224K has no stock; the CH224A needs R101 = R102 = 0 ohm, C102 at 50 V and its own limits file. Owner's decision. If the CH224K
   stays: the values of R101 and R102 are not confirmed against the drawing in the data sheet.
2. **CH224K pin limits** come from web copies. PG's sink current is unverified: here 1.0 to 1.6 mA (R104 plus D404). What the chip does when the charger
   does not list 9 V is not stated either.
3. **D301 does not protect U302.** The SMAJ5.0A clamps from 6.4 V up, 9.2 V at full surge; U302's output pin stands 6 V. Do not hot-plug motors, relays or
   long cables on J301. The old P-FET stood 20 V.
4. **U302 in a hard short** and in a start into full load: see "Output switch". Unverified until tested.
5. L201's ratings are catalogue values; Sunlord's own sheet was not read. The 0.25 W for TI's inductor is assumed.
6. U302's symbol is made here from TI's pin table. The KiCad footprint's name and thermal pad (DSG0008A, 0.9 x 1.6 mm) agree with TI's drawing; its other
   pads were not measured against it.
7. No second schematic review of the changed circuit, no firmware, nothing tested on hardware.

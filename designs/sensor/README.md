# Sensor: a mixed-signal precision board for the layout test set

Made 2026-12-16 as one of the small, varied boards the layout kit is measured on. The other boards (battery bank,
USB-PD tap, H-bridge) are power boards. On this one power is easy and the hard part is **quiet analog next to a
switcher and digital**: a 24-bit ADC that resolves 0.1 uV, 20 mm from a 26 V switch node and 3 mm from its own SPI
lines. This folder is the circuit as code and its checks. The layout pack is `tools/layout/boards/sensor`. It is a
clean start: only the connectors and holes are placed. A finished layout is in `layout/`, with the text inputs and
the commands that rebuild it (`layout/rebuild.sh`). **Nothing has been ordered or built.**

## The prompt (as assumed)

> A load-cell transmitter for an industrial 12-24 V supply: input protection, a small buck to 5 V, a low-noise LDO
> for a 3.3 V analog rail and a separate 3.3 V digital rail, a 24-bit delta-sigma ADC reading a 4-wire bridge
> ratiometrically with Kelvin sense of the excitation, input filter and protection at the sensor connector, a small
> STM32 on SPI, RS-485 with termination and TVS, SWD, a status LED. Screw terminals on the board edges. 4 layers,
> about 50 x 35 mm, all parts on top, JLCPCB assembly.

Nobody was asked the questions a requirements stage would ask, so these answers are assumed. To change one, edit
`top.py`:

- Supply 12-24 V nominal, **26.4 V maximum in steady state**. Protection in this order: 0.2 A resettable fuse, a
  series Schottky (SS16) against a reversed supply, an SMBJ28A clamp behind the diode (45.4 V at full pulse; that
  clamp level, 46 V, is the `max_v` of every supply-side net), a ferrite and 10 uF. A series diode and not a FET:
  the board draws 30 mA, so the diode costs 15 mW.
- Buck: **LMR16006X** (60 V, 0.6 A, SOT-23-6, external Schottky), 22 uH, 5.05 V. The X version switches at 0.7 MHz:
  at 26.4 V in its on-time is 270 ns, where the 2.1 MHz Y version (on the H-bridge board until 2026-12-26) would sit at its
  minimum on-time. Load is about 80 mA, so the buck is far inside its rating; it is there because a linear
  regulator from 24 V would burn 1.7 W.
- Rails: **AVDD** 3.3 V from an LP5907 (6.5 uVrms) behind a ferrite and 10 uF, feeding only the ADC's analog side
  and the bridge. **3V3** from an AP2112K, feeding the MCU, the ADC's digital side and the RS-485 transceiver. The
  two rails meet nowhere but at the 5 V bus.
- ADC: **ADS1220** (TSSOP-16), internal oscillator, gain 128, 20 SPS. Bridge on AIN0 / AIN1, reference on
  REFP0 / REFN0. AIN2 / AIN3 are not used.
- **Ratiometric, Kelvin-sensed excitation.** The bridge is excited from AVDD through 10 ohm in each leg (R401,
  R402: they limit the current into a shorted cable). The reference pair is taken through R404 / R405 **from the
  connector pins** J401.3 / J401.2, behind those resistors, so their drop (6 % of the excitation) and the drop
  along the excitation tracks are outside the measurement. The reference and the signal pass the same filter
  (1 k, 10 nF to ground on each line, 100 nF C0G across the pair), so supply noise reaches both alike.
- Sensor connector: 5-pin screw terminal, pins in the order the ADC's pins leave its package (1 shield, 2 EXC-,
  3 EXC+, 4 SIG-, 5 SIG+), so no pair has to cross another on the board. Protection: two BAV199 (D402 on SIG+, D403 on SIG-, low-leakage
  diode pairs) clamp the signal lines to AVDD and ground, a 5 V TVS clamps EXC+, the 1 k filter resistors limit
  the current into the ADC. The shield goes to ground through 1 nF and 1 M.
- One ground plane, no split. The partition is by placement: supply and buck at the left end, front end at the
  right end at its connector, digital in between.
- MCU: **STM32G030F6P6** (TSSOP-20), internal oscillator. SPI1 to the ADC with 47 ohm at the ADC end of SCLK, DIN
  and DOUT; DRDY on PA0. USART2 with hardware driver-enable to the transceiver.
- RS-485: SP3485 (3.3 V, half duplex), 10 ohm in each bus line, SM712 clamp at the connector, 120 ohm termination
  behind solder jumper JP601. Not isolated. No bias resistors (the bus master is assumed to bias the line).
- Board: 54 x 36 mm, four M2.5 holes, 4 layers (F.Cu, In1.Cu GND, In2.Cu power and signals, B.Cu), JLC04161H-7628,
  1 oz outer and 0.5 oz inner copper. Supply and RS-485 terminals on the left edge, load-cell terminal on the right
  edge, SWD header on the bottom edge. The size was raised from 50 x 35: the three screw terminals and four holes
  take a third of that area.

## Circuit (85 parts, 43 nets, six blocks and the test pads in `top.py`)

| Block | Parts |
|---|---|
| Power input (1xx) | PT 1,5 2-pin terminal, 0.2 A polyfuse (1812), SS16 series diode, SMBJ28A, 100 nF, 0805 ferrite, 10 uF 50 V |
| Buck 5V (2xx) | LMR16006XDDCR, SS16, 22 uH FNR4030S, 56k / 10k divider (5.05 V), 2.2 uF + 100 nF in, 22 uF + 100 nF out, 100 nF boot; green power LED D202 with 4.7 k on 5V0 |
| Rails (3xx) | 0805 ferrite + 10 uF, LP5907MFX-3.3 with 1 uF in and out (AVDD); AP2112K-3.3 with 1 uF in and out (3V3) |
| Analog front end (4xx) | ADS1220IPWR with 100 nF + 1 uF on AVDD and 100 nF on DVDD; PT 1,5 5-pin terminal; R401 / R402 10 ohm 1206 0.75 W (0.27 W each into a shorted cable) with 100 nF each; PESD5V0S1BA on EXC+; 2 x BAV199 on SIG+ / SIG-; shield 1 nF 2 kV + 1 M; reference and signal filters (4 x 1 k, 2 x 100 nF C0G 1206, 4 x 10 nF C0G); 3 x 47 ohm SPI series resistors; CS pull-up |
| MCU (5xx) | STM32G030F6P6 with 4.7 uF + 100 nF and NRST capacitor; SWD header; green LED |
| RS-485 (6xx) | SP3485EN, 100 nF, DE pull-down, RX pull-up, 2 x 10 ohm 0805, SM712, 120 ohm + JP601, PT 1,5 3-pin terminal |
| Test pads | 1 mm, bare: TP1 VIN, TP2 5V0, TP3 5V0A, TP4 AVDD, TP5 3V3, TP6 / TP7 / TP8 GND, TP9 DE, TP10 TX, TP11 RX, TP12 DRDY, TP13 CS. None on SW, FB, REFP / REFN or the signal lines: a pad there would load or couple into the net |

Layout facts declared in the code (and written to `out/constraints.json`):

- **Currents** (`current_a`): VIN_RAW, VIN_F, VIN_P, VIN at 0.1 A; SW at 0.6 A (the part's limit); 5V0 0.15 A;
  3V3 0.1 A; AVDD and 5V0_A 0.02 A. Nothing on this board needs a wide pour.
- **Switching nets**: SW (26.4 V swing, 5 ns edges, the buck's switch node) and the six SPI nets (SPI_SCLK,
  SPI_MOSI, SPI_MISO and, behind the 47 ohm resistors, ADC_SCLK, ADC_DIN, ADC_DOUT: 3.3 V, 5 ns). The SPI nets are
  declared so the coupling solve takes them as a source: they run to within 3 mm of the ADC's inputs.
- **Hot loop** `HL_BUCK`: C202 / C201 to U201.VIN, through the internal switch and D201, back to GND.
- **Sensitive nets** (`kind: sensitive`): EXC_P, EXC_N, SIG_P, SIG_N, REFP, REFN, AIN_P, AIN_N.
- **Kelvin pair** `EXC`: REFP / REFN sense the bridge at J401 pins 3 and 2. The kernel's `kelvin()` wants a
  resistor; here the "resistor" is the bridge itself, off the board, so the entry names the connector J401.
- **Heat**: U302 0.12 W, U201 0.08 W, D101 0.05 W, D201 0.03 W, U301 0.02 W.
- **Budgets** (`budgets.json`): what the layout must reach. Copper loss 4 mW and 20 K rise (both easy); hot loop
  5 nH; pickup per sensitive net, from 0.1 uV on AIN_P / AIN_N (one rms noise of the ADC at 20 SPS, gain 128) to
  30 mV on the buck's feedback node, each with its arithmetic; and 32 rules: decoupling at the ADC's supply,
  reference and input pins, the Kelvin taps at the connector pins, pair routing of the input, reference and bus
  pairs, lengths, nothing foreign under the input filters on any layer, the switch node 6 mm from every analog net.

## What a layout has to get right (in the order it matters)

1. **Floorplan by noise, not by current.** Supply and buck at the left end, the ADC at the sensor connector on the
   right, MCU and RS-485 between. The return current of the buck and of the RS-485 driver must not flow under the
   front end: on one unbroken plane that is decided by where the parts and the plane vias are.
2. **The ADC's last few millimetres.** C407 and C404 (the 100 nF C0G across the input and the reference pair) at
   the pins, the 10 nF capacitors beside them, AIN_P / AIN_N and REFP / REFN as close pairs. Copper between the
   filter and the pins is not filtered.
3. **Kelvin taps.** R404 takes EXC_P at J401 pin 3 and R405 takes EXC_N at pin 2, each as its own track from the
   pin, not as a branch of the excitation track.
4. **Nothing under the input filters** on In2.Cu or B.Cu but the front end's own nets, AVDD and ground. The SPI
   lines reach the ADC from its digital end and stop at the 47 ohm resistors.
5. **AVDD**: FB301, C301 and U301 together, the LDO's output running to the ADC and R401 without passing the buck
   or the MCU.
6. **The buck's hot loop and switch node**: C202 at U201's VIN pin, D201 and L201 at the SW pin, the switch node a
   few square millimetres. It is the only place on the board where the power rules apply.
7. Symmetry of the input pairs in temperature as well: no heat source (U302, U201, D101) beside one resistor of a
   pair and not the other.

## What was run

| Stage | Command | Result |
|---|---|---|
| Circuit as code | `./build.sh` (kernel of `spikes/01-blocks-as-code`) | 85 parts, 43 nets |
| Intent gate | in `build.sh` (`limits/`, `limitsmap.json`) | no findings; 2 waivers in writing (the gate does not know DGND and AVSS as ground pin names) |
| Drawn sheets | in `build.sh` | KiCad's netlist of the sheets equals the code netlist, 0 differences; `out/sheets/sensor.pdf`. KiCad prints "schematic has annotation errors"; not followed up |
| ERC | in `build.sh` | 4 errors, all "power pin not driven": the drawer puts no power flags on the sheets (the same as on the other boards) |
| Start board | `./make_start_board.sh` (`tools/import/netlist_to_board.py` + `place/park.py` + `place/apply.py`) | 4 connectors and 4 holes placed, 81 parts parked, thermal relief at the through-hole pins (`board_extras.py`); pin/pad check clean |
| Layout | `layout/rebuild.sh`, then `layout.sh grade --hot` | 54 x 36 mm; 0 unconnected, 0 DRC errors; 5 of 5 hard and 26 of 27 soft rules (the one that fails: the RS-485 clamp D601 sits on a 2.55 mm stub, limit 2 mm); hot loop 1.88 nH by the solver (budget 5), copper loss 0.001 W, copper rise 14.2 K (budget 20), FB pickup 5.3 mV (budget 30). Solver figures, nothing measured |
| Fab files | `tools/fab/make_fab.sh` | board gate and gerber DFM pass; nothing sent to a fab. The output is not kept here |
| Sourcing, requirements, simulation, bring-up gates | `tools/sourcing/gate.py`, `req.py gate --draft`, `sim.py gate`, `bringup.py gate` | pass, with warnings (J401: 88 in stock; 21 assumed answers not signed; courtyards 58 % of 60 % allowed) |

No symbol had to be made: every part has a symbol in KiCad's library (the LMR16006X uses the LMR16006YQ symbol, the
SMBJ28A and PESD5V0S1BA the two-way TVS symbol, the SM712 the generic dual TVS).

To rebuild: `SYMBOL_DIRS=<KiCad symbols folder> ./build.sh`, then `./make_start_board.sh` if the netlist or
`mech.json` changed. The KiCad libraries are copied out of the `kicad/kicad:10.0` image
(`/usr/share/kicad/symbols`), as the PD Tap README says.

## Open items before anyone builds this

Read in a datasheet: the ADS1220 pin table and, in the review, its noise table and mains filter; the LMR16006
ratings; the BAV199 pin-out. **Numbers in `limits/` that nobody read in a datasheet are marked UNVERIFIED there.**

1. **ADS1220 figures:** the noise at 20 SPS and gain 128 (0.09 uVrms, SBAS501D p. 16) was confirmed in the review. Still from
   memory: modulator frequency (256 kHz), absolute maximum ratings, reference input current.
2. **Buck frequency against the modulator.** The LMR16006X runs at 595 to 805 kHz; three times the modulator
   frequency is 768 kHz. A switcher sitting on a modulator multiple is not removed by the digital filter. The
   analog filters give about 60 dB there and the layout budgets assume the worst, but a buck with a set or
   synchronised frequency (or a spread away from 768 kHz) would be the better circuit. The X version's frequency
   itself is from memory.
3. **Light-load behaviour of the buck:** at 30 to 80 mA the LMR16006 skips pulses, which puts ripple at lower
   frequencies where the LP5907's rejection is good but the ferrite does nothing. Measure AVDD noise on the first
   board; a load resistor or a different buck is the fix.
4. **Signal clamps:** the BAV199DW of the first version is end-of-life and its pin-out was never confirmed. Two BAV199 (SOT-23)
   replace it: pin 1 anode to GND, pin 2 cathode to AVDD, pin 3 the line, as in the NXP / Nexperia sheet. The bring-up plan
   still has a diode test for each before the ADC is powered.
5. **ESD path:** a strike on SIG+ / SIG- goes through the BAV199 into AVDD (10 uF and the LDO) and is finally
   clamped only by the 5 V TVS on EXC+ through R401. Check the AVDD rise against the ADC's 7 V rating, or add a
   clamp on AVDD.
6. **Unused ADC inputs** (closed): AIN2 / AIN3 are left open (`NC`), as the ADS1220 datasheet asks (SBAS501, section 9.1.5:
   leave unused inputs floating).
7. **Common-mode range** of the PGA at gain 128 with the bridge at mid-supply of 3.12 V (inputs near 1.65 V) was
   not checked against the datasheet's formula.
8. **Input clamp and surge:** SMBJ28A clamps at 45.4 V; the 50 V capacitors on VIN (C101, C102, C201, C202) have
   10 % margin and lose capacitance at 24 V bias (2.2 uF + 10 uF nominal). The LMR16006's recommended maximum is
   60 V (the 40 V written here before was wrong) and its absolute maximum 65 V. The clamp voltage is from memory.
9. **RS-485:** not isolated (a ground potential difference between nodes flows through this board's ground and
   past the front end); no fail-safe bias; SP3485 bus pin rating taken as the conservative -8 / +12.5 V.
10. **STM32G030 pin functions** (SPI1 on PA5 / PA6 / PA7 AF0, USART2 TX / RX / DE on PA2 / PA3 / PA1 AF1) are from
    memory. PA14 is SWCLK and BOOT0 on this part: leave it to the debugger.
11. **Part numbers:** every fitted part has an LCSC number from the offline parts snapshot (JP601 and the test pads are bare copper).
    J401 (C3818418) had only 88 in stock. The hold and trip currents of the 1812L020/60GR fuse are from the catalogue line,
    not from its sheet. FB101 and FB301 are now 500 mA, 600 ohm beads. Check live stock and price before an order.
12. The wire-entry side of the PT 1,5 terminal footprints is assumed to be +y local (as the MKDS footprints were
    assumed on the other boards); check it against the drawing.
13. The review of 2026-12-27 read the schematic, the layout and the bring-up plan (`bringup/plan.md`). No firmware exists.
14. **Assembly service is not chosen.** The board has no fiducials and C203 is 0.78 mm from the top edge. That suits economic
    assembly of single boards. Standard assembly needs rails with fiducials, on the bottom or short edges or on routed tabs away
    from C203.

## Changes 2026-12-27 after review

Findings: `docs/design-reviews/2026-12-27/FINDINGS.md`.

| Finding | What was done |
|---|---|
| C1, L1 labels | Top: supply polarity and voltage at J101; pin lists for J601, J401 and J501 beside them; 120R, PWR, STAT and every test pad. Underside: the function beside each pin of all four connectors, the supply maximum, and "RS-485 (NOT 24V)". The top has no room beside J401's screws |
| L2 references | A reference is printed only where its own part is the nearest; the rest are hidden (`tools/fab/refcheck.py`). 17 are visible. `rebuild.sh` makes an assembly drawing with the references (not JP601, which has none on that layer) |
| C2 mains rejection | Bring-up plan: ADC register 02h = 50h, read-back 0E 04 50 00. The firmware must do the same |
| C3, L3 test points | 13 pads, 3 of them ground, and a power LED on 5V0 |
| C4 C501 | CL10A475KO8NNNC, C19666, 4.7u 16V |
| L4 hand soldering | Thermal relief (0.4 mm gap, 0.5 mm spokes) at all 15 through-hole pins |
| L5 standoffs | No copper within 3.0 mm of a hole centre on F.Cu and B.Cu (design rule "Standoff"). In1.Cu stays whole |
| L6 vias at small pads | 72 of 76 vias have the hole at least 0.10 mm from the pad edge (`layout/viagap.py`). The other 4 are inside the large pads of D102 and D201 on purpose |
| L7 fiducials, V-cut | Not done: only needed for standard assembly (item 14) |
| Order codes | All filled in (item 11). The BAV199DW was replaced (item 4) |

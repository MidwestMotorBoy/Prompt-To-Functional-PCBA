# USB Dev: a test-set board whose hard part is digital

Made 2026-12-16 for the layout test set: small, varied boards that an agent lays out from a clean start with only
the kit and the skills, to measure whether kit changes help on boards unlike the battery bank the kit grew up on.
This folder is the circuit as code, its checks and, since the review of 2026-12-27, a finished layout (`layout/`). The layout
pack is `tools/layout/boards/usbdev`. **Nothing has been ordered or built; no figure here was measured on hardware.**

What makes this board different from the others: there is **no switching converter, so there are zero hot loops**
and no current above 0.35 A. The layout work is a USB differential pair from a USB-C receptacle through an ESD array
to a 0.4 mm pitch QFN, a crystal, a QSPI flash that must sit tight to the MCU, and fifteen decoupling capacitors
round that QFN. What the layout has to achieve is written down in `budgets.json`.

## The prompt (as assumed)

> A USB microcontroller board: RP2040 (QFN-56) with a 12 MHz crystal and external QSPI flash, USB-C receptacle with
> CC resistors and an ESD array, 27 ohm series resistors on the data pair, a 3.3 V LDO from VBUS (no switching
> converter), BOOTSEL and RESET buttons, an SWD header, two rows of I/O pin headers, an I2C sensor or Qwiic
> connector with pull-ups, a status LED. 45 to 70 parts, about 45 x 25 to 55 x 30 mm, 4 layers (F.Cu, In1 GND
> plane, In2 mixed, B.Cu), all parts on top, JLCPCB-buildable footprints.

Nobody was asked the questions a requirements stage would ask, so these answers are assumed. To change one, edit
`top.py`:

- The circuit follows the minimal design of **"Hardware design with RP2040"** (Raspberry Pi, RP-008279-DS-2,
  chapter 2; read through a web fetch this session): W25Q128JVS flash with a 1 kohm BOOTSEL resistor, ABM8-272-T3
  crystal (12 MHz, 10 pF) with two 15 pF capacitors and a 1 kohm series resistor, 27 ohm USB resistors at the chip,
  1 uF on VREG_VIN and VREG_VOUT, 100 nF per supply pin. Differences, each on purpose:
  - **One 100 nF per supply pin, including USB_VDD and IOVDD pad 49** (the guide shares one capacitor between pads
    48 and 49 "because of routing space"). On a 4-layer board the plane and an inner 3V3 pour make room; whether the
    layout can keep both within reach is part of the test.
  - **ADC supply filter** (200 ohm, 2.2 uF, 100 nF on ADC_AVDD), as on the Pico. It gives the board one analog net.
  - **QSPI_SS pull-up fitted** (10k; the guide leaves it unfitted).
  - **LDO: AP7361C-33E in SOT-223** (1 A, 0.36 V dropout at 1 A), not the guide's NCP1117. An 1117 drops 1.1 V or
    more, which does not fit behind a Schottky from 5 V. A SOT-23-5 part (AP2112K) would run about 100 K hot at the
    declared load: (5.25 - 0.4 - 3.3) V x 0.30 A = 0.47 W. The SOT-223's tab is GND, so the heat goes into the
    ground plane through vias: that is the board's one thermal job.
  - **4 layers, 1.6 mm** (the guide's board is 2 layers, 1 mm, with 0.8 mm USB tracks). The pair is 0.25 mm tracks
    with a 0.15 mm gap over the In1 plane 0.21 mm below (arithmetic in `budgets.json`).
- USB: device only, full speed (the RP2040 has no high-speed PHY). Rd 5.1k on each CC pin: a 5 V sink with no PD.
  USBLC6-2SC6 ESD array at the connector, wired flow-through. SBU pins open. Shield tied straight to GND.
- Power: VBUS -> TPS2553 current-limited switch (U103) -> B5819W Schottky -> 5V rail -> LDO -> 3V3. U103 limits at 475 to
  565 mA from -40 to 125 C with 49.9k (SLVS841G p.7), so it carries the declared 0.35 A warm or cold. The Schottky stops 5 V
  fed into the header from reaching the cable. Operating point: 0.30 A on 3V3 (MCU about 50 mA, flash 25 mA, 0.2 A allowed on
  the header pins), 0.05 A on 5V, so 0.35 A from the cable. **The header's 5V pin has no fuse, clamp or reverse protection:
  feed it 4.5 to 5.25 V only, and never together with USB.**
- I/O: header row A (J301, bottom edge): GND, GP0-GP11, 3V3, GND. Header row B (J302, top edge): 5V, GND, 3V3, RUN, ADC3-ADC0
  (GP29-GP26), GP21-GP16, GND. The rows are **17.78 mm** apart: on a breadboard two holes per pin stay free on each side. The
  headers are loose parts, fitted from below. The order follows the MCU's pin sides, so the fan-out need not cross.
  GP13, GP14, GP15 and GP24 are not connected.
- I2C1 on GP22 (SDA) / GP23 (SCL): Qwiic connector (JST SH 4-pin, 3V3) and an SHT40 on the same bus, 2.2k pull-ups.
  Software must name these pins: they are not the SDK's default I2C pins.
- LEDs: WS2812B-2020-V6 on GP12, supplied from the 5V rail; blue LED on GP25, the Pico's LED pin, so a stock blink works;
  green power LED on 3V3.
- SWD: 3-pin header (SWCLK, GND, SWDIO). Buttons: BOOTSEL (pulls QSPI_SS low through 1k), RESET (RUN to GND, 10k
  pull-up).
- Board: **67 x 20.4 mm** (the prompt says up to 55 x 30: the narrower rows made it longer), four 2.2 mm holes for M2, 4 layers
  (JLC04161H-7628: F.Cu 1 oz, In1.Cu GND plane, In2.Cu power and signals, B.Cu 1 oz). USB-C on the left edge, Qwiic on the
  right edge, header rows along the top and bottom, SWD and the buttons on the right. Passives are 0402 round the MCU.

## Circuit (67 parts, 56 nets, three blocks in `top.py`)

| Block | Parts |
|---|---|
| USB Power (1xx) | USB-C 16-pin receptacle (HRO TYPE-C-31-M-12), 2 x 5.1k Rd, USBLC6-2SC6, 2 x 100 nF and a damping branch (1 ohm + 4.7 uF) on VBUS, TPS2553DBV with 49.9k, B5819W, AP7361C-33E with 10 uF in and out, green LED + 1k |
| MCU (2xx) | RP2040 (QFN-56, 0.4 mm pitch) with 6 x 100 nF IOVDD, 100 nF USB_VDD, 2 x 100 nF DVDD, 1 uF VREG_VIN, 1 uF VREG_VOUT, 10 uF bulk, ADC filter 200R / 2.2 uF / 100 nF; 2 x 27R USB; 12 MHz crystal (3225) + 2 x 15 pF + 1k; W25Q128JVSIQ (SOIC-8 208 mil) + 100 nF + 10k pull-up + 1k BOOTSEL |
| IO (3xx) | 2 x 15-pin headers, 3-pin SWD header, 2 x PTS810 buttons, 10k RUN pull-up, Qwiic connector, 2 x 2.2k, SHT40 + 100 nF, WS2812B-2020 + 100 nF, blue LED + 1k |
| Test points | VBUS, VBUS_F (printed VF), 5V, 3V3, 1V1, AVDD, SDA, SCL, 2 x GND |

Layout facts declared in the code (and written to `out/constraints.json`):

- **Currents** (`current_a`, all `kind: power`): VBUS, VBUS_F and 5V 0.35 A; 3V3 0.30 A; DVDD (1.1 V core) 0.05 A.
- **Hot loops: none.** `hot_loops` is empty and the pack's `HOT_LOOPS` is empty.
- **Switching net**: QSPI_SCLK only (3.3 V swing, 2 ns edges, no current). It is the one fast repetitive edge on
  the board and the coupling grade's only aggressor.
- **Sensitive nets** (`kind: sensitive`): XIN, XOUT, XOUT_X (crystal), ADC_AVDD, GP26-GP29 (ADC inputs). The pack's
  `QUIET_NETS` adds SDA and SCL.
- **Serves**: every decoupling capacitor names the pad it serves (`C201` serves `U201.1`, and so on), so the
  placement check and the budgets can hold each one to its own pin.
- **Heat**: U102 0.47 W, D101 0.14 W.
- **Budgets and layout rules** (`budgets.json`, spec `testset/BUDGETS-SPEC.md`): copper loss 0.02 W, copper rise
  40 K, noise limits for the ADC and crystal nets, and 32 soft and 7 hard rules. Hard: the USB pair works at full speed (skew 5 mm,
  60 mm, 4 vias per net), ESD array within 6 mm of the connector, crystal within 5 mm of XIN, flash within 8 mm of
  the QSPI clock pin, the 1.1 V regulator's two 1 uF capacitors within 3 mm, the LDO's output capacitor within
  4 mm. Soft: the pair as a real 90 ohm pair (0.25 / 0.15 mm, skew 1 mm, 35 mm, 2 vias per net), every 100 nF
  within 2.5 mm of its pin, QSPI nets under 15 mm, nothing crossing under the crystal on F.Cu or cutting In1.
  Pins in that file are written REF.PAD (pad number).

## What was run

| Stage | Command | Result |
|---|---|---|
| Circuit as code | `./build.sh` (kernel of `spikes/01-blocks-as-code`) | 67 parts, 56 nets |
| Intent gate | in `build.sh` (`limits/`, `limitsmap.json`) | no findings; 3 waivers printed on every run (the SHT40's SDA / SCL meet no pin of that name because the RP2040 symbol names GPIOs; the ESD array's 5.25 V leakage point against 5.5 V VBUS) |
| Sourcing, limits match parts | `tools/sourcing/gate.py`, `tools/datasheet/second_source.py bom` | pass, 0 FAIL, 14 warnings; 0 codes mismatched (catalogue snapshot of 2026-12-27) |
| Simulation | `tools/sim/sim.py gate` | pass (tolerance spread; the crystal load leaves its window if the stray capacitance is 2 or 5 pF: warning) |
| Rule check | `tools/schcheck/bench.py` | 0 findings |
| Bring-up plan | `tools/bringup/bringup.py plan`, `gate` | pass: 109 checks, first power at 4.9 V, 50 mA |
| Drawn sheets | in `build.sh` | KiCad's netlist of the 3 sheets equals the code netlist, 0 differences; `out/sheets/usbdev.pdf` |
| ERC | in `build.sh` | 0 errors. The drawer places no power flags, so `symbols/usbdev.kicad_sym` holds three stock KiCad symbols with the supply-feeding pin typed power_out (USB-C VBUS and GND, the Schottky's cathode, the ADC filter resistor's output). `symbols/make_symbols.py` writes it from the stock library |
| Start board | `./make_start_board.sh` | connectors, buttons and holes placed; header pads get thermal relief here |
| Layout | `layout/rebuild.sh` | 0 unconnected, 0 DRC errors, 7 of 7 hard and 31 of 32 soft rules. The one that fails: 74 % of the USB pair's length is within 15 % of 90 ohm (80 % asked); full speed tolerates it. Copper loss 0.005 W; modelled rise of the hottest copper 37.5 K |
| Use check, fab gates | `tools/review/usecheck.py`, `tools/fab/make_fab.sh` | no FAIL; board pass, gerber DFM pass, sourcing pass. Warnings: BOOTSEL has no test point, no fiducials, USB shell legs joined solidly to ground |

To rebuild: `SYMBOL_DIRS=<KiCad symbols folder> ./build.sh`, then `./make_start_board.sh`, then
`layout/rebuild.sh <run name>` (it also makes an assembly drawing, because most references do not fit on the silkscreen). The KiCad libraries are
copied out of the `kicad/kicad:10.0` image (`docker create` and `docker cp /usr/share/kicad/symbols`).

## Open items before anyone builds this

The limits of the RP2040, AP7361C, TPS2553, USBLC6-2 and W25Q128JV are quoted from their datasheets with page numbers. The SHT40's are from
memory and the WS2812B-2020-V6's from a web reading of the review: both are marked UNVERIFIED in `limits/`.

1. **USB impedance is a formula result, not a fab figure.** 0.25 mm / 0.15 mm on JLC04161H-7628 gives 91.8 ohm by
   the IPC-2141 microstrip formula. JLCPCB's own calculator was not reachable; its stack-up numbers (0.2104 mm
   prepreg, er 4.4) are the ones PD Tap's template used and were not re-checked. Full-speed USB tolerates this; a
   later high-speed part on the same layout would need the real number.
2. **LDO heat:** 0.47 W in a SOT-223 at 0.30 A. The datasheet gives 110 K/W on the minimum pad (p.6): 112 C junction at 60 C
   ambient, of 125 C. The board's pour and vias should do better; measure it in bring-up. The SHT40 is at the far end of the
   board, but it still reads some of the board's heat.
3. **Crystal:** ABM8-272-T3, the one the RP2040's oscillator circuit was tuned for (C20625731, 2633 in stock in the snapshot).
4. **WS2812B-2020-V6:** absolute maximum supply 5.3 V, input-high level 0.55 x VDD, so 3.3 V data has margin (web reading, UNVERIFIED).
   With VBUS at 5.5 V the 5V rail stays below 5.3 V only if D101 drops 0.2 V or more at light load (UNVERIFIED).
5. **ESD array working voltage:** leakage given at 5.25 V (p.2) against VBUS up to 5.5 V; waived in the code with the reason.
   Shield tied directly to GND: some designs want 1 Mohm in parallel with 4.7 nF instead.
6. **VBUS capacitance and hot plug:** 200 nF directly on VBUS (C101, C104) plus 4.7 uF behind 1 ohm (C105, R105): 4.9 uF, under USB's 10 uF.
   Without that branch a cable of 0.4 to 1 uH rings VBUS to 8.8 to 10.5 V, over U103's 7 V absolute maximum; with it to 6.2 V at most, even
   with C105 at half its value (`hotplug.py`, a model, not a measurement). R105 takes about 64 uJ and 4.6 A peak per plug-in; its maker's pulse
   rating was not read (UNVERIFIED). The 10 uF on 5V is behind U103 and the Schottky.
7. **Unconfirmed package data:** the SHT40 and button footprints were not checked against the makers' drawings. The USB-C
   receptacle now has its board-edge line on the edge (origin 3.19 mm inside), the figure the review took from the maker's drawing.
8. **Part numbers:** every fitted part has an LCSC code that the sourcing gate matched by package and value. Stock is a snapshot.
   The headers (C7501269, 2 x 15 pins; C49257, 3 pins) are bought loose and soldered by hand.
9. **Header pinout is this board's own** (not a Pico pinout). The pin names are printed: a bare number is a GPIO number.
10. **No reset supervisor, no VBUS sense, no battery input.** RUN has only the 10k pull-up and the button.
11. No firmware.

## Changes 2026-12-27 after review

Findings: `docs/design-reviews/2026-12-27/FINDINGS.md`.

| Finding | What was done |
|---|---|
| C1, L4 row spacing | 17.78 mm instead of 25.4; board 67 x 20.4 mm, laid out again; headers loose, fitted from below. The old pin order is kept |
| C2, L3 labels | A name at every header pin, both buttons, SWD, Qwiic, the LEDs and the test pads; board name on the underside (`labels.json`) |
| L1 USB-C | Origin 3.19 mm from the edge (was 4.20): the footprint's edge line is on the board edge |
| L2, C3 fuse | Polyfuse replaced by TPS2553DBVR (C55266), 475 to 565 mA over temperature, at the VBUS pads and away from the LDO |
| C4 blink | Blue LED on GP25; I2C moved to GP22 / GP23 |
| C6 limits | AP7361C 110 K/W, WS2812B 5.3 V and 0.55 x VDD, RP2040 and others with pages; first power at 4.9 V; 5V pin 4.5 to 5.25 V |
| L5 thermal relief | On all ground pins of the three headers. Not on the USB-C shell legs (machine soldered) |
| L6 test points | 10 pads, 1.1 V with a ground pad beside it |
| L7, C5 ground pins | One more GND at the end of each row (15 pins). None between signals: that would change the pin order |
| Hole spacing | At least 0.45 mm to every hole of 0.5 mm or more (was 0.365) |
| Vias in pads | Moved out of every small pad (`layout/viagap.py`); one is left, in U102's 7.6 mm2 tab on purpose |

Second review, 2026-12-28:

| Finding | What was done |
|---|---|
| Hot-plug overshoot at U103 | R105 (1 ohm 0805) + C105 (4.7 uF 25 V 0805) from VBUS to GND by the lower VBUS pads; board 1 mm longer for them |
| BOOT and SWD texts | BOOT stands at SW301, SWD at J303 |
| Bring-up S5.VLOAD.VBUS_F | Left out: the bench supply is at 4.9 V, and S4E.V.VBUS_F (4.7 to 5.0 V) measures the same thing |
| Copper under M2 hardware | No copper within 2.4 mm of a hole centre on F.Cu and B.Cu (design rule "Standoff"); In1.Cu stays whole |
| 3V3 via at U102 pad 3 | Hole now at least 0.15 mm from the pad |

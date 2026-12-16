# USB Dev: a test-set board whose hard part is digital

Made 2026-12-16 for the layout test set: small, varied boards that an agent lays out from a clean start with only
the kit and the skills, to measure whether kit changes help on boards unlike the battery bank the kit grew up on.
This folder is the circuit as code and its checks. The layout pack is `tools/layout/boards/usbdev`. It is a clean
start: only the connectors, the two buttons and the holes are placed. **Nothing has been ordered or built.**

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
- Power: VBUS -> 0.5 A polyfuse -> B5819W Schottky -> 5V rail -> LDO -> 3V3. The Schottky stops 5 V fed into the
  header from reaching the cable. Operating point: 0.30 A on 3V3 (MCU about 50 mA, flash 25 mA, 0.2 A allowed on
  the header pins), 0.05 A on 5V, so 0.35 A from the cable.
- I/O: header row A (bottom edge): GND, GP0-GP11, 3V3. Header row B (top edge): 5V, GND, 3V3, RUN, ADC3-ADC0
  (GP29-GP26), GP21-GP16. The rows are 25.4 mm apart (breadboard pitch). The order of the pins follows the MCU's
  pin sides when its USB / QSPI side faces the connector, so the fan-out need not cross. GP14, GP15, GP22, GP23
  are not connected.
- I2C0 on GP24 (SDA) / GP25 (SCL): Qwiic connector (JST SH 4-pin, 3V3) and an SHT40 on the same bus, 2.2k pull-ups.
- LEDs: WS2812B-2020 on GP12, supplied from the 5V rail (about 4.6 V after the Schottky, so a 3.3 V data level is
  above 0.7 x VDD); blue LED on GP13; green power LED on 3V3.
- SWD: 3-pin header (SWCLK, GND, SWDIO). Buttons: BOOTSEL (pulls QSPI_SS low through 1k), RESET (RUN to GND, 10k
  pull-up).
- Board: 55 x 30 mm, four M2 holes, 4 layers (JLC04161H-7628: F.Cu 1 oz, In1.Cu GND plane, In2.Cu power and
  signals, B.Cu 1 oz). USB-C on the left edge, header rows along the top and bottom edges, SWD and Qwiic on the right
  edge, the buttons at the top and bottom edges on the right. Passives are 0402 round the MCU (0603 / 0805 for the
  larger capacitors and the LEDs).

## Circuit (53 parts, 54 nets, three blocks in `top.py`)

| Block | Parts |
|---|---|
| USB Power (1xx) | USB-C 16-pin receptacle (HRO TYPE-C-31-M-12), 2 x 5.1k Rd, USBLC6-2SC6, 100 nF on VBUS, 0805 polyfuse, B5819W, AP7361C-33E with 10 uF in and out, green LED + 1k |
| MCU (2xx) | RP2040 (QFN-56, 0.4 mm pitch) with 6 x 100 nF IOVDD, 100 nF USB_VDD, 2 x 100 nF DVDD, 1 uF VREG_VIN, 1 uF VREG_VOUT, 10 uF bulk, ADC filter 200R / 2.2 uF / 100 nF; 2 x 27R USB; 12 MHz crystal (3225) + 2 x 15 pF + 1k; W25Q128JVSIQ (SOIC-8 208 mil) + 100 nF + 10k pull-up + 1k BOOTSEL |
| IO (3xx) | 2 x 14-pin headers, 3-pin SWD header, 2 x PTS810 buttons, 10k RUN pull-up, Qwiic connector, 2 x 2.2k, SHT40 + 100 nF, WS2812B-2020 + 100 nF, blue LED + 1k |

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
  40 K, noise limits for the ADC and crystal nets, and 31 rules. Hard: the USB pair works at full speed (skew 5 mm,
  60 mm, 4 vias per net), ESD array within 6 mm of the connector, crystal within 5 mm of XIN, flash within 8 mm of
  the QSPI clock pin, the 1.1 V regulator's two 1 uF capacitors within 3 mm, the LDO's output capacitor within
  4 mm. Soft: the pair as a real 90 ohm pair (0.25 / 0.15 mm, skew 1 mm, 35 mm, 2 vias per net), every 100 nF
  within 2.5 mm of its pin, QSPI nets under 15 mm, nothing crossing under the crystal on F.Cu or cutting In1.
  Pins in that file are written REF.PAD (pad number).

## What was run

| Stage | Command | Result |
|---|---|---|
| Circuit as code | `./build.sh` (kernel of `spikes/01-blocks-as-code`) | 53 parts, 54 nets |
| Intent gate | in `build.sh` (`limits/`, `limitsmap.json`) | no findings; 3 waivers printed on every run (the SHT40's SDA / SCL meet no pin of that name because the RP2040 symbol names GPIOs; the ESD array's 5 V working voltage against 5.5 V VBUS). A mutation test (3V3 at 5 V, DVDD at 1.8 V, 5V at 12 V, C211 100 nF, C215 33 pF) gave 13 findings |
| Drawn sheets | in `build.sh` | KiCad's netlist of the 3 sheets equals the code netlist, 0 differences; `out/sheets/usbdev.pdf` |
| ERC | in `build.sh` | 0 errors. The drawer places no power flags, so `symbols/usbdev.kicad_sym` holds three stock KiCad symbols with the supply-feeding pin typed power_out (USB-C VBUS and GND, the Schottky's cathode, the ADC filter resistor's output). `symbols/make_symbols.py` writes it from the stock library |
| Start board | `./make_start_board.sh` (`tools/import/netlist_to_board.py`, `place/park.py`, `place/apply.py`) | 7 fixed parts and 4 holes placed, 46 parts parked; pin/pad check clean |
| Kit smoke run | outside the repository (it would leak a placement) | gate pass; see `/mnt/project-files/testset/usbdev/FINDINGS.md` |

To rebuild: `SYMBOL_DIRS=<KiCad symbols folder> ./build.sh`, then `./make_start_board.sh`. The KiCad libraries are
copied out of the `kicad/kicad:10.0` image (`docker create` and `docker cp /usr/share/kicad/symbols`).

## Open items before anyone builds this

No datasheet PDF could be read in this session except the RP2040 hardware design guide (through a web fetch, so
its quotes in `limits/` are paraphrases). Every other limit is marked UNVERIFIED in its file.

1. **USB impedance is a formula result, not a fab figure.** 0.25 mm / 0.15 mm on JLC04161H-7628 gives 91.8 ohm by
   the IPC-2141 microstrip formula. JLCPCB's own calculator was not reachable; its stack-up numbers (0.2104 mm
   prepreg, er 4.4) are the ones PD Tap's template used and were not re-checked. Full-speed USB tolerates this; a
   later high-speed part on the same layout would need the real number.
2. **Crystal:** the ABM8-272-T3 is the crystal the RP2040's oscillator circuit was tuned for. It has no LCSC number
   here: it is a consigned or global-sourced part. A different 12 MHz crystal needs its own load capacitors and
   series resistor (design guide 2.3).
3. **LDO heat:** 0.47 W in a SOT-223 at 0.30 A. The 60 K/W figure in `limits/AP7361C.json` is from memory. At the
   part's full 1 A the dissipation would be 1.5 W: the 0.5 A polyfuse and the declared 0.30 A are what keep it
   reasonable. The SHT40 will read the board's own heat unless the layout keeps it away from U102 and U201; there is
   no rule kind for "far from" in the budgets spec, so this is a review item only.
4. **WS2812B on 4.6 V with 3.3 V data:** inside the part's input-high level by 0.1 V on paper (0.7 x VDD, from
   memory). If VBUS is high and the Schottky drop small it is marginal; a level shifter or a 3.3 V-tolerant LED
   (SK6812 class) is the robust choice.
5. **ESD array working voltage:** 5 V (from memory) against VBUS up to 5.5 V; waived in the code with the reason.
   Shield tied directly to GND: some designs want 1 Mohm in parallel with 4.7 nF instead.
6. **VBUS capacitance:** 100 nF directly on VBUS, 10 uF behind the fuse and the Schottky. USB allows 10 uF at most
   on VBUS at plug-in; the 10 uF on 3V3 sits behind the LDO. Inrush was not calculated.
7. **Unconfirmed pin and package data:**
   - GP24 / GP25 as I2C0 SDA / SCL, and the ADC on GP26-GP29, are from memory of the RP2040 function table.
   - The QFN-56 footprint's exposed pad is KiCad's 3.2 x 3.2 mm one (the symbol's default).
   - The PTS810 button footprint against the chosen order code, and the SHT40 footprint (no centre pad), were not
     checked against drawings.
   - The USB-C receptacle sits at the same offset from the edge as PD Tap's; the overhang was not checked against
     the maker's drawing.
8. **Part numbers:**
   - Seven BOM lines have no LCSC number: Y201 (crystal), F101 (polyfuse: value and part not chosen beyond "0805,
     0.5 A hold, 6 V"), J301, J302, J303 (headers), SW301, SW302 (buttons).
   - LCSC numbers confirmed by web search: C500795 (AP7361C-33E-13, this session), C165948 (TYPE-C-31-M-12, by the
     PD Tap work). All others are from memory. Stock was not checked for any part.
9. **Header pinout is this board's own** (not a Pico pinout), chosen so the fan-out does not cross. GP14, GP15,
   GP22 and GP23 are unused.
10. **No reset supervisor, no VBUS sense, no battery input.** RUN has only the 10k pull-up and the button.
11. No independent schematic review, no bring-up plan, no firmware.

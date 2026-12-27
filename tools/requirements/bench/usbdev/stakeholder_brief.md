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



## More of what you (the owner) want, one line per point

- The board shall be a USB-powered RP2040 development board with its I/O on two rows of pin headers.
- The board shall not provide USB PD, high-speed USB, a battery input, a reset supervisor, VBUS sensing or firmware.
- The board shall hold 45 to 70 parts.
- The board shall run from USB VBUS at 4.4 V to 5.5 V through its USB-C receptacle.
- The USB port shall supply 0.5 A.
- If ESD reaches the USB-C receptacle, then an array with a working voltage of 5.5 V or more shall clamp VBUS and the data pair at the connector.
- The 3.3 V header pins shall supply up to 0.2 A to external loads.
- The 5V rail shall supply 0.05 A to the WS2812B and the header pins.
- The board shall make a 3.3 V rail of at least 0.30 A from VBUS with a linear regulator.
- The board shall pass 66 % or more of the VBUS power to its rails at 5.25 V and 0.35 A.
- The board shall run in still air at an ambient of up to 60 C, without an enclosure.
- If 5 V is fed into the header's 5V pin, then the Schottky shall stop it reaching the USB cable.
- If the board draws more than 0.5 A, then the polyfuse shall limit the current from the cable.
- The board shall be 55 x 30 mm or smaller, 4 layers, 1.6 mm, 1 oz outer and 0.5 oz inner copper, with all parts on the top side.
- The board shall have four M2 mounting holes, one in each corner, 2.5 mm from the edges.
- The USB-C receptacle shall sit on the left edge and the SWD header and Qwiic connector on the right edge.
- The two header rows shall run along the top and bottom edges, 25.4 mm apart, so the board plugs into a breadboard.
- The BOOTSEL button shall sit at the top edge and the RESET button at the bottom edge, on the right.
- The board shall be a full-speed USB device on a USB-C receptacle with 27 ohm series resistors on the data pair.
- The board shall offer I2C on a 3.3 V Qwiic connector with 2.2k pull-ups, shared with an on-board SHT40.
- The header rows shall carry GP0-GP13 and GP16-GP21, ADC0-ADC3, RUN, 5V, 3V3 and GND in the order the README gives.
- The board shall have a BOOTSEL button, a RESET button, a status LED on a GPIO and a power LED.
- The board shall load firmware over USB through the RP2040 boot ROM and debug through a 3-pin SWD header.
- The bring-up shall check USB enumeration, the crystal start-up, the LDO temperature at 0.30 A and the SHT40 offset from board heat.
- The board shall meet USB 2.0 full speed and the USB Type-C rules for a 5 V sink (Rd 5.1k on each CC pin).
- The board shall be assembled by JLCPCB, 5 boards, at 30 USD or less per board.
- Board outline 55 x 30 mm is what you accept in the end.
- Quantity 5 boards, up to 30 USD per board.
- Ambient up to 60 C, still air, no enclosure.

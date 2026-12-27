## The prompt (as assumed)

> A controller for a 12-24 V brushed DC motor, 10 A continuous, with a discrete H-bridge: a gate-driver IC with a
> current-sense amplifier, four N-channel MOSFETs in 5x6 mm packages, a low-side shunt, bulk electrolytic and
> ceramic bus capacitors, reverse-polarity protection and a TVS on the input, a small 3.3 V buck from the motor
> supply, an STM32G0 MCU, CAN with a termination option, a quadrature encoder input, SWD, a power LED and a fault
> LED. Screw terminals on the board edges. 4 layers, about 60 x 45 mm, all parts on top, JLCPCB assembly.

Nobody was asked the questions a requirements stage would ask, so these answers are assumed. To change one, edit
`top.py`:

- Supply 12-24 V nominal, **25 V maximum in steady state** (no 24 V lead-acid charging at 28.8 V). Surges are
  clamped by an SMBJ24CA at 38.9 V. That clamp level is the `max_v` of every supply-side net.
- Gate driver: **DRV8701E** (PH/EN interface: PWM on EN, direction on PH). It drives the high-side gates from a
  **charge pump** (VCP, CPH/CPL), not from bootstrap capacitors. The prompt named the DRV8701 and also said
  "bootstrap supplies". The two do not fit together, so the named part was kept. Its charge pump allows 100 % duty.
- Current limit: the driver's own chopping, set by the MCU's DAC on VREF. The trip current is VREF / (20 x 3 mohm),
  so a 20 A limit needs VREF = 1.2 V. VREF is pulled low at reset, which means no drive current until firmware sets it.
- Bridge FETs: CSD18540Q5B (60 V, 2.2 mohm, SON 5x6). Gate current set to 100 mA source / 300 mA sink (R201 = 1M).
  4.7 ohm gate resistors.
- Reverse-polarity protection: an SQJ409EP P-FET (-40 V) with a 15 V gate-clamp zener.
- 3.3 V rail: LMR16006Y buck (60 V, 2.1 MHz, needs an external Schottky), 10 uH.
- MCU: **STM32G0B1KBT6** (LQFP-32). It is the smallest STM32G0 with FDCAN. The CAN transceiver is an SN65HVD230
  (3.3 V). There are two JST-XH connectors for a daisy chain, a 120 ohm termination behind solder jumper JP401,
  and a PESD1CAN clamp.
- Encoder: a 5-pin header (3V3, GND, A, B, I) with 10k pull-ups and a 1k / 1 nF filter on each channel. The encoder
  runs from 3.3 V.
- Board: 62 x 46 mm, four M3 holes, 4 layers (F.Cu, In1.Cu GND, In2.Cu power and signals, B.Cu), 2 oz outer and
  1 oz inner copper. Supply terminal on the left edge, motor terminal on the right edge, CAN and SWD on the bottom
  edge, encoder on the right edge.



## More of what you (the owner) want, one line per point

- The board shall drive one 12-24 V brushed DC motor in both directions from a discrete H-bridge under control of an on-board STM32G0.
- The board shall not provide an enclosure, a heatsink, CAN isolation or firmware.
- The board shall run from 12 V to 25 V DC in steady state on the supply terminal (24 V nominal).
- The supply shall be able to deliver 12 A continuous.
- If the input sees a surge, then a bidirectional clamp shall hold it at 39 V or less.
- If the supply is connected reversed at up to 25 V, then the board shall block it with a P-FET and not be damaged.
- The board shall deliver 10 A continuous to the motor terminal in either direction at up to 100 % duty.
- The board shall limit the motor current to 20 A by the driver's chopping, set by the MCU's DAC on VREF.
- The board shall make a 3.3 V rail from the motor supply with a buck converter.
- The 3.3 V rail shall supply at least 0.15 A.
- The board shall pass power from supply to motor at 98.5 % efficiency or better at 24 V and 10 A.
- The board shall run in still air at an ambient of up to 25 C, without an enclosure or heatsink.
- If the MCU is unpowered, unprogrammed or its pins float, then the bridge shall deliver no motor current.
- If the motor terminal is shorted, then the board shall turn the bridge off before a FET exceeds its rating.
- If the motor regenerates into the supply, then the bus voltage shall stay at or below the 39 V clamp.
- The board shall be 62 x 46 mm or smaller, 4 layers, 2 oz outer and 1 oz inner copper, with all parts on the top side.
- The board shall have four M3 mounting holes, one in each corner, 3.5 mm from the edges.
- The supply terminal shall sit on the left edge and the motor terminal on the right edge.
- The two CAN connectors and the SWD header shall sit on the bottom edge and the encoder header on the right edge.
- The board shall offer CAN on two JST-XH connectors for a daisy chain, with a 120 ohm termination behind a solder jumper and a PESD1CAN clamp.
- The board shall take a 3.3 V quadrature encoder (A, B, I) on a 5-pin header with 10k pull-ups and a 1k / 1 nF filter per channel.
- The MCU shall set direction and PWM of the bridge, set its current limit, and measure the motor current and the supply voltage.
- The board shall show supply presence on a green LED and a fault on a red LED driven by the MCU.
- The board shall have a 5-pin SWD header.
- The bring-up shall measure the FET and terminal temperatures at 10 A, the chopping current and the MOT_A / MOT_B ringing.
- The board shall be assembled by JLCPCB, 5 boards, at 50 USD or less per board.
- Board outline 62 x 46 mm is what you accept in the end.
- Quantity 5 boards, up to 50 USD per board.
- Ambient up to 25 C, still air, no enclosure.

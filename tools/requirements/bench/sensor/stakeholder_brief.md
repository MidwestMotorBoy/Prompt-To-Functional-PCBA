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
  at 26.4 V in its on-time is 270 ns, where the 2.1 MHz Y version (used on the H-bridge board) would sit at its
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
  3 EXC+, 4 SIG-, 5 SIG+), so no pair has to cross another on the board. Protection: a BAV199DW (two low-leakage
  diode pairs) clamps the signal lines to AVDD and ground, a 5 V TVS clamps EXC+, the 1 k filter resistors limit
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



## More of what you (the owner) want, one line per point

- The board shall read a 4-wire load-cell bridge with a 24-bit ADC and report the result over RS-485, powered from an industrial 12-24 V supply.
- The board shall not provide galvanic isolation, RS-485 fail-safe bias, an enclosure or firmware.
- The board shall run from 12 V to 26.4 V DC in steady state on the supply terminal (24 V nominal).
- The supply shall be able to deliver 0.1 A continuous.
- If the input sees a surge, then a clamp behind the series diode shall hold it at 46 V or less.
- If the supply is connected reversed at up to 26.4 V, then the series Schottky shall block it with no damage to the board.
- The board shall excite a 350 ohm bridge from the 3.3 V analog rail through 10 ohm in each leg.
- The board shall drive a terminated RS-485 bus (54 ohm) at 3.3 V half duplex.
- The board shall make a 5 V bus of at least 80 mA from the input with a buck converter.
- The board shall make a 3.3 V analog rail (AVDD) with 6.5 uVrms noise or less, feeding only the ADC's analog side and the bridge.
- The board shall make a separate 3.3 V digital rail (3V3) of at least 70 mA for the MCU, the ADC's digital side and the transceiver.
- The board shall deliver its 3.3 V rail loads at 45 % efficiency or better from 24 V.
- The board shall read the bridge with a 24-bit delta-sigma ADC, ratiometric to the excitation, with Kelvin sense of the excitation at the connector.
- The bridge input shall have an input-referred noise of 0.1 uVrms or less at 20 SPS and gain 128.
- The board shall take a full-scale bridge signal of 6.2 mV (2 mV/V at 3.12 V of excitation).
- The board shall run in still air at an ambient of up to 25 C, without an enclosure.
- The board copper shall stay at or below 45 C, 20 K over ambient.
- If the sensor cable is shorted, then the 10 ohm excitation resistors shall limit the current from AVDD.
- If an ESD strike reaches the sensor connector, then the clamps shall keep AVDD under the ADC's 7 V rating.
- If the MCU is unpowered or unprogrammed, then the RS-485 driver shall stay off the bus.
- The board shall be 54 x 36 mm or smaller, 4 layers, 1 oz outer and 0.5 oz inner copper, with all parts on the top side.
- The board shall have four M2.5 mounting holes, one in each corner, 3 mm from the edges.
- The supply and RS-485 terminals shall sit on the left edge and the load-cell terminal on the right edge.
- The board shall offer half-duplex RS-485 with 10 ohm series resistors, an SM712 clamp and a 120 ohm termination behind a solder jumper.
- The load-cell connector shall be a 5-pin screw terminal ordered shield, EXC-, EXC+, SIG-, SIG+.
- The MCU shall read the ADC over SPI with DRDY on an interrupt pin and drive the RS-485 transceiver with hardware driver-enable.
- The board shall have one status LED driven by the MCU.
- The board shall have a 5-pin SWD header.
- The bring-up shall measure AVDD noise, the ADC noise with a shorted input and with a bridge, and the buck frequency.
- The board shall be assembled by JLCPCB, 5 boards, at 35 USD or less per board.
- Board outline 54 x 36 mm is what you accept in the end.
- Quantity 5 boards, up to 35 USD per board.
- Ambient up to 25 C, still air, no enclosure.

## The prompt (as assumed)

> A small high-voltage boost supply: 12 V in, about 170 V at 25 mA out (nixie tubes or similar), a boost controller
> with an external FET, ultrafast diode, HV ceramics, current-sense resistor, feedback divider, a small MCU that
> enables the supply and switches HV outputs, screw terminals. 4 layers, about 50 x 30 mm, all parts on top, JLCPCB
> assembly.

Nobody was asked the questions a requirements stage would ask, so these answers are assumed. To change one, edit
`top.py`:

- Input 12 V nominal, **9-16 V** in steady state. Surges are clamped by an SMBJ16A at 26 V (after the fuse).
- Output **171 V, 25 mA** (4.3 W). 171.0 V is what the 3 x 360k / 10.2k divider gives with the 1.6 V reference.
- Controller **LT3757** (MSOP-10 with exposed pad), **100 kHz** (RT 140k), low-side N-FET drive from its 7.2 V
  INTVCC, peak current mode with a 100 mV sense threshold.
- **Discontinuous conduction** by choice: L = 33 uH. The duty cycle stays moderate (see below), the diode turns off
  at zero current (no reverse-recovery spike on a 171 V node), and the loop has no right-half-plane zero to fight.
- Two switched outputs, open collector (MJD340, 300 V NPN), each returns a load fed from HV. The count was reduced
  to two so that the board stays small.
- MCU **STM32G030F6P6** (TSSOP-20) on a 3.3 V HT7533 LDO: enable, two outputs, output-voltage measurement through
  its own 3 x 1M / 43k divider, I2C header, SWD header, status LED.
- Board **66 x 40 mm**, four M2.5 holes, 4 layers (F.Cu, In1.Cu GND plane, In2.Cu mixed, B.Cu), 1 oz. Supply
  terminal on the left edge, load terminal (GND, OUT1, OUT2, HV) on the right edge, SWD and I2C headers on the
  bottom edge. The prompt's 50 x 30 mm does not hold these parts with their spacings: the courtyards alone are
  1664 mm2 (58 x 34 mm was tried first and was 84 % full before any 1.25 mm gap).



## More of what you (the owner) want, one line per point

- The board shall supply about 170 V DC to nixie tubes or similar loads, switched by an on-board MCU.
- The board shall not provide an enclosure, isolation barrier, safety certification or firmware.
- The board shall run from 9 V to 16 V DC in steady state on the supply terminal (12 V nominal).
- The supply shall be able to deliver 1.0 A continuous.
- If the input sees a surge, then a clamp after the fuse shall hold it at 26 V or less.
- If the supply is connected reversed, then the board shall blow the input fuse through the TVS and not be damaged otherwise.
- The board shall deliver 171 V at up to 25 mA continuous on the HV terminal.
- The board shall switch two loads fed from HV with open-collector outputs rated 300 V.
- The board shall make a 3.3 V rail of at least 20 mA for the MCU from the input.
- The board shall convert at 76 % efficiency or better at 9 V in and full load.
- The board shall run in still air at an ambient of up to 40 C, without an enclosure.
- If the MCU is unpowered, unprogrammed or its pins float, then the converter and both outputs shall stay off.
- If the feedback path fails open or short, then a second path shall hold the output at 225 V or less.
- If an output is shorted to HV with its transistor on, then the board shall limit the current.
- The board shall use IPC-2221B B2 functional spacing (1.25 mm at 171-250 V) and claim no safety isolation.
- When the input is removed, the output shall fall below 50 V within 2 s.
- The board shall be 66 x 40 mm or smaller, 4 layers, 1 oz copper, with all parts on the top side.
- The board shall have four M2.5 mounting holes, one in each corner, 3 mm from the edges.
- The supply terminal shall sit on the left edge and the HV load terminal on the right edge, with SWD and I2C headers on the bottom edge.
- The board shall offer an I2C control header (3.3 V, no pull-ups, no protection).
- The MCU shall enable the converter, switch both outputs and measure the HV output through a divider.
- The board shall have a 5-pin SWD header.
- The bring-up shall measure the HV output, the input current and HV_SW ringing.
- The board shall meet IPC-2221B table 6-1 spacing and no other standard.
- The board shall be assembled by JLCPCB, 5 boards, at 40 USD or less per board.
- Board outline 66 x 40 mm is what you accept in the end.
- Quantity 5 boards, up to 40 USD per board.
- Ambient up to 40 C, still air, no enclosure.

## The prompt

> I want a small board I can plug a USB-C PD charger into and get a solid 5 V at 3 A on a screw terminal. A
> microcontroller should measure input voltage, output voltage, output current and temperature, be able to switch the
> output off, and talk over I2C or UART. Status LEDs and a button. JLCPCB assembly, parts on one side.

Answers assumed for the questions a requirements stage would ask (nobody was asked; change them in `top.py`):
PD request 20 V (resistor option for 9 / 12 / 15 V); output switched by the MCU and off at reset; no reverse feed;
runs unpowered-safe from a plain 5 V source (output stays off); 58 x 36 mm, four M2.5 holes, connectors on the edges.



## More of what you (the owner) want, one line per point

- The board shall take power from a USB-C PD charger and deliver 5 V on a screw terminal, switched and monitored by an on-board MCU.
- The board shall not block current fed back into its output terminal, provide an enclosure or include firmware.
- The board shall request a 20 V PD contract and run the output from 19 V to 21 V on VBUS.
- The charger shall offer 20 V at 1.5 A or more.
- If VBUS sees a surge, then a clamp shall hold it at 30 V or less, the buck's input rating.
- When the board is fed from a plain 5 V source without PD, the output switch shall stay off without damage to the board.
- The board shall deliver 5 V at up to 3 A continuous on the output screw terminal.
- The output shall carry 3 A continuous.
- The board shall make a 3.3 V rail of at least 20 mA for the MCU from the 5 V bus.
- The board shall convert at 91 % efficiency or better from 20 V to 5 V at 3 A.
- The board shall run in still air at an ambient of up to 25 C, without an enclosure.
- If the MCU is unpowered, in reset or unprogrammed, then the output switch shall stay off.
- If the output is shorted, then the buck's current limit shall hold the current at 6 A or less until the MCU turns the switch off.
- The board shall be 58 x 36 mm or smaller, 4 layers, with all parts on the top side.
- The board shall have four M2.5 mounting holes, one in each corner, 3.5 mm from the edges.
- The USB-C receptacle shall sit on the left edge and the output screw terminal on the right edge.
- The SWD and I2C/UART headers shall sit on the bottom edge and the button on the top edge.
- The board shall offer I2C and UART on one 3.3 V header.
- The USB-C receptacle shall act as a PD sink only, with no USB data.
- The MCU shall measure input voltage, output voltage, output current and board temperature, and switch the output.
- The board shall have two status LEDs and one button read by the MCU.
- The board shall have a 5-pin SWD header.
- The bring-up shall measure the PD contract voltage, the output at 3 A, the buck and inductor temperatures and the switch node ringing.
- The board shall be a USB Type-C PD sink to the USB PD 3.0 rules for a fixed 20 V contract and meet no other standard.
- The board shall be assembled by JLCPCB, 5 boards, at 30 USD or less per board.
- Board outline 58 x 36 mm is what you accept in the end.
- Quantity 5 boards, up to 30 USD per board.
- Ambient up to 25 C, still air, no enclosure.

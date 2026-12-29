# Block recipes

What the first seven boards (pdtap, usbdev, usbhub, kvm, hbridge, hvboost, sensor) paid to learn, per kind of block.
Each section: rules first, then the case that taught it.

Source of each number: **[ds]** maker's datasheet, **[web]** a maker's or reference page read through the web, **[calc]** computed
here or in a design review, **[rev]** review finding confirmed by a second reviewer, **[chk]** not confirmed: look it
up before you rely on it. Before use, put every number into your own `limits/*.json` with its page.

## USB-C sink (5 V and PD)

- **Two separate 5.1 kΩ Rd resistors, CC1 and CC2, never one shared.** Join both D+ pins and both D- pins at the
  connector. ESD array directly behind it, flow-through. Leave SBU open.
- **Ask for the lowest PD voltage whose guaranteed power covers the load.** A charger must offer 9 V from 15 W, 15 V
  from 27 W, and 20 V only from 45 W [web]. pdtap needs 17 W and asked for 20 V, so many chargers that could feed it are
  not required to offer it. 9 V at 1.9 A would do [rev].
- CH224K voltage by the CFG1 resistor: 6.8k = 9 V, 24k = 12 V, 56k = 15 V, open = 20 V [web]. CFG1 absolute maximum is
  8 V [web], not the 13.5 V in pdtap's limits file.
- CH224A is **not** a drop-in: series resistors R101 and R102 become 0 Ω, 20 V needs 120k (open is not specified),
  6.8k is still 9 V, CFG1 maximum 3.8 V, VBUS capacitor 50 V [web, rev].
- **Pick the TVS by its clamp voltage against the absolute maximum behind it.** SMAJ20A clamps at 32.4 V over a 30 V
  converter [ds]. TVS2200 (22 V working, 27.7 V clamp [ds]) fits; the capacitors on that net then need over 27.7 V: 35 or 50 V.
- **A gate-source capacitor on a P-FET load switch delays it but does not slow it.** Modelled on pdtap: a 220 µF
  load pulls the 5 V rail to 2.3 V [calc, rev]. A gate-drain capacitor simply added there turns the FET on at power-up.
  Use a load switch or eFuse with controlled slew, and print the largest allowed load capacitance.
- **Count all capacitance the cable sees at plug-in**, including what sits behind an LDO: usbhub adds up to about 72 µF
  [calc]. The USB inrush limit (10 µF at 5 V) is [chk]: read it in the USB 2.0 specification.
- A resistor feeding a chip from VBUS must take its watts at the highest contract: 1 kΩ at 20 V burned 0.28 W, so 1206 [calc].
- Connector mouth: put the footprint's PCB-edge line on the outline. TYPE-C-31-M-12 sat 0.55 mm inside on two boards;
  whether plugs still seat is not proven [rev].

## USB 2.0 hub and downstream ports

- **Follow the maker's schematic checklist line by line.** USB2514B [web]: 10 nF at each analog 3.3 V pin behind a
  bead; CRFILT and PLLFILT each their own 10 nF + 1 µF, never joined together; RBIAS 12.0k 1 %; VBUS_DET 10k.
- **Reset supervisor: its lowest trip must be above the chip's lowest supply.** TPS3839L30 trips at 2.564 to 2.669 V,
  the hub needs 3.0 V. The G33 type trips at 3.003 to 3.126 V [web], which leaves about 0.09 V to a low 3.3 V rail [rev].
- **Budget with maxima.** The hub alone takes 145 mA typical, 155 mA maximum with four high-speed ports [web]; a port
  switch "limits near 0.5 A" was really 0.7 / 1.0 / 1.3 A (TPS2054B min/typ/max [web]). A bus-powered hub can't
  survive a shorted port on the switch limit alone.
- **The converter's minimum limit must exceed the other loads plus one faulted port at its maximum limit.** TPS2561 with
  51k: 963 / 1098 / 1227 mA. kvm: 4.33 A needed against 4.35 A minimum from the LMR33640: no margin [calc, rev].
- **Add up the voltage at the socket**: regulator minimum, copper, switch. kvm's 5.016 V set point gives 4.74 V
  worst case against 4.75 V; a 24.3k lower resistor (5.115 V nominal, 5.275 V highest) fixes it [calc, rev].
- Use a bulk capacitor per port (kvm: 150 µF).
- **USB-A: check male or female, and pitch.** 1001-011-01101 is a plug [rev, blocks]. GCT USB1046 is a
  female candidate, code C6307429 [chk]. 15 mm pitch is too tight for it: courtyards overlap by 0.5 mm; use 17 mm [rev].
- USB 3 hub TUSB8041 [ds/web]: USB_R1 9.53k 1 %; VBUS divider to a maximum of 1.155 V at the pin; 1 MΩ
  across the crystal; reset held 3 ms after the **last** rail is valid. 10k with 1 µF gives only about 2.5 ms, so 4.7 µF [calc].
- Drive the hub's "computer present" pin from the real upstream VBUS. If it is tied to a local rail, say so as a choice.

## USB 3 and HDMI switches

- 100 nF coupling capacitors on **transmit pairs only**, near the connector or chip that sends; the far side has its own.
- SuperSpeed pairs may be swapped P for N at the TUSB8041 [ds]; USB 2.0 pairs may not, and don't swap HDMI unless both chips' sheets allow it. Choose switch channels and port numbers so
  that pairs **do not cross** before drawing, and write the assignment in the README: it is worth more than any routing effort.
- Low-capacitance ESD on fast pairs (TPD4E02B04 on kvm), a separate 5.5 V part on DDC, CEC, HPD (TPD4E05U06).
- Select lines get resistors that choose a working default with a blank MCU. 100k pulldown on HPD per input.
- Feed the monitor's 5 V through a current-limited switch (TPS2051C on kvm). Only sense the computers' 5 V (100k/100k); never join
  them to a board rail.
- Let the MCU control the switch's enable: possible insurance if a monitor holds its HDMI 2.0 link state across a switch
  (not proven either way).
- HDMI at 18 mm pitch is too tight: two makers' drawings give 20.0 to 20.6 mm bodies [web, rev, blocks]. Use about 22 mm [calc].
- A header that leaves the box needs ESD parts and about 1 kΩ in series on each GPIO.
- Copper rules: `skills/high-speed-pairs`.

## Buck converters

- **Copy the maker's row for your output voltage, then compute the worst case.** TPS54302 5 V row [ds]: 10 µH, 44 µF,
  100k / 13.3k, **75 pF across the top resistor**. TI warns of low phase margin with ceramic output capacitors without it.

| Part | Facts [ds] | Learned |
|---|---|---|
| TPS54302 | VFB 0.581 / 0.596 / 0.611 V; current limit 4 / 5 / 6 A; 30 V abs max | 5.08 V nominal is 4.86 to 5.30 V worst case [calc]; needs `tol` of about 4.5 % |
| LMR16006 | VFB 0.747 / 0.765 / 0.782 V; X = 700 kHz, Y = 2.1 MHz; min on-time 80 ns typ; 60 V rec, 65 V abs | outside catch diode, so the diode is in the hot loop |
| LMR33640 | valley limit 3.9 / 4.5 / 5 A; recommended load 0 to 4 A [web] | 5 V: 100k / 24.9k, 3.3 µH, 4 x 22 µF; 2 x 10 µF + 220 nF in; 100 nF boot; 1 µF VCC |

- **Check the on-time at maximum input:** t = Vout / (Vin x f). 3.3 V from 24 to 39 V at 2.1 MHz is 65 down to 40 ns before losses [calc],
  under the 80 ns the LMR16006Y needs. Use the 700 kHz type with a 22 µH inductor.
- **Take loss from the efficiency curve at your input voltage.** pdtap declared 0.75 W in the IC; the curve gives about
  1.2 W at 20 V in, 3 A out, which fails the board's own thermal budget [calc, rev].
- The inductor's rated and saturation current must exceed the **maximum** current limit, and its resistance counts:
  85 mΩ at 3 A is 0.77 W [calc].
- The bootstrap capacitor is rated by `across(...)`. Declare the switch node with `current_a`, `swing_v` and `edge_ns`.
- An input or output capacitor bank is several parts: losing one passes every gate. Count them against the maker's table.

## LDO

- **Heat first:** W = (Vin - Vout) x I, times θJA for the **minimum pad**: AP7361C in SOT-223 is 110 K/W [ds], not
  the 60 K/W used on usbdev. With more copper it is lower: compute it with the thermal tool, do not assume.
- **A fold-back LDO hides a short from the fuse.** AP7361C folds back to 400 mA typical into a dead short [ds]: 1.8 W
  in the LDO while a 0.5 A polyfuse never trips [calc, rev]. Do not promise that the fuse protects this rail.
- Dropout of 360 mV at 1 A [ds] at the lowest VBUS after fuse and bead. Minimum 2.2 µF output capacitor.
- Letters after the part number change the pin order. Compare the ordering code with the symbol.
- One quiet rail for an analog chip: its own LDO, or a ferrite with its own capacitors.

## High-voltage boost (LT3757, 12 V to 170 V)

- **Independent overvoltage protection must not share the feedback pin.** With FBX shorted to ground the loop asks for full
  power, and the zener into FBX does nothing: 220 to 390 V [calc, rev]. Sense the output separately and pull SHDN low with a
  transistor.
- Size for the current-limit range: 100 / 110 / 120 mV over 47 mΩ = 2.13 / 2.34 / 2.55 A. The inductor's rating must exceed
  the last number: 2.10 A failed; a 3.00 A part of the next height exists [web].
- Compensation: check the **lightest load** and the ceramic capacitors at bias (to 0.33 of the marked value in
  hvboost's model). 10k + 47 nF gave 13 to 25° at light load, 68k + 22 nF is stable in simulation, but the maker's range is
  5k to 50k. Add a small capacitor (10 to 100 pF) in parallel and simulate again.
- The hot loop is output capacitor, diode, FET, shunt. Declare it on the output.
- Split a high-voltage divider over several 1206 resistors, because one resistor has its own voltage rating. Bleed
  the output, print the voltage, light an indicator, and use an arming jumper.
- All nets above 30 V go into `spacing.json`.
- "A reversed supply blows the fuse" holds only if the source can give several times the fuse rating: a 1 A supply never opens
  a 2 A fuse [rev].

## H-bridge (DRV8701E, 24 V, 10 A)

- **Know what the bridge does in every input state, and where the current flows.** With EN low this chip **brakes**; the
  brake current circulates in the low-side FETs and never crosses the shunt, so nothing limits it [ds, rev]. The P version
  coasts at IN1 = IN2 = 0 [ds], and needs a timer channel on both inputs. Otherwise firmware must limit the duty's slew rate.
- **The bus capacitors carry the PWM ripple:** I x sqrt(D(1-D)) = 5 A rms at 10 A and half duty [calc]. Two 220 µF cans
  rated 0.67 A each saw 1.6 to 2.4 A [web, calc, blocks]. Choose the bank by rms current, then by capacitance.
- IDRIVE, resistor to ground above 500k = 100 mA source, 200 mA sink; 68k to AVDD = 150 / 300 mA [ds]. The README's
  300 mA for 1M was wrong.
- **Sense filter much shorter than the PWM period**, sampled in step with the PWM: 10.3 µs on a 50 µs period was too
  slow; 470 pF gives 0.48 µs [calc].
- The STM32's buffered DAC output is specified for 50 pF at most [ds]: put 4.7k in series before a 10 nF filter [rev].
- Kelvin taps from the shunt with 10 Ω and 1 nF; declare `kelvin`. Hot loop per half bridge **through** the shunt.
- Pull-ups on nFAULT and open-drain outputs; pulls that keep PWM and nSLEEP low on a blank MCU.
- Braking pumps the supply up: say what absorbs it (TVS, bulk, battery).

## MCU minimum circuits

| MCU | Needs |
|---|---|
| STM32G030 | 4.7 µF + 100 nF at VDD, 100 nF on NRST, SWD header, pull on every driver enable |
| RP2040 | 100 nF at each of 6 IOVDD pins, 1 µF at VREG_VIN and at VREG_VOUT, 27 Ω in each USB line, 12 MHz crystal with 2 x 15 pF and 1k, QSPI flash, 1k BOOTSEL button, 10k CS pull-up |

- Copy the maker's minimum board for the exact flash and crystal; W25Q128JV and ABM8-272-T3 are the ones used on usbdev.
- Keep the default pins of a well-known board (LED on GP25), or ship a board file: people flash stock images first.
- An ADC divider gets a capacitor at the pin. SWD order used here: 3V3, SWCLK, GND, SWDIO, NRST; print it.
- A 5 V pin beside GPIOs: RP2040 pins allow IOVDD + 0.5 V [ds]. Label it, and give headers one ground per 4 to 6 signals.
- Breadboard module: 25.4 mm between rows leaves 0 or 1 free hole. Use 17.78 mm (4 free in total) or 20.32 mm (3) [calc, rev].
- WS2812B types differ in the logic-high level (V6: 0.55 x VDD). Take limits from the exact version's sheet.

## Bridge ADC front end (ADS1220)

- **Ratiometric:** the reference pins sense the excitation at the connector (Kelvin), so supply drift cancels.
- Filter: 1k per leg, 100 nF C0G across, 10 nF each side to ground: about 760 Hz [calc]. Low-leakage clamps (BAV199).
- **Mains rejection is a register, not a part:** register 02h bits 5:4. 40h means none (about -18 dB at 50 Hz); use 50h
  for both 50 and 60 Hz [ds, rev]. Put it in the bring-up hints and in the firmware.
- Protective resistors toward a cable must survive a short: 10 Ω legs took 0.27 W each, so 1206, 0.75 W [calc].
- CS pull-up. Tie unused digital inputs to a level [ds]. Declare SPI nets `switching`, bridge and reference nets `sensitive`.

## RS-485 and CAN

- **`max_v` of a bus pin is what the cable can touch.** On a 24 V board the SN65HVD230's bus pins (-4 to +16 V [ds])
  do not survive a wiring error. Pick a transceiver whose bus
  pins are rated above the supply (SN65HVD233 is the candidate, ratings [chk]).
- RS-485 (SP3485): 10 Ω in series each side, SM712 at the connector, 120 Ω on a jumper, DE pulled down, RO pulled up.
  Sensor's review found no bias resistors needed for this receiver's truth table; check yours.
- CAN: 120 Ω on a jumper, bus TVS (PESD1CAN), slope resistor 10k on Rs = about 15 V/µs [ds].
- **CAN needs a crystal.** The STM32's internal oscillator (-1.75 / +1.5 % over 0 to 85 °C) is outside the roughly 0.98 % the
  bit timing used on hbridge allows [calc, rev].
- Print A, B, H, L, GND and the supply range at the terminals: field wiring is done without your schematic.

## Protection: fuse, reverse polarity, TVS

- **TVS:** standoff at or above the highest steady voltage; clamp below the lowest absolute maximum behind it. If both can't be
  met, change the parts behind it. SMBJ24CA clamps at 38.9 V, thin for 40 V FETs; the next size clamps near 42 V.
- **Reverse polarity:** series Schottky (loss, voltage drop) or P-FET with a 15 V gate zener and 47k. TVS on the load side of
  the P-FET, or a two-way TVS on the input side.
- **Polyfuse:** use the hold current at the hottest local temperature. MF-PSMF050X holds 0.33 A at 60 °C against a 0.35 A
  load; MF-PSMF110X holds 0.52 A at 85 °C [web, rev]. It trips at about twice hold, so check what the source can give.
- **Fuse:** needs several times its rating to open quickly. Compare with the real source's limit, not an ideal one.
- A wrong adapter (19 V into a 12 V input) destroys a 15 V TVS slowly. Print the voltage, or block it with an eFuse.
- ESD array at the connector, before anything else on the net. At 5.5 V, a 5 V array leaks but does not conduct (USBLC6
  breakdown 6 V minimum [ds]).

## Crystals

- Load: CL = (Ca x Cb) / (Ca + Cb) + stray. With 3 pF assumed for stray: 2 x 18 pF for a 12 pF crystal, 2 x 15 pF for
  10 pF. Write it as `expect("crystal load", ...)`.
- **Read the frequency behind the order code**, then run gates 3 and 4 of SKILL.md. C9006 is 25 MHz; C70590 is the 24 MHz
  part chosen for usbhub [rev].
- Feedback resistor and drive-level resistor: follow the chip's sheet (built into the USB2514B, 1 MΩ on TUSB8041, 1k in
  series on RP2040).
- Declare both nodes `sensitive`; add the `crystal` rule in `budgets.json`.

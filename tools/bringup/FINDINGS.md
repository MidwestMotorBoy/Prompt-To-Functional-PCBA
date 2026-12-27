# Bring-up stage: what the first plans found (2026-12-26)

Plans for the five test boards were made by the tool, then a board agent per board wrote `bringup/hints.json` and
audited `plan.md` as a bring-up engineer would. A separate agent reviewed the code twice. Nothing has been built or
powered: every number is on paper. The full review notes are in the project files folder
`bringup-2026-12-26/` (one file per board and `code-review.md`).

## Design items the bring-up reading turned up (for the schematic review, not tool bugs)

| Board | Item |
|---|---|
| hbridge | VIN normal 25 V is above the SMBJ24CA working voltage (24 V): the TVS leaks at high line. VREF = 0 V may not hold the bridge off (below the amplifier offset). IDRIVE with R201 1M is 100 mA source / 200 mA sink, not 300 mA. The 3 mohm shunt puts 10 A under the amplifier's specified 50-200 mV range. Nothing limits inrush into 473 uF on hot-plug |
| hvboost | No reduced-voltage first light in the design (the plan uses a temporary R212 = 39k for about 46 V). README discharge tau 0.66 s looks wrong: 0.34 s with all bleed paths. D204 lights from about 30-35 V, not 20 V. Q201 has no gate-source resistor. HT7533 limits file has 30 V as abs max (datasheet 33 V abs, 30 V operating, UNVERIFIED). No short-circuit protection on HV and no input UVLO |
| pdtap | R101 1k feeding the CH224K VDD dissipates 0.28 W at 20 V (an 0603 is 0.1 W). D101 SMAJ20A works to 20 V on a PD bus that may sit at 21 V. D301 SMAJ5.0A on a 5.08 V rail. A voltage on J301 back-feeds the board through Q301's body diode and the buck. Output switch off time about 16 ms. BTN has no external pull-up. Behaviour with a charger lacking a 20 V PDO is not in the datasheet |
| sensor | R401 / R402 (10 ohm 0603) take 0.27 W each with the excitation shorted, the fault they are there for. 10 ohm RS-485 series resistors can leave about 1.2 V at the terminal on a doubly terminated bus (1.5 V minimum). U201 is an LMR16006X (700 kHz) but its limits file has the Y version's frequency. README input current 30 mA vs about 4 mA on paper. 20 SPS without the 50/60 Hz filter rejects 60 Hz but not 50 Hz |
| usbdev | The 5 V net can only take 5.0-5.2 V from a bench supply with the parts as rated (ESD array 5 V working voltage, WS2812B 5.5 V abs max): legal USB ports up to 5.5 V are above that. RP2040 GPIOs reset with pull-downs, so pull-up nodes read a little under 3.3 V. The green LED's Vf (InGaN?) is unknown |

Fixed on 2026-12-27 (one commit each, reasons in the commit messages): hbridge VIN steady-state maximum is now 24 V
(the TVS working voltage), and its buck is the LMR16006X (0.7 MHz) with 22 uH; pdtap R101 is a 0.75 W 1206 and D101 a
TVS2200 (clamps under the buck's 30 V); sensor R401 / R402 are 0.75 W 1206; hvboost has a TL431 clamp on 3V3 for the
D202-short fault. The schematic-review thread confirmed the last three against datasheets.

## Tool gaps still open

- **DC only, typical drops.** Diode drop and fuse resistance do not depend on current; no inrush, ripple or
  soft-start prediction. Loaded states use no-load values unless the hints set them.
- **Blank-firmware pin states.** GPIO pulls at reset, open-drain outputs pulled low by a chip (PD_OK_N under
  contract), NTCs away from 25 C, and chips that drive a strap at reset need hand-written checks today. A `pins` hint
  (`{"U201.GPIO13": {"blank": {"pull": "down", "r_ohm": 65000}}}`) fed into the solve is the next step.
- **Zener clamps and BJTs** are not modelled (hbridge Q101's gate clamp, hvboost's MJD340 stages).
- **Loads.** Declared `current_a` is the current through a net, not a load on it. A `loads` hint naming where a
  load goes and its value would let S5 compute the operating point.
- **Resistor power.** The nodal solve has every resistor's dissipation; a check against the package rating would
  have caught the pdtap R101 and sensor R401 items automatically.
- **Reverse polarity** states only check that rails stay near zero; reverse ratings are not analysed.
- **FET body-diode checks in S1** and "stays off" behind a reverse diode on a 10 Mohm meter (leakage reads volts)
  are not generated.
- Hint-state ids (S4A, S4B...) renumber when a state is inserted; record against them after the plan is frozen.

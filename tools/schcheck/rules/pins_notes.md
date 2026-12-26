# pins gate: typed pin-function rules (R3) and passive-role behaviour (R4)

`tools/schcheck/rules/pins.py`, about 400 lines of pure Python, about 10-25 ms per design once the symbol cache is
warm (the bench's `base_seconds`: hbridge 0.014 s, hvboost 0.008, pdtap 0.011, sensor 0.009, monolith 0.023).
It needs no limits data or LLM, and none of the rules mention a ref or net of any board.
`tools/schcheck/pinfunc/` was not needed: every class below comes from the KiCad pin type, the pin name and, for MCU
pins, the alternate functions listed in the KiCad symbol. The loader still reads `pinfunc/<limits name>.json`
(`{"pins": {"<name>": {"class", "source", "page", "quote"}}}`), so a datasheet fact can later replace a name guess.

## Pin classes

Every pin of every IC and FET gets a class; connector pins are class `conn`. On the five development builds there
are 636 IC and FET pins (connectors, diodes and test points not counted), counted by class:

gpio 111, sd (FET source/drain) 74, ground 66, supply_in 44, nc 23, gate 22, switch 18, supply_out 17, en_hi 16,
od (open drain) 15, sense 15, cc 14, strap 13, gatedrv 13, analog 11, feedback 11, bootstrap 9, timing 9, i2c 18,
reset 4, spi 4, en_lo 4, cpump 3, softstart 3, can 2, clock 2, usb 2, uart 2, fbg 2, pad 1, **unknown 88**.

The 88 unknown pins get no rules. 67 of them are on the battery and PD parts: cell taps, TS pins, LED pins, SBU,
RPD_G, DRAIN, VC4..1, the BJTs' B/C/E, DRV8701 PH/SH/SO, and SN65HVD230 D/R/Vref.

How a class is chosen. A pin with no_connect type, or named NC, is `nc`. Otherwise its name, with `~{}` removed, is
matched against the regexes in `CLASSES`. A name with a `/` is matched one token at a time (`~SHDN/UVLO`,
`PA9/UCPD1_DBCC1`). Then the pin type decides:
- power_in becomes supply_in unless the name is a ground.
- power_out becomes supply_out unless the name is a switch node.
- open_collector becomes od.

Enables are split by polarity:
- `en_hi` (on when high): EN, ON, RUN, DE, UVLO, ~SHDN, ~SLEEP, CE.
- `en_lo` (on when low): ~EN, ~CE, ~OE, ~RE, SHDN, SHUTDN, SLEEP.

## Rules

Each finding starts with a prefix that can be waived: `decouple:`, `strap:`, `pinfn:`, `bus:`, `behav:`, `derate:`.

| prefix | rule |
|---|---|
| decouple | Every supply_in or supply_out pin of an IC on a node above 0 V has a capacitor of its own. A node is the net plus nets joined by resistors under 1 ohm or by ferrites. The pin passes if any of these holds:<br>- a capacitor to ground on the node is declared to serve this IC (`serves=` on any of its pins), or is a hot-loop capacitor of the IC;<br>- the node carries no other IC's supply pin and has at least one capacitor (a private node);<br>- the pin is fed only through a resistor and the IC has another pin whose net holds only capacitors to ground (a filtered supply input whose reservoir capacitor sits elsewhere: the BQ40Z50 BAT and VCC pins). |
| decouple | A bootstrap pin (BST, BOOT, BTST, CB, ...) has a capacitor to the net of its own IC's switch pin. |
| strap | An input pin, other than sense, analog, bootstrap, soft-start or charge-pump pins, has a defined level. Its node holds a driver, rail, resistor, connector, transistor or diode, not only capacitors and other inputs. A sense pin likewise must reach something other than capacitors. |
| strap | An enable held off with nothing driving it: en_hi tied or pulled low only, en_lo held high only. A reset held low. |
| strap | A regulator (a part with FB or SW, or a power_out named OUT/VOUT) has its en_hi tied to its own output net, which includes the far side of its switch-node inductor: it can never start. |
| strap | A regulator enable, or an SPI ~CS, is driven only by MCU GPIOs with no pull resistor, so it floats while the MCU is in reset. |
| strap | Fail-safe default: an MCU-driven enable whose pull resistors all pull it on, unless the part powers that MCU. Receiver enables (~RE) are exempt. Likewise an MCU-driven FET gate pulled on: toward the rail when the source is on ground, or toward ground when the source is on a rail. |
| strap | Feedback node: if it has resistors, at least one goes to ground (vmax 0 or a net with an FBG/ground pin) and at least one does not. No other IC's pin sits on it. |
| strap | Programming pins (RT, FSW*, ICHG, ILIM*, ISET, RSET, IREF, PROG) with resistors have at least one of them to ground. An input with two or more resistors that all go to ground is a divider with no top. |
| strap | A clock input (CLK, SYNC, XIN, ...) is not tied to a rail. |
| pinfn | An open-drain output on a non-ground net has a pull-up resistor. |
| pinfn | Pins with the same name on one part (FET S and D, GND, VBUS, VIN pairs, connector GND) sit on one net. |
| pinfn | No two push-pull outputs or power_out pins of different parts share a net. No power_out pin is on ground. |
| pinfn | A switch, bootstrap, gate-driver, I2C, CC, USB or CAN pin is not on ground or on a supply rail. A switch pin reaches an inductor or a FET. |
| pinfn | An IC input does not sit on a switch node. |
| pinfn | A FET gate does not sit on its own source or drain, or on an IC supply or switch pin. It has a resistor or a driver on its net. A gate-driver output does not meet FET source or drain pins. |
| pinfn | A single-ended current-sense pin is not directly on ground. A differential sense pair (+/-, SP/SN, SRP/SRN, ACP/ACN, CSP/CSN) straddles a resistor under 1 ohm, directly or through filter resistors. |
| pinfn | MCU pins (parts with 6 or more GPIO-named pins, an MCU or RF_Module library or no power_out pin), when the symbol has alternates: a net named for a function (SWDIO, SWCLK, SDA, SCL, SPI SCK/MOSI/MISO, UART/RS485 TX/RX, CAN TX/RX) lands only on a pin whose alternates offer that function. A divider tap (two or more resistors, to ground and to a non-ground net) lands only on an ADC-capable pin. |
| pinfn | A connector shield pin (SH, SHIELD) is on ground or on a net with no IC pins. |
| bus | An I2C, CC, USB or CAN pin meets a pin of its own kind, a connector, an MCU pin or a series resistor of 100 ohm or less. An I2C line carries no IC pin of another named function (an open-drain FLT, an INT). |
| behav | I2C:<br>- no resistor pulls an I2C line to ground;<br>- each pull-up is 1k to 10k;<br>- if one line of a bus (same net prefix) has a pull-up, the other does too. |
| behav | A UART line (TX/RX names) is never pulled only to ground. |
| behav | USB-C CC:<br>- a pull-down is 5.1k ±10 % (Rd);<br>- a pull-up to a rail is a USB-C Rp value (56k, 22k, 10k, 36k, 12k, 4.7k, ±10 %).<br>A CC net is one that carries an IC CC pin or a connector pin named CC1/CC2. |
| behav | Gate resistor between a gate-driver output and a FET gate is at most 22 ohm. A series resistor between two USB data pins is at most 100 ohm. |
| behav | NTC divider (thermistor plus exactly one bias resistor to a rail): the bias is within 1/3 to 3 times the thermistor's nominal value. |
| behav | A divider tap into an MCU pin has a filter capacitor. |
| derate | A ceramic (Device:C) rated below 1.25 × the working voltage. The working voltage is `normal_v`, else `max_v`, of the non-ground net, or `across()` when declared. |

Derating factor. 1.25 × `normal_v` is the largest round factor that holds on every good build. Using `max_v` instead
fails seven good parts:
- sensor: four 50 V ceramics on a 46 V transient net (1.09×);
- hvboost: three 250 V ceramics on 225 V (1.11×).

Against `normal_v`, 192 ceramics are checked. 12 sit below 1.6×:
- hbridge C204 at 1.28× (the charge-pump flying capacitor, across 39 V);
- hvboost C208, C209 and C210 at 1.46× (250 V parts on 171 V);
- monolith: eight 35 V parts on 22 V at 1.59×.

Nothing sits between 1.25× and 1.28×.

## Bench (development designs only, seed 1, `bench.py run --out /tmp/sb_pins_s1`)

False alarms on good builds: **pins 0 on every design.** Struct, constraints and intent are also 0. Domains, the
sibling gate, was changing during this work; its own counts at the time were 0 to 7.

| class | n | struct | constraints | intent | domains | pins | old gates | all gates |
|---|---|---|---|---|---|---|---|---|
| miswire | 25 | 5 | 7 | 7 | 2 | 12 | 14 | **20** |
| open | 25 | 25 | 6 | 5 | 1 | 15 | 25 | **25** |
| pin_swap | 25 | 0 | 8 | 7 | 6 | 12 | 11 | **18** |
| rating | 12 | 0 | 0 | 12 | 0 | 11 | 12 | **12** |
| remove | 25 | 6 | 2 | 5 | 4 | 10 | 12 | **19** |
| value | 25 | 0 | 0 | 7 | 2 | 2 | 7 | **10** |
| decl_expect | 17 | 0 | 0 | 0 | 14 | 0 | 0 | **14** |
| decl_vmax | 25 | 0 | 0 | 0 | 21 | 0 | 0 | **21** |
| part_choice | 9 | 0 | 0 | 0 | 9 | 0 | 0 | **9** |
| polarity | 23 | 0 | 1 | 1 | 22 | 0 | 1 | **22** |
| strap | 21 | 0 | 0 | 3 | 10 | 16 | 3 | **19** |
| support | 22 | 5 | 6 | 1 | 0 | 18 | 10 | **21** |
| all | 254 | 41 | 30 | 48 | 91 | 96 | 95 | **210** |

"pins only" means caught by pins and by no other gate. "old + pins" counts struct, constraints, intent and pins
together, so the domains gate does not affect it.

| seed | how the rules relate to it | n | pins | pins only | old gates | old + pins |
|---|---|---|---|---|---|---|
| 1 | written while looking at it | 254 | 96 | 35 | 95 | 142 |
| 2 | 4 rules added after reading its misses | 247 | 85 | 27 | 97 | 132 |
| 3 | 1 rule added after reading its misses | 254 | 96 | 31 | 97 | 139 |
| 4 | 2 rules added after reading its misses | 250 | 78 | 29 | 87 | 127 |
| **5** | **never looked at** | **257** | **88** | **27** | **96** | **135** |

The same comparison by target class:

| target class (n) | seed 1: old → old + pins | seed 5: old → old + pins |
|---|---|---|
| support (22) | 10 → 21 | 12 → 21 |
| strap (21) | 3 → 18 | 4 → 17 |
| miswire (25) | 14 → 20 | 14 → 19 |
| pin_swap (25) | 11 → 17 | 11 → 16 |
| remove (25) | 12 → 19 | 9 → 14 |
| value (25) | 7 → 9 | 4 → 6 |

Catches the old gates miss. Seed 1, one example per rule:

| class | catches | example |
|---|---|---|
| support | 11 | `decouple: U402.VCC (supply on 3V3) has no capacitor of its own: the node is shared with U401 and no capacitor there serves U402` |
| support | | a bootstrap capacitor deleted |
| strap | 6 | `strap: feedback node FB_3V3 at U301.FB has no resistor to ground` |
| strap | | `strap: programming pin U201.RT ... has resistors but none to ground` |
| strap | | `strap: U301.~{SHDN} is held low on GND ...` |
| strap | | `strap: clock input U401.CLK is tied to the rail AVDD` |
| strap | | `behav: R402 pulls I2C line SDA to ground` |
| strap | | `behav: R602 pulls UART line RS485_RX to ground` |
| strap | | the fail-safe enable rule |
| remove | 7 | a bootstrap capacitor beside a diode |
| remove | | a sense filter resistor (the sense pin reaches only a capacitor) |
| remove | | an open-drain pull-up |
| remove | | an ADC divider filter capacitor |
| remove | | a regulator SLEEP pull-up |
| remove | | an LDO output capacitor |
| remove | | the bottom resistor of a feedback divider |
| pin_swap | 5 | `pinfn: Q204 pins named S sit on different nets` |
| pin_swap | | gate on a switch node |
| pin_swap | | single-ended sense pin on ground |
| pin_swap | | `pinfn: U501.PA1 on SWDIO cannot do that function` |
| miswire | 4 | FET S/D split across nets |
| miswire | | MCU pin moved to SWDIO |
| miswire | | gate on a supply pin |
| miswire | | open-drain FLT on an I2C line |
| value | 2 | gate resistor 4.7 → 47 ohm |
| value | | NTC bias 10k → 1k |

## What still passes in the target classes (seed 1), and why

- **Connector pinout swaps and moves**: SWD headers (in every design), UART/I2C headers, load-cell terminals, J403
  pin 5 to 3V3. Connector pins are passive `Pin_N` with no function, so there is nothing to check them against.
  Catching these needs a pinout declaration per connector, for example in the CONN limits file.
- **Strap levels that are legal but wrong**:
  - SN65HVD230 Rs pulled to 3V3 (standby);
  - CH224K CFG1 pulled up (a different PD voltage request);
  - an EEPROM address pin moved (seeds 2 and 4).

  Catching these needs the intended level declared, or a datasheet fact in `pinfunc/` saying which level is
  "never static". Without the PDFs in this container I could not quote a page, so I added none.
- **Pull-down or pull-up value off by 10** (sensor DE 10k → 100k), base, LED, series, compensation and RC-input
  resistors, and gate pull-downs of 47k → 470k or 100k → 1M. A gate-source pull window cannot be generic: monolith
  uses 10M for the BQ40Z50 CHG FET.
- **A 10R series resistor becoming 1R, or 4.7R becoming 0.47R**: 0 ohm is a legal value.
- **A shunt of 3m becoming 0.3m**: this needs the current-limit expectation, which intent owns.
- **One capacitor of a bank deleted** (22u from a 3-6 part bank, the 100n of a 22u+100n pair, one of two VIN
  capacitors): the other capacitors still serve the pin, so it is still decoupled. Catching this needs a declared
  minimum (intent `cap_on`, owned by the limits thread). A rule that the total capacitance must not "fall sharply"
  has no baseline inside a single netlist.
- **pdtap Q301 gate capacitor deleted** (the "support" mutant that serves a FET): nothing about the FET says it
  needs one.
- **sensor AIN1 moved to GND, and the BAV199DW clamp moves**: the first is a legal single-ended configuration; the
  clamp moves are polarity/domain faults (domains.py).
- **IDRIVE, SNS_N and FB pulled to VM** (hbridge strap-03 and strap-04): a voltage-propagation case, left to
  domains.py. The pins gate catches the FB case through the feedback-divider rule.

## Limits and assumptions

- **Supply decoupling relies on `serves=`** for pins on shared rails. A design that omits `serves` on its decoupling
  capacitors fails this rule loudly, which is the intended convention of the kernel. A private-node capacitor and a
  hot-loop capacitor count without it.
- **Name regexes.** A part whose pin names do not follow common datasheet names lands in `unknown` and is not
  checked. A part that reuses a name for another function would be checked wrongly: "CS" is left unknown because it
  means current sense on some parts and chip select on others. Classes are not cross-checked against a second read
  (the LLM read in R3); `pinfunc/` overrides are the place for that.
- **Internal pull resistors are invisible.** That is why the "driven only by an MCU" rule applies only to regulator
  enables and SPI ~CS: DRV8701 nSLEEP, EN and PH are MCU-only and correct, because of internal pull-downs.
- **The MCU-pin function rule needs KiCad alternates.** CC2340 (a custom symbol) and any symbol without alternates
  are skipped. The TX/RX check is direction-strict (net `*_TX` needs a `*_TX` alternate); a net named from the
  far side's point of view would fail it.
- **Behaviour windows were chosen to hold on the five good builds and to be standard values:**
  - I2C pull-up 1k-10k;
  - gate resistor at most 22 ohm;
  - USB series resistor at most 100 ohm;
  - Rd 5.1k ±10 %;
  - Rp in the USB-C table;
  - NTC bias within 3× of nominal.

  The NTC rule applies only to a plain two-resistor divider, so charger TS networks with parallel resistors are not
  judged.
- **RC filter corners against switching frequency are not checked.** Only "a divider tap into an MCU has a filter
  capacitor" is.
- **Ground** means a net declared at 0 V. A feedback "low" end also counts a net that carries an FBG or ground-class
  pin (the BQ25756 FBG at 0.1 V).
- **Held-out rule.** I did not open, read or grep anything under `designs/usbdev`, and I never ran
  `--with-held-out`. Once, early on, a glob (`ls designs/*/limits`) printed the file *names* in
  `designs/usbdev/limits`: part names only, no contents. Those names shaped three late hardening changes. All three
  are generic and no development-design fault needed them, but the held-out score is not fully blind on them:
  - CC nets are also recognised through connector pin names CC1/CC2;
  - `Power_Protection` library parts are treated as diodes, so an ESD array's VBUS pin is not a supply pin to
    decouple;
  - MCU detection also accepts parts from `MCU*`/`RF_Module` libraries that have a power_out pin.

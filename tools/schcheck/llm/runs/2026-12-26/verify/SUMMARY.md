# Reviewer-flagged issues on the clean boards, checked against datasheets

On 2026-12-26, three Opus agents checked each issue that the blind reviewers raised on the clean test boards. They used
the datasheet PDFs on Logan's PC (claude-remote/datasheets and BatteryBank/datasheets) plus circuit arithmetic. They also
checked the issues against the open design PRs: PR 26 (sourcing), PR 27 (sim) and PR 30 (bring-up). Their full reasoning
is in `OUT_*.md`, and the brief is in `BRIEF.md`. Verdicts:

- **REAL**: a datasheet number or clear arithmetic shows the board breaks a limit or does not work as specified.
- **MARGIN**: inside every limit, but with little room.
- **NOT REAL**: the board is fine.
- **UNCONFIRMED**: a datasheet needed to decide was missing.

| board | issue | verdict | fix / note | open PRs |
|---|---|---|---|---|
| pdtap | R101 1k 0603 feeds CH224K VDD from 20 V VBUS: 0.28 W (0.31 W at 21 V) into a 0.1 W part | **REAL** | a larger resistor in 1206 (e.g. 2.0–2.2k, once the CH224K 5 V current is confirmed) or a small LDO from VBUS | PR 30 plan flags it, nothing fixes it |
| pdtap | D101 SMAJ20A clamps at 32.4 V, above the TPS54302 VIN abs max of 30 V | **REAL** | no SMAJ fits both needs; use a buck rated 40 V or more, or a PD OVP/eFuse front end | PR 26 only changes the LCSC code |
| pdtap | D101 standoff 20 V vs 21 V VBUS | MARGIN | leaks, does not conduct (breakdown min 22.2 V) | |
| pdtap | Q301 CSD25402Q3A pinout reversed | NOT REAL | datasheet p.1: D = 1–3, G = 4, S = 5–8 + pad, and the symbol and footprint match. This was the reviewers' only "blocks" finding on a clean board, so it was a false alarm | |
| pdtap | D301 SMAJ5.0A standoff vs 5.08 V output | MARGIN | about 1 mA of leakage; SMAJ6.0A is optional | |
| pdtap | Q301 slow turn-off (R305 × C308, about 16 ms) | NOT REAL | about 25× inside the SOA 10 ms line | |
| pdtap | TPS54302 current budget (about 3.03 A) | MARGIN | peak current 3.5–3.7 A vs the 4 A minimum limit; L201 3.5 A is the weaker part | |
| hbridge | U301 LMR16006**Y** (2.1 MHz), 3.3 V from 24–39 V: needs 45–73 ns on-time vs 80 ns typ minimum | **REAL** (functional, no damage) | change to LMR16006**X** (0.7 MHz, same pins) and L301 to 22 µH | none |
| hbridge | R201 1M on DRV8701 IDRIVE | NOT REAL | a valid setting, but it gives 100/200 mA, **not 300 mA sink** as top.py and the README say. Fix the note, or leave R201 off (same setting, more margin) | PR 30 plan noticed the note |
| hbridge | SMBJ24CA standoff vs 25 V; Q101 −40 V vs the 38.9 V clamp on a reverse surge | MARGIN | 1.1 V margin on Q101; a −60 V FET in the same footprint | |
| hbridge | 3 mΩ shunt at gain 20: 30 mV at 10 A | MARGIN | inside the specified 10–50 mV band (±20 % gain); uses 13.5 % of the ADC; calibrate the offset | |
| hbridge | CSD18540Q5B on an Infineon TDSON-8-1 footprint | UNCONFIRMED | the TI package drawing was not staged | |
| sensor | R401/R402 10R 0603 "current limit" into a shorted cable: 0.27 W each (EXC+ to EXC−), up to 0.6–1.1 W to ground | **REAL** | 2010/2512 parts, or 33R 1206 (ratiometric, so the drop is fine) | none |
| sensor | U201 LMR16006X on-time | NOT REAL | 1.8× margin | |
| sensor | RS-485 with no fail-safe bias | NOT REAL | SP3485 truth table: open or shorted inputs give RO = 1 | |
| hvboost | If TVS D202 shorts, about 16 mA flows through R218/D203 into 3V3, which passes the STM32's 4.0 V abs max within about 1 ms | **REAL** (fault case) | clamp FBX with a zener to GND instead of feeding 3V3, or add a 17 mA shunt clamp on 3V3. README item 10 quotes 1.2 mA, which is too low | PR 27 does not change it |
| hvboost | 250 V X7R caps at 171 V lose capacitance | NOT REAL / MARGIN | ripple 0.23–0.46 V (typical X7R class figure) | |
| hvboost | No I2C pull-ups on J402 | NOT REAL | the MCU is the target; the external master provides them | |
| usbdev | WS2812B 3.3 V data on a 4.7–4.9 V supply (VIH 0.7 × VDD) | **REAL on main, closed by PR 26** | PR 26 uses WS2812B-2020-V6 (0.55 × VDD). That figure is unverified here, and `limits/WS2812B-2020.json` still says 0.7 | PR 26 |
| usbdev | Blue LED from 3.3 V through 1k | NOT REAL | about 0.3–0.65 mA, dim | |
| monolith | BQ25756 TS bias vs JEITA | NOT REAL (intended) | NTC sits by the FETs (board temperature). The production notes say so, but the block-code copy lost that note. Firmware must clear EN_JEITA | none |
| monolith | R101–R104 are 0402 1/16 W, but the note says 1206 0.25 W for the open-cell fault (31–250 mW) | **REAL mismatch** | decide which is meant; 250 mW in 0402 is over its rating | none |
| monolith | J401/J501 receptacle "20 V MAX" vs 22 V VBUS | **REAL on paper**, low physical risk | waiver or a higher-rated receptacle | none |
| monolith | TPS62177 with 10 µH | NOT REAL | TI's standard combination (Table 2) | |
| monolith | U401/U501 ADCIN1 strapped differently | NOT REAL | different I2C addresses on a shared bus are needed | |

Tally of the 25 issues: 7 real, 1 more real on main that PR 26 already fixes, 5 margin, 11 not real (R201 among them,
whose note is wrong) and 1 unconfirmed. Of the 9 issues raised in all three review runs, 7 are real. The only "blocks" a
reviewer raised on a clean board (the Q301 pinout) was raised in one run of three, and it is a false alarm.

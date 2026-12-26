# Sourcing gate: sensor (FAIL)

Order size 5 boards. Catalogue snapshot 2026-12-26T12:00 (pcbparts-mcp 686a17f, basic list 2026-12-26). Live checks override the snapshot when newer.
Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.

38 lines: 15 FAIL, 10 warn.

## Must fix before ordering

- **C403** 1n 1kV, C_1206_3216Metric, no code: no LCSC code
  - replacement: C9196 1206B102K202NT (FH (Guangdong Fenghua Advanced Tech)), basic, 1761067 in stock, $0.0155
  - replacement: C23631 CC1206KKX7RDBB102 (YAGEO), extended, 609990 in stock, $0.0171
  - replacement: C282813 TCC1206X7R102K202DTS (CCTC), extended, 522158 in stock, $0.0130
- **C404,C407** 100n 50V C0G, C_1206_3216Metric, no code: no LCSC code
  - replacement: C97946 GRM31C5C1H104JA01L (Murata Electronics), extended, 187024 in stock, $0.2062
  - replacement: C170182 1206N104J500CT (Walsin Tech Corp), extended, 99896 in stock, $0.1575
  - replacement: C51704730 CGA1206C0G104J500NT (HRE), extended, 30779 in stock, $0.1103
- **C405,C406,C408,C409** 10n 50V C0G, C_0603_1608Metric, no code: no LCSC code
  - replacement: C85973 GRM1885C1H103JA01D (Murata Electronics), extended, 673036 in stock, $0.0346
  - replacement: C389113 CC0603JRNPO9BN103 (YAGEO), extended, 30383 in stock, $0.0338
  - replacement: C2894187 0603N103J500CT (Walsin Tech Corp), extended, 28864 in stock, $0.0310
- **D102** SMBJ28A, D_SMB, no code: no LCSC code
- **D401** PESD5V0S1BA, D_SOD-323, no code: no LCSC code
- **D402** BAV199DW, SOT-363_SC-70-6, no code: no LCSC code
- **D601** SM712, SOT-23, no code: no LCSC code
- **F101** 200mA 60V, Fuse_1812_4532Metric, no code: no LCSC code
- **FB101** 600R@100MHz 1A, L_0805_2012Metric, no code: no LCSC code
- **FB301** 600R@100MHz, L_0805_2012Metric, no code: no LCSC code
- **L201** 22u, L_Changjiang_FNR4030S, no code: no LCSC code
- **R201** 56k, R_0603_1608Metric, no code: no LCSC code
  - replacement: C23206 0603WAF5602T5E (UNI-ROYAL(Uniroyal Elec)), basic, 626418 in stock, $0.0016
  - replacement: C2907053 FRC0603F5602TS (FOJAN), extended, 598133 in stock, $0.0018
  - replacement: C114630 RC0603FR-0756KL (YAGEO), extended, 219890 in stock, $0.0025
- **R408,R409,R410** 47R, R_0603_1608Metric, no code: no LCSC code
  - replacement: C23182 0603WAF470JT5E (UNI-ROYAL(Uniroyal Elec)), basic, 826650 in stock, $0.0027
  - replacement: C22369796 RCA0347RFLF (HKR(Hong Kong Resistors)), extended, 1868360 in stock, $0.0013
  - replacement: C2907043 FRC0603F47R0TS (FOJAN), extended, 1636404 in stock, $0.0016
- **R603,R604** 10R, R_0805_2012Metric, no code: no LCSC code
  - replacement: C17415 0805W8F100JT5E (UNI-ROYAL(Uniroyal Elec)), basic, 2938199 in stock, $0.0036
  - replacement: C2907220 FRC0805F10R0TS (FOJAN), extended, 4964407 in stock, $0.0021
  - replacement: C96347 RC0805FR-0710RL (YAGEO), extended, 1013570 in stock, $0.0116
- **U201** LMR16006XDDCR, SOT-23-6, no code: no LCSC code

## Warnings

- **D101,D201** SS16, D_SMA, C408259 (extended, 111958 in stock): extended part ($3.07 loading fee on Economic)
- **D501** green, LED_0603_1608Metric, C965804 (extended, 3911594 in stock): extended part ($3.07 loading fee on Economic)
- **J101** 12-24V IN, TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J401** LOAD CELL, TerminalBlock_Phoenix_PT-1,5-5-3.5-H_1x05_P3.50mm_Horizontal, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J501** SWD, PinHeader_1x05_P2.54mm_Vertical, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J601** RS-485, TerminalBlock_Phoenix_PT-1,5-3-3.5-H_1x03_P3.50mm_Horizontal, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **U301** LP5907MFX-3.3/NOPB, SOT-23-5, C80670 (extended, 33395 in stock): sold out at JLC 2 time(s) since 2026-08-28, last on 2026-09-29; extended part ($3.07 loading fee on Economic)
- **U302** AP2112K-3.3TRG1, SOT-23-5, C51118 (extended, 48072 in stock): sold out at JLC 3 time(s) since 2026-08-28, last on 2026-12-22; extended part ($3.07 loading fee on Economic)
- **U401** ADS1220IPWR, TSSOP-16_4.4x5mm_P0.65mm, C48263 (extended, 3878 in stock): extended part ($3.07 loading fee on Economic)
- **U501** STM32G030F6P6, TSSOP-20_4.4x6.5mm_P0.65mm, C724040 (extended, 1157 in stock): sold out at JLC 5 time(s) since 2026-08-28, last on 2026-11-09; extended part ($3.07 loading fee on Economic)

## Assembly estimate (5 boards, parts at the snapshot's unit price)

| | Economic | Standard |
|---|---|---|
| setup | $8.18 | $25.56 |
| stencil | $1.53 | $8.21 |
| loading | $18.42 | $27.54 |
| joints | $1.02 | $1.02 |
| hand solder | $4.81 | $4.81 |
| parts | $33.41 | $33.41 |
| total | $67.38 | $100.56 |
| per board | $13.48 | $20.11 |

18 SMT lines (6 extended, each $3.07 on Economic; Standard loads every line at $1.53), 640 SMT joints, 4 through-hole lines.
Not counted: PCB fab, shipping, lines without a code or price (J101, J401, J501, J601), Standard's extra handling and fixture fees.

## All lines

| Refs | Value | Code | Type | Stock | Need | Status |
|---|---|---|---|---|---|---|
| C101,C202,C203,C205,C401,C402,C410,C412,C502,C503,C601 | 100n 50V | C14663 | basic | 30405958 | 70 | ok |
| C102,C301 | 10u 50V | C13585 | basic | 3689418 | 14 | ok |
| C201 | 2.2u 50V | C50254 | basic | 382664 | 13 | ok |
| C204 | 22u 25V | C12891 | basic | 1756260 | 9 | ok |
| C302,C303,C304,C305,C411 | 1u 25V | C15849 | basic | 11845071 | 35 | ok |
| C403 | 1n 1kV | - | - | - | - | FAIL |
| C404,C407 | 100n 50V C0G | - | - | - | - | FAIL |
| C405,C406,C408,C409 | 10n 50V C0G | - | - | - | - | FAIL |
| C501 | 4.7u 10V | C19666 | basic | 2858431 | 15 | ok |
| D101,D201 | SS16 | C408259 | extended | 111958 | 12 | warn |
| D102 | SMBJ28A | - | - | - | - | FAIL |
| D401 | PESD5V0S1BA | - | - | - | - | FAIL |
| D402 | BAV199DW | - | - | - | - | FAIL |
| D501 | green | C965804 | extended | 3911594 | 7 | warn |
| D601 | SM712 | - | - | - | - | FAIL |
| F101 | 200mA 60V | - | - | - | - | FAIL |
| FB101 | 600R@100MHz 1A | - | - | - | - | FAIL |
| FB301 | 600R@100MHz | - | - | - | - | FAIL |
| J101 | 12-24V IN | - | - | - | - | warn |
| J401 | LOAD CELL | - | - | - | - | warn |
| J501 | SWD | - | - | - | - | warn |
| J601 | RS-485 | - | - | - | - | warn |
| JP601 | TERM | - | - | - | - | no part |
| L201 | 22u | - | - | - | - | FAIL |
| R201 | 56k | - | - | - | - | FAIL |
| R202,R411,R601,R602 | 10k | C25804 | basic | 53834071 | 30 | ok |
| R401,R402 | 10R | C22859 | basic | 4411895 | 20 | ok |
| R403 | 1M | C22935 | basic | 5318113 | 15 | ok |
| R404,R405,R406,R407,R501 | 1k | C21190 | basic | 30889623 | 35 | ok |
| R408,R409,R410 | 47R | - | - | - | - | FAIL |
| R603,R604 | 10R | - | - | - | - | FAIL |
| R605 | 120R | C17437 | basic | 1122486 | 15 | ok |
| U201 | LMR16006XDDCR | - | - | - | - | FAIL |
| U301 | LP5907MFX-3.3/NOPB | C80670 | extended | 33395 | 7 | warn |
| U302 | AP2112K-3.3TRG1 | C51118 | extended | 48072 | 7 | warn |
| U401 | ADS1220IPWR | C48263 | extended | 3878 | 7 | warn |
| U501 | STM32G030F6P6 | C724040 | extended | 1157 | 7 | warn |
| U601 | SP3485EN-L/TR | C8963 | basic | 317024 | 5 | ok |

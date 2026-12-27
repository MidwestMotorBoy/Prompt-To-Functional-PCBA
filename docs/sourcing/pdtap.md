# Sourcing gate: pdtap (FAIL)

Order size 5 boards. Catalogue snapshot 2026-12-26T12:00 (pcbparts-mcp 686a17f, basic list 2026-12-26). Live checks override the snapshot when newer.
Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.

31 lines: 5 FAIL, 12 warn.

## Must fix before ordering

- **L201** 10u 5A, L_Bourns_SRP7028A_7.3x6.6mm, no code: no LCSC code
- **R202** 13.3k, R_0603_1608Metric, no code: no LCSC code
  - replacement: C185373 RC0603FR-0713K3L (YAGEO), extended, 229250 in stock, $0.0019
  - replacement: C2933140 FRC0603F1332TS (FOJAN), extended, 218276 in stock, $0.0015
  - replacement: C25952 0603WAF1332T5E (UNI-ROYAL(Uniroyal Elec)), extended, 188879 in stock, $0.0016
- **SW401** BTN, SW_SPST_B3U-1000P-B, no code: no LCSC code
- **TH301** 10k B3950, R_0603_1608Metric, no code: no LCSC code
- **U101** CH224K, SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm, C970725 (extended, 0 in stock): live check 2026-12-26: 0 in stock; sold out at JLC 2 time(s) since 2026-08-28, last on 2026-10-27; extended part ($3.07 loading fee on Economic)

## Warnings

- **D101** SMAJ20A, D_SMA, C353466 (extended, 15282 in stock): extended part ($3.07 loading fee on Economic)
- **D401** green, LED_0603_1608Metric, C965804 (extended, 3911594 in stock): extended part ($3.07 loading fee on Economic)
- **J101** USB-C 16P, USB_C_Receptacle_HRO_TYPE-C-31-M-12, C165948 (extended, 190322 in stock): extended part ($3.07 loading fee on Economic)
- **J301** 5V OUT, TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J401** SWD, PinHeader_1x05_P2.54mm_Vertical, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J402** I2C+UART, PinHeader_1x06_P2.54mm_Vertical, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **Q301** CSD25402Q3A, VSON-8_3.3x3.3mm_P0.65mm_NexFET, C111356 (extended, 9530 in stock): extended part ($3.07 loading fee on Economic)
- **R301** 10m 1%, R_1206_3216Metric, C7467248 (extended, 331567 in stock): extended part ($3.07 loading fee on Economic)
- **U201** TPS54302DDCR, SOT-23-6, C311983 (extended, 9142 in stock): extended part ($3.07 loading fee on Economic)
- **U301** INA180A2IDBVR, SOT-23-5, C192764 (extended, 715 in stock): extended part ($3.07 loading fee on Economic)
- **U401** AP2112K-3.3TRG1, SOT-23-5, C51118 (extended, 48072 in stock): sold out at JLC 3 time(s) since 2026-08-28, last on 2026-12-22; extended part ($3.07 loading fee on Economic)
- **U402** STM32G030F6P6, TSSOP-20_4.4x6.5mm_P0.65mm, C724040 (extended, 1157 in stock): sold out at JLC 5 time(s) since 2026-08-28, last on 2026-11-09; extended part ($3.07 loading fee on Economic)

## Assembly estimate (5 boards, parts at the snapshot's unit price)

| | Economic | Standard |
|---|---|---|
| setup | $8.18 | $25.56 |
| stencil | $1.53 | $8.21 |
| loading | $30.70 | $36.72 |
| joints | $1.28 | $1.28 |
| hand solder | $4.65 | $4.65 |
| parts | $30.69 | $30.69 |
| total | $77.03 | $107.11 |
| per board | $15.41 | $21.42 |

24 SMT lines (10 extended, each $3.07 on Economic; Standard loads every line at $1.53), 800 SMT joints, 3 through-hole lines.
Not counted: PCB fab, shipping, lines without a code or price (J301, J401, J402), Standard's extra handling and fixture fees.

## All lines

| Refs | Value | Code | Type | Stock | Need | Status |
|---|---|---|---|---|---|---|
| C101,C201,C203,C301,C302,C303,C305,C306,C307,C308,C404,C405 | 100n 50V | C14663 | basic | 30405958 | 75 | ok |
| C102,C401,C402 | 1u 25V | C15849 | basic | 11845071 | 25 | ok |
| C202 | 10u 50V | C13585 | basic | 3689418 | 9 | ok |
| C204,C205,C304 | 22u 25V | C12891 | basic | 1756260 | 19 | ok |
| C403 | 4.7u 10V | C19666 | basic | 2858431 | 15 | ok |
| D101 | SMAJ20A | C353466 | extended | 15282 | 7 | warn |
| D301 | SMAJ5.0A | C2925443 | preferred | 75229 | 13 | ok |
| D401 | green | C965804 | extended | 3911594 | 7 | warn |
| D402 | red | C2286 | basic | 8854098 | 15 | ok |
| J101 | USB-C 16P | C165948 | extended | 190322 | 7 | warn |
| J301 | 5V OUT | - | - | - | - | warn |
| J401 | SWD | - | - | - | - | warn |
| J402 | I2C+UART | - | - | - | - | warn |
| L201 | 10u 5A | - | - | - | - | FAIL |
| Q301 | CSD25402Q3A | C111356 | extended | 9530 | 7 | warn |
| Q302 | 2N7002 | C8545 | basic | 4298432 | 13 | ok |
| R101,R304,R403,R404 | 1k | C21190 | basic | 30889623 | 30 | ok |
| R102,R104,R306,R308,R309,R312 | 10k | C25804 | basic | 53834071 | 40 | ok |
| R201,R305,R307,R310 | 100k | C25803 | basic | 15748336 | 30 | ok |
| R202 | 13.3k | - | - | - | - | FAIL |
| R301 | 10m 1% | C7467248 | extended | 331567 | 15 | warn |
| R302,R303 | 10R | C22859 | basic | 4411895 | 20 | ok |
| R311 | 15k | C22809 | basic | 2844302 | 15 | ok |
| R401,R402 | 4.7k | C23162 | basic | 20830451 | 20 | ok |
| SW401 | BTN | - | - | - | - | FAIL |
| TH301 | 10k B3950 | - | - | - | - | FAIL |
| U101 | CH224K | C970725 | extended | 0 | 7 | FAIL |
| U201 | TPS54302DDCR | C311983 | extended | 9142 | 7 | warn |
| U301 | INA180A2IDBVR | C192764 | extended | 715 | 7 | warn |
| U401 | AP2112K-3.3TRG1 | C51118 | extended | 48072 | 7 | warn |
| U402 | STM32G030F6P6 | C724040 | extended | 1157 | 7 | warn |

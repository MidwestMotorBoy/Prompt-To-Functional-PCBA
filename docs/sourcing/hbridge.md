# Sourcing gate: hbridge (pass)

Order size 5 boards. Catalogue snapshot 2026-12-26T12:00 (pcbparts-mcp 686a17f, basic list 2026-12-26). Live checks override the snapshot when newer.
Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.

41 lines: 0 FAIL, 18 warn.

## Warnings

- **C102,C103** 220u 50V, CP_Elec_10x10.5, C88818 (extended, 23617 in stock): extended part ($3.07 loading fee on Economic)
- **D101** SMBJ24CA, D_SMB, C353372 (extended, 58946 in stock): extended part ($3.07 loading fee on Economic)
- **D102** 15V, D_SOD-123, C2126 (extended, 16393 in stock): extended part ($3.07 loading fee on Economic)
- **D301** SS16, D_SMA, C408259 (extended, 111958 in stock): extended part ($3.07 loading fee on Economic)
- **D401** PESD1CAN, SOT-23, C15771 (extended, 4219 in stock): extended part ($3.07 loading fee on Economic)
- **D402** green, LED_0603_1608Metric, C965804 (extended, 3911594 in stock): extended part ($3.07 loading fee on Economic)
- **J101** 12-24V IN, TerminalBlock_Phoenix_MKDS-3-2-5.08_1x02_P5.08mm_Horizontal, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J201** MOTOR, TerminalBlock_Phoenix_MKDS-3-2-5.08_1x02_P5.08mm_Horizontal, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J401,J402** CAN, JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical, C144394 (extended, 273879 in stock): extended part ($3.07 loading fee on Economic)
- **J403** ENCODER, PinHeader_1x05_P2.54mm_Vertical, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J404** SWD, PinHeader_1x05_P2.54mm_Vertical, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **L301** 10u, L_Changjiang_FNR4030S, C167879 (extended, 173927 in stock): extended part ($3.07 loading fee on Economic)
- **Q101** SQJ409EP, PowerPAK_SO-8L_Single, C727776 (extended, 35 in stock): thin stock: 35, under 10x the need of 7; extended part ($3.07 loading fee on Economic)
- **Q201,Q202,Q203,Q204** CSD18540Q5B, TDSON-8-1, C86513 (extended, 42 in stock): thin stock: 42, under 10x the need of 22; sold out at JLC 5 time(s) since 2026-08-28, last on 2026-12-06; extended part ($3.07 loading fee on Economic)
- **R207** 3m 1%, R_2512_6332Metric, C500615 (extended, 21 in stock): thin stock: 21, under 10x the need of 7; extended part ($3.07 loading fee on Economic)
- **U201** DRV8701ERGER, VQFN-24-1EP_4x4mm_P0.5mm_EP2.45x2.45mm, C90964 (extended, 2423 in stock): sold out at JLC 1 time(s) since 2026-08-28, last on 2026-12-06; extended part ($3.07 loading fee on Economic)
- **U301** LMR16006YDDCR, SOT-23-6, C290195 (extended, 30891 in stock): extended part ($3.07 loading fee on Economic)
- **U401** STM32G0B1KBT6, LQFP-32_7x7mm_P0.8mm, C5270165 (extended, 242 in stock): extended part ($3.07 loading fee on Economic)

## Assembly estimate (5 boards, parts at the snapshot's unit price)

| | Economic | Standard |
|---|---|---|
| setup | $8.18 | $25.56 |
| stencil | $1.53 | $8.21 |
| loading | $39.91 | $53.55 |
| joints | $1.80 | $1.80 |
| hand solder | $5.22 | $5.22 |
| parts | $151.04 | $151.04 |
| total | $207.68 | $245.38 |
| per board | $41.54 | $49.08 |

35 SMT lines (13 extended, each $3.07 on Economic; Standard loads every line at $1.53), 1125 SMT joints, 5 through-hole lines.
Not counted: PCB fab, shipping, lines without a code or price (J101, J201, J403, J404), Standard's extra handling and fixture fees.

## All lines

| Refs | Value | Code | Type | Stock | Need | Status |
|---|---|---|---|---|---|---|
| C101,C104,C201,C204,C211,C213,C302,C303,C305,C402,C403,C404 | 100n 50V | C14663 | basic | 30405958 | 75 | ok |
| C102,C103 | 220u 50V | C88818 | extended | 23617 | 12 | warn |
| C202,C210,C212 | 10u 50V | C13585 | basic | 3689418 | 19 | ok |
| C203,C205,C206 | 1u 25V | C15849 | basic | 11845071 | 25 | ok |
| C207,C208 | 10n 50V | C57112 | basic | 6934573 | 20 | ok |
| C209,C405,C406,C407 | 1n 50V | C1588 | basic | 2632293 | 30 | ok |
| C301 | 2.2u 50V | C50254 | basic | 382664 | 13 | ok |
| C304 | 22u 25V | C12891 | basic | 1756260 | 9 | ok |
| C401 | 4.7u 10V | C19666 | basic | 2858431 | 15 | ok |
| D101 | SMBJ24CA | C353372 | extended | 58946 | 7 | warn |
| D102 | 15V | C2126 | extended | 16393 | 7 | warn |
| D301 | SS16 | C408259 | extended | 111958 | 7 | warn |
| D401 | PESD1CAN | C15771 | extended | 4219 | 7 | warn |
| D402 | green | C965804 | extended | 3911594 | 7 | warn |
| D403 | red | C2286 | basic | 8854098 | 15 | ok |
| J101 | 12-24V IN | - | - | - | - | warn |
| J201 | MOTOR | - | - | - | - | warn |
| J401,J402 | CAN | C144394 | extended | 273879 | 12 | warn |
| J403 | ENCODER | - | - | - | - | warn |
| J404 | SWD | - | - | - | - | warn |
| JP401 | TERM | - | - | - | - | no part |
| L301 | 10u | C167879 | extended | 173927 | 7 | warn |
| Q101 | SQJ409EP | C727776 | extended | 35 | 7 | warn |
| Q201,Q202,Q203,Q204 | CSD18540Q5B | C86513 | extended | 42 | 22 | warn |
| R101 | 47k | C25819 | basic | 4553224 | 15 | ok |
| R102,R202 | 100k | C25803 | basic | 15748336 | 20 | ok |
| R103 | 7.5k | C23234 | basic | 773344 | 15 | ok |
| R201 | 1M | C22935 | basic | 5318113 | 15 | ok |
| R203,R204,R302,R401,R403,R404,R405 | 10k | C25804 | basic | 53834071 | 45 | ok |
| R205 | 1.5k | C22843 | basic | 1810084 | 15 | ok |
| R206 | 3.3k | C22978 | basic | 4003021 | 15 | ok |
| R207 | 3m 1% | C500615 | extended | 21 | 7 | warn |
| R208,R209 | 10R | C22859 | basic | 4411895 | 20 | ok |
| R210,R211,R212,R213 | 4.7R | C23164 | basic | 439857 | 30 | ok |
| R301 | 33k | C4216 | basic | 1719428 | 15 | ok |
| R402 | 120R | C17437 | basic | 1122486 | 15 | ok |
| R406,R407,R408,R409,R410 | 1k | C21190 | basic | 30889623 | 35 | ok |
| U201 | DRV8701ERGER | C90964 | extended | 2423 | 7 | warn |
| U301 | LMR16006YDDCR | C290195 | extended | 30891 | 7 | warn |
| U401 | STM32G0B1KBT6 | C5270165 | extended | 242 | 7 | warn |
| U402 | SN65HVD230DR | C12084 | preferred | 75288 | 5 | ok |

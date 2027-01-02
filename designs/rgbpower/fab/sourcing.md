# Sourcing gate: rgbpower (pass)

Order size 5 boards. Catalogue snapshot 2026-12-31T11:58 (pcbparts-mcp 5d705b1, basic list 2026-12-31). Live checks override the snapshot when newer.
Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.

15 lines: 0 FAIL, 4 warn.

## Warnings

- **B11,B12,B13** post 20V, SidePost_SMTWE2060MTJ, C2928185 (extended, 5493 in stock): extended part ($3.07 loading fee on Economic)
- **J1** USB-C 6P, USB_C_6P_HH-Y026X, C52711237 (extended, 15107 in stock): extended part ($3.07 loading fee on Economic)
- **J11,J12** battery springs, SideSpring_BAT-03P30H54Y, C56124464 (extended, 800 in stock): extended part ($3.07 loading fee on Economic)
- **U1** CH224A, CH224A_HandSolder, C42459160 (extended, 41846 in stock): extended part ($3.07 loading fee on Economic)

## Assembly estimate (5 boards, parts at the snapshot's unit price)

| | Economic | Standard |
|---|---|---|
| setup | $8.18 | $25.56 |
| stencil | $1.53 | $8.21 |
| loading | $12.28 | $19.89 |
| joints | $0.38 | $0.38 |
| hand solder | $0.00 | $0.00 |
| parts | $7.44 | $7.44 |
| total | $29.80 | $61.47 |
| per board | $5.96 | $12.29 |

13 SMT lines (4 extended, each $3.07 on Economic; Standard loads every line at $1.53), 235 SMT joints, 0 through-hole lines.
Not counted: PCB fab, shipping, lines without a code or price (none), Standard's extra handling and fixture fees.

## All lines

| Refs | Value | Code | Type | Stock | Need | Status |
|---|---|---|---|---|---|---|
| B11,B12,B13 | post 20V | C2928185 | extended | 5493 | 17 | warn |
| C1 | 10u 50V | C13585 | basic | 3758120 | 9 | ok |
| C2 | 100n 50V | C14663 | basic | 49866409 | 20 | ok |
| C3 | 1u 50V | C15849 | basic | 10763508 | 15 | ok |
| D1 | SMBJ20A | C19077575 | preferred | 63653 | 7 | ok |
| D2 | yellow USB | C89811 | preferred | 92122 | 13 | ok |
| J1 | USB-C 6P | C52711237 | extended | 15107 | 7 | warn |
| J11,J12 | battery springs | C56124464 | extended | 800 | 12 | warn |
| R1 | 10k 1% | C25804 | basic | 46853454 | 15 | ok |
| R2 | 120k 1% | C25808 | basic | 996318 | 15 | ok |
| R415 | 27k 1% | C22967 | basic | 704816 | 15 | ok |
| R419 | 22k 1% | C31850 | basic | 2546888 | 15 | ok |
| TP2 | 20V | - | - | - | - | no part |
| TP3 | GND | - | - | - | - | no part |
| U1 | CH224A | C42459160 | extended | 41846 | 7 | warn |

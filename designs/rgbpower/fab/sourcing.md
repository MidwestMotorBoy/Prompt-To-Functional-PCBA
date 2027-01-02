# Sourcing gate: rgbpower (pass)

Order size 5 boards. Catalogue snapshot 2026-12-31T11:58 (pcbparts-mcp 5d705b1, basic list 2026-12-31). Live checks override the snapshot when newer.
Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.

15 lines: 0 FAIL, 4 warn.

## Warnings

- **B1** gold card, SideCard_15x6.4mm, no code: no LCSC code, fitted by hand: our own 15 x 6.4 x 1.6 mm gold-plated card (rgbedge/card), soldered upright against the board's edge
- **J1** USB-C 6P, USB_C_6P_HH-Y026X, C52711237 (extended, 15107 in stock): extended part ($3.07 loading fee on Economic)
- **P11,P12,P13** pin 20V, SidePin_BWCD-L6.5, C2826552 (extended, 6022 in stock): extended part ($3.07 loading fee on Economic)
- **U1** CH224A, CH224A_HandSolder, C42459160 (extended, 41846 in stock): extended part ($3.07 loading fee on Economic)

## Assembly estimate (5 boards, parts at the snapshot's unit price)

| | Economic | Standard |
|---|---|---|
| setup | $8.18 | $25.56 |
| stencil | $1.53 | $8.21 |
| loading | $9.21 | $18.36 |
| joints | $0.31 | $0.31 |
| hand solder | $0.00 | $0.00 |
| parts | $6.08 | $6.08 |
| total | $25.31 | $58.52 |
| per board | $5.06 | $11.70 |

12 SMT lines (3 extended, each $3.07 on Economic; Standard loads every line at $1.53), 195 SMT joints, 0 through-hole lines.
Not counted: PCB fab, shipping, lines without a code or price (none), Standard's extra handling and fixture fees.

## All lines

| Refs | Value | Code | Type | Stock | Need | Status |
|---|---|---|---|---|---|---|
| B1 | gold card | - | - | - | - | warn |
| C1 | 10u 50V | C13585 | basic | 3758120 | 9 | ok |
| C2 | 100n 50V | C14663 | basic | 49866409 | 20 | ok |
| C3 | 1u 50V | C15849 | basic | 10763508 | 15 | ok |
| D1 | SMBJ20A | C19077575 | preferred | 63653 | 7 | ok |
| D2 | yellow USB | C89811 | preferred | 92122 | 13 | ok |
| J1 | USB-C 6P | C52711237 | extended | 15107 | 7 | warn |
| P11,P12,P13 | pin 20V | C2826552 | extended | 6022 | 17 | warn |
| R1 | 10k 1% | C25804 | basic | 46853454 | 15 | ok |
| R2 | 120k 1% | C25808 | basic | 996318 | 15 | ok |
| R415 | 27k 1% | C22967 | basic | 704816 | 15 | ok |
| R419 | 22k 1% | C31850 | basic | 2546888 | 15 | ok |
| TP2 | 20V | - | - | - | - | no part |
| TP3 | GND | - | - | - | - | no part |
| U1 | CH224A | C42459160 | extended | 41846 | 7 | warn |

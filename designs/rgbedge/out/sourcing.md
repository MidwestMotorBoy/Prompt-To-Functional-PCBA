# Sourcing gate: rgbedge (FAIL)

Order size 5 boards. Catalogue snapshot 2026-12-31T11:58 (pcbparts-mcp 5d705b1, basic list 2026-12-31). Live checks override the snapshot when newer.
Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.

21 lines: 6 FAIL, 7 warn.

## Must fix before ordering

- **TP1** pad 4 mm, ContactPad_D2.8mm, no code: no LCSC code
- **TP2** pad 8 mm, ContactPad_D2.8mm, no code: no LCSC code
- **TP3** pad 12 mm, ContactPad_D2.8mm, no code: no LCSC code
- **TP4** pad 16 mm, ContactPad_D2.8mm, no code: no LCSC code
- **TP5** pad 20 mm, ContactPad_D2.8mm, no code: no LCSC code
- **TP6** pad 24 mm, ContactPad_D2.8mm, no code: no LCSC code

## Warnings

- **C1** 4.7u 50V, C_0805_2012Metric, C98192 (extended, 341110 in stock): extended part ($3.07 loading fee on Economic)
- **D1** PESD24VL1BA, D_SOD-323, C2687132 (extended, 51304 in stock): extended part ($3.07 loading fee on Economic)
- **J1** TO LED BOARD, JST_PH_B7B-PH-SM4-TB_1x07-1MP_P2.00mm_Vertical, C495700 (extended, 13788 in stock): extended part ($3.07 loading fee on Economic)
- **P1,P2,P3,P4,P5,P6** pin 4 mm, PogoPin_BWCD-L5.0W2.0H2.5, C2826549 (extended, 61197 in stock): extended part ($3.07 loading fee on Economic)
- **Q1** AO4407A, SOIC-8_3.9x4.9mm_P1.27mm, C2841482 (extended, 115594 in stock): extended part ($3.07 loading fee on Economic)
- **Q2** 2N7002DW, SOT-363_SC-70-6, C83571 (extended, 277860 in stock): extended part ($3.07 loading fee on Economic)
- **Q4** BSS84, SOT-23, C82079 (extended, 132639 in stock): extended part ($3.07 loading fee on Economic)

## Assembly estimate (5 boards, parts at the snapshot's unit price)

| | Economic | Standard |
|---|---|---|
| setup | $8.18 | $25.56 |
| stencil | $1.53 | $8.21 |
| loading | $18.42 | $21.42 |
| joints | $0.40 | $0.40 |
| hand solder | $4.24 | $4.24 |
| parts | $8.46 | $8.46 |
| total | $41.23 | $68.29 |
| per board | $8.25 | $13.66 |

14 SMT lines (6 extended, each $3.07 on Economic; Standard loads every line at $1.53), 250 SMT joints, 1 through-hole lines.
Not counted: PCB fab, shipping, lines without a code or price (none), Standard's extra handling and fixture fees.

## All lines

| Refs | Value | Code | Type | Stock | Need | Status |
|---|---|---|---|---|---|---|
| C1 | 4.7u 50V | C98192 | extended | 341110 | 15 | warn |
| C2 | 100n 50V | C14663 | basic | 49866409 | 20 | ok |
| D1 | PESD24VL1BA | C2687132 | extended | 51304 | 7 | warn |
| J1 | TO LED BOARD | C495700 | extended | 13788 | 7 | warn |
| P1,P2,P3,P4,P5,P6 | pin 4 mm | C2826549 | extended | 61197 | 32 | warn |
| Q1 | AO4407A | C2841482 | extended | 115594 | 7 | warn |
| Q2 | 2N7002DW | C83571 | extended | 277860 | 7 | warn |
| Q3 | BSS138 | C7420339 | preferred | 495921 | 10 | ok |
| Q4 | BSS84 | C82079 | extended | 132639 | 7 | warn |
| R1,R6,R7 | 100k 1% | C25803 | basic | 13844111 | 25 | ok |
| R2 | 470k 1% | C23178 | basic | 982895 | 15 | ok |
| R3 | 1M 1% | C22935 | basic | 4978705 | 15 | ok |
| R4 | 220k 1% | C22961 | basic | 389374 | 15 | ok |
| R5 | 47k 1% | C25819 | basic | 4302903 | 15 | ok |
| R8,R9 | 10k 1% | C25804 | basic | 46853454 | 20 | ok |
| TP1 | pad 4 mm | - | - | - | - | FAIL |
| TP2 | pad 8 mm | - | - | - | - | FAIL |
| TP3 | pad 12 mm | - | - | - | - | FAIL |
| TP4 | pad 16 mm | - | - | - | - | FAIL |
| TP5 | pad 20 mm | - | - | - | - | FAIL |
| TP6 | pad 24 mm | - | - | - | - | FAIL |

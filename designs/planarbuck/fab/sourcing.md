# Sourcing gate: planarbuck (FAIL)

Order size 5 boards. Catalogue snapshot 2026-12-29T12:04 (pcbparts-mcp f5f2420, basic list 2026-12-29). Live checks override the snapshot when newer.
Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.

21 lines: 1 FAIL, 9 warn.

## Must fix before ordering

- **L1** 0.9uH 3T, L_PCB_E14_3T, no code: no LCSC code

## Warnings

- **C1** 100u 35V, CP_Elec_6.3x7.7, C46550467 (extended, 253986 in stock): extended part ($3.07 loading fee on Economic)
- **C10,C11,C12** 47u 16V, C_1210_3225Metric, C5440143 (extended, 105352 in stock): extended part ($3.07 loading fee on Economic)
- **C4,C5** 10u 50V, C_1206_3216Metric, C89632 (extended, 208672 in stock): extended part ($3.07 loading fee on Economic)
  - replacement: C13585 CL31A106KBHNNNE (Samsung Electro-Mechanics), basic, 3563277 in stock, $0.0715
- **F1** 5A 32V, Fuse_1206_3216Metric, C52988553 (extended, 65485 in stock): extended part ($3.07 loading fee on Economic)
- **J1,J2** 8-18V IN, TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal, C474952 (extended, 86795 in stock): extended part ($3.07 loading fee on Economic)
- **J3** EN GND PG, PinHeader_1x03_P2.54mm_Vertical, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **R2** 6.04k, R_0603_1608Metric, C25977 (extended, 53864 in stock): extended part ($3.07 loading fee on Economic)
- **R7** 43.2k, R_0603_1608Metric, C23053 (extended, 64108 in stock): extended part ($3.07 loading fee on Economic)
  - replacement: C23172 0603WAF4302T5E (UNI-ROYAL(Uniroyal Elec)), preferred, 221003 in stock, $0.0016
- **U1** LM61460AANRJRR, VQFN-HR-14_RJR_3.5x4mm, C2864505 (extended, 2673 in stock): sold out at JLC 2 time(s) since 2026-08-31, last on 2026-11-04; extended part ($3.07 loading fee on Economic)

## Assembly estimate (5 boards, parts at the snapshot's unit price)

| | Economic | Standard |
|---|---|---|
| setup | $8.18 | $25.56 |
| stencil | $1.53 | $8.21 |
| loading | $21.49 | $26.01 |
| joints | $0.50 | $0.50 |
| hand solder | $4.15 | $4.15 |
| parts | $22.87 | $22.87 |
| total | $58.72 | $87.30 |
| per board | $11.74 | $17.46 |

17 SMT lines (7 extended, each $3.07 on Economic; Standard loads every line at $1.53), 310 SMT joints, 2 through-hole lines.
Not counted: PCB fab, shipping, lines without a code or price (J3), Standard's extra handling and fixture fees.

## All lines

| Refs | Value | Code | Type | Stock | Need | Status |
|---|---|---|---|---|---|---|
| C1 | 100u 35V | C46550467 | extended | 253986 | 7 | warn |
| C10,C11,C12 | 47u 16V | C5440143 | extended | 105352 | 17 | warn |
| C2,C3 | 100n 50V | C307331 | basic | 24249520 | 22 | ok |
| C4,C5 | 10u 50V | C89632 | extended | 208672 | 20 | warn |
| C6 | 1u 50V | C15849 | basic | 11282651 | 15 | ok |
| C7,C8 | 100n 50V | C14663 | basic | 43695551 | 25 | ok |
| C9 | 10p 50V | C1634 | basic | 1249730 | 15 | ok |
| D1 | SMBJ20A | C19077575 | preferred | 66871 | 7 | ok |
| D2 | red | C2286 | basic | 8634454 | 15 | ok |
| F1 | 5A 32V | C52988553 | extended | 65485 | 7 | warn |
| J1,J2 | 8-18V IN | C474952 | extended | 86795 | 12 | warn |
| J3 | EN GND PG | - | - | - | - | warn |
| L1 | 0.9uH 3T | - | - | - | - | FAIL |
| R1 | 0R | C17168 | basic | 11769060 | 15 | ok |
| R2 | 6.04k | C25977 | extended | 53864 | 15 | warn |
| R3,R5,R6 | 100k | C25803 | basic | 14702952 | 25 | ok |
| R4 | 20k | C4184 | basic | 7756686 | 15 | ok |
| R7 | 43.2k | C23053 | extended | 64108 | 15 | warn |
| R8,R9 | 1k | C21190 | basic | 29053804 | 20 | ok |
| TP1 | SW | - | - | - | - | no part |
| U1 | LM61460AANRJRR | C2864505 | extended | 2673 | 7 | warn |

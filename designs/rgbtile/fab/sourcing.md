# Sourcing gate: rgbtile (pass)

Order size 5 boards. Catalogue snapshot 2026-12-31T11:58 (pcbparts-mcp 5d705b1, basic list 2026-12-31). Live checks override the snapshot when newer.
Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.

45 lines: 0 FAIL, 10 warn.

## Warnings

- **B11,B12,B13,B21,B22,B23,B31,B32,B33,B41,B42,B43** post 20V, SidePost_SMTWE2060MTJ, C2928185 (extended, 5493 in stock): extended part ($3.07 loading fee on Economic)
- **D101,D102,D103,D104,D201,D202,D203,D204,D301,D302,D303,D304,D401,D402,D403,D404** XL-5050RGBC, LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793 (extended, 659155 in stock): extended part ($3.07 loading fee on Economic)
- **J1** USB-C 6P, USB_C_6P_HH-Y026X, C52711237 (extended, 15107 in stock): extended part ($3.07 loading fee on Economic)
- **J11,J12,J21,J22,J31,J32,J41,J42** battery springs, SideSpring_BAT-03P30H54Y, C56124464 (extended, 800 in stock): extended part ($3.07 loading fee on Economic)
- **L1** 4.7u 2.8A, L_Changjiang_FXL0420, C167208 (extended, 195795 in stock): extended part ($3.07 loading fee on Economic)
- **RT1** 100k NTC B4250, R_0402_1005Metric, C95942 (extended, 20186 in stock): extended part ($3.07 loading fee on Economic)
- **U1** AP63205, TSOT-23-6, C2071056 (extended, 31606 in stock): extended part ($3.07 loading fee on Economic)
- **U4** ESP-12F, ESP-12E, C19949064 (extended, 2741 in stock): extended part ($3.07 loading fee on Economic)
- **U5** SN74AHCT1G125, SOT-23-5, C7484 (extended, 47075 in stock): extended part ($3.07 loading fee on Economic)
- **U6** CH224A, SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm, C42459160 (extended, 41846 in stock): extended part ($3.07 loading fee on Economic)

## Assembly estimate (5 boards, parts at the snapshot's unit price)

| | Economic | Standard |
|---|---|---|
| setup | $8.18 | $25.56 |
| stencil | $1.53 | $8.21 |
| loading | $30.70 | $61.20 |
| joints | $3.45 | $3.45 |
| hand solder | $0.00 | $0.00 |
| parts | $44.53 | $44.53 |
| total | $88.39 | $142.95 |
| per board | $17.68 | $28.59 |

40 SMT lines (10 extended, each $3.07 on Economic; Standard loads every line at $1.53), 2155 SMT joints, 0 through-hole lines.
Not counted: PCB fab, shipping, lines without a code or price (none), Standard's extra handling and fixture fees.

## All lines

| Refs | Value | Code | Type | Stock | Need | Status |
|---|---|---|---|---|---|---|
| B11,B12,B13,B21,B22,B23,B31,B32,B33,B41,B42,B43 | post 20V | C2928185 | extended | 5493 | 63 | warn |
| C1 | 10u 50V | C13585 | basic | 3758120 | 9 | ok |
| C10,C12,C4,C5,C6 | 22u 25V | C45783 | basic | 3932771 | 29 | ok |
| C101,C102,C103,C104,C14,C2,C201,C202,C203,C204,C3,C301,C302,C303,C304,C401,C402,C403,C404,C412,C422,C432,C442,C7,C9 | 100n 50V | C14663 | basic | 49866409 | 140 | ok |
| C11,C13,C16,C17 | 1u 50V | C15849 | basic | 10763508 | 30 | ok |
| C15 | 10n 50V | C57112 | basic | 4816232 | 15 | ok |
| C411,C421,C431,C441 | 10u 25V | C15850 | basic | 8913389 | 30 | ok |
| D1 | B5819W | C8598 | basic | 1310061 | 13 | ok |
| D101,D102,D103,D104,D201,D202,D203,D204,D301,D302,D303,D304,D401,D402,D403,D404 | XL-5050RGBC | C22461793 | extended | 659155 | 84 | warn |
| D2 | SMAJ20A | C41376408 | preferred | 2283 | 7 | ok |
| D3,D41,D42,D43,D44,D51,D52,D53,D54 | 1N4148WS | C2128 | basic | 3217371 | 57 | ok |
| J1 | USB-C 6P | C52711237 | extended | 15107 | 7 | warn |
| J11,J12,J21,J22,J31,J32,J41,J42 | battery springs | C56124464 | extended | 800 | 42 | warn |
| L1 | 4.7u 2.8A | C167208 | extended | 195795 | 7 | warn |
| Q1,Q2,Q3,Q4,Q6 | HL3407A | C28646269 | preferred | 35431 | 29 | ok |
| Q41,Q42,Q43,Q44,Q5,Q61,Q62,Q63,Q64 | MMBT3904 | C20526 | basic | 2907616 | 50 | ok |
| Q51,Q52,Q53,Q54,Q7 | MMBT3906 | C7420354 | preferred | 372858 | 30 | ok |
| R1,R18,R22,R414,R424,R434,R444,R9 | 100k 1% | C25803 | basic | 13844111 | 50 | ok |
| R10,R23 | 100R 1% | C22775 | basic | 12635992 | 20 | ok |
| R11,R2,R412,R422,R432,R442,R5,R8 | 10k 1% | C25804 | basic | 46853454 | 50 | ok |
| R13,R418,R428,R438,R448 | 4.7k 1% | C23162 | basic | 19321178 | 35 | ok |
| R14 | 1k 1% | C21190 | basic | 29062547 | 15 | ok |
| R15 | 1M 1% | C22935 | basic | 4978705 | 15 | ok |
| R16 | 10k 1% | C25744 | basic | 33557068 | 20 | ok |
| R17 | 120k 1% | C25808 | basic | 996318 | 15 | ok |
| R19 | 18k 1% | C25810 | basic | 742142 | 15 | ok |
| R20,R415,R425,R435,R445 | 27k 1% | C22967 | basic | 704816 | 35 | ok |
| R21 | 220k 1% | C22961 | basic | 389374 | 15 | ok |
| R411,R421,R431,R441 | 33k 1% | C4216 | basic | 1618237 | 30 | ok |
| R413,R423,R433,R443 | 470k 1% | C23178 | basic | 982895 | 30 | ok |
| R416,R426,R436,R446 | 3.9k 1% | C23018 | basic | 628721 | 30 | ok |
| R417,R427,R437,R447 | 62k 1% | C23221 | preferred | 249040 | 30 | ok |
| R6,R7 | 470R 1% | C23179 | basic | 3793355 | 20 | ok |
| RT1 | 100k NTC B4250 | C95942 | extended | 20186 | 7 | warn |
| SW1 | BUTTON | C720477 | basic | 1089656 | 9 | ok |
| TP1 | 5V | - | - | - | - | no part |
| TP2 | 20V IN | - | - | - | - | no part |
| TP3 | 3V3 | - | - | - | - | no part |
| TP4 | GND | - | - | - | - | no part |
| TP5 | LED DATA | - | - | - | - | no part |
| U1 | AP63205 | C2071056 | extended | 31606 | 7 | warn |
| U3 | AMS1117-3.3 | C6186 | basic | 700046 | 5 | ok |
| U4 | ESP-12F | C19949064 | extended | 2741 | 7 | warn |
| U5 | SN74AHCT1G125 | C7484 | extended | 47075 | 7 | warn |
| U6 | CH224A | C42459160 | extended | 41846 | 7 | warn |

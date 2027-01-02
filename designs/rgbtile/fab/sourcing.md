# Sourcing gate: rgbtile (pass)

Order size 5 boards. Catalogue snapshot 2026-12-31T11:58 (pcbparts-mcp 5d705b1, basic list 2026-12-31). Live checks override the snapshot when newer.
Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.

49 lines: 0 FAIL, 10 warn.

## Warnings

- **D101,D102,D103,D104,D201,D202,D203,D204,D301,D302,D303,D304,D401,D402,D403,D404** TZ-5050S2RGB, LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C26167850 (extended, 68657 in stock): extended part ($3.07 loading fee on Economic)
- **J1** USB-C 6P, USB_C_6P_HH-Y026X, C52711237 (extended, 15107 in stock): extended part ($3.07 loading fee on Economic)
- **J11,J21,J31,J41** side plug 6P, SidePlug_10120045-600LF, no code: no LCSC code, fitted by hand: Owner's choice 2027-01-01: saves about 20 % of the set and needs no yes from JLCPCB for parts over the edge. Buy from Digi-Key. The printed guide rgbedge/mech/plug_jig.py sets its place
- **L1** 10u 1.6A, L_Changjiang_FXL0420, C177242 (extended, 148508 in stock): extended part ($3.07 loading fee on Economic)
- **RT1** 100k NTC B4250, R_0402_1005Metric, C95942 (extended, 20186 in stock): extended part ($3.07 loading fee on Economic)
- **SW1** BUTTON, SW_TS24CA, C393942 (extended, 434774 in stock): extended part ($3.07 loading fee on Economic)
- **U1** TPS54202, TSOT-23-6, C191884 (extended, 161536 in stock): sold out at JLC 1 time(s) since 2026-09-02, last on 2026-12-11; extended part ($3.07 loading fee on Economic)
- **U3** ME6118A33, SOT-223-3_TabPin2, C151063 (extended, 14172 in stock): extended part ($3.07 loading fee on Economic)
- **U4** ESP-12F, ESP-12F_NarrowLands, C19949064 (extended, 2741 in stock): extended part ($3.07 loading fee on Economic)
- **U6** CH224A, SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm, C42459160 (extended, 41846 in stock): extended part ($3.07 loading fee on Economic)

## Assembly estimate (5 boards, parts at the snapshot's unit price)

| | Economic | Standard |
|---|---|---|
| setup | $8.18 | $25.56 |
| stencil | $1.53 | $8.21 |
| loading | $27.63 | $61.20 |
| joints | $3.21 | $3.21 |
| hand solder | $0.00 | $0.00 |
| parts | $31.12 | $31.12 |
| total | $71.67 | $129.30 |
| per board | $14.33 | $25.86 |

40 SMT lines (9 extended, each $3.07 on Economic; Standard loads every line at $1.53), 2005 SMT joints, 0 through-hole lines.
Not counted: PCB fab, shipping, lines without a code or price (none), Standard's extra handling and fixture fees.

## All lines

| Refs | Value | Code | Type | Stock | Need | Status |
|---|---|---|---|---|---|---|
| C1 | 10u 50V | C13585 | basic | 3758120 | 9 | ok |
| C10,C12,C4,C5,C6 | 22u 25V | C45783 | basic | 3932771 | 29 | ok |
| C101,C102,C103,C104,C14,C2,C201,C202,C203,C204,C3,C301,C302,C303,C304,C401,C402,C403,C404,C412,C422,C432,C442,C7 | 100n 50V | C14663 | basic | 49866409 | 135 | ok |
| C11,C13,C16,C17 | 1u 50V | C15849 | basic | 10763508 | 30 | ok |
| C15 | 10n 50V | C57112 | basic | 4816232 | 15 | ok |
| C18 | 220p 50V | C1603 | basic | 904699 | 15 | ok |
| C411,C421,C431,C441 | 10u 25V | C15850 | basic | 8913389 | 30 | ok |
| D1 | B5819W | C8598 | basic | 1310061 | 13 | ok |
| D10,D11 | SM4007PL | C64898 | basic | 2438288 | 20 | ok |
| D101,D102,D103,D104,D201,D202,D203,D204,D301,D302,D303,D304,D401,D402,D403,D404 | TZ-5050S2RGB | C26167850 | extended | 68657 | 84 | warn |
| D2 | SMAJ20A | C41376408 | preferred | 2283 | 7 | ok |
| D3,D41,D42,D43,D44,D51,D52,D53,D54 | 1N4148WS | C2128 | basic | 3217371 | 57 | ok |
| D4 | SMAJ5.0A | C19077523 | preferred | 65989 | 9 | ok |
| J1 | USB-C 6P | C52711237 | extended | 15107 | 7 | warn |
| J11,J21,J31,J41 | side plug 6P | - | - | - | - | warn |
| L1 | 10u 1.6A | C177242 | extended | 148508 | 7 | warn |
| Q1,Q2,Q3,Q4,Q6 | HL3407A | C28646269 | preferred | 35431 | 29 | ok |
| Q41,Q42,Q43,Q44,Q5,Q61,Q62,Q63,Q64 | MMBT3904 | C20526 | basic | 2907616 | 50 | ok |
| Q51,Q52,Q53,Q54,Q7 | MMBT3906 | C7420354 | preferred | 372858 | 30 | ok |
| R1,R18,R22,R414,R424,R434,R444 | 100k 1% | C25803 | basic | 13844111 | 45 | ok |
| R10,R23 | 100R 1% | C22775 | basic | 12635992 | 20 | ok |
| R11,R15,R2,R24,R412,R422,R432,R442,R5,R8,R9 | 10k 1% | C25804 | basic | 46853454 | 65 | ok |
| R13,R27,R418,R428,R438,R448 | 4.7k 1% | C23162 | basic | 19321178 | 40 | ok |
| R14,R25,R26 | 1k 1% | C21190 | basic | 29062547 | 25 | ok |
| R16 | 10k 1% | C25744 | basic | 33557068 | 20 | ok |
| R17 | 120k 1% | C25808 | basic | 996318 | 15 | ok |
| R19 | 18k 1% | C25810 | basic | 742142 | 15 | ok |
| R20,R28,R415,R425,R435,R445 | 27k 1% | C22967 | basic | 704816 | 40 | ok |
| R21 | 220k 1% | C22961 | basic | 389374 | 15 | ok |
| R29 | 0R | C21189 | basic | 16412995 | 15 | ok |
| R411,R421,R431,R441 | 33k 1% | C4216 | basic | 1618237 | 30 | ok |
| R413,R423,R433,R443 | 470k 1% | C23178 | basic | 982895 | 30 | ok |
| R416,R426,R436,R446 | 3.9k 1% | C23018 | basic | 628721 | 30 | ok |
| R417,R427,R437,R447 | 62k 1% | C23221 | preferred | 249040 | 30 | ok |
| R6,R7 | 470R 1% | C23179 | basic | 3793355 | 20 | ok |
| RT1 | 100k NTC B4250 | C95942 | extended | 20186 | 7 | warn |
| SW1 | BUTTON | C393942 | extended | 434774 | 7 | warn |
| TP1 | 4V | - | - | - | - | no part |
| TP2 | 20V IN | - | - | - | - | no part |
| TP3 | 3V3 | - | - | - | - | no part |
| TP4 | GND | - | - | - | - | no part |
| TP5 | LED DATA | - | - | - | - | no part |
| TP6 | 4V OUT | - | - | - | - | no part |
| TP7 | LED OUT | - | - | - | - | no part |
| TP8 | GND OUT | - | - | - | - | no part |
| U1 | TPS54202 | C191884 | extended | 161536 | 7 | warn |
| U3 | ME6118A33 | C151063 | extended | 14172 | 7 | warn |
| U4 | ESP-12F | C19949064 | extended | 2741 | 7 | warn |
| U6 | CH224A | C42459160 | extended | 41846 | 7 | warn |

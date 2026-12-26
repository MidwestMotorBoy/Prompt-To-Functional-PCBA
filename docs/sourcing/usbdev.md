# Sourcing gate: usbdev (FAIL)

Order size 5 boards. Catalogue snapshot 2026-12-26T12:00 (pcbparts-mcp 686a17f, basic list 2026-12-26). Live checks override the snapshot when newer.
Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.

30 lines: 4 FAIL, 13 warn.

## Must fix before ordering

- **F101** PTC 0.5A, Fuse_0805_2012Metric, no code: no LCSC code
- **SW301** BOOTSEL, SW_SPST_PTS810, no code: no LCSC code
- **SW302** RESET, SW_SPST_PTS810, no code: no LCSC code
- **Y201** 12MHz 10pF, Crystal_SMD_3225-4Pin_3.2x2.5mm, no code: no LCSC code

## Warnings

- **D102** green, LED_0603_1608Metric, C965804 (extended, 3911594 in stock): extended part ($3.07 loading fee on Economic)
- **D301** WS2812B-2020, LED_WS2812B-2020_PLCC4_2.0x2.0mm, C52917434 (extended, 756430 in stock): extended part ($3.07 loading fee on Economic)
- **D302** blue, LED_0603_1608Metric, C965807 (extended, 2092909 in stock): extended part ($3.07 loading fee on Economic)
- **J101** USB-C 16P, USB_C_Receptacle_HRO_TYPE-C-31-M-12, C165948 (extended, 190322 in stock): extended part ($3.07 loading fee on Economic)
- **J301** GP0-GP11, PinHeader_1x14_P2.54mm_Vertical, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J302** PWR ADC GP16-21, PinHeader_1x14_P2.54mm_Vertical, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J303** SWD, PinHeader_1x03_P2.54mm_Vertical, no code: no LCSC code: through-hole part to source, hand-fit or consign
- **J304** Qwiic, JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal, C160404 (extended, 71097 in stock): extended part ($3.07 loading fee on Economic)
- **R202,R203** 27R, R_0402_1005Metric, C25100 (extended, 309792 in stock): extended part ($3.07 loading fee on Economic)
- **U101** USBLC6-2SC6, SOT-23-6, C7519 (extended, 29069 in stock): extended part ($3.07 loading fee on Economic)
- **U102** AP7361C-33E, SOT-223-3_TabPin2, C500795 (extended, 981 in stock): sold out at JLC 2 time(s) since 2026-08-28, last on 2026-12-10; extended part ($3.07 loading fee on Economic)
- **U201** RP2040, QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm, C2040 (extended, 95250 in stock): extended part ($3.07 loading fee on Economic)
- **U301** SHT40-AD1B, Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad, C2909890 (extended, 5974 in stock): extended part ($3.07 loading fee on Economic)

## Assembly estimate (5 boards, parts at the snapshot's unit price)

| | Economic | Standard |
|---|---|---|
| setup | $8.18 | $25.56 |
| stencil | $1.53 | $8.21 |
| loading | $27.63 | $33.66 |
| joints | $1.40 | $1.40 |
| hand solder | $6.53 | $6.53 |
| parts | $44.14 | $44.14 |
| total | $89.41 | $119.50 |
| per board | $17.88 | $23.90 |

22 SMT lines (9 extended, each $3.07 on Economic; Standard loads every line at $1.53), 875 SMT joints, 4 through-hole lines.
Not counted: PCB fab, shipping, lines without a code or price (J301, J302, J303), Standard's extra handling and fixture fees.

## All lines

| Refs | Value | Code | Type | Stock | Need | Status |
|---|---|---|---|---|---|---|
| C101,C201,C202,C203,C204,C205,C206,C207,C208,C209,C214,C217,C301,C302 | 100n 16V | C1525 | basic | 41976723 | 85 | ok |
| C102,C103 | 10u 25V | C15850 | basic | 9433030 | 20 | ok |
| C210,C211 | 1u 25V | C52923 | basic | 11774544 | 20 | ok |
| C212 | 10u 10V | C19702 | basic | 8223119 | 15 | ok |
| C213 | 2.2u 10V | C23630 | basic | 2274223 | 15 | ok |
| C215,C216 | 15p 50V | C1548 | basic | 1525420 | 20 | ok |
| D101 | B5819W | C8598 | basic | 1398402 | 13 | ok |
| D102 | green | C965804 | extended | 3911594 | 7 | warn |
| D301 | WS2812B-2020 | C52917434 | extended | 756430 | 7 | warn |
| D302 | blue | C965807 | extended | 2092909 | 7 | warn |
| F101 | PTC 0.5A | - | - | - | - | FAIL |
| J101 | USB-C 16P | C165948 | extended | 190322 | 7 | warn |
| J301 | GP0-GP11 | - | - | - | - | warn |
| J302 | PWR ADC GP16-21 | - | - | - | - | warn |
| J303 | SWD | - | - | - | - | warn |
| J304 | Qwiic | C160404 | extended | 71097 | 7 | warn |
| R101,R102 | 5.1k | C25905 | basic | 8417212 | 25 | ok |
| R103,R204,R206,R304 | 1k | C11702 | basic | 19245389 | 30 | ok |
| R201 | 200R | C25087 | basic | 1667331 | 15 | ok |
| R202,R203 | 27R | C25100 | extended | 309792 | 20 | warn |
| R205,R303 | 10k | C25744 | basic | 36426029 | 25 | ok |
| R301,R302 | 2.2k | C25879 | basic | 4794855 | 20 | ok |
| SW301 | BOOTSEL | - | - | - | - | FAIL |
| SW302 | RESET | - | - | - | - | FAIL |
| U101 | USBLC6-2SC6 | C7519 | extended | 29069 | 7 | warn |
| U102 | AP7361C-33E | C500795 | extended | 981 | 7 | warn |
| U201 | RP2040 | C2040 | extended | 95250 | 7 | warn |
| U202 | W25Q128JVSIQ | C97521 | basic | 70386 | 5 | ok |
| U301 | SHT40-AD1B | C2909890 | extended | 5974 | 7 | warn |
| Y201 | 12MHz 10pF | - | - | - | - | FAIL |

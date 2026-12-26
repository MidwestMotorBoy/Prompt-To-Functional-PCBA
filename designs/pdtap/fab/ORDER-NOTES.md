# Order notes: pdtap

Made 2026-12-10 by tools/fab/make_fab.sh from board file pdtap.kicad_pcb, sha256 3a273ba97438d0b0.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

> **Out of date since 2026-12-26:** R101 moved from 0603 to 1206 (0.28 W at 20 V) and D101 from an SMAJ20A (SMA)
> to a TVS2200 (WSON-6); see `top.py`. The board file and this package still have the old parts. Swap the footprint on the board, re-route it and make the whole set again
> before ordering.

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: silk_over_copper 72, lib_footprint_issues 60, silk_overlap 59, silk_edge_clearance 4.
- Board pads against the code netlist: 0 differences.

## Files

- `pdtap-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `pdtap-bom.csv`: 31 lines, 59 parts fitted.
- `pdtap-cpl.csv`: placement, top side. Rotations are KiCad's and have NOT been checked against JLC's preview: check every part there, diodes, the TVSs, the USB-C connector and the FETs first.

## Not fitted

R103 (DNP 24k)

## Parts with no LCSC number yet (source or consign before ordering)

- J301: 5V OUT, MKDS 1,5/2-5,08
- J401: SWD, 2.54 mm header 1x5
- J402: I2C+UART, 2.54 mm header 1x6
- L201: 10u 5A, SRP7028A-100M
- R202: 13.3k, 0603WAF1332T5E
- SW401: BTN, B3U-1000P-B
- TH301: 10k B3950, 10k NTC 0603 B3950

## Parts with no position row (through-hole or excluded: fit by hand or check)

none

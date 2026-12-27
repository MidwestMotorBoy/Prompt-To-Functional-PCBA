# Order notes: pdtap

Made 2026-12-26 by tools/fab/make_fab.sh from board file pdtap.kicad_pcb, sha256 dca204638e10f205.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

> **Out of date since 2026-12-26:** R101 moved from 0603 to 1206 (0.28 W at 20 V) and D101 from an SMAJ20A (SMA)
> to a TVS2200 (WSON-6); see `top.py`. The board file and this package still have the old parts. Swap the footprint on the board, re-route it and make the whole set again
> before ordering.

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: silk_over_copper 72, lib_footprint_issues 60, silk_overlap 59.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side (project rule: top only): none.

## Files

- `pdtap-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `pdtap-bom.csv`: 31 lines, 59 parts fitted.
- `pdtap-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `pdtap-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- D101 (D_SMA, C114005): flag, KiCad 180, CPL 180. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D301 (D_SMA, C35521): flag, KiCad 180, CPL 180. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D401 (LED_0603_1608Metric, C72043): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D402 (LED_0603_1608Metric, C2286): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- J101 (USB_C_Receptacle_HRO_TYPE-C-31-M-12, C165948): flag, KiCad -90, CPL -90. rule ^USB_C_Receptacle_HRO_TYPE-C-31-M-12: usually +180 deg; HRO TYPE-C-31-M-12 model usually shows turned 180
- Q301 (VSON-8_3.3x3.3mm_P0.65mm_NexFET, C111356): flag, KiCad 180, CPL 180. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- Q302 (SOT-23, C8545): flag, KiCad 0, CPL 0. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- SW401 (SW_SPST_B3U-1000P-B, no LCSC #): flag, KiCad 0, CPL 0. rule ^SW_SPST_B3U: usually +90 deg; Omron B3U: often shown turned 90
- U101 (SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm, C970725): flag, KiCad 0, CPL 0. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad
- U201 (SOT-23-6, C311983): flag, KiCad 180, CPL 180. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U301 (SOT-23-5, C192764): flag, KiCad 0, CPL 0. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U401 (SOT-23-5, C51118): flag, KiCad 0, CPL 0. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U402 (TSSOP-20_4.4x6.5mm_P0.65mm, C724040): flag, KiCad 0, CPL 0. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad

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

## Gerber DFM gate (offline, on the uploaded zip): pass

Rules: `tools/fab/jlc_rules.json` stack-up `jlc_6l_2oz`. Positions are KiCad board coordinates in mm. This is not JLC's own DFM check; their upload page stays the final word.

| Check | Result |
|---|---|
| layers | pass |
| outline | pass |
| extents | pass |
| edge | pass |
| clearance | warn |
| drill | pass |
| ring | warn |
| paste | warn |
| silk | warn |

Board 58.00 x 36.00 mm, 6 copper layers, 123 holes, smallest drill 0.30 mm.
Large pads, paste cover: Q301.5, net 5V_SW 5.5 mm2 52 %, 2 via(s); D101.1, net VBUS 4.5 mm2 100 %; D101.2, net GND 4.5 mm2 100 %, 1 via(s); L201.1, net SW 10.3 mm2 100 %; L201.2, net 5V 10.3 mm2 100 %, 2 via(s); D301.1, net 5V_OUT 4.5 mm2 100 %, 2 via(s); D301.2, net GND 4.5 mm2 100 %, 1 via(s).

- warn clearance (top copper): 0.140 mm between Q301.3, net 5V_OUT and Q301.4, net SW_GATE at (146.04, 119.37)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J101.SH, net GND) at (107.33, 113.68)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J101.SH, net GND) at (107.33, 122.32)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J101.SH, net GND) at (103.15, 113.68)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J101.SH, net GND) at (103.15, 122.32)
- warn paste (top paste): D101.2, net GND: 100 % paste over a 4.4 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (108.00, 126.00)
- warn paste (top paste): L201.2, net 5V: 100 % paste over a 10.3 mm2 pad with 2 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (130.53, 118.00)
- warn paste (top paste): D301.1, net 5V_OUT: 100 % paste over a 4.4 mm2 pad with 2 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (152.60, 126.00)
- warn paste (top paste): D301.2, net GND: 100 % paste over a 4.4 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (148.60, 126.00)
- warn silk (top silk): 735 top silk strokes run onto mask openings (13.21 mm2 in all); JLC clips silk off pads, so check refs and polarity marks are still readable at (130.38, 118.33)

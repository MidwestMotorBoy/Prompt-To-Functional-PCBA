# Order notes: kvm

Made 2026-12-27 by tools/fab/make_fab.sh from board file kvm.kicad_pcb, sha256 d70a6f4f19eef5a3.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 199, via_dangling 4, silk_edge_clearance 2, track_dangling 1.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side (project rule: top only): none.

## Files

- `kvm-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `kvm-bom.csv`: 59 lines, 253 parts fitted.
- `kvm-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `kvm-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- C101 (CP_Elec_6.3x7.7, C72477): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C411 (CP_Elec_6.3x5.4, C37308): flag, KiCad -90, CPL -90. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C421 (CP_Elec_6.3x5.4, C37308): flag, KiCad -90, CPL -90. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C431 (CP_Elec_6.3x5.4, C37308): flag, KiCad -90, CPL -90. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C441 (CP_Elec_6.3x5.4, C37308): flag, KiCad -90, CPL -90. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- D101 (D_SMB, C83846): flag, KiCad 90, CPL 90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D102 (LED_0603_1608Metric, C965804): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D601 (LED_0603_1608Metric, C965807): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D602 (LED_0603_1608Metric, C965807): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- J301 (USB_C_Receptacle_Molex_105450-0101, C134092): flag, KiCad 180, CPL 180. rule ^USB_C_Receptacle: usually +0 deg; USB-C: check the shell legs land on their slots and the opening faces the edge
- J302 (USB_C_Receptacle_Molex_105450-0101, C134092): flag, KiCad 180, CPL 180. rule ^USB_C_Receptacle: usually +0 deg; USB-C: check the shell legs land on their slots and the opening faces the edge
- J401 (USB_C_Receptacle_Molex_105450-0101, C134092): flag, KiCad 0, CPL 0. rule ^USB_C_Receptacle: usually +0 deg; USB-C: check the shell legs land on their slots and the opening faces the edge
- J402 (USB_C_Receptacle_Molex_105450-0101, C134092): flag, KiCad 0, CPL 0. rule ^USB_C_Receptacle: usually +0 deg; USB-C: check the shell legs land on their slots and the opening faces the edge
- J403 (USB_C_Receptacle_Molex_105450-0101, C134092): flag, KiCad 0, CPL 0. rule ^USB_C_Receptacle: usually +0 deg; USB-C: check the shell legs land on their slots and the opening faces the edge
- J404 (USB_C_Receptacle_Molex_105450-0101, C134092): flag, KiCad 0, CPL 0. rule ^USB_C_Receptacle: usually +0 deg; USB-C: check the shell legs land on their slots and the opening faces the edge
- Q101 (SOIC-8_3.9x4.9mm_P1.27mm, C16072): flag, KiCad 90, CPL 90. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad
- Q411 (SOT-23, C15127): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q421 (SOT-23, C15127): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q431 (SOT-23, C15127): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q441 (SOT-23, C15127): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- U102 (SOT-23-6, C90061): flag, KiCad 180, CPL 180. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U103 (SOT-223-3_TabPin2, C500795): flag, KiCad 0, CPL 0. rule ^SOT-223: usually +180 deg
- U201 (QFN-64-1EP_9x9mm_P0.5mm_EP6x6mm_ThermalVias, C544686): flag, KiCad 0, CPL 0. rule ^(.*_)?QFN-: usually -90 deg; QFN: often 90 deg from KiCad; check pin 1 dot
- U311 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad -90, CPL -90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U312 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad -90, CPL -90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U313 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad -90, CPL -90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U321 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad -90, CPL -90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U322 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad -90, CPL -90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U323 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad -90, CPL -90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U401 (VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm_ThermalVias, C140303): flag, KiCad -90, CPL -90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U402 (VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm_ThermalVias, C140303): flag, KiCad -90, CPL -90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U411 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U412 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U413 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U421 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U422 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U423 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U431 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U432 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U433 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U441 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U442 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U443 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U505 (SOT-23-5, C129581): flag, KiCad 0, CPL 0. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U511 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U512 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U513 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U521 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U522 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U523 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U531 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U532 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U533 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U601 (TSSOP-20_4.4x6.5mm_P0.65mm, C529330): flag, KiCad 0, CPL 0. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad

## Not fitted

none

## Parts with no LCSC number yet (source or consign before ordering)

- J601: SWD, 2.54 mm header 1x5
- J602: REMOTE, 2.54 mm header 1x2
- JP601: PC 2, solder jumper
- TP601: 12V, bare copper
- TP602: 5V, bare copper
- TP603: 3V3, bare copper
- TP604: 1V1, bare copper
- TP605: GRST, bare copper
- TP606: HDMI_SEL, bare copper
- TP607: USB_SEL, bare copper
- TP608,TP609: GND, bare copper

## Parts with no position row (through-hole or excluded: fit by hand or check)

JP601, TP601, TP602, TP603, TP604, TP605, TP606, TP607, TP608, TP609

## Gerber DFM gate (offline, on the uploaded zip): pass

Rules: `tools/fab/jlc_rules.json` stack-up `jlc_6l_2oz`. Positions are KiCad board coordinates in mm. This is not JLC's own DFM check; their upload page stays the final word.

| Check | Result |
|---|---|
| layers | pass |
| outline | pass |
| extents | warn |
| edge | pass |
| clearance | warn |
| drill | warn |
| ring | pass |
| paste | warn |
| silk | pass |

Board 116.00 x 74.00 mm, 6 copper layers, 955 holes, smallest drill 0.20 mm.
Large pads, paste cover: C431.1, net P3_VBUS 5.5 mm2 100 %; C431.2, net GND 5.5 mm2 100 %, 1 via(s); C411.1, net P1_VBUS 5.5 mm2 100 %; C411.2, net GND 5.5 mm2 100 %, 1 via(s); C421.1, net P2_VBUS 5.5 mm2 100 %; C421.2, net GND 5.5 mm2 100 %, 1 via(s); L101.1, net SW5 16.8 mm2 100 %; L101.2, net 5V 16.8 mm2 100 %, 6 via(s); U103.2, net GND 7.4 mm2 100 %, 1 via(s); C441.1, net P4_VBUS 5.5 mm2 100 %; C441.2, net GND 5.5 mm2 100 %, 1 via(s); C101.1, net 12V 5.5 mm2 100 %; C101.2, net GND 5.5 mm2 100 %, 1 via(s); D101.1, net 12V 5.7 mm2 100 %; D101.2, net GND 5.7 mm2 100 %, 1 via(s).

- warn extents (top silk): top silk: 1.27 mm2 outside the board, 0.76 mm past the edge (J101) at (203.00, 99.35)
- warn clearance (top copper): 0.130 mm between net U2_RX1P and net U2_RX1N at (193.63, 106.83)
- warn clearance (top copper): 0.130 mm between net U1_TX2N and net U1_TX2P at (175.45, 106.83)
- warn clearance (top copper): 0.130 mm between net U1_DP and net U1_CC2 at (176.95, 106.83)
- warn clearance (top copper): 0.130 mm between net U2_DP and net U2_DN at (191.05, 106.83)
- warn clearance (top copper): 0.130 mm between net P4_DP and net P4_CC2 at (195.75, 167.18)
- warn clearance (top copper): 0.130 mm between net P4_DP and net P4_DN at (195.75, 167.18)
- warn clearance (top copper): 0.130 mm between net P1_RX1P and net P1_RX1N at (139.17, 167.18)
- warn clearance (top copper): 0.130 mm between net P4_TX2P and net P4_TX2N at (197.83, 167.18)
- warn clearance (top copper): 0.130 mm between net U2_CC2 and net U2_DP at (190.47, 106.83)
- warn clearance (top copper): 0.130 mm between net P1_DP and net P1_CC2 at (141.75, 167.18)
- warn clearance (top copper): 0.130 mm between net P1_DP and net P1_DN at (141.75, 167.18)
- warn clearance (top copper): 0.130 mm between net P1_TX2P and net P1_TX2N at (143.83, 167.18)
- warn clearance (bottom copper): 0.130 mm between net U2_RX1P and net U2_RX1N at (193.63, 106.83)
- warn clearance (bottom copper): 0.130 mm between net U1_TX2N and net U1_TX2P at (175.45, 106.83)
- warn clearance (bottom copper): 0.130 mm between net U1_DP and net U1_CC2 at (176.95, 106.83)
- warn clearance (bottom copper): 0.130 mm between net U2_DP and net U2_DN at (191.05, 106.83)
- warn clearance (bottom copper): 0.130 mm between net P4_DP and net P4_DN at (195.75, 167.18)
- warn clearance (bottom copper): 0.130 mm between net P4_DP and net P4_CC2 at (195.75, 167.18)
- warn clearance (bottom copper): 0.130 mm between net P1_RX1P and net P1_RX1N at (139.17, 167.18)
- warn clearance (bottom copper): 0.130 mm between net P4_TX2P and net P4_TX2N at (197.83, 167.18)
- warn clearance (bottom copper): 0.130 mm between net U2_CC2 and net U2_DP at (190.47, 106.83)
- warn clearance (bottom copper): 0.130 mm between net P1_DP and net P1_DN at (141.75, 167.18)
- warn clearance (bottom copper): 0.130 mm between net P1_DP and net P1_CC2 at (141.75, 167.18)
- warn clearance (bottom copper): 0.130 mm between net P1_TX2P and net P1_TX2N at (143.83, 167.18)
- warn clearance (inner_2 copper): 0.130 mm between net U2_RX1P and net U2_RX1N at (193.63, 106.83)
- warn clearance (inner_2 copper): 0.130 mm between net U1_TX2N and net U1_TX2P at (175.45, 106.83)
- warn clearance (inner_2 copper): 0.130 mm between net U1_DP and net U1_CC2 at (176.95, 106.83)
- warn clearance (inner_2 copper): 0.130 mm between net U2_DP and net U2_DN at (191.05, 106.83)
- warn clearance (inner_2 copper): 0.130 mm between net P4_DP and net P4_DN at (195.75, 167.18)
- warn clearance (inner_2 copper): 0.130 mm between net P4_DP and net P4_CC2 at (195.75, 167.18)
- warn clearance (inner_2 copper): 0.130 mm between net P1_RX1P and net P1_RX1N at (139.17, 167.18)
- warn clearance (inner_2 copper): 0.130 mm between net P4_TX2P and net P4_TX2N at (197.83, 167.18)
- warn clearance (inner_2 copper): 0.130 mm between net U2_CC2 and net U2_DP at (190.47, 106.83)
- warn clearance (inner_2 copper): 0.130 mm between net P1_DP and net P1_DN at (141.75, 167.18)
- warn clearance (inner_2 copper): 0.130 mm between net P1_DP and net P1_CC2 at (141.75, 167.18)
- warn clearance (inner_2 copper): 0.130 mm between net P1_TX2P and net P1_TX2N at (143.83, 167.18)
- warn clearance (inner_3 copper): 0.130 mm between net U2_RX1P and net U2_RX1N at (193.63, 106.83)
- warn clearance (inner_3 copper): 0.130 mm between net U1_TX2N and net U1_TX2P at (175.45, 106.83)
- warn clearance (inner_3 copper): 0.130 mm between net U1_DP and net U1_CC2 at (176.95, 106.83)
- warn clearance (inner_3 copper): 0.130 mm between net U2_DP and net U2_DN at (191.05, 106.83)
- warn clearance (inner_3 copper): 0.130 mm between net P4_DP and net P4_CC2 at (195.75, 167.18)
- warn clearance (inner_3 copper): 0.130 mm between net P4_DP and net P4_DN at (195.75, 167.18)
- warn clearance (inner_3 copper): 0.130 mm between net P1_RX1P and net P1_RX1N at (139.17, 167.18)
- warn clearance (inner_3 copper): 0.130 mm between net P4_TX2P and net P4_TX2N at (197.83, 167.18)
- warn clearance (inner_3 copper): 0.130 mm between net U2_CC2 and net U2_DP at (190.47, 106.83)
- warn clearance (inner_3 copper): 0.130 mm between net P1_DP and net P1_DN at (141.75, 167.18)
- warn clearance (inner_3 copper): 0.130 mm between net P1_DP and net P1_CC2 at (141.75, 167.18)
- warn clearance (inner_3 copper): 0.130 mm between net P1_TX2P and net P1_TX2N at (143.83, 167.18)
- warn clearance (inner_1 copper): 0.130 mm between net U2_RX1P and net U2_RX1N at (193.63, 106.83)
- warn clearance (inner_1 copper): 0.130 mm between net U1_TX2N and net U1_TX2P at (175.45, 106.83)
- warn clearance (inner_1 copper): 0.130 mm between net U1_DP and net U1_CC2 at (176.95, 106.83)
- warn clearance (inner_1 copper): 0.130 mm between net U2_DP and net U2_DN at (191.05, 106.83)
- warn clearance (inner_1 copper): 0.130 mm between net P4_DP and net P4_DN at (195.75, 167.18)
- warn clearance (inner_1 copper): 0.130 mm between net P4_DP and net P4_CC2 at (195.75, 167.18)
- warn clearance (inner_1 copper): 0.130 mm between net P1_RX1P and net P1_RX1N at (139.17, 167.18)
- warn clearance (inner_1 copper): 0.130 mm between net P4_TX2P and net P4_TX2N at (197.83, 167.18)
- warn clearance (inner_1 copper): 0.130 mm between net U2_CC2 and net U2_DP at (190.47, 106.83)
- warn clearance (inner_1 copper): 0.130 mm between net P1_DP and net P1_CC2 at (141.75, 167.18)
- warn clearance (inner_1 copper): 0.130 mm between net P1_DP and net P1_DN at (141.75, 167.18)
- warn clearance (inner_1 copper): 0.130 mm between net P1_TX2P and net P1_TX2N at (143.83, 167.18)
- warn clearance (inner_4 copper): 0.130 mm between net U2_RX1P and net U2_RX1N at (193.63, 106.83)
- warn clearance (inner_4 copper): 0.130 mm between net U1_TX2N and net U1_TX2P at (175.45, 106.83)
- warn clearance (inner_4 copper): 0.130 mm between net U1_DP and net U1_CC2 at (176.95, 106.83)
- warn clearance (inner_4 copper): 0.130 mm between net U2_DP and net U2_DN at (191.05, 106.83)
- warn clearance (inner_4 copper): 0.130 mm between net P4_DP and net P4_DN at (195.75, 167.18)
- warn clearance (inner_4 copper): 0.130 mm between net P4_DP and net P4_CC2 at (195.75, 167.18)
- warn clearance (inner_4 copper): 0.130 mm between net P1_RX1P and net P1_RX1N at (139.17, 167.18)
- warn clearance (inner_4 copper): 0.130 mm between net P4_TX2P and net P4_TX2N at (197.83, 167.18)
- warn clearance (inner_4 copper): 0.130 mm between net U2_CC2 and net U2_DP at (190.47, 106.83)
- warn clearance (inner_4 copper): 0.130 mm between net P1_DP and net P1_CC2 at (141.75, 167.18)
- warn clearance (inner_4 copper): 0.130 mm between net P1_DP and net P1_DN at (141.75, 167.18)
- warn clearance (inner_4 copper): 0.130 mm between net P1_TX2P and net P1_TX2N at (143.83, 167.18)
- warn drill: smallest plated hole 0.200 mm at (141.65, 154.82)
- warn paste (top paste): 30 paste opening(s) down to 0.200 mm across (U324) at (191.59, 120.11)
- warn paste (top paste): 30 paste opening(s) down to 0.200 mm across (U414) at (141.21, 156.46)
- warn paste (top paste): 30 paste opening(s) down to 0.200 mm across (U424) at (159.21, 156.46)
- warn paste (top paste): 30 paste opening(s) down to 0.200 mm across (U314) at (173.91, 120.11)
- warn paste (top paste): 30 paste opening(s) down to 0.200 mm across (U434) at (177.21, 156.46)
- warn paste (top paste): 30 paste opening(s) down to 0.200 mm across (U444) at (195.21, 156.46)
- warn paste (top paste): SMD pad with no paste (TP605.1, net GRST_N, 1.76 mm2): check it is a test pad or meant to be bare at (189.30, 135.70)
- warn paste (top paste): C431.2, net GND: 100 % paste over a 5.5 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (186.50, 171.80)
- warn paste (top paste): SMD pad with no paste (TP602.1, net 5V, 1.76 mm2): check it is a test pad or meant to be bare at (203.90, 143.60)
- warn paste (top paste): SMD pad with no paste (JP601.1, net 3V3, 1.39 mm2): check it is a test pad or meant to be bare at (128.38, 158.20)
- warn paste (top paste): SMD pad with no paste (JP601.2, net FORCE_2, 1.39 mm2): check it is a test pad or meant to be bare at (129.62, 158.20)
- warn paste (top paste): C411.2, net GND: 100 % paste over a 5.5 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (150.50, 171.80)
- warn paste (top paste): SMD pad with no paste (TP601.1, net 12V, 1.76 mm2): check it is a test pad or meant to be bare at (207.05, 128.60)
- warn paste (top paste): C421.2, net GND: 100 % paste over a 5.5 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (168.50, 171.80)
- warn paste (top paste): SMD pad with no paste (TP606.1, net HDMI_SEL, 1.76 mm2): check it is a test pad or meant to be bare at (157.60, 130.20)
- warn paste (top paste): SMD pad with no paste (TP607.1, net USB_SEL, 1.76 mm2): check it is a test pad or meant to be bare at (188.00, 126.40)
- warn paste (top paste): L101.2, net 5V: 100 % paste over a 16.8 mm2 pad with 6 open via(s), solder wicks down them: windowpane the paste between the vias at (213.55, 136.00)
- warn paste (top paste): SMD pad with no paste (TP608.1, net GND, 1.76 mm2): check it is a test pad or meant to be bare at (206.00, 159.40)
- warn paste (top paste): U103.2, net GND: 100 % paste over a 7.4 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (212.15, 151.00)
- warn paste (top paste): C441.2, net GND: 100 % paste over a 5.5 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (204.50, 171.80)
- warn paste (top paste): SMD pad with no paste (TP603.1, net 3V3, 1.76 mm2): check it is a test pad or meant to be bare at (206.00, 156.60)
- warn paste (top paste): C101.2, net GND: 100 % paste over a 5.5 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (198.00, 127.20)
- warn paste (top paste): D101.2, net GND: 100 % paste over a 5.7 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (210.60, 124.25)
- warn paste (top paste): SMD pad with no paste (TP609.1, net GND, 1.76 mm2): check it is a test pad or meant to be bare at (157.60, 133.00)
- warn paste (top paste): SMD pad with no paste (TP604.1, net 1V1, 1.76 mm2): check it is a test pad or meant to be bare at (200.60, 146.30)
- warn paste (bottom paste): SMD pad with no paste (U402.11, net GND, 3.96 mm2): check it is a test pad or meant to be bare at (186.50, 159.70)
- warn paste (bottom paste): SMD pad with no paste (U401.11, net GND, 3.96 mm2): check it is a test pad or meant to be bare at (150.50, 159.70)

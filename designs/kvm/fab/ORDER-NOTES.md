# Order notes: kvm

Made 2026-12-27 by tools/fab/make_fab.sh from board file kvm.kicad_pcb, sha256 c018cdac9aa16e7d.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 162, silk_edge_clearance 2, connection_width 1.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side (project rule: top only): none.

## Files

- `kvm-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `kvm-bom.csv`: 45 lines, 162 parts fitted.
- `kvm-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `kvm-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- C101 (CP_Elec_6.3x7.7, C72477): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C411 (CP_Elec_6.3x5.4, C37308): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C421 (CP_Elec_6.3x5.4, C37308): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C431 (CP_Elec_6.3x5.4, C37308): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C441 (CP_Elec_6.3x5.4, C37308): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- D101 (D_SMB, C83846): flag, KiCad 90, CPL 90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D102 (LED_0603_1608Metric, C965804): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D601 (LED_0603_1608Metric, C965807): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D602 (LED_0603_1608Metric, C965807): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- Q101 (SOIC-8_3.9x4.9mm_P1.27mm, C16072): flag, KiCad 90, CPL 90. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad
- U102 (SOT-23-5, C141836): flag, KiCad 180, CPL 180. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U103 (SOT-223-3_TabPin2, C500795): flag, KiCad 0, CPL 0. rule ^SOT-223: usually +180 deg
- U201 (QFN-64-1EP_9x9mm_P0.5mm_EP6x6mm_ThermalVias, C544686): flag, KiCad 0, CPL 0. rule ^(.*_)?QFN-: usually -90 deg; QFN: often 90 deg from KiCad; check pin 1 dot
- U311 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U312 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U321 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U322 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U401 (VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm_ThermalVias, C140303): flag, KiCad 0, CPL 0. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U402 (VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm_ThermalVias, C140303): flag, KiCad 180, CPL 180. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U403 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U404 (USON-10_2.5x1.0mm_P0.5mm, C138714): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U411 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U421 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U431 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- U441 (USON-10_2.5x1.0mm_P0.5mm, C106794): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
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

## Parts with no position row (through-hole or excluded: fit by hand or check)

none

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

Board 116.00 x 74.00 mm, 6 copper layers, 660 holes, smallest drill 0.20 mm.
Large pads, paste cover: L101.1, net SW5 10.3 mm2 100 %; L101.2, net 5V 10.3 mm2 100 %, 6 via(s); C441.1, net P4_VBUS 5.5 mm2 100 %; C441.2, net GND 5.5 mm2 100 %, 1 via(s); U101.9, net GND 14.4 mm2 56 %, 12 via(s); C101.1, net 12V 5.5 mm2 100 %; C101.2, net GND 5.5 mm2 100 %, 1 via(s); C411.1, net P1_VBUS 5.5 mm2 100 %; C411.2, net GND 5.5 mm2 100 %, 1 via(s); U103.2, net GND 7.4 mm2 100 %, 1 via(s); D101.1, net 12V 5.7 mm2 100 %; D101.2, net GND 5.7 mm2 100 %, 1 via(s); C431.1, net P3_VBUS 5.5 mm2 100 %; C431.2, net GND 5.5 mm2 100 %, 1 via(s); C421.1, net P2_VBUS 5.5 mm2 100 %; C421.2, net GND 5.5 mm2 100 %, 1 via(s); U101.9, net GND 14.4 mm2 0 %, 12 via(s).

- warn extents (top silk): top silk: 1.27 mm2 outside the board, 0.76 mm past the edge (J101) at (203.00, 99.35)
- warn clearance (top copper): 0.134 mm between net HO_CKN and net HO_CKP at (116.85, 132.17)
- warn clearance (top copper): 0.134 mm between net HO_D2N and net HO_D2P at (112.25, 128.87)
- warn clearance (top copper): 0.134 mm between net HO_D1N and net HO_D1P at (113.75, 129.97)
- warn clearance (top copper): 0.134 mm between net HO_D0N and net HO_D0P at (115.35, 131.07)
- warn clearance (top copper): 0.144 mm between J502.14, net unconnected-(J502-Pad14) and net H2_SCL at (154.00, 110.31)
- warn clearance (top copper): 0.144 mm between J502.1, net H2_D2P and net H2_SCL at (147.50, 110.31)
- warn clearance (top copper): 0.144 mm between J501.15, net H1_SCL and net H1_SDA at (136.50, 110.31)
- warn clearance (top copper): 0.145 mm between R523.1, net H2_HPD and net H2_5V at (159.30, 114.11)
- warn clearance (top copper): 0.145 mm between R513.1, net H1_HPD and net H1_5V at (141.60, 114.11)
- warn clearance (bottom copper): 0.144 mm between J301.2, net U1_DN and net U1_DP at (171.25, 114.00)
- warn clearance (bottom copper): 0.144 mm between J302.2, net U2_DN and net U2_DP at (188.25, 114.00)
- warn drill: smallest plated hole 0.200 mm at (137.78, 124.22)
- warn paste (top paste): L101.2, net 5V: 100 % paste over a 10.3 mm2 pad with 6 open via(s), solder wicks down them: windowpane the paste between the vias at (214.12, 135.20)
- warn paste (top paste): C441.2, net GND: 100 % paste over a 5.5 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (206.10, 167.20)
- warn paste (top paste): C101.2, net GND: 100 % paste over a 5.5 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (198.00, 127.20)
- warn paste (top paste): C411.2, net GND: 100 % paste over a 5.5 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (151.10, 166.80)
- warn paste (top paste): U103.2, net GND: 100 % paste over a 7.4 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (212.15, 151.00)
- warn paste (top paste): D101.2, net GND: 100 % paste over a 5.7 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (210.60, 124.25)
- warn paste (top paste): C431.2, net GND: 100 % paste over a 5.5 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (196.40, 167.20)
- warn paste (top paste): C421.2, net GND: 100 % paste over a 5.5 mm2 pad with 1 open via(s), solder wicks down them: move the via(s) off the pad, or order filled and capped vias at (141.40, 166.80)
- warn paste (bottom paste): SMD pad with no paste (U401.11, net GND, 3.96 mm2): check it is a test pad or meant to be bare at (149.60, 158.60)
- warn paste (bottom paste): SMD pad with no paste (U101.9, net GND, 14.45 mm2): check it is a test pad or meant to be bare at (202.80, 136.00)
- warn paste (bottom paste): U101.9, net GND: only 0 % paste on a 14.5 mm2 pad with vias: the part may float at (202.80, 136.00)
- warn paste (bottom paste): SMD pad with no paste (U402.11, net GND, 3.96 mm2): check it is a test pad or meant to be bare at (192.90, 156.60)

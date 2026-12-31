# Order notes: planarllc

Made 2026-12-29 by tools/fab/make_fab.sh from board file planarllc.kicad_pcb, sha256 e8b0c0c57d52654d.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 92, silk_edge_clearance 1, silk_overlap 1.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side (project rule: top only): none.

## Files

- `planarllc-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `planarllc-bom.csv`: 61 lines, 92 parts fitted.
- `planarllc-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `planarllc-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- C1 (CP_Elec_10x10.5, C46550424): flag, KiCad 180, CPL 180. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C31 (CP_Elec_8x10, C46550462): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- D1 (D_SMB, C135085): flag, KiCad -90, CPL -90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D2 (SOT-23, C2500): flag, KiCad 180, CPL 180. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- D3 (LED_0603_1608Metric, C2286): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D4 (D_SOD-123, C173428): flag, KiCad 180, CPL 180. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- Q1 (TDSON-8-1, C534364): flag, KiCad 90, CPL 90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- Q2 (TDSON-8-1, C534364): flag, KiCad -90, CPL -90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- Q3 (TDSON-8-1, C3039672): flag, KiCad 180, CPL 180. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- Q4 (TDSON-8-1, C3039672): flag, KiCad 180, CPL 180. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- Q5 (SOT-363_SC-70-6, C164103): flag, KiCad 0, CPL 0. rule ^SOT-(353|363)|^SC-70: usually +180 deg
- U1 (SOIC-8_3.9x4.9mm_P1.27mm, C130223): flag, KiCad 180, CPL 180. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad
- U2 (SOIC-8_3.9x4.9mm_P1.27mm, C913823): flag, KiCad 0, CPL 0. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad
- U4 (SOIC-8_3.9x4.9mm_P1.27mm, C2862446): flag, KiCad 0, CPL 0. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad
- U6 (SOT-23, C23892): flag, KiCad 0, CPL 0. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned

## Not fitted

none

## Parts with no LCSC number yet (source or consign before ordering)

- L1: 1.8uH 2T, E22/6/16/R-3C95 + PLT22/16/2.5/S-3C95 + CLM-E22/PLT22
- T1: 4T:2T+2T Lp 7uH, E22/6/16/R-3C95 + PLT22/16/2.5/S-3C95 + CLM-E22/PLT22
- TP1: SW, 
- TP2: SS, 
- TP3: 12V, 
- TP4: VSENSE, 
- TP5: CR, 

## Parts with no position row (through-hole or excluded: fit by hand or check)

L1, T1, TP1, TP2, TP3, TP4, TP5

## Gerber DFM gate (offline, on the uploaded zip): pass

Rules: `tools/fab/jlc_rules.json` stack-up `jlc_6l_2oz`. Positions are KiCad board coordinates in mm. This is not JLC's own DFM check; their upload page stays the final word.

| Check | Result |
|---|---|
| layers | pass |
| outline | pass |
| extents | warn |
| edge | pass |
| clearance | pass |
| drill | pass |
| ring | pass |
| paste | warn |
| silk | pass |

Board 100.00 x 57.20 mm, 6 copper layers, 455 holes, smallest drill 0.30 mm.
Large pads, paste cover: Q2.5, net SW 20.1 mm2 50 %; F1.1, net VIN_CONN 6.2 mm2 100 %; F1.2, net VIN 6.2 mm2 100 %, 4 via(s); L1.1, net SW 19.8 mm2 0 %, 21 via(s); L1.2, net LX 19.8 mm2 0 %, 21 via(s); Q4.5, net SR2_D 20.1 mm2 50 %; Q1.5, net VIN 20.1 mm2 50 %; D1.1, net VIN 5.7 mm2 100 %; D1.2, net PGND 5.7 mm2 100 %; U3.9, net PGND 14.4 mm2 56 %, 8 via(s); L2.1, net SW_BIAS 9.6 mm2 100 %; L2.2, net VCC 9.6 mm2 100 %; T1.1, net LX 10.1 mm2 0 %; T1.2, net CR 10.1 mm2 0 %, 8 via(s); T1.3, net SR1_D 12.6 mm2 0 %, 12 via(s); T1.4, net 12V 14.4 mm2 0 %, 12 via(s); T1.5, net SR2_D 12.6 mm2 0 %, 12 via(s); Q3.5, net SR1_D 20.1 mm2 50 %; C31.1, net 12V 8.7 mm2 100 %; C31.2, net GND 8.7 mm2 100 %; C1.1, net VIN 10.9 mm2 100 %; C1.2, net PGND 10.9 mm2 100 %; L1.2, net LX 19.8 mm2 0 %, 21 via(s); U3.9, net PGND 14.4 mm2 0 %, 8 via(s); T1.2, net CR 10.1 mm2 0 %, 8 via(s); T1.3, net SR1_D 12.6 mm2 0 %, 12 via(s); T1.4, net 12V 14.4 mm2 0 %, 12 via(s); T1.5, net SR2_D 12.6 mm2 0 %, 12 via(s).

- warn extents (top silk): top silk: 0.18 mm2 outside the board, 0.19 mm past the edge (J1) at (95.60, 74.00)
- warn paste (top paste): SMD pad with no paste (TP2.1, net SS, 0.78 mm2): check it is a test pad or meant to be bare at (149.00, 84.60)
- warn paste (top paste): SMD pad with no paste (TP4.1, net VSENSE, 0.78 mm2): check it is a test pad or meant to be bare at (182.00, 87.50)
- warn paste (top paste): SMD pad with no paste (TP1.1, net SW, 0.78 mm2): check it is a test pad or meant to be bare at (117.90, 95.10)
- warn paste (top paste): F1.2, net VIN: 100 % paste over a 6.2 mm2 pad with 4 open via(s), solder wicks down them: windowpane the paste between the vias at (112.86, 72.50)
- warn paste (top paste): SMD pad with no paste (L1.1, net SW, 19.84 mm2): check it is a test pad or meant to be bare at (127.10, 103.60)
- warn paste (top paste): L1.1, net SW: only 0 % paste on a 19.8 mm2 pad with vias: the part may float at (127.10, 103.60)
- warn paste (top paste): SMD pad with no paste (L1.2, net LX, 19.84 mm2): check it is a test pad or meant to be bare at (127.10, 116.40)
- warn paste (top paste): L1.2, net LX: only 0 % paste on a 19.8 mm2 pad with vias: the part may float at (127.10, 116.40)
- warn paste (top paste): SMD pad with no paste (TP5.1, net CR, 0.78 mm2): check it is a test pad or meant to be bare at (141.40, 93.40)
- warn paste (top paste): SMD pad with no paste (TP3.1, net 12V, 0.78 mm2): check it is a test pad or meant to be bare at (187.60, 87.50)
- warn paste (top paste): SMD pad with no paste (T1.1, net LX, 10.13 mm2): check it is a test pad or meant to be bare at (133.95, 116.97)
- warn paste (top paste): SMD pad with no paste (T1.2, net CR, 10.13 mm2): check it is a test pad or meant to be bare at (133.95, 103.03)
- warn paste (top paste): T1.2, net CR: only 0 % paste on a 10.1 mm2 pad with vias: the part may float at (133.95, 103.03)
- warn paste (top paste): SMD pad with no paste (T1.3, net SR1_D, 12.60 mm2): check it is a test pad or meant to be bare at (166.20, 102.25)
- warn paste (top paste): T1.3, net SR1_D: only 0 % paste on a 12.6 mm2 pad with vias: the part may float at (166.20, 102.25)
- warn paste (top paste): SMD pad with no paste (T1.4, net 12V, 14.40 mm2): check it is a test pad or meant to be bare at (166.20, 110.00)
- warn paste (top paste): T1.4, net 12V: only 0 % paste on a 14.4 mm2 pad with vias: the part may float at (166.20, 110.00)
- warn paste (top paste): SMD pad with no paste (T1.5, net SR2_D, 12.60 mm2): check it is a test pad or meant to be bare at (166.20, 117.75)
- warn paste (top paste): T1.5, net SR2_D: only 0 % paste on a 12.6 mm2 pad with vias: the part may float at (166.20, 117.75)
- warn paste (bottom paste): SMD pad with no paste (L1.2, net LX, 19.84 mm2): check it is a test pad or meant to be bare at (127.10, 116.40)
- warn paste (bottom paste): L1.2, net LX: only 0 % paste on a 19.8 mm2 pad with vias: the part may float at (127.10, 116.40)
- warn paste (bottom paste): SMD pad with no paste (U3.9, net PGND, 14.45 mm2): check it is a test pad or meant to be bare at (107.00, 88.00)
- warn paste (bottom paste): U3.9, net PGND: only 0 % paste on a 14.5 mm2 pad with vias: the part may float at (107.00, 88.00)
- warn paste (bottom paste): SMD pad with no paste (T1.2, net CR, 10.13 mm2): check it is a test pad or meant to be bare at (133.95, 103.03)
- warn paste (bottom paste): T1.2, net CR: only 0 % paste on a 10.1 mm2 pad with vias: the part may float at (133.95, 103.03)
- warn paste (bottom paste): SMD pad with no paste (T1.3, net SR1_D, 12.60 mm2): check it is a test pad or meant to be bare at (166.20, 102.25)
- warn paste (bottom paste): T1.3, net SR1_D: only 0 % paste on a 12.6 mm2 pad with vias: the part may float at (166.20, 102.25)
- warn paste (bottom paste): SMD pad with no paste (T1.4, net 12V, 14.40 mm2): check it is a test pad or meant to be bare at (166.20, 110.00)
- warn paste (bottom paste): T1.4, net 12V: only 0 % paste on a 14.4 mm2 pad with vias: the part may float at (166.20, 110.00)
- warn paste (bottom paste): SMD pad with no paste (T1.5, net SR2_D, 12.60 mm2): check it is a test pad or meant to be bare at (166.20, 117.75)
- warn paste (bottom paste): T1.5, net SR2_D: only 0 % paste on a 12.6 mm2 pad with vias: the part may float at (166.20, 117.75)

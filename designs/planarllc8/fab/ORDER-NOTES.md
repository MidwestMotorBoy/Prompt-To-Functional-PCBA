# Order notes: planarllc8

Made 2026-12-29 by tools/fab/make_fab.sh from board file planarllc8.kicad_pcb, sha256 5c4889c67e9b5819.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 95, silk_edge_clearance 1.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side (project rule: top only): none.

## Files

- `planarllc8-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `planarllc8-bom.csv`: 60 lines, 95 parts fitted.
- `planarllc8-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `planarllc8-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- C1 (CP_Elec_10x10.5, C46550424): flag, KiCad 180, CPL 180. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C31 (CP_Elec_8x10, C46550462): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- C37 (CP_Elec_8x10, C46550462): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- D1 (D_SMB, C135085): flag, KiCad -90, CPL -90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D2 (SOT-23, C2500): flag, KiCad 180, CPL 180. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- D3 (LED_0603_1608Metric, C2286): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D4 (D_SOD-123, C571375): flag, KiCad 180, CPL 180. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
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

- L1: 2.2uH 2T, E22/6/16/R-3C95 + PLT22/16/2.5/S-3C95 + CLM-E22/PLT22
- T1: 4T:2T+2T Lp 12uH, E32/6/20/R-3C95 + PLT32/20/3.2/R-3C95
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
| layers | warn |
| outline | pass |
| extents | warn |
| edge | warn |
| clearance | pass |
| drill | pass |
| ring | pass |
| paste | warn |
| silk | pass |

Board 109.00 x 65.60 mm, 8 copper layers, 572 holes, smallest drill 0.30 mm.
Large pads, paste cover: D1.1, net VIN 5.7 mm2 100 %; D1.2, net PGND 5.7 mm2 100 %; Q4.5, net SR2_D 20.1 mm2 50 %; C1.1, net VIN 10.9 mm2 100 %; C1.2, net PGND 10.9 mm2 100 %; U3.9, net PGND 14.4 mm2 56 %, 8 via(s); F1.1, net VIN_CONN 6.2 mm2 100 %; F1.2, net VIN 6.2 mm2 100 %, 4 via(s); L2.1, net SW_BIAS 9.6 mm2 100 %; L2.2, net VCC 9.6 mm2 100 %; C31.1, net 12V 8.7 mm2 100 %; C31.2, net GND 8.7 mm2 100 %; Q1.5, net VIN 20.1 mm2 50 %; Q3.5, net SR1_D 20.1 mm2 50 %; T1.1, net LX 13.1 mm2 0 %, 12 via(s); T1.2, net CR 13.1 mm2 0 %, 12 via(s); T1.3, net SR1_D 18.2 mm2 0 %, 18 via(s); T1.4, net 12V 19.4 mm2 0 %, 18 via(s); T1.5, net SR2_D 18.2 mm2 0 %, 18 via(s); L1.1, net SW 19.8 mm2 0 %, 21 via(s); L1.2, net LX 19.8 mm2 0 %, 21 via(s); C37.1, net 12V 8.7 mm2 100 %; C37.2, net GND 8.7 mm2 100 %; Q2.5, net SW 20.1 mm2 50 %; U3.9, net PGND 14.4 mm2 0 %, 8 via(s); T1.1, net LX 13.1 mm2 0 %, 12 via(s); T1.2, net CR 13.1 mm2 0 %, 12 via(s); T1.3, net SR1_D 18.2 mm2 0 %, 18 via(s); T1.4, net 12V 19.4 mm2 0 %, 18 via(s); T1.5, net SR2_D 18.2 mm2 0 %, 18 via(s); L1.1, net SW 19.8 mm2 0 %, 21 via(s); L1.2, net LX 19.8 mm2 0 %, 21 via(s).

- warn layers: rules are for 6 layers (jlc_6l_2oz), the zip has 8: pass --stackup
- warn extents (top silk): top silk: 0.18 mm2 outside the board, 0.19 mm past the edge (J1) at (91.00, 69.80)
- warn edge (inner_6 copper): copper 0.248 mm from the edge (no attributes) at (164.20, 109.97)
- warn paste (top paste): SMD pad with no paste (TP4.1, net VSENSE, 0.78 mm2): check it is a test pad or meant to be bare at (186.40, 83.30)
- warn paste (top paste): F1.2, net VIN: 100 % paste over a 6.2 mm2 pad with 4 open via(s), solder wicks down them: windowpane the paste between the vias at (109.16, 68.30)
- warn paste (top paste): SMD pad with no paste (TP3.1, net 12V, 0.78 mm2): check it is a test pad or meant to be bare at (192.00, 83.30)
- warn paste (top paste): SMD pad with no paste (TP1.1, net SW, 0.78 mm2): check it is a test pad or meant to be bare at (114.20, 90.90)
- warn paste (top paste): SMD pad with no paste (TP2.1, net SS, 0.78 mm2): check it is a test pad or meant to be bare at (153.40, 80.40)
- warn paste (top paste): SMD pad with no paste (T1.1, net LX, 13.08 mm2): check it is a test pad or meant to be bare at (130.20, 120.38)
- warn paste (top paste): T1.1, net LX: only 0 % paste on a 13.1 mm2 pad with vias: the part may float at (130.20, 120.38)
- warn paste (top paste): SMD pad with no paste (T1.2, net CR, 13.08 mm2): check it is a test pad or meant to be bare at (130.20, 99.62)
- warn paste (top paste): T1.2, net CR: only 0 % paste on a 13.1 mm2 pad with vias: the part may float at (130.20, 99.62)
- warn paste (top paste): SMD pad with no paste (T1.3, net SR1_D, 18.18 mm2): check it is a test pad or meant to be bare at (170.20, 98.92)
- warn paste (top paste): T1.3, net SR1_D: only 0 % paste on a 18.2 mm2 pad with vias: the part may float at (170.20, 98.92)
- warn paste (top paste): SMD pad with no paste (T1.4, net 12V, 19.44 mm2): check it is a test pad or meant to be bare at (170.20, 110.00)
- warn paste (top paste): T1.4, net 12V: only 0 % paste on a 19.4 mm2 pad with vias: the part may float at (170.20, 110.00)
- warn paste (top paste): SMD pad with no paste (T1.5, net SR2_D, 18.18 mm2): check it is a test pad or meant to be bare at (170.20, 121.08)
- warn paste (top paste): T1.5, net SR2_D: only 0 % paste on a 18.2 mm2 pad with vias: the part may float at (170.20, 121.08)
- warn paste (top paste): SMD pad with no paste (L1.1, net SW, 19.84 mm2): check it is a test pad or meant to be bare at (123.40, 103.60)
- warn paste (top paste): L1.1, net SW: only 0 % paste on a 19.8 mm2 pad with vias: the part may float at (123.40, 103.60)
- warn paste (top paste): SMD pad with no paste (L1.2, net LX, 19.84 mm2): check it is a test pad or meant to be bare at (123.40, 116.40)
- warn paste (top paste): L1.2, net LX: only 0 % paste on a 19.8 mm2 pad with vias: the part may float at (123.40, 116.40)
- warn paste (top paste): SMD pad with no paste (TP5.1, net CR, 0.78 mm2): check it is a test pad or meant to be bare at (145.70, 89.60)
- warn paste (bottom paste): SMD pad with no paste (U3.9, net PGND, 14.45 mm2): check it is a test pad or meant to be bare at (103.30, 83.80)
- warn paste (bottom paste): U3.9, net PGND: only 0 % paste on a 14.5 mm2 pad with vias: the part may float at (103.30, 83.80)
- warn paste (bottom paste): SMD pad with no paste (T1.1, net LX, 13.08 mm2): check it is a test pad or meant to be bare at (130.20, 120.38)
- warn paste (bottom paste): T1.1, net LX: only 0 % paste on a 13.1 mm2 pad with vias: the part may float at (130.20, 120.38)
- warn paste (bottom paste): SMD pad with no paste (T1.2, net CR, 13.08 mm2): check it is a test pad or meant to be bare at (130.20, 99.62)
- warn paste (bottom paste): T1.2, net CR: only 0 % paste on a 13.1 mm2 pad with vias: the part may float at (130.20, 99.62)
- warn paste (bottom paste): SMD pad with no paste (T1.3, net SR1_D, 18.18 mm2): check it is a test pad or meant to be bare at (170.20, 98.92)
- warn paste (bottom paste): T1.3, net SR1_D: only 0 % paste on a 18.2 mm2 pad with vias: the part may float at (170.20, 98.92)
- warn paste (bottom paste): SMD pad with no paste (T1.4, net 12V, 19.44 mm2): check it is a test pad or meant to be bare at (170.20, 110.00)
- warn paste (bottom paste): T1.4, net 12V: only 0 % paste on a 19.4 mm2 pad with vias: the part may float at (170.20, 110.00)
- warn paste (bottom paste): SMD pad with no paste (T1.5, net SR2_D, 18.18 mm2): check it is a test pad or meant to be bare at (170.20, 121.08)
- warn paste (bottom paste): T1.5, net SR2_D: only 0 % paste on a 18.2 mm2 pad with vias: the part may float at (170.20, 121.08)
- warn paste (bottom paste): SMD pad with no paste (L1.1, net SW, 19.84 mm2): check it is a test pad or meant to be bare at (123.40, 103.60)
- warn paste (bottom paste): L1.1, net SW: only 0 % paste on a 19.8 mm2 pad with vias: the part may float at (123.40, 103.60)
- warn paste (bottom paste): SMD pad with no paste (L1.2, net LX, 19.84 mm2): check it is a test pad or meant to be bare at (123.40, 116.40)
- warn paste (bottom paste): L1.2, net LX: only 0 % paste on a 19.8 mm2 pad with vias: the part may float at (123.40, 116.40)

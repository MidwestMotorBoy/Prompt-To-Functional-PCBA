# Order notes: planarbuck

Made 2026-12-29 by tools/fab/make_fab.sh from board file planarbuck.kicad_pcb, sha256 5e90276a7ecfa6ea.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 30, silk_edge_clearance 10.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side (project rule: top only): none.

## Files

- `planarbuck-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `planarbuck-bom.csv`: 22 lines, 30 parts fitted.
- `planarbuck-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `planarbuck-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- C1 (CP_Elec_6.3x7.7, C46550467): flag, KiCad -90, CPL -90. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- D1 (D_SMB, C19077575): flag, KiCad -90, CPL -90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D2 (LED_0603_1608Metric, C2286): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk

## Not fitted

none

## Parts with no LCSC number yet (source or consign before ordering)

- J3: EN GND PG, 2.54 mm header 1x3
- L1: 0.9uH 3T, E14/3.5/5/R-3F4-A100-P + PLT14/5/1.5/S-3F4 + CLM-E14/PLT14
- TP1: SW, 

## Parts with no position row (through-hole or excluded: fit by hand or check)

L1, TP1

## Gerber DFM gate (offline, on the uploaded zip): pass

Rules: `tools/fab/jlc_rules.json` stack-up `jlc_6l_2oz`. Positions are KiCad board coordinates in mm. This is not JLC's own DFM check; their upload page stays the final word.

| Check | Result |
|---|---|
| layers | warn |
| outline | pass |
| extents | warn |
| edge | pass |
| clearance | pass |
| drill | pass |
| ring | pass |
| paste | warn |
| silk | pass |

Board 62.00 x 48.00 mm, 4 copper layers, 395 holes, smallest drill 0.30 mm.
Large pads, paste cover: C1.1, net VIN 5.5 mm2 100 %; C1.2, net GND 5.5 mm2 100 %; L1.1, net SW 9.7 mm2 0 %; L1.2, net 3V3 9.8 mm2 0 %, 12 via(s); D1.1, net VIN 5.7 mm2 100 %; D1.2, net GND 5.7 mm2 100 %; L1.2, net 3V3 9.8 mm2 0 %, 12 via(s).

- warn layers: rules are for 6 layers (jlc_6l_2oz), the zip has 4: pass --stackup
- warn extents (top silk): top silk: 0.60 mm2 outside the board, 0.08 mm past the edge (J2) at (158.04, 111.78)
- warn extents (top silk): top silk: 0.60 mm2 outside the board, 0.08 mm past the edge (J1) at (95.96, 112.82)
- warn extents (top silk): top silk: 0.42 mm2 outside the board, 0.69 mm past the edge (J2) at (158.44, 115.80)
- warn extents (top silk): top silk: 0.42 mm2 outside the board, 0.69 mm past the edge (J1) at (95.56, 108.80)
- warn extents (top silk): top silk: 0.19 mm2 outside the board, 0.08 mm past the edge (J2) at (158.04, 117.28)
- warn extents (top silk): top silk: 0.19 mm2 outside the board, 0.08 mm past the edge (J1) at (95.96, 107.32)
- warn paste (top paste): SMD pad with no paste (L1.1, net SW, 9.72 mm2): check it is a test pad or meant to be bare at (126.00, 115.25)
- warn paste (top paste): SMD pad with no paste (L1.2, net 3V3, 9.85 mm2): check it is a test pad or meant to be bare at (134.38, 115.25)
- warn paste (top paste): L1.2, net 3V3: only 0 % paste on a 9.9 mm2 pad with vias: the part may float at (134.38, 115.25)
- warn paste (top paste): SMD pad with no paste (TP1.1, net SW, 0.78 mm2): check it is a test pad or meant to be bare at (122.85, 114.90)
- warn paste (bottom paste): SMD pad with no paste (L1.2, net 3V3, 9.85 mm2): check it is a test pad or meant to be bare at (134.38, 115.25)
- warn paste (bottom paste): L1.2, net 3V3: only 0 % paste on a 9.9 mm2 pad with vias: the part may float at (134.38, 115.25)

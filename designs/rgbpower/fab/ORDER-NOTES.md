# Order notes: rgbpower

Made 2027-01-02 by tools/fab/make_fab.sh from board file rgbpower.kicad_pcb, sha256 a3bcb3feb5c2335f.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Gates

| Gate | Result | Note |
|---|---|---|
| Board: DRC on refilled copper, pads against the netlist | pass | next section |
| Gerber DFM on the zip | pass, 6 warnings | rule set `jlc_2l_1oz`, chosen from the board file (2 copper layers, 1 oz outer copper) |
| Sourcing: order codes, stock, values | pass, 4 warnings | `sourcing.md`, catalogue of 2026-12-31 |

## Board options to set on the order form

Read from the board file. The form's defaults are not this board: set every line.

- Layers: **2** (F.Cu, B.Cu).
- Size: **50.00 x 49.00 mm**.
- Thickness: **1.6 mm**.
- Outer copper: **1 oz**.
- Stack-up: **not named in the design files.** Choose one that matches the build below, or ask the designer.
- Build in the board file (mm): F.Cu 0.035 / core 1.51 / B.Cu 0.035.
- Impedance control: **unknown** (no budgets.json beside the netlist). Ask the designer if the board has USB, HDMI, Ethernet or RF.
- Finish: HAL lead-free.
- Vias: tented both sides, not filled. Any "open via" paste warning in the DFM section needs filled and capped vias on the order, or an accepted reason here.

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 22.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side for the assembly house (project rule: top only): none.

## Files

- `rgbpower-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `rgbpower-bom.csv`: 17 lines, 18 parts fitted.
- `rgbpower-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `rgbpower-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- D1 (D_SMB, C19077575): flag, KiCad -90, CPL -90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D2 (LED_0603_1608Metric, C89811): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk

## Soldered by hand, NOT in the BOM and CPL files above: buy these separately

none

## Not fitted

none

## Parts with no LCSC number yet (source or consign before ordering)

- TP2: 20V, 
- TP3: GND, 

## Parts with no position row (through-hole or excluded: fit by hand or check)

TP2, TP3

## Gerber DFM gate (offline, on the uploaded zip): pass

Rules: `tools/fab/jlc_rules.json` stack-up `jlc_2l_1oz`. Positions are KiCad board coordinates in mm. This is not JLC's own DFM check; their upload page stays the final word.

| Check | Result |
|---|---|
| layers | pass |
| outline | pass |
| extents | pass |
| edge | pass |
| clearance | pass |
| drill | pass |
| ring | pass |
| paste | warn |
| silk | pass |

Board 50.00 x 49.00 mm, 2 copper layers, 62 holes, smallest drill 0.30 mm.
Large pads, paste cover: J12.MP, net unconnected-(J12-PadMP) 6.5 mm2 100 %; B12.1, net SILENT1 8.6 mm2 100 %; B11.1, net 20V 8.6 mm2 100 %; U1.11, net GND 6.9 mm2 0 %, 1 via(s); D1.1, net 20V 5.7 mm2 100 %; D1.2, net GND 5.7 mm2 100 %; J11.MP, net unconnected-(J11-PadMP) 6.5 mm2 100 %; B13.1, net GND 8.6 mm2 100 %; U1.11, net GND 8.0 mm2 0 %, 1 via(s).

- warn paste (top paste): SMD pad with no paste (TP3.1, net GND, 1.76 mm2): check it is a test pad or meant to be bare at (170.50, 108.00)
- warn paste (top paste): SMD pad with no paste (TP2.1, net 20V, 1.76 mm2): check it is a test pad or meant to be bare at (142.00, 107.00)
- warn paste (top paste): SMD pad with no paste (U1.11, net GND, 6.93 mm2): check it is a test pad or meant to be bare at (153.50, 86.20)
- warn paste (top paste): U1.11, net GND: only 0 % paste on a 6.9 mm2 pad with vias: the part may float at (153.50, 86.20)
- warn paste (bottom paste): SMD pad with no paste (U1.11, net GND, 8.03 mm2): check it is a test pad or meant to be bare at (153.50, 86.20)
- warn paste (bottom paste): U1.11, net GND: only 0 % paste on a 8.0 mm2 pad with vias: the part may float at (153.50, 86.20)

## Added by hand
- Springs J11, J12 and posts B11 to B13 hang 0.2 to 0.8 mm over the front edge, and each post stub sits in an edge notch: ask for edge rails, and check both in the placement preview.
- `rgbpower-assembly.pdf`: part names and outlines from the top.

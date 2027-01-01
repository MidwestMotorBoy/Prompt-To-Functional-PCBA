# Order notes: rgbpower

Made 2027-01-01 by tools/fab/make_fab.sh from board file rgbpower.kicad_pcb, sha256 0eb2e61449105dbb.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Gates

| Gate | Result | Note |
|---|---|---|
| Board: DRC on refilled copper, pads against the netlist | pass | next section |
| Gerber DFM on the zip | pass, 12 warnings | rule set `jlc_2l_1oz`, chosen from the board file (2 copper layers, 1 oz outer copper) |
| Sourcing: order codes, stock, values | pass, 7 warnings | `sourcing.md`, catalogue of 2026-12-31 |

## Board options to set on the order form

Read from the board file. The form's defaults are not this board: set every line.

- Layers: **2** (F.Cu, B.Cu).
- Size: **50.00 x 47.80 mm**.
- Thickness: **1.6 mm**.
- Outer copper: **1 oz**.
- Stack-up: **not named in the design files.** Choose one that matches the build below, or ask the designer.
- Build in the board file (mm): F.Cu 0.035 / core 1.51 / B.Cu 0.035.
- Impedance control: **unknown** (no budgets.json beside the netlist). Ask the designer if the board has USB, HDMI, Ethernet or RF.
- Finish: HAL lead-free.
- Vias: tented both sides, not filled. Any "open via" paste warning in the DFM section needs filled and capped vias on the order, or an accepted reason here.

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 37.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side for the assembly house (project rule: top only): none.

## Files

- `rgbpower-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `rgbpower-bom.csv`: 27 lines, 30 parts fitted.
- `rgbpower-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `rgbpower-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- D1 (D_SMB, C19077575): flag, KiCad -90, CPL -90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D2 (LED_0603_1608Metric, C89811): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D41 (D_SOD-323, C2128): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- Q1 (SOIC-8_3.9x4.9mm_P1.27mm, C2841482): flag, KiCad -90, CPL -90. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad
- Q41 (SOT-23, C20526): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q51 (SOT-23, C7420354): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned

## Soldered by hand, NOT in the BOM and CPL files above: buy these separately

- P11: pin 20V, C2826552 BWCD-L6.5W2.0H2.0, top side. The 5 cent pin comes standing up in its tape; it has to lie flat with its foot in the slot, which a machine cannot do
- P12: pin GND, C2826552 BWCD-L6.5W2.0H2.0, top side. The 5 cent pin comes standing up in its tape; it has to lie flat with its foot in the slot, which a machine cannot do
- P13: pin HERE, C2826552 BWCD-L6.5W2.0H2.0, top side. The 5 cent pin comes standing up in its tape; it has to lie flat with its foot in the slot, which a machine cannot do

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

Board 50.00 x 47.80 mm, 2 copper layers, 70 holes, smallest drill 0.30 mm.
Large pads, paste cover: P13.1, net HERE1 7.8 mm2 0 %, 1 via(s); U1.11, net GND 6.9 mm2 0 %, 1 via(s); F1.1, net VBUS 4.4 mm2 100 %; F1.2, net 20V 4.4 mm2 100 %; B12.1, net GND 21.8 mm2 100 %; B11.1, net EDGE1 21.8 mm2 100 %; P12.1, net GND 7.8 mm2 0 %, 1 via(s); P11.1, net EDGE1 7.8 mm2 0 %, 1 via(s); D1.1, net VBUS 5.7 mm2 100 %; D1.2, net GND 5.7 mm2 100 %; B13.1, net DETECT1 21.8 mm2 100 %; U1.11, net GND 8.0 mm2 0 %, 1 via(s).

- warn paste (top paste): SMD pad with no paste (P13.1, net HERE1, 7.79 mm2): check it is a test pad or meant to be bare at (161.00, 125.40)
- warn paste (top paste): P13.1, net HERE1: only 0 % paste on a 7.8 mm2 pad with vias: the part may float at (161.00, 125.40)
- warn paste (top paste): SMD pad with no paste (U1.11, net GND, 6.93 mm2): check it is a test pad or meant to be bare at (153.50, 86.20)
- warn paste (top paste): U1.11, net GND: only 0 % paste on a 6.9 mm2 pad with vias: the part may float at (153.50, 86.20)
- warn paste (top paste): SMD pad with no paste (P12.1, net GND, 7.79 mm2): check it is a test pad or meant to be bare at (156.00, 125.40)
- warn paste (top paste): P12.1, net GND: only 0 % paste on a 7.8 mm2 pad with vias: the part may float at (156.00, 125.40)
- warn paste (top paste): SMD pad with no paste (P11.1, net EDGE1, 7.79 mm2): check it is a test pad or meant to be bare at (166.00, 125.40)
- warn paste (top paste): P11.1, net EDGE1: only 0 % paste on a 7.8 mm2 pad with vias: the part may float at (166.00, 125.40)
- warn paste (top paste): SMD pad with no paste (TP3.1, net GND, 1.76 mm2): check it is a test pad or meant to be bare at (170.50, 108.00)
- warn paste (top paste): SMD pad with no paste (TP2.1, net 20V, 1.76 mm2): check it is a test pad or meant to be bare at (142.00, 107.00)
- warn paste (bottom paste): SMD pad with no paste (U1.11, net GND, 8.03 mm2): check it is a test pad or meant to be bare at (153.50, 86.20)
- warn paste (bottom paste): U1.11, net GND: only 0 % paste on a 8.0 mm2 pad with vias: the part may float at (153.50, 86.20)

## Added by hand (make_fab.sh removes this section when it runs again)

- **Order the bare board only.** Every part is meant to be soldered by hand; `rgbpower-bom.csv` is the shopping list, with LCSC order codes. The placement file is there only in case the factory should do it after all (about $35 more per order, before shipping).
- `rgbpower-assembly.pdf`: part names and outlines from the top, made by `tools/fab/assembly_drawing.sh`.
- F1 in the list is for up to 10 parks. Other sizes: `setup-guide.md`.
- If the factory assembles it: the brass blocks hang 1.8 mm over the board edge and JLCPCB must agree to place them, and U1's ground pad has no paste, so it still needs solder through its hole from below.
- White mask, if wanted, has no catch on a bare board: no assembly rule applies.

# Order notes: rgbpower

Made 2027-01-01 by tools/fab/make_fab.sh from board file rgbpower.kicad_pcb, sha256 8b1d070aa8e91925.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Gates

| Gate | Result | Note |
|---|---|---|
| Board: DRC on refilled copper, pads against the netlist | pass | next section |
| Gerber DFM on the zip | pass, 18 warnings | rule set `jlc_2l_1oz`, chosen from the board file (2 copper layers, 1 oz outer copper) |
| Sourcing: order codes, stock, values | pass, 8 warnings | `sourcing.md`, catalogue of 2026-12-31 |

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
- Warnings, by kind: lib_footprint_issues 48.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side for the assembly house (project rule: top only): none.

## Files

- `rgbpower-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `rgbpower-bom.csv`: 34 lines, 41 parts fitted.
- `rgbpower-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `rgbpower-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- C5 (CP_Elec_6.3x7.7, C2836437): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- D1 (D_SMB, C19077575): flag, KiCad -90, CPL -90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D2 (LED_0603_1608Metric, C89811): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D3 (LED_0603_1608Metric, C2290): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D41 (D_SOD-323, C2128): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- J1 (USB_C_Receptacle_HRO_TYPE-C-31-M-12, C165948): flag, KiCad 180, CPL 180. rule ^USB_C_Receptacle_HRO_TYPE-C-31-M-12: usually +180 deg; HRO TYPE-C-31-M-12 model usually shows turned 180
- Q1 (Vishay_PowerPAK_1212-8_Single, C22379638): flag, KiCad -90, CPL -90. rule ^.*PowerPAK_(1212|SO)-8: usually -90 deg; PowerPAK 8-pin: check pin 1; turned half a turn the body diode conducts the wrong way
- Q41 (SOT-23, C20526): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q51 (SOT-23, C7420354): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- U1 (SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm, C42459160): flag, KiCad 180, CPL 180. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad
- U2 (HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm_Mask2.96x2.96mm, C1849461): flag, KiCad -90, CPL -90. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad

## Soldered by hand, NOT in the BOM and CPL files above: buy these separately

- P11: pin 20V, C2826552 BWCD-L6.5W2.0H2.0, top side. The 5 cent pin comes standing up in its tape; it has to lie flat with its foot in the slot, which a machine cannot do
- P12: pin GND, C2826552 BWCD-L6.5W2.0H2.0, top side. The 5 cent pin comes standing up in its tape; it has to lie flat with its foot in the slot, which a machine cannot do
- P13: pin HERE, C2826552 BWCD-L6.5W2.0H2.0, top side. The 5 cent pin comes standing up in its tape; it has to lie flat with its foot in the slot, which a machine cannot do

## Not fitted

none

## Parts with no LCSC number yet (source or consign before ordering)

- JP1: 11 to 19 parks, 
- TP2: 20V, 
- TP3: GND, 

## Parts with no position row (through-hole or excluded: fit by hand or check)

JP1, TP2, TP3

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
| ring | warn |
| paste | warn |
| silk | pass |

Board 50.00 x 47.80 mm, 2 copper layers, 99 holes, smallest drill 0.30 mm.
Large pads, paste cover: B12.1, net GND 21.8 mm2 100 %; B11.1, net EDGE1 21.8 mm2 100 %; Q1.5, net EDGE1 4.7 mm2 59 %; C5.1, net 20V 5.5 mm2 100 %; C5.2, net GND 5.5 mm2 100 %; P12.1, net GND 7.8 mm2 0 %, 1 via(s); D1.1, net VBUS 5.7 mm2 100 %; D1.2, net GND 5.7 mm2 100 %; P11.1, net EDGE1 7.8 mm2 0 %, 1 via(s); P13.1, net HERE1 7.8 mm2 0 %, 1 via(s); B13.1, net DETECT1 21.8 mm2 100 %.

- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (139.68, 86.32)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (148.32, 86.32)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (139.68, 82.14)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (148.32, 82.14)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (139.68, 86.32)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (148.32, 86.32)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (139.68, 82.14)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (148.32, 82.14)
- warn paste (top paste): SMD pad with no paste (TP2.1, net 20V, 1.76 mm2): check it is a test pad or meant to be bare at (142.00, 107.00)
- warn paste (top paste): SMD pad with no paste (TP3.1, net GND, 1.76 mm2): check it is a test pad or meant to be bare at (170.50, 108.00)
- warn paste (top paste): SMD pad with no paste (P12.1, net GND, 7.79 mm2): check it is a test pad or meant to be bare at (156.00, 125.40)
- warn paste (top paste): P12.1, net GND: only 0 % paste on a 7.8 mm2 pad with vias: the part may float at (156.00, 125.40)
- warn paste (top paste): SMD pad with no paste (P11.1, net EDGE1, 7.79 mm2): check it is a test pad or meant to be bare at (166.00, 125.40)
- warn paste (top paste): P11.1, net EDGE1: only 0 % paste on a 7.8 mm2 pad with vias: the part may float at (166.00, 125.40)
- warn paste (top paste): SMD pad with no paste (P13.1, net HERE1, 7.79 mm2): check it is a test pad or meant to be bare at (161.00, 125.40)
- warn paste (top paste): P13.1, net HERE1: only 0 % paste on a 7.8 mm2 pad with vias: the part may float at (161.00, 125.40)
- warn paste (top paste): SMD pad with no paste (JP1.1, net ILIM, 1.39 mm2): check it is a test pad or meant to be bare at (143.12, 99.75)
- warn paste (top paste): SMD pad with no paste (JP1.2, net ILIM_HIGH, 1.39 mm2): check it is a test pad or meant to be bare at (141.88, 99.75)

## Added by hand (make_fab.sh removes this section when it runs again)

- `rgbpower-assembly.pdf`: part names and outlines from the top, made by `tools/fab/assembly_drawing.sh`.
- Solder mask: **white, with black print**, asked for in the spec because it reflects light. Ask the owner first: JLCPCB's Economic assembly may allow white only with leaded solder, which would change the finish line above.
- The brass blocks hang 1.8 mm over the board edge. JLCPCB must agree to place them.
- The spring pins P11 to P13 are bought loose and soldered by hand: leave their pads and slots empty.

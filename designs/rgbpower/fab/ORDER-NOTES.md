# Order notes: rgbpower

Made 2026-12-31 by tools/fab/make_fab.sh from board file rgbpower.kicad_pcb, sha256 1f6c450d962286d2.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Gates

| Gate | Result | Note |
|---|---|---|
| Board: DRC on refilled copper, pads against the netlist | pass | next section |
| Gerber DFM on the zip | pass, 10 warnings | rule set `jlc_2l_1oz`, chosen from the board file (2 copper layers, 1 oz outer copper) |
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
- Warnings, by kind: lib_footprint_issues 46.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side (project rule: top only): none.

## Files

- `rgbpower-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `rgbpower-bom.csv`: 34 lines, 42 parts fitted.
- `rgbpower-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `rgbpower-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- C5 (CP_Elec_6.3x7.7, C2836437): flag, KiCad 0, CPL 0. rule ^CP_(Elec|EIA)_: usually +180 deg; polarised cap: check the + mark
- D1 (D_SMB, C19077571): flag, KiCad -90, CPL -90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D2 (LED_0603_1608Metric, C89811): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D3 (LED_0603_1608Metric, C2290): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D41 (D_SOD-323, C2128): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- J1 (USB_C_Receptacle_HRO_TYPE-C-31-M-12, C165948): flag, KiCad 180, CPL 180. rule ^USB_C_Receptacle_HRO_TYPE-C-31-M-12: usually +180 deg; HRO TYPE-C-31-M-12 model usually shows turned 180
- Q1 (SOT-23, C15127): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q41 (SOT-23, C20526): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q51 (SOT-23, C7420354): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- U1 (SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm, C42459160): flag, KiCad 180, CPL 180. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad
- U2 (HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm_Mask2.96x2.96mm, C1849461): flag, KiCad -90, CPL -90. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad

## Not fitted

none

## Parts with no LCSC number yet (source or consign before ordering)

- TP2: 15V, 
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
| ring | warn |
| paste | warn |
| silk | pass |

Board 50.00 x 47.80 mm, 2 copper layers, 95 holes, smallest drill 0.30 mm.
Large pads, paste cover: B11.1, net EDGE1 21.8 mm2 100 %; P12.1, net GND 5.1 mm2 100 %; B12.1, net GND 21.8 mm2 100 %; P11.1, net EDGE1 5.1 mm2 100 %; C5.1, net 15V 5.5 mm2 100 %; C5.2, net GND 5.5 mm2 100 %; B13.1, net DETECT1 21.8 mm2 100 %; D1.1, net VBUS 5.7 mm2 100 %; D1.2, net GND 5.7 mm2 100 %; P13.1, net HERE1 5.1 mm2 100 %.

- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (139.68, 86.32)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (148.32, 86.32)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (139.68, 82.14)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (148.32, 82.14)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (139.68, 86.32)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (148.32, 86.32)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (139.68, 82.14)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (148.32, 82.14)
- warn paste (top paste): SMD pad with no paste (TP3.1, net GND, 1.76 mm2): check it is a test pad or meant to be bare at (170.50, 108.00)
- warn paste (top paste): SMD pad with no paste (TP2.1, net 15V, 1.76 mm2): check it is a test pad or meant to be bare at (142.00, 107.00)

## Added by hand (make_fab.sh removes this section when it runs again)

- `rgbpower-assembly.pdf`: part names and outlines from the top, made by `tools/fab/assembly_drawing.sh`.
- Solder mask: any color.
- Spring pins C5203983 come loose in bags and hang over the board edge, as do the brass blocks. JLCPCB must agree to place them.

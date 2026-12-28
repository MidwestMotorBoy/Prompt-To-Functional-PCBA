# Order notes: pdtap

Made 2026-12-28 by tools/fab/make_fab.sh from board file pdtap.kicad_pcb, sha256 67501856ce818c87.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## For the owner

- **Not fitted by machine:** J301 (screw terminal, Phoenix MKDS 1,5/2-5,08), J401 (2.54 mm header 1x5) and J402 (2.54 mm header 1x6). Buy them apart and
  solder them by hand. TP1 to TP9 are bare pads: nothing to buy or fit.
- `designs/pdtap/fab/hand_parts.py` took these lines out of the BOM (37 to 33 lines) and the CPL (65 to 62 rows). The tool's counts and lists below still include them.
- **Vias in U201's thermal pad:** 18 vias of 0.3 mm, 12 of them open in the solder window, tented on the bottom side. Solder can run into them. Either order
  them filled and capped (an extra process at the fab; ask for the price, choose it for vias of 0.3 mm), or accept some solder loss and look at the first boards by X-ray or
  by measuring U201's temperature. U101's pad has five vias of the same kind.
- **Rotation of U201:** the list below does not flag it (the tool has no rule for the name Texas_HSOP), yet it is a gull-wing part like U101. Check pin 1 in the preview:
  on the board it is the corner towards L201 and the test points, marked by the triangle.
- D301 does not protect U302, and U201's temperature at 3 A is not measured: read "Open items" in `designs/pdtap/README.md` first.

## Gates

| Gate | Result | Note |
|---|---|---|
| Board: DRC on refilled copper, pads against the netlist | pass | next section |
| Gerber DFM on the zip | pass, 14 warnings | rule set `jlc_4l_1oz`, chosen from the board file (4 copper layers, 1 oz outer copper) |
| Sourcing: order codes, stock, values | pass, 18 warnings | `sourcing.md`, catalogue of 2026-12-27 |

## Board options to set on the order form

Read from the board file. The form's defaults are not this board: set every line.

- Layers: **4** (F.Cu, In1.Cu, In2.Cu, B.Cu).
- Size: **58.00 x 36.00 mm**.
- Thickness: **1.6 mm**.
- Outer copper: **1 oz**.
- Inner copper: **0.5 oz**.
- Stack-up: **JLC04161H-7628 (named in pdtap.kicad_dru, README.md)**.
- Build in the board file (mm): F.Cu 0.035 / prepreg 0.2104 / In1.Cu 0.0152 / core 1.065 / In2.Cu 0.0152 / prepreg 0.2104 / B.Cu 0.035.
- Impedance control: none declared in budgets.json.
- Finish: ENIG.
- Vias: tented both sides, not filled. Any "open via" paste warning in the DFM section needs filled and capped vias on the order, or an accepted reason here.

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 74, text_thickness 52, silk_edge_clearance 4, text_height 3.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side (project rule: top only): none.

## Files

- `pdtap-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `pdtap-bom.csv`: 37 lines, 74 parts fitted.
- `pdtap-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `pdtap-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- D101 (WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm, C523793): flag, KiCad -90, CPL -90. rule ^(VSON|SON|DFN|WSON|USON|UDFN|TDSON)-: usually -90 deg; no-lead small-outline IC: often 90 deg from KiCad
- D301 (D_SMA, C2925443): flag, KiCad 180, CPL 180. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D401 (LED_0603_1608Metric, C965804): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D402 (LED_0603_1608Metric, C2286): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D403 (LED_0603_1608Metric, C89811): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D404 (LED_0603_1608Metric, C965804): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- J101 (USB_C_Receptacle_HRO_TYPE-C-31-M-12, C165948): flag, KiCad -90, CPL -90. rule ^USB_C_Receptacle_HRO_TYPE-C-31-M-12: usually +180 deg; HRO TYPE-C-31-M-12 model usually shows turned 180
- SW401 (SW_SPST_B3U-1000P, C231329): flag, KiCad 0, CPL 0. rule ^SW_SPST_B3U: usually +90 deg; Omron B3U: often shown turned 90
- U101 (SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm, C42459160): flag, KiCad -90, CPL -90. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad
- U301 (SOT-23-5, C192764): flag, KiCad 0, CPL 0. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U401 (SOT-23-5, C51118): flag, KiCad 0, CPL 0. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U402 (TSSOP-20_4.4x6.5mm_P0.65mm, C724040): flag, KiCad 180, CPL 180. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad

## Not fitted

none

## Parts with no LCSC number yet (source or consign before ordering)

- J301: 5V OUT, MKDS 1,5/2-5,08
- J401: SWD, 2.54 mm header 1x5
- J402: I2C+UART, 2.54 mm header 1x6
- TP1,TP2,TP3,TP4,TP5,TP6,TP7,TP8,TP9: TestPoint, 

## Parts with no position row (through-hole or excluded: fit by hand or check)

TP1, TP2, TP3, TP4, TP5, TP6, TP7, TP8, TP9

## Gerber DFM gate (offline, on the uploaded zip): pass

Rules: `tools/fab/jlc_rules.json` stack-up `jlc_4l_1oz`. Positions are KiCad board coordinates in mm. This is not JLC's own DFM check; their upload page stays the final word.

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
| silk | warn |

Board 58.00 x 36.00 mm, 4 copper layers, 170 holes, smallest drill 0.30 mm.
Large pads, paste cover: U201.9, net GND 14.4 mm2 56 %, 18 via(s); L201.1, net SW 16.8 mm2 100 %; L201.2, net 5V 16.8 mm2 100 %; D301.1, net 5V_OUT 4.5 mm2 100 %; D301.2, net GND 4.5 mm2 100 %.

- warn extents (top silk): top silk: 1.30 mm2 outside the board, 0.77 mm past the edge (J101) at (99.34, 118.00)
- warn extents (top silk): top silk: 0.91 mm2 outside the board, 0.18 mm past the edge (J301) at (158.12, 116.45)
- warn extents (top silk): top silk: 0.42 mm2 outside the board, 0.79 mm past the edge (J301) at (158.53, 120.50)
- warn extents (top silk): top silk: 0.30 mm2 outside the board, 0.18 mm past the edge (J301) at (158.12, 122.01)
- warn paste (top paste): SMD pad with no paste (TP6.1, net 3V3, 0.78 mm2): check it is a test pad or meant to be bare at (140.50, 131.60)
- warn paste (top paste): SMD pad with no paste (TP5.1, net 5V_OUT, 0.78 mm2): check it is a test pad or meant to be bare at (146.30, 112.60)
- warn paste (top paste): SMD pad with no paste (TP3.1, net VBUS, 0.78 mm2): check it is a test pad or meant to be bare at (122.50, 106.30)
- warn paste (top paste): SMD pad with no paste (TP2.1, net GND, 0.78 mm2): check it is a test pad or meant to be bare at (140.50, 129.50)
- warn paste (top paste): SMD pad with no paste (TP4.1, net 5V, 0.78 mm2): check it is a test pad or meant to be bare at (128.00, 109.20)
- warn paste (top paste): SMD pad with no paste (TP9.1, net OUT_EN, 0.78 mm2): check it is a test pad or meant to be bare at (140.50, 127.40)
- warn paste (top paste): SMD pad with no paste (TP1.1, net GND, 0.78 mm2): check it is a test pad or meant to be bare at (124.60, 109.20)
- warn paste (top paste): SMD pad with no paste (TP8.1, net ISENSE, 0.78 mm2): check it is a test pad or meant to be bare at (136.00, 108.60)
- warn paste (top paste): SMD pad with no paste (TP7.1, net PD_OK_N, 0.78 mm2): check it is a test pad or meant to be bare at (117.60, 106.60)
- warn silk (top silk): 157 top silk strokes thinner than 0.120 mm (thinnest 0.105 mm)

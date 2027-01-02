# Order notes: rgbtile

Made 2027-01-02 by tools/fab/make_fab.sh from board file rgbtile.kicad_pcb, sha256 8afc74c3cf40b756.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Gates

| Gate | Result | Note |
|---|---|---|
| Board: DRC on refilled copper, pads against the netlist | pass | next section |
| Gerber DFM on the zip | pass, 5 warnings | rule set `jlc_2l_1oz`, chosen from the board file (2 copper layers, 1 oz outer copper) |
| Sourcing: order codes, stock, values | pass, 9 warnings | `sourcing.md`, catalogue of 2026-12-31 |

## Board options to set on the order form

Read from the board file. The form's defaults are not this board: set every line.

- Layers: **2** (F.Cu, B.Cu).
- Size: **96.80 x 97.50 mm**.
- Thickness: **1.6 mm**.
- Outer copper: **1 oz**.
- Stack-up: **not named in the design files.** Choose one that matches the build below, or ask the designer.
- Build in the board file (mm): F.Cu 0.035 / core 1.51 / B.Cu 0.035.
- Impedance control: **unknown** (no budgets.json beside the netlist). Ask the designer if the board has USB, HDMI, Ethernet or RF.
- Finish: HAL lead-free.
- Vias: tented both sides, not filled. Any "open via" paste warning in the DFM section needs filled and capped vias on the order, or an accepted reason here.

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 162.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side for the assembly house (project rule: top only): none.

## Files

- `rgbtile-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `rgbtile-bom.csv`: 42 lines, 154 parts fitted.
- `rgbtile-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `rgbtile-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- D1 (D_SOD-123, C8598): flag, KiCad 90, CPL 90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D2 (D_SMA, C41376408): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D3 (D_SOD-323, C2128): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D41 (D_SOD-323, C2128): flag, KiCad 180, CPL 180. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D42 (D_SOD-323, C2128): flag, KiCad 90, CPL 90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D43 (D_SOD-323, C2128): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D44 (D_SOD-323, C2128): flag, KiCad -90, CPL -90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D51 (D_SOD-323, C2128): flag, KiCad -90, CPL -90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D52 (D_SOD-323, C2128): flag, KiCad 180, CPL 180. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D53 (D_SOD-323, C2128): flag, KiCad 90, CPL 90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D54 (D_SOD-323, C2128): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D101 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D102 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D103 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D104 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D201 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D202 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D203 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D204 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D301 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D302 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D303 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D304 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 0, CPL 0. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D401 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D402 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D403 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D404 (LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm, C22461793): flag, KiCad 180, CPL 180. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- Q1 (SOT-23, C28646269): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q2 (SOT-23, C28646269): flag, KiCad 0, CPL 0. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q3 (SOT-23, C28646269): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q4 (SOT-23, C28646269): flag, KiCad 180, CPL 180. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q5 (SOT-23, C20526): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q6 (SOT-23, C28646269): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q7 (SOT-23, C7420354): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q41 (SOT-23, C20526): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q42 (SOT-23, C20526): flag, KiCad 180, CPL 180. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q43 (SOT-23, C20526): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q44 (SOT-23, C20526): flag, KiCad 0, CPL 0. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q51 (SOT-23, C7420354): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q52 (SOT-23, C7420354): flag, KiCad 0, CPL 0. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q53 (SOT-23, C7420354): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q54 (SOT-23, C7420354): flag, KiCad 180, CPL 180. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q61 (SOT-23, C20526): flag, KiCad 0, CPL 0. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q62 (SOT-23, C20526): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q63 (SOT-23, C20526): flag, KiCad 180, CPL 180. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q64 (SOT-23, C20526): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- U1 (TSOT-23-6, C2071056): flag, KiCad 0, CPL 0. rule ^TSOT-23: usually +180 deg
- U3 (SOT-223-3_TabPin2, C6186): flag, KiCad 180, CPL 180. rule ^SOT-223: usually +180 deg
- U5 (SOT-23-5, C7484): flag, KiCad 90, CPL 90. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U6 (SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm, C42459160): flag, KiCad 90, CPL 90. rule ^(SOIC|SOP|SSOP|TSSOP|HTSSOP|MSOP|VSSOP)-: usually -90 deg; gull-wing IC: JLC tape frame often 90 deg from KiCad

## Soldered by hand, NOT in the BOM and CPL files above: buy these separately

- SW1: BUTTON, C720477 TS-1088-AR02016, bottom side. on the underside, so that a finger reaches it in a finished park
- U4: ESP-12F, C19949064 ESP-12F, bottom side. It sits alone on the underside; a second assembly side costs about $70 more per order of five. 22 large pads, 2 mm apart

## Not fitted

J7 (DNP SETUP), J8 (DNP TAG-CONNECT)

## Parts with no LCSC number yet (source or consign before ordering)

- J11,J21,J31,J41: side plug 6P, 10120045-600LF
- TP1: 5V, 
- TP2: 20V IN, 
- TP3: 3V3, 
- TP4: GND, 
- TP5: LED DATA, 

## Parts with no position row (through-hole or excluded: fit by hand or check)

TP1, TP2, TP3, TP4, TP5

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

Board 96.80 x 97.50 mm, 2 copper layers, 377 holes, smallest drill 0.30 mm.
Large pads, paste cover: J41.1, net EDGE4 6.4 mm2 100 %; J41.2, net GND 6.4 mm2 100 %; J41.3, net DETECT4 6.4 mm2 100 %; J41.4, net HERE4 6.4 mm2 100 %; J41.5, net GND 6.4 mm2 100 %; J41.6, net EDGE4 6.4 mm2 100 %; J41.MP, net GND 5.2 mm2 100 %; J41.MP, net GND 5.2 mm2 100 %; J21.1, net EDGE2 6.4 mm2 100 %; J21.2, net GND 6.4 mm2 100 %; J21.3, net DETECT2 6.4 mm2 100 %; J21.4, net HERE2 6.4 mm2 100 %; J21.5, net GND 6.4 mm2 100 %; J21.6, net EDGE2 6.4 mm2 100 %; J21.MP, net GND 5.2 mm2 100 %; J21.MP, net GND 5.2 mm2 100 %; J11.1, net EDGE1 6.4 mm2 100 %; J11.2, net GND 6.4 mm2 100 %; J11.3, net DETECT1 6.4 mm2 100 %; J11.4, net HERE1 6.4 mm2 100 %; J11.5, net GND 6.4 mm2 100 %; J11.6, net EDGE1 6.4 mm2 100 %; J11.MP, net GND 5.2 mm2 100 %; J11.MP, net GND 5.2 mm2 100 %; D2.1, net VBUS 4.5 mm2 100 %; D2.2, net GND 4.5 mm2 100 %; J31.1, net EDGE3 6.4 mm2 100 %; J31.2, net GND 6.4 mm2 100 %; J31.3, net DETECT3 6.4 mm2 100 %; J31.4, net HERE3 6.4 mm2 100 %; J31.5, net GND 6.4 mm2 100 %; J31.6, net EDGE3 6.4 mm2 100 %; J31.MP, net GND 5.2 mm2 100 %; J31.MP, net GND 5.2 mm2 100 %; U3.2, net 3V3 7.4 mm2 100 %.

- warn paste (top paste): SMD pad with no paste (TP1.1, net 5V, 1.76 mm2): check it is a test pad or meant to be bare at (160.40, 100.00)
- warn paste (top paste): SMD pad with no paste (TP2.1, net 20V, 1.76 mm2): check it is a test pad or meant to be bare at (128.00, 103.10)
- warn paste (top paste): SMD pad with no paste (TP4.1, net GND, 1.76 mm2): check it is a test pad or meant to be bare at (136.00, 116.50)
- warn paste (top paste): SMD pad with no paste (TP5.1, net LED_DATA, 1.76 mm2): check it is a test pad or meant to be bare at (175.40, 116.40)
- warn paste (top paste): SMD pad with no paste (TP3.1, net 3V3, 1.76 mm2): check it is a test pad or meant to be bare at (127.10, 95.80)

## Added by hand (make_fab.sh removes this section when it runs again)

- `rgbtile-assembly.pdf`: part names and outlines from the top, made by `tools/fab/assembly_drawing.sh`.
- Solder mask: **white, with black print**, asked for in the spec because it reflects light. Ask the owner first: JLCPCB's Economic assembly may allow white only with leaded solder, which would change the finish line above.
- The button SW1 and the Wi-Fi module U4 sit on the underside and are soldered by hand: one-sided assembly.
- Side plugs J11, J21, J31, J41 (Amphenol 10120045-600LF) are not in JLCPCB's catalogue: order 4 a board through its global sourcing and have them in its parts store BEFORE the assembly order. **Do not order anything until Amphenol's drawing of the 6 way part is read:** the footprint is stretched from the 4 way drawing.
- The plugs' fingers reach 4.6 mm over the board edge on all four sides: ask for edge rails that leave them room, and check turning and position in the placement preview.

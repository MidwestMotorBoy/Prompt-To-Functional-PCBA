# Order notes: rgbtile

Made 2027-01-01 by tools/fab/make_fab.sh from board file rgbtile.kicad_pcb, sha256 a042992755b3898c.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Gates

| Gate | Result | Note |
|---|---|---|
| Board: DRC on refilled copper, pads against the netlist | pass | next section |
| Gerber DFM on the zip | pass, 5 warnings | rule set `jlc_2l_1oz`, chosen from the board file (2 copper layers, 1 oz outer copper) |
| Sourcing: order codes, stock, values | pass, 12 warnings | `sourcing.md`, catalogue of 2026-12-31 |

## Board options to set on the order form

Read from the board file. The form's defaults are not this board: set every line.

- Layers: **2** (F.Cu, B.Cu).
- Size: **97.60 x 97.60 mm**.
- Thickness: **1.6 mm**.
- Outer copper: **1 oz**.
- Stack-up: **not named in the design files.** Choose one that matches the build below, or ask the designer.
- Build in the board file (mm): F.Cu 0.035 / core 1.51 / B.Cu 0.035.
- Impedance control: **unknown** (no budgets.json beside the netlist). Ask the designer if the board has USB, HDMI, Ethernet or RF.
- Finish: HAL lead-free.
- Vias: tented both sides, not filled. Any "open via" paste warning in the DFM section needs filled and capped vias on the order, or an accepted reason here.

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 159.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side for the assembly house (project rule: top only): none.

## Files

- `rgbtile-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `rgbtile-bom.csv`: 41 lines, 151 parts fitted.
- `rgbtile-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `rgbtile-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- D2 (D_SOD-123, C8598): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D3 (D_SOD-123, C8598): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D41 (D_SOD-323, C2128): flag, KiCad 180, CPL 180. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D42 (D_SOD-323, C2128): flag, KiCad 90, CPL 90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D43 (D_SOD-323, C2128): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D44 (D_SOD-323, C2128): flag, KiCad -90, CPL -90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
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
- Q1 (Vishay_PowerPAK_1212-8_Single, C22379638): flag, KiCad 90, CPL 90. rule ^.*PowerPAK_(1212|SO)-8: usually -90 deg; PowerPAK 8-pin: check pin 1; turned half a turn the body diode conducts the wrong way
- Q2 (Vishay_PowerPAK_1212-8_Single, C22379638): flag, KiCad 0, CPL 0. rule ^.*PowerPAK_(1212|SO)-8: usually -90 deg; PowerPAK 8-pin: check pin 1; turned half a turn the body diode conducts the wrong way
- Q3 (Vishay_PowerPAK_1212-8_Single, C22379638): flag, KiCad -90, CPL -90. rule ^.*PowerPAK_(1212|SO)-8: usually -90 deg; PowerPAK 8-pin: check pin 1; turned half a turn the body diode conducts the wrong way
- Q4 (Vishay_PowerPAK_1212-8_Single, C22379638): flag, KiCad 180, CPL 180. rule ^.*PowerPAK_(1212|SO)-8: usually -90 deg; PowerPAK 8-pin: check pin 1; turned half a turn the body diode conducts the wrong way
- Q41 (SOT-23, C20526): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q42 (SOT-23, C20526): flag, KiCad 180, CPL 180. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q43 (SOT-23, C20526): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q44 (SOT-23, C20526): flag, KiCad 0, CPL 0. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q51 (SOT-23, C7420354): flag, KiCad 90, CPL 90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q52 (SOT-23, C7420354): flag, KiCad 0, CPL 0. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q53 (SOT-23, C7420354): flag, KiCad -90, CPL -90. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q54 (SOT-23, C7420354): flag, KiCad 180, CPL 180. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- U1 (TSOT-23-6, C2071056): flag, KiCad 0, CPL 0. rule ^TSOT-23: usually +180 deg
- U2 (SOT-23-6, C111738): flag, KiCad -90, CPL -90. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U3 (SOT-23-5, C51118): flag, KiCad 180, CPL 180. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad
- U5 (SOT-23-5, C7484): flag, KiCad 90, CPL 90. rule ^SOT-23-[56]: usually -90 deg; SOT-23-5/6: pin 1 corner often differs from KiCad

## Soldered by hand, NOT in the BOM and CPL files above: buy these separately

- U4: ESP-12F, C19949064 ESP-12F, bottom side. It sits alone on the underside; a second assembly side costs about $70 more per order of five. 22 large pads, 2 mm apart

## Not fitted

J7 (DNP SETUP), J8 (DNP TAG-CONNECT), R13 (DNP 10k 1%)

## Parts with no LCSC number yet (source or consign before ordering)

- TP1: 5V, 
- TP2: 5V_LED, 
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

Board 97.60 x 97.60 mm, 2 copper layers, 330 holes, smallest drill 0.30 mm.
Large pads, paste cover: Q4.5, net EDGE4 4.7 mm2 59 %; P12.1, net GND 5.6 mm2 100 %; B32.1, net GND 21.8 mm2 100 %; P43.1, net HERE4 5.6 mm2 100 %; B31.1, net EDGE3 21.8 mm2 100 %; B11.1, net EDGE1 21.8 mm2 100 %; B42.1, net GND 21.8 mm2 100 %; B21.1, net EDGE2 21.8 mm2 100 %; Q3.5, net EDGE3 4.7 mm2 59 %; P32.1, net GND 5.6 mm2 100 %; B41.1, net EDGE4 21.8 mm2 100 %; Q2.5, net EDGE2 4.7 mm2 59 %; P21.1, net EDGE2 5.6 mm2 100 %; B12.1, net GND 21.8 mm2 100 %; B23.1, net DETECT2 21.8 mm2 100 %; P31.1, net EDGE3 5.6 mm2 100 %; B43.1, net DETECT4 21.8 mm2 100 %; P23.1, net HERE2 5.6 mm2 100 %; Q1.5, net EDGE1 4.7 mm2 59 %; P42.1, net GND 5.6 mm2 100 %; P11.1, net EDGE1 5.6 mm2 100 %; B33.1, net DETECT3 21.8 mm2 100 %; P13.1, net HERE1 5.6 mm2 100 %; P22.1, net GND 5.6 mm2 100 %; P41.1, net EDGE4 5.6 mm2 100 %; B13.1, net DETECT1 21.8 mm2 100 %; B22.1, net GND 21.8 mm2 100 %; P33.1, net HERE3 5.6 mm2 100 %.

- warn paste (top paste): SMD pad with no paste (TP3.1, net 3V3, 1.76 mm2): check it is a test pad or meant to be bare at (125.70, 97.70)
- warn paste (top paste): SMD pad with no paste (TP2.1, net 5V_LED, 1.76 mm2): check it is a test pad or meant to be bare at (171.50, 98.50)
- warn paste (top paste): SMD pad with no paste (TP4.1, net GND, 1.76 mm2): check it is a test pad or meant to be bare at (136.00, 116.50)
- warn paste (top paste): SMD pad with no paste (TP5.1, net LED_DATA, 1.76 mm2): check it is a test pad or meant to be bare at (175.40, 116.40)
- warn paste (top paste): SMD pad with no paste (TP1.1, net 5V, 1.76 mm2): check it is a test pad or meant to be bare at (160.40, 100.00)
## Added by hand (make_fab.sh removes this section when it runs again)

- `rgbtile-assembly.pdf`: part names and outlines from the top, made by `tools/fab/assembly_drawing.sh`.
- Solder mask: **white, with black print**, asked for in the spec because it reflects light. Ask the owner first: JLCPCB's Economic assembly may allow white only with leaded solder, which would change the finish line above.
- Spring pins C54930008 come loose in bags and hang over the board edge, as do the brass blocks. JLCPCB must agree to place them.

# Order notes: rgbtile

Made 2027-01-02 by tools/fab/make_fab.sh from board file rgbtile.kicad_pcb, sha256 beafb36d5250a5ff.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## HOLD: read this first

- **Do not order anything until** two loose side plugs have been tried on the printed dummy tabs, and the contact link and the "others off" train have worked on a breadboard (`bringup/plan.md`, the checks marked FIRST).
- **The files as they stand: green or any color, lead-free HASL.** For a white board choose one of two pairs, and set both lines of the form together: white with leaded HASL (the cheaper Economic assembly), or white with lead-free HASL (Standard assembly, about $76 more with duty). White reflects the most light.
- **LEDs (C22461793): ask for baking before soldering, 60 C for 24 h**, and the mildest reflow profile. They take up moisture, and their maker recommends 240 C at most.
- **Soldered by the owner:** the four side plugs (from Digi-Key, 10120045-600LF, buy 4 a board and about 10 % spare) and the button SW1 on the underside. The plugs' pads have no paste on purpose: paste would leave bumps under them.
- **Wi-Fi module U4 (C19949064) is fitted by the factory since rev U.** In the placement preview its antenna must point to the board's corner (up, in the top left corner), with the module's 16 side contacts on the 16 pads. Its last 1 mm stands out past the step in the board's edge: that is meant. The six contacts at its other end have no pads on purpose.
- **USB-C socket J1:** the files put no paste in the slots of its four shell legs. Ask for them to be filled, or fill them by hand.
- The Wi-Fi module stands out 1 mm past a step in the outline (top left), and the mouth of J1 is close to the edge. Nothing else the factory fits reaches over it. If rails are wanted, put them on sides 1 and 3 and hold them at the straight edges beside the tabs.
- Board bow: 0.10 mm at most across the board, so that the plugs of neighbors stand at one height.
- `rgbtile-assembly.pdf`: part names and outlines from the top, made by `tools/fab/assembly_drawing.sh`.

## Gates

| Gate | Result | Note |
|---|---|---|
| Board: DRC on refilled copper, pads against the netlist | pass | next section |
| Gerber DFM on the zip | pass, 36 warnings | rule set `jlc_2l_1oz`, chosen from the board file (2 copper layers, 1 oz outer copper) |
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
- Warnings, by kind: lib_footprint_issues 168, silk_over_copper 6.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side for the assembly house (project rule: top only): none.

## Files

- `rgbtile-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `rgbtile-bom.csv`: 37 lines, 150 parts fitted.
- `rgbtile-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `rgbtile-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- D1 (D_SOD-123, C8598): flag, KiCad 90, CPL 90. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D2 (D_SMA, C41376408): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D3 (D_SOD-323, C2128): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D4 (D_SMA, C19077523): flag, KiCad 0, CPL 0. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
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

- J11: side plug 6P,  10120045-600LF, top side. Owner's choice 2027-01-01: saves about 20 % of the set and needs no yes from JLCPCB for parts over the edge. Buy from Digi-Key. The printed guide rgbedge/mech/plug_jig.py sets its place
- J21: side plug 6P,  10120045-600LF, top side. Owner's choice 2027-01-01: saves about 20 % of the set and needs no yes from JLCPCB for parts over the edge. Buy from Digi-Key. The printed guide rgbedge/mech/plug_jig.py sets its place
- J31: side plug 6P,  10120045-600LF, top side. Owner's choice 2027-01-01: saves about 20 % of the set and needs no yes from JLCPCB for parts over the edge. Buy from Digi-Key. The printed guide rgbedge/mech/plug_jig.py sets its place
- J41: side plug 6P,  10120045-600LF, top side. Owner's choice 2027-01-01: saves about 20 % of the set and needs no yes from JLCPCB for parts over the edge. Buy from Digi-Key. The printed guide rgbedge/mech/plug_jig.py sets its place
- SW1: BUTTON, C720477 TS-1088-AR02016, bottom side. on the underside, so that a finger reaches it in a finished park

## Not fitted

J7 (DNP SETUP), J8 (DNP TAG-CONNECT), TP1 (5V), TP2 (20V IN), TP3 (3V3), TP4 (GND), TP5 (LED DATA), TP6 (5V OUT), TP7 (LED OUT), TP8 (GND OUT)

## Parts with no LCSC number yet (source or consign before ordering)


## Parts with no position row (through-hole or excluded: fit by hand or check)

none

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
| silk | warn |

Board 96.80 x 97.50 mm, 2 copper layers, 457 holes, smallest drill 0.30 mm.
Large pads, paste cover: J21.1, net EDGE2 6.4 mm2 0 %; J21.2, net GND 6.4 mm2 0 %; J21.3, net DETECT2 6.4 mm2 0 %; J21.4, net HERE2 6.4 mm2 0 %; J21.5, net GND 6.4 mm2 0 %; J21.6, net EDGE2 6.4 mm2 0 %; J21.MP, net GND 5.2 mm2 0 %; J21.MP, net GND 5.2 mm2 0 %; U3.2, net 3V3 7.4 mm2 100 %; J11.1, net EDGE1 6.4 mm2 0 %; J11.2, net GND 6.4 mm2 0 %; J11.3, net DETECT1 6.4 mm2 0 %; J11.4, net HERE1 6.4 mm2 0 %; J11.5, net GND 6.4 mm2 0 %; J11.6, net EDGE1 6.4 mm2 0 %; J11.MP, net GND 5.2 mm2 0 %; J11.MP, net GND 5.2 mm2 0 %; J41.1, net EDGE4 6.4 mm2 0 %; J41.2, net GND 6.4 mm2 0 %; J41.3, net DETECT4 6.4 mm2 0 %; J41.4, net HERE4 6.4 mm2 0 %; J41.5, net GND 6.4 mm2 0 %; J41.6, net EDGE4 6.4 mm2 0 %; J41.MP, net GND 5.2 mm2 0 %; J41.MP, net GND 5.2 mm2 0 %; J31.1, net EDGE3 6.4 mm2 0 %; J31.2, net GND 6.4 mm2 0 %; J31.3, net DETECT3 6.4 mm2 0 %; J31.4, net HERE3 6.4 mm2 0 %; J31.5, net GND 6.4 mm2 0 %; J31.6, net EDGE3 6.4 mm2 0 %; J31.MP, net GND 5.2 mm2 0 %; J31.MP, net GND 5.2 mm2 0 %; D2.1, net VBUS 4.5 mm2 100 %; D2.2, net GND 4.5 mm2 100 %; D4.1, net 5V 4.5 mm2 100 %; D4.2, net GND 4.5 mm2 100 %.

- warn paste (top paste): SMD pad with no paste (J21.1, net EDGE2, 6.40 mm2): check it is a test pad or meant to be bare at (192.10, 107.50)
- warn paste (top paste): SMD pad with no paste (J21.2, net GND, 6.40 mm2): check it is a test pad or meant to be bare at (192.10, 104.50)
- warn paste (top paste): SMD pad with no paste (J21.3, net DETECT2, 6.40 mm2): check it is a test pad or meant to be bare at (192.10, 101.50)
- warn paste (top paste): SMD pad with no paste (J21.4, net HERE2, 6.40 mm2): check it is a test pad or meant to be bare at (192.10, 98.50)
- warn paste (top paste): SMD pad with no paste (J21.5, net GND, 6.40 mm2): check it is a test pad or meant to be bare at (192.10, 95.50)
- warn paste (top paste): SMD pad with no paste (J21.6, net EDGE2, 6.40 mm2): check it is a test pad or meant to be bare at (192.10, 92.50)
- warn paste (top paste): SMD pad with no paste (J21.MP, net GND, 5.20 mm2): check it is a test pad or meant to be bare at (196.45, 111.50)
- warn paste (top paste): SMD pad with no paste (J21.MP, net GND, 5.20 mm2): check it is a test pad or meant to be bare at (196.45, 88.50)
- warn paste (top paste): SMD pad with no paste (J11.1, net EDGE1, 6.40 mm2): check it is a test pad or meant to be bare at (157.50, 57.90)
- warn paste (top paste): SMD pad with no paste (J11.2, net GND, 6.40 mm2): check it is a test pad or meant to be bare at (154.50, 57.90)
- warn paste (top paste): SMD pad with no paste (J11.3, net DETECT1, 6.40 mm2): check it is a test pad or meant to be bare at (151.50, 57.90)
- warn paste (top paste): SMD pad with no paste (J11.4, net HERE1, 6.40 mm2): check it is a test pad or meant to be bare at (148.50, 57.90)
- warn paste (top paste): SMD pad with no paste (J11.5, net GND, 6.40 mm2): check it is a test pad or meant to be bare at (145.50, 57.90)
- warn paste (top paste): SMD pad with no paste (J11.6, net EDGE1, 6.40 mm2): check it is a test pad or meant to be bare at (142.50, 57.90)
- warn paste (top paste): SMD pad with no paste (J11.MP, net GND, 5.20 mm2): check it is a test pad or meant to be bare at (161.50, 53.55)
- warn paste (top paste): SMD pad with no paste (J11.MP, net GND, 5.20 mm2): check it is a test pad or meant to be bare at (138.50, 53.55)
- warn paste (top paste): SMD pad with no paste (J41.1, net EDGE4, 6.40 mm2): check it is a test pad or meant to be bare at (107.90, 92.50)
- warn paste (top paste): SMD pad with no paste (J41.2, net GND, 6.40 mm2): check it is a test pad or meant to be bare at (107.90, 95.50)
- warn paste (top paste): SMD pad with no paste (J41.3, net DETECT4, 6.40 mm2): check it is a test pad or meant to be bare at (107.90, 98.50)
- warn paste (top paste): SMD pad with no paste (J41.4, net HERE4, 6.40 mm2): check it is a test pad or meant to be bare at (107.90, 101.50)
- warn paste (top paste): SMD pad with no paste (J41.5, net GND, 6.40 mm2): check it is a test pad or meant to be bare at (107.90, 104.50)
- warn paste (top paste): SMD pad with no paste (J41.6, net EDGE4, 6.40 mm2): check it is a test pad or meant to be bare at (107.90, 107.50)
- warn paste (top paste): SMD pad with no paste (J41.MP, net GND, 5.20 mm2): check it is a test pad or meant to be bare at (103.55, 88.50)
- warn paste (top paste): SMD pad with no paste (J41.MP, net GND, 5.20 mm2): check it is a test pad or meant to be bare at (103.55, 111.50)
- warn paste (top paste): SMD pad with no paste (J31.1, net EDGE3, 6.40 mm2): check it is a test pad or meant to be bare at (142.50, 142.10)
- warn paste (top paste): SMD pad with no paste (J31.2, net GND, 6.40 mm2): check it is a test pad or meant to be bare at (145.50, 142.10)
- warn paste (top paste): SMD pad with no paste (J31.3, net DETECT3, 6.40 mm2): check it is a test pad or meant to be bare at (148.50, 142.10)
- warn paste (top paste): SMD pad with no paste (J31.4, net HERE3, 6.40 mm2): check it is a test pad or meant to be bare at (151.50, 142.10)
- warn paste (top paste): SMD pad with no paste (J31.5, net GND, 6.40 mm2): check it is a test pad or meant to be bare at (154.50, 142.10)
- warn paste (top paste): SMD pad with no paste (J31.6, net EDGE3, 6.40 mm2): check it is a test pad or meant to be bare at (157.50, 142.10)
- warn paste (top paste): SMD pad with no paste (J31.MP, net GND, 5.20 mm2): check it is a test pad or meant to be bare at (138.50, 146.45)
- warn paste (top paste): SMD pad with no paste (J31.MP, net GND, 5.20 mm2): check it is a test pad or meant to be bare at (161.50, 146.45)
- warn paste (top paste): SMD pad with no paste (TP5.1, net LED_DATA, 1.76 mm2): check it is a test pad or meant to be bare at (175.40, 116.40)
- warn paste (top paste): SMD pad with no paste (TP3.1, net 3V3, 1.76 mm2): check it is a test pad or meant to be bare at (127.10, 95.80)
- warn paste (top paste): SMD pad with no paste (TP1.1, net 5V, 1.76 mm2): check it is a test pad or meant to be bare at (160.40, 100.00)
- warn silk (top silk): 3 top silk strokes run onto mask openings (0.13 mm2 in all); JLC clips silk off pads, so check refs and polarity marks are still readable at (121.72, 75.37)

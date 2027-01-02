# Order notes: ledring

Made 2026-12-31 by tools/fab/make_fab.sh from board file ledring.kicad_pcb, sha256 cdb9caf70f1681d8.
These files belong to that one board file. If the board changes, make the whole set again.

**Nothing here has been ordered. The owner places every order.**

## Gates

| Gate | Result | Note |
|---|---|---|
| Board: DRC on refilled copper, pads against the netlist | pass | next section |
| Gerber DFM on the zip | pass, 8 warnings | rule set `jlc_2l_1oz`, chosen from the board file (2 copper layers, 1 oz outer copper) |
| Sourcing: order codes, stock, values | pass, 4 warnings | `sourcing.md`, catalogue of 2026-12-30 |

## Board options to set on the order form

Read from the board file. The form's defaults are not this board: set every line.

- Layers: **2** (F.Cu, B.Cu).
- Size: **130.00 x 129.51 mm** (measured on the gerbers; corrected by hand, the script printed 129.75).
- Thickness: **1.6 mm**.
- Outer copper: **1 oz**.
- Stack-up: **not named in the design files.** Choose one that matches the build below, or ask the designer.
- Build in the board file (mm): F.Cu 0.035 / core 1.51 / B.Cu 0.035.
- Impedance control: **none** (USB-C is used for power only).
- Finish: HAL lead-free.
- Vias: tented both sides, not filled. Any "open via" paste warning in the DFM section needs filled and capped vias on the order, or an accepted reason here.

## Pre-fab gate: pass

- DRC on the refilled board: 0 errors, 0 unconnected.
- Warnings, by kind: lib_footprint_issues 93.
- Board pads against the code netlist: 0 differences.
- Parts on the bottom side (project rule: top only): none.

## Files

- `ledring-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files.
- `ledring-bom.csv`: 11 lines, 89 parts fitted.
- `ledring-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `ledring-cpl-check.png` marks them.

## Rotations to check in JLC's placement preview

Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.

- D1 (D_SOD-123F, C19077497): flag, KiCad 180, CPL 180. rule ^D_(SMA|SMB|SMC|SOD|MELF|PowerDI)|^D_\d{4}_: usually +0 deg; diode: check cathode band against silk
- D101 (LED_PLCC_2835, C210318): flag, KiCad -90, CPL -90. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D102 (LED_PLCC_2835, C210318): flag, KiCad 90, CPL 90. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D103 (LED_PLCC_2835, C210318): flag, KiCad 105, CPL 105. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D104 (LED_PLCC_2835, C210318): flag, KiCad -165, CPL -165. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D105 (LED_PLCC_2835, C210318): flag, KiCad -75, CPL -75. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D106 (LED_PLCC_2835, C210318): flag, KiCad 15, CPL 15. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D107 (LED_PLCC_2835, C210318): flag, KiCad -70, CPL -70. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D108 (LED_PLCC_2835, C210318): flag, KiCad -13.5294, CPL -13.5294. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D109 (LED_PLCC_2835, C210318): flag, KiCad 38.7, CPL 38.7. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D110 (LED_PLCC_2835, C210318): flag, KiCad 99.4118, CPL 99.4118. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D111 (LED_PLCC_2835, C210318): flag, KiCad 155.882, CPL 155.882. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D112 (LED_PLCC_2835, C210318): flag, KiCad -147.647, CPL -147.647. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D201 (LED_PLCC_2835, C210318): flag, KiCad 30, CPL 30. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D202 (LED_PLCC_2835, C210318): flag, KiCad -150, CPL -150. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D203 (LED_PLCC_2835, C210318): flag, KiCad 135, CPL 135. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D204 (LED_PLCC_2835, C210318): flag, KiCad -135, CPL -135. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D205 (LED_PLCC_2835, C210318): flag, KiCad -45, CPL -45. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D206 (LED_PLCC_2835, C210318): flag, KiCad 45, CPL 45. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D207 (LED_PLCC_2835, C210318): flag, KiCad -51.1765, CPL -51.1765. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D208 (LED_PLCC_2835, C210318): flag, KiCad 5.29412, CPL 5.29412. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D209 (LED_PLCC_2835, C210318): flag, KiCad 61.7647, CPL 61.7647. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D210 (LED_PLCC_2835, C210318): flag, KiCad 118.235, CPL 118.235. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D211 (LED_PLCC_2835, C210318): flag, KiCad 174.706, CPL 174.706. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D212 (LED_PLCC_2835, C210318): flag, KiCad -128.824, CPL -128.824. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D301 (LED_PLCC_2835, C210318): flag, KiCad 150, CPL 150. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D302 (LED_PLCC_2835, C210318): flag, KiCad -30, CPL -30. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D303 (LED_PLCC_2835, C210318): flag, KiCad -15, CPL -15. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D304 (LED_PLCC_2835, C210318): flag, KiCad 75, CPL 75. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D305 (LED_PLCC_2835, C210318): flag, KiCad 165, CPL 165. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D306 (LED_PLCC_2835, C210318): flag, KiCad -105, CPL -105. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D307 (LED_PLCC_2835, C210318): flag, KiCad 147.647, CPL 147.647. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D308 (LED_PLCC_2835, C210318): flag, KiCad -155.882, CPL -155.882. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D309 (LED_PLCC_2835, C210318): flag, KiCad -99.4118, CPL -99.4118. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D310 (LED_PLCC_2835, C210318): flag, KiCad -38.7, CPL -38.7. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D311 (LED_PLCC_2835, C210318): flag, KiCad 13.5294, CPL 13.5294. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- D312 (LED_PLCC_2835, C210318): flag, KiCad 70, CPL 70. rule ^LED_: usually +0 deg; LED: check cathode mark against silk
- J1 (USB_C_Receptacle_HRO_TYPE-C-31-M-12, C165948): flag, KiCad 0, CPL 0. rule ^USB_C_Receptacle_HRO_TYPE-C-31-M-12: usually +180 deg; HRO TYPE-C-31-M-12 model usually shows turned 180
- Q1 (SOT-23, C20917): flag, KiCad 112.5, CPL 112.5. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q2 (SOT-23, C20917): flag, KiCad 120, CPL 120. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned
- Q3 (SOT-23, C20917): flag, KiCad 126, CPL 126. rule ^SOT-23(_|$|-3): usually -90 deg; SOT-23 3-pin: often shown turned

## Not fitted

none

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
| ring | warn |
| paste | pass |
| silk | pass |

Board 130.00 x 129.51 mm, 2 copper layers, 287 holes, smallest drill 0.30 mm.
Large pads, paste cover: D106.1, net K106 4.8 mm2 100 %; D311.1, net K311 4.8 mm2 100 %; D306.1, net K306 4.8 mm2 100 %; D110.1, net K110 4.8 mm2 100 %; D310.1, net K310 4.8 mm2 100 %; D207.1, net K207 4.8 mm2 100 %; D302.1, net K302 4.8 mm2 100 %; D108.1, net K108 4.8 mm2 100 %; D205.1, net K205 4.8 mm2 100 %; D307.1, net K307 4.8 mm2 100 %; D103.1, net K103 4.8 mm2 100 %; D305.1, net K305 4.8 mm2 100 %; D201.1, net K201 4.8 mm2 100 %; D202.1, net K202 4.8 mm2 100 %; D111.1, net K111 4.8 mm2 100 %; D301.1, net K301 4.8 mm2 100 %; D203.1, net K203 4.8 mm2 100 %; D105.1, net K105 4.8 mm2 100 %; D109.1, net K109 4.8 mm2 100 %; D102.1, net K102 4.8 mm2 100 %; D204.1, net K204 4.8 mm2 100 %; D304.1, net K304 4.8 mm2 100 %; D308.1, net K308 4.8 mm2 100 %; D210.1, net K210 4.8 mm2 100 %; D112.1, net K112 4.8 mm2 100 %; D101.1, net K101 4.8 mm2 100 %; D206.1, net K206 4.8 mm2 100 %; D209.1, net K209 4.8 mm2 100 %; D309.1, net K309 4.8 mm2 100 %; D212.1, net K212 4.8 mm2 100 %; D107.1, net K107 4.8 mm2 100 %; D208.1, net K208 4.8 mm2 100 %; D104.1, net K104 4.8 mm2 100 %; D312.1, net K312 4.8 mm2 100 %; D303.1, net K303 4.8 mm2 100 %; D211.1, net K211 4.8 mm2 100 %.

- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (145.68, 148.86)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (154.32, 148.86)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (145.68, 144.68)
- warn ring (top copper): top ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (154.32, 144.68)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (145.68, 148.86)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (154.32, 148.86)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (145.68, 144.68)
- warn ring (bottom copper): bottom ring 0.200 mm on a 0.60 mm hole (J1.SH, net GND) at (154.32, 144.68)

## For the owner

- Set: 2 layers, 1.6 mm, 1 oz, **white** solder mask (black print), lead-free HAL, no impedance control. The bottom is bare of parts.
- Accepted warnings: the 0.20 mm ring on the USB-C shell slots is the footprint's own; JLC's minimum is 0.18 mm.
- Vias are tented and none sits in a solder pad.
- In the placement preview check the 36 LEDs (notched corner = cathode = the side printed "-"), D1 (band towards the USB-C connector), Q1 to Q3, J1 (mouth in the cutout) and SW1 (ON towards the board centre).
- Not checked: JLC's own file check, and the fit in the printed base.

# Round r4 layouts redone: vias out of small pads (2026-12-27)

The r4 boards (Opus 5.6) had 38 to 54 vias inside small solder pads, and three of the four boards here no longer matched
their designs. Redone from r4's own placement and hand copper; the old tracks were kept where they still fit. PD Tap is
held: it needs a new placement for R101 and D101. The r4 files are untouched in the project files
(`testset/suite/r4-opus56`); the new ones are in `testset/suite/r4-opus56-viafix`.

| Board | Vias in small pads | Hard rules | Soft rules | Automatic score | Changed to match the design |
|---|---|---|---|---|---|
| sensor | 46 -> 0 | 5/5 -> 5/5 | 22/25 -> 22/25 | 83.2 -> 83.2 of 85 | R401, R402 are 1206; C402, C403, R403 moved 0.6 mm for them |
| usbdev | 51 -> 0 | 7/7 -> 7/7 | 28/30 -> 28/30 | 63.9 -> 63.7 of 65 | nothing |
| hbridge | 54 -> 0 | none | 8/9 -> 8/9 | HB_OLD -> HB_NEW of 85 | values of L301 (22u) and U301 only |
| hvboost | 38 -> 0 | 12/13 -> 13/13 | 9/9 -> 9/9 | 63.6 (gate fail) -> 80.1 of 85 | U403, R406, R407 added; values of C206 and R204 |

All four: 0 DRC errors, 0 open nets, every gate line passes. Both columns are graded with the same kit on the same day, so
r4's own scores (older grader) differ. One run each, model only. The picture gate was not run on either side.

- **hvboost**: the r4 board breaks the voltage-spacing rules that came after it (23 DRC errors, 3 of them left after a refill of the pours: HV_SW pads 0.94 and
  1.00 mm from the board edge where 1.25 is asked, dividers 0.60 mm from other copper where 0.64 is asked). Q201, D201, C208,
  R205 and R207 went 0.2 to 0.35 mm south for it. The clamp sits on the 3V3 trunk between regulator and MCU.
- **Hand work**: the step moved every planner via except three on usbdev (C203, C210, C211: no room, served by a via beside
  or under the chip). Vias the agent had drawn itself in pads were moved by hand: seven on hvboost, one on sensor.
- **Grader fix found on the way**: a `clearance` rule limited to layers on which its nets have no copper counted as failed
  ("nothing to measure"), so hvboost could not pass. It is met now; a net that is not on the board is still an error.
- **Still missed, as before**: sensor: ESD stubs and SIG_N plane gap; usbdev: VBUS ESD stub, USB impedance share; hbridge: one
  ground via at the input TVS where two are asked.
- The planner now also pours small supply hops. Where r4's hand tracks already made them, copper.txt switches those pours off.

Pictures: `viafix/<board>_before_after.png`.

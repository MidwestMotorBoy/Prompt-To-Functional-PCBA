# Design review of the prototype boards, 2026-12-27

Seven boards were reviewed as an outside engineer would before paying for them: the circuit, then layout, manufacture and use. Fresh
reviewers wrote 89 findings, and a second engineer per board tried to disprove each one. One was refuted, one stayed unproven, about ten
were only partly right. Everything here is a review: **no design has been changed**. None of these boards has been built, so
nothing here is confirmed on hardware. PD Tap: circuit only, because its layout is older than its circuit.

Every finding with place, evidence, fix and the sceptic's correction: [FINDINGS.md](FINDINGS.md). Raw files: `data/`.

## Can it be built as it is?

| Board | Verdict | Why |
|---|---|---|
| usbhub | **No** | The four USB-A parts are male plugs, 14 mm inside the board. The crystal's order code is 25 MHz, the hub needs 24 MHz |
| kvm, first version | **No** | HDMI sockets 18 mm apart, plugs are about 20 to 20.6 mm wide |
| kvm, second version | No blocker found, circuit only | One reviewer and no sceptic. Unplugged USB-C ports keep 5 V for seconds |
| hbridge | **Not at 10 A** | Bulk capacitors carry 1.6 to 2.4 A each and are rated 0.67 A. Fine to about 3 A |
| hvboost | Works, not safe enough at 171 V | One open via takes away feedback, clamp, monitor and warning light together |
| sensor | Yes, after labels | Nothing wrong in the circuit that blocks |
| usbdev | Yes, not as a breadboard board | Rows too far apart. Also fails the fab hole-spacing check at one place |
| pdtap circuit | Yes, with a 45 W or larger charger | Asks for 20 V although 9 V is enough |

## What to fix before ordering, per board

**usbhub**
1. Female receptacles, for example GCT USB1046-GF-0190-L-B-A (C6307429, stock not checked). Pin order is mirrored, so the top half is a new layout. Pitch 17 mm, not 15.
2. Crystal: a 24 MHz order code, for example C70590. C9006 is 25 MHz.
3. USB-C 1.01 mm further out (J101 x = 103.19). The same offset is on usbdev and pdtap.

**kvm** (all findings are with the KVM thread, which has started a second version)
1. HDMI pitch 22 mm or more. The plug width comes from two makers' drawings read as text: put a caliper on the real cable.
2. More margin in the 5 V converter, or lower port limits.
3. Second version: 2.2 kΩ from each device-port VBUS to ground; correct the bring-up plan and requirements.

**hbridge**
1. A bulk capacitor bank rated for at least 5 A rms, or a stated limit of 3 A.
2. Zero duty shorts the motor and the current misses the shunt. A DRV8701P gives a coast state. Firmware must also limit how fast duty falls.
3. A crystal for CAN. No 10 nF directly on the DAC (50 pF is the limit). A faster current-sense filter.
4. Clear the VIN pour from under the screw head at H1. Mark supply and motor terminals, which are the same part.

**hvboost**
1. Give the over-voltage path its own route to shutdown and its own connection to the output. Today it dies with a shorted or open feedback pin, and the README claims the opposite.
2. Split what hangs on the via at (149.6, 109.45) and the track to (149.6, 130.05).
3. L201 is rated 2.10 A, the current limit is 2.13 to 2.55 A.
4. A reversed 1 A supply cannot blow the 2 A fuse.
5. Print 171 V and a warning on the board, and a name at each terminal.

**sensor**
1. Function, polarity and voltage at every terminal.
2. 25 references are printed on the wrong part (C410 on C412, which is another rail).

**usbdev**
1. Header rows at 17.78 or 20.32 mm, or drop the breadboard claim.
2. Pin names. The order is this board's own invention.
3. The 0.5 A polyfuse cannot hold the board's current when warm: 1.1 A part or a load switch.
4. Hole spacing 0.365 mm at (108.47, 118.75).

**pdtap**
1. Ask for 9 V (R103 = 6.8 kΩ), which works for the CH224K and the CH224A.
2. Fit the 75 pF feed-forward capacitor of TI's 5 V design.
3. A load switch or eFuse as output switch, for a real soft start.
4. Decide the PD chip. The reviewer prefers the CH224A (R101 = R102 = 0 Ω, R103 fitted, C102 50 V, its own limits file).
5. Count about 1.1 to 1.2 W in the buck, not 0.75 W. The solver then gives 76 K rise against a 60 K budget.
6. From the later trial review of the old layout, not checked by a sceptic: Q301's gate and drain pads are 0.14 mm apart where TI leaves 0.35 mm.

## On every board

- No connector names (except on the kvm) and no test points, although each has a bring-up plan full of measurements.
- C501 and its relatives name a 6.3 V part number beside a 16 V order code on sensor, hbridge, hvboost and pdtap. The order code is the good one.
- Hand-soldered ground pins join solid planes, so they are hard to solder.

## What was right

Pin maps, decoupling, hot loops, ground planes and fast pairs held up. Board DRC and the netlist comparison pass on all six
routed boards. The sceptic round confirmed most findings but also stopped several fixes that would have broken a board.

## What was not checked

- Makers' drawings of the HRO USB-C, GCT, Würth and Molex connectors: not readable from here.
- Numbers marked `web` were first read through a text summary. The original PDFs were read later the same day for these, and all
  agree: LMR33640 limits (4.8 A, 3.9 A min), TPS2561 limit equations and no output discharge, TPS3839L30 2.63 V and G33 3.003 V min,
  USB251xB 24 MHz ±350 ppm and 3.0 V min, TPS2054B 0.7 to 1.3 A, TUSB8041 3 ms reset, TS3DV642 pin 16 = SEL1. The others stay `web`.
- Live stock and prices. JLC's real 2 oz limits: the rule set for hbridge is marked unverified.
- hvboost: the frequency foldback at a shorted feedback pin, which decides how far above 250 V the output would go.
- kvm first version was tested against a stand-in fab rule set.

## What this turned into

- `tools/review/usecheck.py`: finds the plugs, spacing, edges, screw heads, missing labels and test points by itself.
- `tools/fab`, `tools/sourcing`: DFM rules follow the board's stack-up, a check that did not run stands on top of the order notes, crystal frequency and part number are compared with the order code.
- Skills `circuit-as-code`, `design-review`, `high-speed-pairs`, `fab-package`, linked from the older ones.
- One trial of the review skill against a reviewer without it: `skills/design-review/SKILL.md`, last section.

# All findings, with the sceptic's word on each

Generated from `data/*.json`. Order: severity after the sceptic. Where the sceptic corrects a finding or its fix, the correction wins.

## usbhub

- **improve, found by the sceptic: The plug-in charge counts the capacitors behind the LDO too, and may exceed the USB inrush limit.** The circuit review lists '4.7 uF + 0.2 uF after the bead stays under 10 uF' as checked OK. The LDO passes the charge of the 3V3 side as well: C102, C208, C205 = 3 x 4.7 uF plus about 0.2 uF = 14.3 uF to 3.3 V. Charge = 4.9 x 5 + 14.3 x 3.3 = 72 uC against 10 uF x 5 V = 50 uC. Nominal values; DC bias lowers them. The rule that charge behind a regulator counts (USB 2.0 section 7.2.4.1) is from memory. The checklist asks for these three capacitors, so real hosts very likely accept it. Fix: Measure plug-in current at bring-up; if it matters, reduce C102 to 2.2 uF (the LDO's minimum) or add a soft-start load switch.

### usbhub-C1 blocks (confirmed, also usbhub-L1): The four downstream USB-A connectors are male plugs, not receptacles, and they sit 14 mm inside the board edge

- Where: J311, J321, J331, J341 (CNC Tech 1001-011-01101) at x 115/130/145/160, y 110.4, rotation 90, top edge y = 100
- Evidence: The footprint in clean.kicad_pcb (line ~2621) carries the description 'USB type A Plug, Horizontal, http://cnctech.us/pdfs/1001-011-01101.pdf'. DigiKey product 3064739 lists it as 'USB-A (USB TYPE-A) USB 1.1 Plug Connector 4 Position' and JLCPCB C2943127 lists 'Gender: Male' (two distributor pages, web). README and top.py call it a receptacle. Placement is wrong for a plug too: the footprint draws a 'PCB Edge' line on Dwgs.User at local x = -3.8; at rotation 90 that is y = 110.4 + 3.8 = 114.2, but the board edge is y = 100. The body front (local x = 10.9) lands at y = 99.5, so 14.2 mm of the metal tongue lies over solid PCB. README open item 7 only questions the edge position, not the gender.
- Consequence: The board arrives with four male plugs lying flat on the PCB. No flash drive, mouse or cable can be plugged into any downstream port, and a female extension cannot slide over the shell because the PCB is underneath. The hub has zero usable ports.
- Fix: Choose a horizontal USB-A 2.0 RECEPTACLE that JLC stocks, take its footprint from its drawing, put the footprint's PCB-edge line on y = 100, then re-place U3k2/C3k3 and re-route the four pairs (pad order may be mirrored against a plug, so check 1-VBUS 2-D- 3-D+ 4-GND from the drawing). At the same time review the 15 mm port pitch: many A plugs and sticks are about 16 mm wide or more (memory).
- Sceptic, correction: 'Pad order may be mirrored' is certain, not possible: VBUS/GND and D-/D+ all swap sides. The 15 mm pitch cannot stay: USB1046 courtyards overlap by 0.5 mm; the through-hole females with 3.0-3.5 mm shell pads (Connfly DS1095, Kycon, Molex, Stewart, TE) are 16.1-16.9 mm wide over the pads, so neighbours' shell pads overlap at 15 mm.
- Sceptic, on the fix: Right direction, incomplete. Named part: GCT USB1046-GF-0190-L-B-A, female USB 2.0 Type-A, SMD signal pins with through-hole shell legs, KiCad Connector_USB:USB_A_Receptacle_GCT_USB1046, LCSC C6307429 (code from the LCSC page address in a web search; stock and maker's drawing NOT read). Place at rot 180, y=105.45 (edge line on y=100; mouth 1.28 mm proud), signal pads at y=111.2-114.2, about 7 mm of board depth gained. Pin order left to right becomes GND, D+, D-, VBUS. At each U3k2 swap I/O1 and I/O2 (pads 1/6 to D-, 3/4 to D+; the channels are equal) and move C3k3/C3k4 to the right-hand side. The D+/D- order must then be reversed once on the way to the hub (see L1). Pitch and holes: see L2.

### usbhub-C2 blocks (confirmed): The crystal's order code C9006 is a 25 MHz part; the hub needs 24 MHz

- Where: Y201, nets XTALIN / XTALOUT (U201.33 / U201.32); fab/usbhub-bom.csv last line
- Evidence: The BOM pairs 'LCSC C9006' with 'MPN X322524MOB4SI, 24MHz 12pF'. LCSC's page for C9006 is X322525MOB4SI, 25 MHz, 12 pF, 3225 (several LCSC and JLCPCB pages agree). X322524MOB4SI, 24 MHz, 12 pF is LCSC C70590 (LCSC page). JLCPCB assembles by LCSC number. USB2514B needs 24.000 MHz (Microchip QFN checklist p.15). Error: 25/24 = +4.17 % = 41,667 ppm, against the +/-500 ppm that USB 2.0 allows on the high-speed bit rate. README item 6 says the code is from memory but not that it is wrong.
- Consequence: All voltages are right, the crystal oscillates cleanly, and the host never enumerates the hub ('device descriptor read' errors). The fault only shows by measuring 25 MHz or reading the can marking.
- Fix: Change Y201 LCSC to C70590 (same series, 12 pF, 3225); keep C213/C214 = 18 pF. Confirm MPN and frequency on the part page before ordering.
- Sceptic, correction: none
- Sceptic, on the fix: Yes. Only the LCSC field changes (C9006 to C70590); footprint 3225-4 and C213/C214 stay. Check stock and ESR on the page.

### usbhub-L2 should_fix (confirmed): The four USB-A ports are 15 mm apart, less than the 16 mm a standard Type-A plug housing may be wide

- Where: J311/J321/J331/J341 centres x = 115, 130, 145, 160 mm (mech.json 'fixed'); top edge
- Evidence: Pitch 130 - 115 = 15.0 mm. Wikipedia's 'USB hardware' page gives the USB limit for a Standard-A overmold as 16 x 8 mm (web, one source). Two full-size plugs need 16 mm plus clearance, so they collide by 1 mm. After the change in finding L1 the connectors themselves also get tight: the USB1046 flange is 14.5 mm wide in KiCad's footprint, leaving 0.5 mm between shells.
- Consequence: Slim cable plugs fit side by side; wide sticks, wireless dongles and moulded plugs block the next port or cannot be pushed in together.
- Fix: While the connectors are being replaced, use a pitch of at least 17 mm. Four ports then span 51 + 14.5 = 65.5 mm of the 72 mm board, so move H1 and H2 (x = 102.5 and 169.5) down from the top edge or widen the board to about 80 mm. A stacked dual receptacle is the alternative.
- Sceptic, correction: The 'side effect' (0.5 mm between shells) is in fact a courtyard violation. The board width is enough; only the top two holes are in the way.
- Sceptic, on the fix: Yes. Concrete: 17 mm pitch, 72 mm width kept, H1 and H2 moved to about y=117.3 (x=102.5 and 169.5): below the connector courtyards (end y=114.7) and above J101's (starts y=122.6). Fallback if the holes must stay: 15.5 mm pitch needs 62 mm and fits between the hole courtyards (105.0-167.0), but wide plugs then collide.

### usbhub-L3 should_fix (partly): The USB-C receptacle's mouth is 0.55 mm behind the board edge, so the cable's housing meets the board before the plug is fully home

- Where: J101 (104.2,128.0) rot -90, left edge x = 100.0
- Evidence: KiCad F.Fab body front is at local y = +3.65, which is x = 104.2 - 3.65 = 100.55 mm; the board edge is x = 100.00. The board therefore sticks out 0.55 mm in front of the mouth. Vertical overlap: a Type-C overmold is up to about 6.5 mm high (memory) and the receptacle about 3.2 mm high (3.21 in a third-party library file), so the housing reaches about 1.6 mm below the board's top face, straight in front of the 1.6 mm board edge. The normal gap between housing and mouth when mated is only a few tenths of a millimetre (memory). The maker's drawing could not be read here.
- Consequence: With thick-housed cables the plug stops up to about half a millimetre early: weak latch, a cable that falls out or an intermittent upstream link.
- Fix: Move J101 left so that the mouth is flush or up to about 0.5 mm proud: x = 103.65 (flush) to 103.15. First check the maker's drawing for the front shell legs: at x = 103.15 their pads would start at 101.30, still 1.3 mm from the edge. pdtap and usbdev use the same x = 104.2 offset, so correct them together.
- Sceptic, correction: State it as 'mouth recessed 0.55 mm, plug seating not proven'. Not a proven latch fault.
- Sceptic, on the fix: Yes and cheap since the board is laid out again: x=103.65 (flush). At 103.15 the front shell pads start at x=101.30, 1.3 mm from the edge: arithmetic right. R101, R102, U101 and the VBUS link move with it. Take the final value from the HRO drawing; same change on pdtap and usbdev.

### usbhub-C3 improve (partly): The reset supervisor trips at 2.63 V, below the hub's 3.0 V minimum supply

- Where: U202 TPS3839L30 (VDD = 3V3, RESET -> U201.26)
- Evidence: TPS3839 datasheet, electrical characteristics: L30 VIT- = 2.564 / 2.63 / 2.669 V. USB2514B (SMSC USB251xB Rev 2.3, operating conditions): VDD33 and VDDA33 3.0 to 3.6 V. A window of 3.0 - 2.564 = 0.44 V exists where the hub runs out of spec and is not reset. With the AP7361C's low dropout (0.36 V at 1 A) that needs 5V at roughly 2.7 to 3.1 V, which a host port in current limit or a plug being pulled out slowly can give. The K33 variant is 2.857 / 2.93 / 2.974 V, the G33 variant 3.003 / 3.08 / 3.126 V.
- Consequence: After a short brown-out (shorted downstream device, weak cable) the hub can hang with 3V3 back at 3.3 V and no reset; the user must unplug it.
- Fix: Fit TPS3839G33DBZR (3.08 V; the LDO's +/-1 % low limit is 3.27 V, so margin is about 0.14 V after the 3.126 V maximum threshold) or, with more ripple margin, TPS3839K33DBZR (2.93 V). Same SOT-23 pinout.
- Sceptic, correction: Severity should_fix to improve. The G33 margin is overstated: the AP7361C's +/-1 % is at 25 C only; typical 100 ppm/K adds about 0.02 V at 85 C, and G33 releases at up to 3.126 + 0.031 = 3.157 V, against a 3V3 low of about 3.247 V before load regulation. That leaves 0.09 V, and up to 0.03 V less if the data sheet's +/-1 % load regulation is all used, not 0.14 V.
- Sceptic, on the fix: Yes: same pinout, a free change because U202 has no order code yet. G33 is the only variant that never lets the hub run below 3.0 V; margin 0.06-0.09 V is thin but positive. K33 releases at 3.0 V maximum and leaves 0.14 V uncovered.

### usbhub-C4 improve (confirmed): The power budget does not close: the hub draws more than assumed and each port switch limits at 0.7 to 1.3 A, not near 0.5 A

- Where: U301 TPS2054BDR, U201, nets 5V / VBUS; README open item 5 and the 0.12 A operating point
- Evidence: USB251xB data sheet Rev 2.3, supply current: high-speed host 70 typ / 80 max mA for one port, +25 mA for each further port = 80 + 3 x 25 = 155 mA (typ 145 mA), not 100 to 120 mA. Add four 100 mA devices: 0.555 A, over the 0.5 A of a USB 2.0 port. TPS2054B data sheet: short-circuit limit 0.7 / 1.0 / 1.3 A over temperature, OC deglitch 4 to 15 ms; README says 'Each switch limits near 0.5 A'. A shorted port therefore pulls up to 1.3 A plus the hub from the upstream port for up to 15 ms before the hub can act.
- Consequence: With four active 100 mA devices the hub is over its cable budget. A shorted device on one port can trip the host's own limit and drop all four ports, although the board has per-port switches.
- Fix: Correct 3V3 to 0.16 A in top.py, budgets.json and the README, and state the true switch limit. If fault isolation matters, use adjustable-limit switches set just above the port rating. If four real devices must run at once, add the self-powered input already named in README item 5.
- Sceptic, correction: The bus-powered budget itself is README item 5; new are the hub current and the true switch limit. A shorted port can draw 1.3 A plus the hub upstream.
- Sceptic, on the fix: Yes. Also change U102's declared heat from 0.23 W to (5.25 - 3.3) x 0.16 = 0.31 W and VDDA33's current in top.py, then run the gates again.

### usbhub-C5 improve (confirmed, also usbhub-L6): There is no test point on the board, so the first bring-up steps need probing on 0402 pads and QFN pins

- Where: Whole board: 0 test-point footprints. Nets 3V3, VDDA33, 5V, RESET_N, CRFILT, PLLFILT, PRTPWR1-4, OCS_N1-4, SCL/CFG_SEL0, SDA/NON_REM1
- Evidence: grep of clean.kicad_pcb finds no TestPoint footprint and the BOM has no header. There is no bringup folder. The only indicator is D101 on 3V3, which says nothing about enumeration or port state. The hub needs no firmware, so its only health signals are the rails, RESET_N, the clock and PRTPWRx.
- Consequence: When the hub does not enumerate, the person has to hold a probe on a 0.5 mm pitch QFN or 0402 pads to tell reset, clock, strap and supply faults apart.
- Fix: Add 1 mm test pads for GND, 5V, 3V3, RESET_N and at least PRTPWR1; the unused area at y 100 to 114 shrinks when C1 is fixed, so reserve room along the lower right. Optional: pads on SCL/SDA for SMBus configuration.
- Sceptic, correction: The free area is not lost when C1 is fixed: USB1046 ends at y=114.2 where the plug ends at 121.3, so about 7 mm more depth becomes free.
- Sceptic, on the fix: Yes; merge with L6's list.

### usbhub-L4 improve (partly): A 1 mm wide VBUS track and D+ run under the metal shell of the USB-C receptacle with only solder mask between them

- Where: VBUS track F.Cu x = 105.3, y = 126.1-129.9, 1.0 mm wide, plus its two 0.3 mm feeds at y = 125.8 and 130.2; USB_UP_DP link at x = 107.24, y = 127.75-128.75; J101 body x = 100.55-107.85
- Evidence: The body is 7.3 mm deep, x = 100.55 to 107.85, so both pieces are fully under it. The shell is tied to GND (pads SH). The mask in the board stack is 0.01 mm thick. Whether this shell's underside touches the board was not confirmed (drawing not readable), so this is a risk, not a proven short. VBUS here is upstream of FB101 and there is no fuse on the board.
- Consequence: A mask scratch, pinhole or solder ball under the shell shorts the host's 5 V to ground. It cannot be seen or repaired without removing the connector.
- Fix: Join the two VBUS pad groups outside the shell: two vias behind the pad row (x > 109.2) and a short B.Cu track, which the board already does at (110.7,128.55)-(110.7,130.45). Bring the D+ loop out on B.Cu in the same way, or confirm from the drawing that the shell stands clear of the board.
- Sceptic, correction: Correct as a risk only; the finding already says so.
- Sceptic, on the fix: VBUS part: yes. D+ part: a B.Cu loop adds two vias to a 480 Mbit/s net; do that only if the drawing shows no standoff.

### usbhub-L5 improve (partly): Nine open vias sit inside the nine solder-paste windows of the hub's exposed pad, its only VSS connection

- Where: U201 pad 37, 3.7 x 3.7 mm at (137.5,134.0); GND vias at x = 136.0/137.5/139.0, y = 132.6/134.0/135.4, 0.3 mm drill
- Evidence: Paste windows are 0.99 x 0.99 mm at x = 136.27/137.5/138.73, y = 132.77/134.0/135.23, so each via centre is inside one (offset at most 0.32 mm). The board setup has plugging, filling and capping off, and the pad's mask opening exposes the vias on top. Solder per window at a 0.12 mm stencil and 50 % metal: 0.99 x 0.99 x 0.12 x 0.5 = 0.059 mm3. A 0.3 mm hole through 1.6 mm holds 0.113 mm3, about twice that. The packet's pin table shows no other VSS pin on U201. dfm.md reports this only for U102's tab.
- Consequence: Some boards may have thin or voided solder under the hub. Because the pad is the only ground, a bad one shows as a hub that enumerates sometimes. Many boards with open 0.3 mm vias do solder well.
- Fix: Move the vias to the gaps between the paste windows (x = 136.88 and 138.12, y = 133.38 and 134.62) and to the pad's rim, or order filled and capped vias.
- Sceptic, correction: The first fix shorts the board as routed: vias at x=136.88 and 138.12 land on the B.Cu tracks USB_DN2_DP (x=136.90, y=130.5-137.75) and USB_DN3_DM (x=138.10), overlapping by 0.335 mm.
- Sceptic, on the fix: Not as written. For the present routing order plugged/filled and capped vias. If the pairs are routed again (needed for C1) and no longer pass under the hub, the gap positions work.

## kvm

- **improve, found by the sceptic: The names of the two middle copper layers are swapped against their contents, also in the gerber file names.** clean.kicad_pcb names In2 'In2.Cu (3V3 + 1V1 + signal)' and In3 'In3.Cu (5V + 12V + signal)'. Filled copper: In2 = 5V 6170 mm2 and no 3V3; In3 = 3V3 7180 mm2 and 1V1 176 mm2. README.md agrees with the copper. The gerbers are called 'kvm-In2_Cu (3V3 + 1V1 + signal).g2' and 'kvm-In3_Cu (5V + 12V + signal).g3'. The .g2/.g3 order is right, so the board is electrically fine. Fix: Rename In2 to '5V + signal' and In3 to '3V3 + 1V1 + signal', then remake the fab files.

### kvm-V1 blocks (confirmed, also kvm-L1): The three HDMI sockets are 18 mm apart, but ordinary HDMI plugs are about 20 to 20.6 mm wide, so the three cables the KVM needs do not fit together

- Where: J503 (116, 107.025), J501 (134, 107.025), J502 (152, 107.025), rear edge; also set in mech.json 'fixed' and its fixed_why ('18 mm pitch')
- Evidence: Pitch = 134-116 = 152-134 = 18.0 mm. Moulded plug width, web: StarTech gives 20.19 mm (HDMIMM80AC) and 20.45 mm (HDMM30MA) (community.startech.com thread 635); the Molex cable drawing 2012390172 (farnell cad/3048135) carries '2X 20.6 +-0.2' and '2X 11.2 +-0.3', which read as plug width and height although the text extract does not label them. Two neighbouring plugs need (20.19+20.45)/2 = 20.3 mm; 18.0 mm leaves an overlap of about 2.3 mm at each of the two gaps. The sockets are in one row at one height, so the plugs cannot pass over each other. The footprint courtyard is only 17.0 mm wide (+-8.5), so DRC sees 1 mm to spare. J502 to J301 is also 18.0 mm (170-152) and tight for the same reason.
- Consequence: With usual cables the second plug will not seat beside the first: the monitor plus both computers cannot be connected at once. Only slim-hood cables, or one short extension lead, get round it.
- Fix: Put J503, J501 and J502 at 22 mm pitch or more (23 mm is comfortable) and give J502 to J301 at least 21 mm. That needs about 11 mm more width: J503 is already near hole H1 and the USB and jack positions fill the rest, so widen the 116 mm outline or move the 12 V jack to a side edge.
- Sceptic, correction: No published pitch rule and no other product's pitch was found in the searches, so '22 mm' is derived from plug width, not a standard. The stated way out 'one short extension lead' only works if its own plug is slim: the middle plug must be 2 x 18 - 20.5 = 15.5 mm wide or less when the outer two are ordinary, or all three 18 mm or less. J502 to J301 'tight for the same reason' is not shown: it needs a USB-B plug wider than about 15.4 mm, and no USB-B plug width was looked up.
- Sceptic, on the fix: Yes in principle: 22 mm pitch minimum. It is a re-layout, not a nudge: the HDMI pairs and ESD arrays must be redrawn. Keep J503 at 116 and move the others right (see L1). Measure the intended cables with a caliper first; it takes a minute and settles the inference.

### kvm-C1 should_fix (partly): The 5 V converter has no room for port faults: one shorted port uses its whole guaranteed current, two overloaded ports pull 5 V down for the hub, video and every other port

- Where: U101 LMR33640DDDA pin 8 / net 5V; U401, U402 TPS2561 pin 7 with R401 = R402 = 51k; loads U102, U103, U505
- Evidence: TI LMR33640 electrical characteristics (web): high-side limit 4.8 A min, low-side valley limit 3.9 A min; section 8.3.3 Eq. 1: maximum output is about their average = 4.35 A min (5.0 A typical). TI TPS2561 Eq. 1 (web), RILIM = 51k: 61200/51^1.056 = 963 mA min, 56000/51 = 1098 mA nominal, 52850/51^0.957 = 1227 mA max. Other loads on 5V: 1.1 V x 0.778 A / 0.85 / 5 V = 0.20 A, 3V3 0.15 A, monitor 0.055 A = 0.41 A. Normal: 4 x 0.9 + 0.41 = 4.01 A, already 100 % of the 4 A rating. One port shorted: 3 x 0.9 + 1.227 + 0.41 = 4.34 A (0 % spare). Two ports at their limit: 1.8 + 2.454 + 0.41 = 4.66 A. All four at the NOMINAL limit: 4.80 A. The TPS2561 does not fold back: it holds the limit current and only reports after 6 to 13 ms (web).
- Consequence: With several bus-powered disks, or two bad devices, 5 V sags instead of the faulty port being cut off cleanly. The LMR33640 drops into current limit, 1.1 V and 3.3 V can follow, the hub resets and all devices drop out at both the good and bad ports. Requirement FLT-001 ('the other ports shall keep working') is not met with minimum-limit silicon. This is a corner case: with typical silicon one fault is survived.
- Fix: Use a 5 to 6 A, 36 V class buck at 400 to 600 kHz (it also takes care of open item 7, the heat of U101), with an inductor rated for its current limit. Raising RILIM does not solve it: the 0.9 A port requirement needs RILIM no higher than about 54k (minimum limit 0.907 A). Alternatively lower LOAD-001 and state a total for the four ports.
- Sceptic, correction: FLT-001 speaks of 'a USB device' shorting: with one shorted port 4.33 A is still just under the 4.35 A minimum, so the requirement is met with no margin, not broken. Two faults at once with minimum silicon do exceed it; typical silicon (5.0 A) survives. A dead short also heats the TPS2561 (about 5 V x 1.2 A = 6 W) into thermal cycling, and the hub can switch the port off after the flag, so the overload is brief. The solid part is that the declared normal load, 4.01 A, is 100 % of a 4 A part which already misses the heat target (README open item 7, known).
- Sceptic, on the fix: Right: a 5 to 6 A buck at 400 to 600 kHz solves this and the known heat problem together; or lower the per-port or total port current in LOAD-001. R401/R402 can not solve it (54k gives 906 mA minimum), as stated.

### kvm-C2 improve (confirmed): The hub reset from R203 and C272 is not guaranteed to last TI's 3 ms after 1.1 V is stable, and 1.1 V is made to come up last

- Where: U201 pin 50 (GRST_N), R203 10k, C272 1u; U102 pin 1 (EN) = 3V3
- Evidence: TI TUSB8041 power-up timing (web, asked twice): GRSTz must stay low 3 ms after BOTH supplies are stable, and an active reset is required when VDD33 is stable before VDD. Here VDD is always second because U102 EN = 3V3. TLV62569 EN high level is 0.95 to 1.2 V and soft start 0.8 ms (web). The RC starts with 3V3. GRSTz is only guaranteed 'low' below VIL = 0.8 V: t = 10k x 0.9 uF x ln(3.3/2.5) = 2.5 ms from 3V3 (an internal pull-up makes it shorter), less about 0.8 ms soft start leaves about 1.7 ms. With a threshold near mid-scale (1.4 to 1.65 V) it is about 4 to 5.4 ms after 1.1 V, so most boards work.
- Consequence: With a blank controller (the promised first test, FLT-003) this RC is the only reset. An unlucky or cold board may sample its straps wrongly or not enumerate until power is cycled. Firmware can hide it by holding HUB_RST low.
- Fix: C272 = 4.7 uF 6.3 V X5R (0402 or 0603): about 11 ms from 3V3 even to 0.8 V. Or drive GRST_N from an open-drain supervisor or a converter power-good on 1V1. Keep the firmware's own reset pulse at 10 ms or more.
- Sceptic, correction: none
- Sceptic, on the fix: 4.7 uF is fine: with -20 % it still gives about 10 ms to 0.8 V, and R204 limits the controller's discharge current to 33 mA peak.

### kvm-C3 improve (confirmed): 5 V is set to 5.02 V while the power budget assumes 5.1 V, so a fully loaded port can fall just under 4.75 V

- Where: U101 FB divider R102 100k / R103 24.9k; nets 5V, P1_VBUS to P4_VBUS; requirements.yaml budgets.power outputs v: 5.1
- Evidence: Nominal 1.0 x (1 + 100/24.9) = 5.016 V. Lowest: reference 0.985 V (limits/LMR33640.json, TI) and 1 % resistors: 0.985 x (1 + 4.016 x 0.98) = 4.862 V. Less TPS2561 70 mohm max over temperature x 0.9 A (web) = 63 mV, less the board's own 60 mV copper figure (requirements copper_why) = 4.74 V at the socket, before contact and ground-return drops. The USB 2.0 floor at a high-power port is 4.75 V (memory; the project's requirements file uses the same number). The budget lists the port outputs at 5.1 V, which nothing on the board produces.
- Consequence: A bus-powered disk on a long cable sees low voltage and may reset, at full load on an unlucky board only.
- Fix: R103 = 24.3k 1 %: 5.115 V nominal, 4.96 V low and 5.28 V high, inside 5.5 V for the TLV62569 input and the 5.5 V USB limit. Change the expected value in top.py from 5.02 to 5.115.
- Sceptic, correction: All worst cases together, so rare.
- Sceptic, on the fix: Yes; also change top.py's expected value and the budget's 5.1 V, as said. 5.275 V is above the old 5.25 V USB limit by 25 mV at no load, below 5.5 V.

### kvm-C4 improve (confirmed): The hub's 'computer present' input is only a firmware decision: with a blank or hung controller the hub drives USB lines into a computer that is off or unplugged

- Where: U201 pin 48 (HUB_VBUS) from R205 10k to 3V3, R206 47k, R207 10k; U1_VBUS and U2_VBUS reach only U601 pins 7 and 8
- Evidence: HUB_VBUS = 3.3 x 10/67 = 0.49 V whenever the KVM has power, the same level TI's 90.9k/10k divider gives from a live 5.0 V VBUS (TUSB8041 pin table, web). R302 holds USB_OE_N low, so the USB 2.0 pair is connected as well. The hub therefore turns on its D+ pull-up, up to about 2 mA into an unpowered host (3.3 V / 1.5k, memory). The USB rule that a device may not pull up D+ without VBUS is from memory (USB 2.0 section 7.1.5). Requirement FLT-002 covers only the opposite case (KVM unpowered).
- Consequence: During the blank-controller test, or if firmware hangs: a computer that is off gets a trickle through D+; one that is plugged in after the KVM or restarted may not see a clean attach. With correct firmware there is no fault.
- Fix: Feed the hub's divider from the selected computer's real VBUS: a small analogue 2:1 switch controlled by USB_SEL, supplied from 3V3, whose inputs are the existing U1_SNS / U2_SNS half-voltage nodes, with the divider rescaled and buffered or lowered in resistance; keep HUB_ON as an open-drain 'force off'. If kept as is, make it a written firmware requirement: HUB_ON follows the selected VBUS and is low before USB_SEL changes.
- Sceptic, correction: It is a chosen trade-off for blank-board testing.
- Sceptic, on the fix: The written firmware rule is enough for a prototype: HUB_ON follows the selected VBUS. The analogue switch is not worth adding now.

### kvm-C5 improve (confirmed): A wrong 19 V or 24 V adapter destroys the input clamp although the converter behind it could survive it

- Where: J101, F101 3 A, Q101 AO4407A, D101 SMBJ15A, C101 100u 25V, U101 (36 V)
- Evidence: SMBJ15A breaks down at 16.7 to 18.5 V (limits/SMBJ15A.json), so 19 V sits across it continuously. A 65 to 90 W laptop supply can give 3.4 to 4.7 A: about 18 V x 3.4 A = 61 W in an SMB package rated a few watts continuous (memory), only slightly above the 3 A fuse's rating, so the diode fails before the fuse opens. U101 accepts 36 V. The others behind the jack: C101 25 V, Q101 30 V drain and 25 V gate (from memory in the limits file), C103/C104 50 V. Barrel plugs of 5.5 mm are common to 12, 19 and 24 V supplies (memory).
- Consequence: Someone picks up the wrong adapter: hot, dead diode, no 12 V, board back for rework. The silkscreen '12V 2.5A' is the only protection.
- Fix: Either accept it and add 'centre + , 12 V ONLY' beside J101, or make the input tolerate 24 V: SMBJ26A is too high for U101 (clamps near 42 V), so use an overvoltage cut-off (load switch or eFuse with a 14 to 15 V trip, which also replaces Q101 and limits inrush).
- Sceptic, correction: none
- Sceptic, on the fix: Printing '12 V ONLY, centre +' is enough for a prototype; the overvoltage cut-off is a later option.

### kvm-C6 improve (confirmed, also kvm-L5, kvm-V4): There is no test point or ground hook for the rails, the hub reset or the select lines on a board whose first test is all measurements

- Where: netlist: no TP reference among the 162 parts; GRST_N, HUB_VBUS, HUB_ON, HUB_RST, USB_SEL, USB_OE_N, 1V1, 3V3, 5V
- Evidence: out/netlist.json contains no TP* part. The hub reset can only be reached on 0402 parts (C272, R203, R204), HUB_ON on R205/R206, USB_SEL on R301, and 1V1 at C112 or an 0402 near the QFN. bringup/plan.md asks to measure all of them (S2JACK.V.GRST_N, HUB_RST, HUB_VBUS, HUB_ON, 1V1, PG5). To try computer 2 without firmware, USB_SEL and HDMI_SEL must be pulled up by hand on 0402 pads. 3V3 and GND are on J601, but that header is hand-fitted.
- Consequence: The first hour is spent holding needles on 0402 pads next to a 0.5 mm QFN; computer 2 cannot be tested before firmware exists without soldering wires.
- Fix: Add 1.0 to 1.5 mm top-side test pads for 5V, 3V3, 1V1, GRST_N, HUB_VBUS and two GND loops, and one 3-pin header or two solder jumpers that pull USB_SEL and HDMI_SEL to 3V3. The left half of the board has room.
- Sceptic, correction: none
- Sceptic, on the fix: Yes. Merge with L5 and V4 into one change: rail and reset pads, two ground points, two select jumpers.

### kvm-V2 improve (unproven): The monitor never sees a disconnect when the KVM switches, so HDMI 2.0 settings left by one computer can stay in force for the other

- Where: U505.4 (EN) tied to 3V3, U505.1 -> HO_5V -> J503.18; HO_HPD J503.19 -> U501.14; no MCU pin on either net
- Evidence: U505 EN is wired to 3V3 and HO_5V has only C502, J503.18 and U505.1 on it, so the monitor's +5 V is steady while U501 changes ports. HPD is the monitor's own output, so U501 only hides it from the computers (R513/R523 pull the unselected one low). For 4K60 a source writes scrambling and the 1/40 clock ratio into the monitor's SCDC registers over DDC. Linux drm kernel-doc (lkml 2605.2/09450, web) says the sink's SCDC status is reset on disconnect; here there is no disconnect at the monitor. That the sink's trigger is loss of +5 V (HDMI 2.0 section 10.4) is from memory: I could not open the specification. A related commit (lkml 2605.1/03009, web) reports a blank screen or 'no signal' when source scrambling and sink ability disagree, in the opposite direction. A source that supports SCDC normally rewrites both bits; one that only knows HDMI 1.4 never does.
- Consequence: Computer 1 at 4K60, press the button, and computer 2 with an HDMI 1.4 output (older laptop, 1080p) may give a black screen until the monitor is power-cycled or unplugged. Depends on the monitor. Firmware cannot cure it because no pin controls the monitor's 5 V.
- Fix: Drive U505.EN from a spare MCU pin (U601 pin 2 PB9/PC14 or pin 3 PC15) with a 10k pull-up to 3V3 so a blank board still works. Firmware: HDMI_EN low, monitor 5 V off for 200 ms or more, change HDMI_SEL, 5 V on, HDMI_EN high. U505 discharges its output through about 470 ohm (TI, web): 470 x 10 uF = 4.7 ms, so the drop is quick.
- Sceptic, correction: Severity down: it needs one HDMI 2.0 source at 4K60, one HDMI 1.4-only source and a monitor that does not recover by itself, and the mechanism is unproven.
- Sceptic, on the fix: Do it anyway, since it can not be added later: U505.EN to U601 pin 2 or 3 with a 10k pull-up to 3V3 keeps the blank-board behaviour. One net and one resistor.

### kvm-V5 improve (confirmed): The remote-button wire goes straight from the header to a controller pin with no series resistor or ESD part

- Where: J602.1 -> BTN -> U601.1 (PB7/PB8); J602 at (102.8, 157)
- Evidence: BTN carries only SW601, R601 (10k pull-up), C604 (100 nF to ground), J602.1 and U601.1. Every other net that leaves the board on a signal connector passes an ESD array (U5x3, U3x2, U403/U404). C604 absorbs part of a strike, but the pin and C604 connect to the wire directly. J602 is meant for a cable to a desk button people touch.
- Consequence: A static discharge at the remote button may reset or damage the controller. The board then falls back to computer 1 and the button is dead.
- Fix: Put 1k between J602.1 and the BTN node and a 5 V ESD diode from J602.1 to ground at the header. The 1k is safe for the logic: 3.3 x 1/11 = 0.3 V when pressed.
- Sceptic, correction: none
- Sceptic, on the fix: Yes; 1k against the 10k pull-up gives 0.3 V when pressed.

### kvm-V6 improve (confirmed): The select button is pressed from above, 4.5 mm in from the front edge, so in any case it cannot be reached from the front where the USB ports are

- Where: SW601 TS-1187A-B-A-B at (118, 169.5), front edge y = 174; LEDs D601/D602 at y 170.8 also face up
- Evidence: The footprint is the 4-pad surface-mount TS-1187A tactile, whose plunger points away from the board (memory; the maker's sheet was not opened). SW601's centre is 174 - 169.5 = 4.5 mm from the edge. J401/J402 open through the front edge. Requirement MECH-003 only asks that the button 'sit at the front edge'.
- Consequence: On the bare board it works by pressing down. In a case the only control needs a hole or plunger in the lid, and the LEDs need light pipes.
- Fix: Use a right-angle tactile switch with its plunger past the front edge and side-view LEDs beside it, or decide now that the lid carries the button and J602 feeds it.
- Sceptic, correction: Partly known: README open item 10 says no enclosure exists.
- Sceptic, on the fix: Decide with the enclosure; J602 already allows a panel button.

### kvm-L3 improve (confirmed): The 5 V inductor and its output capacitors stand on two separate top pours 1.03 mm apart, so all output ripple goes down to the inner layer and back through one via per capacitor

- Where: L101.2 pour (x 211.27-215.70, y 131.95-138.44), C107-C110 pour (x 204.05-215.70, y 139.47-144.55), F.Cu, net 5V
- Evidence: Distance between the two filled 5V polygons = 1.03 mm, over 4.4 mm of facing width, with nothing between them. The only link is In2: 7 vias at L101.2 (213.35-214.95, 134.35-135.95), then one 0.3 mm via in each capacitor's 5V pad (C107 213.55,141.45; C108 211.15,141.45; C109 208.75,141.45; C110 206.35,142.65). DC is fine: 4 A / 7 = 0.57 A per via. Same pattern on the GND side: one via per capacitor.
- Consequence: More switching ripple on the 5 V layer, which feeds the ports, than the 88 uF should give. Also ties the 4 A path to vias in L101's solder pad, which are the ones flagged for solder loss.
- Fix: Extend the lower 5V pour up across y 138.4-139.5 at x 211.3-215.7 (one zone). Then L101's vias can move off its pad into that strip.
- Sceptic, correction: L101.2 has 6 vias, not 7: (213.35,135.15) (213.35,135.95) (214.15,134.35) (214.15,135.15) (214.15,135.95) (214.95,135.15). 4 A / 6 = 0.67 A each, still fine. The vias in the pad are known (README open item 4).
- Sceptic, on the fix: Yes: join the two pours, then move the vias out of L101's pad.

### kvm-L4 improve (confirmed, also kvm-V3): Nothing tells the user which LED means computer 1, computer 2 or power, and the debug header has no pin names

- Where: D102 (123.6,170.8), D601 (127.0,170.8), D602 (131.0,170.8), front edge; J601 (102.8,140.0-150.16); J401/J402
- Evidence: All 12 silkscreen texts in clean.kicad_pcb: SWD, REMOTE, HDMI OUT, SELECT, HDMI 1, HDMI 2, USB-A 1/2, USB-A 3/4, USB 1, USB 2, 12V 2.5A, KVM. The LEDs carry only D102/D601/D602, and D601 and D602 are the same blue part 4 mm apart. J601 order is 3V3, SWCLK, GND, SWDIO, NRST and is not printed.
- Consequence: The selected computer can not be read from the board; the person wiring the probe must open the schematic, with 3V3 next to SWCLK.
- Fix: Silk 'PWR', '1', '2' above the LEDs near y 168.5 (move R107 or its text), and '3V3 CLK GND DIO RST' beside J601 at x 104.5.
- Sceptic, correction: none
- Sceptic, on the fix: Yes.

### kvm-L6 improve (confirmed): The order files have no assembly rails or fiducials, and connectors overhang both long edges where rails would normally go

- Where: Outline 100-216 x 100-174; J301/J302 mouth at y 98.99; J401/J402 flange about 1 mm past y 174; L101 pad to x 215.60
- Evidence: 0 fiducials in clean.kicad_pcb; no rail, panel or fiducial instruction in ORDER-NOTES.md. JLCPCB help 'how to add edge rails/fiducials for PCB assembly order' (web): both are required for standard assembly, rails at least 5 mm wide, 3 to 4 fiducials of 1 mm. USB-B overhang: shell holes y 109.29 - 10.30 = 98.99, 1.0 mm past the edge. On the right edge L101's pad ends 0.40 mm and its courtyard 0.1 mm from the edge.
- Consequence: JLC engineering stops the order with a question or adds plain rails that the overhanging connectors foul; if rails go on the short sides, breaking off stresses L101's joint.
- Fix: Supply the panel: rails 5 mm wide at top and bottom with routed relief at J301/J302/J101/J401/J402 or a gap larger than the overhang, 3 fiducials on them plus one near U201; move L101 at least 2 mm in from the edge.
- Sceptic, correction: none
- Sceptic, on the fix: Yes. If the outline is widened for the HDMI pitch, L101's edge distance is solved at no cost.

### kvm-L7 improve (confirmed): All pours and planes join pads solidly, including through-hole ground pins in three planes and one side of 17 small capacitors

- Where: J401/J402/J301/J302 GND and shell pins, J503/J501/J502 shells, J101.2/.3, J601.3, J602.2; capacitors C260-C263, C301-C304, C401, C402, C412, C432, C442, C501, C503, C504, C601
- Evidence: Every (connect_pads ...) line in the board file reads 'yes' (solid). Measured: a 0.2 mm ring round J401.4, J301.4, J601.3, J602.2, J101.2 is 100 % copper on In1, In4 and B.Cu; the same for the 2.3 mm shell pins. The 17 0402 capacitors listed have 78-100 % copper round the supply pad and 0 % top copper round the ground pad.
- Consequence: Ground pins of the USB stacks, jack and headers take a long time to wet when soldered by hand or wave: cold joints, incomplete hole fill, and a connector that is very hard to replace. Uneven heating of the 0402 parts adds some tombstone risk (lower, since the ground pad also has a via to the planes).
- Fix: Thermal relief on GND planes and pours for through-hole pads (spokes 0.4 mm or more, gap 0.25 mm), keep solid for exposed pads, vias and U101/L101/Q101; relief on 0402 pads in the 3V3/5V pours.
- Sceptic, correction: none
- Sceptic, on the fix: Yes for through-hole ground pins. Keep it solid on exposed pads and power parts.

### kvm-L2 none (refuted): The second supply pin of the HDMI switch has no bypass capacitor: both capacitors sit at pin 1, 10 mm away

- Where: U501 pin 16 (VCC) at (144.80,126.69), F.Cu; C503 (134.47,127.40), C504 (134.32,126.05); pin 1 at (137.30,126.69)
- Evidence: Board dump: nearest 3V3 capacitor pad to U501.16 is C503.1: sqrt(10.33^2+0.71^2) = 10.4 mm (pin 1: 2.9 mm). Pin 16 reaches the 3V3 sheet through one via at (145.70,128.10), 1.7 mm away. top.py line 253 binds both parts to 'U501.VCC', a name shared by pins 1 and 16. Every hub supply pin has a capacitor within 2.9 mm, so this pin is the exception.
- Consequence: The pass gates of a 6 Gbit/s switch take their gate supply from this pin; noise on the 3V3 sheet (hub, controller) reaches one end of the chip unfiltered. Seen, if at all, as reduced HDMI margin at 4K60 that is hard to trace; it may work without it.
- Fix: Add a 100 nF 0402 with its 3V3 pad within 2 mm of pin 16, near (146.3,128.5), GND pad with its own via; or move C503 there and keep C504 at pin 1. R501 (147.9,128) moves a little.
- Sceptic, correction: Delete the finding. The only supply pin, pin 1, has 100 nF at 2.92 mm and 1 uF at 3.05 mm. top.py does not bind the capacitors to a name shared by pins 1 and 16.
- Sceptic, on the fix: No fix needed. The reviewer took 'net = 3V3' to mean 'supply pin'; the pin's name and type must be read before a bypass rule is applied.

## hbridge

- **blocks, found by the sceptic: The two bulk capacitors carry 2 to 3.5 times their rated ripple current when the board PWMs 10 A.** Settles README item 8. C102/C103 = Rubycon 50TZV220M10X10.5: 670 mA at 100 kHz, 402 mA at 120 Hz, impedance 180 mohm, 2000 h at 105 C (DigiKey product page, web, page read twice; maker's table not reached). The bridge draws a 0-10 A square wave from VM, so bus ripple is I*sqrt(D(1-D)) = 5.0 A rms at D = 0.5 and 3.0 A at D = 0.1. Current split computed at 20 kHz between the two cans (180 mohm + 220 uF each), about 10 uF of effective ceramic (my estimate after DC bias) and supply leads of 0 to 5 uH: per can 1.6 to 2.4 A at D = 0.5, 1.2 to 1.3 A at D = 0.1, against 0.67 A rated. Loss 0.44 to 1.0 W per can against 0.08 W at rated ripple. Within rating only up to about 3 A motor current at D = 0.5, or close to 100 % duty. Fix: Replace the bank with parts whose combined 20 kHz rating is at least 5 A rms: three or more low-ESR polymer-hybrid 50 V cans (each about 2 A or more), or two rated at least 2.5 A each. Read the maker's ripple figure first: Panasonic EEHZF1H101P, same 10 x 10.2 size, is only 900 mA. More 50 V ceramics at the FETs help. Less bulk capacitance makes the VM rise from regeneration larger, so check that too. Changing PWM frequency does not lower the total ripple. Until changed, limit PWM operation to about 3 A continuous; light-load bring-up is not affected.

- **improve, found by the sceptic: The order notes say the pre-fab gate failed because the DFM tool crashed, and the later pass was never written back.** ORDER-NOTES.md (20:55): 'Pre-fab gate: FAIL (gerber DFM, see the end of this file)', with no such section. fab.log: 'No module named gerbonara'. dfm.md, made at 20:59, says pass with warnings. Fix: Regenerate the order notes after a DFM run that completes; report 'did not run' separately from 'failed'.

### hbridge-C1 should_fix (confirmed): Stopping the PWM shorts the motor through the low-side FETs with no current limit, no measurement and no way to coast

- Where: U201 DRV8701E (EN pin 14 = EN_PWM, PH pin 15), Q202/Q204, R207 between LS_SRC and GND
- Evidence: DRV8701 datasheet 7.3.1 Table 1: with nSLEEP=1, EN=0 is always 'Brake, low-side slow decay'; the E version has no coast state except nSLEEP=0. Section 7.3.3 (p.16): in brake 'current is recirculated through the low-side FETs. Because current is not flowing through the sense resistor, SO does not represent the motor current'. Here both low-side sources join at LS_SRC ahead of R207, so brake current runs Q202-LS_SRC-Q204 and never reaches the shunt. Brake current heads for back-EMF / (R_motor + about 4 mohm): 20 V over an assumed 0.2 ohm motor is about 100 A, against a 20 A chopping limit that cannot act. The only remaining monitor is VDS (0.8 V min, 1 V typ, p.8), about 1 V / 2.2 mohm = 450 A.
- Consequence: Setting duty to 0, or dropping it quickly, at speed gives a violent stop with a current far above the 20 A limit in FETs, terminal and motor, while ISENSE reads zero. Firmware can only avoid it by sleeping the driver (tWAKE 1 ms to come back).
- Fix: Fit DRV8701PRGER (LCSC C114178), same package and pinout except pin 15 = IN1 and pin 14 = IN2 (datasheet p.3). PH is on PB1 (TIM1_CH3N / TIM3_CH4) and EN on PA8 (TIM1_CH1), so both can be PWM with no copper change; IN1=IN2=0 is then coast. If braking current must be known or limited, also put an in-line (motor-lead) sense amplifier in one phase. Otherwise state the duty slew limit as a firmware requirement.
- Sceptic, correction: Partly known: the bring-up plan already says ramp duty down no faster than the motor slows and never reverse PH at speed, but only because VM pumps up; the unseen, unlimited brake current is new. An MCU reset is safe (nSLEEP pull-down gives coast). The chopper's own off-time is also a brake, so reversing PH at speed defeats the limit too. TIM3_CH4 is not a usable PWM for PB1: TIM3 is the encoder counter. TIM1_CH3N is (alternate function table).
- Sceptic, on the fix: Yes, with TIM1_CH3N only. DRV8701P pinout confirmed (pin 15 IN1, pin 14 IN2). It adds a coast state but no brake-current limit, so the firmware duty-slew rule is needed with either part; that rule alone is the minimum fix. C114178 not checked.

### hbridge-C2 should_fix (confirmed): The CAN controller has only the MCU's RC oscillator as a clock, outside CAN bit-timing tolerance over temperature

- Where: U401 pins 2/3 (PC14, PC15) not connected; no crystal or oscillator in the BOM; FDCAN1 on pins 22/23
- Evidence: STM32G0B1 datasheet Table 44 (p.86): HSI16 = 15.88 to 16.08 MHz at 30 C (-0.75/+0.5 %), plus +/-1 % drift for 0 to 85 C (-2/+1.5 % for -40 to 125 C). Worst case 0 to 85 C: about -1.75/+1.5 %. Classic CAN per-node tolerance: df <= SJW/(20*NBT) and df <= PS2/(2*(13*NBT-PS2)). With a 75 % sample point and SJW = PS2 = 0.25 NBT: 1.25 % and 0.98 %, so 0.98 %. The theoretical best of any CAN setting is 1.58 % (PS2 = 0.4 NBT). HSI16 exceeds both. (CAN formula from memory, arithmetic redone.) The board itself warms: copper rise is 44 K in score.md.
- Consequence: The link works on the bench at room temperature; then some board pairs give stuff/CRC errors or go bus-off when warm. Two of these boards on one daisy chain can drift opposite ways. CAN FD data rates are worse.
- Fix: Fit an 8 MHz 3.3 V CMOS oscillator (50 ppm or better) with 100 nF, output to pin 2: PC14 carries the OSC_IN function on the 32-pin package (Table 12) and accepts 4 to 48 MHz in HSE bypass (Table 40 typ 8, max 48 MHz). This package has no PF0/PF1 pair for an HSE crystal. Cheaper: a 32.768 kHz crystal on PC14/PC15 and firmware trimming of HSI16 (0.3 % steps).
- Sceptic, correction: Worst-case corners: most boards will talk at room temperature. The 1.58 % best case is now sourced (ST AN6363), not memory.
- Sceptic, on the fix: Yes. Pin 2 is PC14 with OSC_IN on the 32-pin part; Table 40 allows up to 48 MHz. With the 32.768 kHz option, trimming must avoid the code boundaries 63/64, 127/128 and 191/192, which step by -2 to -8 %.

### hbridge-C3 should_fix (confirmed): The DAC that sets the motor current limit drives 10 nF directly, 200 times its allowed capacitive load

- Where: U401 pin 11 (PA4 = DAC1_OUT1), net VREF, C207 10n, R202 100k, U201 pin 6
- Evidence: STM32G0B1 datasheet Table 66 (p.107): capacitive load CL with output buffer ON = 50 pF max. C207 is 10 000 pF with no series resistor. The alternative, buffer OFF, has output impedance RO = 9.6/11.7/13.8 kohm, which divides against R202: the pin sits 8.8 to 12.1 % below the code (100k/(100k+RO)). The bring-up plan (S4E.VREF.dac) expects the buffered mode and 1.15 to 1.25 V; unbuffered it would read about 1.07 V.
- Consequence: Buffered: the DAC amplifier is outside its stable range, so VREF may ring or oscillate and the 20 A limit is not defined. Unbuffered: the limit is about 10 % low (about 17 A for a 20 A setting) and varies with the chip.
- Fix: Add a 4.7k 0603 series resistor between PA4 and the VREF node (C207, R202, U201.6) and use the buffer; tau 45 us, and the 4.5 % divider with R202 is fixed by 1 % parts, so correct it in firmware. On boards already made: use buffer OFF and calibrate against a measured VREF.
- Sceptic, correction: The buffer-OFF workaround is stable and its error is no larger than the driver's own spread (gain 18-22, offset 50 typ/250 max mV), so built boards are usable. With the buffer ON the output reaches only 0.2 V, so the limit can not be set to 0.
- Sceptic, on the fix: Yes: 4.7k meets RL >= 5k together with R202, tau 45 us, 4.5 % divider.

### hbridge-C4 should_fix (confirmed): The ISENSE filter is slower than the PWM on-time, so the current reading changes with duty

- Where: R205 1.5k, R206 3.3k, C208 10n, U401 pin 7 (PA0)
- Evidence: tau = (1.5k || 3.3k) * 10 nF = 1.03k * 10n = 10.3 us. SO carries the motor current only during drive and falls to its offset in brake (DRV8701 datasheet 7.3.4). At 20 kHz (the plan's PWM, T = 50 us) the filtered level at the end of the on-time is (1-exp(-D*T/tau))/(1-exp(-T/tau)) of the true value: 39 % at D = 0.1, 71 % at 0.25, 92 % at 0.5. It never settles to the peak and is too fast to give a clean average (time constant 10 us against 50 us).
- Consequence: At 10 A and 10 % duty (a stalled or slow motor, when current matters most) the ADC sees under 4 A even when sampled at the best moment. A current loop or firmware overcurrent trip built on it is wrong at low speed. The driver's own chopper uses SP directly and is not affected.
- Fix: Change C208 to 470 pF (tau 0.48 us, same 0603) and trigger the ADC from TIM1 near the end of the on-time. The amplifier settles in 1.5 us (tSET, p.8), so low duty still needs an on-time over about 3 us.
- Sceptic, correction: none
- Sceptic, on the fix: Yes: 470 pF gives 0.48 us; BOM change only. Sampling must be synchronised to TIM1, and on-times below about 3 us stay unreadable.

### hbridge-L1 should_fix (confirmed): The VIN pour (upstream of the reverse-polarity FET) runs under the screw head of mounting hole H1

- Where: H1 centre (103.5,103.5), 3.2 mm hole; zone pc_VIN on F.Cu, left edge x=106.1 between about y=101 and y=105 (the lobe round D101.1)
- Evidence: Distance from H1's centre to the filled VIN pour on F.Cu is 2.58 mm (shapely on fab/work/board.e.json). An M3 pan or cap head has a radius of about 2.75-2.8 mm and an M3 washer 3.5 mm (memory; the footprint's own courtyard has the same 3.5 mm radius, x 100.0-107.0). Overlap of VIN copper with the head: 0.19 mm2 at r=2.75, 0.28 mm2 at r=2.8; with a washer (r=3.5): 2.27 mm2. Only solder mask lies between. At the other three holes the nearest non-GND top copper is 3.92 mm (H4), 4.04 mm (H2) and 5.05 mm (H3) away. On In1 and B.Cu GND comes to 1.8 mm from the same centre, so the standoff on the other face sits on masked GND.
- Consequence: A metal screw or washer that bites through the mask puts raw 12-24 V input on the screw, standoff and chassis. If the chassis or standoff is at GND this shorts the supply ahead of Q101, and the board has no fuse. It can appear only after assembly or after vibration.
- Fix: Cut the pc_VIN outline on F.Cu back to x >= 107.5 for y 100-107 (D101.1's pad starts at x=107.55, 4.05 mm from the hole), or add an all-net copper keep-out of 4.0 mm radius on F.Cu and B.Cu at all four holes.
- Sceptic, correction: With a bare screw head the overlap is a sliver; the real case is a washer. A short needs the mask broken and a grounded screw, standoff or chassis.
- Sceptic, on the fix: Yes. x >= 107.5 leaves 4.0 mm and still covers D101.1 (starts 107.55). A 4 mm all-net keep-out on both outer layers is the better rule; it also clears GND on B.Cu.

### hbridge-L2 should_fix (confirmed): The supply and motor terminals are the same part and carry no function or polarity marking, nor do the two 5-pin headers

- Where: J101 (105.9,111.0) and J201 (156.1,115.5), both MKDS 3/2-5.08; J403 (159.9,122.0) and J404 (109.5,143.7), both 1x5 2.54 mm; F.SilkS
- Evidence: The board file has no gr_text and no user fp_text apart from ${REFERENCE}; all 84 Value fields (12-24V IN, MOTOR, ENCODER, SWD, CAN) are on F.Fab, which is not printed. The silkscreen shows only J101 and J201 with a pin 1 triangle. If the supply is wired to J201 (+ on MOT_A), current passes the body diode of Q201 into VM and returns through the body diode of Q204, so the board starts and looks normal. When firmware raises nSLEEP with EN low, the DRV8701E brakes: Q202 and Q204 both turn on (also in bringup/plan.md, state drv_awake). MOT_A-Q202-LS_SRC-Q204-MOT_B is then a short across the supply of about 2 x 2.2 mohm plus copper. That path does not pass R207, so the chopping limit cannot see it. In addition the silk has 25 pairs of reference texts printed on each other (drc.json, both items a Reference field), for example C402 with C104, R103 and C401.
- Consequence: The user has to find the drawing to know which terminal is the input, which pole is +, and which 5-pin header is SWD. Swapping supply and motor cables powers up and then shorts the supply through two low-side FETs with no working current limit.
- Fix: Add F.SilkS text: at J101 '12-24V IN', '+' at y=111.0 and '-' at y=116.08; at J201 'MOTOR', 'A' at y=115.5 and 'B' at y=110.42; at J403 '3V3 GND A B I'; at J404 'SWD: 3V3 CLK GND DIO RST'; at J401/J402 'CAN H L G'; 'TERM' at JP401; 'PWR' and 'FAULT' at D402/D403; board name and revision. Drop the references of the small passives where there is no room.
- Sceptic, correction: none
- Sceptic, on the fix: Yes; pin order in the proposed texts matches the netlist and pad coordinates.

### hbridge-C5 improve (confirmed): CAN transceiver bus pins survive only -4 to +16 V on a board whose supply is 24 V

- Where: U402 SN65HVD230DR pins 6/7, D401 PESD1CAN, J401/J402
- Evidence: SN65HVD230 datasheet 8.1: voltage at any bus terminal -4 to 16 V. The supply is 12 to 24 V and shares the installation wiring. PESD1CAN has a 24 V standoff (memory), made to let a bus-to-battery short pass without conducting, so it does not protect a 16 V pin.
- Consequence: One CAN wire touching the 24 V feed, or a miswired cable, destroys the transceiver and may take the MCU with it.
- Fix: SN65HVD233DR: same SO-8 pin positions (D, GND, VCC, R, pin 5 LBK pulled low internally and may stay open, CANL, CANH, RS), bus pins rated -36 to +36 V (web: TI datasheet and product page). BOM change only.
- Sceptic, correction: none
- Sceptic, on the fix: SN65HVD233 ratings not re-checked here; confirm pins 5 and 8 on its datasheet before the swap.

### hbridge-C6 improve (confirmed): No fuse in the 10 A input path

- Where: J101 to Q101 to VM; the BOM has no fuse
- Evidence: The BOM has no fuse, and the README does not list one as left out. No on-board part can open the supply: Q101's gate is tied to GND through R101 and is always on, so a shorted bridge FET pair or a shorted D101 (TVS parts fail short) sits straight across the supply. The bring-up plan needs an external 10 A fast fuse for motor tests.
- Consequence: With a battery or a large 24 V supply, one failed FET burns copper or a terminal instead of opening a fuse.
- Fix: Fit a fuse ahead of D101 (blade holder, or an SMD fuse of 15 A and at least 32 V DC), or print the required external fuse on the silkscreen by J101 and make it a requirement in the README.
- Sceptic, correction: The bring-up plan already asks for an external 10 A fuse; what is missing is a permanent requirement.
- Sceptic, on the fix: Yes.

### hbridge-C7 improve (confirmed): The encoder connector supplies only 3.3 V, while many motor encoders need 5 V

- Where: J403 pin 1 = 3V3; no 5 V rail on the board
- Evidence: The prompt asks for 'a quadrature encoder input' and gives no voltage; IF-002 (3.3 V) is 'assumed, open' and nobody has answered it. Common optical encoder modules are 5 V parts (memory). The signal side could take 5 V while the MCU is powered: PA6/PA7 are digital FT-type pins.
- Consequence: The user plugs in the motor's own encoder and gets no counts, or must wire a separate 5 V supply.
- Fix: Ask the owner which encoder. If unknown, add a small 5 V regulator from VM and a 3-pad 3V3/5V solder jumper for J403 pin 1; keep the pull-ups on 3V3.
- Sceptic, correction: none
- Sceptic, on the fix: Ask the owner first.

### hbridge-C8 improve (confirmed): The terminal block order number does not match the type name and footprint

- Where: J101, J201: MPN 'MKDS 3/ 2-5,08 (1711026)', footprint MKDS-3-2-5.08
- Evidence: Phoenix's own page lists MKDS 3/ 2-5,08 as order number 1711725 (5.08 mm pitch, 1.3 mm hole, 24 A). RS lists 1711026 as MKDS 3/2 with 5 mm pitch, 24 A (web, two sources).
- Consequence: The buyer gets the 5.00 mm version. It should still fit (0.08 mm over two pins of 0.9 mm in 1.3 mm holes), but the BOM contradicts itself.
- Fix: Write 1711725 in both BOM lines.
- Sceptic, correction: none
- Sceptic, on the fix: Yes.

### hbridge-L3 improve (partly): The order package never says 2 oz outer copper or gives the stack-up, and its DFM report names a 6-layer rule set

- Where: fab/ORDER-NOTES.md and fab/dfm.md; the design intent is in clean.kicad_pcb (stackup) and clean.kicad_dru
- Evidence: The board stack-up is F.Cu and B.Cu 0.07 mm (2 oz), In1 and In2 0.035 mm (1 oz), ENIG, 0.21 mm prepreg. ORDER-NOTES.md lists files, rotations and missing part numbers but no layer count, copper weight, thickness or finish to select. The only mention of weight is the rule-set name 'jlc_6l_2oz' in the DFM section, for a 4-layer board. The gerber job file holds the thicknesses, but nothing tells the person ordering to select them. Copper loss of 0.278 W and a 44.4 K rise (score.md) were computed at 2 oz. At 1 oz outer the sheet resistance of the outer pours doubles from about 0.25 to 0.5 mohm per square, so loss goes towards 0.5 W against the 0.60 W budget.
- Consequence: The person ordering may leave the copper weight at the fab's default. The boards arrive electrically correct with half the outer copper, and nobody notices; they just run hotter at 10 A.
- Fix: Have make_fab.sh print an 'Order options' block from the board's stackup section: 4 layers, 2 oz outer, 1 oz inner, about 1.6 mm, ENIG, and vias as assumed. Run the gerber DFM with a jlc_4l_2oz rule set. Stop if the rule set and the board disagree on layers or weight.
- Sceptic, correction: The rule-set name is in the separate dfm.md; ORDER-NOTES.md has no DFM section, although it points to one. By the finding's own figures 1 oz gives about 0.5 W against a 0.60 W budget: no limit is broken, so improve.
- Sceptic, on the fix: Partly: tools/fab/jlc_rules.json has only jlc_4l_1oz and jlc_6l_2oz, so a jlc_4l_2oz set must be written first, from JLC's own figures.

### hbridge-L4 improve (confirmed): There is no test point or ground clip point, and the bring-up plan needs both

- Where: Whole board; GND on F.Cu exists only at pads and in patches of 1 to 15 mm2 round capacitors; bridge nodes at (150,105) and (150,125)
- Evidence: The board has no TestPoint footprint. VM, SO, ISENSE, VREF, EN_PWM, PH, NSLEEP, NFAULT and SNSOUT have no probe pad; the only access is an IC pin or, for some of them, a passive or capacitor pad. EN_PWM, PH and NSLEEP join only U201 and U401 (packet.md) and have no passive at all, so their only bare metal is a 0.5 mm pitch VQFN pin or a 0.8 mm pitch LQFP pin (tracks 0.15 mm wide, vias 0.45 mm). bringup/plan.md says to probe the DRV8701 'only at the capacitors, gate resistors and test pads, not at its pins' and to scope MOT_A and MOT_B with a spring-tip ground only.
- Consequence: Dead time, PWM input and current-sense output cannot be checked the way the plan asks. A slip on U201 pins 17-19 puts GH1 (about VM + 9.5 V) on GL1.
- Fix: Add 1.0 mm pads for VM, 3V3, SO, VREF, EN_PWM, PH and NSLEEP, a GND pad within 5 mm of each motor node, and one GND loop or 2 mm plated hole for a clip. The area x 115-121, y 130-136.5 is free on top.
- Sceptic, correction: none
- Sceptic, on the fix: Yes; x 115-121, y 130-136.5 has no top-side parts or tracks.

### hbridge-L5 improve (confirmed): All ground current of the DRV8701 goes through one open 0.3 mm via

- Where: U201 pad 25 (exposed pad, centre 133.5,114.3), pins 5 and 16; the only via is at (133.55,114.35)
- Evidence: Exactly one GND via lies inside U201's courtyard (x 130.8-136.2, y 111.6-117.0). Pins 5 and 16 reach GND only by 0.25 mm tracks to the exposed pad, and there is no GND pour on F.Cu here. So both GND pins and the thermal pad (6.0 mm2) share a single 0.3 mm barrel. RthJA in the datasheet is 34.8 K/W (section 6.4, for TI's thermal test board). Heat: IVM is 9.5 mA max at 24 V (section 6.5), 0.23 W plus gate drive. One barrel (20 um wall, 0.21 mm to In1) is roughly 27 K/W, so this costs several kelvin, not a failure. The point is redundancy: Q201 and Q203 have 15 vias each and the driver has one.
- Consequence: It works as built. One bad barrel or a joint starved by solder running down that open via leaves the driver without ground at 24 V, with its logic pins tied to the MCU.
- Fix: Use the ThermalVias style of the same footprint: a 3 x 3 grid of 0.3 mm vias at about 0.8 mm pitch inside the 2.45 mm pad, keeping the existing nine paste windows.
- Sceptic, correction: none
- Sceptic, on the fix: Yes. Check the new vias against tracks on In2/B.Cu under U201.

### hbridge-L6 improve (partly): Every pour joins every pad solidly, which makes the hand-soldered header grounds hard to solder and heats small capacitors unevenly

- Where: All 27 zones have connect_pads yes (solid). J403.2 (159.9,124.54), J404.3 (114.58,143.7), J401.3, J402.3; C101, C202, C211 (141.33,125.1), C213 (141.33,103.9)
- Evidence: Contact of the pad edge with the same-net pour: J401.3, J402.3, J403.2 and J404.3 are 100 % on In1 (1 oz, 2568 mm2) and 100 % on B.Cu (2 oz, 2051 mm2). J403 and J404 have no LCSC number and the order notes say to source or consign them, so they may be soldered by hand. For the 0603 and 1206 capacitors: C101 pad 1 100 % and pad 2 0 % (0.3 mm track); C202 100 % / 0 %; C211 100 % / 7 %; C213 100 % / 10 %, on 2 oz copper.
- Consequence: Ground pins of the headers take long heating and tend to end as cold joints. The bus capacitors C211 and C213 have some tombstone risk, and a lifted one leaves a half bridge without its 100 nF.
- Fix: Keep solid joins for the FETs, the shunt, J101 and J201. Use thermal relief (4 spokes, 0.5 mm) for the GND pins of J401-J404. Give the GND pads of C211, C213, C101 and C202 a small F.Cu pour with several vias, or relieve the VM side of the 100 nF parts with two spokes of 0.5 mm.
- Sceptic, correction: I get C211 100/51 % and C213 100/40 %, not 7 and 10 %: their GND pads sit partly in a GND patch. The tombstone argument for these two is weak; the header solderability point stands.
- Sceptic, on the fix: Relief on the GND pins of J401-J404 is right. Leave C211/C213 solid: spokes there add inductance to the hot loop.

## hvboost

- **should_fix, found by the sceptic: An open FBX pin joint also defeats both over-voltage paths.** U201.2 connects to R212, R211, R218 and D203 only through one 0.15 mm F.Cu track (132.95,124.25) to (132.95,125.55). If that track or the pin 2 solder joint opens, the divider and D202/R218 both drive a node the chip no longer sees. The LT3757 card gives 70 nA bias into FBX, so a floating pin most likely falls towards 0 V and the controller goes to full current (inference, not a data sheet statement). HV then rises as in C1. The ohm check at R212 (S4A.R.FBX) and the ratio check both pass, because they are made on the resistor side. Fix: C1's NPN from D202 to SHDN covers it. Until then add an unpowered check at U201 pin 2 itself (10.1 kohm to GND, probe on the lead), and trip EN from HV_MON.

### hvboost-C1 should_fix (confirmed): The second over-voltage path does not work for a shorted FBX or R212, a fault the README says it covers: HV can run past the 250 V capacitors

- Where: D202.2/R218.1 (OVP_A), R218.2 = U201.2 FBX = R212.1; R212 0603 at about (133, 126)
- Evidence: README Safety: 'An open top resistor or a shorted R212 takes FBX to 0 V ... only the D202 path stops it then (225 V or less)'; FLT-002 asks for 225 V or less with the feedback open OR short; bring-up plan S4A.R.FBX and the S4D restore step repeat '200-225 V'. But D202 acts only by lifting FBX through R218, and in this fault FBX is tied to GND: D202's current goes into the short, FBX stays 0 V and U201 keeps switching at current limit (the 8 % FBX lockout cannot trip either). HV then rises until power balances. P = 0.8 x 0.5 x 33 uH x (2.34 A)^2 x 100 kHz x k, where k is the LT3757 frequency foldback at FBX = 0 (data sheet curve G06, value not read). Loads: 163k of strings plus V x (V - VBR)/10k through D202/R218. No external load: k=0.2 -> 245-261 V, k=0.3 -> 266-282 V, k=0.5 -> 302-317 V, k=1 -> 372-386 V (VBR 201-222 V). Ratings: C208-C210 250 V, declared max_v 225 V, MJD340 VCEO 300 V. With 25 mA drawn, the lower k values cannot even hold 171 V, so the unloaded output is the dangerous case.
- Consequence: With one shorted 0603 resistor or a solder bridge from FBX to ground, HV goes above every declared rating at no load; the output capacitors can fail short on a board described as limited to 225 V. The open-top-resistor case is covered correctly.
- Fix: Make the second path act on a different pin: D202 anode through R218 to the base of an NPN (MMBT3904, 10k base-emitter), collector on SHDN, emitter GND. Above about 201-223 V it pulls SHDN below 1.22 V against R201 (10k), whatever FBX does. Until then correct the README, FLT-002 and the two bring-up lines, and keep the S4A.R.FBX ohm check as a hard stop.
- Sceptic, correction: The loss of the 225 V limit is certain. Passing 250 V is likely but depends on the unread foldback value: 'can', not 'will'. The same loss occurs if the FBX pin itself goes open (see missed).
- Sceptic, on the fix: Yes, right in principle. Checked: trip at VBR + about 1.3 V (0.65 V across 10k base-emitter, 0.65 V across R218); SHDN needs only (3.3-1.22)/10k = 0.2 mA to fall under 1.22 V; if D202 shorts, base current is 17 mA (fine for a 3904) and SHDN stays low, so fail-safe; D202 leakage no longer shifts the output. The result is hiccup, not linear regulation, so plan stage S4H and its limits must be rewritten. Add about 1 nF base-emitter against switch-node pickup, keep D203/U403 for an open R212. It does NOT cover L1: D202 also needs its own HV connection. Both fixes are needed together. Also have firmware drop EN above about 185 V or if HV_MON is implausible, as a third layer only.

### hvboost-C2 should_fix (partly): The chosen inductor is rated 2.10 A in the maker's series table, not the '2.6 A' in its value text, and the current limit is up to 2.55 A

- Where: L201 SWRB1205S-330MT (C169386), V12 to HV_SW; R207 47 mohm
- Evidence: Sunlord SWRB-S series table (platan.ru/docs/library/SWRB-S.pdf, asked twice): SWRB1205S-330MT 33 uH +-20 %, DCR 0.057 ohm max, max rated current Ir 2.10 A; 22 uH is 2.80 A, 47 uH is 1.80 A. The page does not say whether Ir is saturation or heating. LT3757 limit 100/110/120 mV / 47 mohm = 2.13/2.34/2.55 A: the whole range is above 2.10 A. Normal full-load peak at 9 V is 1.76 A nominal, but with L -20 % and 5.8 W in it is sqrt(2 x 5.8 / (26.4 uH x 100 kHz)) = 2.10 A. README open item 3 says only 'not confirmed'; this gives a number and it fails. sim.json's check 'ilim_max < rating_a:L201' compares 2.55 A with the 2.6 A typed in the value field.
- Consequence: Rms heating is fine (0.85 A). If Ir is the saturation figure, inductance falls in start-up and overload (bring-up stage S4G); current rises faster than the limiter expects, with extra peak stress in Q201 and a hot L201.
- Fix: Use SWRB1207S-330MT (LCSC C169375): same table 33 uH, 3.00 A, 0.065 ohm, same 12.5 x 12.5 mm body and same listed I/J/H land dimensions, 8 mm high instead of 6 mm. Compare the land drawing and read the saturation definition first. Correct the value text either way.
- Sceptic, correction: This is README open item 3 (already known) with a number added. 'It fails' is proven against Ir, not against saturation, because the maker's page does not define Ir. In normal nominal use (1.76 A) the part is inside its rating.
- Sceptic, on the fix: Yes: SWRB1207S-330MT at 3.00 A clears 2.55 A. I did not verify its land pattern, height or stock. Correct the value text and make the sim read a maker's rating.

### hvboost-C3 should_fix (partly): A reversed supply of the size the requirements allow cannot blow the 2 A fuse, so the board sits at about -1 V with no protection

- Where: J101, F101 (2 A slow), D101 SMBJ16A, Q201 body diode, U201.10, U401.2, C103
- Evidence: SRC-004: a reversed supply shall blow F101 through D101 with no other damage. SRC-002: the supply is asked to give only 1.0 A. A 2 A time-lag fuse carries 1 A indefinitely (its rated current is 2 A), and the bring-up supply is limited to 50 mA. The current then flows for as long as the supply is connected, through D101 forward and also GND -> R207 -> Q201 body diode -> L201 -> V12. V12 sits at about -0.7 to -1 V: reverse bias on electrolytic C103 and on the supply pins of U201 and U401. Even 3 A is only 1.5 x the fuse rating, where a time-lag type may take minutes or longer (memory; the fuse is not chosen).
- Consequence: Swapped wires on the unmarked terminal give a dead board and a supply in current limit, D101 warm, and the LDO and controller held below ground until someone notices. The intended fuse action never happens.
- Fix: Block reverse current instead: P-channel FET in the V12 path after F101 (40 V class, under 50 mohm, gate to GND through 10k with a 12 V zener gate-source), or a 40 V 3 A Schottky (about 0.4 V x 0.6 A = 0.24 W at 9 V). Keep F101 and D101 for shorts and surges.
- Sceptic, correction: 'No protection' is too strong: D101 still clamps to about -1 V and a 1 A source may do no damage. A source able to give a large multiple of 2 A (the 4S pack in SRC-001) does blow the fuse. The bad range is about 2-4 A: 2-4 W in D101 for a long time. SRC-004 as written is not met.
- Sceptic, on the fix: Yes. P-FET after F101 with D101 downstream on V12 works: 9 V gate drive is enough, and the 12 V zener limits VGS during a 26 V surge. The Schottky is simpler (about 0.24 W) but lowers the 9 V minimum input to about 8.6 V.

### hvboost-L1 should_fix (confirmed): Feedback, over-voltage clamp, firmware monitor, bleeder and HV warning LED all hang on the output through one 0.3 mm via, one track and one more via

- Where: Net HV: via (149.6,109.45), B.Cu track 0.3 mm wide from (149.6,109.45) to (149.6,130.05), via (149.6,130.05). Behind it: R209.1, D202.1, R401.1, R213.1, R215.1
- Evidence: I rebuilt the connectivity of net HV from the board dump (fab/work/board.e.json) and removed one element at a time. Removing either via or the 20.6 mm B.Cu track splits the net into {D201.1, C208.1, C209.1, C210.1, J301.4} (the live output) and {R209.1 feedback, D202.1 over-voltage TVS, R401.1 monitor, R213.1 bleeder, R215.1 LED}. With that link open, FBX is pulled to 0 V by R212 and the LT3757 is asked for more output; D202 cannot see HV; HV_MON reads 0 V. README 'Safety' claims 'Two independent paths limit the output' and says D202 is what stops an open top resistor. Energy: L x Ipk^2 / 2 = 33 uH x 2.34^2 / 2 = 90 uJ per cycle; 2.1 uF from 171 to 250 V takes 35 mJ = about 390 cycles, to 400 V 137 mJ = about 1520 cycles. That is 4 ms and 15 ms at 100 kHz with no load, longer because the LT3757 lowers its frequency when FBX is near ground (foldback amount not read).
- Consequence: The board works until that one link opens (cracked via, damaged track, bad rework). Then HV passes the 250 V capacitor rating and heads for the 400 V diode and 500 V FET, the red LED is dark, the ADC reads 0 V and nothing discharges the capacitors. Every indication says 'safe'.
- Fix: Give D202 (and R401) their own connection to the HV pour, separate from the one that feeds R209: for example a second via in the pour next to C208.1 and a separate In2.Cu track (In2 is empty there). Use at least two vias at each layer change. Firmware should also stop EN if HV_MON stays near 0 V after enable.
- Sceptic, correction: None on the facts. Low probability (a via or track must open), severe result with every indicator reading safe.
- Sceptic, on the fix: Yes, with detail: put R401 on D202's new link, not on R209's. Then loss of R209's link leaves D202 and the monitor alive, and loss of D202's link shows as HV_MON = 0 V. In2 is free there (its only pour, V12, ends at x = 133.1). Two vias per layer change on both links. Keep the bleeder and LED on the new link or directly on the output pour. With C1's fix as well, both single faults are covered; either fix alone leaves the other open.

### hvboost-L2 should_fix (confirmed, also hvboost-C4): Nothing on the board says 171 V, and no terminal or header pin has a name

- Where: F.Silkscreen, whole board; J301 (160.3,112.4 to 127.6), J101 (105.7,109.6/114.7), J401, J402, JP201 (125.95,115.5/118.1)
- Evidence: clean.kicad_pcb holds 0 gr_text items, and every footprint's Value text is off the silkscreen, so 'HV LOAD', '12V IN', 'SWD', 'I2C' and 'HV ARM' are not printed. The only text is reference designators. J301 pin 4 = HV 171 V, pins 3 and 2 = switched collectors, pin 1 = GND: only a triangle marks pin 1. J401 (3V3, SWCLK, GND, SWDIO, NRST) and J402 (GND, 3V3, SDA, SCL) are the same 2.54 mm header side by side; pin 1 is 3V3 on one and GND on the other. fab/hvboost-top.png shows the same.
- Consequence: Someone wiring J301 or J101 must count pins against a drawing, on a terminal that carries 171 V. An I2C cable pushed on J401 puts its ground on 3V3.
- Fix: Add silkscreen: 'DANGER 171 V DC' with the high-voltage symbol by J301 and a line round the HV area on both sides; 'HV / OUT2 / OUT1 / GND' at J301; '+12V 9-16V / GND' at J101; pin names at J401 and J402; 'HV ARM' at JP201; 'HV ON' at D204.
- Sceptic, correction: Same fault as C4; keep this one, it has the fuller fix.
- Sceptic, on the fix: Yes.

### hvboost-C5 improve (confirmed): The compensation resistor is above the maker's range and VC has no small filter capacitor, so noise on FBX reaches the current command

- Where: U201.1 VC, R204 68k, C206 22n
- Evidence: LT3757 data sheet, loop compensation (web; also quoted at p.13 in tools/sim/cards/LT3757.json): resistor 5k-50k, capacitor 470 pF-22 nF, plus typically 10-100 pF in parallel to filter ripple. Here 68k and no parallel capacitor. Mid-band gain is 230 uS x 68k = 15.6. The 16 mV pickup that budgets.json allows on FBX becomes 250 mV on VC; divided by 5.5 V/V and 47 mohm that is about 1 A of peak-current command if the pickup lasts long enough to pass the amplifier. The averaged simulation has no switching ripple or pickup.
- Consequence: Possible uneven pulses, audible noise or low-frequency ripple even though the simulated phase margin is 51 deg; there is no footprint to fix it.
- Fix: Add a 0603 from VC to GND and fit 22 pF: pole at 1/(2 pi x 68k x 22p) = 106 kHz, costing about 4 deg at the 8.1 kHz crossover. 100 pF would cost about 19 deg and break the 45 deg limit. Rerun the gate with it.
- Sceptic, correction: The 1 A figure is a worst case for a pickup that lasts; it is not shown to occur.
- Sceptic, on the fix: Yes: 51.7 - 4.4 = 47 deg, still above 45. Rerun the gate.

### hvboost-L3 improve (confirmed): Many reference designators are printed on the neighbouring part, including R212, the part the bring-up plan tells a person to swap

- Where: F.Silkscreen. R212 (part 133.0,126.8; text 134.43,126.8), C205 (134.7,126.7; text 136.13,126.7), R301/R302, R303/R304, D204/R217, C404/C405/R404/C403, C204/C206/R202, C203
- Evidence: Distance from the centre of each reference text to the part centres: 'R212' is 0.29 mm from C205 and 1.43 mm from R212; 'C205' is 0.27 mm from R203; 'R301' is 0.27 mm from R302 and 'R302' 0.27 mm from R301 (same for R303/R304); 'D204' is 0.37 mm from R217 and 'R217' 0.37 mm from D204; 'C403' is 0.17 mm from C404. 15 references are within 0.5 mm of another part's centre. bringup/plan.md stage S4D has a person replace R212 (10.2k) by 39k for the 46 V first light, then restore it.
- Consequence: The person at the bench lifts C205 (soft-start) instead of R212, or swaps a 1k base resistor with its 10k pull-down. The plan's S4A.R.FBX resistance check should catch the R212 mistake, if it is repeated. Text on pads is also clipped by the fab, so several names will be partly missing.
- Fix: Move each text so its own part is the nearest one and it is off pads; where there is no room, remove it from the board and put it on the assembly drawing. At minimum fix R212, C205, R203, R301-R304, D204 and R217.
- Sceptic, correction: Severity lowered. Assembly uses the CPL, not the silkscreen, and the one hand swap (R212) is guarded: after fitting 39k the plan requires HV/FBX = 28.7 before JP201 is fitted, and after restoring it repeats S4A.R.FBX and the 106.9 ratio. The likely cost is wasted rework, not a dangerous start. Centre distance over-counts for large parts; 15 is the meaningful number.
- Sceptic, on the fix: Yes; fix it in the same silkscreen pass as L2, R212 first.

### hvboost-L4 improve (confirmed): Ground pins of the hand-soldered terminals and headers are joined solidly to three copper layers

- Where: J101.2 (105.7,114.7), J301.1 (160.3,127.6), J401.3, J402.1: F.Cu, In1.Cu, B.Cu
- Evidence: The pad outline touches the zone fill over 100 % of its perimeter on F.Cu, In1.Cu and B.Cu for all four pins. In the board file 17 zones have '(connect_pads yes', which is solid. GND copper is 2360 mm2 on In1 and 2203 mm2 on B.Cu. top.py says these connectors are 'through-hole: hand-solder or consign'.
- Consequence: The ground pins heat slowly and are easy to leave cold, on the 12 V return and on the load return.
- Fix: Set thermal relief for through-hole pads on GND (0.3 mm gap, four 0.5 mm spokes): each spoke is ample for the 0.7 A supply. Keep solid joints for the SMD power pads.
- Sceptic, correction: none
- Sceptic, on the fix: Yes.

### hvboost-L5 improve (confirmed): The controller's only ground pin, its exposed pad, has a single via to the ground plane

- Where: U201 pad 11, GND; via (133.45,121.55), 0.3 mm drill
- Evidence: The via list has one GND via inside the 1.68 x 1.88 mm pad; the pad also joins the F.Cu ground pour. LT3757 data sheet, Board Layout: 'The Exposed Pad of the package is the only GND terminal of the IC' and 'It is recommended that multiple vias in the printed circuit board be used to conduct heat away from the IC'. Its GND pin is also the negative terminal of the current-sense resistor. Heat is small here: about 16 V x (1.6 mA + 24.8 nC x 100 kHz) = 65 mW (supply current from memory).
- Consequence: Nothing visible in normal use. Gate-charge return and current-sense ground share one via and the pour.
- Fix: Four 0.3 mm vias in the pad, between the paste windows, tented on the bottom.
- Sceptic, correction: none
- Sceptic, on the fix: Yes.

### hvboost-L6 improve (confirmed): The 171 V link crosses the underside for 20.6 mm although the inner layer above it is empty

- Where: HV on B.Cu, x 149.6, y 109.45 to 130.05
- Evidence: The B.Cu track is 0.3 mm wide with 1.25 mm clearance each side, so it opens a slot about 2.8 mm wide in the B.Cu ground. Only solder mask covers it. In2.Cu has no track or pour east of x = 140. The project's own rule needs 0.2 mm on inner layers (IPC-2221 B1, provisional). The J301 joints are live on the underside in any case.
- Consequence: One more live line in the middle of the side a hand holds or a standoff or a metal bench touches.
- Fix: Route it on In2.Cu, together with the second path of L1. Tent the vias. Keep the underside HV to the J301 joints and cover them.
- Sceptic, correction: none
- Sceptic, on the fix: Yes, together with L1. J301's joints stay live on the underside.

### hvboost-L7 improve (confirmed, also hvboost-C6): There are no test points, though the bring-up plan depends on probing small pads and on a fixed probe at the switch node

- Where: Whole board. HV_SW (Q201 tab 141,104), INTVCC at C203, SHDN at C204, FBX at R212, SW_SRC at R207, GND
- Evidence: The footprint list has 71 entries (67 parts, 4 holes) and none is a test point. plan.md requires that the HV_SW and SW_SRC probes be attached with power off ('soldered test loop, probe-tip adapter or a spring tip held in a probe positioner'), and reads SHDN at C204, INTVCC at C203 and G_SW at R205. The ground points a clip can hold are the screw terminals and header pins that the supply, load and probe already use.
- Consequence: The person must solder wires to a 172 V switching tab and to 0603 parts to follow the plan. A slip there shorts HV to its neighbours.
- Fix: Add a ground loop near R207/C208, a second one on the low-voltage side, a loop or 2-pin footprint for HV_SW with a ground pad beside it, and 1.5 mm pads for SHDN, INTVCC, 3V3, V12 and SW_SRC on the low-voltage side.
- Sceptic, correction: none
- Sceptic, on the fix: Yes; merge with C6's list. No copper added on FBX.

### hvboost-L8 improve (confirmed): The arming jumper sits in the middle of the board, beside the inductor and close to the switch node

- Where: JP201 (125.95,115.5 and 118.1)
- Evidence: JP201 pin 1 pad is 5.6 mm from the HV_SW pour, whose corner is at (131.0,111.0), and the inductor body ends at y = 113.3, 1.0 mm from the jumper body at 114.28. L201 carries the 172 V switching node on one end and has no winding-to-core rating (README item 4). The low-voltage area from about x 101 to 111, y 118.5 to 125.5 is free of parts.
- Consequence: The jumper is the hardware interlock, so it is the one part a person reaches for when something looks wrong. The plan forbids live use, but the position puts fingers millimetres from the switch node.
- Fix: Move JP201 to the free area at the left edge, near (104,122), with 'HV ARM' printed beside it. R201, R202 and C204 stay at U201.
- Sceptic, correction: none
- Sceptic, on the fix: Yes; EN_MCU and EN_ARM are slow low-voltage lines, and R201/R202/C204 stay at U201.

## sensor

### sensor-C1 should_fix (confirmed, also sensor-L1): No terminal, header or jumper has its function or polarity printed on the board

- Where: J101 (105.3,109.0)=VIN_RAW,(105.3,112.5)=GND; J601 (105.3,120.2)=A,(105.3,123.7)=B,(105.3,127.2)=GND; J401 (148.7,127.3 up to 113.3)=SHIELD,EXC-,EXC+,SIG-,SIG+; J501; JP601; F.Silkscreen
- Evidence: pcbnew dump of clean.kicad_pcb: the only board-level drawings are 4 Edge.Cuts lines; no footprint value and no extra text is on F.Silkscreen, so silk carries reference designators and pin-1 triangles only (also visible in fab/sensor-top.png). J101 and J601 are both 3.5 mm terminals on the same left edge. J401's order (shield, EXC-, EXC+, SIG-, SIG+, pin 1 at the bottom) is this design's own. D101 blocks a reversed supply on J101, but nothing upstream limits a supply put on J601: BUS_A/BUS_B meet D601 (SM712, 12 V working, limits/SM712.json, from memory) directly and F101 is only in VIN_RAW.
- Consequence: The user must open the schematic to wire each of 10 screws. Swapped bridge wires give a wrong or saturated reading; 24 V landed on the RS-485 terminal goes into D601 with no fuse on this board.
- Fix: Add F.Silkscreen text beside each screw: J101 '+12-24V' / 'GND'; J601 'A' 'B' 'GND'; J401 'SHD' 'E-' 'E+' 'S-' 'S+'; J501 '3V3 CLK GND DIO RST'; JP601 '120R'.
- Sceptic, correction: The bring-up plan does list the pin functions of J401 and J501, so the bench builder has a source, but the board and its field wirer do not. SM712's 12 V stand-off is still from memory/limits; a datasheet fetch was refused (budget).
- Sceptic, on the fix: Right content, positions need care: beside J401 rows y=113.3, 120.3 and 127.3 the pads D402.1-3 (x 143.83-144.85), R401.2 (143.60-144.72) and C402.1 (143.73-144.62) leave only about 0.6 mm to the terminal silk at x=145.48. Print J401 on B.Silkscreen behind the pins, or move those parts inboard. J601 has a 0.98 mm strip (terminal silk x=108.52 to R603.2/R604.2 at 109.5): 0.8 mm letters only; '+12-24V' at J101 needs rotated text or the bottom side (D102.2 starts at x=109.55).

### sensor-L2 should_fix (confirmed): 25 reference designators are printed on top of a different part, so labels name the wrong component (C410 is printed on C412, R409 and R410 are exchanged)

- Where: F.SilkS, all blocks. Examples: 'C410' text at (129.82,117.50), C412 centre (129.65,117.50); 'R410' text (126.60,120.23) on R409 (126.6,120.4); 'R409' text (126.60,118.97) on R410 (126.6,118.8); 'R404' text (142.60,123.63) on R405 (142.6,123.8); 'R406' text on R407; 'R601' text on R602; 'D401' text (143.3,119.7) on R401; 'D101' text (115.95,104.45) on FB101
- Evidence: Text positions computed from the board file against the convex hull of each part's pads: 25 texts have their centre inside another part. Text-to-wrong-part distances are 0.17 mm for C410, R404, R406, R409 and R410, against 1.43 mm to their own part. After assembly those texts are under the wrong part's body. The bring-up plan step S6.AVDD.ripple says to measure 'AVDD ripple at C410', and S4A.D402.to_AVDD puts the black lead 'on AVDD (C410)'; the part marked C410 is C412, whose net is 3V3 (digital).
- Consequence: The person at the bench probes the digital 3V3 while believing it is the analog AVDD, or reworks the wrong resistor. Several labels vanish under parts. Machine assembly is not affected because it uses the CPL.
- Fix: Re-place the designators: next to their own part and outside every courtyard, 0.8 mm text; where there is no room (R404-R407, C410-C412, R409/R410) hide the board text and supply an assembly drawing instead. Accept only when each visible designator's nearest part is its own.
- Sceptic, correction: R409/R410 and C410/C412 have equal values, so there is no assembly harm. The strongest case is S4A.D402.to_AVDD: with the lead on the part marked C410 (really C412, 3V3) the diode test can read open, which is that stage's stop condition ('pinout wrong').
- Sceptic, on the fix: Yes: move or hide references and supply an assembly drawing. No copper changes, so do it before the order.

### sensor-C2 improve (partly): The bring-up plan sets the ADC to no mains rejection, leaving 50 Hz only about 18 dB down

- Where: U401 ADS1220 register 02h; designs/sensor/bringup/plan.md stage S4D setup and check S4D.ADC.regs (expects 0E 04 40 00); hints.json
- Evidence: 02h = 40h is VREF=01 (REFP0/REFN0, right) and 50/60[1:0]=00 'No 50Hz or 60Hz rejection' (ADS1220 SBAS501D Table 8-13, p.45). Figure 8-15 (p.28, DR 20 SPS, 00b) reads about -18 dB at 50 Hz. Section 6.5 (p.7) gives 90 dB for 50 or 60 Hz +/-3 % with 01b (external clock). TI's bridge example uses 98h, i.e. 01b (Table 9-6, p.63). The board's filter does not help: 1/(2 pi x 2 k x (100 n + 5 n)) = 758 Hz. 10 uV of 50 Hz pickup would appear as about 1.3 uV against the 0.09 uV noise figure. The plan's basis note does suggest 50h for 50 Hz mains, but only as an afterthought for one noise check.
- Consequence: On 50 Hz mains, readings jitter by many times the expected 95 nV and the S6 noise checks are blamed on the layout.
- Fix: Use 02h = 50h (simultaneous 50/60 Hz rejection) in the plan and in firmware; expected read-back 0E 04 50 00.
- Sceptic, correction: The consequence is wrong: plan check S6.ADC.noise.ext already says 50 Hz is not rejected without the filter and to 'repeat with 02h = 50h before blaming the board'. 60 Hz sites are not affected (notch at 60 Hz). It is a setting in a plan, not a board fault. The 10 uV pickup is an assumed figure.
- Sceptic, on the fix: Yes: 02h = 50h, read-back 0E 04 50 00. Change it in hints.json and regenerate; firmware must do the same. The 90 dB figure is specified with an external 4.096 MHz clock; the internal oscillator shifts the notches by its accuracy.

### sensor-C3 improve (confirmed, also sensor-L3): No test point, no ground hook and no power indicator

- Where: Whole board: 69 parts, zero TestPoint footprints; only LED is D501 on U501 pin 15
- Evidence: Netlist/PCB: no test points. AVDD, 5V0, 5V0_A, VIN, SW, SPI, RS485_TX/RX/DE and DRDY appear only on part pads; only 3V3, SWD and NRST reach a header. Ground for a probe is J501.3 or a terminal screw. D501 is driven by an MCU pin, which is high-Z after reset, so a blank board shows nothing. The board's own bring-up plan asks for scope readings on AVDD, SW, DRDY, DE and TX.
- Consequence: At first power the person sees no sign of life and must hold probes on 0603 pads and 0.65 mm pins next to 24 V parts; a slip can short a pin.
- Fix: Add 1 mm pads for GND (2x), VIN, 5V0, AVDD, 3V3, DRDY, DE, TX and RX; add an LED with 2.2k to 4.7k on the digital 3V3 rail (not AVDD).
- Sceptic, correction: none
- Sceptic, on the fix: Yes. Combine with L3. An LED on 3V3 at 2.2k-4.7k gives only about 0.13-0.27 mA with a 2.7 V LED; on 5V0 with 4.7k-10k it is brighter and less dependent on Vf. Either changes the plan's idle-current window.

### sensor-C4 improve (confirmed): C501 has an MPN and an LCSC number for two different capacitors, and the MPN is under the stated voltage

- Where: C501 (3V3 to GND): value '4.7u 10V', MPN CL10A475KQ8NNNC, LCSC C19666; top.py line 189, fab/sensor-bom.csv
- Evidence: LCSC C19666 is CL10A475KO8NNNC, 16 V (LCSC product page). CL10A475KQ8NNNC is a 6.3 V part (DigiKey product page), below the '10V' in the value. usbhub/top.py pairs C19666 with ...KO8NNNC; hvboost, hbridge and pdtap repeat the mismatched pair.
- Consequence: No electrical failure at 3.3 V. The assembler or a second source may query the line, or fit a 6.3 V part where the drawing says 10 V; the same copied line could matter on a higher rail.
- Fix: Set MPN CL10A475KO8NNNC and value '4.7u 16V' here and in the other three designs.
- Sceptic, correction: JLC assembles by the LCSC number, so the 16 V part would be fitted; paper mismatch only.
- Sceptic, on the fix: Yes: MPN CL10A475KO8NNNC, value 4.7u 16V, in sensor, hbridge, pdtap and hvboost; usbhub's value text can be aligned too.

### sensor-L4 improve (confirmed): The through-hole ground pins are joined solidly to two full ground planes, on parts that are to be soldered by hand

- Where: J101.2 (105.3,112.5), J601.3 (105.3,127.2), J501.3 (119.08,133.9): solid on In1.Cu and B.Cu; J501.1 (114.0,133.9) solid to the 3V3 pour on In2.Cu
- Evidence: All seven zones have connect_pads yes (solid). Measured share of each pad's perimeter joined to the pour is 1.00 on In1.Cu and 1.00 on B.Cu for the three GND pins. The two GND fills are 1781 mm2 and 1708 mm2 on a 1944 mm2 board. The ORDER-NOTES and packet mark these connectors as hand-solder or consign. The nets carry 0.1-0.15 A, so a thermal relief costs nothing.
- Consequence: The iron does not bring the GND joints to temperature in normal time: cold joints or poor hole fill on the supply return and bus ground, while the neighbouring pins solder easily. Removing a terminal for rework is harder still.
- Fix: Set thermal relief for through-hole pads on the GND planes and the 3V3 pour (4 spokes of 0.5 mm, 0.3-0.5 mm gap); keep solid connection for SMD power pads and vias.
- Sceptic, correction: Harder soldering, not impossible: two planes, small board, preheat or a strong iron works.
- Sceptic, on the fix: Yes. Set it for through-hole pads only (KiCad 'thermal reliefs for PTH only'), then refill and re-run DRC.

### sensor-L5 improve (confirmed): Bare metal standoffs or screws would bridge the ground plane to the enclosure through solder mask only, at all four holes

- Where: H1 (103,103), H2 (151,103), H3 (103,133), H4 (151,133); B.Cu GND pour
- Evidence: The B.Cu GND fill comes to 1.55 mm from each hole centre (hole radius 1.35 mm). A 5.0 mm hardware circle, normal for M2.5 standoffs, covers 11.9 mm2 of masked GND copper per hole (8.3 mm2 at 4.5 mm). The design keeps the shield off ground on purpose (C403 1 nF and R403 1 M), and the README says the board is not isolated and that ground differences flow through its ground past the front end. H2 and H4 are at the front-end side.
- Consequence: When the mask is scratched by the standoff, the plane touches the chassis at one or several random corners: an earth loop through the plane, seen as unexplained offset or hum in the load-cell reading that changes when the screws are touched.
- Fix: Add a copper keep-out of 3.0 mm radius around each hole on all layers (the top is already clear), or decide on one deliberate plated chassis hole and keep the other three clear.
- Sceptic, correction: Conditional on metal standoffs and a metal enclosure; mech.json does not state either.
- Sceptic, on the fix: The outer layer is what matters: a 3 mm radius keep-out on B.Cu (and F.Cu) is enough. Leave In1.Cu, the reference plane, whole.

### sensor-L6 improve (partly): 47 vias have their hole 0.05-0.06 mm from the solder-mask opening of a small part pad, so solder theft depends on mask registration

- Where: Nearly every GND and 3V3 drop on F.Cu; e.g. C410.2 via (131.25,117.375), C412.1 via (129.65,117.625), U401.3 via (130.525,126.812), D402.1 via (143.949,114.239), C202.2 via (123.675,105.6)
- Evidence: Computed from the board: via drill 0.30 mm, pad 0.45 mm, centre 0.20 mm from the pad edge, which leaves hole edge to pad edge 0.05 mm and an overlap of 0.025 mm of the via ring with the pad. Count at 0.05-0.064 mm: 47 of 65 vias. Pad-to-mask clearance is 0, so the mask opening ends at the pad edge. Vias are tented, not plugged or filled. The dfm.md warning covers only the 4 vias inside D102.2 and D201.2. That mask registration or expansion is of the same 0.05 mm order is from memory.
- Consequence: On a board with shifted mask some holes break into the pad opening and draw solder from 0603 capacitors and TSSOP pins on one side only: thin joints or a tilted 0603, varying from board to board.
- Fix: Move the drops to at least 0.10-0.15 mm of mask between hole edge and pad edge (via centre 0.25-0.30 mm or more from the pad edge; the 0.3 mm stub track is already there), or order plugged vias.
- Sceptic, correction: Geometry is right; the effect is unproven. The fab's mask expansion/registration is from memory and I could not read it (WebFetch budget refused). The vias are tented on both sides, which limits the solder a slightly exposed hole can take.
- Sceptic, on the fix: Reasonable: 0.10-0.15 mm hole edge to pad edge as the placer default. Plugged vias are an alternative without moving anything.

### sensor-L7 improve (confirmed): The board has no fiducials and its top edge is not ready for V-cut rails if standard assembly is used

- Where: Top edge y=100: C203 pads start at y=100.78, U201 at 100.80, R201 and R202 at 100.88, D101 at 101.05; In1.Cu GND fill to 0.30 mm from all four edges
- Evidence: JLCPCB's assembly capabilities page (web, read once) lists 70x70 mm as the minimum for standard assembly and rails and fiducials as necessary there; this board is 54x36 mm and has no fiducial footprint. JLCPCB's V-cut page (web, read once) asks for at least 0.4 mm from the cut line to copper, 1.0 mm recommended, and 2.0 mm for stress-sensitive parts. In1.Cu is at 0.30 mm. C203, the buck's boot capacitor, is an 0603 MLCC 0.78 mm from the edge with its long axis at right angles to it. Economic assembly needs neither rails nor fiducials, according to the same page.
- Consequence: With economic single-board assembly nothing happens. With standard assembly the board needs a panel made late, a V-cut can expose the inner GND, and bending at break-off strains C203; a cracked boot capacitor stops the buck.
- Fix: Decide the assembly service now. For standard: pull In1.Cu back to 0.5 mm, move C203/U201/R201/R202 about 1.2 mm inwards or use routed tabs away from x=119-128, and add three 1 mm fiducials with 2 mm mask openings on the rails.
- Sceptic, correction: Applies only if standard assembly or a V-cut panel is chosen; nothing is wrong with economic single boards.
- Sceptic, on the fix: Yes; choosing the service first is the real fix. Simplest for standard: rails on the short or bottom edge or routed tabs away from C203, rather than moving the buck.

## usbdev

### usbdev-C1 should_fix (confirmed, also usbdev-L4): The 25.4 mm row spacing does not work on a standard breadboard: no usable tie point is left beside either header row

- Where: J301 (y=127.7) and J302 (y=102.3), pitch across the board 25.40 mm; board edges y=100 and y=130; mech.json fixed_why and requirement MECH-004 ('so the board plugs into a breadboard')
- Evidence: A breadboard has 5 holes per half-row at 2.54 mm and a 7.62 mm step from E to F (Wikipedia 'Breadboard': 0.1 in pitch, five clips, a 0.3 in DIP sits in E and F). So A to J is 4x2.54+7.62+4x2.54 = 27.94 mm = 11 steps. Rows 10 steps apart can only sit in A+I or B+J. For A+I the only free hole of either half is J, 2.54 mm outside the pins of one row, and the board edge is already 2.30 mm outside the pins (102.3-100 = 130-127.7), so a jumper housing (2.54 mm wide) cannot be pushed in. The other row has no hole at all. For comparison a Pico uses 17.78 mm (memory). In addition the CPL places J301/J302/J303 as top-side parts, and pins that plug down into a breadboard need the header body on the underside.
- Consequence: The user plugs the board into a breadboard and cannot connect a wire to any of the 28 header pins; it needs two breadboards side by side, or jumper leads on up-facing pins.
- Fix: Reduce the row spacing to 17.78 mm (two free holes per side) or 20.32 mm (3 free holes in total) and take the board to about 21 to 23 mm wide; with 30 mm width kept, drop the breadboard claim from MECH-004/README and say 'jumper-wire header, pins up' or fit sockets. Decide header side (body below for breadboard) and leave the headers loose in the bag if both uses are wanted.
- Sceptic, correction: 'Cannot connect a wire to any of the 28 pins' is overstated: the row with a free column can take bare solid wire (hole centre 0.24 mm clear of the edge) but not a 2.54 mm jumper housing; the other row has no hole. MECH-004 is an assumed, open requirement, so dropping the claim is a valid fix.
- Sceptic, on the fix: Yes. 20.32 mm gives 3 free holes in total, 17.78 mm gives 4. The board must also become narrower (row to edge about 1.3 mm), which is a full re-layout; the cheap fix is to drop the claim and fit pins-up headers or sockets.

### usbdev-C2 should_fix (confirmed, also usbdev-L3): No pin, button or connector function is printed on the board, although the header order is the board's own invention

- Where: clean.kicad_pcb: 0 gr_text items; J301, J302, J303, J304, SW301, SW302 carry only the reference on F.SilkS; 'GP0-GP11', 'BOOTSEL', 'RESET', 'SWD' are Value fields on F.Fab, which is not fabricated; see fab/usbdev-top.png
- Evidence: Counted in the board file: no gr_text, and no user text except ${REFERENCE}, which sits on F.Fab. J302 is 5V, GND, 3V3, RUN, GP29..GP26, GP21..GP16 and J301 is GND, GP0..GP11, 3V3. J302.1 (raw 5V) and J301.1 (GND) are both the square pin at the left end. RP2040 I/O absolute maximum is IOVDD+0.5 V (RP2040 datasheet, absolute maximum ratings), so a 5 V slip kills a pin.
- Consequence: In the first hour the user must count pins against top.py and cannot tell which button is BOOTSEL. A jumper from the 5V pin taken for GND or a GPIO destroys the RP2040 or a peripheral.
- Fix: Add silkscreen text at 0.8 to 1.0 mm height: pin names along both rows, '5V' and '3V3 OUT' emphasised, BOOT and RESET at the buttons, SWCLK/GND/SWDIO at J303, board name and revision. Remove or shrink the overlapping passive references to make room; if there is no room on top, print names on B.SilkS.
- Sceptic, correction: 'Kills a pin' should read 'exceeds the absolute maximum, can kill'.
- Sceptic, on the fix: Yes. Merge with L3 and put the header names on B.SilkS too if the headers are pins-up.

### usbdev-L1 should_fix (confirmed): The USB-C receptacle mouth sits 0.55 mm inside the board edge instead of flush or proud, so the plug's overmold can hit the board edge before it is fully home.

- Where: J101 at (104.2, 115.0) rot -90, left Edge.Cuts x = 100.0; body front face (F.Fab) at x = 100.55
- Evidence: Footprint HRO TYPE-C-31-M-12: F.Fab body is y = -3.65..+3.65, so the mouth lies 3.65 mm from the origin: 104.2 - 3.65 = 100.55, 0.55 mm inside the edge. (A dump of the board gives the F.Fab outline box as x 100.5 to 100.6, i.e. a 0.1 mm line centred on 100.55.) The KiCad file for this HRO part has no 'PCB Edge' mark. Computed from other KiCad 10 USB-C files that do have both a PCB Edge line and an F.Fab body: mouth past the edge by 2.75 mm (Amphenol 124019772112A), 1.0 (CNCTech), 0 (G-Switch 7025), 0 (GCT USB4110), 0.5 (JAE DX07S016), 0.18 (Molex 105450), 0.5 (Palconn UTC16): seven of seven flush or proud, none recessed. The Type-C receptacle shell is 6.20 mm long (USB-IF ECN, web). Plug shell about 6.65 mm and overmold up to about 6.5 mm high (both memory) leave only about 0.45 mm between overmold and mouth when mated; the connector axis is only about 1.6 mm above the board (body height 3.21 mm, web), so an overmold half-height above that reaches below the board's top face. 0.55 mm recess > 0.45 mm gap: about 0.1 mm short nominally, before outline and placement tolerance.
- Consequence: Slim-moulded cables work; cables with a full-size overmold bottom out on the board edge, seat shallow, do not latch well or drop out when moved.
- Fix: Move J101 so the mouth is 0.3 to 0.5 mm proud: x = 103.35 to 103.15 (the front shell pads then still start 1.3 mm or more inside the edge), and shift CC / ESD parts with it. Confirm against the HRO drawing's board-edge line first. If the same offset was used on PD Tap, check that board too.
- Sceptic, correction: The board is 1.01 mm behind HRO's edge line, not just 0.55 mm behind flush. Replace the comparison with other makers' parts and the remembered plug-overmold sum by the 5.79 mm figure. Not 'blocks': some published boards sit this deep or deeper, and slim plugs mate; whether a given cable latches is not proven. The same (104.2, ..., 270) with the edge at x=100 is on usbhub (128.0) and pdtap (118.0; designs/pdtap/mech.json and the pdtap boards): same fault, same fix.
- Sceptic, on the fix: Yes; exact value: J101 x = 103.19 on all three boards (edge + 3.19 mm), i.e. move 1.01 mm toward the edge. Front shell-pad copper then starts at x=101.34, 1.34 mm inside the edge, and H1/H3/D102 stay clear. Only the short tracks at the connector need extending; U101 may stay (the limit is 6 mm from J101.A6; today about 2.8 mm). Put 'edge at +3.19' in the kit's footprint notes and gate it.

### usbdev-L2 should_fix (confirmed, also usbdev-C3): The 0.5 A polyfuse sits between the two hottest parts and cannot reliably hold the board's own 0.35 A when warm.

- Where: F101 (110.9, 110.3), pad 2 (VBUS_F) 2.0 mm in y from D101's body (109.6, 107.35) and 2.55 mm from U102 pin 3 (113.45, 110.25)
- Evidence: The repo's thermal.py on this board with the declared heat (U102 0.47 W, D101 0.14 W) gives +19 K / +23 K at F101 pads 1 / 2; with assumed 0.17 W in the RP2040 and 0.05 W in the fuse, +26 / +32 K (model error 19 % RMS). Rerating table of a representative part, Littelfuse 0805L050 (web, table on p.2, asked twice): hold 0.50 A at 20 C, 0.40 at 40, 0.37 at 50, 0.33 at 60, 0.29 at 70, 0.23 at 85. Declared draw 0.35 A (budgets.json). At 25 C ambient the fuse sits at about 48 C: 0.37 A, no real margin. At 40 C ambient about 63 C: 0.32 A, below the load. At the 60 C ambient of ENV-001 about 83 C: 0.24 A, 31 % below the load. Even with no board heating the 60 C figure (0.33 A) is under 0.35 A. F101 has no chosen part yet, so other makers may differ slightly.
- Consequence: The board runs on the bench, then browns out or drops off USB after some minutes in a warm place or with 200 mA taken from 3V3, and stays dead until it cools.
- Fix: Use a part that holds at least 0.35 A at 85 C: the same maker's 0805L110 is listed at 0.52 A at 85 C (0805L100 at 0.42 A), same footprint; accept the higher trip current. Also move F101 away from D101 / U102, e.g. to the VBUS pads at y = 117.5. Change FLT-002, which says 0.5 A.
- Sceptic, correction: 0.35 A needs the full 0.2 A header allowance, and 60 C ambient is an assumed requirement; a bare board draws about 0.15 A and is safe. The room-temperature case with full load already has no margin, so should_fix stands. A PTC above its hold rating may trip, it does not have to.
- Sceptic, on the fix: The larger part is right: 0805L110 or MF-PSMF110X (0.52 A at 85 C). Moving F101 to y=117.5 is not free: C101 (110.95, 118.5), R102 (110.65, 117.28) and D301 (113.9, 119.9) are there. With the 1.1 A part no move is needed. See C3 for what the higher trip current gives up.

### usbdev-C4 improve (confirmed): Stock RP2040 firmware built for the default Pico board drives the I2C clock instead of an LED

- Where: U201.37 GPIO25 = SCL (R302, U301, J304), U201.36 GPIO24 = SDA; blue LED D302 on GPIO13; WS2812B on GPIO12
- Evidence: The Pico's user LED is GPIO25 and GPIO24 is its VBUS-sense input (NuttX Raspberry Pi Pico board page; pico-sdk PICO_DEFAULT_LED_PIN 25). The SDK's default I2C pins are GP4/GP5 (memory). A stock blink image therefore puts a push-pull 3.3 V square wave on SCL. No damage: a push-pull high against 2.2k pull-ups draws nothing, and a clock-stretching slave would at worst short the pin at its drive limit. GP14, GP15, GP22 and GP23 are free, and ordinary GPIOs carry I2C too.
- Consequence: The first program everyone loads ('blink') appears dead although the board is good; the Qwiic scan example finds nothing until pins are changed. Time is lost hunting a hardware fault.
- Fix: Put the plain LED on GPIO25 and I2C on another I2C pair (for example GP14/GP15 = I2C1 or GP22/GP23 = I2C1), if fan-out allows. Otherwise ship a small SDK board header plus CircuitPython/MicroPython pin list, and state it in the README and bring-up plan S3.
- Sceptic, correction: none
- Sceptic, on the fix: Yes. The board definition file is the cheap option; re-pinning touches the routed fan-out.

### usbdev-C6 improve (confirmed): Limits that the gates and the bring-up plan rely on disagree with the makers' data sheets for the parts fitted

- Where: designs/usbdev/limits/AP7361C.json THETA_JA; limits/WS2812B-2020.json VDD and VIH_RATIO; requirements.yaml budgets.thermal; bring-up ceiling 5.225 V
- Evidence: (a) AP7361C data sheet p.6: SOT223 thetaJA 110 C/W typ on minimum pad, limits file says 60 (memory). At 0.47 W: +52 K, not +28 K; at the 60 C ambient the junction is 112 C with minimum copper, which leaves 3 K to the project's own 125-10 = 115 C. The pour and 10 vias at the tab will lower that, but 60 is now an assumption to prove, not a figure from the maker. (b) WS2812B-2020-V6 V1.2 p.3: absolute maximum VDD 5.3 V (read twice, web); the file says 5.5 V, and VIH is 0.55 VDD, the file says 0.7. The 5V net is declared max_v 5.5, above the LED's 5.3 V: the gate should have fired. The plan's ceiling of 5.225 V = 0.95 x 5.5 becomes 5.035 V by its own rule. On USB the rail reaches 5.3 V only with VBUS at 5.5 V and about 0.2 V in D101, so exposure is small.
- Consequence: No failure on a normal 5.0 V port. The checks report 'pass' on margins that are not there, and somebody feeding the 5V header pin at 5.5 V, allowed by the design's own table, exceeds the LED's rating.
- Fix: Correct the three figures from the data sheets now on disk. State '5V pin input 4.5 to 5.25 V' in README and requirements. Measure U102 at 0.30 A for the real thermal resistance (S5).
- Sceptic, correction: The 112 C is a minimum-pad figure; this board has a pour and 10+ vias at the tab, and the thermal model gives the tab only +22 K, so the junction is expected well under it. The limits files are marked UNVERIFIED and README items 3 and 4 name both; the new part is the maker's numbers. After the change the bench plan's 5.0 V set point leaves only 35 mV under the ceiling: use 4.9 V or derive the ceiling with D101's drop.
- Sceptic, on the fix: Yes, with that bench set point adjusted.

### usbdev-L5 improve (confirmed): The ground pins of the hand-soldered headers are joined solidly to two full ground planes.

- Where: J301.1 (107.0, 127.7), J302.2 (109.54, 102.3), J303.2 (153.1, 109.54), GND on In1.Cu and B.Cu; J301.14 and J302.3 solid into the In2 3V3 pour; no thermal relief on any zone
- Evidence: All 9 zones have pad connection = 2 (full) and no header pad overrides it (local setting -1, inherit); copper_In1.png and copper_B.png show no gap round these pins. The planes cover nearly all of the 55 x 30 mm board. The headers have no LCSC number, so they are likely fitted by hand. Current per header pin is under 0.35 A, so solid joints buy nothing.
- Consequence: The GND pins take far longer to wet than their neighbours: cold joints on the ground pin of a header, the worst pin to have one, and hard desoldering.
- Fix: Set the plated header pads to thermal relief (4 spokes of 0.3 to 0.5 mm, 0.25 mm gap) and keep solid joints for vias, the LDO tab and exposed pads. A zone setting of 'thermal relief for PTH pads only' does this in one step.
- Sceptic, correction: none
- Sceptic, on the fix: Yes: KiCad's zone setting 'thermal relief for PTH only' (thru_hole_only) on GND and 3V3; vias and SMD pads stay solid. It also relieves J101's shell slots, which is harmless.

### usbdev-L6 improve (confirmed): There is no test point for the 1.1 V core rail although the bring-up plan measures it at several stages, and the nearest probe spot is next to 3.3 V.

- Where: DVDD: C211.1 (132.58, 113.55), C209.1 (131.85, 117.14), C208.1 (142.22, 114.10); neighbour C210.1 on 3V3 at (132.58, 112.52)
- Evidence: The board has 57 footprints and none is a test point. bringup/plan.md asks for DVDD ohms (S1.R.DVDD) and volts (S2BENCH, S4B, S4C) and names a probe slip putting 3.3 V on the 1.21 V net as a hazard. C210.1 and C211.1 are 1.03 mm apart with 0.62 mm high pads: a 0.41 mm gap, less than a multimeter tip.
- Consequence: One slip while measuring the core rail puts 3.3 V on it and can kill the RP2040.
- Fix: Add a 1 mm pad on DVDD with a GND pad beside it, away from 3V3 (free F.Cu area near (126, 107)), and one on VBUS_F. Until then probe C208.1 on the right side of the chip.
- Sceptic, correction: The hazard is already named in the bring-up plan; the missing probe pad is the new part.
- Sceptic, on the fix: Yes. (126, 107) looks clear on F.Cu in the render; the DVDD tap has to be routed there.

### usbdev-L7 improve (confirmed, also usbdev-C5): Each 14-pin header row has one ground pin at its far end, so fast outputs have a return path up to about 30 mm away.

- Where: J301.1 GND (107.0, 127.7) with GP11 at pin 13 (137.48, 127.7); J302.2 GND (109.54, 102.3) with GP16 at pin 14 (140.02, 102.3), ADC inputs at pins 5 to 8
- Evidence: Pin 1 to pin 13 is 12 x 2.54 = 30.5 mm. 'Hardware design with RP2040', section on I/Os: 'It is good practice to include many grounds on I/O connectors ... provide plenty of potential return paths'. The ADC inputs share the single GND pin of J302 with GP16-21 and with whatever load is on 5V / 3V3 (up to 0.2 A).
- Consequence: Noisy readings and ringing with SPI or fast clocks on jumper wires, and an ADC ground offset from load current in the shared ground wire and pin.
- Fix: Give each row a ground in the middle and at the end, and one next to GP26-GP29 for analog return (row length can grow from 14 to 16 pins: 38.1 mm between end pins, still clear of SW301 at x = 144.4).
- Sceptic, correction: The 16-pin claim is wrong: pin 16 would be at x = 107 + 38.1 = 145.1, past the SW301/SW302 pads (left edge x=144.4) and inside the button body, not 'clear of SW301'.
- Sceptic, on the fix: No as written. At most 15 pins fit (buttons moved 0.3 mm right), or swap GP11 / GP21 for GND, or move the buttons.

## pdtap

### pdtap-C1 should_fix (confirmed): The board asks for 20 V, which PD chargers of 45 W and below need not offer, although it only needs about 17 W

- Where: U101.CFG1 (pin 9), net PD_CFG1, R103 DNP; requirements SRC-001 and SRC-002
- Evidence: CFG1 open requests 20 V (CH224K datasheet 5.2.1: 6.8k = 9 V, 24k = 12 V, 56k = 15 V, NC = 20 V; two copies read). Renesas 'USB Power Delivery 02', Table 1 'Normative Voltages and Currents for source': 5 V up to 15 W, 9 V from 15 W, 15 V from 27 W, 20 V only from 45 W. SRC-002's rationale says 'a 30 W charger is enough'; that is only true of a 30 W charger that happens to list the optional 20 V. Load need: 5.08 V x 3 A = 15.2 W, /0.92 = 16.6 W, so 1.84 A at 9 V. A 20 W charger commonly lists 9 V 2.22 A (memory) and would carry it. What the CH224K does when 20 V is not listed is not stated in any of the three datasheet copies read.
- Consequence: With a common 20 to 30 W phone charger the result is undefined: it may stay at 5 V, so the board cannot give 5 V 3 A, although the charger has the power at 9 V.
- Fix: Fit R103 = 6.8k 1 % (9 V). The code is the same in the CH224K and CH224A tables, so it does not wait for that decision. Declare VBUS at 2 A for the re-layout, tell firmware the expected VIN is 9 V (VIN_SNS 1.17 V), and change SRC-001/002 to 9 V, 2 A (about 20 W). R101 then dissipates (9-3.3)^2/1k = 0.03 W instead of 0.28 W, the buck runs cooler, and surge margin to its 30 V limit grows. If 20 V is kept, state 'charger must list 20 V' in the README and requirements.
- Sceptic, correction: State that the failure behaviour is unknown, not proven: the board does work with any charger that lists 20 V. The provable fault is that SRC-002's rationale is wrong.
- Sceptic, on the fix: Yes. 6.8k gives 9 V on both CH224K and CH224A; TPS54302 takes 4.5-28 V and TI's 5 V design covers 8-28 V. Needs a charger with 9 V at 1.9 A or more (18-20 W). Also regenerate the bring-up plan (its windows assume 20 V), change VBUS current_a/normal_v, and swap R103's LCSC code, which is for 24k.

### pdtap-C2 should_fix (confirmed): The 75 pF feed-forward capacitor of TI's 5 V design is missing across the top feedback resistor

- Where: U201.FB (pin 4), R201 100k between 5V and FB, C204/C205/C304
- Evidence: TPS54302 SLVSDG6C Fig. 7-1 (p.14) shows C6 = 75 pF across the 100k. Table 7-2 (p.18), 5 V row: 10 uH, 44 uF, 100k, 13.3k, 75 pF. The board copies every other value of that row. Section 7.2.3.5.3: with low-ESR ceramic outputs 'it could result in low phase margin'. The netlist has only R201, R202 and U201.4 on FB. Eq. 14: fo = 5.1/(5 V x 44 uF) = 23 kHz; eq. 16 then gives 1/(2 pi x 23k x 100k) = 69 pF. All output capacitors here are X5R/X7R MLCC.
- Consequence: The buck may ring on load steps (0.3 to 3 A) or show low phase margin; without a footprint there is no neat way to add the part.
- Fix: Add a 75 pF (68 or 82 pF) 50 V C0G 0402/0603 directly across R201, next to U201.4, before the re-layout. Check it with the load step already in the bring-up plan (S4D.STEP.load).
- Sceptic, correction: Low phase margin is TI's warning, not a computed instability; keep 'may ring'. The bring-up plan already raises the question; the missing footprint is new.
- Sceptic, on the fix: Yes. 68-82 pF C0G across R201 next to U201.4. TI's 49.9 ohm R1 (loop injection point) is optional but useful for a Bode check.

### pdtap-C3 should_fix (partly): The output switch has no real soft start, so a load with a large input capacitor pulls down the rail that powers the MCU

- Where: Q301, C308 (gate to source), R305, R306, 5V rail, U401.VIN
- Evidence: The bring-up plan (S4C.V.dip) already doubts this network; new here is the size of the effect and that the design needs a change. C308 is gate to source, so it delays turn-on but does not limit dV/dt: (R305||R306) x C308 = 9.1k x 100n = 0.91 ms, and the gate moves about 4 V/ms through threshold on a 59 S FET (CSD25402Q3A 5.1). Own time-step model (/tmp/pdtap-circuit/sim.py; C204+C205 = 44 uF, buck 23 kHz loop, 5 A limit): no external load C: 5V dips to 4.6 V, 4.4 A peak; 220 uF: 2.3 V, 9.5 A; 470 uF: 1.6 V; 1000 uF: 1.2 V. STM32G030 VPDR is 1.96 to 2.04 V (DS12991, VPDR row), so with 1000 uF the model resets the MCU, if the LDO conducts backwards when 5V is below 3V3 (assumed). Separately, TPS54302 hiccup: overload for 512 cycles (1.28 ms) stops it for 16384 cycles (41 ms) (5.6, 6.3.11). At its 4 A minimum limit it can charge only about (4 - Iload) x 1.28 ms / 5.08 V = 1000 uF with no load current, 630 uF at 1.5 A, 250 uF at 3 A.
- Consequence: Turning the output on into a board or LED strip with several hundred uF makes 5 V and 3V3 collapse; the MCU can reset, which switches the output off, and the board can cycle without ever starting the load.
- Fix: Best: replace Q301/Q302/C308 with a 5 V load switch or eFuse of at least 4 A with adjustable slew rate and current limit (ideally reverse blocking), set for about 5 ms rise. That also handles the output short and back-feed hazards in the bring-up plan. Cheaper: move the capacitor from gate-source to gate-drain and raise R306 for a 5 ms ramp (470 uF then takes 0.47 A), rechecking turn-off time. State the maximum load capacitance.
- Sceptic, correction: The hazard and the cheap fix are already in the bring-up plan, so report it as 'known, now sized, needs a design change'. Already at about 100 uF the 5V rail falls under the 3.5-3.6 V the LDO needs; the MCU reset is modelled only at 1000 uF and rests on an assumed AP2112 reverse path. With no external capacitance the dip is about 0.45 V, so plain loads work.
- Sceptic, on the fix: Load switch/eFuse: yes, preferred; it must default to off with the MCU blank and have a VIN rating above the 5 V rail. The cheaper fix is WRONG as written. Moving C308 (100 nF) to gate-drain leaves the gate tied to the discharged output while the buck soft-starts in 5 ms: with R305 x C = 10 ms, Vgs reaches about 1 V/ms x 10 ms x (1 - e^-0.5) = 3.9 V, so Q301 turns on at every power-up with the MCU off, breaking FLT-001. Raising R306 with R305 at 100k also cuts gate drive. If a discrete circuit is kept, keep a gate-source capacitor at least about 10 times the gate-drain one (Vgs under 0.5 V at power-up) and resize R305 and R306 together.

### pdtap-C4 should_fix (confirmed): The PD chip choice is still open, and the circuit as drawn is not right for the CH224A

- Where: U101 pins 1, 8, 9; R101, R102, R103, C102; limits/CH224K.json
- Evidence: docs/sourcing/replacements.md: CH224K (C970725) has 0 in stock, CH224A (C42459160) 43,470, same ESSOP-10 pin order. WCH CH224 datasheet V2.1 (atta.szlcsc.com PDF, read through WebFetch, twice for the numbers used): on the CH224A pin 1 is VHV (32 V input, 1 uF to GND, 'mind the voltage rating'), VBUS must be shorted to VHV, CFG1 is limited to 3.8 V, 20 V needs 120k on CFG1, and an open CFG1 is not specified; section 7.2.1: short or 0 ohm R1 and R2 and change Rset. The board has R101 = 1k, R102 = 10k, CFG1 open and a 25 V C102. With 0 ohm links C102 sits on VBUS, where D101 clamps at 27.7 V. For the CH224K, section 6.2's figure carries the labels 1k, 10k and 1 uF, which agree with R101, R102 and C102.
- Consequence: The CH224K version cannot be bought at JLC now. A CH224A dropped into the same circuit has an unspecified voltage request and its supply behind 1k.
- Fix: KEEP CH224K: consign the chip; keep R101 1k, R102 10k, C102; keep R101 in 1206 if 20 V stays (0.28 W); look at figure 6.2 to confirm which resistor goes to which pin; CC pins stand only 8 V, so a CC-to-VBUS short at 20 V is over their limit. USE CH224A (recommended): R101 = R102 = 0 ohm; R103 fitted, 6.8k for 9 V or 120k for 20 V, never open; C102 1 uF 50 V X7R (0805); own limits file (VHV, VBUS, CC, PG 32 V; CFG1, DP, DM 3.8 V; CFG2/3 6.5 V); PD_VDD max_v 21 V; drop the U101.VBUS waiver. CC pins then stand 32 V. Confirm with WCH whether DP and DM stay shorted for PD-only use; the CH224A text does not say.
- Sceptic, correction: The change list (R101/R102 0 ohm, R103 fitted, C102 35-50 V, PD_VDD 21 V, waiver dropped) is already in replacements.md section 1; what is open is that top.py never took it. V2.1 does not mention DP/DM shorting at all. Combine with C1: R103 = 6.8k.
- Sceptic, on the fix: Yes: CH224A with R101 = R102 = 0 ohm, R103 6.8k, C102 1 uF 50 V. Confirm DP/DM handling with WCH or on the bench, and the exposed pad size.

### pdtap-C5 should_fix (confirmed): Buck and inductor heat are declared too low; on the design's own thermal figure the buck passes 125 C

- Where: U201, L201; top.py heat() lines; requirements budgets.power and budgets.thermal
- Evidence: TPS54302 Fig. 7-2 (p.19) read from the picture: about 90.5 % at 24 V in, 3 A, and about 92.5 % at 12 V, so roughly 91 % at 20 V: loss 15/0.91 - 15 = 1.48 W including TI's inductor. Taking about 0.25 W for that inductor leaves about 1.2 W in the IC against 0.75 W declared. With the budget's own 90 K/W: 25 + 1.2 x 90 = 133 C, over the 125 C recommended maximum. With the EVM's 57.2 C/W (section 5.4): 94 C. L201: a distributor listing gives SRP7028A-100M as 3.5 A, 85 mohm max (web search title), so 9 x 0.085 = 0.77 W against 0.35 W declared from '30 mohm'. The 91 % board efficiency (EFF-001) is then not met either.
- Consequence: In still air at 3 A the buck runs far hotter than the plan expects and may shut down thermally if the copper is not as good as TI's evaluation board.
- Fix: Declare U201 1.2 W (about 0.95 W at 9 to 12 V in). Give the re-layout a GND and VIN copper area with vias comparable to the EVM. When replacing L201 (README item 2) ask for Isat at least 6 A and DCR 30 mohm or less at 10 uH; that is probably a larger body than 7 x 7 mm, so choose it before placement. Requesting 9 V (C1) also cuts the loss.
- Sceptic, correction: 133 C uses the design's own 90 K/W, which requirements.yaml calls an estimate, and the 0.25 W inductor share is assumed. Say 'fails its own thermal budget', not 'will overheat'. 85 mohm is a maximum. L201's replacement for current rating is a known item (README 2); the resistance requirement is new.
- Sceptic, on the fix: Mostly. With 1.2 W in U201 and 0.3 W in a better L201 the total is about 1.8 W with copper, about 89 %, so EFF-001 (91 %) fails at 20 V and must be relaxed, or VBUS moved to 9 V (C1), where it lands near 91 %. Choose L201 before placement.

### pdtap-C6 improve (confirmed): Nothing lights until firmware is written, and there are no test points on the rails

- Where: D401 (PA8 via R403), D402 (PB3 via R404), nets VBUS, 5V, 3V3, SW_GATE, PD_OK_N
- Evidence: Both LEDs are driven only by MCU pins, there is no LED on any rail, and the switch is off by default (R305, R307). The netlist has no test-point parts; the bring-up plan itself proposes soldering wires to C202 because 'the board has no test pads'. No firmware exists (README item 8).
- Consequence: A freshly assembled board plugged into a good charger looks dead: no light and 0 V on the terminal. The user cannot tell a missing PD contract from a dead buck.
- Fix: Add a power LED from 3V3 (1 to 2.2k, not MCU-driven) and pads for VBUS, 5V, 5V_OUT, 3V3, PD_OK_N, ISENSE and two GND during the re-layout.
- Sceptic, correction: none
- Sceptic, on the fix: Incomplete: an LED on 3V3 also lights on a plain 5 V port, so it does not separate 'no PD contract' from 'contract made', which is the stated problem. Also add an LED with resistor from 3V3 to PD_OK_N (open drain, active low), after checking the PG sink current.

### pdtap-C7 improve (confirmed): The CH224K limits file gives CFG1 a 13.5 V maximum; the datasheet says 8 V

- Where: designs/pdtap/limits/CH224K.json, abs_max entry ['VBUS','CFG1']
- Evidence: WCH CH224 datasheet V2.1 (atta.szlcsc.com PDF, read through WebFetch, twice for the numbers used), 8.1.3: VBUS pin -0.5 to 13.5 V; 'CC1, CC2, CFG1' -0.5 to 8 V. The file groups CFG1 with VBUS at 13.5 V. No harm on this board: CFG1 only meets R103.
- Consequence: A later design that ties CFG1 to a 9 to 12 V node would pass the gate and damage the pin.
- Fix: Move CFG1 to the 8 V group and cite the V2.1 section. Do not reuse the file for the CH224A, whose CFG1 limit is 3.8 V.
- Sceptic, correction: The English copy has the 13.5 V row worded 'Voltage on CFG and VBUS', the likely source of the error.
- Sceptic, on the fix: Yes.

## kvm, second version (commit 85b2f66; one reviewer, no sceptic)

### kvm2-C1 should_fix: Nothing discharges a device port's 100 uF after the switch turns off, so 5 V stays on an unplugged USB-C socket for many seconds, and the port chip will not power the next device until it has drained

- Where: P1_VBUS to P4_VBUS: C411, C421, C431, C441 (100u), C412/C422/C432/C442, R413/R423/R433/R443 (910k) to pin 5 of U414/U424/U434/U444; U401/U402 OUT pins 8, 9; ID pin 27 -> Q411/Q421/Q431/Q441 gate
- Evidence: The netlist has only those parts on each port net: no resistor to ground except 910k plus the 95k inside VBUS_DET. TI TPS2561 (web, asked twice): neither the block diagram nor the text shows a discharge path on OUTx; its leakage is 1 uA max. Time from 4.99 V to 0.8 V (vSafe0V, memory): 1.005 Mohm x 100 uF x ln(4.99/0.8) = 184 s. With an assumed capacitor leakage of 16 uA (0.01 x C x V, memory) it is still about 20 s. The Type-C limit is 650 ms from detach to vSafe0V (Type-C Table 4-29, quoted in Zephyr's tc_vbus_off constant, web). TI HD3SS3220 section 6.3.1 (web, asked twice): if VBUS is not at vSafe0V when a device is detected, ID stays high until it is. Here ID high keeps Qxx1 off, so U401/U402 stay off.
- Fix: Add 2.2k 0402 from each Pn_VBUS to GND (four parts). With 120 uF: 2.2k x 120 uF x 1.83 = 0.48 s, under 650 ms; 2.3 mA and 11 mW per port while on. Do not exceed 2.9k at 120 uF. Alternatively use a port switch with a built-in output discharge.

### kvm2-C2 improve: The bring-up plan still describes the old converters and USB-A sockets: it will fail both healthy converters, and it never tests the new USB-C functions

- Where: bringup/plan.md rows S2JACK.V.FB1V1 (line 109) and S2JACK.V.FB5 (line 110), S6.USB3.copy (161), source jack note (42); bringup/hints.json; U102 pin 4, U101 pin 2; U3x4 and U4x4
- Evidence: Line 109 expects FB1V1 = 600 mV, window 560 to 640 mV, 'should equal U102 VFB 0.6 V'. U102 is now a TPS562201, whose reference is 0.768 V (0.749 to 0.787 V, limits/TPS562201.json); R104 4.3k / R105 10k at 1.1 V give 0.769 V. The FB5 row expects 1 V, window 0.941 to 1.06 V; U101 is now a TPS56637 with a 0.6 V reference. The plan and hints contain no line for HD3SS3220, CC, ID or plug orientation, and still call the ports USB-A. Each of the six ports has two SuperSpeed paths, one per plug orientation, that is 12, and the plan's 'each port in turn' reaches only one side of each.
- Fix: Regenerate the plan from the current netlist and limits. Add: Pn_VBUS off with nothing plugged; with a 5.1k from CC1 to GND and the hub enumerated, Pn_ID low and Pn_VBUS 4.75 to 5.25 V; Pn_VBUS under 0.8 V within 650 ms of unplugging; SuperSpeed enumeration on all six ports with the plug both ways up.

### kvm2-C3 improve: The requirements still ask for USB-A and Type-B sockets, so the gates check this USB-C board against the wrong interface

- Where: requirements.yaml LOAD-001, MECH-003, IF-002, mech.connectors J401/J402, budgets.area; mech.json keys J301, J302, J401, J402 and their reasons
- Evidence: top.py says all six ports are USB-C by the owner's decision of 2026-12-27. LOAD-001 says 'four USB-A ports', IF-002 'Type-B port to four Type-A ports', MECH-003 'USB-A ports', and mech.json line 83 to 87 still describes Type-B sockets and USB-A stacks. J403 and J404, which the circuit now has, are in neither file's connector list. No requirement states the USB-C facts the circuit relies on: 5 V only when a device is attached, 900 mA offer, both plug orientations, VBUS off time.
- Fix: Change those entries to USB-C, list J401 to J404 separately with new edge positions, and add one requirement each for attach-gated VBUS, advertised current, orientation and VBUS below 0.8 V within 650 ms of detach.

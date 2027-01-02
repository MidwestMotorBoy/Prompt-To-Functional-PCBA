# Linked Wi-Fi light boards: rgbtile, rgbedge

One board per printed 4 inch (101.6 mm) square park tile: 16 RGB LEDs in an even 4 x 4 grid (16.5 mm apart), its own WLED module with its own name and Home Assistant light, and the contacts for
all four sides and its own USB-C socket. One charger in any park feeds the group with 20 V, about 19 parks at most. Asked for 2026-12-31. **Work in progress: not reviewed by a person, not ordered, not built.**

| Folder | What | State |
|---|---|---|
| `rgbtile` rev V | one per park, 96.8 mm across the sides | circuit check, readable pages, KiCad's schematic check and board rule check: 0 errors, 0 open |
| `rgbpower` rev K | the separate USB-C board | not used any more, since park rev Q |
| `rgbedge` | what both share: contact footprints, `side_circuit.py`, `side.py` (copper), `sidecell.py` (drawing), `mech/square.py` (3D files), `card/` (the gold contact card of rev N, no longer used) | its own contact board is no longer used |
| `rgblink` | link board | not used any more |

Build one: `bash build.sh`, then `bash ../rgbtile/layout/make_board.sh <name>`, then `bash layout/heat.sh`.

## Park rev V: a cheaper LED, 4 V instead of 5, and nothing left to solder but the side plugs
Logan, 2027-01-02, asked for a second large review ("keep thinking through additional features that we need and ways to improve, either from power consumption, cost, feature set, ease of use for the user", 11:38 Chicago) and chose "New board and the five features" (13:42). Report: `docs/design-reviews/2027-01-02-rgbtile-2/`. Outline, mounting holes, plugs and USB-C socket are those of rev U; the print changes in one place, the button's hole.
- **LED C26167850** (TZ-5050S2RGB) instead of C22461793, which JLCPCB fits only in its dearer Standard assembly (about $76 more an order with duty; the older cost tables missed that). Same pads, pin order and data. 3.5 to 7.5 V, 0.3 mA dark instead of 1. Green and blue are stronger than in the old one, so the firmware takes green x 0.81 and blue x 0.66. Moisture level 3: bake.
- **LED supply 4.02 V** (3.85 to 4.21): U1 is now TPS54202 (28 V, 2 A, needs R27, R28, C18), U3 is ME6118A33 (drops 0.1 V, 52 uA). The LEDs then understand the module's 3.3 V signal directly (they need 0.7 x supply, 2.94 V at most), so U5 and C9 stay empty and R29 is a 0 ohm link. R9 keeps the LEDs dark until the firmware runs.
  - **If the loose LED test fails** (`bringup/plan.md`, `S6.LED`): `LED_SUPPLY=4.8V` makes the other parts list for the same board: R28 33k, U5 and C9 fitted, R29 left out.
- **Button SW1** (TS24CA, C393942) is on top at the edge of side 1, left of its plug, and the factory fits it. Reached through a 3 mm hole in the print at x -18.7, 15.6 mm above the table, with a paper clip. Nothing is on the underside any more except the bare Tag-Connect pads.
- **Loading:** J7 has six holes (GND, RX, TX, 5V, RST, BTN), 0.13 mm out of line each way so that a bent or straight pin strip holds by itself. With RTS and DTR wired the loader needs no finger on the button. The adapter's 5 V comes in through D10 (J7) or D11 (Tag-Connect) and never goes out, so the charger may be in at the same time.
- **White ink** over the free top (44 of about 80 cm2: the board minus parts, pads and labels) on a green board: the light of a white board for no money. Three 1.152 mm tooling holes for the assembly line.
- **Moved:** D51 to D54 0.8 mm (feet of the printed ring), L1 to (7.25, -0.8), TP1 to (11.6, -1.1), C4 and C5 to x 9.3 and 11.3 (mm from the middle, y up). C7 and the lines round J8 follow.
- **Power:** an ordinary park takes about 0.72 W at 80 mA of LEDs (rev U 0.98), a dark one about 23 to 34 mA at 20 V.
- **Heat, closed tile, LEDs 80 mA, 25 C room** (`sim/first_park.py`, `sim/heat_per_part.py`; calculated, nothing measured, a third of the rise either way):
  | Park | Thermistor | Hottest spot | Rim of the PLA |
  |---|---|---|---|
  | ordinary, four neighbors | 39 C (rev U 44) | 53 C, the module's outer edge (59) | |
  | with the charger, 10 parks, one side open, typical / worst PD chip | 40 / 45 C (44 / 49) | 53 / 63 C | 41 / 43 C |
  | with the charger, 19 parks | 43 / 49 C | 55 / 68 C | 44 / 47 C |

  In a 30 C room add 5 C. Bare board at full light: 12 C above the room on average, 3.5 less than rev U (`layout/heat.json`).
- **Cost at the door** for 5 / 10 / 20 parks, with duty, parcels, plugs where parks meet, one charger and filament: about $213 / 283 / 464. Boards alone with duty: $102 / 132 / 220. See `cost-breakdown.md`.
- **Not measured, not built.** First buy the small parcel in `before-the-order.md`.

## Park rev U: the Wi-Fi module on top, one mounting hole less
Logan, 2027-01-02: "any way to get the ESP12F on the top of the PCB without messing with the LEDs?" (09:54 Chicago), "could you get rid of a mounting hole instead?" (09:58), then chose "Yes, move it to the top" (10:00). The circuit, the LEDs, the plugs, the USB-C socket and the firmware are those of rev T.
- **U4** stands on top at the left edge above side 4, antenna in the top left corner (board x -44.75 to -28.75, y up 15.95 to 39.95, 3.5 mm tall). JLCPCB fits it in the same pass: one more loading fee, about $4 per order with duty. Only the button is left on the underside.
- **Outline:** 3.15 mm more board at x -45.65, y 16.05 to 39. Its last 1 mm stands out past the step. A 2 mm slot beside the tab stays open for the plug guide; the guide is 2 mm narrower on that side and fits all four sides.
- **Holes:** the one at (-37, +37) is gone. The other three stay. That corner needs a support without a pin.
- **Footprint `ESP-12F_NarrowLands`:** KiCad's, lands 0.35 mm shorter outside (0.5 mm of toe left), no pads for the six flash contacts. 0.3 mm from its lands to those of LED 13: looked at, not tried. Reworking that LED or the module is tight.
- **Keep free of parts on all four sides:** 12.75 to 14.6 mm from the middle of the side, 41.2 to 43.7 mm from the middle of the board, and 0.9 mm more around it for the board's play. The feet of the printed ring stand there (3D Print Slop, 2027-01-02; they found no conflict with rev U in the model). C7 was moved 1.6 mm inwards for it; D51 to D54 at 11.3 to 12.5 stay and are what the feet were moved away from.
- **Heat at 80 mA, ten parks, 25 C room** (`sim/heat_per_part.py`; calculated from data sheets and a hand model, nothing measured): ordinary park 0.98 W: LEDs 0.43 (16 x 0.027, light not subtracted), module 0.26 (3.3 V x 80 mA, assumed average), U3 0.17, U1 0.10, L1 0.03. Charger park 1.11 W typical, 1.33 W worst: also Q6 0.05 / 0.09, U6 0.07 / 0.24, side transistors and contacts about 0.01, copper 0.005.
  - The module's corner has less copper around it: the board under the module is estimated at 53 C and its outer edge at 59 C in an ordinary park (rev T: 45 C, and 53 C at the hottest spot, U3). On the pessimistic side, because the model puts all the module's heat into its lands and none into the air. The thermistor reads 44 C then, 1 C less than in rev T, so it does not see this spot. Charger park, worst chip: 66 C at U6, as before. Measure the module's edge on the first board.
- **No copper** within 7 mm beside the antenna on the right and in the whole corner. The ground under the module is whole.
- **Light:** the module is 1.9 mm taller than LEDs 12 and 13 next to it and blocks only light below about 27 degrees there (estimate).
- **`layout/maproute.py`** now finds all lines of the module, tries many orders, and prefers results that cut off no ground. Needs gcc.

## Park rev T: what the 20 agent review asked for, and the first features
Logan, 2027-01-02: asked for a review of faults "but what are things that we can make better", "a holistic standpoint", then chose "Fixes, 3 board changes, first features" (08:53 Chicago); LEDs stay RGB. Report: `docs/design-reviews/2027-01-02-rgbtile/REPORT.md`. Outline, mounting holes and plug places are those of rev S.
- **R15 1M to 10k** (same line as the other 10k): C15 now empties between pulses, so a fast train of dips holds all four sides of a park off. `sim/hold_off.py`: gate held at 0.07 to 0.09 V in three corners, 5.2 V (useless) with 1M. Only the park with the charger uses it: "Restart the others" and "Others off" on the map page, and by itself when another park heats with its LEDs off. A hung module lets go after 1.5 s. It cannot cut off the charger park itself or a hard short.
- **R13 below R24** (was above): 3.3 V, RT1, TEMP, R24, TEMP_ADC, R13. Three joints that used to fail as "cold" (LEDs stay on) now read 0 V, a fault. Shorted RT1: 1.06 V. 0.13 / 0.32 / 0.42 V at 25 / 50 / 60 C. **Needs the new firmware, `park-wled-16.0.1-rev2.bin`; the old file would switch off at about 60 C instead of 50.** Updates refuse to mix them (release name PARK2).
- **TP6, TP7, TP8:** 5 V, data and ground after the last LED, for a few more LEDs of this kind inside the model. Board coordinates 29.9 / 27.4 / 24.9, 29.3 mm toward side 1. Count them in on WLED's LED page; the same current limit then covers them.
- **Firmware:** brightness slider works all the way on white (the limit is now the top of the slider and comes back slowly, so effects do not pump); steadier dimming near the heat limit; the heat guard survives WLED's low-memory rescue; 15 s instead of 2 min for "still heating" above 60 C; lost Wi-Fi packets no longer clear an alarm or a park; another set's trouble does not dim this one; warns about a neighbor whose module is dead; LED signal well inside the data sheet; map message can grow without splitting old and new parks; 1 ms pause for the radio (what it saves is not measured).
- **Trouble lights:** blue = no Wi-Fi yet; two red blinking LEDs = bad contact on that side; all red, slow = unplug; white blinking = "Find it".
- **Map page** runs the set: all on, off, brightness, keep this look, find, rename, restart or switch off the others. Parks joined but missing on Wi-Fi are drawn dashed.
- **`homeassistant/`:** one light for the set, warning to the phone, charger off at a heat alarm, map card. Ran in Home Assistant 2026.12.4 against made-up parks.
- **The side plug, checked against Amphenol's own 6 way drawing (10120045-600 rev B), 3D model and specification GS-12-1079 rev D**, which Logan sent on 2027-01-02:
  - Footprint: all eight pads, sizes and distances, are those of the drawing. Our tab ends 0.2 mm behind the body's front on purpose (drawing: flush), so that neighbors' boards cannot touch.
  - Two of the maker's models joined back to back at 13.10 mm: only blades and forks meet, nothing else collides. The real plug fits the printed guide in the model.
  - **Depth is less than read before:** blade and fork touch for boards 0 to 0.6 mm too far apart, not 0.8. The blade has a shallow waist that the fork sits in up to about 0.45 mm. This replaces the 0.8 mm in "Park rev R" below.
  - Sideways lead-in 1.0 mm, as read before.
  - Current: 3.5 A a contact with all six loaded (5 A is for 2 contacts). The set takes 1.3 A over two. Contact resistance at most 18 milliohm new, 23 aged; we had assumed 50.
  - 10 joins, up to 30 N to join and at least 7.5 N to part: confirmed.
- Tested on a computer only. Nothing has run on a board.
- **Answers to 3D Print Slop, 2027-01-02 (calculated, nothing printed):**
  - Not 3.7 mm pins: 0.53 mm at most leaves 0.07, but a hole may be 0.13 larger and 0.075 off on each board, and a base warming 15 K more than the board grows by about 0.07. The tight pins also take away the sideways float that the plugs need. Keep 2.5 mm pins and 0.9 mm play.
  - Instead a **clip over each joint** (`rgbedge/mech/joint_clip.py`): a roof on both housings and two lips behind them, 13.30 mm apart, 18 wide, reaching down to 1.5 mm above the board. Joined plugs are 13.10 back to back, so the joint opens 0.2 mm at most, whatever the bases do. In the model it touches neither plug nor solder tails. It is also the bar that presses a joint down. It needs the space above the plugs to be 8.8 mm deep from the tile's face.
  - Parting force: 7.5 N a side is the least, 30 N for four; the maker gives no most. Size for 30 N a side, 120 N in all. Lift under the tab's two flanks, close to the board's edge, one side at a time.
  - 31 mm is the opening for a side plug's tab alone (+/-15.5). The USB opening stays at x 18 to 34, 12.4 to 20 mm above the table.

## Park rev S: what the 16 agent review asked for, and plugs you solder in a guide
Logan, 2027-01-01: chose "Fix all, with a board update" (21:42 Chicago), and for the plugs: "If it's a significant cost reduction, I'm willing to do that. Before my issue was that it seemed like there was no really guide to making sure things were well aligned" (21:47). Outline, holes and plug places are those of rev R, so the print does not change.
- **Plugs by hand, in a printed guide** (`../rgbedge/mech/plug_jig.py`): a clip on the board's 28 mm tab, stops against the edge; the plug's fingers sit in its pocket, 0.1 mm of play a side. Checked on the 3D models only: it touches neither board nor plug, and a plug 0.3 mm off does not fit. The footprint has no solder paste (bumps would tilt the plug) and has corner marks. Saves about $38 / $41 / $47 / $59 for 3 / 5 / 10 / 19 parks and the question whether JLCPCB accepts parts over the edge. To go back: paste on the footprint, take `ByHand` off in `side_circuit.py`.
- **D4, SMAJ5.0A on 5 V:** if U1 fails short, D4 shorts the line and the charger cuts off. Limits the damage only. 2.3 mm tall, on top, 24 mm right of the middle.
- **Tag-Connect takes 5 V on pin 1** (was 3.3 V, and a 5 V cable killed the module); 1k in CTS and RTS (R25, R26).
- **R24, 10k between thermistor and module:** a shorted thermistor no longer puts 3.3 V on a 1 V input.
- **TP2 and TP4 are holes now**, for soldered test wires. Their underside is under solder mask (since 2027-01-02 UTC, asked by 3D Print Slop): TP2 carries 20 V, 3 mm from the BUTTON end of SW1 (GPIO0, 3.3 V, no series resistor). Solder from the top, take the wires out before the board goes into a tile. Ground vias beside the USB-C socket and at each plug's tabs. Labels at least 1 mm high.
- **Firmware:** own LED current limit, real dimming near the heat limit, warnings for a bad contact, for two chargers and for heat with the LEDs off, one setup network per park. Tested on a computer only.
- **Power-up plan:** the tool now knows the P-channel switches; the tables were read by eye: open sides and the unused USB-C socket 0 V, 20V about 4.3 V while only the adapter feeds the board.
- **Not done on purpose:** surge parts on the DETECT contacts (1-3, unproven), moving the thermistor (11-2), a resistor for the 3.3 V chip's capacitor before it has been measured (3-3).
- **Cost:** about $107 / $132 / $188 / $291 for 3 / 5 / 10 / 19 parks with duty, before shipping.
- **CH224A's own current:** the data sheet's table has shifted columns; most likely 1.8 mA typical, 12 mA at most. Measure it (`S6.USB.in`).
- **D1 is sacrificial:** if a park is ever fed backwards, it takes the current until the charger cuts off, and may not survive.

## Park rev R: a real plug on every side
Logan, 2027-01-01, 20:49 Chicago, chose "Real plug, same part on every side" over springs on round posts. Those (rev Q, commit d0671c9) stay as the backup: `contacts()` in `rgbedge/side_circuit.py` and both footprints are kept.
- **Part:** Amphenol RotaConnect 10120045-600LF, 6 contacts, one a side, gold, 5 A and 125 V a contact. Digi-Key had 885 at $0.96 for 50. Not in JLCPCB's catalogue: global sourcing.
- **Contacts**, left to right seen from outside: 20 V, GND, DETECT, HERE, GND, 20 V. Turned half round, 1 meets 6, 2 meets 5, 3 meets 4, so any side fits any side. Two contacts off one way a ground lands on DETECT and the side stays dead; the other way (or three off) 20 V lands there and the side can switch on.
- **Place** (`BODY`, `EDGE` in `rgbedge/side.py`): body front 48.6 mm from the middle, board edge 48.4, fingers reach 53.0, 2.2 mm past the tile's face at 50.8. Joined back to back 13.10 mm. Plug 14.8 to 18.3 mm above the table.
- **Joining: straight down only.** `rgbedge/mech/joint_plan.py` checks on the plan that no part of one side lies over the other. Pushed together level, the plugs can shove the loose boards back farther than the contact reaches (below), and a park could not enter a corner.
- **Depth:** blade and fork touch 2.2 mm behind the tips and the blade goes on for about 0.8 mm. So two boards may stand 0 to 0.8 mm too far apart; the other way the round noses push them off. Needed: +/-0.56 mm on a good print, +/-0.75 on a poor one (`study/joints-and-map-2027-01/tolerance.md`). Just enough.
- **Sideways:** tapers take about +/-1.0 mm, needed 0.66 good, 0.83 poor; once in, +/-0.1. So the board must be able to move 0.9 mm every way and rest in the middle. Holes are 4.3 mm now, for 2.5 mm printed pins: **no screws.**
- **For the print, not agreed with 3D Print Slop:**
  - Opening per side 30 mm wide, 12.7 to 19 mm above the table (was 43.5 wide). Side 1 also has the USB-C plug, board x 20 to 33 mm.
  - From that opening a channel 24 mm wide and 2.5 mm deep runs to the top AND the bottom of the base's wall, so that the neighbor's fingers can come down past it. The cover needs the same notch.
  - So bases are joined first and the parks set on top. If a park's top cannot come off, the channel shows at its edge.
  - Locating bumps must be upright ribs, not knobs that stop a base from coming down.
  - Four thin printed springs hold the board centered; up and down play 0.3 mm at most, because the base has to push the plug in.
- **Answers to 3D Print Slop (2027-01-02 UTC; they fitted a redesigned base in the model, nothing printed):**
  - Lead-in when lowered: every finger has 0.5 mm 45 degree corners on top and underneath (front view, 10120045-400C). Checked on the corrected 3D model: with 1.0 mm sideways the corners still meet, at 1.1 the flats land on each other. With bases 0.2 mm off, the springs must rest each board within 0.3 mm of the middle. The first STEP had square fingers.
  - Open sides are off, but metal that bridges only DETECT and HERE (the two middle contacts) looks like a neighbor and switches that side on. A plastic end cap over open sides prevents it.
  - Pulled apart level: no damage expected with the charger unplugged, one of the 10 joins used. Powered, up to 1.3 A is broken at 20 V: not tested (`S6.MAKEBREAK`). Better if the base's ribs are dovetails, so that bases only come apart upward.
  - Charger side: USB-C plug bodies go up to 12.35 x 6.5 mm and must come through the wall almost to the socket, so the opening at x 20.1 to 33.1 mm must span 12.5 to 20 mm above the table (19 was too low), through wall and cap.
  - Centering springs of 4.4 N per mm are fine (estimate): 4 N bends one finger at roughly 20 MPa, little for LCP; cams in with about 7 N extra push. **Corrected by the review below:** use 1 to 2 N per mm, and 30 N a side, 120 N between four neighbors.
- **Force:** about 10 N at most to join and 6.7 N at least to part a 4 contact pair ([RS data](https://assets.rs-online.com/v1699047958/Datasheets/17d5183a4569cb39873240931bfd9110.pdf)); 6 contacts more.
- **Design review, 2027-01-01** (`docs/design-reviews/2027-01-01-rgbtile/REPORT.md`, 16 agents, nothing blocks) replaces these print numbers: joining force up to 30 N a side and 120 N between four neighbors (GS-12-1079 page 4: 20 N for 4 contacts); firm stops under the board beside each plug, 0.3 mm below and 0.3 mm above its normal height; finger channel 3.5 mm deep; USB opening x 18 to 34 mm, 12.4 to 20 mm above the table; centering springs 1 to 2 N per mm; PETG or ASA for everything that touches the board; base pitch 101.53 mm on average, not below 101.50 (the finger tips touch the other plug at 101.60, so each joint pushes the boards on by the difference: 0.3 mm at the ends of 10 in a straight row, 0.6 of the free 0.9 at 19), so at most about 10 in one straight row until measured. Its firmware, guide and power-up plan fixes are in rev S.
- **Life: 10 joins promised (GS-12-1079), 20 at most (brochure).** Fine for a set that stays put, not for rearranging it weekly.
- **Heat** (`sim/first_park.py`, as below, one side open; typical / worst): 10 parks 46 / 50 C at the thermistor, 53 / 67 C at the hottest spot; 19 parks 48 / 54 C, 55 / 72 C. One to four degrees more than rev Q, because the board is smaller. In the worst case the charger park now switches its LEDs off at the 50 C setting with 10 parks too.
- **Cost:** about $111 / $138 / $200 / $330 for 3 / 5 / 10 / 19 parks, plus shipping the plugs to JLCPCB.
- **Before any order:** join two loose plugs from above, out of line, 50 times (`S6.PIN`, `S6.KNOCK`, `S6.MAKEBREAK` in the power-up plan).

## Park rev Q: USB-C on every park, no power board
Logan, 2027-01-01, picked "USB-C on every park" over a separate power board. `rgbpower` is no longer part of the set.
- **Where:** beside side 1, board x 20 to 33 mm, mouth 1.5 mm behind the tile's face, where a neighbor's springs cannot reach the shell. The charger park needs side 1 free, so that park always has an open side.
- **Print:** on side 1 the opening runs from 21.75 mm left to about 33 mm right of the middle seen from above (a plug body can be 12.4 x 6.5 mm). Magnets start at 33. Other sides stay at 43.5 mm wide, 12.7 to 21 mm above the table. Not agreed with 3D Print Slop.
- **Circuit:** CH224A asks for 20 V (R17 120k). D2 clamps surges. C16 and C17 are 1 uF, because USB allows 10 uF at plug-in.
- **In, never out** (`sim/usb_in.py`, 16 corners, generic models): P-FET Q6 joins the socket to the 20 V ring only while the socket is the higher of the two. Unused socket: 0.02 V at most. A second charger, 0.05 to 5 V lower, takes under 2 mA. Drop 20 to 170 mV. R23 is needed: without it one mix of parts stays on by itself.
- A Schottky diode was drawn first and dropped: 0.2 W with 10 parks and 0.45 W with 19 put the thermistor's spot 2 to 6 C higher and itself at 70 to 85 C.
- **Map:** GPIO13 is high while the charger feeds this park (R18, R19). The map puts that park at the back; "?" marks a live neighbor that says no number. Test: 271 of 271 random sets right.
- **Heat** (`sim/first_park.py`, 25 C room, LEDs 80 mA, hollow park on PETG, one side open; typical / worst chip current of 1.8 to 12 mA):
  | Parks | Thermistor's spot | Hottest spot on the board |
  |---|---|---|
  | 10 (0.5 A) | 44 / 49 C | 52 / 64 C |
  | 19 (1.0 A) | 47 / 52 C | 54 / 68 C |

  Worst case with 10 parks the charger park dims itself; with 19 it can switch its LEDs off. In a 30 C room add 5 C. Measure U6's current first (`USB.in` in the power-up plan).
- **Cost:** about $102 / $123 / $168 / $281 for 3 / 5 / 10 / 19 parks, everything included, against $128 / $147 / $188 / $292 with the power board.

## Park rev P, power board rev K: factory-built springs and posts
Logan, 2027-01-01: "it needs to be factory built. I want the things to all snap together cleanly", cheaper than $280 for 10, and nothing that depends on hand alignment; soldering the Wi-Fi module is fine.
- **Springs:** two Hanbo BAT-03P30H54Y a side (C56124464, a phone-battery connector, locating pegs). Seen from outside: GND +4, HERE +10, 20 V +16.3 mm; the other fingers are not connected.
- **Posts:** three Sinhoo SMTWE2060MTJ a side (C2928185, 4.35 x 6 mm steel, tinned) at -4 GND, -10 DETECT, -16.3 20 V. Each stub sits in a 3 mm notch of the edge.
- **Depth:** `POST` and `SPRING` in `rgbedge/side.py`. Housing front 50.15, post front 50.75, free nose 52.07 mm from the middle, tile face 50.8: pressed 1.02 mm of 1.27. Nose 3.8 mm above the board, 18.4 mm above the table.
- **Board:** 100.0 mm across, tabs 42.6 mm wide. It reaches to 0.8 mm behind the tile's face.
- **Print:** opening per side about 43.5 mm wide, 12.7 to 21 mm above the table. Not yet agreed with 3D Print Slop.
- **Out of line** (`sim/slide_cases.py`): a side can switch on only within 2.5 mm of its place, and a 20 V spring meets a ground post first at 9.9 mm.
- **Joint study, prices, rejected parts:** `study/joints-and-map-2027-01/factory-built.md`.
- **Open:** the spring's drawing has no current, voltage or life rating; gold springs on tinned posts wear worse than gold on gold; free springs stand 1.3 mm past the tile's face and can bend; only 800 in stock (8 a park, 2 for the power board).

## Park rev N, power board rev J: gold cards, self-mapping, a reset button you can reach
Logan, 2027-01-01: chose "Snap together: pins on a gold card", then "I want the parks to be self mapping", then "add some way to hard reset that restores the park back to factory default".

**Gold card** (`rgbedge/card`). One upright card, 15 x 6.4 x 1.6 mm, replaces three brass blocks on each side. Both faces and both ends are equal, so there is no wrong way to solder it. Its face is where the blocks' ends were (50.6 mm from the middle), so pin depth, sideways room and misfit behavior are as before; the height room grows from a 2 mm block to 4.4 mm of bare gold, which keeps a pin on the contact with +/-0.95 mm of height error. It needs gold (ENIG), because the pins are gold and gold on tin wears badly ([Molex](https://www.molex.com/en-us/blog/gold-or-tin-vs-gold-and-tin)).
- Board edge now at 49.0 mm (was 48.8). `PIN` in `rgbedge/side.py` is the one number that moves the contact depth once a loose pin has been measured: free travel must be 1.6 mm or more.
- Print: the wall needs an opening for the card, about 16.5 mm wide from 11.2 to 18.2 mm above the table (card 11.4 to 17.8).
- Price: [OSH Park](https://docs.oshpark.com/services/two-layer/) asks $5 per square inch for three copies, gold included: about $0.25 a card, $11 for 10 parks with the power board, shipping not included.

**Self-mapping.** 16 more parts per park, all without a loading fee, about $2.60 for 10 parks.
- Listening: the 27k on each HERE pin now ends at a transistor (Q6x) instead of ground. HEARDx is low while a live neighbor is there.
- Talking: GPIO16 dips all four DETECT lines for about 20 us (Q5 and one diode a side). The rhythm of the dips spells the last three bytes of the park's Wi-Fi address, checked and heard twice before it is believed. Every side hears only its own neighbor.
- Over Wi-Fi the parks tell each other what they hear, and each one works out the same map: `http://<any park>/map`.
- The power board's card has 22k to 20 V on the middle pad: a neighbor that never says a number. So the map knows where the power comes in.
- `sim/map_link.py`, 96 worst-case corners: every dip arrives (17 to 23 us), gate drive stays at 4.76 V or more, a side still opens 5 ms after the neighbor leaves while talking, 20 V on a HERE pin puts 0.7 V on the transistor. Generic models.
- `firmware/test/test_park_map.cpp`: 272 maps of random sets of 1 to 19 parks, moved parks included, with late timers and a fifth of the Wi-Fi packets lost: all right.
- **Not tried on hardware.** Breadboard first: two ESP8266 boards and two of these circuits, 10,000 numbers sent with WLED busy. Pass: over 99 % heard, none wrong, gate drive above 4.5 V, side off within 20 ms.
- The long lines are drawn by `layout/maproute.py` after every layout change.

**Hard reset.** The button moved to the underside, where a finger reaches it under a finished park. Holding it for 10 s erases everything (`firmware/park_reset`): red blinking from 7 s, red at 10 s, restart as new. It reads the pin itself, so no setting can turn it off.

**Cost**, park boards with assembly, the extra module and duty, cards included: $80 / $98 / $138 / $238 for 3 / 5 / 10 / 19 parks, $4 to $1.50 less than rev M, the map included.

## Park rev M: no fuse
Logan, 2027-01-01: "I'd much rather us just rely on upstream USB protection." F1 is gone; its place is a 20 V test pad (TP2). About $4.50 less for 5 to 19 parks.
- **What is given up.** A short in one park now makes the charger shut off the whole set, instead of that park alone. A partial fault in a park is no longer stopped at 3 to 7 W: it can take whatever the charger gives, up to 45 W, and a charger does not see it as a fault. Use the smallest charger that carries the set (30 W for about 10 parks).
- D1 stays (2 cents): with a tile yanked sideways onto reversed 20 V it conducts until the charger cuts off; if it dies it fails short, which also trips the charger.
- Older paragraphs below that mention F1 describe rev L and earlier. Studies of other joints and of a map of the set: `study/joints-and-map-2027-01/`.

## Park rev L: a cheaper transistor in the side switches
Logan, 2027-01-01: the "home-made PFET driver" meant the detect switch of the sides; is a ready-made chip cheaper once JLCPCB's assembly is counted?
- Park boards with assembly and duty, 3 / 5 / 10 / 19 parks (`sim/trim_side.py` for what works):
  | Side switch | 3 | 5 | 10 | 19 |
  |---|---|---|---|---|
  | rev K: 13 parts a side, AONR21357-ES (carries a $3.07 loading fee) | 99 | 117 | 167 | 255 |
  | ready-made switch ETA7014 with its bare minimum, two resistors (does not work here: it switches on with a high level, DETECT pulls low) | 96 | 113 | 158 | 243 |
  | the same with what it needs around it: a transistor to turn DETECT round, lock-out, capacitors | 97 | 115 | 161 | 249 |
  | **rev L: the same 13 parts, HL3407A (no fee)** | **93** | **110** | **155** | **240** |
  | rev L without fast-off: fails, 28 to 52 A at contact bounce | 92 | 108 | 152 | 235 |
  | rev L without fast-off and lock-out: fails the same way | 91 | 107 | 151 | 232 |
- ETA7014 also gives no soft-start time and nothing about current from OUT to IN, which every side needs, and its cut-off is specified only up to 20 V.
- HL3407A (C28646269, SOT-23, 30 V, gate 20 V, 53 mOhm typical at 4.5 V, 35,431 in stock): the first park runs 0.5 C warmer with 10 parks, 2 C with 19, up to 3 C with all radios at their peak.
- **Given up:** it is rated for 15 A pulses, not 200 A. A live tile yanked sideways onto a ground pin takes 38 to 45 A, which can destroy the side's transistor and leave that side always live. The bumps, the cover and "unplug first" are what prevent it. Repeat check SIDE.dead after any such accident.

## Park rev K: heat guarded by firmware, no LED switch
Logan, 2027-01-01: why does anything need to do the switching, can the limit be tuned later, custom software is fine, use a watchdog, then "look holistically at your design approach" (the LED switch was a home-made driver of six parts).
- Out: the thermostat chip U6 and its parts, and the whole LED switch (Q6, Q7, R3, R4, R12, R15, R17, C8, C15). The LEDs hang on the 5 V. In: thermistor RT1 with R13 and C14 on the module's analog input.
- Estimated for 10 parks, parts, assembly and duty: rev J $172, a ready-made load switch with a heartbeat $173, our own driver with a heartbeat $171, no switch $167. For 19 parks: $263, $263, $262, $255.
- `firmware/park_heat` is an add-on to WLED 16.0.1. It dims from 45 C and turns the LEDs off at 50 C; both are settings, 60 C is the most any setting allows. A missing or shorted sensor turns the LEDs off.
- Frozen code: the ESP8266's own two watchdogs, and a third in the add-on for a loop that hangs while Wi-Fi still runs (restart after about 10 s). WLED sends black to the LEDs when it starts.
- **What is given up.** A module that dies for good leaves the LEDs at their last color, and nothing measures heat then. That last color is still inside the current limit, 80 mA as set up, the normal load the tile is sized for. The add-on never lets the limit go above 240 (160 mA of LEDs). Only garbage on the data line at the moment of death could light them brighter, up to what F1 lets through (about 3 W). With normal WLED instead of ours there is no heat guard at all.
- LEDs that are off but powered draw a little, 16 controllers instead of none. Not measured.

## Cost cuts before that: park rev J, power board rev I
Logan, 2026-12-31: "any other parts we can trim to cut cost", "get rid of the fuse too", "we don't need a dead till off circuit either", then "No i want detect on the light boards just not on the power board" and "you can have the pins on it just not the protection circuit because it is unneeded". (Rev I of the park board and rev H of the power board had no detect anywhere; not used.)
- Park boards keep the side switch with HERE and DETECT on all four sides: open sides are dead.
- **The power board has no switch, no fuse and no detect circuit. Its contacts are live whenever the charger is plugged in.** It keeps the HERE pin with its 27k resistor (R415), because a park's switch only turns on when it finds that resistor. Without it the whole set would run through the first park's body diode, about 1 W. It has no DETECT block.
- TPS2553 is gone: the LED supply has no current cut-off of its own. A short there is limited by U1 and ended by F1. AP2112K is now AMS1117-3.3, straight from 5 V. JLCPCB adds no fee for these.
- Kept then, removed in rev M: each park's 0.16 A fuse F1.

## Contacts
- Seen from outside: spring pins right of the middle, GND 6, HERE 11, 20 V 16 mm; the gold card left of it, GND 6, DETECT 11, 20 V 16 mm. Pin axis 15.40 mm above the table.
- A side is made for the neighbor's 27k resistor. A ground pin or a live 20 V pin on DETECT leaves it off (`sim/detect_window.py`), but anything from about 12k to 150k to ground can wake it: damp or a fingertip may do. Keep the contacts dry and clean, indoors, away from metal dust.
- Known gap, found in review: tiles pushed together one contact over (3 to 7 mm) CAN switch a live side on, because DETECT then sits on the dark tile's 20 V pin, whose empty capacitors look much like the 27k. The dark tile stays dark. If the live contact also touches the neighbor's ground block it drops to about 0 V and at most 3 mA flows, since that ground returns only through 27k (`sim/shift_block.py`). A real short needs a second fault too, and then the charger cuts off the group.
  What closes it is the print: 2.5 mm bumps and pockets on every side (3D Print Slop, in their model) keep the faces apart when out of place. That needs the printed cover under the tile: without it a bump can drop into the open slot about 20 mm out of line. So the cover is required on every powered tile. Circuit options, not used: a second transistor per side (about $0.20 to $0.40 a park and a new layout; better, but not proven off in the worst corner), HERE and GND swapped (worse, can feed a dark tile backwards), other spacing (moves the gap to another offset).
- When the neighbor leaves, the side stops carrying current within 20 ms, before the pins can reach a wrong block if the tile moves slower than about 0.3 m/s (`sim/seam_lean.py`, `sim/slide_cases.py`). From a position 5 mm out of line, where a side can wake, only 1.4 mm is left and an ordinary push (0.12 to 0.2 m/s) is faster than the switch-off. The short that follows stays inside the transistor's ratings (`sim/slide_short.py`).
- The one case found that can break a part: a tile yanked about 10 mm sideways, faster than 0.3 to 0.5 m/s, with the faces still pressed together and no other ground between the two. The neighbor's supply is then reversed for a moment (44 to 52 A, about 0.1 J) and its U1 may fail (`sim/ungrounded_neighbor.py`, from before D1 was added; D1 now clamps it and F1 opens, not simulated). The bumps and the cover prevent it.
- The power board's own joint has none of this protection. About 10 mm out of line its live 20 V pin would meet a park's ground block, and only the charger would stop it. Fit and remove it with the charger unplugged.

## Changed from the written request
- 20 V instead of 12 V: USB-C chargers of 45 W or more normally offer 20 V, 12 V is optional.
- A Wi-Fi module (ESP-12F, ESP8266) in every tile instead of one dimmer (TLC555 and knob).
- No DIM or DATA wire between tiles: the parks talk over Wi-Fi. A side has three circuits: ground, DETECT/HERE, 20 V.
- Square 4 inch tile and one board per tile (Logan, 2026-12-31) instead of a round 150 mm board; 16 LEDs in an even 4 x 4 grid.
- **Until rev T (on top since rev U):** the Wi-Fi module lies on the underside (Logan, 2027-01-01), the only part there, so that the grid has no gap. It is 3.5 mm tall, 9.5 mm above the table. 3D Print Slop checked it against their model: no printed part changes.
- No sockets, link boards or wires: spring pins and gold cards at the board's edge, dead on a park until a neighbor is there.
- On the power board: no fuse and no switch. The charger is the limit, and pulling its plug is the off switch. 17 parts, all large enough to solder by hand.
- RGB LEDs without a separate white (Logan, 2026-12-31, for cost). White is mixed from the three colors and has no fixed color temperature.

## Numbers, all calculated or simulated, none measured
- LED milliamps in this file are what the LEDs draw. WLED 16.0.1 (ESP8266) subtracts 80 mA for the module from its "maximum current" setting (`MA_FOR_ESP` in bus_manager.cpp), so set 80 mA more than the LED figure: 160 for 80 mA. A setting of 80 or less leaves the LEDs almost dark. Other versions differ: 0.14.4 subtracts 100 and turns the limit off below 150.
- Parks per power board, rev I: about 19 at WLED 160 mA (LEDs 80 mA), about 15 at 240 mA, set by the 1.5 A spring pin. Simulated (`rgbpower/sim/start.py`): plugged in, 10 parks peak at 0.69 A and 19 at 1.29 A, because the side switches start the parks one after another. So a 30 W charger that offers 20 V (1.5 A) is enough for about 10.
- Ten dark parks pushed onto the live power board at once: a 12 A spark for microseconds at that contact, from the first park's own capacitor, and no time in the charger's limit. Another reason to join with the plug out.
- Tile: about 1.0 W from 20 V on average at 80 mA of LEDs, 1.2 W with the radio at its peak. No fuse since rev M. WLED's maximum current stays at 240 mA (160 mA of LEDs) or less because of heat.
- **What is given up.** A hard short is ended by the charger alone. A partial short between tiles can take up to the charger's full 45 W for good (rev G's fuse: 20 W for good; rev F's chip: 18 W). Nothing electronic sees it. Since rev M this also holds for a fault inside a park. Never two power boards on one group.
- A poor contact in series is not seen either: 1.6 W for 1 ohm at 19 to 24 parks. Measure every joint once with all parks lit (check JOINT in `bringup/plan.md`; a single lost contact needs its tape test).
- Side switch (HL3407A), generic transistor models: on 20 to 65 ms after contact, at most 4 W for a few ms with one dark park, 15 W with ten dark parks wired straight to one side. That last case also pulls about 2 A for a moment, so join parks a few at a time, or with the switch off.
- A tile yanked sideways onto a live ground pin: up to about 160 A and 11 mJ in 0.1 ms from the capacitors, then what the charger gives until it cuts off (figures for the rev K transistor, `sim/slide_short.py`; the same with 5 A and the 10 uF of power board rev G: 163 A, 11 mJ in 3 ms). Rev K's part was rated for 200 A pulses and 80 mJ. HL3407A is not: 38 to 45 A and up to 29 mJ against a 15 A pulse rating, so it may fail shorted.
- First park (the one on the power board), park rev L, LEDs at 80 mA, hollow park on a PETG base, cover on, worst of three pairs of sides, from the finished copper (`sim/first_park.py`, 2027-01-01; replaces the table made for rev F). Calculated, the rise could be a third off either way. "U6" is the spot of the old cut-off chip, where RT1 sits now (1.5 mm away):
  | Parks in the set (passing on) | Sides | Room | U6 | Hottest spot | Collar | Rim |
  |---|---|---|---|---|---|---|
  | 10 (0.5 A) | four closed | 25 C | 45 C | 55 C | 41 C | 45 C |
  | 19 (1.0 A) | four closed | 25 / 30 C | 49 / 53 C | 58 / 62 C | 44 / 48 C | 48 / 53 C |
  | 19, every radio at its peak (1.25 A) | four closed | 25 C | 51 C | 61 C | 45 C | 51 C |
  | 19 (1.0 A) | one open | 25 C | 46 C | 55 C | 41 C | 46 C |

  So with 19 parks that park dims itself, in a 25 C room a little and in a 30 C room more. Heat in that park: 1.1 to 1.3 W.
- Heat, bare board in still air at full brightness, passing 1 A on: average 11 C above room, LEDs 11 to 17 C, 23 C at the converter and 19 C at the 3.3 V supply.
- The 20 V ring around the board is open at the antenna corner since rev G, so side 1 to side 4 goes the long way round: 26 milliohm, 0.09 W at 1.8 A. The other pairs are 9 to 18 milliohm.
- Heat in the print (`sim/closed_tile.py`, hand model with guessed plastics, roughly a third of the rise either way, 25 C room, all heat counted). The hottest PLA is the underside of rock 5 mm above the board.
  | Tile | LED cap | Board | U6 | PLA |
  |---|---|---|---|---|
  | alone | 240 mA | 48 C | 50 C | 43 C |
  | four neighbors, next to the power board | 240 mA | 66 C | 71 C | 59 C |
  | the same | 120 mA | 50 C | 53 C | 46 C |
  | the same | 80 mA | 45 C | 47 C | 42 C |

  So start every park at 80 mA until a real tile has been measured. The firmware dims from 45 C and turns the LEDs off at 50 C.
- Hollow park (5 mm PLA shell, at least 20 mm of air, PETG base; asked for by 3D Print Slop, not chosen by Logan yet), four neighbors, same model:
  | LED cap | PLA, 25 / 30 C room | U6, 25 / 30 C room |
  |---|---|---|
  | 80 mA | 34 / 39 C | 45 / 50 C |
  | 160 mA | 38 / 43 C | 56 / 60 C |
  | 240 mA | 43 / 48 C | 67 / 71 C |

  The park's bottom rim is the warmest PLA (`sim/rim.py`, section through the wall at a contact tab, 5.4 mm of PETG between; range = side open to the room / closed by a neighbor's park):
  | LED cap | Rim, 25 C room | Rim, 30 C room |
  |---|---|---|
  | 80 mA | 39 to 42 C | 44 to 47 C |
  | 100 mA | 41 to 44 C | 46 to 49 C |
  | 120 mA | 43 to 46 C | 47 to 51 C |

- With the printed cover underneath (sides closed, 0.4 mm between parks; `sim/cover.py`, no air counted through the sides or bottom). Hollow park on a PETG base. "Collar" is the PLA that carries the park, U6 the spot of RT1:
  | Tile | LED cap | Collar, 25 / 30 C room | U6, 25 / 30 C room |
  |---|---|---|---|
  | alone | 80 mA | 31 / 36 C | 37 / 42 C |
  | alone | 100 mA | 31 / 36 C | 39 / 43 C |
  | one side open | 80 mA | 38 / 43 C | 43 / 47 C |
  | one side open | 100 mA | 40 / 44 C | 45 / 50 C |
  | four neighbors | 80 mA | 40 / 45 C | 45 / 50 C |
  | four neighbors | 100 mA | 42 / 46 C | 48 / 52 C |

  One number for all of them: 80 mA (the 240 mA rows above are for comparison only, too hot). With the limit at 50 C a park with four neighbors in a 30 C room dims itself.
- Raise the limit toward 60 C ONLY with a hollow PLA park (5 mm shell, 20 mm or more above the board) AND a PETG base. With solid rock 60 C would let PLA reach about 51 to 53 C. Logan has confirmed neither yet.

## Before an order
Read `order-hold.md` (printed on top of `fab/ORDER-NOTES.md`) and do the checks headed "Before any order" in `bringup/plan.md`. Nothing has been uploaded; JLCPCB's own check and the turn of every part in its preview are still to do. If JLCPCB asks for Standard assembly, the board also needs rails.

## Wi-Fi module
- **Until rev T (rev U: on top, fitted by the factory):** on the underside and left out of the factory's parts list: JLCPCB charges about $70 more per order of five to place parts on both sides, so Logan solders it by hand (2026-12-31): 22 pads, 2 mm apart. Solder it after the factory has placed the top side. For factory placement, delete the field `ByHand` at U4 in `top.py` and make `fab/` again; the top-only rule then needs Logan's word, because the gate fails on a bottom part.
- Until rev U: first firmware through four holes (J7) or the Tag-Connect pads on the underside (J8, TC2030-NL, no part to buy per board). J8, since rev S: 1 5 V, 2 GPIO0 (BUTTON) through 1k, 3 module TX, 4 module RX, 5 GND, 6 reset through 1k. This matches Tag-Connect's USB serial cable with 5 V power and 3.3 V signals, [TC2030-NL-FTDI-TTL-232R-3V3](https://www.tag-connect.com/?p=112535). A plain TC2030 cable on any such adapter with DTR on pin 2 and RTS on pin 6 should load firmware without the button (the usual esptool wiring; not tried).
- LED data is on GPIO3. WLED's usual GPIO2 also drives the module's own blue light, which would shine inside the tile.
- C19949064 (DOIT) is in the parts list. C82891 (Ai-Thinker) has the same pads and costs about 0.74 dollars more. DOIT's data sheet lists no radio certification.

## LEDs
- Since rev V TZ-5050S2RGB, C26167850, about 5 cents, the only one of ten looked at that JLCPCB also fits in Economic assembly. At a set current it gives less white light than an LED with its own white.
- Until rev U XL-5050RGBC-2812B-S, C22461793, about 3 cents, "Standard Only".
- SKC6812RGBW-BW (C5181320, about 16 cents, real white) fits the same pads turned by half a turn: a parts list, placement and WLED setting change, no new layout (its PCBA type was not read).
- U5's place is kept (empty at 4 V): a transistor level shifter leaves too little timing margin.
- First firmware needs a USB serial adapter with 3.3 V signals, once per board.

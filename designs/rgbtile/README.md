# Linked Wi-Fi light boards: rgbtile, rgbpower, rgbedge

One board per printed 4 inch (101.6 mm) square park tile: 15 RGB LEDs, its own WLED module with its own name and Home Assistant light, and the contacts for
all four sides. One USB-C board feeds the group with 20 V (Logan, 2026-12-31, for about 24 parks; it was 15 V and 9 to 11). Asked for 2026-12-31. **Work in progress: not reviewed by a person, not ordered, not built.**

| Folder | What | State |
|---|---|---|
| `rgbtile` rev E | one per park, 97.6 mm across | circuit check, readable pages, KiCad's schematic check and board rule check: 0 errors, 0 open |
| `rgbpower` rev D | one per group, 50 x 47.8 mm | the same |
| `rgbedge` | what both share: contact footprints, `side_circuit.py`, `side.py` (copper), `sidecell.py` (drawing), `mech/square.py` (3D files) | its own contact board is no longer used |
| `rgblink` | link board | not used any more |

Build one: `bash build.sh`, then `bash ../rgbtile/layout/make_board.sh <name>`, then `bash layout/heat.sh`.

## Contacts
- Seen from outside: spring pins right of the middle, GND 6, HERE 11, 20 V 16 mm; blocks left of it, GND 6, DETECT 11, 20 V 16 mm. Pin axis 15.40 mm above the table.
- A side switches on only for the neighbor's 27k resistor. A ground pin or a live 20 V pin on DETECT leaves it off (`sim/detect_window.py`).
- Known gap, found in review: tiles pushed together one contact over (3 to 7 mm) CAN switch a live side on, because DETECT then sits on the dark tile's 20 V pin, whose empty capacitors look much like the 27k. The dark tile stays dark. If the live contact also touches the neighbor's ground block it drops to about 0 V and at most 3 mA flows, since that ground returns only through 27k (`sim/shift_block.py`). A real short needs a second fault too, and then the power board's limit cuts off the group.
  What closes it is the print: 2.5 mm bumps and pockets on every side (3D Print Slop, in their model) keep the faces apart when out of place. That needs the printed cover under the tile: without it a bump can drop into the open slot about 20 mm out of line. So the cover is required on every powered tile. Circuit options, not used: a second transistor per side (about $0.20 to $0.40 a park and a new layout; better, but not proven off in the worst corner), HERE and GND swapped (worse, can feed a dark tile backwards), other spacing (moves the gap to another offset).
- When the neighbor leaves, the side stops carrying current within 20 ms, before the pins can reach a wrong block (`sim/seam_lean.py`, `sim/slide_cases.py`, `sim/slide_short.py`).

## Changed from the written request
- 20 V instead of 12 V: USB-C chargers of 45 W or more normally offer 20 V, 12 V is optional.
- A Wi-Fi module (ESP-12F, ESP8266) in every tile instead of one dimmer (TLC555 and knob).
- No DIM or DATA wire between tiles: the parks talk over Wi-Fi. A side has three circuits: ground, DETECT/HERE, 20 V.
- Square 4 inch tile and one board per tile (Logan, 2026-12-31) instead of a round 150 mm board; 15 LEDs. The fourth place in row 1 is taken by the Wi-Fi antenna.
- No sockets, link boards or wires: spring pins and brass blocks at the board's edge, dead until a neighbor is there.
- TPS16630 switch (1.8 A cut-off, slow start, 17.2 to 22.6 V window) instead of P-FET, 3 A fuse and 3 A slide switch.
- RGB LEDs without a separate white (Logan, 2026-12-31, for cost). White is mixed from the three colors and has no fixed color temperature.

## Numbers, all calculated or simulated, none measured
- LED milliamps in this file are what the LEDs draw. WLED 16.0.1 (ESP8266) subtracts 80 mA for the module from its "maximum current" setting (`MA_FOR_ESP` in bus_manager.cpp), so set 80 mA more than the LED figure: 160 for 80 mA. A setting of 80 or less leaves the LEDs almost dark. Other versions differ: 0.14.4 subtracts 100 and turns the limit off below 150.
- Parks per power board at 80 mA of LEDs: about 24. They draw 1.3 A on average and 1.6 A if every radio peaks at once, against a limit of 1.66 A at its lowest. Counting current only: about 13 at 240 mA, 18 at 160 mA. A line of 24 still has 17.3 V at its far end. 24 parks joined before power-on start within 0.6 s; 20 dark ones joined to 4 live ones start one after the other within 0.5 s (simulated, 0.05 ohm a joint).
- Tile: about 1.8 W from 20 V with WLED set to 240 mA. The LED supply latches off at about 0.35 A.
- Group limit 1.8 A nominal (1.66 to 1.94), because one 2 A spring pin can end up carrying it all. A short in one park cuts off the whole group. Never two power boards on one group.
- Side switch (AONR21357-ES), generic transistor models: on 20 to 65 ms after contact, at most 2.5 W for a few ms with one dark park, 13 W with ten dark parks wired straight to one side. That last case also pulls about 2 A for a moment and can trip the power board, so join parks a few at a time, or with the switch off.
- A tile yanked sideways onto a live ground pin: up to about 160 A and 11 mJ in 0.1 ms from the capacitors, then 1.95 A until the limit trips (`sim/slide_short.py`). The part is rated for 200 A pulses and 80 mJ.
- A slow fault below the limit can draw about 36 W without tripping anything. At 15 V and 0.9 A it was 14 W. Near PLA this is the main risk of the larger group.
- First park, which passes everybody's current (1.25 A), LEDs at 80 mA, hollow park on a PETG base, cover on, from the finished copper:
  | Sides | Room | U6 | Collar | Rim |
  |---|---|---|---|---|
  | four closed | 25 C | 47 C | 42 C | 46 C |
  | four closed | 30 C | 52 C, so its LEDs switch off | 47 C | 51 C |
  | one open | 30 C | 49 C | 45 C | 48 C |

  So leave one of its sides open in a warm room, or set that park dimmer.
- Heat, bare board in still air at full brightness, passing 1 A on: average 10 C above room, LEDs 12 to 16 C, 21 C at the converter. 
- Heat in the print (`sim/closed_tile.py`, hand model with guessed plastics, roughly a third of the rise either way, 25 C room, all heat counted). The hottest PLA is the underside of rock 5 mm above the board.
  | Tile | LED cap | Board | U6 | PLA |
  |---|---|---|---|---|
  | alone | 240 mA | 48 C | 50 C | 43 C |
  | four neighbors, next to the power board | 240 mA | 66 C | 71 C | 59 C |
  | the same | 120 mA | 50 C | 53 C | 46 C |
  | the same | 80 mA | 45 C | 47 C | 42 C |

  So start every park at 80 mA until a real tile has been measured. U6 turns the LEDs off when its spot passes 50 C and lets them back on at 45 C (it was 55 C, which leaves PLA at about 47 to 49 C).
  A park printed in PETG could run at about 190 mA with U6 set to 65 C (TRIPSET1 and TRIPSET0 to 3V3).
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

- With the printed cover underneath (sides closed, 0.4 mm between parks; `sim/cover.py`, no air counted through the sides or bottom). Hollow park on a PETG base. "Collar" is the PLA that carries the park, U6 the cut-off chip:
  | Tile | LED cap | Collar, 25 / 30 C room | U6, 25 / 30 C room |
  |---|---|---|---|
  | alone | 80 mA | 31 / 36 C | 37 / 42 C |
  | alone | 100 mA | 31 / 36 C | 39 / 43 C |
  | one side open | 80 mA | 38 / 43 C | 43 / 47 C |
  | one side open | 100 mA | 40 / 44 C | 45 / 50 C |
  | four neighbors | 80 mA | 40 / 45 C | 45 / 50 C |
  | four neighbors | 100 mA | 42 / 46 C | 48 / 52 C |

  One number for all of them: 80 mA. As drawn (cut-off 50 C) a park with four neighbors in a 30 C room sits right at the cut-off and may switch its LEDs off and on. Fitting R13 (60 C) stops that; the collar would then reach about 52 C before the cut-off acts, which only a fault should cause.
- Cut-off choice, one part: R13. As drawn it is not fitted, and U6 cuts at 50 C (back at 45 C), for any park; cap 80 mA. Fit R13 (10k) for 60 C (back at 55 C) ONLY with a hollow PLA park (5 mm shell, 20 mm or more above the board) AND a PETG base; the cap stays 80 mA. With solid rock 60 C would let PLA reach about 51 to 53 C. Logan has confirmed neither yet.

## Before an order
- Spring pin C54930008 (YZ137915075F-01): 2 A, 50 milliohm, rated 12 V and used at 20 V on a pin that is dead until joined. It comes loose in bags, so JLCPCB has to agree to place it. Bench-test one pin on one block before ordering boards (first check in `bringup/plan.md`).
- The pin had 300 in stock on 2026-12-31; one park uses 12, the power board 3, so 24 parks need 291 plus spares. C54799719 is a second 2 A pin but 0.5 mm shorter: it needs its pad moved.
- Tip 1.35 mm past the tile's face when free, 1.7 mm of travel. Made for 0 to 0.4 mm between faces.
- `fab/` holds the factory files and `fab/ORDER-NOTES.md` the options to set. Nothing has been uploaded; JLCPCB's own check and the turn of every part in its preview are still to do.
- `bringup/plan.md`: the first power-up, step by step. Same for the power board.
- Pins and blocks hang over the edge. If JLCPCB asks for Standard assembly, the board also needs rails.
- One screw, at the antenna corner, has to be plastic. The others may be metal (M3 x 16): ground copper starts 3.5 mm from the hole's center and 20 V copper 5.2 mm, both under the solder mask, so use heads or washers up to 6.5 mm across.
- The cover's posts press on the underside, 8.4 mm across, at all four holes. No part, via, track or bare copper is there (nearest via 7.5 mm from the center). Three holes have masked ground copper from 3.5 mm out; the antenna corner has none within 12 mm.

## Wi-Fi module
- LED data is on GPIO3. WLED's usual GPIO2 also drives the module's own blue light, which would shine inside the tile.
- C19949064 (DOIT) is in the parts list. C82891 (Ai-Thinker) has the same pads and costs about 0.74 dollars more. DOIT's data sheet lists no radio certification.

## LEDs
- XL-5050RGBC-2812B-S, C22461793, about 3 cents. At a set current it gives less white light than an LED with its own white.
- SKC6812RGBW-BW (C5181320, about 16 cents, real white) fits the same pads turned by half a turn: a parts list, placement and WLED setting change, no new layout.
- Kept on purpose: U5 (a transistor level shifter leaves too little timing margin) and U3 (the free-loading AMS1117 has little voltage margin).
- First firmware needs a USB serial adapter with 3.3 V signals, once per board.

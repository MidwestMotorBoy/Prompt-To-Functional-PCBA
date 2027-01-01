# Linked Wi-Fi light boards: rgbtile, rgbpower, rgbedge

One board per printed 4 inch (101.6 mm) square park tile: 16 RGB LEDs in an even 4 x 4 grid (16.5 mm apart), its own WLED module with its own name and Home Assistant light, and the contacts for
all four sides. One USB-C board feeds the group with 20 V (Logan, 2026-12-31, for about 24 parks; rev H with the 5 cent pin carries about 19). Asked for 2026-12-31. **Work in progress: not reviewed by a person, not ordered, not built.**

| Folder | What | State |
|---|---|---|
| `rgbtile` rev H | one per park, 97.6 mm across | circuit check, readable pages, KiCad's schematic check and board rule check: 0 errors, 0 open |
| `rgbpower` rev G | one per group, 50 x 47.8 mm | the same |
| `rgbedge` | what both share: contact footprints, `side_circuit.py`, `side.py` (copper), `sidecell.py` (drawing), `mech/square.py` (3D files) | its own contact board is no longer used |
| `rgblink` | link board | not used any more |

Build one: `bash build.sh`, then `bash ../rgbtile/layout/make_board.sh <name>`, then `bash layout/heat.sh`.

## Contacts
- Seen from outside: spring pins right of the middle, GND 6, HERE 11, 20 V 16 mm; blocks left of it, GND 6, DETECT 11, 20 V 16 mm. Pin axis 15.40 mm above the table.
- A side is made for the neighbor's 27k resistor. A ground pin or a live 20 V pin on DETECT leaves it off (`sim/detect_window.py`), but anything from about 12k to 150k to ground can wake it: damp or a fingertip may do. Keep the contacts dry and clean, indoors, away from metal dust.
- Known gap, found in review: tiles pushed together one contact over (3 to 7 mm) CAN switch a live side on, because DETECT then sits on the dark tile's 20 V pin, whose empty capacitors look much like the 27k. The dark tile stays dark. If the live contact also touches the neighbor's ground block it drops to about 0 V and at most 3 mA flows, since that ground returns only through 27k (`sim/shift_block.py`). A real short needs a second fault too, and then the charger or the power board's fuse cuts off the group.
  What closes it is the print: 2.5 mm bumps and pockets on every side (3D Print Slop, in their model) keep the faces apart when out of place. That needs the printed cover under the tile: without it a bump can drop into the open slot about 20 mm out of line. So the cover is required on every powered tile. Circuit options, not used: a second transistor per side (about $0.20 to $0.40 a park and a new layout; better, but not proven off in the worst corner), HERE and GND swapped (worse, can feed a dark tile backwards), other spacing (moves the gap to another offset).
- When the neighbor leaves, the side stops carrying current within 20 ms, before the pins can reach a wrong block if the tile moves slower than about 0.3 m/s (`sim/seam_lean.py`, `sim/slide_cases.py`). From a position 5 mm out of line, where a side can wake, only 1.4 mm is left and an ordinary push (0.12 to 0.2 m/s) is faster than the switch-off. The short that follows stays inside the transistor's ratings (`sim/slide_short.py`).
- The one case found that can break a part: a tile yanked about 10 mm sideways, faster than 0.3 to 0.5 m/s, with the faces still pressed together and no other ground between the two. The neighbor's supply is then reversed for a moment (44 to 52 A, about 0.1 J) and its U1 may fail (`sim/ungrounded_neighbor.py`). The bumps and the cover prevent it.
- Pours of another net stay 0.5 mm away from the brass, which is wider than its pad and has only solder mask under it.

## Changed from the written request
- 20 V instead of 12 V: USB-C chargers of 45 W or more normally offer 20 V, 12 V is optional.
- A Wi-Fi module (ESP-12F, ESP8266) in every tile instead of one dimmer (TLC555 and knob).
- No DIM or DATA wire between tiles: the parks talk over Wi-Fi. A side has three circuits: ground, DETECT/HERE, 20 V.
- Square 4 inch tile and one board per tile (Logan, 2026-12-31) instead of a round 150 mm board; 16 LEDs in an even 4 x 4 grid.
- The Wi-Fi module lies on the underside (Logan, 2027-01-01), the only part there, so that the grid has no gap. It is 3.5 mm tall, 9.5 mm above the table. 3D Print Slop checked it against their model: no printed part changes.
- No sockets, link boards or wires: spring pins and brass blocks at the board's edge, dead until a neighbor is there.
- On the power board: a 1.1 A resettable fuse and the charger's own limit instead of a 3 A fuse, and a slide switch that only signals the side transistor. 33 parts, all large enough to solder by hand.
- RGB LEDs without a separate white (Logan, 2026-12-31, for cost). White is mixed from the three colors and has no fixed color temperature.

## Numbers, all calculated or simulated, none measured
- LED milliamps in this file are what the LEDs draw. WLED 16.0.1 (ESP8266) subtracts 80 mA for the module from its "maximum current" setting (`MA_FOR_ESP` in bus_manager.cpp), so set 80 mA more than the LED figure: 160 for 80 mA. A setting of 80 or less leaves the LEDs almost dark. Other versions differ: 0.14.4 subtracts 100 and turns the limit off below 150.
- Parks per power board, rev G. Its resettable fuse F1 (1812, same pads for every size) sets the number. Fit the smallest that fits your group:
  | F1 | WLED 160 mA (LEDs 80 mA) | WLED 240 mA (LEDs 160 mA) |
  |---|---|---|
  | 0.75 A, C70117 | up to 6 parks | up to 4 |
  | 1.1 A, C2830271 (in the parts list) | up to 10 | up to 8 |
  | 1.5 A, C883154 | up to 14 | up to 11 |
  | 2 A, C960026 | up to 19 | up to 15 |

  Margins are for a 50 C case, where such a fuse holds about three quarters of its rating (general PTC behavior; this maker's sheet not read). The 1.5 A pin rating still sets the 19. Simulated (`rgbpower/sim/start.py`): 10 parks peak at 0.69 A and 19 at 1.35 A, cold or joined to lit ones, so a 45 W charger (2.25 A) never reaches its limit.
- Rev F had a cut-off chip (TPS16630, 0.9 or 1.5 A); figures below that name a limit or 24 parks are from rev E to G of the park board and are kept for comparison.
- 24 parks at 80 mA draw 1.3 A on average and 1.6 A if every radio peaks at once, against a limit of 1.66 A at its lowest. A line of 24 still has 17.3 V at its far end. 24 parks joined before power-on start within 0.6 s; 20 dark ones joined to 4 live ones start one after the other within 0.5 s (simulated, 0.05 ohm a joint).
- Tile: about 1.0 W from 20 V on average at 80 mA of LEDs, 1.2 W with the radio at its peak. Its own fuse F1 holds 0.16 A (0.12 A at 60 C) and trips at 0.37 A, so a fault inside one park ends at about 3 to 7 W, where the earlier 0.5 A fuse let through 7 to 14 W. WLED's maximum current must stay at 240 mA (160 mA of LEDs) or less, or F1 can trip in a warm tile. The LED supply latches off at about 0.35 A. It is left there: a lower value could trip on the short peaks when all 16 LEDs are on at once.
- **What rev G gave up (Logan, 2026-12-31: "USBs should proivde their own current limiting").** A hard short is cut off by the charger (2.25 A for 45 W) or by F1, in seconds instead of milliseconds. A partial short between tiles is the real loss: F1 (1.1 A) lets about 20 W through for good and up to about 40 W until it trips, where the chip stopped at 18 W. Also gone: the 17.2 to 22.6 V window (a charger without 20 V just leaves the parks dark, they start at 12.8 V) and staying off after a fault. Use a 45 W charger, not 100 W. Each park's own 0.16 A fuse is unchanged. Never two power boards on one group.
- Side switch (AONR21357-ES), generic transistor models: on 20 to 65 ms after contact, at most 2.5 W for a few ms with one dark park, 13 W with ten dark parks wired straight to one side. That last case also pulls about 2 A for a moment, so join parks a few at a time, or with the switch off.
- A tile yanked sideways onto a live ground pin: up to about 160 A and 11 mJ in 0.1 ms from the capacitors, then what the charger gives until it cuts off (`sim/slide_short.py`; the same with 5 A and the 10 uF of power board rev G: 163 A, 11 mJ in 3 ms). The park's part is rated for 200 A pulses and 80 mJ.
- Slow faults, the main risk of a large group near PLA. What is left below the limit is 20 V times the limit minus what the parks draw: with 3 parks about 15 W at 0.9 A (33 W at 1.8 A), with 10 parks 8 W, with 24 parks at 1.8 A 12 W. Inside a park F1 acts at 3 to 7 W. What nothing in the electronics can see:
  - a poor contact in series: up to 7 to 8 W at 0.9 A and 14 W at 1.8 A in theory, 1.6 W for 1 ohm with 24 parks. So measure every joint once with all parks lit (check JOINT in `bringup/plan.md`): under about 150 mV is healthy, over 300 mV is a bad joint;
  - a conducting film spread evenly over 20 V, HERE and ground, such as salt water or packed metal dust: the side stays on with 13 to 25 W.
  For a next layout: a one-shot 86 C thermal fuse (C3032543, $0.13) in the HERE line of every side catches both, $0.51 a park and $0.13 on the power board, soldered by hand. Both boards of a joint need one, because HERE only switches off the neighbor's transistor and its body diode still conducts. U6 cannot do this job: it is 22 mm from the nearest contact, and a park that cuts its own power is fed again by its neighbors.
- First park, which passes everybody's current (1.25 A), LEDs at 80 mA, hollow park on a PETG base, cover on, from the finished copper:
  | Sides | Room | U6 | Collar | Rim |
  |---|---|---|---|---|
  | four closed | 25 C | 48 C | 44 C | 48 C |
  | four closed | 30 C | 52 C, so its LEDs switch off | 48 C | 53 C |
  | one open | 30 C | 50 C | 46 C | 50 C |

  So leave one of its sides open in a warm room, or set that park dimmer.
- Heat, bare board in still air at full brightness, passing 1 A on: average 12 C above room, LEDs 13 to 17 C, 23 C at the converter and the 3.3 V supply.
- The 20 V ring around the board is open at the antenna corner since rev G, so side 1 to side 4 goes the long way round: 26 milliohm, 0.09 W at 1.8 A. The other pairs are 9 to 18 milliohm.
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

  One number for all of them: 80 mA (the 240 mA rows above are for comparison only, F1 no longer allows them). As drawn (cut-off 50 C) a park with four neighbors in a 30 C room sits right at the cut-off and may switch its LEDs off and on. Fitting R13 (60 C) stops that; the collar would then reach about 52 C before the cut-off acts, which only a fault should cause.
- Cut-off choice, one part: R13. As drawn it is not fitted, and U6 cuts at 50 C (back at 45 C), for any park; cap 80 mA. Fit R13 (10k) for 60 C (back at 55 C) ONLY with a hollow PLA park (5 mm shell, 20 mm or more above the board) AND a PETG base; the cap stays 80 mA. With solid rock 60 C would let PLA reach about 51 to 53 C. Logan has confirmed neither yet.

## Before an order
- Spring pin C2826552 (BWCD-L6.5W2.0H2.0, BAT WIRELESS), since rev H, for cost: $0.05 each at 150, against $0.34 for C54930008. 1.5 A, under 30 milliohm, 30 V on the drawing (36 V in the table), 5,804 in stock on 2026-12-31. Soldered by hand, 12 per park and 3 on the power board: the pin lies flat on its pad and its 2.00 x 0.50 mm foot drops into a plated slot, which sets its position and takes the spring force. Hold all three of a side in a small jig.
- Its data sheet does not give the full travel. The joint needs 1.15 mm of the 2.0 mm plunger with the faces touching. A pin of the same size from another maker (YTC1P-4520-01) works at 1.4 mm. Measure one before ordering boards, then do PIN, MAKEBREAK and KNOCK in `bringup/plan.md`. The drawing gives no rating for switching under load. Simulated, 1.2 to 1.4 A is broken and the gap sees about 9 V; joining is harder on the pin than pulling.
- Tip 1.35 mm past the tile's face when free and axis 15.40 mm above the table, both as before. Made for 0 to 0.4 mm between faces; 0.3 mm or less is better. The barrel is 1.50 mm across (it was 1.53) and ends 1.35 mm outside the board edge (it was 0.85), still 0.65 mm inside the tile's face. The slot of 1.7 to 1.8 mm in the print stays right.
- To go back to factory-placed pins: footprint `SidePin_YZ137915075F`, C54930008, no `ByHand` field.
- `fab/` holds the factory files and `fab/ORDER-NOTES.md` the options to set. Nothing has been uploaded; JLCPCB's own check and the turn of every part in its preview are still to do.
- `bringup/plan.md`: the first power-up, step by step. Same for the power board.
- Blocks hang 1.8 mm over the edge. If JLCPCB asks for Standard assembly, the board also needs rails.
- One screw, at the antenna corner, has to be plastic. The others may be metal (M3 x 16): ground copper starts 3.5 mm from the hole's center and 20 V copper 5.2 mm, both under the solder mask, so use heads or washers up to 6.5 mm across.
- The cover's posts press on the underside, 8.4 mm across, at all four holes. No part, via, track or bare copper is there (nearest via 7.5 mm from the center). Three holes have masked ground copper from 3.5 mm out; the antenna corner has none within 12 mm. There the module ends 47 mm from the board's middle, 1.1 mm from the post: keep the post at 8.4 mm.

## Wi-Fi module
- On the underside and left out of the factory's parts list: JLCPCB charges about $70 more per order of five to place parts on both sides, so Logan solders it by hand (2026-12-31): 22 pads, 2 mm apart. Solder it after the factory has placed the top side. For factory placement, delete the field `ByHand` at U4 in `top.py` and make `fab/` again; the top-only rule then needs Logan's word, because the gate fails on a bottom part.
- First firmware through four holes (J7) or the Tag-Connect pads on the underside (J8, TC2030-NL, no part to buy per board). J8: 1 3.3 V, 2 GPIO0 (BUTTON), 3 module TX, 4 module RX, 5 GND, 6 reset. This matches Tag-Connect's USB serial cables, but only one with **3.3 V on pin 1**, such as [TC2030-NL-CIC-FT232H-3V3](https://www.tag-connect.com/?p=302605). Their common TTL-232R-3V3 cable has 5 V there and would destroy the module. A plain TC2030 cable on any 3.3 V adapter with DTR on pin 2 and RTS on pin 6 should load firmware without the button (the usual esptool wiring; not tried).
- LED data is on GPIO3. WLED's usual GPIO2 also drives the module's own blue light, which would shine inside the tile.
- C19949064 (DOIT) is in the parts list. C82891 (Ai-Thinker) has the same pads and costs about 0.74 dollars more. DOIT's data sheet lists no radio certification.

## LEDs
- XL-5050RGBC-2812B-S, C22461793, about 3 cents. At a set current it gives less white light than an LED with its own white.
- SKC6812RGBW-BW (C5181320, about 16 cents, real white) fits the same pads turned by half a turn: a parts list, placement and WLED setting change, no new layout.
- Kept on purpose: U5 (a transistor level shifter leaves too little timing margin) and U3 (the free-loading AMS1117 has little voltage margin).
- First firmware needs a USB serial adapter with 3.3 V signals, once per board.

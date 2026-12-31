# Linked Wi-Fi light boards: rgbtile, rgbpower, rgbedge

One board per printed 4 inch (101.6 mm) square park tile: 15 RGB LEDs, its own WLED module with its own name and Home Assistant light, and the contacts for
all four sides. One USB-C board feeds the group with 15 V. Asked for 2026-12-31. **Work in progress: not reviewed by a person, not ordered, not built.**

| Folder | What | State |
|---|---|---|
| `rgbtile` rev D | one per park, 97.6 mm across | circuit check, readable pages, KiCad's schematic check and board rule check: 0 errors, 0 open |
| `rgbpower` rev C | one per group, 50 x 47.8 mm | the same |
| `rgbedge` | what both share: contact footprints, `side_circuit.py`, `side.py` (copper), `sidecell.py` (drawing), `mech/square.py` (3D files) | its own contact board is no longer used |
| `rgblink` | link board | not used any more |

Build one: `bash build.sh`, then `bash ../rgbtile/layout/make_board.sh <name>`, then `bash layout/heat.sh`.

## Contacts
- Seen from outside: spring pins right of the middle, GND 6, HERE 11, 15 V 16 mm; blocks left of it, GND 6, DETECT 11, 15 V 16 mm. Contact row 15.35 mm above the table.
- A side switches on only for the neighbor's 27k resistor. A ground pin, a dead 15 V pin or a live 15 V pin on DETECT leaves it off (`sim/detect_window.py`), so tiles that sit one contact over stay dead.
- When the neighbor leaves, the current falls below 1 A within 20 ms, before the pins can reach a wrong block (`sim/seam_lean.py`, `sim/slide_cases.py`, `sim/slide_short.py`).

## Changed from the written request
- 15 V instead of 12 V: USB-C chargers over 27 W normally offer 15 V, 12 V is optional.
- A Wi-Fi module (ESP-12F, ESP8266) in every tile instead of one dimmer (TLC555 and knob).
- No DIM or DATA wire between tiles: the parks talk over Wi-Fi. A side has three circuits: ground, DETECT/HERE, 15 V.
- Square 4 inch tile and one board per tile (Logan, 2026-12-31) instead of a round 150 mm board; 15 LEDs. The fourth place in row 1 is taken by the Wi-Fi antenna.
- No sockets, link boards or wires: spring pins and brass blocks at the board's edge, dead until a neighbor is there.
- TPS16630 switch (0.9 A cut-off, slow start, 13.2 to 17.2 V window) instead of P-FET, 3 A fuse and 3 A slide switch.
- RGB LEDs without a separate white (Logan, 2026-12-31, for cost). White is mixed from the three colors and has no fixed color temperature.

## Numbers, all calculated or simulated, none measured
- Tile: about 1.8 W from 15 V with WLED set to 240 mA. The LED supply latches off at about 0.35 A.
- Group limit 0.9 A nominal, because one 1 A spring pin can end up carrying it all: seven parks at 240 mA each by current; heat asks for less, see below. Never two power boards on one group.
- Side switch, generic transistor models: on 17 to 48 ms after contact, at most 3.1 W for a few ms in one AO3401A with one dark park, 14 W with ten dark parks joined at once.
  The AO3401A data sheet allows about 12 W for 10 ms, so join parks to a live group a few at a time, or with the switch off.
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

  PLA then allows about 190 mA in a 30 C room, but the 50 C cut-off trips at about 80 mA there. If the park is hollow, set U6 to 60 C (TRIPSET1 to 3V3; PLA is 40 to 43 C at the trip) and start at 120 mA. Not changed yet: with solid rock, 60 C would let PLA reach about 51 to 53 C.

## Before an order
- The spring pin (C5203983) is rated 12 V and is used at 15 V, on a pin that is dead until joined. It comes loose in bags, so JLCPCB has to agree to place it.
- Read the MMBT3906 maker's data sheet (C7420354); its limits here come from the parts catalog.
- Pins and blocks hang over the edge. If JLCPCB asks for Standard assembly, the board also needs rails.
- One screw, at the antenna corner, has to be plastic.

## Wi-Fi module
- LED data is on GPIO3. WLED's usual GPIO2 also drives the module's own blue light, which would shine inside the tile.
- C19949064 (DOIT) is in the parts list. C82891 (Ai-Thinker) has the same pads and costs about 0.74 dollars more. DOIT's data sheet lists no radio certification.

## LEDs
- XL-5050RGBC-2812B-S, C22461793, about 3 cents. At a set current it gives less white light than an LED with its own white.
- SKC6812RGBW-BW (C5181320, about 16 cents, real white) fits the same pads turned by half a turn: a parts list, placement and WLED setting change, no new layout.
- Kept on purpose: U5 (a transistor level shifter leaves too little timing margin) and U3 (the free-loading AMS1117 has little voltage margin).
- First firmware needs a USB serial adapter with 3.3 V signals, once per board.

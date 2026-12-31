# Linked Wi-Fi light boards: rgbtile, rgbpower, rgbedge

One round 150 mm board per printed park, 36 RGB LEDs, its own WLED module with its own name and Home Assistant light. One USB-C board feeds the group
with 15 V. Asked for 2026-12-31. **Work in progress: not reviewed, not ordered, not built.**

| Board | State |
|---|---|
| `rgbtile` rev C | one per park. **Unfinished draft, paused**: 100 mm round, 19 LEDs, `layout/geometry.py` never run through the rule check, LED page has 6 text overlaps. The board file in `layout/` is still the old 150 mm one with 36 LEDs. Waits for the tile shape and size |
| `rgbpower` rev B | one per group. Schematic checked, laid out, DRC 0 errors |
| `rgbedge` rev C, 40 mm | contact board, one per side of a park and one at the power board. Schematic checked, laid out, DRC 0 errors |
| `rgblink` | not used any more: spring pins and magnets replaced the link boards |

Build one: `bash build.sh`, then `bash ../rgbtile/layout/make_board.sh <name>`, then `bash layout/heat.sh`.

## Changed from the written request
- 15 V instead of 12 V: USB-C chargers over 27 W normally offer 15 V, 12 V is optional.
- A Wi-Fi module (ESP-12F, ESP8266) in every tile instead of one dimmer (TLC555 and knob).
- No DIM or DATA wire between tiles: the parks talk over Wi-Fi. A side has three contacts: ground, DETECT, 15 V.
- No bottom sockets and no link boards: spring pins on small contact boards, three soldered wires each, dead until a neighbor is there.
- TPS16630 switch (1.4 A cut-off, slow start, 13.2 to 17.2 V window) instead of P-FET, 3 A fuse and 3 A slide switch.
- LEDs 1 and 18 sit 5 degrees off the even spacing, to make room for the Wi-Fi module.
- RGB LEDs without a separate white (Logan, 2026-12-31, for cost). White is mixed from the three colors and has no fixed color temperature.

## Numbers, all calculated
- Tile: about 4 W from 15 V with WLED set to 600 mA. LED supply latches off at 723 to 859 mA.
- Group limit 1.29 to 1.48 A, so that one failed contact leaves the other within its 1.5 A rating: eight parks with WLED capped at 300 mA, four at 600 mA. Never two power boards on one group.
- Side switch, simulated with generic transistor models (`sim/seam_lean.py`): on 11 to 27 ms after contact, dead 100 to 255 ms after removal.
  A live contact touching four dark parks already joined to each other (`sim/cascade.py`) puts at most 4 W for a few ms into one AO3401A; its data sheet allows about 12 W for 10 ms.
- Heat, bare board in still air at 600 mA, on the 150 mm layout: board average 8 C above room, LEDs 9 to 16 C, 31 C at the converter.
  Inside a closed print it will be warmer; not modelled. U6 turns the LEDs off when its spot on the board passes 55 C and lets them back on at 50 C.

## Wi-Fi module
- LED data is on GPIO3. WLED's usual GPIO2 also drives the module's own blue light, which would shine inside the tile.
- C19949064 (DOIT) is in the parts list. C82891 (Ai-Thinker) has the same pads and costs about 0.74 dollars more. DOIT's data sheet lists no radio certification.

## LEDs
- XL-5050RGBC-2812B-S, C22461793, about 3 cents. At a set current it gives less white light than an LED with its own white.
- SKC6812RGBW-BW (C5181320, about 16 cents, real white) fits the same pads turned by half a turn: a parts list, placement and WLED setting change, no new layout.
- Kept on purpose: U5 (a transistor level shifter leaves too little timing margin, saves about 4 dollars a set) and U3 (the free-loading AMS1117 has little voltage margin, saves about 3).
- First firmware needs a USB serial adapter with 3.3 V signals, once per board.

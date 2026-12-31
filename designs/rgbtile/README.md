# Linked Wi-Fi light boards: rgbtile, rgbpower, rgbedge

One round 150 mm board per printed park, 36 RGBW LEDs, its own WLED module with its own name and Home Assistant light. One USB-C board feeds the group
with 15 V. Asked for 2026-12-31. **Work in progress: not reviewed, not ordered, not built.**

| Board | State |
|---|---|
| `rgbtile` rev B | one per park. Schematic checked, laid out, DRC 0 errors. LED count (36 or 24) waits for an answer |
| `rgbpower` rev B | one per group. Schematic checked, laid out, DRC 0 errors |
| `rgbedge` rev B | contact board, one per side of a park and one at the power board. Schematic checked, laid out, DRC 0 errors |
| `rgblink` | not used any more: spring pins and magnets replaced the link boards |

Build one: `bash build.sh`, then `bash ../rgbtile/layout/make_board.sh <name>`, then `bash layout/heat.sh`.

## Changed from the written request
- 15 V instead of 12 V: USB-C chargers over 27 W normally offer 15 V, 12 V is optional.
- A Wi-Fi module (ESP-12F, ESP8266) in every tile instead of one dimmer (TLC555 and knob).
- No DIM or DATA wire between tiles: the parks talk over Wi-Fi. A side has three contacts: ground, DETECT, 15 V.
- No bottom sockets and no link boards: spring pins on small contact boards, three soldered wires each, dead until a neighbor is there.
- TPS16630 switch (1.4 A cut-off, slow start, 13.2 to 17.2 V window) instead of P-FET, 3 A fuse and 3 A slide switch.
- LEDs 1 and 18 sit 5 degrees off the even spacing, to make room for the Wi-Fi module.
- LED white is 5500 to 10000 K, not a tight 6000 to 6500 K.

## Numbers, all calculated
- Tile: about 4 W from 15 V at full white. LED supply latches off at 723 to 859 mA.
- Group limit 1.29 to 1.48 A, so that one failed contact leaves the other within its 1.5 A rating: eight parks with WLED capped at 300 mA, four at full white. Never two power boards on one group.
- Side switch, simulated with generic transistor models (`sim/seam_lean.py`): on 17 to 47 ms after contact, dead 139 to 366 ms after removal.
- Heat, bare board in still air at full white: board average 8 C above room, LEDs 9 to 16 C, 31 C at the converter.
  Inside a closed print it will be warmer; not modelled. U6 turns the LEDs off when its spot on the board passes 55 C and lets them back on at 50 C.

## Wi-Fi module
- LED data is on GPIO3. WLED's usual GPIO2 also drives the module's own blue light, which would shine inside the tile.
- C82891 (Ai-Thinker) is in the parts list. C19949064 (DOIT) has the same pads and is about 0.74 dollars cheaper; its data sheet was not read.
- First firmware needs a USB serial adapter with 3.3 V signals, once per board.

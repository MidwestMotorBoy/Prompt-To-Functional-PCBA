# Linked Wi-Fi light boards: rgbtile, rgbpower, rgblink

One round 150 mm board per printed park, 36 RGBW LEDs, its own WLED chip with its own name and Home Assistant light. One USB-C board feeds the group
with 15 V. Asked for 2026-12-31. **Work in progress: not reviewed, not ordered, not built.**

| Board | State |
|---|---|
| `rgbtile` | schematic checked, laid out, DRC 0 errors. Bottom sockets J1-J6 will change if the tiles go to spring pins |
| `rgbpower` | schematic checked, laid out, DRC 0 errors. Same for the tongue with J2 |
| `rgblink` | schematic only, layout on hold: not needed with spring pins |
| contact board | on paper only, see `tile-contact-proposal.md`. Waits for a decision |

Build one: `bash build.sh`, then `bash ../rgbtile/layout/make_board.sh <name>`, then `bash layout/heat.sh`.

## Changed from the written request
- 15 V instead of 12 V: USB-C chargers over 27 W normally offer 15 V, 12 V is optional.
- Wi-Fi chip in every tile instead of one dimmer (TLC555 and knob). Pin 3 is a shared data wire instead of DIM.
- TPS16630 switch (3.5 A cut-off, slow start, 13.2 to 17.2 V window) instead of P-FET, 3 A fuse and 3 A slide switch.
- LEDs 1 and 18 sit 3 degrees off the even spacing, to make room for the Wi-Fi module.
- Bottom sockets are surface mount: solder tails would touch the printed ledge.
- LED white is 5500 to 10000 K, not a tight 6000 to 6500 K.

## Numbers, all calculated
- Tile: about 4 W from 15 V. LED supply latches off at 723 to 859 mA.
- Heat, bare board in still air at full white, 3 A passing through: board average 8 C above room, LEDs 9 to 17 C, the 15 V converter 31 C at its hottest spot.
  Inside a closed print it will be warmer; not modelled.

## Contact board (designs/rgbedge), added 2026-12-31

One on each side of a tile, if Logan says yes to magnets and pogo pins. Laid out: 0 rule errors, 0 open, ERC 0 errors. Not built, no fab files yet.
- Seven-way JST PH plug that reads the same from both ends (15 V, GND, GND, DATA, GND, GND, 15 V), so a cable made either way round works. 1.9 A a wire at the power board's highest limit (3.8 A), rated 2 A.
- Parts on the inner face, contacts on the outer face: needs two-sided assembly, gold-plated finish for the bare pads, and a panel (12 mm is too narrow to assemble alone).
- Switch simulated with generic transistor models: `sim/seam_switch.py`. Waits 1.1 s nominal, 0.35 to 2.4 s over part spread.
- Shape for the print: `../rgbedge/mech/make.py` writes the STEP, DXF and drawing.
- Still to do here: the LED board's sockets become plugs for that cable (20 to 35 mm from the middle), a heat cut-off chip, and the power board's tongue becomes the same plug. Waits for the go-ahead and the seam test.

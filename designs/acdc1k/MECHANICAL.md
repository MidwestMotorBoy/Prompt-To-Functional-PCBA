# Heatsinks and transformer board height

Chosen by Claude on 2026-12-30, not confirmed by the owner. Nothing is bought or measured. Prices and stock were read the same day.

## Heatsinks: one 12 inch bar, cut in three

Wakefield 125349 (extrusion 14228), 57.9 mm wide, 23.75 mm deep, 304.8 mm long, flat back. DigiKey: 406 in stock, $22.60. Maker's figure: 4.0 K/W for a 76 mm piece in still air.
The fins run along the board edge. The lower edge of each piece stands 6 mm above the board.

| Piece | Length | Carries | Heat, worst case | Rise in still air | Rise at 2 m/s |
| --- | --- | --- | --- | --- | --- |
| Live side, top edge | 118 mm | Q201, D202, Q301 to Q304 | 23 W | 71 K | 29 K |
| Input rectifier | 75 mm | Q101 to Q104 | 8 W | 38 K | 15 K |
| Output rectifier, bottom edge | 52 mm | D501 to D504 | 13 W | 66 K | 25 K |

Heat: `sim/sizing.json`, 200 V 5 A out, 108 V in. Still air: the maker's figure scaled with length to the power 0.6. Moving air: flat-plate formula on the maker's perimeter (443.6 mm). Expect 30 % error.

**Full power needs a fan** that moves about 2 m/s along the fins. In still air the live piece passes 85 C at 1000 W, and the thermostat on J401 stops the supply. The fan itself is not chosen.

Fitting:
- Q101 to Q104, Q201 and Q301 to Q304 (TO-247): M3 screw through the part's own hole, into a tapped hole in the bar.
- D202 and D501 to D504 (TO-220): their metal tab is live, up to 835 V on the output side. No screw through the tab. A 3 mm steel plate presses on the plastic bodies; its screws sit above the parts.
- Under all of them: insulating sheet Bergquist SPK10-0.006-00-11.512 (292 x 305 mm, 0.15 mm), one strip per heatsink, reaching at least 5 mm past every tab.
- Input rectifier piece: cut the two lowest fins back over the left 32 mm. C201 (21 mm high) stands there. 1 mm is left above it: check with the real bar.
- All three heatsinks are earthed. Thermostat of J401 on the live piece, sensor of J701 on the output piece.

## Transformer board: 11 mm above the main board

The core plate hangs up to 6.4 mm below the transformer board, over parts 1 mm high. 11 mm leaves 4.6 mm between the plate and the main board, and the transformer board can be unplugged.

**Since 2026-12-30 the transformer is three stacked 4-layer boards (`xfmr/three4`).** Sockets, spacers and the 11 mm height stay. Instead of the pin headers below use Samtec TSW-104-09-G-D (2) and MTSW-103-09-G-D-245 (4), M3 x 12 nylon screws, and 0.5 mm nylon washers between the boards. Both cores are two E halves; hold the lower big half 1.3 mm below the boards, and it hangs 6.4 mm as before. Steps in `xfmr/three4/ORDER-NOTES.md`.

| Part | Quantity | Order code |
| --- | --- | --- |
| Socket 2x4, 8.5 mm, on the main board (P1, P2) | 2 | CONNFLY DS1023-2*4SF11, LCSC C92271 |
| Socket 2x3, 8.5 mm, on the main board (S1 to S4) | 4 | CONNFLY DS1023-2*3SF11, LCSC C92272 |
| Pin header 2x4, 2.5 mm body, under the transformer board | 2 | XFCN PZ254V-12-8P, LCSC C492421 |
| Pin header 2x3, 2.5 mm body, under the transformer board | 4 | XFCN PZ254V-12-6P, LCSC C492420 |
| Spacer M3 x 11 mm, all nylon | 4 | Essentra MTS-11 |
| Screw M3 x 6 mm, nylon | 8 | any |

Each pin is rated 3 A. The most any pin carries is 0.8 A (6.3 A rms over eight primary pins). The header's 3 mm tails come 0.5 mm through the 2.46 mm transformer board: enough to solder, look at the joints. With the 2.05 mm JLC version (`xfmr/jlc`) they come 0.9 mm through.
Nylon matters: two of the four spacers stand near the mains side of the board.

## Still open

- The input rectifier's heatsink hides part of the "DANGER 390 V" text. Move the text when the choke holes are corrected, since that makes new board files anyway.
- With the next main board revision: the schematic's note and parts field for T302 still describe the first 8-layer board. The wiring is right.
- The base thickness of the bar is not in the maker's sheet; at least 3 mm is needed for M3 threads.
- Enclosure. The cost sheet uses the fan Sunon MF80251V1-1000U-A99 (80 mm, 12 V, 1.4 W, 41 CFM in free air); its flow through the heatsinks is not checked.
- The mains fuse holder F101 needs two clips (LCSC C206903), and the parts list orders one per board. Order two.

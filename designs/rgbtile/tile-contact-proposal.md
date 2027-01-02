# Tile-to-tile contacts: pogo pins and magnets (proposal, 2026-12-31)

Status: proposal, second version, after the fit check on the printed tile. Nothing is drawn as a circuit or laid out yet, and Logan has not confirmed the pogo pin idea.

## Verdict
It works electrically, with three conditions:
1. Every side must be switched, so its contacts are dead until a neighbour is attached.
2. The magnets must hold clearly more than the springs push (see "Spring push").
3. The magnets stay where proposed, toward the ends of each side, and outside the contact board.

## 1. Pogo pin
**BWCD-L5.0W2.0H2.5** (BAT Wireless, LCSC C2826549). Live JLC stock 61,178 on 2026-12-31, $0.077 each.

| Data sheet value | |
|---|---|
| Free length | 5.0 +/- 0.1 mm |
| Body | 3.5 mm tall, 1.5 mm diameter, 2.0 mm base |
| Tip | 0.9 mm diameter, sticks out 1.5 mm |
| Rating | 1.5 A, 30 V DC on the drawing (36 V in the table) |
| Resistance | 30 milliohm |
| Force | 75 g +/- 20 g |
| Life | 10,000 cycles |

- Travel cannot be more than 1.5 mm, because the tip then meets the body.
- Planned working length 4.0 to 4.3 mm (seam gap 0 to 0.3 mm): 0.7 to 1.0 mm pressed in. That is my choice; the data sheet gives no working length. Keep it between 3.8 and 4.6 mm with all print errors.
- Rejected: YTC1P-5020 (C5221280). The shop lists 2.5 A, but its data sheet says 1.5 A and 12 V, and the tiles run at 15 V.

## 2. Contacts along the side
Seen from outside the tile, x = 0 at the middle of the side, all in one row. Spring pins on the right (+x), flat gold pads on the left (-x).

| x (mm) | +/-4 | +/-8 | +/-12 | +/-16 | +/-20 | +/-24 |
|---|---|---|---|---|---|---|
| Signal | DATA | GND | GND | 15 V | 15 V | DETECT |

- Pitch 4.0 mm, pads 2.8 mm diameter. The 1.2 mm gap between pads is wider than the 0.9 mm pin tip, so one pin cannot bridge two pads. Allowed sideways or height error 1.0 mm.
- One seam has 12 contacts: 4 for 15 V, 4 for ground, 2 data, 2 detect.
- Current through one seam: 3.8 A at most (the power board's cut-off at its highest). That is 0.95 A per contact against 1.5 A rated, and 1.27 A if one contact fails.

## 3. Contact board
- 54.0 x 12.0 x 1.6 mm, standing upright, contacts on the centre line of its height.
- Front face 2.0 mm behind the outer face of the tile on both sides of a seam.
- So a free pin sticks out 3.0 mm from the side of a loose tile. The pads sit 2.0 mm deep.
- Opening in the print: one slot 62 x 4 mm.
- On the back: parts up to 2 mm, and one 7-way JST PH plug (B7B-PH-SM4-TB, C495700, 13,788 in stock), about 18 x 7 mm, 6.6 mm tall, pointing inward.
- Depth from the outer face: 3.6 mm to the back of the board, about 10.5 mm to the top of the socket, about 16 mm with plug and wire bend. The wall needs a window behind the socket, leading under the main board.
- Cable to the main board: 7 wires, 24 gauge (3 x 15 V, 3 x GND, 1 x DATA), 2 A each. The socket on the main board replaces the bottom socket and is at most 5.5 mm tall under the board.
- The print must carry the spring push at the back of the contact board. The cable must not.

### Spring push
12 contacts x 75 g = 0.9 kg, up to 1.15 kg at the top of the tolerance. The two magnet pairs of a side should hold at least 2.5 kg together, measured through the real plastic and air gap. Magnets lose most of their pull over 1 mm.

## 4. Live edges, wrong mating, loose metal
Each contact board carries a switch transistor (30 V P-channel, SO-8) in its 15 V line. It turns on only while its DETECT pad touches the neighbour's DETECT pin, which is tied to ground.

- **Outer edges:** the 15 V contacts are off. A coin on GND and 15 V does nothing. Metal that also bridges DETECT can turn an edge on; the power board then cuts off at about 3.5 A and stays off until it is switched off and on.
- **Snapping a tile on while live:** the switch waits until DETECT has been steady for about 300 ms, then brings power up over a few milliseconds. So no 15 V flows while pins still slide. When DETECT opens, the switch turns off in under about 2 ms. These are targets; the circuit is not simulated yet.
- **A dark tile:** still works. Its switch lets power in from the edge, and then turns on fully.
- **Shifted by one contact:** no GND pin meets a DETECT pad, so both sides stay off. (Old hexagon design. Not true for the square tile: see Contacts in `README.md`.)
- **Shared data wire:** gets a larger series resistor (330 ohm becomes 2.2 k), so touching 15 V does not harm the chip.
- **Pulling a tile off:** every tile beyond it goes dark and restarts when it is back. No damage.

## Magnets and the antenna
The antenna faces a corner. Magnets of 10 x 5 mm with centres 38 mm from the middle of the side fit. The nearest magnet is about 28 mm from the antenna. Espressif asks for 15 mm free around it. Keep the cables out of that corner too. Wi-Fi range still needs a test in the finished tile.

The magnet edge is 9 mm from the last contact. Magnets collect loose steel, so do not go closer.

## What stays the same
150 mm main board, its three screw holes, LEDs, Wi-Fi and tile power. The six bottom sockets become six cable sockets. The link board is no longer needed. The power board uses the same contact board in place of its tongue.

Data sheets: [chosen pin](https://datasheet.lcsc.com/datasheet/pdf/b8cb1657c17f21468bb689617ac9e710.pdf?productCode=C2826549), [rejected pin](https://datasheet.lcsc.com/datasheet/pdf/463d33d6e2f9c02c90bffbcde6f8fb06.pdf?productCode=C5221280), [Espressif layout guide](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html)

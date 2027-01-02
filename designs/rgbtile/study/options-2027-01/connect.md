# Other ways to join the tiles (connect)
Nothing measured. (R) read, (C) calculated in `/tmp/opt/connect/cost.py`, (G) guessed. Costs are changes to the park-board total ($155 / $240 for 10 / 19 parks) with fees and duty, no shipping.

## 1. Answers
- **Pins and blocks cost about $2.0 to 2.2 a park** in parts with duty. Removing them all would save $26 / $43 per set (C).
- **A better contact does not buy more parks.** One pin at 1.5 A warms about 2 K at 30 mOhm, 7 K at 100, 22 K at 300 (C; thermal path guessed, maybe 2x off). The first park is the limit: sensor = 43.7 + 5.3 x I^2 C in a 25 C room, fitted to two README points (52 C at 1.25 A, README says 51). So 49 C at 1.0 A, 56 at 1.5, 65 at 2. LEDs turn off at 50 C: about 1.1 A, 19 to 20 parks **per feed point**.
- **More parks means more feed points.** Two feeds: about 38 parks, 2.6 A peak. The USB-C socket (3 A, R) stops one charger at about 44.
- **Plated edges are out:** JLCPCB Economic does not support them (R), Standard adds about $83 before duty. Tabs reaching today's contact face make the board 101.2 mm, and the pin axis is 0.8 mm above the board, so it misses the edge.

## 2. Options (one feed unless noted)
| What changes | A per joint; parks | 10 / 19 parks | Heat | Given up, risk | Effort | Conf. |
|---|---|---|---|---|---|---|
| **Second feed:** spare rgbpower board with 3 pins, 2 blocks, R415, wired to the first; halves insulated from each other | 1.5 per feed; **38 total** | + $2 to 3 once (G) | as now; 1 m of 20 AWG 0.1 W | 60 W charger, so faults up to 60 W; another live edge | wire, tape | medium |
| **Block 6x3x2**, C41368650, $0.040 | 1.5; 19 | -4 / -7.5 | same | less solder area | footprint | high |
| Same size, C55172859, $0.025 | 1.5; 19 | -7 / -13; by hand -11 / -17 | same | drawing, plating not read | footprint | medium |
| Today's block bagged, C41374298, $0.051 | 1.5; 19 | -6 / -8 | same | 120 / 228 by hand | none | high |
| Folded nickel strip as block | 1.5; 19 | -14 / -23 (G) | about 1 mOhm | hand-bent, uneven | layout, labor | low |
| Plated edge | 1.5; 19 | +97 / +87 | same | see above | layout, print | high |
| Stainless fingers, $0.01 to 0.02 | 0.5 to 1 (G) | not priced | 16 K at 1 A, 35 K at 1.5 A | press up and down, not sideways | layout | reject |
| BeCu fingers, TE 2 to 4.2 A, Harwin 4 A (R) | 2 to 4; 19 | no price found | low | same direction problem | layout | reject |
| Magnets, ground only | unrated; 19 | at most -7 / -13 | 0.1 W at 50 mOhm (G) | a 0.4 mm gap opens it; soldering can demagnetize; for 20 V left meets right, so polarity swaps | print, wires | reject |
| Magnetic pogo pairs, $6.95 a pair | no rating given | about +$25 a park | not known | 4 pairs a park | print | reject |
| TE hermaphroditic 1954289 | 6; 19 | 2-way CAD 1.02 at 100; ours needs 6-way | low | 3.9 mm tall, window is 3 | layout, print | reject |
| Link board below, 8 upright pins on bare pads* | 1.5 worst, 3 shared; 19 | -14 / -20 (G) | same | a link and latch per joint | layout, print | low |
| Printed clip, nickel strips* | 4.7 (R); 19 | -25 / -41 (G) | mW | warm PLA creeps, force fades | layout, print | reject |
| Card-edge sockets* | 3 a pin; 19 | + $10 or more (G) | low | 9 to 16 mm tall, 13 free | layout, print | reject |
| XH cables below* | 3; 19 | -13 / -17 (G) | to 20 K at 2.5 A (G) | no snap-together | layout, print | medium |
| 3 connected sides | 1.5; 19 | -8 / -14 | same | one blind side | omit parts | high |
| 2 connected sides | 1.5; 19 | -15 / -27 | same | one chain; a bad joint darkens the rest | omit parts | high |
| Pin sides and block sides | 1.5; 19 | -7 / -13 | no sharing | tiles cannot be turned | layout | medium |

*Departure: the owner rejected link boards. USB-C jumpers and screw terminals were not priced.

- **HERE and DETECT on one contact:** a plain merge fails. Sensing through the 20 V contact goes blind once 20 V is on, so the side stays live after the neighbor leaves.
- **Dead until joined, sliding shorts:** unchanged with 3 mm wide blocks and with fewer sides. Magnets add wide bare ground faces. The second feed is always live: connect it with the charger unplugged.

## 3. Top picks
1. **Second feed.** At 19 parks it also cools the first park from 49 to about 45 C. Without the insulation, a lost feed puts up to 2.6 A through one joint and takes its first park near 80 C. *Settle with:* first-park sensor temperature at 1.0 A through, tile closed.
2. **6x3x2 block.** *Settle with:* joint voltage drop at 1.5 A after pressing a pin fully in 20 times; under 150 mV passes.

## 4. Wrong or weak in the present design
- "19 parks, set by one pin" is half the story: first-park heat stops it at the same place.
- The pin is sold as an **antenna pin**. Its sheet gives 1.5 A without a temperature rise, and 30 mOhm as typical, not maximum.
- C53311270 is the taped version of C41374298: same drawing, 33 % dearer. For hand soldering buy the bagged one.
- rgbpower has only 1.5 mm test pads to solder feed wires to; add two wire holes.

Sources: [JLCPCB assembly](https://jlcpcb.com/capabilities/pcb-assembly-capabilities), [pin](https://datasheet.lcsc.com/datasheet/pdf/055c98b291de2d827b91c26d0253b2b1.pdf?productCode=C2826552), [block](https://datasheet.lcsc.com/datasheet/pdf/8b9fa1bfe54f12af4a9b0bf24a24c2e7.pdf?productCode=C41374298), [USB socket](https://datasheet.lcsc.com/datasheet/pdf/e18a5842e4be5f35bf5ed7076665c193.pdf?productCode=C52711237), [TE fingers](https://www.farnell.com/datasheets/2822777.pdf), [Harwin S7061](https://uk.rs-online.com/web/p/grounding-contacts/1223515P), [TE 1954289](https://www.digikey.ca/en/products/detail/te-connectivity-amp-connectors/1954289-1/1866087), [its height](https://docs.rs-online.com/bb76/A700000013710708.pdf), [Adafruit 5359](https://www.adafruit.com/product/5359), [nickel strip](https://www.large-battery.com/blog/sizing-nickel-strips-for-batteries). Other prices and stock: offline catalogue.

# Supply side: how to power 30, 50, 100 parks

Labels: (r) read, (c) calculated or simulated here, (g) guess. 1 park = 1.5 W = 75 mA at 20 V, the worst case behind "about 19".

## Answers
**Best way: one charger, several feed points.** Wire extra power boards, carrying only pins, blocks and R415, to the first one's 20V and GND test pads. They share one supply, so nothing can back-feed. Park boards stay as they are. Highest joint current, `mesh.py` and `more.py` (c):

| Parks | Feeds | Equal joints | Joints random 0.15-0.45 ohm: 95 % / worst of 400 |
|---|---|---|---|
| 30 (5x6) | 1 | 2.33 A | - |
| 30 | 2, opposite sides | 1.14 A | 1.45 / 1.55 A |
| 30 | 3 | - | 1.07 / 1.20 A |
| 50 (5x10) | 4 | 0.95 A | 1.37 / 1.49 A |
| 100 (10x10) | 8 | 0.95 A | not run |

- **Feeding the middle** does not relieve the feed joint (19 in a line: 1.59 A from the end, 1.47 A from the middle). It halves the next joint (1.51 to 0.70 A) and the voltage loss (3.0 to 0.8 V).
- **Two feeds into two sides of the same park: no.** Its switches and ring would carry 3 A, about four times the through-heat of 1.5 A. Feed different parks.

**Two power boards with two chargers on one group, today.** A USB-C source may only start its attach sequence when VBUS is at about 0 V ([USB-IF test spec](https://www.usb.org/sites/default/files/USB%20Type%20C%20Functional%20Test%20Specification%202024%2003%2003.pdf), r). Group already live: the second charger should never start, so one feed silently carries everything (2.3 A at 30 parks). Both started together: a 0.8 V difference gives 2.15 / 0.15 A (c), and at low light current runs backwards into the weaker charger. What a given charger does then is unknown.
- SS54 diode per power board (C22452, $0.04, basic, 0.7 W at 1.5 A): lets both start and blocks back-feed. It does NOT share: 1.8 A at 0.5 V difference, about 2.4 A at 1 V.
- Real sharing needs a current-limited, reverse-blocking feed, e.g. TPS26600 (C544399, $1.62, 0.1-2.23 A, HTSSOP). Listing only, data sheet not read. Conflicts with "no protection on the power board".

**Separate groups that touch.** Cover BOTH middle contacts (HERE pin and DETECT block) on ONE park of the joint. That turns both switches off and their body diodes oppose each other. Covering one leaves a one-way feed through a body diode. Permanent version: unsolder R4k5 and R4k2 there. Firmware control: +$1.3 / +$2.5 for 10 / 19 parks plus new layout, and a dead module forgets it. Forgotten tape is silent, so add the SS54.

**Higher voltage** (1.5 A per joint, parks = 1.5 x V / 1.5 W, less buck loss (g)):

| Supply | Parks | Park board | Source |
|---|---|---|---|
| 24 V brick | 23 | R4k6 to 3.3k only (C22978, basic); detect window holds (`win.py`, c). TVS to SMBJ24A. Only 4.8 V below the switch's 30 V limit | [36 W, LPS, $15.20](https://www.jameco.com/z/GST36B24-P1J-MEAN-WELL-24V-1500mA-36W-Class-2-AC-DC-Industrial-Desktop-Power-Adapter-Level-VI-2-1mm-Plug_2257379.html?CID=MERCH) (r) |
| USB 28 V | 27 | 40 V switch, lock resistor: +$4.6 / +$5.7 for 10 / 19 | CH224A does 28 V, runs to 30 V (r); needs a 240 W-type cable; [Anker 140 W, $90](https://www.anker.com/products/a2697-anker-charger-140w-4-port) |
| 36 V | 33 | as 48 V | [Framework 180 W, $99, sold out](https://frame.work/products/16-power-adapter) |
| 48 V | 43 | 60 V switch, buck, fuse, 100 V caps, new detect circuit, new layout | brick [60 W, $19.40](https://www.jameco.com/z/GST60A48-P1J-MEAN-WELL-48-Volt-1250mA-60-Watt-3-Wire-Regulated-Switching-Desktop-Power-Adapter-2-1mm-Plug-Level-VI_2224420.html), enough for about 38; USB [240 W, $109-163](https://www.neweggbusiness.com/p/9B-16J-02CB-01207) |

- At 48 V simply rescaling the lock resistor fails: an unpowered neighbor's 20 V pin turns the side on (3.8-4.4 V of gate drive, c).
- 48 V also exceeds the pin drawing's 30 V. HUSB238A reaches 48 V only when driven over I2C, and its pins stop at 33 V (r).
- Touch: 48 V + 5 % = 50.4 V, under 60 V. Arcs: silver and copper need about [12-13 V and 0.4 A](https://sound-au.com/articles/relays2.htm) (r). 20 V at 1.4 A is already past that; 48 V is much worse.

**Charger limits and faults.** 45 W = 2.25 A, 30 parks with no margin. 65 W = 3.25 A ([$30](https://www.anker.com/products/a2663), $0.46/W) = 40 parks at the present USB socket's 3 A. Over 3 A needs a 5 A e-marked cable and another socket (C2927029 lists 5 A; footprint not compared). 100 W: 50 parks at 75 %.
Only the charger ends a fault. A partial short can take the full 45, 65 or 100 W indefinitely, plus an overload margin of perhaps 10-30 % (g). Any of these can ignite plastic. Fuses per feed do not help: all feeds supply the fault. Only smaller separate groups reduce it.

**Thresholds.** 60 V DC is the touch limit ([ES1](https://www.mouser.com/pdfDocs/iec-62368-1-an-introduction-to-the-new-safety-standard-for-ict-and-av-equipment.pdf)). IEC 62368-1: up to 100 W after 5 s is PS2, above is PS3 ([slides](https://ewh.ieee.org/r10/taiwan/pses/archive/2012_05_25/A%20hazard-based%20standard%20Part%201.pdf)). So at most 100 W per group, from an "LPS" source. USB chargers' LPS status: not checked.

## Options
Costs are park boards, 10 / 19 parks (`cost.py`), without charger.

| Option | Parks | Cost | Heat | Risk | Effort | Confidence |
|---|---|---|---|---|---|---|
| A. 2 feeds, 65 W charger | 30 (40 with 3) | $0; about $2 per feed (g) | first parks as at 19 today; cooler if you stay at 19 | 65 W fault; a dead feed goes unseen | wire | high on sharing, medium on heat |
| B. 4 feeds, 100 W | 50 | as A + socket | same | 100 W fault; CH224A at 5 A untested | small power-board change | medium |
| C. Separate 45 W groups | 19 each, no limit | $0; about $35 per extra group (g) | as today | forgotten tape | tape + SS54 | high |
| D. 24 V brick | 23 | $0 | slightly less | thin voltage margin, no USB-C | resistor, new power board | medium |
| E. 48 V | 43 | +12 to 18 / +16 to 26 | more per park | arcs, pin rating, detect | full redesign | low |
| F. Two chargers, TPS26600 | 30-38 | about +$3 per feed (g) | 0.3 W per feed | owner said no protection | new power board | low-medium |

100 parks: two B groups separated by C, or six C groups.

## Top 2
1. **A.** Settle it: 30 parks (or 10 with a load), clamp-measure both feed wires. Pass: neither above 1.5 A. A lost feed puts about 2.3 A on the other, so check both after any move.
2. **C**, combined with A or B for 50+. Settle it: tape the joint, one side live, the other unplugged. Pass: under 0.5 V on the dark group.

## Wrong or weak in the present design
- "Never two power boards on one group" is too broad: on ONE charger it is safe.
- `limits/HL3407A.json` notes 14 mohm max at 4.5 V. The README says 53 typical; the note looks copied from the old AONR part.
- The charger is the only fault limit, yet the 45 W rule exists only as board text. Nothing stops a 100 W charger.

# Links: cables and loose parts across the joint
(R) read, (C) calculated in `/tmp/con/links/cost.py`, (G) guessed, (L) catalogue only. Nothing measured.

**Verdict:** a short jumper passes every tolerance axis and can halve the contact cost, but tiles no longer work just by snapping together. Keep it as the fallback. Loose link boards are worse.

## 1. Best two
| | **A. JST XH 4-way, detect kept** | **B. 3.5 mm DC jack, no detect (option only)** |
|---|---|---|
| Each side | S4B-XH-A, C157925 | DC-002-2.0A-1.3, C381119 |
| 120 mm jumper | 2 XHP-4, 8 SXH-001T-P0.6 | 2 XF-35135JL60-90, C49056240 (sheet not read) |
| Stock (L) | 63,327 | 7,417; plugs 930 |
| A park, now $2.10 (C, wire G) | **$1.15 to 1.25** | **$1.66 to 1.85** |
| Set of 10 / 19 (C) | -$15 / -$19 | -$20 / -$26 |
| Current | 3 A at AWG 22 (R) | 2 A (L): **under the 2.25 A fault** |
| Resistance | 20 mOhm aged (R), about 50 a pole (C) | not given |
| Cycles | not given: a risk | not given |
| Below board | 6.1 mm (L) | 7.4 mm (R) |
| Wrong way | keyed | round, cannot be reversed |
| Empty side | dead, as now | live, pin inside a 4.2 mm bore (R): finger-safe, not wire-safe |
| Loose end | recessed, dead | ground outside, 20 V inside |
| Hand joints a park | 16, plus 8 crimps a jumper | 12, plus 4 a jumper (now 24) |

- **Sideways, height, depth, tilt: all pass, both.** The wire gives tens of mm; row drift stops mattering.
- **Inner corner works:** jumpers are fitted by hand before the tile goes down.
- **A's wiring:** GND, HERE, DETECT, 20 V; the jumper swaps the middle two, so either end fits. A straight cable leaves the joint dead.
- **Length (C):** connectors sit 30 mm apart; holding a tile 60 mm up needs about 110. The 90 mm of slack folds into the 13 mm space, away from the Wi-Fi corner.
- **Changes:** new side layout; print loses the windows, gains a notch about 14 x 8 mm under each face and a hook for slack. Magnets and bumps stay.

**Lost in use**
- 13 jumpers for 10 tiles, 29 for 19, at perhaps 20 s each (G): 4 to 10 minutes, against a snap. A chain needs only 9 or 18, but one bad plug darkens the rest.
- Middle tile: slide neighbors apart (bumps), lift, unplug up to four. The slack keeps neighbors powered. Refitting means tucking four cables under one tile; a pinched one makes it rock.

**Could the side switch go?** With B, yes: `side.py` gives 140 to 84 parts, **-$14.2 / -$25.5** per 10 / 19 parks (13 parts and a block per side). **The owner wants detect kept.** Without it, plugging in live can ring 20 V towards 40 V (C, ideal), and U1's limit is about 35 V (from memory, check). So unplug the charger first, or add about 1 ohm per tile. Faults go straight to the charger. Middle way: the jack's switch contact holds an empty side off, about 6 parts (G, not designed).

## 2. Rejected
| Option | Why |
|---|---|
| Link board from below, upright pins | 100 g a pin (R) is 1.2 kg a tile: lifts it. Its latch can't be reached under a laid set |
| Link with rigid plugs | no +/-1 mm sideways give |
| WAGO 2060 link | 10 mating cycles (R) |
| USB-C jumper | fits phones; raw 20 V could destroy them |
| XT30 | gendered; loose male pins live |
| Micro-Fit | 8.8 mm tall, $0.34+ a header (L) |
| PH | 2 A (L) |
| SM / VH | gendered / open header |
| 5.5 mm DC | 3 A, 5,000 cycles (R), but takes stray 12 V adapters; thick plug hits the board |
| Powerpole pigtails | genderless, 1,500+ cycles (R); four loose tails, about $5 a park (G) |
| Magnetic pigtail | none found genderless and rated 20 V, 1.5 A |
| Bullet, banana, spade, lever, strip clip | reversible or bare live metal |

## 3. Bench test
Two XH headers under two printed tiles, one jumper: 100 plug cycles, checking at 20 V, 1.5 A. Pass: under 150 mV a pole. Then refit a middle tile with four jumpers; over 2 minutes, drop the family.

Sources: [XH](https://pcb.mit.edu/labs/lab_01_Altium/eXH.pdf), [3.5 mm jack](https://datasheet.lcsc.com/datasheet/pdf/ce44b768ade29cf384601abb384906dd.pdf?productCode=C381119), [5.5 mm jack](https://datasheet.lcsc.com/datasheet/pdf/c0cdec2d21906cc169361d4bbac9dd5c.pdf?productCode=C720575), [WAGO](https://s3.amazonaws.com/shopforautomation.com/WAGO_DATASHEET/2060-952_030-000.pdf), [Powerpole](https://www.farnell.com/datasheets/3046063.pdf), pin force: `/tmp/opt/pins/ds/C5221294.pdf`.

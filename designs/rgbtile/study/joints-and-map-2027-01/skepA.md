# Skeptic A
(R) read on a drawing, (L) catalog, (C) calculated with the tolerance run's `mc.py`, (G) guessed. Nothing measured. Prices include 1.35 duty.

**Verdict:** pins stay, but 2.0 mm of travel is probably not true, and a taller block alone does nothing. Best new idea: one upright gold-plated card per side instead of three blocks.

## The four claims
**1. Pins stay if travel is 2.0, with a taller face: CHANGED.** I found no BAT page giving travel. Similar drawings all stop before the plunger is fully in:

| Part (R) | Plunger out | Travel |
|---|---|---|
| [YTC1P-4520](https://www.lcsc.com/datasheet/C5221294.pdf), same size | 2.0 | 1.4 working, limit not given |
| [KERUI KTT55003](https://www.lcsc.com/datasheet/C56282212.pdf) | 1.5 | 1.2 limit |
| [HJ 2LC000-727](https://www.lcsc.com/datasheet/C54935106.pdf) | 3.3 | 2.6 working, 2.9 limit |

- Expect 1.6 to 1.7 (G). Enough if the print is scaled: at 1.6, 0.02 % of contacts bottom (poor print 0.55 %); with 0.6 % PETG shrinkage, 42 % (C).
- Misses happen at the block's lower edge; the pin sits only 0.8 mm above the board. Contacts lost, poor print (C): now 0.68 %; 3 mm block 0.62 %; 3 mm block **and pin raised to 1.25 mm** 0.013 %. Raising it lifts its foot out of its slot.

**2. XH jumper: HOLDS on tolerance, CHANGED on "cheapest".**
- $1.24 a park (C). Hanbo leaf ($0.80 to 1.20) and option A may match it.
- JST's sheet: 3 A, 20 mOhm aged, but **no cycles, pull-out force or latch**. The 6.1 mm height is catalog only. Lifting a tile past the slack pulls on friction alone: add a cable hook.
- **Fixed pigtail:** $1.45 (C), not half the connectors: every side needs a header (left) and a plug (right). Gain: one plug per joint, 29 instead of 58 for 19 tiles, no loose part. Cost: 32 hand joints instead of 16, and a tail on every open side. Corner works, plugged before lowering. I prefer it to the jumper.

**3. Floating magnets: HOLDS.** A simple formula gives 1.4 N at 2.3 mm, same order as their 0.86. I did not recheck the $5 to 7.

**4. Leaf connectors too shallow: HOLDS.** None deeper found. HOAUC's $0.06 types are 1 A (L), sheets not read.

## Better options
| | A. Present pin + card | B. YTC1P-5025-01, [C5221291](https://www.lcsc.com/datasheet/C5221291.pdf) + card | C. Housed 4-way, [C54935105](https://www.lcsc.com/datasheet/C54935105.pdf) + card |
|---|---|---|---|
| Park, now $2.10 | **$1.2 to 1.6** | $1.7 to 3.5 | about $7 |
| Travel | unknown | **1.9 working** (R) | **3.0 working** (R) |
| Sideways | pass | pass | marginal, 3.5 pitch |
| Height | pass | pass | pass |
| Depth | pass if 1.6 or more | **pass** | **pass** |
| Tilt (G) | pass | pass | pass |
| Rating (R) | 1.5 A, 30 V, 30 mOhm | 1.5 A, 12 V, **100 mOhm max** | 3 A, 12 V, 50 mOhm |
| Stock (L) | 6,022 | 2,690 to 3,941 | 994 |

- **Card** (G, untested; $0.4 to 0.8 a park guessed): about 17 x 4 mm, three gold pads, soldered flat against the routed board edge, moved out about 1 mm there. Four cards replace 12 blocks, with no hand error in depth and the pin at mid-height. Lost, poor print: 0.006 % (C). Window about 4.5 mm tall.
- **B** is 1 mm longer, so its slot moves back; same barrel, tip and foot diameters.
- **C** is an upright part laid flat, tails bent (G): 4 pieces instead of 12, but 16 legs. True right angle: [Mill-Max 829](https://www.mill-max.com/new_products/detail/100), 2.29 mm maximum, 2 A (R), but about EUR 16 each.
- **Stock taller block:** BTC-533-ZN01, [C42404563](https://www.lcsc.com/datasheet/C42404563.pdf), 5 x 3 x 3 mm nickel-plated copper (R), $0.078, 6,214 in stock. Useful only with a raised pin.

LCSC's "length minus working height" overstates travel: it counts caps and tails.

**Do first:** press one C2826552 to its stop with calipers. 1.6 mm or more: A. Less: B.

**Not checked:** price breaks, CFE, most Xinyangze sheets.

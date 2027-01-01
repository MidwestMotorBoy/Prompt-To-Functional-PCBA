# Pins and contacts: how much current through one joint
R = read, C = calculated (scripts in `/tmp/opt/pins/src`), G = guess. Nothing measured.

## 1. Answers
**What 1.5 A means (R).** [C2826552's sheet](https://www.lcsc.com/datasheet/C2826552.pdf) is for an *antenna* pin: "1.5 A", "<30 mOhm : 1.5 A" (drawing), 100 +-20 gf "at working height", 10,000 cycles, -45 to 85 C, 30 V on the drawing / 36 V in the table. It gives **no temperature rise, room temperature, test time, working height, or full travel**. So 1.5 A is a maker's label, not a tested heat limit.
- Higher labels are no better defined: [the 4 A pin's sheet](https://www.lcsc.com/datasheet/C5203985.pdf) tests 4 A static, pass = "no damage or burning", and allows 50 mOhm.
- Block C53311270 (R): **nickel plated**, no current or contact rating. Gold probe on nickel at 100 g: 1.5 to 40 mOhm fresh, by crystal face ([patent US4934968](https://patentimages.storage.googleapis.com/63/c8/bc/50fee7150fd816/US4934968.pdf)); nickel oxide is very resistive and [Samtec does not use nickel as a contact surface](https://www.allaboutcircuits.com/uploads/articles/Connector_Plating_FAQs.pdf). The pin's 30 mOhm says nothing about this pairing.
- Block, plunger, slot wall and solder: 0.3 mOhm or less each; pad neck about 3.8 A at 10 C rise (C, IPC-2221). **The two sliding/touching spots are the limit, not solder or copper.**

**Heat (C).** Rise above the local board, one contact carrying all. "Plunger / barrel"; plastic sits beside the barrel. Worse of bad spot at tip or inside the barrel. Board spreading 60 K/W (G, 35 to 90 tried: barrel -35 to +40 %, plunger about +-10 %).

| Contact | 1 A | 1.5 A | 2 A | 3 A | 5 A |
|---|---|---|---|---|---|
| 30 mOhm | 5 / 2 | 10 / 4 | 19 / 7 | 43 / 16 | 131 / 50 |
| 50 | 8 / 3 | 18 / 7 | 33 / 13 | 78 / 30 | fails |
| 100 | 17 / 6 | 38 / 15 | 71 / 28 | 176 / 70 | fails |
| 200 | 34 / 13 | 81 / 32 | 155 / 62 | fails | fails |

The plunger heats first: little but a thin air gap cools it. Above about 100 mV a real spot may soften and improve itself, so the 100 and 200 mOhm rows are pessimistic at high current (G).

One-contact current at which plastic beside the barrel reaches its limit, 48 C around it (C):

| | 30 | 50 | 100 | 200 mOhm |
|---|---|---|---|---|
| PLA starts to soften, 55 C | 2.0 A | 1.5 A | 1.05 A | 0.75 A |
| PETG, 65 C | 3.0 A | 2.3 A | 1.6 A | 1.15 A |

The project's own 45 C PLA limit is already used up at 48 C, before any contact heat. **So the contact slot must be PETG; Logan has not confirmed the PETG base.**

**Sharing (C).** Two healthy contacts: busier one takes 60 % typically, 83 % at the 1-in-100 level (spread G). That gives 1.8 A per joint for 1.5 A in the busier pin. Unequal sharing of *good* contacts is harmless: neither makes more heat than a quarter of (joint current squared x the larger resistance). **The danger is one contact open and unseen.** A tile yawed 1.2 degrees (2 mm gap at one end) opens one contact of a net and keeps the other. DETECT proves neither power contact.
- Justified: **1.5 A per joint with no check; 1.8 A if both contacts are proven; 2 A only after a one-contact test at 2 A. Not 3 A.**

**Can it be checked?**
- Firmware: not well. Losing one of two 30 mOhm contacts changes the drop by 15 mOhm, 22 mV at 1.5 A in 20 V. The ESP8266 has one 10-bit ADC (about 20 mV a step at 20 V) and the thermistor uses it. With a multiplexer and an LED on/off step it could find about 100 mOhm or more, not one lost contact.
- By hand, free: tape over one contact at a time; the next park must stay lit.

**Groups (C).** The joint at the power board carries **100 % of the current in every shape**. Grid sharing starts only after the first park. Worst joint between parks, share of total:

| Shape | Board at corner/end | Middle of long edge | 20 V wired into a middle park | The same, any one joint missing |
|---|---|---|---|---|
| Line of 20 | 95 % | 50 % | 50 % | rest of line goes dark |
| 2 x 10 | 58 % | 36 % | 36 % | 55 % |
| 4 x 5 | 48 % | 35 % | 26 % | 36 % |
| 6 x 6 | 49 % | 37 % | 26 % | 36 % |

## 2. Options
Parks at 65 mA each. Costs from a copy of the shared model.

| Change | Limit | Cost 10 / 19 parks | Heat | Given up, risk | Effort | Confidence |
|---|---|---|---|---|---|---|
| Keep, prove both contacts | 1.8 A, ~23 parks by the pins; first-park heat stops it sooner | 0 | first park over 49 C | relies on a hand check | none | medium |
| **Wire the 20 V into a middle park's bus** (two wire pads, USB board under it) | No single feed joint. At 1.5 A per joint even with one joint missing: 4.2 A (4 x 5, 6 x 6), 2.7 A (2 x 10), 3.0 A (line, none missing). Charger then limits: 45 W ~30 parks, 65 W ~45 | ~0 to +3 (G) | at 1.5 A, side-transistor and contact heat there falls from ~0.32 W to ~0.05 W | one park is special; wire needs strain relief; the larger charger raises what a partial short can burn | small layout, print opening | high on current, medium on fit |
| Power board touching two neighboring parks | feed joint halves: ~3 A | +1 to +8 (G, bigger board) | halves | ~140 mm wide board; if one head lifts, the other carries all | new power board, print | medium |
| Second 20 V + GND pin and block per side | ~3 A sharing, 1.5 A per contact if half are lost | **+12 / +26** | contact heat falls, transistor heat does not | 8 more hand-soldered pins a park (80 / 152); ~10 mm wider window; shift and short-circuit study again | new layout, print | medium |
| 3 A flat pin YZF0029-30060-01 (C55549770, $0.61, 2,500 in stock), 20 V and GND only | label 3 A; same 50 mOhm heat table, so treat as ~2 A | +65 / +125 | same | 12 V label; working travel 1.0, limit 1.3 mm, we need 1.15 | new pad | low |
| 4 A flat pin YZF0027-21070-01 (C5203985, $0.67, 466) | label 4 A; treat as ~2 A | +72 / +139 | same | 12 V, **70 gf on nickel**, 70 C maximum; travel limit 1.5 mm is fine; ball inside keeps current out of the spring | older pad, shifted | low |

12 A pin C5203987 ($0.71, 200 gf) does not fit: axis 1.9 mm up, 3.8 mm tall. Cost per labelled amp: now $0.035, 2 A pin $0.29, 3 A $0.20, 4 A $0.17. YTC1P-4520-01 is listed at 2.5 A but [its sheet](https://www.lcsc.com/datasheet/C5221294.pdf) says 1.5 A, 12 V, 100 mOhm.

## 3. Top two
1. **Wire the feed into a middle park.** Settle it: temperature of that park at 2 A total.
2. **Keep the 5 cent pin at 1.5 A, prove both contacts by tape.** Settle it: S6.PIN, plus millivolts and plunger temperature of ONE pin on the real nickel block at 1.5 and 2 A, before and after 200 joins and two weeks in damp air.

## 4. Wrong or weak in the present design
- **JOINT cannot find a lost contact.** With one 20 V contact open and the other at 50 mOhm the joint beside the power board drops about 170 mV at 1.3 A, against a 300 mV "bad" limit. Measure the two EDGE pads without the transistors, or use tape.
- S6.PIN accepts 50 mOhm, above the pin's 30 mOhm sheet value, and never tests aged nickel.
- "19 parks" is safe by pins (1.24 A, 1.29 A peak) but the first park's heat is the nearer limit.
- Shared brief: pin axis is 0.8 mm above the board top (2.4 mm is from the underside).
- Same-size nickel block BTC-1032-BN01 (C41374298) is $0.051 with 81,728 in stock, against $0.068; its sheet was not checked. No gold-plated 10 x 3 x 2 block found.

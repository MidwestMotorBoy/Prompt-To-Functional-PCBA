# Cost of making the boards (fab), 2027-01-01
Scripts: /tmp/opt/fab/model.py, plans.py (copy of side.py with a split and real bare-board steps). R = read, C = calculated, G = guess. No shipping or sales tax in any total.

## 1. Where the money goes (brief's model, C)
| $ | 3 | 5 | 10 | 19 | 50 |
|---|---|---|---|---|---|
| Bare boards | 8 | 8 | 12 | 20 | 71 |
| Setup + stencil | 9.7 | 9.7 | 9.7 | 9.7 | 9.7 |
| Loading fees, 7 parts x $3.07 | 21.5 | 21.5 | 21.5 | 21.5 | 21.5 |
| Joints | 1.5 | 2.5 | 5.0 | 9.5 | 25 |
| Factory-placed parts | 9.6 | 15.8 | 31.6 | 60 | 158 |
| Spares (attrition) | 6.7 | 6.9 | 7.2 | 7.8 | 10.5 |
| Spring pins | 3.1 | 4.0 | 8.0 | 13 | 35 |
| Modules, incl. 1 spare | 8.6 | 12.9 | 20 | 36 | 82 |
| Duty 35 % | 24 | 28 | 40 | 62 | 144 |
| **Total** | **93** | **110** | **155** | **240** | **557** |
| **With published bare prices** | **89** | **106** | **146** | **245** | **557** |
Fees per order, with duty: $42. Each park within a price step: about $8.1.

**Bare-board guesses corrected.** JLCPCB 2-layer: 5 or 10 boards $4-5, then 15 $16.40, 20 $20.50, 30 $28.70, 50 $62.40 for 85.5 x 100 mm black, read 2026-12-28 (https://github.com/jrwagz/cal-clock-v2-schematic/issues/166); 100 x 100 mm green: $4 / 5 / 32.80 / 85.40 for 5 / 10 / 30 / 100, checked 2026-12-03; 101 mm costs about $9 instead of $4 for five (https://pcbtools.eu/pcb-price-comparison). My 15, 20, 25 and 50 figures are scaled by area (C). White's price was not found.

**Fee model is right** (R, https://jlcpcb.com/help/article/pcb-assembly-price, updated 2026-10-22): Economic $8.18 + $1.53 + $3.07 per extended part + $0.0016 a joint. Standard: $25.56 + $8.21 + $1.53 for EVERY part line: **+$65** on our order, any size.

**Limits found** (R)
- Economic: 2-50 boards, panels to 250 x 250 mm, mouse bites only, no rails. White only at 1.6 mm and **5-30 boards**. Lead-free white: https://www.lcsc.com/pcba/capabilities says yes, https://jlcpcb.com/capabilities/pcb-assembly-capabilities says leaded only. Unresolved.
- JLCPCB's assembly terms want part bodies **2.5 mm or more inside the edge** (https://jlcpcb.com/help/article/terms-and-conditions-of-jlcpcb-assembly-service; not said whether Economic too). Our blocks hang 1.8 mm OVER it. If that forces Standard: +$65, and 5 mm rails push the board past 100 mm.

**Duty.** In law since 2026-07-24: 25 % + 12.5 % = 37.5 % for assembled boards (https://jkrglo.com/pcb-manufacturing-tariffs-in-2026/, Sept/Dec 2026, a maker's blog; 12.5 % for China confirmed by https://www.dorsey.com/newsresources/publications/client-alerts/2026/7/announced-section-301-tariffs). JLCPCB prepaid 35 % since 2026-03-17 and says its rate **changes from 2026-12-31**; the new rate is in a picture I could not read (https://jlcpcb.com/help/article/us-tariff-policy-faq). At 37.5 %: +$2.70 (10), +$4.50 (19). Another 15-35 % is proposed, hearings January 2027 (CRS R49481, 2026-12-18); at +15 %: +$16 (10). No under-$800 exemption. The exclusions that have covered bare 2-layer boards run to 2027-01-09; they do not help assembled boards.

## 2. Options (against $146 / $245; heat unchanged and amps/parks unchanged unless noted)
| Change | 10 | 19 | Given up / risk | Effort | Confidence |
|---|---|---|---|---|---|
| Brass blocks by hand | -4 | -4 | 12 per board, about 4 min (G), needs a jig; removes the edge risk | fab files | high |
| + fuse by hand (1206) | -8 | -8 | 1 min | fab files | high |
| + buffer U5 and inductor L1 by hand | -17 | -17 | about 3 min more (G); L1's pads are mostly under it | fab files | medium |
| + thermistor (0402) by hand | -21 | -21 | bad joint = LEDs off; better as 0603 | fab files | medium |
| + buck by hand (only the LEDs keep a fee) | -26 | -25 | 0.95 mm pitch; a bad joint can kill the board | fab files | low |
| 74HC08 on 4.3 V in place of U5 | -4 | -4 | only about 0.2 V input margin | layout | low |
| MMBT3904 as heat sensor | -4 | -4 | needs calibration per park; it is the heat guard | layout + firmware | low |
| Buck TPS54331 (no fee) | -2 | -2 | 8 more parts, diode adds about 0.07 W | layout | medium |
| Buck XL1509-5.0 (no fee) | -4 | -5 | about +0.1 W (G), much bigger inductor: no | layout | medium |
| Drop the spare module | -2 | -2 | no spare | none | high |
| Everything at home, stencil + hot plate | -31 | -37 | 45 min per board (G): about $4 an hour for 10, before buying a plate; LEDs need baking | none | medium |
| PCBWay, $29 assembly up to 20 (https://www.pcbway.com/pcb-assembly.html), 10 boards $19.22 | +9 | +14 (20 pcs) | dearer shipping | files | low |
| ALLPCB, $35 to 10 pcs, $75 to 30 (https://allpcb.com/news/pcb-assembly-special-offer-with-free-shipping_254.html, Jan 2025) | -2 | +46 (20 pcs) | old offer, bare price assumed as JLCPCB's | files | low |
| NextPCB Rev0 (https://www.nextpcb.com/offers), first order of 5 or 10, free assembly to $500 | -29 | n/a | green only, its own stock only, flags overhanging parts, its part prices not seen | files | low |
| Panel of 4 | 0 or worse | 0 or worse | over 100 mm loses the $5 price; useful only above 30 white boards | panel | high |
| Smaller or plus-shaped board, LED strips | 0 | under -5 (G) | the outline is already in the cheapest step; strips add joints | layout + print | medium |
No fee-free LED of this kind, 4.7 uH power inductor, resettable fuse, thermistor, 1-gate AHCT buffer or brass block exists in the catalogue (351 basic + 1,190 preferred).
Leaving no-fee parts off for hand soldering saves almost nothing: the factory's work is $0.50 a board.
Bare boards only: OSH Park $5/sq in, about $74 for three, $1/sq in from 100 sq in, about $150 for ten, US made (https://docs.oshpark.com/services/); Aisler EUR 12 + 0.067/cm2, sets of 3, about EUR 89 for twelve (2023 page, https://community.aisler.net/t/our-simple-pricing/102). Both lose to $5. Seeed publishes no price.
Coupons: JLCPCB lists monthly $9 assembly coupons and a $10 first one (https://jlcpcb.com/help/article/new-customer-coupons); maybe -$9 to -12 an order, not in totals.
Shipping: JLCPCB to the US about $8-25 (https://pcblib.org/compare/jlcpcb-vs-pcbway, Dec 2026). Loose pins and modules should ride in the same box; an LCSC/JLCPCB combine service exists, its terms not read.

## 3. Quantity plan
| Plan | now | blocks, fuse, U5, L1 by hand |
|---|---|---|
| 12 parks: 15 boards, 12 assembled, once | 180 | 163 |
| 15 parks at once | 205 | 188 |
| 2 as a trial, then 10 | 225 | 191 |
| 5, then 10 (15 parks) | 251 | 217 |
| 5 + 5 + 5 | 317 | 266 |
| 20 at once | 253 | 237 |
10 is the best small step (11 or more costs $18 extra in bare boards). Assembling 2 of 5, or 12 of 15, must be offered by the order form (not checked); otherwise take 5 and 15.
**For 12 over time: trial of 2 (or 5), then 10.** One order of 15 is $20-46 cheaper but bets everything on a board nobody has built.

## 4. Top 2
1. **Solder blocks and fuse by hand, then U5 and L1 if that goes well** (-$8 to -$17 an order, and it removes the +$65 edge risk). Settle it: time one board's 12 blocks in a jig and measure their position.
2. **Small trial, then a batch of exactly 10.** Settle it: does the trial board pass its bring-up plan?

## 5. Wrong in the present design or papers
- cost-breakdown.md: 10 parks is about $9 too high, 19 about $5 too low (bare-board guess).
- Blocks over the edge conflict with the published 2.5 mm rule; ORDER-NOTES asks only for agreement.
- ORDER-NOTES sets lead-free finish and white together; one of two official pages forbids that on Economic.

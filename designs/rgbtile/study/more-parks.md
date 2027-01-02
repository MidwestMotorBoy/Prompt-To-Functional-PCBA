# More parks on one power board (study, 2026-12-31)

**Outcome: Logan chose 20 V and 1.8 A on 2026-12-31.** Built into rgbtile rev E and rgbpower rev D; a second review then led to rev F and rev E: 0.16 A fuse in each park, 0.9 A limit unless JP1 is closed. The rest of this page is the comparison as it stood before that; current numbers are in the README. A 45 W charger with a 20 V output is enough. Added parts as built: $2.09 a park, not $1.55, because the HERE pin is the new kind too (12 x $0.139 for pins, 4 x $0.105 for side switches). Keeping the old pin for HERE would save $0.56 a park and stretch the 300 pins in stock, but needs its own pad and a second loose part.

Three separate studies (contacts, copper and heat, supply), then checked against each other. LEDs at 80 mA, sides closed, 25 C room. "Parks" allows for every radio peaking at once.

| Option | Parks | Added parts per park | What changes |
|---|---|---|---|
| As drawn: 15 V, 0.9 A | 9 (11 on average draw) | $0 | nothing |
| **15 V, 1.8 A** | about 18 | about $1.55 | 2 A pins, better side switch, wider 15 V copper, R7 = 10k, 30 W charger |
| 20 V, 1.8 A | about 24 | about $1.55 | the same, plus lock-out resistor 4.7k to 3.9k on every side, new voltage window and TVS, 60 W charger. 12 V pins would run at 20 V |
| Separate groups that touch | 9 per group | $0 | a thin insulator over the contacts at the border, one power board and charger per group |

- **Limit 1, pins.** One pin may end up carrying everything. C54930008 (YZ137915075F-01, 2 A on its drawing, 120 gf, $0.58, 300 in stock; second source C54799719). Needs its own pad and sits a little further back; no print change. The 4 A and 12 A pins are worse here: less travel or a taller block and window. Two pins side by side: about $4 a park, a longer window and new short-circuit cases.
- **Limit 2, heat in the first park.** The heat cut-off's spot reaches 48 C at 0.9 A through as drawn, 1.3 A with a better switch (AONR21357-ES, C22379638, 14 mOhm, +$0.42), about 1.4 A with the 15 V ring closed and widened as well. 2 oz copper adds almost nothing. In a 30 C room with four neighbors there is no margin even with nothing passing through.
- Trial copper for this passed KiCad's rule check (0 errors, 0 open), not cleaned up.
- **Long lines** lose voltage: plug the power board in near the middle of the group. 15 V, 1.8 A: 14 to 16 parks in one line fed at its end, 17 to 18 fed in the middle.
- **Two power boards on one group stay forbidden.** One back-feeds the other, and any joint could carry the sum.
- **Short circuit:** AO3401A is marginal at today's limit if switched on into a short and would fail above it, so a higher limit needs the better switch. Above about 2 A a side also needs a fast turn-off.
- At a higher limit a slow fault can draw about 27 W (15 V) or 36 W (20 V) without tripping, against about 14 W now.
- Before raising any limit: measure pin voltage drop and heat on a real block, and a closed tile's temperature.

# Cheaper combinations, compared 2026-12-30

Prices read on JLC's quote page (73 x 179 mm, before about $30 shipping, nothing ordered or uploaded). Losses are calculated from the winding model, not from drawn copper: drawn copper of the 6-layer pair has 16 to 27 % more DC resistance than the model. "Barrier" is the mains-to-output insulation after a 10 % thickness tolerance; the rule is at least 0.4 mm.

## Transformer boards
| Version | 5 supplies | 25 supplies | Copper loss 200 V 5 A | Barrier | JLC stack | Status |
|---|---|---|---|---|---|---|
| Two 6-layer, 2 oz (drawn) | $154.11 | $307.11 | 5.6 W | 0.439 | JLC061622-1080, no surcharge | drawn |
| Two 6-layer, 1 oz outside, 2 oz inside | $112.31 | $230.71 | 7.6 W | 0.439 | JLC061612-1080, no surcharge | same drawing, other copper weight |
| Two 6-layer, 1 oz | $87.12 | $170.94 | about 11 W | 0.408 | JLC061611-7628, no surcharge | same drawing |
| Two 4-layer, 1 oz | $58.82 | not read | 11.5 W | 0.455 | JLC041611-7628H, no surcharge | not drawn |
| **Three 4-layer, 1 oz, in parallel** | **$67.36** | **$160.75** | **8.6 W** | **0.455** | JLC041611-7628H, no surcharge | chosen and drawn: `three4/` |
| Four 4-layer, 1 oz, in parallel | $76.00 | not read | 6.3 W | 0.455 | same | 7.4 mm tall, too tall for the series inductor core (6.8 mm) |

Three-board version: each board L1 4T primary, L2 5T, L3 5T secondary, L4 4T primary, so every board is a complete 8:10 transformer. Stack 5.5 mm at +10 %, so it needs two E64 halves (10.2 mm window), not half plus plate (5.1 mm).

Dropped:
- 4-layer with 2 oz inside: JLC's thickest free stack gives 0.365 mm (1/2 oz), 0.392 mm (2/2 oz) or 0.379 mm (2/1 oz) after tolerance. At 2.0 mm it is $171.
- 1 oz 6-layer with the empty layers filled: its stack JLC061611-2116 costs $34.16 more ($121.28).
- Secondary on one layer only, primary-only boards, winding in the main board (doubles copper loss, a fault scraps the main board), bought transformer (none found in stock at this power and 8:10).

Trap: JLC adds a stack fee of $34 to $106 for some stacks and nothing for others marked "special". Choose the stack on the quote page and read the line "Stackup fee".

## Core (DigiKey, read 2026-12-30)
| Set | 5 supplies | Stock |
|---|---|---|
| TDK N87 half + plate (now) | $196.50 | plate: none until 2027-01-21 |
| Ferroxcube E64/10/50-3C92 + PLT64/50/5-3C95 | $105.80 | 28 and 9335 |
| Two E64/10/50-3C92 halves (needed for three boards) | $75.19 | 28, enough for 14 supplies |

Core loss with 3C92 is estimated from the maker's limits for a smaller core (about 10 to 11.4 W against 13.4 W at 400 V); the 150 kHz curve was not read.

## Outside the transformer (per supply at five)
| Change | Saves | Effect |
|---|---|---|
| Fan Sunon MF80251V1-1000U-A99, $5.63 | $24.25 | 41 CFM instead of 49 |
| Q101-Q104 MMQ60R044RFTH (C51891818), $2.04 | $17.50 | +5.4 W at full power |
| D501-D504 CI10S120C3 (C967723), $1.59 | $11.94 | charge not read: check ringing first |
| Two 36 inch heatsink bars, cheaper shunts C5375461, insulating sheet 2191342 | $10.50 | small |
| L201 PDMTAT5728F-331MLG (C5273923), $10.27, 89 in stock | about $16 to $20 | ends the 22-week wait; inductance under current not read, new holes, test one first |

Not run: heat model and leakage of the three-board stack, drawn copper, any simulation with the cheaper parts.
Models: `sim/combos/`.

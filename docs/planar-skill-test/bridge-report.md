# T_FB48_3V3: planar transformer, 48 V full bridge to 3.3 V 20 A

All numbers are **calculated**; nothing has been built. Isolation class: functional (not a safety barrier).

**Design.** 8 : 1 + 1 turns, E18/4/10/R-3C95 + PLT18/10/2/S-3C95 + clip CLM-E18/PLT18, 0.025 mm film under all three legs, 250 kHz. 8 layers, 1.6 mm, 2 oz (0.07 mm) on every layer, 0.149 mm laminate between layers.
Order F to B: P4 | Sa | Sb | P4' | P4' | Sb | Sa | P4. Each section is two parallel layers in mirror positions. Tabs: primary 1, 2 on one end; secondary 3, 4 (centre tap), 5 on the other. Copper area 22.3 x 29.5 mm.

| Choice | Reason |
|---|---|
| 8:1 | 3.45 V x 8 / 40 V = 69 % total duty at 40 V, leaving room below 85 %. 10:1 needs 86 %: fails. Even count gives a spiral pair. |
| 250 kHz | 150 / 200 / 250 / 350 kHz give 1.25 / 1.18 / 1.15 / 1.11 W here: flat, so moving buys nothing. |
| 0.025 mm film | About 55 uH (45 to 69 with film and AL tolerance) instead of 278 uH ungapped; +-0.5 A magnetising peak, and 1.1 to 1.5 A of DC offset before 0.33 T. Ungapped, about 0.2 A would do it. |
| E18, not E32 | E32 saves 0.29 W but needs 2.7 times the board area and more core cost; E18 is cool enough. |

**Candidates** (40 V, 20 A, coarse grid, sine core loss, typical)

| | copper W | core W | total W | leakage to each half nH | P-S pF |
|---|---|---|---|---|---|
| **c1 E18 8L, P A B P' P' B A P** | 1.03 | 0.16 | **1.19** | 85 / 84 | 195 |
| c2 same, sections top / bottom | 1.03 | 0.16 | 1.19 | not solved | same stack |
| c3 E18 8L, P A P' B B P' A P | 1.03 | 0.16 | 1.19 | 65 / 137 (unequal) | 292 |
| c4 E18 6L, P A B B A P | 1.36 | 0.16 | 1.52 | 129 / 229 | 61 |
| c5 E32 8L, as c1 (record without cut-out drawing; op point used the wrong Lm) | 0.85 | 0.04 | 0.89 | 144 / 143 | 836 |
| c6 = c1 with 1 oz inner | 1.79 | 0.16 | 1.95 | 89 / 88 | 162 |

**Results** (fine grid, copper at 90 C; core loss corrected for the flat parts of the flux wave, `shape.py`)

| | 40 V (worst copper) | 48 V | 60 V (worst core) |
|---|---|---|---|
| Total duty; Irms P / each half, A | 69 %; 2.12 / 13.1 | 58 %; 1.93 / 12.7 | 46 %; 1.73 / 12.2 |
| Copper W | 0.99 | 0.90 | 0.81 |
| Core W typical / guaranteed limit | 0.19 / 0.37 | 0.22 / 0.44 | 0.27 / 0.53 |
| **Total W typical / limit** | 1.17 / **1.36** | 1.12 / 1.34 | 1.08 / 1.35 |
| Winding C at 40 C ambient, limit loss: bare board / with pours | 85 / 61 | - | 85 / 62 |

Flux 175 mT peak to peak, 105 mT peak (Bmax 410 mT). Rdc 64.0 mohm primary, 1.91 / 1.93 mohm secondary halves. Leakage 89 nH from the primary with one half shorted. Rac/Rdc 1.01 at 200 kHz. P-S capacitance 195 pF. At 2.8 to 3.3 A turn-off the leakage holds about 0.5 uJ, up to 0.24 W in the bridge or snubber.

**Checks.** `wind.py` check pass (0.5 mm primary to secondary, 0.149 mm laminate). KiCad DRC: 0 violations, 0 unconnected, with edge rule 0.24 mm and a 0.5 mm primary-secondary rule. `short_check`: pass. Both were also run on a deliberately broken board: DRC caught the 0.31 mm spacing, short_check caught the bridged turn, and DRC did not see that short.

**Against a bought part.** Coilcraft PL140-105LD (8:1:1, 140 W): 24 mohm, 0.5 mohm per half, 0.35 uH leakage maximum. It has about a quarter to 40 % of this resistance, so less copper loss. This winding offers lower leakage and about CAD 5 of core parts, but needs an 8-layer all-2-oz board. If the converter does not need that board anyway, buy the part. Its price and stock were not found.

**Parts read 2026-12-29:** E half DigiKey 1779-1008-ND, 1426 pcs, CAD 2.39; plate 1779-1143-ND, 4418 pcs, CAD 1.97; clip element14 926516, 28653 pcs, AUD 0.82 (sold in fives). Film: not sourced.

**Core record test** (one turn, maker's gapped values): +3.8, +1.1, +7.3, +11.7 % at 0.87, 0.47, 0.24, 0.17 mm. The last misses the 10 % target; with the closed set's own permeability it is +7.3 %. Expect L nearer 50 to 55 uH than the solved 59.9.

## Not verified
- Data sheets were read as extracted text. Cut-out and plate numbers were matched to features by pattern, not seen on the drawing.
- 3C95 loss at 250 kHz: the frequency exponent comes from 3C96 limits and the flux exponent is assumed.
- **Start-up:** one 85 % pulse at 60 V from zero flux reaches 0.36 T. The set is guaranteed for only 0.32 to 0.33 T at 250 A/m. Limit the first pulses to 95 uVs (soft start), and use current-mode control or a series capacitor against DC offset.
- The clearance rule covers copper to copper. The core touches the masked primary layers and can sit 0.25 mm from secondary copper, so primary to core to secondary is not 0.5 mm.
- Heat excludes loss in the pours, rectifiers and FETs. With h = 8 instead of 13.7 W/m2K the 60 V case is 71 C.
- The fab must confirm 8 layers, all 2 oz, 0.149 mm fill. Window room is 0.39 mm nominal, about 0.13 mm with a +10 % board and smallest core.
- Slot fit on a real core. The board is a test coupon: the lugs' long pours add loop inductance a real rectifier must not have.

## Bench list
1. Print 1:1, fit the core, clip and film; check 3 mm free height below the board (plate is 2.4 mm).
2. L at pins 1-2 (expect 45 to 69 uH), ratio and dots, leakage with 3-4 then 4-5 shorted, 4-wire resistance, P-S capacitance. Trim with film.
3. Saturation: single pulse at 48 V, watch for the current bend after 95 uVs.
4. Low-power run: volt-second balance, ringing on the rectifiers, snubber heat.
5. Full load at 40, 48 and 60 V: efficiency and core and copper temperature after 30 min.

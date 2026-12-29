# When does a winding in the board pay off?

Sweep of 320 buck inductor points (12 to 1 V, 12 to 3.3 V, 24 to 5 V, 48 to 12 V; 1 to 60 A; 0.2 to 3 MHz) and 48 V isolated transformers
(15 to 500 W, 0.1 to 1 MHz). 1,403 board designs on four stocked Ferroxcube cores against about 5,700 stocked inductors, singly or two in parallel.
**All calculated, nothing measured.**

## Rules of thumb

**Inductors: buy one, unless the product must be thin.**

| Situation | Choose |
|---|---|
| 2 MHz and up | Bought. The board never won, and still did not when larger 1 MHz-class (3F4) cores were added to the choice. |
| Bought part may be any height | Bought by default. It loses less at 151 points, the board at 34, and 131 are within 0.25 % of the output power. |
| ... except about 10 to 60 A at 200 to 500 kHz from 12 or 24 V to 3.3 or 5 V | Board can gain 0.2 to 0.9 points, with one or two turns on an E22 or E32 core and 6 layers of 2 oz. It takes 6 to 13 cm2. |
| No room for a part thicker than the core (3.4 to 8 mm above the board) | Board, up to about 700 kHz: it gains 0.2 to 1 point at most points. Level by 1 to 1.5 MHz. |
| Only 4 layers (2 oz outside, 1 oz inside) | Bought. Board loss is about 1.7 times the 6-layer figure; it wins at 10 points at any height and 52 when thin. |
| Cost decides | Bought. At 188 of 278 points a cheaper part loses no more than the board winding, typically at half the price (a board core set with its clamp is 1.70 to 3 USD at 100). |

**Transformers: use the board from about 100 W, or whenever cost matters.**

| Situation | Choose |
|---|---|
| Catalogue planar transformer (Coilcraft PL160, PL300) | Level with the board within about 0.2 points, for 60 to 100 W to 12 V and 60 to 200 W to 24 V. It takes 5 to 8 cm2 against 13 for the board's E32, but costs 10 to 13 USD at 100 against about 3.40. |
| 48 to 12 V at 150 W and up, 300 kHz | Board: 0.65 % loss against 1.9 % for the bought part. |
| Height is free and a custom part is acceptable | Litz wire on a PQ core: 0.4 to 0.75 of the board's loss, 20 mm tall instead of 10, wound to order. |

**Mixing the two**

- Do not use a moulded inductor as the resonant inductor of an LLC. In planarllc (1.8 uH, 7 A rms, no DC) even the best pair would lose about 3 to 4 W against 0.93 W for the board part. Its powder core suits small ripple on a large DC current, not full swing.
- A bought ferrite flat-wire part there would lose somewhere from 0.15 to 1.3 W. Its AC wire loss is not published; measure one before choosing.
- Six layers of 2 oz cost about 0.90 USD more than plain 4 layers for a 57 cm2 board at 100 pieces, so an extra winding is cheap once the stack-up is there. This is a list-price estimate and prototypes differ.

![inductors](pics/inductors.png)
![transformers](pics/transformers.png)

"Only bought" means no board design stayed under 60 K and out of saturation; that part may then be of any size or height.

## planarbuck, looked at again

At 12 V to 3.3 V, 6 A, 2 MHz the best E14 winding on 6 layers loses 0.24 W (0.41 W as built on 4). A bought 0.82 uH ferrite part (SLB1365SR82MTT, 0.89 USD, 6.5 mm tall)
is modelled at 0.05 W, and two 3 mm parts for 0.24 USD at 0.24 W. The board winding does not pay there at any height.

## How far to trust it (`robust.py`)

Verdicts that change out of 320, for any height / same thickness:

| If ... | any height | same thickness |
|---|---|---|
| bought inductors have 2.5 times the AC wire loss assumed (**weakest input**) | 45, towards the board | 77, towards the board |
| ferrite in the board part loses twice as much | 46, towards bought | 36, towards bought |
| board copper resistance is 15 % higher | 28 | 35 |
| powder core loss is doubled, or halved | 9, 8 | 11, 12 |

`check.py` compares the quick model with known results: Vishay's worked example (core 0.232 against 0.248 W, AC copper 0.166 against 0.217 W), planarbuck's solved resistance and inductance
(9.1 against 9.2 mohm, 0.83 uH both), planarllc's inductor (2.69 against 2.63 mohm; 1.61 against 1.81 uH), and the maker's gapped E22 values (within 9 %).
The end-turn factor of 1.06 was fitted to those two boards' resistances.

## Shortcuts

- Bought parts: JLC catalogue of 2026-12-29 (stock 100 or more, 15 known makers), Coilcraft SER29xx, and large Vishay IHLP. DCR is raised by 1.2 for 80 C. Best 1 % of listings are dropped as likely typing errors. Heights come from part numbers; one in five can't be read and those parts sit out the thickness test.
- Powder core and AC wire loss: fitted to Vishay's published IHLP constants and applied to every maker. Ferrite parts: flux from ripple over saturation current, with half the body taken as ferrite.
- Vishay's tables and the core sheets were read as text through a page reader, not checked by eye. E18 and E32 slot sizes are scaled from E14 and E22.
- Board ferrite uses typical curves without DC bias. Bigger ripple's cost in the FETs and capacitors is not counted. Hand fitting of the core is not priced.
- 3F36 plate for E22 assumed at the 3C95 plate's price and stock. At 2 MHz and up only E14 in 3F4 is counted as stocked.
- Transformers: a coarse choice of turns (4:1, 12:3, 2:1, 4:2, 6:3, 12:6), which explains the hump near 60 W. Bought parts: AC wire factor 2 at 300 kHz and core volume are assumed; with 1.2 the 48 to 24 V part beats the board from 100 to 300 W. PL140 is taken as the PL160 core. The catalogue parts have no gap, so an LLC would need a separate magnetising inductor. Litz fill 25 % is assumed.
- Insulation for mains or high voltage is not considered.

## Run

`tools/sourcing/fetch_data.sh` once, then `python3 check.py`, `sweep.py`, `transformer.py`, `robust.py`, `mix.py`, `report.py` (seconds each). `fields.py` (about 5 minutes) only when cores, stack-ups or conductor counts change; its results are kept in `fields.npz`.

## Sources

Prices and stock read 2026-12-29. [Vishay loss tables](https://www.vishay.com/docs/34251/ihlptables.pdf) and [method](https://www.vishay.com/docs/34252/ihlpse.pdf) ·
[Coilcraft planar summary](https://www.coilcraft.com/getmedia/39ae8bbe-16d4-4dc3-8d97-92cf020acd13/planar_summary.pdf), [PL300](https://www.coilcraft.com/en-us/products/transformers/planar-transformers/planar/pl300/), [PL160](https://www.coilcraft.com/en-us/products/transformers/planar-transformers/planar/pl160/), [SER29xx](https://www.coilcraft.com/en-us/products/power/shielded-inductors/high-current-flat-wire/ser/ser29xx/) ·
[E18 sheet](https://sy-dep-epc-lpc.web.cern.ch/components/datasheets/epc-lpc%20(converters)/E18-4-10_PLT18-10-2_(FERROXCUBE).pdf) · [E32 sheet](https://static6.arrow.com/aropdfconversion/82a324b075f727105d95ac3eb7bea70d3c669c54/4279208550405716e32_6_20_r_plt32_20_3.2_r.pdf) ·
[3F36](https://dtsheet.com/doc/1345674/3f36---ferroxcube) · [3F4](https://web.eecs.utk.edu/~dcostine/ECE482/components/magnetics/3f4.pdf) · [PQ cores](https://www.dextermag.com/wp-content/uploads/2017/03/Dexter_EPCOS_PQ__Cores_Accessories_2008_Revised.pdf) ·
board prices: [comparison](https://pcbtools.eu/pcb-price-comparison), [2 oz factor](https://www.atlaspcb.com/blog/heavy-copper-pcb-cost-breakdown-pricing-2oz-5oz/), [layer factor](https://faculty.engineering.asu.edu/ranjram/wp-content/uploads/sites/73/2024/04/2023_COMPEL_Havugimana_cost.pdf)

# Mated connectors fixed to the boards
(R) read on the drawing, (S) from a web page or PDF text, drawing not seen, (L) catalog only, (C) calculated, (G) guessed. Nothing measured.

**Verdict: no true plug-and-socket passes. Keep face contact.** The one useful find is a **battery connector**: a 3-way spring block pressing on a flat pad card. It works like the pins, so judge it with the leaf-spring results. It is not a clear win yet.

## Why plugs fail
1. **Float too small:** best found +/-0.8 mm (JAE DW11), most +/-0.5, against +/-1.0.
2. **Corner.** Sliding in allows about 1 mm of plug depth. Lowering fails too: each side has a male and a female half, so one always meets its partner from the wrong side. Only an upright blade in a fork open at **front, top and bottom** works; I found no such part.
3. **Cycles:** two coplanar LED types are rated just 10 (S).

**Does a floating mount rescue a cheap type?** Only half. Wires, a flex or a loose pocket with 2.5 mm of slack and a funnel cures sideways, height and tilt, but not the corner. Once it is on wires, a hand-plugged jumper is simpler.

## 1. Best candidate: battery connector plus pad card
| | **G-Switch GT-BTP25003-0600A-002A**, [C22464779](https://www.lcsc.com/datasheet/C22464779.pdf) | **Hanbo BAT-03P30H54W**, [C56124462](https://www.lcsc.com/datasheet/C56124462.pdf) |
|---|---|---|
| Stock, price (L) | 827, $0.27 (same drawing: JMEconn [C55080645](https://www.lcsc.com/datasheet/C55080645.pdf), 810, $0.25) | 800, $0.07 |
| Park, now $2.10: 4 parts (C) + 4 cards (G) | **$1.75 to 2.25** | **$0.80 to 1.20** |
| Size, pitch (R) | 7.5 x 4.3 x 6.0, 2.5 mm | 9.0 x 3.5 x 5.4, 3.0 mm |
| Current (R) | 2.0 A, heating not given; under the 2.25 A fault | **not given** |
| Voltage (R) | **12 V rated**, 500 V test | not given |
| Resistance, cycles (R) | 30 mOhm max, 3,000 | not given |
| Sideways +/-1.0 (C) | just passes: bridges two pads at 1.0 | passes, to 1.35 |
| Height +/-0.8 (C) | pass, 6 mm tall pad | pass, same |
| Depth 1.4 (R) | **marginal:** 1.85 +/-0.25 free, 0.50 working: 1.35 | **marginal:** 1.92 +/-0.15 to 0.65: 1.27 |
| Tilt 1 deg (G) | pass | pass |

- **Target:** small upright gold-plated board, three pads. Today's brass blocks are too wide.
- **Corner:** works lowered straight down; the nose slopes both ways. Slid sideways, open leaves can snag and bend (G).
- **Open side:** dead through detect, as now; leaves bare but recessed.
- **Board:** new side layout, parts underneath, contacts 8 to 9 mm above the table instead of 15.4.
- **Print:** lower windows, about 10 wide x 7 tall, sloped edges.
- **Soldering:** 8 pieces a park instead of 24, but 3 to 4 joints each, and cards need a jig.
- **Strongest reason to refuse:** no more travel than today's pin (if that has its 2.0 mm), a 12 V rating, and easier to bend.

## 2. Rejected
| Option | Why |
|---|---|
| [Hirose DF59S](https://www.futureelectronics.com/ftm/intelligent-lighting/hirose-electric-df59s-and-df59sn-connectors) | +/-0.5, height +/-0.2, 10 cycles (S) |
| [Kyocera 9159](https://www.farnell.com/datasheets/3982045.pdf) | 10 cycles, 0.5 max gap (S) |
| [JST LEL](https://www.jst.co.uk/downloads/series/eLEL_(12-09-21).pdf), [LEB](https://www.mouser.com/datasheet/2/564/eLEB-3477438.pdf) | 1.6 / 3 A; misalignment amount and cycles not given (S) |
| [TE 1954289](https://www.te.com.cn/chn-zh/product-1954289-1.datasheet.pdf), genderless | slides in; 3.9 mm tall; misalignment not found (S) |
| [JAE AX03](https://www.mouser.lt/pdfDocs/JaeAX03Catalog.pdf) | +/-0.5, 0.5 A a pin, 100 cycles (S) |
| [JAE DW11](https://www.mouser.in/new/jae-electronics/jae-dw11-power-connectors/) | +/-0.8 (S); needs a link board (G) |
| [Hirose FX31](https://www.hirose.com/en/product/series/FX31), FX23/26 | FX31 +/-0.5, 20 mm stack (S); others mostly $2 to 5 each (L) |
| [Yokowo two-way blade](https://eepower.com/new-industry-products/yokowo-introduces-two-piece-battery-connector-featuring-two-way-insertion-capability/) | not open at the bottom too (G); 12 V, 19 mm (S) |
| Docking, drawer | no small one found; not searched deeply |
| Card edge, tongue | long slide; gendered |
| [Fuse clips C3130](https://www.lcsc.com/datasheet/C3130.pdf) and brass rod below | takes +/-1 mm (G), but up to 3 kgf a fuse (R) lifts tiles; five clips need 43 mm |
| [Blade clip T506](https://www.lcsc.com/datasheet/C41355741.pdf) | blade enters from one end only (R) |
| USB-C, micro | deep slide, little give (G); invites phones onto 20 V |

## 3. Bench test
Five of each, pressed on gold-plated scrap board. Measure drop at 1.5 A at 0.3, 0.8 and 1.35 mm compression, and leaf temperature at 2.25 A for 10 minutes. Then drag the pad sideways 100 times under full compression. Pass: under 75 mV a contact, no bent leaf. One bent leaf: keep the pins.

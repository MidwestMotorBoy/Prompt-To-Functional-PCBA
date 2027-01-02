# leaf: springs that press on a plate
R = read, C = calculated, G = guessed. Nothing measured.

**Verdict: keep the pogo pins.** Right-angle phone-battery connectors have the right shape and mate at corners, but their depth window is 0.4 to 1.0 mm against 1.4 wanted; the pin has 2.0 mm of travel. None wins on both tolerance and price.

## 1. Best three
| | A. AVX 9155-500 3-way, 009155003541006 | B. G-Switch GT-BTP25003-0600A-002A, C22464779 | C. Hand-made leaf, phosphor bronze strip 4 x 0.15 mm |
|---|---|---|---|
| Stock | 5,907 DigiKey, singles (R) | 827 LCSC (R) | exact strip not found |
| Price a park, 12 blocks included | $5.7 (C) | $2.5 (C) | $1.2 to 1.5 (G) |
| Size, mm | 2.5 pitch, 4.0 tall, nose 2.2 off board (R) | 7.5 x 4.3 x 6.0, nose 4.4 rising to 5.2 (R) | hangs 9 to 10, 5 pitch |
| Current | 3 A (R) | 2 A (R) | over 3 A (G) |
| Resistance | not given | 30 mOhm max (R) | 12 to 32 mOhm (G) |
| Cycles | 5,000 (R) | 3,000 (R) | unknown |
| Force | 40 to 140 g (R) | not given | 1.0 N at 2 mm (C) |
| **x** +/-1.0 | just passes | just passes | pass, +/-2.2 |
| **Height** +/-0.8 | pass, plate 3.5 mm or taller | same | pass |
| **Depth** 1.4 | **fail: 1.0** (R) | **unproven**: 1.35 free to "working position" (R) | pass, about 2 (C) |
| **Tilt** 1 deg | pass (G) | pass (G) | pass (G) |

- **A, doubt:** its window just equals the +/-0.5 RSS stack; 0.3 to 0.7 % of contacts fall outside (C), meaning light force or bottoming, not always an open.
- **B, doubt:** two sister parts print a **0.4 mm window** (C41378738, 3 A, 10,000 cycles; HOAUC C54917119). On that, 23 % fall outside (C). B is also rated 12 V (tested at 500 V).
- **Cheapest of this type:** Hanbo C56124462, $0.07, 800 in stock, about $1.4 a park. Drawing gives no current, resistance or cycles: trial only.
- **C, doubt:** 228 hand-bent springs for 19 parks; 610 MPa at 2 mm is near the limit, so a hard shove bends it; bare bronze tarnishes and HERE carries too little current to clean it.

**All three**
- **Corner:** works, face contact about 1 mm deep. Lowered straight down, the curved nose rides up the plate. Slid sideways, its square edge can snag; a round pin does not.
- **Genderless:** springs right, plates left.
- **Open:** as safe as now; the side stays dead.
- **A and B weaken shift protection:** the nose reaches the next plate about 1.25 mm off.
- **Board:** parts underneath; plates are today's C53311270 stood on end (2 mm face, 10 tall). B's tab grows about 1 mm a side.
- **Print:** windows move down, about 5 mm tall (C: 10).
- **Soldering:** A, B: 4 parts and 12 standing blocks a park, easier than now. C: worse.

**Wide plates:** at 5 mm pitch, 4.5 mm plates allow +/-2.25 mm in x. Height needs 3.5 mm of plate, since the nose swings 0.8. Plates do nothing for depth, the axis that fails.

## 2. Rejected
| Part | Why |
|---|---|
| AVX 9155-300, -700, -800, -900 | range 0.5 to 1.0 mm; -900 needs 250 to 390 g (R) |
| Harwin S1921 to S1991, side press | 7 to 14 A, range 0.25 to 0.7 mm (R) |
| Hanbo side clip C55652112 | 1 A, 80 mOhm, 0.35 mm (R) |
| AAA leaf C5457107 | 17 N at 1.2 mm (C) |
| Split leaf C5457108 | overstressed past 0.9 mm (C) |
| AAA coil C5371799 | ample travel; coil 80 to 330 mOhm (C), $3.5 a park |
| Blade and fork | needs a loose link (G) |
| SIM-style, antenna springs | press up and down (G) |

## 3. Bench test
Buy a few A, B and pins. Press each on a standing block with calipers; log voltage at 1.5 A every 0.1 mm, touch to stop. Repeat after 100 joins and 50 sideways slides. **Pass: under 75 mV over 1.4 mm, lasting bend under 0.1 mm.** If B fails, this family is closed.

Gaps: web-fetch limit ran out; AVX and Harwin sheets read as extracted text, not drawings.

Sources: [A](https://www.mouser.com/datasheet/2/40/RightAngle2_5mmPitch_9155_500-845733.pdf), [AVX ranges](https://www.kyocera-avx.com/docs/marketing/interconnect/Battery-Selector-Guide.pdf), [A price](https://www.digikey.ca/en/products/detail/kyocera-avx/009155003541006/2000993), [B](https://www.lcsc.com/datasheet/C22464779.pdf), [sister](https://www.lcsc.com/datasheet/C41378738.pdf), [HOAUC](https://www.lcsc.com/datasheet/C54917119.pdf), [Hanbo](https://www.lcsc.com/datasheet/C56124462.pdf), [Harwin](https://www.harwin.com/products/S1991-46R)

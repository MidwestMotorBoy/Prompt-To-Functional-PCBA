# Tolerance of a tile joint
Calculated, nothing measured. Limits are taken as 3 sigma. **Good** = well-tuned printer, sizes compensated. **Poor** = print errors about 2x larger, still inside the usual ±0.5 mm. Figures below are good / poor.

**Verdict:** sideways the present design has room. Its weak spots are pin travel, height at the block, and print shrinkage. With a true 2.0 mm of travel it works on good prints. With 1.4 mm it is set too deep.

## Inputs
- **JLCPCB (read):** [thickness ±10 %, routed edge ±0.2 (precision ±0.1), plated hole +0.13/-0.08, hole position ±0.075](https://jlcpcb.com/capabilities/pcb-capabilities). Warp: [IPC 0.75 %, "routinely" ≤0.5 %](https://jlcpcb.com/blog/pcb-warpage-control); no guarantee found.
- **Print (read):** [desktop ±0.5 mm](https://www.hubs.com/knowledge-base/dimensional-accuracy-3d-printed-parts/); one [Bambu X1C PLA test](https://iris.unitn.it/retrieve/aaecc8a0-0420-472b-9a40-4d43d7df5e0b/Material%20Design%20%20%20Processing%20Communications%20-%202026%20-%20Gebre%20-%20Influence%20of%20Geometry%20and%20Size%20on%20Precision%20and%20Accuracy%20in.pdf) came within 0.04 mm at 75 to 94 mm. Shrinkage: [PLA 0.3 to 0.5 %](https://xometry.pro/en/articles/3d-printing-tolerances/), [PETG about 0.6 %](https://www.3dsourced.com/guides/3d-print-shrinkage-pla-abs-petg/).
- **Screws:** 3.2 mm hole, [thread 2.874 to 2.980](https://amesweb.info/Screws/metric-external-thread-dimensions-chart.aspx): about ±0.135 play.
- **Pin drawing, p. 5:** length 6.5 ±0.1, tip 0.90 ±0.03, 100 ±20 g "at working height". Working height and full travel are **not given**; 2.0 mm is only the exposed plunger.
- **Block drawing:** 10 and 2 mm ±0.10, edge radius 0.2.
- **Guessed:** hand soldering ±0.15 to 0.20 mm and 1.5 to 2°, base warp and rocking ±0.25, bump play ±0.3.

## Spread between mating contacts, and what a replacement must take
| | Good 95 / 99.7 % | Poor 95 / 99.7 % | All at limit (good) | Main causes (share of variance) | Face-pressing | Plug, or link from below |
|---|---|---|---|---|---|---|
| Sideways | ±0.45 / 0.66 | ±0.55 / 0.83 | ±2.3 | bump play 47 %, screw play 23 % | ±1.0 | lead-in **and** float ±1.0 |
| Height | ±0.41 / 0.63 | ±0.61 / 0.93 | ±1.9 | board bow 38 %, base warp 35 % | ±0.95 | ±0.95 |
| Depth | ±0.38 / 0.56 | ±0.50 / 0.75 | ±1.8 | face gap 35 %, screw play 25 %, hand placement 19 % | 1.5 mm **working** travel (1.2 if prints are good) | ±0.75 |
| Tilt, plan | 1.7 / 2.5° | 1.7 / 2.5° | – | hand soldering 98 % | 2.5° (0.5° machine-placed) | 2° |
| Tilt, up/down | 1.3 / 2.0° | 1.4 / 2.1° | – | hand soldering 58 %, bow 38 % | 2° (1.6° machine-placed) | 2° |

- **Floating or cabled:** 2.5 mm slack every way covers all limits at once.
- A rigid plug without float fails.
- **Grid, correction to tol.py:** row drift does not add sideways. Bumps cap it at their play; the excess becomes face gap. At 99.7 % that is 0 / 0.5 mm extra, or 0.3 mm with PLA and PETG tiles mixed.
- With ±0.5 bump play, sideways becomes ±0.82 / 0.95.
- Tilt is about 2°, not 0.3°.

## Present pins and blocks
Chance per contact; net (both parallel contacts); joint; 19-tile set (29 joints).
- **Lost:** good 0.01; <0.001; 0.02; **0.5 %**. Poor 0.7; 0.13; 1.3; **31 %**. Nearly all from height, and mostly the single signal contacts, which leave a side dark.
- **Bottoms out, 2.0 travel:** good 0. Poor 0.001; 0; 0.004; 0.1 %.
- **Bottoms out, 1.4 travel:** good 0.9; 0.2; 3.6; **67 %**. Poor 3; 1.5; 8; **92 %**. This holds faces apart or loads the solder.
- **Tip partly off the block:** good 5; 0.03; 14; 99 %. Poor 15; 1.5; 33; 100 %. It still conducts. The tip's lower rim is only 0.35 mm above the block's bottom.
- **Uncompensated shrinkage is worse,** because the board does not shrink. At 0.3 % every pin sits 0.3 mm deeper, and 24 % of contacts bottom at 1.4 travel. At 0.6 %, 79 % do (1 % even at 2.0), and screw posts sit 0.22 mm off their holes, more than the play.

## Cheap changes, best first
1. **Measure the pin's full travel. Scale the print** to 101.6 ±0.2 mm, one material per set.
2. **If travel is 1.4:** set contacts 0.2 to 0.3 mm less deep. At 0.3, bottoming falls from 0.9 to 0.001 % of contacts (poor: 4 to 0.15 %), but poor-print losses double to 1.3 %.
3. **Contact face 3 mm tall and 3 mm wide, tip at mid-height:** poor-print losses fall from 0.7 to 0.01 %. Needs a new part and a higher window. Raising the pin 0.2 mm alone cuts partly-off from 5.4 to 0.8 % (good). A wider block does nothing.
4. **Ribs clamping the tab from both sides at the contacts:** height ±0.62 to ±0.49.
5. **Soldering jig with end stops:** plan tilt 2.5 to 0.9°, depth ±0.56 to ±0.50.
6. **Locating key at the contacts:** sideways ±0.71 to ±0.60, depth ±0.56 to ±0.49. Use a drilled hole; the routed edge is no better than the screws (judged, not simulated).
7. **Oval holes alone make it worse** (depth ±0.77). They help only with a key, or to absorb shrinkage.

**Weakest points:** bump play, base warp and soldering errors are guesses, and set figures rest on 60 random grids. Measure ten printed tiles first.

Scripts: `/tmp/con/tolerance/mc.py`, `/tmp/con/tolerance/extras.py` (26 s, 12 s).

## Better alignment, rev N contacts (2027-01-01, `scripts/tolerance/align.py`)
One joint, 99.7 %, good / poor print. Cone bumps and how well they hold height are guesses.

| | Sideways | Height | Depth |
|---|---|---|---|
| Now | 0.69 / 0.91 | 0.62 / 0.93 | 0.53 / 0.74 |
| Cone-shaped bumps that also hold height | 0.54 / 0.80 | 0.52 / 0.62 | same |
| Board on close pegs near the contacts | 0.59 / 0.75 | same | 0.45 / 0.65 |
| Ribs holding the board edge at the contacts | same | 0.50 / 0.85 | same |
| All three | 0.43 / 0.62 | 0.37 / 0.49 | 0.45 / 0.65 |

Contacts lost with gold cards are already 0.005 % or less on a poor print. Bumps with almost no play push tiles apart in a large poorly printed set (extra gap 0.6 mm), so size-match the prints first.

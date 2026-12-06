# Monolith: board facts for placement

Board: 43 x 74 mm, 6 copper layers (F, In1 GND, In2 signals + PACK_P pour, In3 signals + 3V3, In4 GND, B 2 oz).
x grows right, y grows down (north = smaller y). Two USB-C ports at the top edge: J501 (Port 2, left) and J401
(Port 1, right). Pack wire pads at the bottom (J108 PACK-, J112 PACK+), J113 the PACK_P load pad at the right edge.

## Fixed (never move; `place/rules/monolith.json` "fixed")

J, H, TP, SW and TH parts; U301 (radio module with its antenna keep-out); the stage inductors L401, L501; the
bottom-side capacitors C208 to C213, C421, C456, C521, C556. About 245 parts are movable.

## Blocks and where they went on the best placement (examples/team-b/moves.txt)

| Block | Key parts | Best placement (origin) | Template |
|---|---|---|---|
| Port 1 PD chip | U401 under J401; U405 (CC/VBUS protection) between J401's CC pads and U401; C406 (4.7 uF) east of VBUS pad 23 | U401 (105.60, 80.30) | (105.09, 79.94) |
| Port 1 5 V buck | U404, L402, C446 (first cap), C444 in the north-east corner beside J401 | U404 (117.25, 68.90) r90, L402 (117.78, 73.90) | middle of the board (102.9, 111.1): `FAR` |
| Port 1 stage | Q401 (port leg), Q402 (battery leg) south of L401; C430 across Q401, C438 across Q402; R424 between U401 pad 20 and the input caps; R427 between Q402 and J113 | Q401 (109.56, 99.83), Q402 (114.10, 99.85) | same |
| Port 1 charger | U403 south of the stage, gate-drive pins 19 to 28 facing the FETs | U403 (111.40, 108.00) | (111.44, 110.44) |
| Port 2 | the same blocks shifted by (-23.02577, +0.006368) (`twin`), except the 5 V buck (north-west corner: U504 (83.90, 67.20) r270, L502 (83.85, 73.68)), U501 (91.50, 81.70), R524, R527 (centre, 96.87, 104.91) | | U504 at (87.4, 118.3): `FAR` |
| Pack side | Q102, Q101 side by side (back-to-back FETs), F102 at J112, RS101 at J108, gauge U101 with its filters, protector U102 beside the gauge | Q102 (97.46, 118.74), Q101 (104.93, 118.74), U101 (101.50, 126.90) | similar |
| 3V3 buck | U204, L201, C206 across VIN / PGND in the free west area | U204 (84.50, 118.60) | (82.36, 129.34): C206 `HOTCAP` |
| 9 V gate-drive supplies | U406 / U506 and their parts, on the bottom side (the top spots were full) | 18 parts flipped (B) | top |

Keep free: the middle area between the two chargers (about x 96.5..103.5, y 102.8..113.0, only R527 there) and the
via fields between the blocks (about x 98.6..101.4 at y 83.8..87.8 on top, x 99.6..103.4 at y 113.0..115.2).

## Hot loops (constraints `hot_loops`)

HL_3V3 (C206 across U204 VIN/PGND), Port 1/2 HL_5V (C446/C546 across U404/U504 VIN pad 3 and GND pad 4; the
capacitor may return to GND pad 1 or 4), HL_IN (C430/C530 across Q401/Q501 pads 2-4 and 5-7), HL_OUT (C438/C538 across
Q402/Q502). Best placement sum before routing 5.54 nH; template 6.75 nH (scorecard).

## Copper recipe caveat

The kit's copper recipe (`board.sh`: planner P, `constraints_plan.json`, PLAN_OPTS) was tuned on the template's
part spots. On the best placement it left PP5V open at U401 and U501 and VBUS pad 32 loose (see `evidence.md`), while
the shared scorecard's planner joined every path. What joined everything on the best placement: PLAN_C = the scoring
constraints (`$BOARD_CONSTRAINTS`) and PLAN_OPTS without `--pinesc=1 --pinesc_refs=U501 --pinesc_near=1`
(0.905 W, power_open only GND at J301/J302, DRC 0, nothing loose). When you move the 5 V bucks, run `L loose` and read
`power_open` after the first `L place`; if PP5V opens, fix the copper plan before blaming the placement.

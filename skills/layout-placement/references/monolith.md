# Monolith: board facts and worked examples

The board the skills were learned on. Read this file when the board is Monolith, or to see how a step of the general
method was answered on a real board. Part refs, net names, coordinates, layer roles and numbers here belong to
Monolith only.

Board: 43 x 74 mm, 6 copper layers (F, In1 GND, In2 signals + PACK_P pour, In3 signals + 3V3, In4 GND, B 2 oz).
x grows right, y grows down (north = smaller y); the outline runs x 78.4 to 121.6, y 62.8 to 137.2 with a notch
between the two USB-C tabs at the top. 289 parts: 44 fixed, 245 to place.

Two board packs: `monolith-clean` (clean start: only the fixed parts on the board, `LAYOUT_BOARD=monolith-clean`)
and `monolith` (start board = an earlier complete hand placement, for adjusting it).

## Fixed (never move; `tools/layout/boards/monolith/place_rules.json` "fixed")

The mechanics fix these: the enclosure, the cells and the wiring decide where they are.

| Part | Where (origin, mm) | What |
|---|---|---|
| J401, J501 | (106.50, 62.82), (93.50, 62.82) | USB-C connectors, Port 1 right, Port 2 left, at the top edge |
| L401, L501 | (111.81, 92.61), (88.78, 92.61) | the two stage inductors; the enclosure cup has their pockets |
| J112, J108 | (113.03, 135.73), (86.97, 135.73) | pack wire pads at the bottom edge: PACK+ right, PACK- left |
| J113 | (119.43, 108.97) | PACK_P load pad at the right edge |
| J109 to J111, J114 to J120 | top corners and bottom edge | cell tap and wire pads |
| U301, J301, J302, TP301 | (116.32, 122.58) and round it | radio module with its antenna keep-out (bottom right), debug pads |
| C208 to C213 | bottom side, x 97.5 to 104.2, y 105.2 and 109.8 | PACK_P bulk capacitors, back side |
| C421, C456, C521, C556 | bottom side, y 96.0, x 118.5 / 104.6 / 95.5 / 81.6 | stage input capacitors, back side |
| TH401, TH501, TH101, TH104 | (111.82, 97.31), (88.80, 97.31); bottom (84.5, 112.5), (115.5, 112.5) | thermistors |
| H101 to H104 | (91.4 / 108.6, 73.5 / 127.5) | mounting holes |
| TP106, TP109, TP113, TP412, TP512 | see the start picture | test points |

Port 2's connector is 13.00 mm left of Port 1's; Port 2's inductor is 23.03 mm left of Port 1's. The `twin` default
offset is the inductor offset (-23.02577, +0.006368). Parts that belong to a connector need the connector's offset
(`twin REFS -13 0`), or their own line.

**Top side only** (rules `top_only`): every one of the 245 parts you place goes on the top side. The bottom holds
only the fixed back-side parts above. The area is there: the 245 courtyards add up to 1441 mm2, the top has about
2350 mm2 free of fixed parts, and an earlier hand placement fitted all of them on top. That is an average of 60 %
on top of the courtyards, so spend the allowance on the power stages and the fine-pitch chips and pack the
small-signal rows tight.

Bottom-side keep-outs (cell rails, wire tails, gap fillers) and the antenna keep-outs are in the start picture;
`OFFBOARD` / `KEEPOUT` lines name a part that hits one.

## Power paths (trace them with `L parts <run> REF`; currents in `$BOARD_CONSTRAINTS` nets)

- Each port: USB-C connector (VBUS) -> PD controller U401 / U501 (its PPHV switch) -> input shunt R424 / R524 ->
  input capacitors -> four-switch stage Q401, L401, Q402 (Q501, L501, Q502) -> battery shunt R427 / R527 -> PACK_P.
  Charger controller U403 / U503 drives the stage and reads both shunts (Kelvin pairs in `kelvin`).
- Pack side: PACK_P -> protection FETs Q102 / Q101 (back to back, FET_MID between them) -> fuse F102 -> PACK+ pad
  J112; return through sense shunt RS101 to PACK- pad J108. Gauge U101, protector U102.
- Small bucks from PACK_P: U404 / L402 and U504 / L502 make PP5V for each PD controller (it feeds VBUS out);
  U204 / L201 makes 3V3. U406 / U506 make the 9 V gate-drive supply of each stage.

## Hot loops (constraints `hot_loops`)

HL_3V3 (C206 across U204 VIN / PGND), Port 1/2 HL_5V (C446 / C546 across U404 / U504 VIN pad 3 and GND pad 4; the
capacitor may return to GND pad 1 or 4), HL_IN (C430 / C530 across Q401 / Q501 pads 2-4 and 5-7), HL_OUT (C438 / C538
across Q402 / Q502). Known sums before routing: 6.75 nH on the earlier hand placement, 5.54 nH on the best placement
so far. Tier 1 limit per loop: `gate.json` after a `--hot` grade.

## Copper recipe caveat

The kit's copper recipe (`board.sh`: planner P, `constraints_plan.json`, PLAN_OPTS, the `BUS4 --box` round the pack
switch) was tuned on one placement. On a new floorplan run `L loose` and read `power_open` after the first `L place`.
If a supply stays open at a chip, change the recipe in `plan.env` (order: layout-power-and-routing step 2) before
blaming the placement, and set the `BUS4 --box` to the rectangle that holds your pack FETs, fuse and shunt.

## Macro picture

Cell wires and pack pads at the bottom edge, the two USB-C ports at the top: power runs bottom to top (charging)
and top to bottom (discharge) through each port's stage. Port 1 and Port 2 are the parallel circuits: placed as a
shifted copy (stages) and a mirror-like copy (PD and buck blocks), not side by side in the same arrangement.

## Placement lessons tied to Monolith's parts

- **CC / SBU protector of each port** (U405, U505: small QFN with drilled thermal vias, between connector and PD
  chip): CC1, CC2, C_CC1, C_CC2, SBU and VBIAS leave it on F.Cu through 0.25 mm gaps. Keep 1 mm free on the two
  sides those pins leave by, keep the planner's PP5V and VBUS copper and your own VBUS vias out of those gaps, stand
  its capacitors on the far side of the pins they serve. A protector 3 mm in front of the PD chip's pin row (U505 on
  the seventh-sonnet bench board, Port 2 cluster copied at the stage offset although J501 is only 13 mm from J401)
  left Port 2 CC and I2CC_SCL open after every pass.
- **PD chip small supply pins**: PP5V pin 34 and the second VBUS pin 32 of U401 / U501 are joined by the plan's late
  joins. Stand C407 / C507 straight in front of pin 34 with its PP5V pad toward it; leave a 0.9 mm gap in front of
  pin 32.
- **Fixed back-side capacitors under the pack-leg FETs** (C421, C521): with the FET's ground pins over their
  non-ground pads the loop measured 0.97 nH; moved 1.4 mm, 0.79 nH (`HOTVIA`).
- **5 V buck first capacitor** (C446 / C546 on U404 / U504 pins 3 and 4): centred 0.76 / 0.68 nH, off by 0.5 mm
  0.88 / 0.74 nH.
- **Block trial routes**: `L block` on the tenth bench board named the same charger and PD-chip pins three real
  routes left open; a `SPREAD` in front of Port 2's chip edge cleared its three opens, single-part `FIX` nudges on
  the full board gave 10 opens against 6 to 10 before.
- **`L joins` on the planned board**: on the third bench run both placements passed bare and the first routes left
  10 to 17 connections open; the planned-board check named them (`SHUTIN` for three nets at a CC protector, `BOXED`
  for the rest). On the fourth run the dry runs named four nets at fine-pitch pins of the PD chips and the gauge
  filter that the routes then left open one at a time, each costing a route.
- **Loss per net**: spread between bench boards, by placement alone: fuse to charge FET 0.07 to 0.15 W, PD chip to
  input shunt 0.003 to 0.08 W, shunt to FET 0.005 to 0.05 W, connector to PD chip 0.04 to 0.11 W; the marked nets
  of one board added up to 0.2 to 0.4 W, more than routing costs.

## Run times on Monolith (busy 4-core machine)

`L place` 2-3 min; `L joins` 4 min; `L sites` 1 min (`--trial` +2 min); `L hot` 1 min for the seven loops; trial
route 15 to 25 min; full route of a clean-start placement 50 min to 2 h 10 min (tenth run: 131 and about 125 min
from nothing, about 2 h with `--keep` after a copper change); `L clean` 2-6 min; `L grade --hot` 23 to 45 min.
Stage 0 took 30-45 min, placement 1-2 h.

## Copper and routing on Monolith

- Stack: F, In1 GND, In2 signals + PACK_P pour, In3 signals + 3V3, In4 GND (plus a PACK_P copy), B 2 oz with a soft
  GND fill. Signals route on F, In2, In3, B; In1 / In4 are reached by via only.
- `POWER_OPEN_OK=GND 3V3`: GND at J301, J302, U404 lands on the planes by via in pass 2; `3V3: [L201]` is a known
  scorecard false alarm (the router rejoins 3V3 sheet pieces on In3 with thin tracks the loss raster misses).
- Soft-pour price `--softpen=PACK_P:2:1.0` (routed loss 1.27 to 1.14 W; at 2.0 one I2C net stays open in every
  pass); improve step prices the In2 pack sheet at 6 per cell.
- `LOSS rt` cut figure after the improve step: 0.11 to 0.13 W of about 0.9 W planned, most of it via holes in the
  pack sheet; the planner leaves PP5V to a router join (0.05 to 0.09 W).
- The 5 V bucks' switch nodes carry no declared current: pour them by hand between switch pins and inductor pad.
  Connector VBUS pad pairs: join on B.Cu by hand before routing, else the power pass goes through the CC channel.
- Recipe order on a new floorplan: the default; without the `--pinesc*` options when a 5 V buck or PD chip moved;
  a copy of `constraints_plan.json` with only its PP5V / VBUS overrides deleted. `PLAN_C=$BOARD_CONSTRAINTS` alone
  pours 20 mm PPHV corridors to the chargers' sense pins. Set `BUS4 --box` round the pack FETs, fuse and shunt.
- Tenth bench run: the planner left CELL_N open between RS101 and J108; the router closed 10 A with a 0.15 mm
  track (+0.23 W); a hand sheet on three layers took it back.

## Grading on Monolith

Seven hot loops (`HOT_LOOPS`), seven coupling switch groups. Rubric scales were set on it: Ringing
`20 - 5 (nH - 5.5)`, Losses `15 - 15 (W - 1.1)`. Thermal reads a peak rise of about 295 K on every board (the full
15.8 W on a bare board): it hardly separates boards. Placement checklist anchors: `skills/layout-verify-and-grade/
references/placement-checklist.md` (pairs in `tools/layout/boards/monolith/grade_pairs.json`). Graded examples: team B
5.56 nH, team E 6.77 nH; routed loss 0.84 to 1.46 W across the December bench boards.

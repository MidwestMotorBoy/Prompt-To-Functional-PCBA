# Evidence behind the placement rules

Sources: team reports on branches `layout-team-B`, `layout-team-D`, `layout-team-E`, `layout-team-F`
(`docs/layout-teams/<X>/REPORT.md`, `SKILL-NOTES.md`, `WORKER-GUIDE.md`, `LOG.md`), grading
`/mnt/project-files/layout-grading/REPORT.md`, and this kit's own runs (2026-12-06). The files named as sources are in the full repository, its team branches or the owner's project files; a bench
checkout carries none of them and nothing here needs them: the rule and its number are on this page.

## Floorplan

| Rule | Evidence |
|---|---|
| Mirrored ports, each 5 V buck beside its connector / PD chip | Placement graded by eye: B 14/15 (mirrored, bucks at connectors), A 13, D 11, F 11 (one buck in the middle), E 10 (hand bucks: Port 2 buck 55 mm from J501), C 8 (grading REPORT). The kit's check fails E's and the template's bucks (`FAR` 27.3 and 34.5 mm) and passes B's (2.8 and 1.7 mm). |
| PD chip right under its connector | "Every routed team kept each PD chip right under its USB-C connector"; the seed 9 placement failed with the Port 2 PD chip far from its connector (grading REPORT, placement line). |
| Power parts first, pad to pad | B: FETs at the inductor pads and the first capacitor across the FET pads before any signal part; every loop came out below the hand board's and stayed there: 5.54 nH vs 6.75 nH (B REPORT, phase 1). |
| Shunt feeding the input capacitor column; pack FET output facing the pack connector | D lead's decisions that paid off (D SKILL-NOTES, placement). |
| Port 2 = Port 1 shifted | B: Port 2 stage and charger as Port 1's twins at (-23.02577, +0.006368); twin sets differ in four parts, each for a named cause (B REPORT 3, SKILL-NOTES 2.3). |
| Top side only (owner's rule, 2026-12-07; before it, small-signal blocks were allowed on the bottom) | Two clean-start runs each put about 50 parts on the bottom, stage and buck output capacitors among them; the owner ruled that every movable part goes on top. Earlier evidence against the bottom side, B: U502 and its pull-ups on the bottom sat in the planner's B.Cu VBUS pour: 18 blocked edges at U501; the second-level protector on the bottom walled the TS1 path (B REPORT, what did not work). |

## Inside a block, fine pitch

| Rule | Evidence |
|---|---|
| Two-pad part in front of a pin row only on those pins' nets | E note 7: REGN capacitor 0.6 mm over SW1/HIDRV1/BTST1/LODRV1 trapped all four; moved 1.7 mm and turned, all charger knots of both ports closed. |
| Pull-up rows 2.5 mm from the pin row | E note 8: four pull-ups 1.5 mm under the PD chip leave room for two vias; the row needs four. |
| Keep the chip-to-capacitor channel for vias | E note 9: a VBUS track along that channel shut every CC via site; laid 0.9 mm further up, CC2 closed. |
| Own via spot per leaving net and per GND/3V3 pad | F SKILL-NOTES: one placement round was enough once the brief carried these as rules. |
| Shunts upright beside QFN pins | D traps: a shunt lying across the south pins of a QFN walls three signal pins. |
| Escape yards walled by small parts | B: U501 16 -> 5 blocked edges, U401 16 -> 7 (B REPORT, what worked 3; `place/yard.py` is B's yard_check). |
| Standing capacitors over a pin row | B: CC/VBUS capacitors standing 0.3 to 0.5 mm over the pads they serve leave no channel for VBUS copper along the row. |
| Smallest move of one small part per blocked edge | B round 4: 31 small parts moved 2 mm at most, blocked edges 31 -> 19 (B REPORT, rounds). |

## Traps

| Trap | Evidence |
|---|---|
| Hot-loop cost is not the planner | B: C446 0.27 mm off its spot passed every placer test; the planner's return pour had no room for vias: GND at U404 open, HL_5V "no closed loop". |
| Return pad over another net's bottom pad | D traps: U404 round 1, loop did not close, GND pin read open. |
| `power_open` empty is not enough | B: Port 1's 5 A VBUS pad 23 was off the copper on r1 and r2 with nothing flagged; `loose.py` prints such pads. |
| More planner escape room | B: `--escape=0.8` 58 -> 40 blocked on r1 but PP5V opened at U401. |
| Do not round coordinates | B: rounding to 5 decimals moved pads by 2 nm and changed the planned copper. |
| Run-to-run noise | B: loss differs in the 4th decimal on identical inputs; two routes of one copper board differ by about 4 connections. |

## This kit's runs (reproduction of the best placement)

- Team B's best placement as a moves file (`examples/team-b/moves.txt` of the `monolith` pack, in the full
  repository only) -> `eplace.py`: B's `best_placement.json` to 1e-6 mm (244 parts, 18 flipped, 33 Port 2
  parts as `twin` lines). KiCad (`place/apply.py`) puts every courtyard where `plib.py` computes it (0 mismatches).
- Check: `PLACECHECK fail 0 warn 59`; template `fail 4 warn 87`; E's moves `fail 4 warn 64`.
- Shared scorecard on the applied board (`score_board.sh --no-hot --route=0`, 6.6 min): loss 1.124 W, power_open only
  GND at J301/J302, DRC 0, blocked edges 21 of 436, the same as B's own screen of r5 (`runs/p2a-r5src`: 1.124 W, 21
  of 436, 7 of 7 loops at 5.54 nH).
- The kit's copper recipe (planner P with team E's options and `constraints_plan.json`) on the same placement: loss
  0.88 W, DRC 0, but PP5V open at U401 and U501 and VBUS pad 32 loose on both PD chips (`loose.py`). The recipe was
  tuned on the template's bucks. Variants on the same placement (each ~3 min): scoring constraints instead of
  `constraints_plan.json`: 0.901 W, only Port 2 PP5V open, no loose pad; same plus PLAN_OPTS without the three
  `--pinesc*` options: **0.905 W, power_open only GND at J301/J302, DRC 0, no loose pad**; pin escapes at U401 and U501
  both: Port 2 PP5V open again and U401 pad 32 loose.

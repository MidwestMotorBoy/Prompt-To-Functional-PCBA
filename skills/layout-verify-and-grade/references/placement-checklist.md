# Placement line (15 points): checklist for judging by eye

The placement points come from looking at `place.png` (parts top and bottom, power path in colour). The
proxies in `proxies.txt` (from `tools/layout/grade/place_proxy.py`, pairs from the pack's `GRADE_PAIRS`) are
measurements to read beside the picture so that two graders land on the same number; they do not set the points.
(The proxy step expects two ports and may stop after the pair table on a board with one: read what it printed.)

## Any board, in this order

1. **Each connector's controller and protection at its connector** (about 10 mm, pad gap). Missing: 3+ points.
2. **Each converter beside the load it feeds**, not stranded between other blocks or in a corner.
3. **Parallel blocks repeat**: a mirror or clean shifted copy, same part order and orientation of FET pairs and
   inductors (ports, bridge legs, phases).
4. **Power stages tight**: switch pair side by side, inductor between the legs or at the switch node, first
   capacitor across the switch pins, driver within about 7 mm of its FETs, shunts in line with the path.
5. **Nothing stranded**: no power-path part far from its partner (`FLAGS` line), no power path crossing a block.
6. **Orderly look**: blocks read as blocks, passives round their chip. Sprawling power parts: rejected even if
   the numbers pass.

Deduct about 1 point per stranded power-path part beyond the first, 1 to 2 for each broken parallel block, 3 for a
controller not at its connector. Write the reason in one line with the score.

# Monolith worked checklist (the anchors the points were calibrated on)

## Look for, in this order

1. **PD chips under their connectors.** U401 under J401, U501 under J501 (pad gap under about 10 mm). Every
   graded board had this; missing it is a large deduction (3+ points).
2. **Each 5 V buck beside its own connector and PD chip.** U404 + L402 next to J401 / U401; U504 + L502 next to
   J501 / U501. This was the main difference between the graded boards. Proxy: `U404-J401`, `U404-U401` pad gap
   (good boards: 3 to 17 mm to the connector, 6 to 13 mm to the PD chip; 40 to 55 mm away, between the
   chargers or in a corner, is stranded).
3. **The two ports mirror each other** (or are a clean translated copy). Same block shape, same part order,
   same orientation of the FET pairs and inductors. Proxy: `worst part by its better transform` on the
   `power-path parts` line (each part judged by mirror or translation, whichever fits it): good boards 3 to
   6 mm, one buck out of place about 40 mm. Two bucks both out of place can still look symmetric (E 11.8 mm):
   the pair FLAGS catch that.
4. **Charger power stage tight.** FET pair (Q401/Q402, Q501/Q502) side by side, charger inductor between the two
   legs, charger IC within about 7 mm of its FETs (gate drive), input sense resistor (R424/R524) between PD chip
   and stage, battery sense (R427/R527) at the pack-leg FET.
5. **Nothing stranded.** No power-path part far from its partner (`FLAGS` line), no inductor in a corner away from
   its switch, no part parked where its power path has to cross another block. The 3V3 buck (U204 + L201) tight,
   protection FETs Q101/Q102 back to back, shunt RS101 and fuse F102 in the pack path.
6. **Orderly look.** Blocks read as blocks; passives grouped round their IC; no sprawl. A board whose power parts
   sprawl is rejected even if the numbers pass.

## Points (anchors from the 11-18 grading)

| Points | What it looks like | Graded example (proxies) |
|---|---|---|
| 14 to 15 | Both ports mirror images; each 5 V buck right beside its connector and PD chip; stages tight; nothing stranded | B 14 (no flags, worst part 5.4 mm) |
| 13 | Compact; each 5 V buck beside its PD chip; ports a clean copy; one small irregularity | A 13 (no flags, worst part 3.1 mm) |
| 11 to 12 | One port's buck at its connector, the other's in the middle (asymmetric); rest orderly | D 11, F 11 (one port's buck flagged, worst part 39 to 42 mm) |
| 10 | Both bucks away from their connectors (between the chargers, or in a corner 40 to 55 mm away); rest is the hand board's | E 10 (four buck flags, worst part 11.8 mm) |
| 8 | Ports not mirrored, an inductor away from its switch, a charger far from its stage | C 8 (unrouted) |
| under 8 | Power parts sprawl; blocks broken up; parts stranded across the board | |

Deduct about 1 point per stranded power-path part beyond the first, 1 to 2 for each asymmetric block, and
3 if a PD chip is not under its connector. Write the reason in one line with the score (e.g. "10: U504/L502
55 mm from J501 at bottom left; U404 between the chargers; rest orderly").

## Proxies (proxies.txt)

- `pairs`: closest pad-to-pad gap for each power pair, with a limit; over the limit prints `<-- FLAG`.
  Pairs and limits for Monolith: `tools/layout/boards/monolith/grade_pairs.json` (`{p}` = port digit 4 or 5).
  The charger inductor to FET gap is about 6 mm on every board (7 mm inductor body): its limit is 8.
- `mirror`: Port 4xx vs 5xx refs, RMS position error after the best mirror about a vertical axis and after the
  best translation, for all port parts and for the power-path parts, with the per-part error (worst first) and
  the worst part by its better transform. A board can mirror one block and translate another (B mirrors the
  PD/buck blocks and translates the charger stages); the per-part minimum handles that.
- Calibrated on the five graded cleaned boards: the flag count and symmetry error order them B, A, D/F, E,
  the same order as the by-eye points. They do not see orientation, pin-side or courtyard crowding: look.

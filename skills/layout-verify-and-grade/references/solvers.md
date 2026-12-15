# What each solver in the grade does, how far to trust it

| Step | Tool | Regime | Trust |
|---|---|---|---|
| DRC | kicad-cli (KiCad 10), template `.kicad_dru` (JLC: 0.15/0.15 mm, 0.3 mm drill, annular rings, hole spacing) | saved fills (`drc.json`) and `--refill-zones` on a copy (`drc_refill.json`) | exact; the refilled run is what the fab sees |
| DC loss | `tools/copper/dc_score.py` grid solver, all copper, board's own stack-up | saved fills, 0.1 mm grid, each terminal path alone at its own current (upper bound) | within 0.2 % on strips, +4 % on 45 degree tracks at 0.1 mm (spike 04) |
| Thermal | `tools/copper/thermal.py` | sealed-box steady state from copper loss and declared part heat | relative only; compare boards, never quote K |
| Hot loops | `tools/floorplan/hot_score.py` (3-D partial inductance, `compare/peec.py`) + `power_gate.py` | routed copper, 0.2 mm cells (0.3 then 0.2 above 80 mm² box), caps within 15 mm, ESL per package | high-frequency (thick copper) answer: calibration loops within 4 % of openEMS; 0.2 vs 0.1 mm cells within 5 % on real loops, two-grid average (spike 04, 'Cell-size fix', 2026-12-15). Before that fix: +/-20 to 30 % with cell size, and FastHenry/DC-like, 10 to 15 % above the HF answer |
| Coupling | `compare/coup.py` 3-D Laplace, `coup_post.py` | electric field only; 1.5 mm mirror box per switch group; 0.05 mm xy cells | `edge` raster: within 3 % side by side outer, -5 to -7 % inner, +9 % via, +13 % pad corner (spike 07) |
| Exposure | `grade/expo.py` (geometry) | analog/I2C track within 0.5 mm of switch copper same layer, or over/under it on the next layer | exact geometry |
| Cleanliness | `grade/clean.py`, `stairs.py`, `tidy.py` | all tracks; signals = nets without a pour | exact counts |

## Rules that still hold

- Compare with the board before, not with a limit: a number that moved and should not have is the finding.
- Report per-capacitor loop values, not only the total: a bulk capacitor cut off from its stage barely moves
  the total but takes its own line from about 1.5 nH to thousands.
- Thousands of nH = no closed path in the box: box cut the return (solver) or copper is cut (real).
- Hot-loop memory is 8 bytes x branches²; about 27 000 branches fills 14 GB and the process dies silently.
  Run big loops one at a time (`--jobs 1` if memory is short).
- Delete old result files before re-running a changed board under the same tag (`grade.sh` removes
  `coup_<tag>.json` and `hot_part_*.log` itself; use a fresh outdir per board version).
- Coupling: every victim over 10 mV in past work took it at one via barrel or a short stretch within about
  1 mm of switch copper. `WHERE='<net suffix>' PCB=... TAG=... python3 coup.py <group>` (in the compare folder)
  prints where the charge sits in 0.5 mm bins per layer; moving that via 0.3 to 1 mm fixed each one.
- Step on a victim = swing x Cc / (Cc + Cnode), Cnode = its capacitors + 4 pF per IC pin + 0.1 pF/mm + 2 pF.
  The node estimate is the largest uncertainty in the mV figures.
- The 1.5 mm box margin is fine on a real board (ground copper closes the field); victims that run past the box
  are cut at its edge and read low.
- Raster choice: `edge` (default since spike 07) vs `peec` (old). Victims move by -10 % to +12 %, totals by
  about 1 %; the count over 10 mV and the order of the worst victims do not change.
- The stored grades (`docs/layout-cleanup/scores_clean.*`, 11-18 grading) were made with `coup.py` before commit
  274cc5f: `peec` raster and a box that ignored track half-widths. `COUP_RASTER=peec` matches them to 1e-8 mV on
  board E; on board B the P2 SW1 group's box edge is a track, so that group differs (I2CC_SDA 104.9 against
  109.8 mV) until the old box is used too (checked: then C_self 14.975 pF and 193.4 fF to signals, as stored).

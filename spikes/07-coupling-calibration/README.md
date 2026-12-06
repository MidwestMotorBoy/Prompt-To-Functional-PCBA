# Spike 7: coupling solver calibration

Run 2026-12-06, in the cloud container and with FastCap2 on Logan's PC. The coupling solver
(`tools/battery-bank/groundup/compare/coup.py`, read by `coup_post.py` and the layout grading) had never been
checked against anything. It is an electric-field solver only: it returns the capacitance from each switch-node
group to every other net. So the check is of capacitance. Magnetic coupling is not in the model at all (see the end).

## Summary

- **References agree with each other.** An independent 2-D finite-element solver (`fem2d.py`) matches the closed
  form for coplanar strips to 0.1 %, and matches FastCap2 on the long side-by-side traces to 0.2 % (gap 0.15 mm) and
  1.8 % (gap 0.3 mm). FastCap2 moved under 1 % between its two finest panel levels on every case.
- **The solver as it was (`COUP_RASTER=peec`) is off by up to 20 %, and the sign depends on the case.** Tight gaps
  on outer copper read low (a 0.15 mm gap reads as 0.2 mm: one cell too wide), tracks drawn with the loop solver's
  raster come out up to a cell too wide (so the same geometry reads +18 % or -7 % depending on how it lands on the
  grid), and a 0.6 mm via pad is drawn 0.65 mm wide, so vias read 16 % high.
- **Fixed solver (`COUP_RASTER=edge`, now the default).** Every kind of copper is drawn by covered area, and every
  link from a free cell to an outer-layer copper wall uses the true distance to the wall. At the default 0.05 mm
  cells: within 3 % on side-by-side outer-layer copper, pours over tracks and through-board coupling; 5 to 7 % low
  on inner-layer neighbours; up to 9 % high on a via and 13 % high on a pad off a pour corner. Same run time.
- **Also fixed:** the solve box ignored track width, so a track aggressor's box was w/2 smaller than intended.
- **The 1.5 mm box margin is fine on real boards.** On bare test boards it moves small victims by up to 20 %, but on
  team E's board the coupling into every signal changed by about 1 fF or less from 1.5 to 5 mm, because the
  surrounding ground copper closes the field. Grounded box walls (`COUP_WALL=ground`) are worse; keep the mirror.
- **Effect on grades (team E, all 7 switch groups, old raster to new):** individual victims move by -10 % to +12 %,
  total coupling into signals by -1 %, the number of victims over 10 mV stays at 6 and the order of the worst
  victims does not change. Earlier grading conclusions stand.
- **Trustworthy regime:** comparisons between layouts that differ by more than about 15 %, and absolute values with
  a +15 % / -10 % band. Not trustworthy: a fine cell on its own (see "cell size" below), and the mV figures, whose
  victim node capacitance is an estimate that this spike did not check and that is the larger uncertainty.

## Test cases and references

| set | what | reference | file |
|---|---|---|---|
| A | two strips or tracks on In3, zero thickness, uniform er 4.4 | 2-D FEM in the same box; FEM checked against the closed form (elliptic integrals) to 0.1 % in open space | `cases2d.py`, `analytic.py` |
| S | the real stack (air, mask band, FR4): side by side on F.Cu over In1 and on In2 between planes, gaps 0.15 / 0.3 / 0.6 mm; a 3 mm pour over an In2 track with and without an In1 plane; pour to a B.Cu track | 2-D FEM in the same box | `cases2d.py`, `fem2d.py` |
| T | 3-D, uniform er 4.4: via 0.3 mm from a pour edge through an In1 antipad, 0.6 mm pad off a pour corner, track ending at a pour, In2 track crossing under a pour | FastCap2 3.6 on Logan's PC, five panel levels | `fc_geom.py`, `run_fc.ps1` |
| X | 3-D, long side-by-side traces on F.Cu over In1, 6 and 12 mm long (difference = per mm) | FastCap2, and 2-D FEM as a cross-check | `fc_geom.py` |

Long cases are run at 6 and 12 mm and differenced so the ends cancel. Every geometry is written as a tiny KiCad board
and read by the unchanged solver, so the solver sees exactly what the reference sees.

## Results at the grading cell size (0.05 mm)

Error of the solver against the reference. "z x2" splits every vertical grid interval in two (`COUP_ZREF=2`).

| case | reference | peec, z x1 | edge, z x1 | edge, z x2 |
|---|---|---|---|---|
| via 0.3 mm from a pour edge (FastCap) | 35.09 fF | +15.9 % | +9.4 % | +7.5 % |
| 0.6 mm pad 0.25 mm off a pour corner (FastCap) | 12.01 fF | +4.0 % | +12.8 % | +10.0 % |
| track ending 0.3 mm from a pour (FastCap) | 27.78 fF | -2.2 % | +6.1 % | +3.7 % |
| In2 track crossing under a pour (FastCap) | 214.07 fF | +1.5 % | +2.0 % | +0.2 % |
| side by side, F.Cu, gap 0.15, uniform er (FastCap) | 54.27 fF/mm | -13.6 % | -0.6 % | -3.3 % |
| side by side, F.Cu, gap 0.3, uniform er (FastCap) | 30.47 fF/mm | -6.5 % | +3.1 % | +0.5 % |
| two 0.3 mm strips on In3, gap 0.2, uniform er (2-D FEM in the same box) | 67.66 fF/mm | -2.9 % | -2.9 % | -4.9 % |
| two 1.0 mm strips on In3, gap 0.15, uniform er (2-D FEM in the same box) | 95.18 fF/mm | -2.3 % | -2.3 % | -3.8 % |
| two 0.2 mm strips on In3, gap 0.6, uniform er (2-D FEM in the same box) | 43.25 fF/mm | -2.2 % | -2.2 % | -3.9 % |
| two 0.3 mm tracks on In3, gap 0.2, uniform er (2-D FEM in the same box) | 67.66 fF/mm | -2.9 % | -2.9 % | -4.9 % |
| two 1.0 mm tracks on In3, gap 0.15, uniform er (2-D FEM in the same box) | 95.18 fF/mm | -2.5 % | -2.3 % | -3.8 % |
| 1.0 mm switch track and 0.2 mm victim side by side on F.Cu over In1, gap 0.15 (2-D FEM) | 28.71 fF/mm | -19.6 % | -2.3 % | -4.9 % |
| same on In2 between In1 and In3 planes, gap 0.15 (2-D FEM) | 27.36 fF/mm | -7.2 % | -7.2 % | -12.0 % |
| 1.0 mm switch track and 0.2 mm victim side by side on F.Cu over In1, gap 0.3 (2-D FEM) | 12.90 fF/mm | +6.9 % | -1.2 % | -3.7 % |
| same on In2 between In1 and In3 planes, gap 0.3 (2-D FEM) | 13.11 fF/mm | +18.3 % | -6.1 % | -10.4 % |
| 1.0 mm switch track and 0.2 mm victim side by side on F.Cu over In1, gap 0.6 (2-D FEM) | 4.34 fF/mm | -10.5 % | -0.2 % |  |
| same on In2 between In1 and In3 planes, gap 0.6 (2-D FEM) | 3.47 fF/mm | -5.3 % | -5.3 % |  |
| 3 mm F.Cu pour over a 0.2 mm In2 track, no plane between, track offset 0.0 mm (2-D FEM) | 51.84 fF/mm | -2.3 % | -2.2 % |  |
| same with an In1 plane between, offset 0.0 mm (2-D FEM; full-width plane shields completely) | -0.00 fF/mm | 0.00 fF/mm | 0.00 fF/mm |  |
| 3 mm F.Cu pour to a 0.2 mm B.Cu track, no planes, offset 0.0 mm (2-D FEM) | 43.77 fF/mm | -3.0 % | -0.4 % |  |
| 3 mm F.Cu pour over a 0.2 mm In2 track, no plane between, track offset 1.0 mm (2-D FEM) | 48.94 fF/mm | -3.5 % | -2.3 % |  |
| same with an In1 plane between, offset 1.0 mm (2-D FEM; full-width plane shields completely) | -0.00 fF/mm | 0.00 fF/mm | 0.00 fF/mm |  |
| 3 mm F.Cu pour to a 0.2 mm B.Cu track, no planes, offset 1.0 mm (2-D FEM) | 41.36 fF/mm | -3.6 % | -0.4 % |  |
| 3 mm F.Cu pour over a 0.2 mm In2 track, no plane between, track offset 2.0 mm (2-D FEM) | 24.33 fF/mm | -8.4 % | -2.6 % |  |
| same with an In1 plane between, offset 2.0 mm (2-D FEM; full-width plane shields completely) | -0.00 fF/mm | 0.00 fF/mm | 0.00 fF/mm |  |
| 3 mm F.Cu pour to a 0.2 mm B.Cu track, no planes, offset 2.0 mm (2-D FEM) | 33.20 fF/mm | -4.1 % | -0.3 % |  |
| **worst** | | **19.6 %** | **12.8 %** | **12.0 %** |

z x2 helps the 3-D cases by 2 to 3 points and hurts the 2-D cases by about as much, at twice the run time, so it is
an option, not the default.

## Cell size

The solver does not converge by shrinking the xy cell alone, because the vertical grid is fixed (about 0.05 mm in
the dielectric, 0.035 mm in outer copper). At 0.025 mm the 3-D cases read 5 to 17 % high with either raster
(via +11 %, pad corner +17 %, track end +10 %, crossing +6 % with `edge`), and the 2-D cases read about +1 %. 0.05 mm
is the right cell for this vertical grid. A finer study must refine both (`H` and `COUP_ZREF` together).

| 3-D case, `edge` raster, margin 3 mm | 0.1 mm | 0.05 mm | 0.025 mm |
|---|---|---|---|
| via by pour | +5.0 % | +9.4 % | +11.1 % |
| pad at corner | +6.8 % | +12.8 % | +17.2 % |
| track end-on | -2.0 % | +6.1 % | +10.0 % |
| track crossing under | -3.9 % | +2.0 % | +5.6 % |

## Box margin and walls

| case (old raster, 0.05 mm) | margin 1.5 | 3.0 | 5.0 | grounded walls 1.5 / 3.0 | FastCap |
|---|---|---|---|---|---|
| via by pour | 39.8 fF | 40.7 | 41.2 | 34.1 / 37.1 | 35.1 |
| pad at corner | 14.7 | 12.5 | 12.4 | 8.8 / 11.2 | 12.0 |
| track end-on (track runs past the box) | 22.2 | 27.2 | 28.6 | 16.3 / 22.0 | 27.8 |
| crossing under | 223.5 | 217.2 | 216.0 | 191.2 / 206.5 | 214.1 |

These test boards have nothing beyond the plane, so the mirror wall reflects the aggressor back at the victim. On a
real board the box edge cuts through ground copper. Team E's board, P1/P2 5 V and 3V3 buck groups: every signal's
coupling moved by 1 fF or less from margin 1.5 to 5 mm (BAT_SNS_P 8.3 to 9.2 fF was the largest), and grounded
walls moved signals by up to 30 %. Keep the 1.5 mm mirror box. Victims that run past the box are cut at its edge,
which reads low (the end-on track above): only coupling within 1.5 mm of the switch copper is counted.

## What the fix changed in the solver

- `COUP_RASTER=edge` (default): copper is drawn per layer by covered share (a cell is copper when at least half of it
  is covered), for zones, pads, tracks (as stadium outlines), vias and barrels. Tracks narrower than two cells also keep
  their centre-line cells so they never break up. On each in-plane link from a free cell to copper, the distance to
  the copper edge is 1.5 - (cover of the copper cell) - (same-net cover of the free cell) cells instead of one cell,
  applied only to the part of the link that lies inside the copper's thickness (outer layers and barrels; inner
  layers are sheets).
- `COUP_RASTER=centre`: the area raster without the edge distance. `COUP_RASTER=peec`: the old raster.
- `COUP_ZREF=n`: split every vertical interval into n. `COUP_WALL=ground`: grounded box walls (worse, kept for tests).
- `bbox()` now includes track half-widths.

## Not covered

- **Magnetic coupling.** `magnetic_estimate.py`: a victim on F.Cu running 5 mm alongside copper that carries a hot-loop
  edge of 5 A in 3 ns, both 0.235 mm over In1, picks up 0.32 nH at a 0.5 mm gap, which is 530 mV of loop EMF, 45 mV at
  2 mm, 11 mV at 4 mm. That is as large as or larger than the capacitive steps the grading reports, but it comes from
  hot-loop copper (input caps, FETs, ground return), not from the switch-node copper coup.py drives, and how much of it
  reaches a receiver depends on the victim's terminations. A magnetic score would take the hot-loop currents from
  `peec.py` and the victim's own loop. Not built here.
- **Victim node capacitance** in `coup_post.py` (capacitors + 4 pF per IC pin + 0.1 pF per mm + 2 pF) sets the mV
  figure and is a guess for nets with no capacitor (CHG_INT, TS). Not checked.
- Dielectric stack in 3-D: the 3-D FastCap cases are in one dielectric; the stack is checked in 2-D only.
- Part bodies, solder mask over copper tops (the solver puts mask only between outer copper), frequency dependence.

## Run it

```
pip install pyamg scikit-fem                               # cloud container
python3 cases2d.py [A S1 ...]                               # 2-D cases: FEM reference + solver at 0.1/0.05/0.025 mm
python3 fc_geom.py write <dir> 0 1 2 3 4                    # FastCap panel files (+ tiny boards); run_fc.ps1 on the PC
python3 fc_geom.py fd 0.05                                  # solver on the 3-D cases (env: MARGINS, COUP_WALL, COUP_RASTER, COUP_ZREF, CASES)
python3 matrix.py 0.05 peec:1 edge:1                        # every case, one cell size, per variant -> matrix.json
python3 make_tables.py peec_z1_H0.05 edge_z1_H0.05          # the table above
python3 magnetic_estimate.py
```

FastCap2 is driven through COM (`FastCap2.Document`: Run, GetReturnStatus, IsRunning, GetCapacitance, GetCondNames)
from an interactive desktop session. `run_fc.ps1` carries the two fixes found on the PC (the names call is
GetCondNames, and IsRunning reads false until the solve really starts, so it also waits while GetReturnStatus is
-16384); the PC copy at `C:\Users\Logan\claude-remote\coupling-calibration\fastcap` also kills the FastCap process
after each file and has a 30-minute limit. Geometry is written in mm, so FastCap's farads are 1000 x the true value (times 4.4 for the board's er).
Converged FastCap values are in `fastcap_converged.json`, all levels in `fastcap_results.json` (batch 1) and the
PC folder (batch 2).

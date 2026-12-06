# Trace cleanup on the five routed Monolith boards (2026-12-06)

The new shared cleanup pass (`tools/cleanup`, see its README) was run on every routed board from the layout teams
(A, B, D, E, F), and each cleaned board went through the full grading again: KiCad DRC with the scorecard rules,
DC loss, thermal, the 7 hot loops and the coupling solve. The cleanliness grade now counts staircases on their own.

## Result

Every board is cleaner and nothing the solvers measure got worse in a way that matters:

- 0 DRC errors and 0 unconnected items on all five, before and after.
- Hot loops identical on all five (same nH to the hundredth: power copper is not touched).
- Losses equal or slightly lower on A, B, D, F (pours regrow into the space the old tracks used); E +0.010 W, which
  comes from KiCad refilling E's pours, not from its tracks.
- Switch-node exposure of analog and I2C tracks equal or lower on all five (the pass refuses any redraw that brings
  a track closer to switch copper). Noise points: A 4.9 to 4.9, B 3.0 to 3.3, D 2.9 to 3.2, E 4.9 to 4.9, F 2.0 to 2.5.

| Board | Off-45 signal segments | Staircase runs | Bends | Signal length / pad tree | Signal track, m | Cleanliness /10 | Total /100 |
|---|---|---|---|---|---|---|---|
| A | 359 → 50 | 277 → 126 | 2576 → 1696 | 1.51 → 1.43 | 3.05 → 2.78 | 3.3 → 7.1 | 72.7 → 76.4 |
| B | 351 → 83 | 164 → 94 | 1924 → 1325 | 1.51 → 1.45 | 2.67 → 2.44 | 2.5 → 5.4 | 75.5 → 78.7 |
| D | 291 → 58 | 213 → 96 | 2101 → 1442 | 1.51 → 1.45 | 2.79 → 2.57 | 3.8 → 6.9 | 59.6 → 63.1 |
| E | 0 → 0 | 31 → 22 | 623 → 573 | 1.07 → 1.06 | 1.73 → 1.72 | 7.0 → 8.0 | 77.2 → 77.9 |
| F | 305 → 67 | 234 → 101 | 2381 → 1582 | 1.61 → 1.53 | 2.90 → 2.64 | 3.6 → 6.6 | 70.1 → 73.7 |

"Before" totals are the 2026-11-18 grades rescored with the new Cleanliness line (so the two columns compare like
with like); the old line gave E 76.9, B 75.7, A 73.4, F 70.5, D 59.5. With the cleanup B moves to first place
(78.7), ahead of E (77.9): B was always the best board electrically and lost mostly on looks and cost.

Width discipline: E's signals were half 0.15 mm and half 0.2 mm; they are now 89 % at 0.15 mm (the class share
went 0.52 to 0.67, width steps out in the runs 73 to 36). A, B, D, F were already mostly at the class width.

Images: `img/zoom1_<board>.png`, `img/zoom2_<board>.png` (same windows before and after),
`img/tracks_<board>_before.png` / `_after.png` (whole board, every layer, coloured by width).

## Grading change: staircases

The old Cleanliness line scored staircases only indirectly (segments under 0.2 mm and bends per mm), so a staircase
of 0.3 to 1 mm steps cost almost nothing. `tools/grade/stairs.py` now counts staircase runs: three or more
consecutive segments under 1 mm in one chain that flip between two headings (a, b, a, ...). E had 18 per metre of
signal track, the shared-router boards 62 to 91.

Cleanliness (10) is now: angles 3 (off-45 signal segments per m), staircases 2.5 (runs per m of signal track, 2.5
minus runs/m ÷ 40), squiggle 2 (detour and bends per mm), widths 2.5 (class main-width share, mid-run width steps).
It was angles 3.5, squiggle 3.5, widths 3.

## What is left, and why

- Off-45 pieces still on the shared-router boards (50 to 83) are mostly short pad escapes where two tracks leave the
  same pad centre, and Kelvin / gate-drive escapes, which the pass only tidies within 0.35 mm so pairs stay paired.
- Long off-45 pieces in pour nets (PACK_P, PPHV, VBUS, PP5V, FET_MID, CELL_P) and switch nets are left on
  purpose: that is the copper the hot-loop and loss solvers scored. They are not counted as signal segments.
- About 95 to 125 staircase runs remain on A, B, D, F. They sit against fixed points (junctions, vias), in tracks
  squeezed between a pour edge and a neighbour at exactly the clearance, or next to switch copper the track may not
  approach. The next step is to move junctions too (redraw a multi-pad net as one tree), which needs a re-route.
- B keeps 53 width steps in its power tracks (the pass does not change power widths).

## How it was checked

`clean_board.sh` per board: dump, `tclean.py`, KiCad refill + DRC, any chain named in a new error, new dangling
item or new unconnected item put back, repeat until clean (0 to 2 chains put back on A and D, 17 on F). Then
`tools/grade/grade.sh` on the cleaned board, the coupling solve (`coup.py`, `coup_post.py`), `expo.py`,
`clean.py`, `tidy.py`, `collect.py`, `score.py`. Records: `runs/<board>/` (report, log, DRC summary, hot-loop
table), `summary_clean.json`, `scores_clean.*`, `scores_orig_newclean.*`.

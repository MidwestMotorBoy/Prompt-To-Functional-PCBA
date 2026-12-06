# Trace cleanup pass

Takes a routed, DRC-clean KiCad board and redraws its signal tracks so they read the way a person routes: only
0/45/90 degree segments, no staircases, no collinear splits, one width per run. Every connection, every pad, via and
junction stays where it was, so the netlist and connectivity cannot change. Power copper, pours, switch nodes and RF
are left exactly as drawn. KiCad's DRC checks the result and anything it flags is put back as it was.

```
tools/cleanup/clean_board.sh <routed.kicad_pcb> <out_dir> [template_dir]
```

Out: `out_dir/clean.kicad_pcb` (zones refilled), `report.json` (every chain redrawn, before/after), `drc_before.json`,
`drc_after.json`, `revert.txt` (chains held back), `log.txt`. Runtime 2 to 6 minutes per Monolith board on 4 cores.
Needs docker with `kicad/kicad:10.0` and python3 with shapely 2 and numpy.

## How it works

| Step | File | What |
|---|---|---|
| Dump | `cl_dump.py` (KiCad python) | Exact copper: pad shapes per layer, holes, tracks and vias with uuid, zone fills, keep-outs, outline |
| Chains | `tclean.py` | Each net's tracks on a layer are cut into chains between fixed nodes: pads, vias, junctions, free ends, and T-joints where a track ends on the middle of another (the host is cut there). Two tracks joined only by overlapping copper pin both points |
| Redraw | `tclean.py` | Min-bend A* on a 0.05 mm grid (0.025 mm fallback) in the phase of the old router's grid, inside a corridor around the old path (2 mm for signals, 0.35 mm for Kelvin, gate drive and current-carrying tracks). 45 degree bends cost 0.5 mm, 90 degree bends 1.2 mm, sharper is forbidden. A chain end that sits in a pad may land anywhere inside that pad, which removes the crooked pad escapes. A greedy connector (straight, diagonal + straight, Z) is the fallback. Each result is checked exactly against every other net's copper with the board's rules |
| Width | `tclean.py` | One width per chain: the class width if the board mostly uses it for that class, otherwise the board's main width for the class (board E: 0.15 mm); narrower is always legal, wider is checked |
| Accept | `tclean.py` | Kept only if it has no more off-45 segments, at most one more segment, and is at most 1.15x the old length |
| Merge | `tclean.py` | Collinear pieces of the same width are joined (copper unchanged) |
| Check | `clean_board.sh`, `drc_revert.py` | Refill zones, KiCad DRC; any chain named in a new error, new dangling item or new unconnected item goes on `revert.txt` and the pass runs again (up to 6 rounds; 0 to 2 rounds were needed on the Monolith boards) |

What it never touches (`policy()` in `tclean.py`): nets with a real pour (fill over 3 mm²), switch-node nets
(SW, BTST, BST, HIDRV, LODRV, HG, LG), RF (RFIO, ANT_IN), locked tracks, arcs. Kelvin and gate-drive nets are
tidied only within 0.35 mm of their old path and keep their widths, so pairs stay together.

## Rules it uses

Clearances are read from the `.kicad_pro` net classes (the scorecard template in grading), plus the template's
custom rule of 0.25 mm between HighCurrent non-pad copper and small-signal copper, 0.25 mm to the board edge and to
NPTH holes, 0.2 mm to plated holes. Zone fills are treated as obstacles (with the zone's own clearance), so a redrawn
track only moves into space the pour was not already using: the pours can only grow when they are refilled. That is
why losses went down slightly on every board instead of up.

## Results on the five routed Monolith boards (2026-12-06)

See `docs/layout-cleanup/REPORT.md`: on A, B, D, F off-45 signal segments down 76 to 84 %, staircase runs down 43 to 57 %, 0 DRC errors and 0 unconnected kept, hot loops identical, losses equal or lower, switch-node exposure equal or lower.

## Tools for looking at the result

- `zoom.py before.kicad_pcb after.kicad_pcb out.png x0 y0 x1 y1 [layer]`: one window, before and after
- `leftover.py board.kicad_pcb dump.json pro`: the off-45 signal segments that are left, by class and where they end
- `drcdiff.py before.json after.json`: error / unconnected / dangling counts
- `TCLEAN_DEBUG=1 python3 tclean.py ... --only '<net regex>'`: why a chain was or was not redrawn

## Limits

- Junctions, vias and pads do not move, so a staircase that runs into a junction is only straightened up to it.
  Moving junctions (redrawing a multi-pad net as one Steiner tree) is the next step; `tidynet.py` in the
  Battery-Bank handoff did that by re-routing.
- Tracks squeezed between a pour edge and a neighbour at exactly the clearance can only follow the old path.
- Power tracks in nets with a pour (PACK_P, PPHV, VBUS, ...) keep their off-45 pieces: they are the copper the
  hot-loop and loss solvers scored.

# tools/layout/si: line impedance from the board's own stack

A 2-D quasi-static field solver for PCB track cross-sections, a reader for the board's stack-up, a width and gap
calculator that can write the net class, and the `impedance` rule of `budgets.json` (`grade/rules_si.py`). Python
with numpy and scipy only; no KiCad.

| File | Does |
|---|---|
| `xsec.py` | the solver: finite volumes on a graded grid, C and C0 matrices, Z0 / eeff, Zodd / Zeven / Zdiff / Zcomm, conformal mask, trapezoid (staircase), coplanar ground beside the track |
| `closed.py` | closed forms used as known answers: Hammerstad-Jensen, Kirschning-Jansen coupled microstrip, Cohn stripline and coupled stripline (exact), IPC-2141 (for comparison only) |
| `lines.py` | a board's lines: cross-section per copper layer from the stack, cache, width for a target |
| `zcalc.py` | command line: width (and gap) per layer for a target; `--write-pro` sets the net class |
| `tests/test_xsec.py` | known-answer tests (35 s) |

## Use

```
python3 tools/layout/si/zcalc.py board.kicad_pcb --diff 90 --se 50             # every signal layer
python3 tools/layout/si/zcalc.py board.kicad_pcb --check 0.25/0.15 --layers F.Cu  # Z of a given width / gap
python3 tools/layout/si/zcalc.py board.kicad_pcb --diff 90 --layers F.Cu --write-pro --class USB
```

`--write-pro` writes `diff_pair_width`, `diff_pair_gap` and `track_width` of the class in the `.kicad_pro` beside
the board, for the first layer of `--layers`. KiCad's DRC and the kit's router read these. The width never goes
under the board's `min_track_width` and the gap never under the larger of `min_clearance` and the class clearance;
when the width at the smallest gap is too narrow, the gap is widened. Other options: `--gap` (fix the gap),
`--refs In1.Cu,In2.Cu` (reference planes), `--etch 0.02` (mm taken off each side of the track top), `--no-mask`.
`$XSEC_CACHE=file.json` keeps solves between runs.

The rule in a design's `budgets.json` (docs/budgets.md, "impedance"):

```
{"kind": "impedance", "nets": ["USB_DP", "USB_DM"], "zdiff_ohm": 90, "tol_pct": 15, "hard": false}
{"kind": "impedance", "nets": ["CLK"], "z0_ohm": 50, "tol_pct": 10}
```

## The stack

Read from the board's `(setup (stackup ...))` block (`tools/copper/stack.py: dielectric_stack`): thickness and er of
every dielectric (sub-layers too), copper thickness, mask thickness and er. A board with no block, or one whose block
misses copper layers, gets the default for its layer count, and every output line says so:

- 4 layers: JLCPCB JLC04161H-7628, 1.6 mm. F.Cu 35 um / prepreg 0.2104 mm er 4.4 / In1.Cu 15.2 um / core 1.065 mm
  er 4.6 / In2.Cu 15.2 um / prepreg 0.2104 mm er 4.4 / B.Cu 35 um; mask 15 um er 3.8. UNVERIFIED: jlcpcb.com was not
  reachable when this was written. Check against JLCPCB's impedance calculator before ordering controlled impedance.
- 2 layers: 1.6 mm FR-4 guess (1.51 mm er 4.5). Other counts: equal dielectrics, a guess.
- Assumed when the block has no value: mask er 3.8, dielectric er 4.5 (zcalc prints which values were assumed).

The pack templates (usbdev, pdtap, sensor, hvboost: the JLC04161H-7628 numbers above with 10 um mask and no mask er;
hbridge 70 um outer copper and 0.21 mm prepreg; monolith-clean 6 layers) all hold a stack-up block.

Reference planes of a track: the nearest copper layer on each side that is a reference. References: `--refs`, else
`$PLANE_LAYERS`, else the inner layers typed `power` or `mixed` in the layer table, else every other copper layer.
A copper layer between the track and its reference that is not a reference counts as dielectric. Beside a track on an
inner layer the er is that of the prepreg next to it.

## Accuracy (measured 2026-12-26, default mesh)

Default mesh: 20 cells across the smallest feature, cells growing by 1.10, grounded box 50 heights away, and a
Richardson step (the solve at 20 and 40 cells, extrapolated in cell size). One line about 0.3 s, a pair about 0.4 s,
a width for a target 1 to 3 s.

| Known answer | Cases | Largest error |
|---|---|---|
| Hammerstad-Jensen microstrip, zero thickness | 7 (w/h 0.5 to 20, er 1 to 10) | Z0 0.18 %, eeff 0.22 % |
| scikit-rf MLine (Hammerstad-Jensen with thickness) | 5 | Z0 0.15 % |
| Cohn stripline, zero thickness (exact) | 5 | 0.13 % |
| Cohn edge-coupled stripline (exact) | 5 | Zodd, Zeven 0.16 % |
| Kirschning-Jansen coupled microstrip (own code) | 60 (w/h 0.2 to 5, s/h 0.2 to 2, er 2.2 to 10) | Zodd, Zeven 0.67 %, eeff 0.56 % |
| scikit-rf conductor-backed CPW | 4 | 1.8 % (the closed form; the solve does not move with a finer mesh) |

The research sketch this grew from (notes/09-fd2d-sketch.py: uniform 10 um grid, box close by) read 1 to 2 % low on
single lines and had an off-by-one dielectric height in its first version. Here every dielectric interface and
copper edge is a grid line, and the tests cover heights from 0.1 to 1.5 mm.

## Numbers for the USB boards (usbdev and pdtap templates, same stack)

| Line on F.Cu or B.Cu (10 um mask, er 3.8 assumed) | Z |
|---|---|
| w 0.25, s 0.15 (the usbdev USB class) | Zdiff 91.3 ohm (no mask 94.6, 15 um mask 89.9) |
| w 0.259, s 0.15 | Zdiff 90.0 (Zodd 45.0, Zeven 70.7) |
| 90 ohm at s 0.20 / 0.25 / 0.30 | w 0.301 / 0.329 / 0.349 |
| w 0.20, s 0.15 | Zdiff 99.2 (103.3 without mask; the sketch said 108) |
| 50 ohm single | w 0.360 |
| IPC-2141 for w 0.25, s 0.15 | 91.8 (the formula; 3 ohm under the bare line) |

Sensitivity of w 0.25 / s 0.15: er 4.2 / 4.6 gives 92.8 / 89.7 ohm; prepreg 0.19 / 0.23 mm gives 88.7 / 93.3;
20 um etch-back per side at the track top gives 94.9; mask 25 um gives 87.8.

## Not done

Dispersion and loss (quasi-static only); vias, pads and connectors; differential pairs of unequal width (solved at
the mean width); broadside-coupled pairs; ground pour beside the track on the same layer in the rule (the solver can
do coplanar ground, the rule does not look for the pour); a check against JLCPCB's own calculator or a measured
coupon.

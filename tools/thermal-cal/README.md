# Thermal model calibration against vendor theta-JA data (2026-12-26)

What: how far off `tools/copper/thermal.py`'s absolute numbers are, measured against published vendor
junction-to-ambient data for power packages on described test boards, with a residual, so that the
thermal-derating skill can quote absolute K with an error bar instead of "relative only".

Two models are calibrated here:
- **multilayer 2026-12-26 (thermal.py default)**: one node grid per copper layer, FR-4 and via-barrel coupling between
  layers, convection + radiation from the outer faces only, net-aware in-plane copper. Section "Multilayer model" below;
  `fit_ml.py`, `analytic_ml.py`, `plot_ml.py`, `fit_ml_results.json`, `analytic_results_ml.json`, `cal_ml.png`.
- **legacy one-sheet model** (`thermal.py --model=sheet`, unchanged bit for bit since `c19b2cf`): the sections after
  that; `run_cal.py`, `fit.py`, `analytic.py`, `fit_results.json`, `analytic_results.json`, `cal.png`.

## Multilayer model (thermal.py default since 2026-12-26)

Model (see thermal.py's docstring): nodes per copper layer on dc_score's 0.5 mm loss-map grid; in-plane copper fill x
385 W/mK x thickness plus FR-4 `k_in` x half of each adjacent dielectric; copper conducts across a cell face only within
one net (dominant net per cell), so clearances are not copper shorts; vertical FR-4 `k_z` 0.3 x area / dielectric
thickness (stack-up z) plus plated barrels of vias and plated holes (385 x pi t (d + t) / layer pitch, t 0.025 mm);
convection `c_conv` x 10 / 8 W/m2K top / bottom plus radiation eps 0.9 (linearised, iterated) from the two outer
layers only, edges adiabatic; part heat on its own layer under its netted pads by area; copper loss split over layers
by copper conductance. Solver: one sparse LU, then CG preconditioned by it for the radiation passes.

Calibration (`fit_ml.py`, in-process `thermal.Board`, same coupons as below): P on U1 so that the vendor's rise under
the tab is 30 K (the model is non-linear; kct comparison used the same), 2 free parameters fitted in log space on the
30 fit points, everything else fixed. **Result: `c_conv` = 1.027, `k_in` = 0.963 W/mK** (the thermal.py defaults).
Without the net rule the fit gives c 0.996, k 0.86, i.e. kct's own defaults (10 / 8, 0.8) almost exactly.

| model | fit set (n 30) RMS / mean / worst | check set (n 34) RMS / mean / worst | shape θ(8)/θ(645) SOT-223 / TO-252 (vendor 2.30 / 2.23) | ROHM 2s2p (vendor 21.9 K/W) | Nexperia 4-layer LFPAK33 / 56 / 88 (vendor 33.5 / 33.0 / 29.5) |
|---|---|---|---|---|---|
| legacy sheet, h 10, k 0.3 | 60 / +48 / +151 % | 55 / +28 / +205 % | 5.13 / 4.39 | 13.9 (-37 %) | 43.6 / 42.6 / 42.1 |
| legacy sheet fitted, h 13.7, k 0.70 | 19 / +1 / +45 % | 26 / -14 / +62 % | 3.71 / 3.50 | 11.5 (-47 %) | 29.0 / 28.0 / 27.5 |
| **multilayer, c 1.027, k_in 0.963 (new default)** | **19.0 / +1.6 / +38 %** | **17.5 / +4.6 / +70 %** | 3.80 / 3.65 | **21.1 (-3.5 %)** | **32.1 / 28.6 / 27.4** |
| kct 0.1.0 defaults (tools/thermal-kct) | 28 / +12 / +73 % | 49 / +29 / +145 % | 4.61 / 4.30 | 21.5 (-2 %) | 33.4 / 30.7 / 29.6 |

Variants (`fit_ml_results.json` "variants"): multilayer without the net rule, fitted (c 0.996, k 0.86): 18.9 / 16.3 %
RMS; same with kct's parameters unfitted (c 1, k 0.8): 19.4 / 17.3 %; heat on the tab pad only (no share on SOT-223's
pin-2 lead pad), fitted (c 1.085, k 0.94): 24.4 / 22.3 % (worse, so the CLI's "all netted pads by area" stays).
Four-layer boards: 8 % RMS (-7 % mean). Per curve (fit set mean): TI SOT-223 -3 %, TI TO-252 -1 %, LT1117 +15 %,
LT1963 SOT-223 +25 %, Nexperia -9 %, ROHM 1s -6 %. The check set's worst (+70 %) is TI SNVA036's "approximately"
endpoint (pad-only copper); without the two SNVA036 points every check curve is within 8-20 % RMS.

Reading: the layer term fixes what the check set showed. Small top copper over large far-side copper no longer reads
13-48 % low (TI rows 7-16, bottom or split copper: +3 % SOT-223 / -7 % TO-252 mean; LT 100-225 mm2 over 2500 mm2: +9 %; ROHM 2s2p -3.5 %), and the fit
set did not get worse. **The curve shape did not improve** (3.8 vs vendor 2.3, legacy fit 3.7): copper at or near pad size (8-43 mm2)
still reads +20 to +37 % high and 1 in2 on the big TI board -19 to -27 %. A layer model cannot fix that; the missing paths are heat
through the leads and from the package body to air, and TI's area definition (see the legacy reading below).

Checks (`analytic_ml.py`: two coupled sheets solved exactly by splitting into eigen-modes, radiation off, h 10,
k_in = k_z = 0.3, so only the solver and grid are tested):

| case | exact | 0.5 mm | 0.25 mm | 1 mm |
|---|---|---|---|---|
| plate 100 x 100, uniform heat (top layer) | 51.24 K | +1.5 % | +1.6 % | +1.3 % |
| fin, 2 mm strip, 1 mm source (modes 1.0 / 19.2 mm) | 6606 K | +1.0 % | +0.2 % | -6.3 % |
| 4 x 4 mm source on a 200 mm sheet (modes 1.0 / 26.7 mm) | 352.8 K | -0.8 % | -0.4 % | -1.8 % |

Energy balance (surface convection + true radiation εσ(T⁴-Ta⁴) against heat in): within 0.003 % on every vendor
coupon and analytic case, -0.013 % on Monolith; lowest rise > 0 everywhere. Grid on vendor coupons (0.25 / 1 mm
against 0.5 mm, `grid_check_K_per_W`): within -2..+3.5 % on six of seven cases, ROHM 2s2p -7 % at 1 mm; the outlier is
LT1117 100 mm2 top over 2500 mm2 back, **+28 % at 0.25 mm**: its hot spot is the SOT-223 pin-2 lead pad, heated and
isolated from copper, whose vertical coupling a 0.5 mm cell overstates. Small heated pads not joined to copper are
grid-sensitive; everything else is at a few %.

Real boards (`tools/thermal-kct/results/ml_vs_sheet_boards.json`; same inputs as tools/thermal-kct section 2;
bare board in still air, so Monolith's absolute values mean nothing):

| rise, K | legacy h 10 | legacy fitted | **multilayer** | multilayer --nets=0 | kct |
|---|---|---|---|---|---|
| Monolith peak / mean | 289.9 / 254.8 | 219.9 / 186.0 | **227.0 / 130.3** | 173.0 / 131.0 | 261.1 / 145.5 |
| Monolith Q501 / Q401 / L501 / R424 / U401 / RS101 | 289.9 / 284.0 / 285.1 / 269.9 / 266.9 / 228.0 | 219.9 / 214.2 / 215.2 / 200.1 / 197.0 / 160.8 | 227.0 / 220.7 / 199.8 / 152.2 / 146.2 / 99.9 | 173.0 / 169.0 / 165.2 / 143.8 / 140.6 / 110.3 | |
| PD Tap peak / mean | 37.2 / 31.2 | 28.7 / 22.8 | **56.5 / 20.5** | 34.3 / 20.5 | 99.4 as declared (47.5-63.9 with the heat on real pins) / 20.7 |
| PD Tap U201 / L201 / Q301 / R301 | 37.2 / 35.0 / 31.0 / 31.5 | 28.7 / 26.5 / 22.6 / 23.1 | 56.5 / 33.1 / 22.9 / 22.9 | 34.3 / 27.7 / 21.4 / 21.9 | |

Per layer (multilayer): Monolith F.Cu 227.0, In1 188.2, In2 185.9, In3 183.9, In4 182.8, B.Cu 182.4 K; PD Tap F.Cu
56.5, In1 32.4, B.Cu 27.6 K. The mean falls by half against h 10 (radiation, about 12 W/m2K at Monolith's 130 K, and
bottom convection); hot spots on fine-pitch parts rise against the legacy fit, because the heat now has to cross the
dielectric and cannot jump a clearance into another net's pour. kct agrees on both directions. Runtime (4 cores,
whole process): Monolith 0.9 s legacy -> 4.1 s multilayer (8 radiation passes), PD Tap 0.4 -> 1.6 s.

Use: quote the rise of the board under a part's pad as model x (1 +- 0.19) (bare board, still air), add the part's
theta-JC x P for the junction. Grades change: `rise_k_max` budgets set against the legacy model need resetting, or
grade with `--model=sheet` to reproduce old numbers.

Rerun (about 6 min for the fit on 4 cores, 40 s per full evaluation; coupons from `run_cal.py --build`):
```
/home/user/venv-mech/bin/python -I tools/thermal-cal/fit_ml.py --jobs=4 --fit        # writes <work>/fit_ml_u1_nets.json
/home/user/venv-mech/bin/python -I tools/thermal-cal/fit_ml.py --jobs=4 --fit --nets=0     # variant without the net rule
/home/user/venv-mech/bin/python -I tools/thermal-cal/analytic_ml.py --step=0.25,0.5,1      # needs analytic.py --build coupons
/home/user/venv-mech/bin/python -I tools/thermal-cal/plot_ml.py <work>/fit_ml_u1_nets.json fitted tools/thermal-cal/cal_ml.png
```

# Legacy one-sheet model (thermal.py --model=sheet)

Model version calibrated: `thermal.py` at commit `c19b2cf`, reachable unchanged as `--model=sheet` (`run_cal.py` passes
it; grid 0.5 mm as `dc_score.py` writes it).

## How it works

1. `vendor_curves.json`: vendor data, transcribed from numeric **tables** or explicit text only (source URL, table,
   page, board, conditions, theta-JC used, what is ASSUMED). 4 independent vendors, 9 curves, 64 points.
   Plots without point labels could not be digitised (the container cannot download vendor PDFs; the web-fetch tool
   returns text only) and were not used.
2. `make_coupon.py` (KiCad 10 python, Docker): builds each vendor test board as a real `.kicad_pcb`: board outline,
   the package's KiCad library footprint, copper squares of the stated area on the stated layers (zones, filled
   by KiCad), vias where the vendor board had them, a stack-up block with the copper weights. The footprint is split:
   `U1` = tab / exposed pad only (where the heat goes), `U1L` = the leads (no heat), because `thermal.py` spreads a
   part's heat over all its pads and the leads' isolated pads would otherwise get a share.
3. `run_cal.py`: `cu_dump.py` on each board, then `thermal.py` (its own command line, unchanged) with
   `"heat": {"U1": {"w": 10}}` and a zero loss map (`loss`, `step` 0.5, `x0`, `y0`), for a grid of `h`. For the
   spreading-factor fit, `thermal_param.py` sets `thermal.K_FR4` / `K_CU` and calls `thermal.main()` (identical to the
   CLI at 0.3 / 385, checked). Compared quantity: `parts.U1` / P (rise of the board under the tab per watt).
4. `fit.py`: target = vendor theta-JA - theta-JC (junction to tab; DPAK 1.3, SOT-223 12-15, LFPAK 0.5-2.5 K/W:
   the board under the tab is what the model computes, the package's own resistance is the part's datasheet
   number and is added back when quoting a junction). Fits in log space; reports model/vendor - 1.
5. `analytic.py`: known-answer cases and the grid check.

Rerun (about 25 min on 4 cores for the full grid; needs Docker `kicad/kicad:10.0` and numpy, scipy, pillow,
matplotlib on the host python, e.g. `/home/user/venv-mech/bin/python`):

```
python3 tools/thermal-cal/run_cal.py --build --h=5,7,10,13,16,20,25,32,40 --kfr4=0.3,0.5,0.8,1.2
python3 tools/thermal-cal/run_cal.py --only=ti_lm1117_to252_3 --step=0.25,1      # grid check on one case
python3 tools/thermal-cal/fit.py --plot=tools/thermal-cal/cal.png --calibration=tools/thermal-cal/calibration.json
python3 tools/thermal-cal/analytic.py --build --step=0.25,0.5,1
```
Work files go to `$THERMAL_CAL_WORK` (default `/home/user/work/thermal-cal/run`).

## Vendor data used

| Curve | Package | Board (as stated / ASSUMED) | Points | theta-JC used |
|---|---|---|---|---|
| TI LM1117 Table 9-2 (SNOS412 p.18-19) | SOT-223 | 127 x 114.3 x 1.575 mm (ASSUMED = AN-1028 board), 1 oz (Fig 9-11), 2 layers | 6 top-only fit + 10 bottom/split check | 12 (SNVA036 Fig 1) |
| TI LM1117 Table 9-2 (= LM117 Table 1) | TO-252 | same, 2 oz | 6 fit + 10 check | 1.3 (TI table) |
| TI SNVA036 text p.3 | SOT-223 | 127 x 114.3 x 1.575, 2 oz (stated) | 2 ("approximately" endpoints), check only | 12 |
| LT1117 Table 1 p.9 | SOT-223 | 1/16 in, 1 oz, board 2500 / 1000 mm2 (square ASSUMED) | 3 fit + 3 check | 15 (LT1117) |
| LT1963 Tables 1, 3, 4 p.13 | SOT-223, DD-Pak-5, TSSOP-16E | same family as LT1117 (not independent of it) | 5 fit + 8 check | 15 / 3 / 10 (last two ASSUMED) |
| ROHM TO252 note Table 2-2 | TO-252 | JESD51-3 1s 76.2 x 114.3 x 1.57, 70 um, footprint only; JESD51-7 2s2p | 1 fit + 1 check | 1.3 (ASSUMED, TI's) |
| Nexperia AN50019 Table 2 p.7 | LFPAK33/56/88 | 70 x 50 x 1.6, 1 in2 copper per layer, 2 oz, 1/2/4 layers, measured still air | 9 fit | 2.5 / 1.0 / 0.5 (ASSUMED) |

"fit" = one copper layer, or copper of equal extent on every layer (where the model's isothermal-through-thickness
assumption is fair). "check" = the part's copper is much smaller than copper on another layer (tests layer coupling,
which the model does not have). Not used (no board description or plot-only): ST AN1703, Diodes "real world"
note, onsemi AND8220, ROHM's plotted curves, TI JEDEC thermal-table values (see `not_used` in the json).

## Results (fit set n = 30, check set n = 34; model/vendor - 1)

| Correction | Parameters | Fit set RMS / mean / worst | Check set RMS / mean |
|---|---|---|---|
| today: h = 10, k_FR4 = 0.3 | none | 60 % / +48 % / +151 % | 55 % / +28 % |
| a: one effective h | h = 17.9 | 29 % / +4 % / +97 % | 37 % / -9 % |
| b0: natural convection(board size) + radiation, no free parameter | h = 0.955 (30/L)^0.25 + 5.8 (about 11-13) | 48 % / +33 % / +140 % | 50 % / +18 % |
| b1: as b0, convection scaled | c = 1.92 | 32 % / +5 % / +106 % | 40 % / -5 % |
| **c_a: h + in-plane FR-4 k (recommended)** | **h = 13.7, k_FR4 = 0.70** | **19 % / +1 % / +45 %** | 26 % / -14 % |
| c_b1: b1 + in-plane FR-4 k | c = 1.17, k_FR4 = 0.79 | 17 % / +1 % / +39 % | 24 % / -12 % |

Per curve at h = 10 (mean / worst): TI SOT-223 +57 % / +151 %, TI TO-252 +64 % / +143 %, LT1117 SOT-223 +46 % / +71 %,
LT1963 SOT-223 +59 % / +84 %, LT1963 DD +37 %, LT1963 TSSOP-16E +23 %, ROHM 1s +67 %, Nexperia +32 % / +43 %.
After c_a (mean / RMS): TI SOT-223 -1 % / 17 %, TI TO-252 0 % / 22 %, LT1117 +15 % / 25 %, LT1963 SOT-223 +25 % / 33 %,
DD +9 %, TSSOP +2 %, ROHM 1s -7 %, Nexperia -10 % / 11 %. Vendor-to-vendor offsets of +-15 % remain: that is the floor
set by loosely described boards, assumed theta-JC and package-side paths (leads, body) the model has no place for.

Reading: today's model over-predicts every board, by about 1.5x on average and 2.5x when the copper is little more
than the pad. Two things are missing: more surface cooling than h = 10 (radiation alone adds about 6 W/m2K; small
boards and hot spots convect better), and more sideways spreading in the glass-epoxy than k = 0.3 (that is the
through-thickness value; FR-4's in-plane value is commonly quoted near 0.8, the fit lands at 0.7-0.8, which is a
physically plausible number, not a fudge, but it also soaks up the lead and body paths near the part).

Curve shape (TI's six-point top-copper curves on one board): vendor theta at 8 mm2 / theta at 645 mm2 = 2.2-2.3; model
4.4-5.1 at h = 10, 4.7-5.5 with h alone, 3.2-3.5 after c. So **the spreading physics is off, not just the level**: h
alone cannot fix the shape, k_FR4 fixes most of it, and a residual trend remains (+19..+35 % at pad-only copper, -16..-25 %
at 1 in2 on the big TI board). Likely causes: a cooling coefficient that rises with local temperature (radiation and
convection are not linear), heat leaving through the leads, and TI's "copper area" definition (a 42 mm2 square is
barely bigger than a DPAK tab pad, yet TI's TO-252 drops 103 -> 87 K/W there, so TI's area probably excludes the pad).

Check set (layer coupling): with the fitted parameters the model **under-predicts** boards where a small top copper
sits over large far-side copper: LT 100-225 mm2 top over a 2500 mm2 back -17 to -35 %, TI bottom-copper rows 7-11 -14 to -41 % (worse as the
bottom copper grows; the half-top / half-bottom rows 12-16 are within -13..+30 %),
ROHM 2s2p -48 % (model 11.5 vs 21.9 K/W). That is the missing layer-to-layer temperature drop (FR-4 through-plane
and via barrels), which a second sheet coupled by k_FR4/d plus vias would add (see research note 10, 2.1).

## Analytic cases and grid (`analytic_results.json`)

| Case | Exact | Model 0.5 mm | Error | 0.25 mm | 1 mm |
|---|---|---|---|---|---|
| plate 100 x 100, uniform heat, P/(2hA) | 50.0 K | 50.8 K | +1.6 % (copper stops 0.5 mm short of the edge) | +1.6 % | +1.4 % |
| fin: 2 mm strip, 1 mm source, infinite fin | 6515 K | 6529 K | +0.2 % | -0.2 % | -7.5 % |
| 4 x 4 mm source on a 200 mm sheet, K0 integral | 350.8 K | 347.8 K | -0.9 % | -0.4 % | -1.8 % |

Energy balance (mean rise = P/2hA) holds to 0.1 % on the plate and the sheet; on the 2 mm strip the mean is 5 % low
because PIL's polygon fill puts about 0.1 mm of board outside each edge (convects, not counted in the mean): a raster
bias that only matters for features a few mm wide. Grid on the vendor boards, 0.5 mm vs 0.25 mm: -1 % with copper
around the pad, -4 to -6 % for pad-only copper (FR-4 dominated); 1 mm: -5 to -13 %. **Solver and grid error at 0.5 mm
are a few %, far below the physics error (tens of %).**

## Limits

- Vendor boards are described loosely (board size missing for TI's LM1117 table, copper extent and vias for LT,
  Rth(j-mb) for Nexperia); several inputs are ASSUMED and marked so in the json. Expect +-20-30 % on any one board.
- The fit covers bare boards in still air with heat entering through a soldered tab or exposed pad. Not covered:
  enclosures (Monolith is sealed), forced air, parts on the far side of a multilayer board, heat through leads only.
- (Superseded 2026-12-26 by the multilayer model above.) The sheet correction needs `K_FR4` 0.70: only through
  `thermal_param.py --kfr4=0.7 ... --h=13.7 --model=sheet`.
- Use: quote rise under pad = model x (1 +- 0.2) for single-layer or full-plane-under-the-part boards; add theta-JC; do
  not quote absolute numbers where the part's copper sits over larger far-layer copper without a layer model
  (under-prediction up to 50 %).
- A measurement on Logan's bench (kct coupon or the first flow board, thermal camera) is still the only way to
  confirm this; vendor data is a second-hand calibration.

Files: `vendor_curves.json`, `make_coupon.py`, `run_cal.py`, `thermal_param.py`, `fit.py`, `analytic.py`,
`calibration.json` (fitted values for the derating skill: multilayer first, legacy under `legacy_sheet`; `fit.py
--calibration` only rewrites that part), `fit_results.json` (every point, every fit),
`analytic_results.json`, `cal.png` (curve shape and parity plot).

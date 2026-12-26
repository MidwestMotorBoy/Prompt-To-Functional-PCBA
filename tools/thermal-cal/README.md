# Thermal model calibration against vendor theta-JA data (2026-12-26)

What: how far off `tools/copper/thermal.py`'s absolute numbers are, measured against published vendor
junction-to-ambient data for power packages on described test boards, and a fitted correction with a residual,
so that the thermal-derating skill can quote absolute K with an error bar instead of "relative only".
Model version calibrated: `thermal.py` at commit `c19b2cf` (unchanged; grid 0.5 mm as `dc_score.py` writes it).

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
- The recommended correction needs `thermal.py`'s `K_FR4` to become 0.70 (a parameter or the constant): this task did
  not edit `thermal.py`. Until it does, `--h=17.9` is the no-code-change option (worse at small copper).
- Use: quote rise under pad = model x (1 +- 0.2) for single-layer or full-plane-under-the-part boards; add theta-JC; do
  not quote absolute numbers where the part's copper sits over larger far-layer copper without a layer model
  (under-prediction up to 50 %).
- A measurement on Logan's bench (kct coupon or the first flow board, thermal camera) is still the only way to
  confirm this; vendor data is a second-hand calibration.

Files: `vendor_curves.json`, `make_coupon.py`, `run_cal.py`, `thermal_param.py`, `fit.py`, `analytic.py`,
`calibration.json` (fitted values for the derating skill), `fit_results.json` (every point, every fit),
`analytic_results.json`, `cal.png` (curve shape and parity plot).

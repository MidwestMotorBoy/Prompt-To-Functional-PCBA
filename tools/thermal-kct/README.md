# kicad-copper-thermal (kct) as a second opinion on our thermal model (2026-12-26)

What: [kicad-copper-thermal](https://gitlab.com/greenscreenflicker/kicad-cop-therm) 0.1.0 (Apache-2.0, alpha), run
independently next to our chain (`tools/copper/cu_dump.py -> dc_score.py --lossmap -> thermal.py`) on
1. the 64 vendor test boards that `tools/thermal-cal` built (three-way: vendor, ours, kct),
2. two real routed boards: PD Tap (`designs/pdtap/layout/pdtap.kicad_pcb`) and Monolith eleventh-opus
   (`/mnt/project-files/layout-bench/eleventh-opus/grade_clean/cu.kicad_pcb`).

kct is a different kind of model: one node per (cell, copper body) **on every copper layer**, bare-FR4 nodes per layer,
via and plated-hole barrels, FR4 through-plane conduction between layers, convection 10 W/m²K top / 8 bottom **plus
radiation** (ε 0.9, secant, iterated), FR4 in-plane k 0.8 / through 0.3, adiabatic board edges, coupled electro-thermal
iteration with R(T). Ours is one 2.5D sheet (all layers merged, isothermal through the thickness), h = 10 both faces,
no radiation, k_FR4 0.3. kct was installed only in `/home/user/venv-kct` in the cloud container (approved).

**Update 2026-12-26:** items 1, 2, 3 and 5 below are now in `tools/copper/thermal.py` (multilayer default, calibrated
in `tools/thermal-cal`; item 4 in part: no heat into no-net pads, optional `"pads": [...]` on a heat entry). Old vs
new on PD Tap and Monolith: `results/ml_vs_sheet_boards.json` and `tools/thermal-cal/README.md`. "ours" below is the
legacy sheet model (`thermal.py --model=sheet`).

## Verdict

- **Not a grader.** Its per-part temperatures depend on how a part's heat is split over its pads, which the config
  cannot set (all pads by area, unconnected pins included: PD Tap's U201 reads 99 K on its no-net EN pad, 34 K on its
  GND pin). A board driven only by part heat gets no temperature in `report.json` at all (only in `view.html`). And it
  is alpha. It runs fast enough (10 s PD Tap, 70 s Monolith), so this is not about speed.
- **Yes as a calibration reference for layer coupling.** Out of the box, with the heat on the tab pad, kct matches the
  vendor boards where the part's copper is smaller than the copper on another layer to **8.9 % RMS** (n = 22). Our
  fitted model reads **-24.5 % mean / 27 % RMS** on the same points, and on the 4-layer boards kct gets 3.6 % RMS against
  our 26 %. That is the missing layer-to-layer ΔT that the calibration suspected. kct can now be the reference for fitting
  a layer term into thermal.py, on any geometry, without waiting for new vendor data.
- **Neither model gets the curve shape.** θ(8 mm²) / θ(645 mm²) on TI's curves: vendor 2.2-2.3, kct 4.3-5.3,
  ours fitted 3.5-3.7. With pad-only copper, kct reads +64 to +122 % high: it has no lead or package-body heat path either.
  Do not use kct for pad-only copper.

### What to change in thermal.py (based on where kct is better)

1. **Layer coupling.** Add at least a second sheet: top copper plus top dielectric over the rest of the board, coupled by
   k_FR4,through / d per cell plus via barrels (k_Cu · barrel area / length). Better: one sheet per copper layer, as kct
   does. Fit or check it against kct (with the heat on the pad only) on the `far_copper_larger` vendor points and on
   PD Tap / Monolith. Expected effect: hot spots over small top copper on a 4- or 6-layer board read 20-50 % higher than
   today's fit, and the board mean is unchanged.
2. **Radiation as its own term**, εσ(T²+Ta²)(T+Ta), iterated (2-3 solves), instead of folding it into h. At
   Monolith's bare-board rises (about 200 K) it is worth about 12 W/m²K, and the fitted h = 13.7 cannot hold that at
   every temperature. At about 30 K rise it changes kct's answer by only 1.5 % between 30 and 60 K (`vendor_kct_dt60.json`).
3. **k_FR4 in-plane 0.8 and h 10 / 8 (top / bottom) as defaults.** These are kct's defaults and agree with the
   calibration's independent fit (k 0.70, h 13.7 ≈ 10 + radiation).
4. **Heat sources on the right pads.** Make `heat(ref, w, why)` accept `pads=[...]`. Default to the pads on power or
   return nets (or the largest pad, i.e. the exposed pad or tab), and never put heat on a no-net pad. Today both models
   share heat by pad area. Ours hides the problem because the merged sheet puts plane copper under every pad. Once a layer
   term is added (item 1), this has to come first, or small signal pads will turn into fake hot spots, as they do in kct.
5. Report the rise under each heat source **per layer** (kct's maps show 30-60 K between F.Cu and In1 under SOT-23 and
   PowerPAK pads).

## 1. Vendor boards, three-way

Same coupons as the calibration (`/home/user/work/thermal-cal/run/boards/*.kicad_pcb`, KiCad's saved fills), heat on
U1, still air, 25 °C, kct defaults. kct is non-linear (radiation), so each board was run at the power that gives the
vendor's board rise of 30 K: P = 30 K / (θJA − θJC). The reading is the max temperature on the U1 pads (from
`view.html`) minus ambient, divided by P. Errors are model/vendor − 1, as in `tools/thermal-cal/fit.py`. Full per-point
table: `results/three_way.txt`; plot: `results/three_way.png`.

| | fit set (n 30) RMS / mean / worst | check set (n 34) | far copper larger (n 22) | 4-layer (n 4) | all but pad-only (n 58) | pad-only ≤ 43 mm² (n 6) |
|---|---|---|---|---|---|---|
| ours h = 10 | 60 / +48 / +151 % | 55 / +28 / +205 % | 18 / +1 / +43 % | 35 / +16 % | 43 / +28 % | 134 / +125 % |
| ours fitted (h 13.7, k 0.70) | **19 / +1 / +45 %** | 26 / −14 / +62 % | 27 / −25 / −48 % | 26 / −21 / −48 % | 21 / −10 % | **34 / +24 %** |
| kct defaults, heat on U1 (tab + SOT-223 pin-2 lead, as the calibration did) | 28 / +12 / +73 % | 49 / +29 / +145 % | 53 / +32 / +145 % | **3.6 / −2 / −7 %** | 36 / +17 % | 71 / +64 % |
| kct defaults, heat on tab pad only | 34 / +16 / +122 % | 35 / +10 / +184 % | **8.9 / +2 / +24 %** | **3.6 / −2 / −7 %** | **17 / +6 / +55 %** | 99 / +81 % |
| kct with our physics (h 10/10, ε 0, k_in 0.3) | 101 / +79 % | 144 / +111 % | 140 / +103 % | 51 / +47 % | 107 / +82 % | 240 / +230 % |

Selected points (K/W, vendor θJA−θJC / ours h10 / ours fit / kct / kct tab-only):

| point | vendor | h10 | fit | kct | kct tab |
|---|---|---|---|---|---|
| TI SOT-223 row 1, 8 mm² top | 124 | 312 | 168 | 215 | 275 |
| TI SOT-223 row 6, 645 mm² top | 54 | 61 | 45 | 47 | 52 |
| TI SOT-223 row 9, pad + 387 mm² bottom, vias | 77 | 76 | 53 | 128 | 73 |
| LT1117 100 mm² top over 2500 mm² back | 44 | 36 | 30 | 101 | 42 |
| ROHM TO-252 2s2p (4-layer) | 21.9 | 13.9 | 11.5 | 21.5 | 21.5 |
| Nexperia LFPAK56 4-layer | 33.0 | 42.6 | 28.0 | 30.7 | 30.7 |

Curve shape, θ at the smallest copper / θ at 1 in²: TI SOT-223 vendor 2.30, ours h10 5.13, fit 3.71, kct 4.61, kct tab
5.29; TI TO-252 vendor 2.23, ours 4.39 / 3.50, kct 4.30.

Reading:
- **"heat on U1" vs "tab only".** make_coupon put SOT-223's pin-2 lead pad into U1 because it has the tab's number.
  Where that lead pad sits outside the copper (LT 100 mm², TI rows 7-11), kct drives about 28 % of the heat into an
  isolated pad and reads it as the part's maximum. That gives the +145 % outliers (93 °C on the lead, 50 °C on the tab).
  Ours does not see this, because in a merged sheet the back copper sits under the lead pad. With heat on the tab only
  (`--tabonly`, which is closest to the vendor setup: the die sits on the tab), kct is the best model everywhere except
  pad-only copper.
- **Multilayer.** Yes: kct's per-layer nodes and via barrels get the ROHM 2s2p and the Nexperia 4-layer boards within 7 %,
  and every "small top copper over big far-side copper" case within +24 %. Ours, fitted, is 25-48 % low there.
- **Small copper.** Both models are too steep. kct with our physics settings (`ourphys`) reads 1.4-2x higher than our
  sheet model on the same coupons. Its two-node-per-dielectric discretisation reaches the lower half of the laminate under
  a small pad only through k_through·A/d over the full dielectric, while ours assumes infinite vertical conduction. The
  truth is between the two. kct's k_in 0.8 plus radiation brings it back to about +12 % on the fit set. On the analytic
  sheet cases kct agrees with the exact answers (4 mm source on a 200 mm sheet: 352.6 K against exact 350.8 K; uniform
  plate: 52.1 K against 50.0 K), so the solvers agree and the difference is only the through-thickness physics.
- **Grid:** 0.25 mm moves kct by −0.4 to −7.6 % (larger on pad-only copper) on TI SOT-223 (`vendor_kct_grid025.json`).
  **Power level:** doubling the rise to 60 K moves it by −0.7 to −1.8 %.

## 2. Real boards

Same board, same terminals and currents (both from `roles.Design` on our constraints), same part heat (`heat()`).
kct runs at window auto, 0.5 mm, 25 °C, defaults; ours at h = 10, and with the calibration (h 13.7, k_FR4 0.70) via
`tools/thermal-cal/thermal_param.py`.

### PD Tap (58 × 36 mm, 6 layers, 1.29 W part heat, 3 A out)

| rise, K | ours h10 | ours fit | kct as declared | kct, U201 heat on pins 1-3 | kct, U201 heat on GND pin |
|---|---|---|---|---|---|
| peak | 37.2 | 28.7 | 99.4 (U201 pad 5, no net) | 63.9 (U201 SW pin) | 47.5 |
| board mean | 31.2 | 22.8 | 20.7 (B.Cu) | 20.7 | 20.7 |
| U201 (0.75 W) | 37.2 | 28.7 | 99.4 (GND pin 33.5, SW 46.9) | 63.9 | 47.5 |
| L201 (0.35 W) | 35.0 | 26.5 | 34.4 | 38.3 | 32.2 |
| Q301 (0.10 W) | 31.0 | 22.6 | 24.0 | 24.4 | 24.2 |
| R301 (0.09 W) | 31.5 | 23.1 | 24.0 | 24.4 | 24.1 |

Copper loss, mW (`dc_score.py` sums each sink terminal alone at its own current; "kct pairs" reproduces that by running
kct stage 1 once per sink terminal and adding; "kct all" is stage 2 with every sink at once, at temperature):

| net | dc_score | kct pairs | kct all |
|---|---|---|---|
| SW | 8.4 | 9.7 | 11.2 |
| 5V_OUT | 4.9 | 3.0 (−39 %) | 3.2 |
| 5V | 3.3 | 3.0 | 3.2 |
| GND | 2.3 | 1.7 (−25 %) | 4.1 |
| VBUS | 1.7 | 1.6 | 1.8 |
| 5V_SW | 0.9 | 0.5 (−42 %) | 0.6 |
| total | 21.5 | 19.5 | 24.0 |

IPC-2152: kct stage 1 flags nothing. The largest track rise is 0.2 K: the 3 A paths are pours, and the flagged segments
are only `neck`/`internal`. Our chain has no per-track IPC check (only `roles.width_mm` for planning and dc_score's peak
A/mm, 4.6 A/mm on 5V_OUT), and nothing here needs one.

### Monolith eleventh-opus (43 × 74 mm, 6 layers, 14.85 W part heat, 0.82 W copper)

Peak: ours h10 289.9, fit 219.9, kct 261.1 K. Mean: 254.8 / 186.0 / 145.5 K (bare board in still air, absurd absolute
values; at 200 K rise kct's radiation adds about 12 W/m²K, so its mean is lower). Per part, kct / ours fit:
Q401 1.17, Q501 1.19 (hot spot on the half-bridge SW pad, 56 K above In1), L401/L501 1.02-1.04, Q402/Q502 1.05,
shunts R424/R427/R524/R527 0.82-0.87, U401/U501 0.80, connectors J401/J501 0.78, Q101/Q102 0.83, RS101 0.82. The part
ranking agrees (Spearman 0.96). Copper loss: dc_score 0.822 W, kct pairs 0.624 W (−24 %), kct all-at-once at
temperature 3.08 W. The GND return net alone accounts for 2.1 W of that 3.08 W: its 26 return terminals add up to 53.5 A
through RS101's copper when all are driven at once, and R is taken at about 200 °C. Nets more than 30 % off in pairs:
CELL_P_RAW −80 % (F102 to J112 wire pad), SW1/SW2 −54 to −64 %, VBUS −33 to −50 %, PPHV −36 to −45 %.

### Why they differ (more than 30 %)

- **Hot spot over small pads (physics, kct closer).** In kct the heat crosses the dielectric to the inner planes:
  under U201 F.Cu reads 47.5 K against In1 39.9 K and B.Cu 27.9 K (GND-pin case), and under Q401 251 K against
  195 K on In1. Our sheet has no such drop. The vendor check set says kct is right about this (section 1).
- **Pad split (an input artefact in both models).** Heat is shared by pad area: U201's EN pad has no net and no copper,
  so kct heats it to 99 K. Ours does the same split but hides it. With the split fixed (`split_heat_pads.py`, which moves
  the non-heat pads to a `REF_NH` footprint), U201 still varies from 47 to 64 K depending on the pins chosen. A per-pin
  split of package heat is the largest uncertainty on small leaded packages, and neither model has a die node.
- **Board mean (physics):** the difference is radiation, which kct has and ours folds into h. ours h10 > ours fit ≈ kct.
- **Copper loss on short nets (definition, not a bug).** kct makes every terminal pad equipotential (each covered cell is
  tied to the terminal node with 10³ copper squares, `network.py` TERMINAL_SCALE). dc_score injects the current evenly
  over the pad's cells and reads the mean pad voltage. On sub-mΩ nets where a pad is as long as the path (5V_SW: Q301's
  5.5 mm² tab to R301; CELL_P_RAW: a wire pad), kct reads 40-80 % lower. A soldered lead is somewhere in between. Grid
  does not close the gap: dc_score at 0.05 / 0.1 / 0.2 mm gives 5.1 / 4.9 / 4.5 mW on 5V_OUT, and kct at 0.5 / 0.25 /
  0.1 mm gives 3.0 / 2.9 / 2.7 mW. On longer copper (SW, 5V) the two agree within −11 to +16 %.
- **"All sinks at once" vs "each alone" (definition).** kct's GND with 26 return terminals at once is 10x dc_score's
  sum. That is not physical either, because the port returns circulate locally. For losses, use pairs, or give kct
  only the terminals that really share a current.

## 3. Runtime and bugs

Runtime (4 cores; kct is single-threaded per run):

| board | kct stage 2 | kct stage 1 | ours (dc_score + thermal) |
|---|---|---|---|
| vendor coupon, 0.5 mm | 6 s median, max 25 s (4 in parallel) | | about 1 s thermal |
| vendor coupon 127 × 114 mm, 0.25 mm | 40-60 s, **3.5-4 GB RAM each** | | |
| PD Tap | 10 s (3 iterations) | 1-2 s | 7 s + 0.7 s |
| Monolith | 70 s (10 iterations) | 3-5 s | 13 s + 0.9 s |

Bugs and limits found (kct 0.1.0, with the input that triggers each):
1. **A board with heat sources only computes but reports nothing, and says it computed nothing.** Input:
   `copper-thermal.yaml` with `heat_sources: {U1: 10}` and no `nets` on any coupon (e.g.
   `thermal-cal/run/boards/ti_lm1117_sot223_6.kicad_pcb`). Result: the check `nets-configured` WARN says "no nets
   configured – nothing was computed", yet stage 2 runs (11 iterations, `heat_flows.sources_w` 10 W, temperature maps in
   `view.html`). `report.json` has no temperature anywhere. Also with nets configured, there is never a per-component
   (heat source) temperature. Workaround: `kct_view.py` decodes the maps from `view.html`.
2. **Part heat goes onto pads with no net and no copper.** Input: PD Tap with `heat_sources: {U201: 0.75}`. U201 pad 5
   (EN, no net) gets 1/6 of the heat and reads 99.4 K, against 33.5 K on the GND pin. There is no way to name the thermal
   pads (a `{w:, pads: [...]}` form, or a die node joining the pads through a package resistance, would fix it).
   Same on coupons where a lead pad of U1 lies outside the copper (LT1117 100 mm²: 93 °C on the lead, 50 °C on the tab).
3. **Memory at a fine grid:** 0.25 mm with `window: full` on a 127 × 114 mm 2-layer board needs about 3.5-4 GB per
   process. Four in parallel were OOM-killed (exit −9) on 15 GB. Not a bug, but nothing warns about it.
4. **Stage-1 loss is not grid-converged on small nets:** PD Tap 5V_SW 0.52 / 0.49 / 0.35 mW and 5V 2.95 / 2.92 / 2.57 mW
   at 0.5 / 0.25 / 0.1 mm (`--pair=0` configs). Probably the equipotential terminal covering more cells as the grid
   refines. Worth reporting upstream with that board.
5. Cosmetic: hotspot labels print losses as `0.00 W` for mW nets. The F.Cu heat map does not mark the SW net's hotspot
   (it is the hottest net) on PD Tap.

Not bugs: `--refill-zones auto` with no KiCad warns in `report.json` and uses the saved fills (we refilled with
kicad-cli in Docker first). A REF.PAD that matches several pads (USB-C `J101.SH`) gives the documented warning.

## How to rerun

```
# vendor boards (needs the coupons from tools/thermal-cal: run_cal.py --build); about 2 min per tag on 4 cores
/home/user/venv-kct/bin/python tools/thermal-kct/run_vendor.py --jobs=4                     # tag default
/home/user/venv-kct/bin/python tools/thermal-kct/run_vendor.py --jobs=4 --tag=tabonly --tabonly
/home/user/venv-kct/bin/python tools/thermal-kct/run_vendor.py --jobs=4 --tag=ourphys \
    --set=ambient.h_bottom_w_m2k=10,ambient.emissivity=0,solver.k_fr4_inplane_w_mk=0.3
/home/user/venv-kct/bin/python tools/thermal-kct/run_vendor.py --jobs=1 --tag=grid025 --grid=0.25 --only=ti_lm1117_sot223
/home/user/venv-kct/bin/python tools/thermal-kct/three_way.py --plot=tools/thermal-kct/results/three_way.png

# a real board: <dir>/<stem>.kicad_pcb (+ .kicad_pro/.kicad_dru) and the design's constraints.json
/home/user/venv-mech/bin/python tools/thermal-kct/compare_board.py <dir> <stem> <constraints.json> \
    --prep --full --stage1 --pairs --fit=13.7,0.70          # Monolith: RETURN_TERMINAL_A=1 (board pack)
python3 tools/thermal-kct/split_heat_pads.py in.kicad_pcb out.kicad_pcb U201=4,5,6 Q301=4   # heat only on the pins left
```

Work files: `/home/user/work/kct/` (`vendor/<tag>/<case>/`, `pdtap/`, `pdtap/split/`, `pdtap/split_gnd/`, `monolith/`,
`analytic/`).

## Files

- `to_kct_yaml.py`: our constraints to `copper-thermal.yaml`, generic over the constraints format. It uses
  `roles.Design`, so the terminals, currents, return net and `heat()` match `dc_score.py` / `thermal.py`. `--pair=k`
  gives dc_score's one-terminal-at-a-time definition.
- `kct_view.py`: decodes kct's temperature maps from `view.html` (uint16, 0.1 K).
- `run_vendor.py`, `three_way.py`: section 1. `compare_board.py`, `plot_boards.py`: section 2. `split_heat_pads.py`:
  moves a part's non-heat pads into `REF_NH` (a text edit; KiCad 10's pcbnew returned bare SWIG objects after a footprint copy).
- `results/`: `three_way.{json,txt,png}`, `vendor_kct_{default,tabonly,ourphys,grid025,dt60}.json`,
  `pdtap_compare.json`, `pdtap_U201pins123_compare.json`, `pdtap_U201gnd_compare.json`,
  `monolith_eleventh_opus_compare.json`, the two generated `*_copper-thermal.yaml`, `boards.png`, and heat maps
  (`pdtap_kct_F_Cu.png`, `pdtap_kct_In1_Cu.png`, `pdtap_U201pins123_kct_F_Cu.png`, `pdtap_ours_fit.png`,
  `monolith_kct_F_Cu.png`, `monolith_ours_fit.png`), `analytic_disc_kct_report.json`.

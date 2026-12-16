# Rubric: gate and points (as computed by tools/layout/grade/score.py)

Same formulas as `tools/grade/score.py` (the 11-18 grading, Cleanliness revised 2026-12-06). The numbers in the
formulas below (4.87 nH, 1.1 W, 7 loops, 290 K, $77) are Monolith's scale. A board pack may give its own scales; where
it does not, Ringing and Losses points say nothing off Monolith (PD Tap scored full points on both without
meaning) and only the gate and the raw numbers transfer.
`clip(x, a, b)` = x limited to [a, b]. Inputs come from `metrics.json`.

## Gate (pass/fail; a failed gate means the board is not done, whatever the points)

| Check | Pass when | Source |
|---|---|---|
| KiCad unconnected | 0 with saved fills and 0 after refill | `drc.json`, `drc_refill.json` (`unconnected_items`) |
| DRC errors, saved fills | 0 errors, template rules | `drc.json` |
| DRC errors, refilled | 0 errors | `drc_refill.json` |
| Power opens | every open is in the allowed list (`--allow-open`; Monolith default `3V3:L201`) | `dc.json` per net `open` |
| Hot loops tier 1 | every loop of `HOT_LOOPS` passes (Monolith: 7 of 7) | `hot_gate.log` (power_gate.py) |
| Top side only | no movable part on the bottom side (placement rules `top_only`; added 2026-12-07) | `cu.kicad_pcb` footprints against the rules' fixed list (`metrics.json: bottom_parts`) |

The 11-18 grading gated on saved-fill DRC and unconnected only and allowed any 3V3 open; this gate is stricter
(refilled run and the open's part both checked). Every graded board passed both versions.

## Points

| Line | Max | Formula | Facts used |
|---|---|---|---|
| Completion | 15 | 15 - 0.2 unc - 0.5 drc - 0.015 cw - 0.02 dangling - 0.5 isolated | unc = KiCad unconnected, drc = errors (saved fills), cw = `connection_width` warnings, dangling = track + via dangling, isolated = `isolated_copper` |
| Ringing | 20 | 20 - 5.65 (nH - 4.87) (Monolith scale; before the 2026-12-15 solver fix 20 - 5 (nH - 5.5), sums now read 0.885x) | nH = sum of the loop totals (tier-2 score in `hot_gate.log`) |
| Losses | 15 | 15 - 15 (W - 1.1) - 0.05 max(0, rise - 290) (Monolith scale) | W = all-copper DC loss, rise = peak of the thermal model (K) |
| Placement | 15 | input `--placement-points` | judged from `place.png` (placement-checklist.md) |
| Noise | 10 | 10 - sum_mV/150 - i2c_max/40 - 0.2 n10 - 0.5 cross_mm | over analog, sense, feedback and I2C nodes: sum of worst steps, worst I2C step, count over 10 mV; cross_mm = analog/I2C track directly over/under switch copper on the next layer (`expo.py`) |
| Cleanliness | 10 | angles + stairs + squiggle + widths | |
|  - angles | 3 | 3 - (off-45 signal segments per m of all track) / 40 | `clean.offangle_signal_n`, `clean.track_mm` |
|  - stairs | 2.5 | 2.5 - (staircase runs per m of signal track) / 40 | `clean.stair_runs_per_m` (`stairs.py`) |
|  - squiggle | 2 | 2 - 2 (detour - 1.05) - 1.5 (bends/mm - 0.35) | `tidy.detour` (signal length / pad tree), `tidy.bends_per_mm` |
|  - widths | 2.5 | 2.5 cls - wsteps/40 | cls = share of track on its netclass's main width, wsteps = width steps > 1.6 mm from any pad |
| Manufacturability | 5 | 5 - 0.01 cw - 0.02 dangling - 0.3 isolated - 0.5 drc | |
| Cost | 5 | q = USD / 77: 5 if q <= 1; 5 - 2.5 (q - 1) if q <= 2; max(0, 2.5 - 1.25 (q - 2)) | input `--cost-usd` (`--ref-usd` changes the 77) |
| Reusability | 5 | input `--reuse-points` | see below |

Every line is clipped to [0, max]. Signals = nets without a real pour (fills over 3 mm²); power and pour nets are
left out of angles, stairs, squiggle (that copper is what the loss and loop solvers scored).

Reusability, as graded: 4 = one agent, one command loop, own router, written skill notes; 3.5 = rule-based or
byte-for-byte rebuild but finished by hand files or not reproducible from the repo; 3 = generic tool not carried
through; 2.5 = chained hand passes.

## Reading score.json

```
gate          pass | FAIL | incomplete (copied from gate.json)
completion .. reuse   points per line (null = input missing or step not run)
clean_parts   {angles, stairs, squiggle, widths}
auto_total    sum of the lines that have a value; auto_max: their maximum
missing       lines with no value (e.g. ringing without --hot, placement without --placement-points)
total         auto_total when nothing is missing, else null
facts         unconnected, drc, nH, loss_W, rise_K, an_sum_mV, i2c_max_mV, n10, cross_mm, same_mm, usd, x_ref,
              offsig, detour, bends_per_mm, wsteps, short, stairs, stairs_per_m, cls, vias, connection_width_warn ...
```

What moves each line most, from the graded boards: Ringing = the hot-loop capacitors at the switch pads with
their ground vias beside them (B 5.56 nH, E 6.77 nH: 6 points apart). Losses = unbroken pack and ground sheets
(D lost 12 points to a pack strap that gave way to signals). Noise = one via or short stretch within 1 mm of
switch copper per noisy victim (move it 0.3 to 1 mm). Cleanliness = one width per netclass, 0/45/90 only, no
staircases.

## Check against stored grades (2026-12-06, this kit)

(A record of a check made in the full repository; the stored boards and grades are not in a bench checkout.)

Board E (`/mnt/project-files/layout-cleanup/E_clean.kicad_pcb`, `--hot`, `COUP_RASTER=peec`, placement 10,
cost $77, reuse 4) against `docs/layout-cleanup/scores_clean.json` E2: see `tools/layout/docs/grade.md`
for the table: every line identical on E; on B identical except Noise (old solve box, see solvers.md). With the
default `edge` raster only Noise moves (E 4.91 to 5.11).

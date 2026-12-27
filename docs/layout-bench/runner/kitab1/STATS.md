# kitab1

Kits: old at 6cf407f, new at 597d73d; prompt sha256 f29cc9ffd951, 2 arms x 5 boards x 3 repeats.

## Gate (pass = lead regrade gate pass)

| arm | runs | passes | pass rate | pass@3 | pass^3 | boards with n >= 3 |
|---|---|---|---|---|---|---|
| new | 15 | 15 | 1.00 | 1.00 | 1.00 | 5 |
| old | 15 | 15 | 1.00 | 1.00 | 1.00 | 5 |

pass^3: chance that 3 runs in a row all pass, per board, averaged over boards (needs >= 3 runs on a board).

## pct (higher is better)

| board | new n / mean / sd | old n / mean / sd |
|---|---|---|
| hbridge | 3 / 95.30 / 3.71 | 3 / 96.28 / 1.02 |
| hvboost | 3 / 93.76 / 1.07 | 3 / 93.41 / 2.64 |
| pdtap | 3 / 98.87 / 0.13 | 3 / 99.04 / 0.77 |
| sensor | 3 / 97.12 / 0.12 | 3 / 97.51 / 1.39 |
| usbdev | 3 / 97.70 / 0.41 | 3 / 97.24 / 0.89 |

run-to-run sigma (pooled within arm and board): 1.626
paired new - old over 5 boards: -0.144 (runs 15 vs 15)
  95 % interval, these boards (t, df 20, pooled sigma): [-1.383, +1.095]
  95 % interval, boards like these (bootstrap over boards): [-1.422, +1.114]
  sign-flip p over boards = 0.625 (smallest possible with 5 boards: 0.062)
  verdict at 95 %: not settled (interval spans 0)
  to see a pct difference of 0.5 with 80 % power: 34 runs per arm per board (5 boards)
  to see a pct difference of 1 with 80 % power: 9 runs per arm per board (5 boards)
  to see a pct difference of 2 with 80 % power: 3 runs per arm per board (5 boards)
  to see a pct difference of 3 with 80 % power: 1 runs per arm per board (5 boards)

## loop (lower is better)

| board | new n / mean / sd | old n / mean / sd |
|---|---|---|
| hbridge | 3 / 0.54 / 0.05 | 3 / 0.48 / 0.03 |
| hvboost | 3 / 0.20 / 0.03 | 3 / 0.19 / 0.01 |
| pdtap | 3 / 0.18 / 0.01 | 3 / 0.21 / 0.04 |
| sensor | 3 / 0.27 / 0.08 | 3 / 0.31 / 0.03 |
| usbdev | 0 / - / - | 0 / - / - |

run-to-run sigma (pooled within arm and board): 0.042
paired new - old over 4 boards: +0.002 (runs 12 vs 12)
  95 % interval, these boards (t, df 16, pooled sigma): [-0.035, +0.038]
  sign-flip p over boards = 1.000 (smallest possible with 4 boards: 0.125)
  verdict at 95 %: not settled (interval spans 0)

## loss (lower is better)

| board | new n / mean / sd | old n / mean / sd |
|---|---|---|
| hbridge | 3 / 0.51 / 0.01 | 3 / 0.50 / 0.05 |
| hvboost | 3 / 0.18 / 0.07 | 3 / 0.15 / 0.02 |
| pdtap | 3 / 0.51 / 0.01 | 3 / 0.44 / 0.02 |
| sensor | 3 / 0.17 / 0.14 | 3 / 0.25 / 0.00 |
| usbdev | 3 / 0.17 / 0.08 | 3 / 0.22 / 0.12 |

run-to-run sigma (pooled within arm and board): 0.070
paired new - old over 5 boards: -0.006 (runs 15 vs 15)
  95 % interval, these boards (t, df 20, pooled sigma): [-0.060, +0.047]
  95 % interval, boards like these (bootstrap over boards): [-0.076, +0.061]
  sign-flip p over boards = 0.875 (smallest possible with 5 boards: 0.062)
  verdict at 95 %: not settled (interval spans 0)

## rise (lower is better)

| board | new n / mean / sd | old n / mean / sd |
|---|---|---|
| hbridge | 3 / 0.76 / 0.02 | 3 / 0.78 / 0.01 |
| hvboost | 3 / 0.83 / 0.01 | 3 / 0.85 / 0.05 |
| pdtap | 3 / 0.77 / 0.03 | 3 / 0.72 / 0.02 |
| sensor | 3 / 0.52 / 0.01 | 3 / 0.49 / 0.01 |
| usbdev | 3 / 0.65 / 0.02 | 3 / 0.66 / 0.01 |

run-to-run sigma (pooled within arm and board): 0.024
paired new - old over 5 boards: +0.005 (runs 15 vs 15)
  95 % interval, these boards (t, df 20, pooled sigma): [-0.013, +0.023]
  95 % interval, boards like these (bootstrap over boards): [-0.023, +0.035]
  sign-flip p over boards = 0.812 (smallest possible with 5 boards: 0.062)
  verdict at 95 %: not settled (interval spans 0)

## noise (lower is better)

| board | new n / mean / sd | old n / mean / sd |
|---|---|---|
| hbridge | 3 / 1.36 / 1.06 | 3 / 0.86 / 0.08 |
| hvboost | 3 / 0.83 / 0.09 | 3 / 0.81 / 0.04 |
| pdtap | 3 / 0.53 / 0.02 | 3 / 0.52 / 0.14 |
| sensor | 3 / 0.29 / 0.18 | 3 / 0.35 / 0.18 |
| usbdev | 0 / - / - | 0 / - / - |

run-to-run sigma (pooled within arm and board): 0.391
paired new - old over 4 boards: +0.117 (runs 12 vs 12)
  95 % interval, these boards (t, df 16, pooled sigma): [-0.222, +0.456]
  sign-flip p over boards = 0.625 (smallest possible with 4 boards: 0.125)
  verdict at 95 %: not settled (interval spans 0)

## minutes (lower is better)

| board | new n / mean / sd | old n / mean / sd |
|---|---|---|
| hbridge | 3 / 103.00 / 13.23 | 3 / 117.00 / 22.87 |
| hvboost | 3 / 76.33 / 14.29 | 3 / 63.33 / 8.14 |
| pdtap | 3 / 54.33 / 3.51 | 3 / 54.00 / 8.72 |
| sensor | 3 / 53.67 / 11.15 | 3 / 60.00 / 7.55 |
| usbdev | 3 / 56.00 / 6.08 | 3 / 51.33 / 6.66 |

run-to-run sigma (pooled within arm and board): 11.488
paired new - old over 5 boards: -0.467 (runs 15 vs 15)
  95 % interval, these boards (t, df 20, pooled sigma): [-9.217, +8.283]
  95 % interval, boards like these (bootstrap over boards): [-11.985, +10.944]
  sign-flip p over boards = 0.875 (smallest possible with 5 boards: 0.062)
  verdict at 95 %: not settled (interval spans 0)

## tool_uses (lower is better)

| board | new n / mean / sd | old n / mean / sd |
|---|---|---|
| hbridge | 3 / 76.67 / 37.07 | 3 / 91.33 / 60.19 |
| hvboost | 3 / 86.00 / 23.90 | 3 / 81.33 / 35.23 |
| pdtap | 3 / 47.67 / 46.76 | 3 / 53.33 / 46.46 |
| sensor | 3 / 66.33 / 21.50 | 3 / 56.67 / 24.58 |
| usbdev | 3 / 50.67 / 40.50 | 3 / 45.00 / 40.58 |

run-to-run sigma (pooled within arm and board): 39.380
paired new - old over 5 boards: -0.067 (runs 15 vs 15)
  95 % interval, these boards (t, df 20, pooled sigma): [-30.062, +29.929]
  95 % interval, boards like these (bootstrap over boards): [-29.793, +29.240]
  sign-flip p over boards = 1.000 (smallest possible with 5 boards: 0.062)
  verdict at 95 %: not settled (interval spans 0)

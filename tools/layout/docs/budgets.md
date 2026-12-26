# budgets.json: what a design asks of its layout

A design states its own limits in `designs/<board>/budgets.json`, written with the circuit code. The grade then
scores a board against those limits instead of scales taken from another board, and checks the layout rules the
file lists. Without the file nothing changes: the grade uses the pack's `rubric.json` or the derived scales
(`board-pack.md`).

- Where: board pack variable `BOARD_BUDGETS`; default `budgets.json` in the design folder that holds
  `out/constraints.json` (`designs/<x>/budgets.json`). `BOARD_BUDGETS=` (empty) grades without it.
- Read by: `grade/score.py` (points, margins, gate line), `tools/copper/dc_score.py` (`modes`),
  `grade/rules_check.py` (`rules`), `layout.sh rules`.
- In the repository: `designs/hbridge/budgets.json`, `designs/pdtap/budgets.json`. Monolith has no design folder in
  this form (its constraints are `tools/floorplan/example/monolith/`), so it stays on its pinned `rubric.json`.
- Tests: `python3 tools/layout/grade/tests/test_rules.py` (hand-made boards in `grade/tests/boards/`, every
  distance stated in `make_boards.py`).

## Schema

Every key is optional. Keys that start with `_` and every `why` are text for people.

```json
{
  "operating_point": "24 V in, 10 A motor current, 25 C ambient",
  "loss": {"copper_w_max": 0.60, "why": "0.25 % of 240 W output"},
  "rise_k_max": 75, "rise_why": "...",
  "modes": [
    {"name": "forward", "share": 0.5, "currents": {"MOT_A": 10, "VM": 10}, "off": ["Q203", "Q202"], "why": "..."},
    {"name": "reverse", "share": 0.5, "currents": {"MOT_A": 10, "VM": 10}, "off": ["Q201", "Q204"]}
  ],
  "loops": {"HL_BUCK": {"nH_max": 3.0, "why": "..."}},
  "noise": {"default_mV": 10, "victims": {"FB_3V3": 20, "SNS_P": {"mV": 5, "why": "..."}}},
  "rules": [ {"kind": "...", "hard": true, "why": "...", "id": "optional name"} ]
}
```

| Key | Meaning |
|---|---|
| `operating_point` | text: the load, supply and ambient the numbers are for |
| `loss.copper_w_max` | budget for the copper (board) loss in W at the operating point: the sum over the power nets and the return net of `dc_score.py` |
| `rise_k_max` | limit for the hottest copper's rise over ambient, K (`thermal.py`, `max_rise_K`) |
| `modes` | operating modes of the DC loss model, see "Operating modes" |
| `loops.<name>.nH_max` | a hot loop's own inductance limit (name as in the constraints, or its last part: `HL_5V` for `Port 1/HL_5V`). Default: the tier-1 limit the hot-loop gate computes for the loop (`hot_gate.json`, `limit_total_nH`) |
| `noise.default_mV`, `noise.victims.<net>` | pickup limit per victim net in mV (a number, or `{"mV": n, "why": ...}`); `default_mV` (10 when not given) for the scored victims not named. A named net is scored even when its category is not a scored one |
| `rules` | layout rules that are not switching power, see "Rules" |

Differences from the draft spec (`BUDGETS-SPEC.md`, 2026-12-16), all additions: `rise_why`; `why` in a mode; a noise
victim may be an object with `mV` and `why`; rule keys `id`, `from`, `to`, `len_mm_min`, `gap_tol_mm`,
`coupled_share_min`, `same_layers`, `plane`, `plane_end_mm` (diff_pair), `skip_plane_layers`, `hull` (no_cross),
`layers`, `ignore` (clearance), `allow_nets`, `allow_parts` (keepout), `mm_min`, `from`, `to` (len), `return_net`,
`return_mm_max` (decouple), the kind `impedance`. A file written to the draft is valid as it is.

## Points with a budgets file

`score.json` has `scales.source = "budgets"`, `scales.lines` (which lines took their points from the file) and
`margins`. The line maxima are the old ones.

| Line | Formula | Full marks | Zero |
|---|---|---|---|
| Ringing /20 | 20 x mean over the loops of clip((limit - L) / (0.5 x limit), 0, 1); a declared loop with no result counts 0 | every loop at half its limit or less | every loop at its limit |
| Losses /15 | 15 x clip((1.5 x budget - W) / budget, 0, 1) - 15 x clip((rise - rise_k_max) / (0.5 x rise_k_max), 0, 1) | half the budget, rise within its limit | 1.5 x the budget, or a rise 1.5 x its limit |
| Noise /10 | 10 x mean over the victims of clip(2 x (1 - mV / limit), 0, 1); 10 when there is no victim | every victim at half its limit | every victim at its limit |
| Rules /10 | 10 x share of the soft rules met (a rule that could not be checked is not met) | all met | none met |

- Losses stays on the rubric formula when the file has no `loss.copper_w_max`. The rise term applies only when
  `rise_k_max` is given.
- Ringing and Noise are budget lines whenever the file exists (defaults: the tier-1 limit, 10 mV).
- The Noise line with budgets does not use the rubric's exposure term (`cross_mm`) or its I2C and over-10-mV terms.
- `Rules /10` exists only when the file has at least one soft rule. The total is then out of 110; without hot
  loops it is out of 80 (90 with rules). `score.json` has `max_total` and `auto_pct` (automatic points as a
  percentage of the automatic maximum) so boards with different lines can be set side by side.
- A board whose constraints declare no hot loop: gate line `hot_loops_tier1` passes as "no loops declared", there
  is no Ringing line, `grade --hot` and `layout.sh hot` say so and solve nothing.

### margins

`score.json: margins` holds measured against budget for every budget and rule, for a suite report:

```json
"margins": {
  "loops":   {"HL_HB_A": {"measured": 2.08, "budget": 6.0, "ratio": 0.3467, "unit": "nH", "budget_from": "budgets.json", "points_share": 1.0}},
  "loss":    {"measured": 0.28, "budget": 0.6, "ratio": 0.4667, "unit": "W", "modes": {"combine": "share-weighted sum", "loss_W": {"forward": 0.2826, "reverse": 0.2773}}},
  "rise":    {"measured": 54.9, "budget": 75, "ratio": 0.732, "unit": "K", "board_mean_K": 50.1},
  "victims": {"SNS_P": {"measured": 2.8, "budget": 3, "ratio": 0.9333, "unit": "mV", "cat": "Current sense", "budget_from": "budgets.json"}},
  "rules":   {"decouple:C402>U401.VDD": {"kind": "decouple", "hard": false, "ok": false, "measured": 3.891, "budget": 3, "ratio": 1.297, "unit": "mm", "where": {"x": 111.32, "y": 124.9, "layer": "F.Cu"}, "checks": [...]}}
}
```

`ratio` is the share of the budget used: measured / budget, and budget / measured for a minimum (clearance, the
coupled share of a pair). 1 or less meets the budget everywhere. A rule's `measured`, `budget` and `ratio` are
those of its failing check that is furthest over (else its tightest check); `checks` has all of them. A check
whose limit is 0 (`no_cross`, `keepout`, the plane under a pair) has ratio 0 when met and no ratio when not: read
`ok` and `measured`. A victim
named in the file that the coupling solve does not list has `measured: null` and a note.
`score.md` prints the same as a list under the table.

## Operating modes (DC loss)

Without `modes` the DC model is the old one: per net, the terminal with the largest current is the source, every
other series terminal carries its own declared current from it, and the losses add. On an H-bridge that runs both
high-side FETs at 10 A at once.

With `modes`, `dc_score.py` runs the whole solve once per mode:

- `currents`: constraints net name -> A, in place of the net's declared `current_a` for this mode. Only nets that
  already declare a current can be set (others: `WARN MODE` in `dc.log`, ignored).
- `off`: parts that carry no current in this mode. Their terminals are left out of every net, so the source of a
  net may change (MOT_B is fed from the motor terminal when its high-side FET is off).
- Loss per net and in total: the sum of share x loss over the modes when every mode has a `share`; otherwise the
  loss of the one mode with the largest total (`combine` in `dc.modes.json` and in `margins.loss.modes` says which).
  Shares are not normalised: shares that add to less than 1 mean no copper loss for the rest of the time.
- `dc.json` keeps one record per net (the record of that net's heaviest mode, with the combined `loss_W`, `modes`:
  loss per mode, the union of the opens, the largest drop). `dc.modes.json` has every mode in full.
- The loss map for the thermal solve is combined the same way; the current map for the router (`--jmap`) is the
  largest over the modes.
- `dc_score.py` reads the modes wherever the kit calls it with the pack's environment (`layout.sh place`, `score`,
  `loss`, `grade`), so the loss is the same number at every stage. `--budgets=` (empty) turns them off.

What is approximated:

- A mode is steady DC through the parts left on. What happens inside a PWM period (the other FET of a leg carrying
  the current during the off time) is not modelled unless it is written as modes of its own with their shares.
- Within a mode the old rule still holds: each terminal is solved alone against the net's source and the losses
  add. Where two paths share copper this is an upper bound.
- A part switched off in every mode is never checked for an open path.
- The modes change the copper loss only. Part heat (`constraints heat`), the hot loops and the coupling solve do
  not know them: the thermal solve still adds the declared heat of every part, on or off.
- Copper at 20 C; no skin effect.

## Rules

`grade.sh` runs `rules_check.py` on the board when the file has `rules` and writes `rules.txt` (one line per rule)
and `rules.json`. `layout.sh rules <run> [board]` prints the same lines for any board of a run in seconds, without
KiCad. On a placed board (`cu`, `bare`; `--stage placed`) only `near`, `keepout` and the distance part of
`decouple` are judged; the other rules print `n/a`.

```
RULE FAIL  soft decouple:C402>U401.VDD: distance 3.891 mm (max 3) FAIL [C402.1 to U401.4, pad centres]; return 0.09 mm (max 2) ok [C402.2 (GND): via at (112.95, 124.95)] | at (111.32, 124.9) F.Cu   (100 nF at the MCU supply pin)
RULES 0 of 0 hard met, 3 of 7 soft met
```

- `"hard": true`: the rule is a gate matter. All hard rules together are the one gate line `design_rules`, which
  names the failing ones. Soft rules give the line `Rules /10`.
- `ERROR`: the rule cannot be checked (a net or part that is not on the board, an unknown or missing key, a net
  that is not routed). It counts as not met, hard or soft. Keys are checked for spelling so that a mistyped limit
  is never skipped in silence.
- Names: a net by its design name (`USB_DP` finds `USB_DP`, `/USB_DP` or the one net ending in `/USB_DP`); a pin as
  `REF.PIN` where PIN is a pad number, the footprint's pin name, a name in the constraints' `pin_pads`, or the name
  of the net on that pad; a part as `REF`.
- Coordinates are those of the board file (KiCad page coordinates, as `mech.json` and `layout.sh view`).
- Plane layers: the inner layers typed `power` in the board's layer table, or `PLANE_LAYERS`.
- The rule's id is `id` when given, else made from its kind and names (`diff_pair:USB_DP/USB_DM`).

### diff_pair

`{"kind": "diff_pair", "nets": ["P", "N"], "skew_mm_max": 1.0, "len_mm_max": 60, "vias_max": 2, "gap_mm": 0.2}`

| Check | Measured | Limit |
|---|---|---|
| skew | difference of the two routed lengths | `skew_mm_max` |
| len | the longer routed length (`len_min`: the shorter) | `len_mm_max`, `len_mm_min` |
| vias | vias on each net, the larger count | `vias_max` |
| layers | the two runs use the same set of layers | always, unless `"same_layers": false` |
| gap | share of the run where the copper gap to the other net's track on the same layer is within `gap_tol_mm` (default the larger of 0.05 mm and a quarter of the gap) of `gap_mm`; the smaller share of the two nets | `coupled_share_min`, default 0.6; only with `gap_mm` |
| plane | longest stretch of either run with no zone copper of one net on the reference layer under it, not counting what lies within `plane_end_mm` (default 1.0) of the copper of a pad or via of the pair | 0 (0.05 mm tolerance); `"plane": false` turns it off |

Routed length: the shortest way along the net's tracks between two of its pads; by default the two pads that are
farthest apart along the tracks, or `from` and `to` (a part or pin each). A run that passes through a pad (a
connector pin, a protection diode) crosses it in a straight line; at the two end pads the distance from the track
end to the pad centre is added. The reference layer of a track is the neighbouring layer in the stack that is a
plane layer; without one next to it, the neighbour with the most pour copper (the line says so).

Blind spots: via barrels add no length. Length is geometric, not delay: inner and outer layers count the same.
Skew is the total only, not where along the run it builds up, and serpentine compensation is not judged. Series
parts split a pair into two nets: write one rule per section. The gap is measured to the partner only, not to
other copper beside the pair, and impedance is not judged here (the `impedance` rule below does that).
The plane check sees filled zones only (a plane drawn as tracks is not seen), takes the one net that
covers most of the run (a run that changes from one plane net to another is reported as a gap), does not check
that return vias sit beside the pair's own layer change, and on a board with no plane layer it is not judged.
All vias of a net count, also those on a stub.

### near

`{"kind": "near", "part": "Y1", "to": "U1.XIN", "mm_max": 6}`

The smallest distance from a pad centre of `part` to a pad centre of `to` (each a part or a pin). When the two
share a net, only pads on shared nets are compared (the crystal's XIN pad to the IC's XIN pin).

Blind spots: centre to centre, so large pads read farther apart than their copper is; nothing about the route
between them (length: `len`), the side of the board, or what lies in between.

### no_cross

`{"kind": "no_cross", "under": ["Y1", "C10", "C11"], "allow_nets": ["XIN", "XOUT", "GND"]}`

Track length and via count of every net not allowed that lies under the named parts, on all copper layers
(`layers`: a list; `"skip_plane_layers": true` leaves the plane layers out). Under a part: inside the convex hull of
its courtyard (its pads when it has none), grown by half the track width; `"hull": true` takes the hull round all
the named parts together, so the space between them counts too. `allow_nets` defaults to the nets on the named
parts' own pads. A through via counts on every layer.

Blind spots: pours and pads of other nets are not counted (use `keepout` or `clearance`); the courtyard hull of an
L-shaped part covers more than the part; nothing beside the parts is seen, only under them.

### clearance

`{"kind": "clearance", "nets": ["HV", "HV_SW"], "to": "*", "mm_min": 1.5}`

The smallest copper-to-copper distance, on the same layer, between any copper of the named nets (pads, tracks,
vias, filled zones) and any copper of every other net, including copper with no net; `to` may list nets instead
of `*`. The named nets are one group: distances among them are not checked. Every copper layer (`layers`: a
list). The line gives the worst pair, its place (midway between the two edges, with the layer) and how many pairs
are under the limit; `rules.json` lists the five worst. `"ignore": ["U1", "D3.2"]` leaves pads of those parts or
pins out of the other side (a package whose own pin pitch is under the limit).

Blind spots: same layer only: nothing through the board from layer to layer (a via counts with its full pad on
every layer it passes, a plated pad likewise); board edge, slots, unplated holes and
mounting hardware are not seen; no creepage along the surface round a slot, no coating or altitude factors; pad
shapes are the copper pad (custom pads: anchor and polygon primitives only; trapezoid as its box), solder mask is
ignored; zones are taken as filled in the file (a stale fill is measured as it is saved; the grade's refilled DRC
is separate); arcs are two chords.

### keepout

`{"kind": "keepout", "box_mm": [x0, y0, x1, y1], "layers": "*", "what": ["copper", "parts"]}`

Counts, inside the box: copper objects (pads, tracks, vias, zone fills that reach into it) on the layers, and
parts whose courtyard hull reaches into it (top-side parts for `["F.Cu"]`, bottom for `["B.Cu"]`, both otherwise;
a part with plated holes on either). `allow_nets`, `allow_parts` exempt what belongs there (an antenna and its feed).

Blind spots: a rectangle only, axis-aligned; part height is unknown, so "nothing taller than" cannot be asked;
silkscreen and holes are not seen.

### len

`{"kind": "len", "nets": ["QSPI_CLK"], "mm_max": 15}`

Routed pad-to-pad length of each net as for `diff_pair` (`from`, `to` optional; `mm_min` for a minimum). The line
also gives all track of the net when that is longer (stubs, branches).

Blind spots: a net joined through a pour has no routed length (the rule is an ERROR, not a pass); via barrels add
nothing; a series resistor ends the net, so a clock through one is two rules or the sum is not checked.

### decouple

`{"kind": "decouple", "pin": "U1.VDD", "cap": "C5", "mm_max": 3}`

`distance`: pad centre of the capacitor's pad on the pin's net to the pin's pad centre. `return`: the capacitor's
other pad (`return_net` to name it) has a filled pour of its net on it, is a plated pad, or has a via of its net
within `return_mm_max` (default 2 mm) of the pad centre. On a placed board only the distance is judged.

Blind spots: the via is found by distance, not by following the track to it, and what the via lands on is not
checked (that it reaches a plane). Nothing about the track from capacitor to pin: its length and width, or
whether the supply reaches the pin through the capacitor or past it. Capacitor value and package are not judged.

### impedance

`{"kind": "impedance", "nets": ["USB_DP", "USB_DM"], "zdiff_ohm": 90, "tol_pct": 15}` (a pair) or
`{"kind": "impedance", "nets": ["CLK"], "z0_ohm": 50, "tol_pct": 10}` (single-ended, one or more nets).
Code: `grade/rules_si.py`; the field solver and the stack reader: `tools/layout/si/README.md`.

Every track segment of the nets (all of their tracks, stubs included; `layers` keeps only those layers) is solved
with the kit's 2-D field solver from its width, its layer and the board's stack. For a pair the copper gap to the
nearest track of the partner on the same layer is taken every 0.1 mm along the track; the pair line at that point is
solved for the mean of the two widths at that gap. A gap of 1 mm or more, or no partner track on the layer, counts as
two uncoupled lines (Zdiff = 2 Z0).

| Check | Measured | Limit |
|---|---|---|
| share | share of the length (both nets added) whose Z is within `tol_pct` (default 10) of the target | `share_min`, default 0.8 |
| worst | the Z furthest from the target, with its net, width, gap and place (the rule's `where`) | none (shown) |
| mean | length-weighted mean Z | none (shown) |

Stack: the board's own `(setup (stackup ...))` block (Board Setup > Physical Stackup), else the default stack for its
layer count (4 layers: JLCPCB JLC04161H-7628, 0.2104 mm prepreg er 4.4 under each outer layer, 1.065 mm core er 4.6,
35 um outer and 15.2 um inner copper, 15 um mask er 3.8; these numbers are UNVERIFIED against JLCPCB). The line
says which (`board stack` or the default's name). Mask er is 3.8 when the block gives none (the pack templates give
only the 10 um thickness). Reference planes: the inner layers typed `power` or `mixed` in the layer table (else
`PLANE_LAYERS`, else every other copper layer), the nearest one on each side of the track; `refs` names them.

Blind spots: the solve is quasi-static, lossless and per cross-section: no dispersion, no via or pad
discontinuity, no effect of other nets' copper or pours on the same layer beside the track (a coplanar ground pour
lowers Z), no plane gaps under the track (the `diff_pair` plane check does that). The gap is the distance to the
nearest partner copper, so the end of a partner track within 1 mm counts as coupling. Widths are the drawn
widths (no etch). A pair with unequal widths is solved at their mean.

For width and gap before routing: `python3 tools/layout/si/zcalc.py <board.kicad_pcb> --diff 90 --write-pro
--class USB` writes the net class (`tools/layout/si/README.md`).

## Checklist for a design

1. Write `designs/<x>/budgets.json` beside `top.py` with an `operating_point`, a `loss` budget and its `why`,
   `rise_k_max`, limits for the loops that matter, pickup limits for the victims, and the rules the circuit
   really has. State where each number comes from.
2. A bridge or anything with exclusive current paths: `modes`.
3. `layout.sh rules <run> cu` after `place`; `layout.sh grade <run> --hot` on the routed board; read `rules.txt`
   and the budget list under the table in `score.md`.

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
`return_mm_max` (decouple). A file written to the draft is valid as it is. Kinds added later: `impedance`
(`grade/rules_si.py`); `return_path`, `plane_cut`, `esd_path`, `crystal`, `antenna`, and `poly_mm` for `keepout` (`grade/rules_emc.py`):
`return_path`, `plane_cut`, `esd_path`, `crystal`, `antenna`, and `poly_mm` for `keepout`.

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
  A `clearance` rule limited to `layers` on which its nets have no copper at all, while they have some elsewhere, is met.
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
list, or `"outer"` / `"inner"` for the board's outer or inner copper layers). The line gives the worst pair, its place (midway between the two edges, with the layer) and how many pairs
are under the limit; `rules.json` lists the five worst. On a board with voltage domains these rules are written by
`tools/spacing/spacing.py --budgets` (ids `spacing:<domain>:outer` / `:inner`); edit `spacing.json`, not the rules. `"ignore": ["U1", "D3.2"]` leaves pads of those parts or
pins out of the other side (a package whose own pin pitch is under the limit).

Blind spots: same layer only: nothing through the board from layer to layer (a via counts with its full pad on
every layer it passes, a plated pad likewise); board edge, slots, unplated holes and
mounting hardware are not seen; no creepage along the surface round a slot, no coating or altitude factors; pad
shapes are the copper pad (custom pads: anchor and polygon primitives only; trapezoid as its box), solder mask is
ignored; zones are taken as filled in the file (a stale fill is measured as it is saved; the grade's refilled DRC
is separate); arcs are two chords.

### keepout

`{"kind": "keepout", "box_mm": [x0, y0, x1, y1], "layers": "*", "what": ["copper", "parts"]}`, or
`{"kind": "keepout", "poly_mm": [[x, y], [x, y], [x, y], ...], ...}` for any polygon (one of the two, not both)

Counts, inside the box: copper objects (pads, tracks, vias, zone fills that reach into it) on the layers, and
parts whose courtyard hull reaches into it (top-side parts for `["F.Cu"]`, bottom for `["B.Cu"]`, both otherwise;
a part with plated holes on either). `allow_nets`, `allow_parts` exempt what belongs there (an antenna and its feed).

Blind spots: one box or one polygon per rule; part height is unknown, so "nothing taller than" cannot be asked;
silkscreen and holes are not seen. With `poly_mm` a part counts only when its courtyard hull overlaps the polygon
by more than 0.001 mm2 (with a box, any touch counts).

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
## EMC rules (rules_emc.py)

The kinds below live in `grade/rules_emc.py`; `rules_check.py` registers them, so they run, print and score like
the others. They come from research note 09 (recommendations 2, 3 and 4). Every number they print is measured on
the board file, except the inductance and overshoot of `esd_path`, which are estimates from two textbook formulas
(stated there). Tests: the seeded-fault boards `esd_*`, `rp*`, `cut`, `xtal_*`, `ant_*` in `grade/tests/boards/`
(each fails for one stated reason and passes when that is fixed; `make_boards.py` gives every distance).

Net kinds: where a rule takes `kinds`, the nets are those of the constraints file (`--constraints`, or
`$BOARD_CONSTRAINTS`; the grade passes it) whose `kind` is in the list. The kinds in use today are `switching`,
`sensitive` and `power`. A net of that kind that is not on the board is left out.

Reference layer: as for `diff_pair`. The neighbour in the stack that is a plane layer, else the neighbour with the
most zone copper. On the kit's 4-layer boards (In1 typed `power`, a GND plane; In2 a partial pour) F.Cu and In2.Cu
refer to In1, and B.Cu refers to In2.

### return_path

`{"kind": "return_path", "nets": ["QSPI_SCLK"], "via_return_mm_max": 1.5}` or `{"kind": "return_path", "kinds": ["switching"]}`

| Key | Meaning | Default |
|---|---|---|
| `nets`, `kinds` | the nets (one of the two, or both) | required |
| `plane_gap_mm_max` | longest stretch of track allowed over no plane copper | 0 (0.05 mm tolerance) |
| `plane_end_mm` | plane copper may be missing this close to the net's own pads and vias (antipads) | 1.0 |
| `via_return_mm_max` | return via within this distance of a signal via that changes reference plane, centre to centre | 1.5 |
| `allow_cap_return` | a capacitor between the two reference nets counts as a return | false |
| `layers` | signal layers to check | all |
| `check` | `["plane", "vias"]`, or one of them | both |

| Check | Measured |
|---|---|
| plane | every track of the net (all of it, branches too), as the `diff_pair` plane check: the longest stretch with no zone copper of one net on its reference layer, the worst net named |
| vias | at every via of the net where its own tracks or pads meet the via on two or more layers, the reference layer of each of those layers and the plane net there (zone copper within the via's radius plus `plane_end_mm`). The worst distance to a return, with the count of reference changes that have one |

What counts as a return at a via:

- Both layers refer to the same layer (F.Cu to In2.Cu, both over In1): no return via is needed. The return current
  goes through the antipad from one face of the plane to the other.
- Two reference layers of the same net (In1 GND and In2 GND): a via of that net that reaches both layers.
- Two reference layers of different nets (F.Cu over In1 GND to B.Cu over In2 3V3, the kit's usual 4-layer case):
  a via of either net within the distance, and with `allow_cap_return` a capacitor whose pads are on the two nets
  (distance from the signal via to the nearer pad's copper). Physically the return crosses from GND to 3V3
  through the plane-to-plane capacitance and the nearest decoupling capacitor; a via of either net is the cheap
  proxy kicad-happy's RP-001 also uses.
- A plated pad of the reference net (a connector pin) counts like a via.
- No plane copper at the via on a reference layer: the via fails with "no plane copper at the via".

Blind spots: a via is found by distance, not by tracing what it lands on. Mutual coupling, the frequency of the
signal and the size of the return loop are not computed: 1.5 mm is a rule of thumb (note 09; kicad-happy derives
a radius from the highest frequency). B.Cu is judged against In2 only, even when In2 has no copper there and In1 or
a B.Cu ground pour 1.3 mm away would carry the return. Planes drawn as tracks are not seen (zone fills only, as
saved in the file).

### plane_cut

`{"kind": "plane_cut", "nets": ["QSPI_SCLK", "USB_DP"]}` (or `kinds`)

| Key | Meaning | Default |
|---|---|---|
| `layers` | plane layers to look at | the board's plane layers |
| `nets`, `kinds` | named nets that must not run over a cut | none (report only) |
| `cut_mm_min` | a void shorter than this (long side of its smallest rotated rectangle) is not a cut | 3.0 |
| `edge_mm` | the plane may stop this far inside the board outline (pour edge clearance) | 1.0 |
| `plane_end_mm` | a named net's own antipads (this close to its pads and vias) are not counted | 1.0 |

What is measured: on each plane layer, the plane net is the net with the most zone copper. The region is the board
outline (Edge.Cuts) less `edge_mm`, or the hull of the layer's zones when the file has no outline. Every piece of
the region that has no plane copper, together with every track of another net on the layer, is a candidate. A
candidate is a cut when its long side is at least `cut_mm_min` and it is long (width under half its length) or holds
a track or a zone of another net; round voids (a hole's clearance, a cluster of antipads) are not cuts. Each cut is
listed with its length, width, area, place and what lies in it (tracks of which nets, islands of other nets, holes,
via antipads, open to the edge). `rules.json` has all of them under the `cuts` check.

| Check | Measured | Limit |
|---|---|---|
| cuts | number of cuts and the five longest | none: a report (`n/a` when no net is named) |
| under_nets | mm of named-net track over cuts, on layers whose reference layer is the cut's layer | 0 (0.05 mm) |

A `plane_cut` rule with no `nets` is report only. Its state is `n/a`, which counts as not met in `Rules /10`, so
put report-only rules in a run's own rules file, not in a design's `budgets.json`.

Blind spots: zone fills as saved (an unfilled or stale zone reads as one big void: on the usbdev smoke boards In1 has
no fill and every check reads "no zone fill"); a cut is a void, not a proof that the plane is split in two; slots
milled in the board (Edge.Cuts inside the outline) are subtracted from the region, so a slot under a net is seen by
`return_path`, not here.

### esd_path

`{"kind": "esd_path", "connector_pins": ["J101.A6", "J101.B6"], "tvs": "U101", "stub_mm_max": 1, "gnd_vias_min": 1}`

| Key | Meaning | Default |
|---|---|---|
| `connector_pins` | the line's pins at the connector (a pin or part each; pins on one net are one line) | one of the two |
| `connector` | a connector part: all its pads except ground and constraints `power` nets that have no TVS pad | |
| `tvs` | the TVS part, or a list of its pins (one per line) | required |
| `protected` | a pin or part on the line that must come after the TVS | none |
| `allow_before` | parts that may branch off before the TVS (a bypass capacitor, termination, a Kelvin tap) | none |
| `gnd_net` | the TVS's ground net | its pad on a net named like GND |
| `stub_mm_max` | track from the line to the TVS pad, outside the pad | none (reported) |
| `gnd_vias_min` | vias of the ground net within `gnd_path_mm_max` (else 2 mm) of the TVS ground pad | none |
| `gnd_path_mm_max` | path from the TVS ground pad to its nearest via to a plane | none (reported) |
| `overshoot_v_max` | estimated overshoot | none (reported) |
| `di_dt_a_per_ns` | current slope of the strike | 37.5 |

How the line is followed: the net's track graph (as `len`), with two joins added. A track that runs straight
through a pad with no vertex in it is cut at the point nearest the pad centre and joined to the pad, so a flow-through
footprint (USBLC6, PESD1CAN) is on the line. Everything on one filled zone piece of the net is joined in straight
lines through the pour, so a line that is a pour (VBUS on PD Tap) can be followed. A shortest-path tree grows from
all connector pads of the line at once (USB-C A6 and B6 together). The trunk is the path to the protected pin
(the nearest of them), or without `protected` to the farthest other pad.

| Check | Measured | Limit |
|---|---|---|
| order | lines where the TVS is not first: another pad (not in `allow_before`) joins the trunk nearer the connector than the TVS, or the TVS joins at or after the point where the trunk enters the protected pad | 0 |
| stub | longest stub: track length from the trunk to the TVS pad, outside the pad (a pour stretch is part of the line, not a stub); 0 for flow-through | `stub_mm_max` |
| gnd_vias | fewest ground vias of any TVS part within the distance of its ground pad, through tracks or through a pour the pad sits on | `gnd_vias_min` |
| gnd_path | longest of the shortest ground paths, pad centre to via centre, through tracks or straight through a pour | `gnd_path_mm_max` |
| overshoot | L x di/dt for the worst line, V | `overshoot_v_max` |

A tie (another pad joining at the same point as the TVS) passes; a TVS joining at the protected pin's own pad fails.
Name an IC pin as `protected`. A series part (a resistor, a fuse) is better left out: a TVS joined at its pad is
fine, but the rule cannot tell.

The estimate (stated, not measured):

- Track, partial self-inductance of a straight flat strip: L = 0.2 l (ln(2l/(w+t)) + 0.5 + 0.2235 (w+t)/l) nH,
  l, w, t in mm (the usual thin-bar approximation, Grover / Ruehli). The stub uses its length-weighted width; a
  ground path through a pour uses the ground pad's smaller side as the width.
- Via barrel: L = 0.2 h (ln(4h/d) + 1) nH, h the height between the layers it joins (from the board's stack-up
  block, or the kit's guess without one), d the drill.
- Ground side: each counted via's track plus barrel, in parallel (1 / sum of 1/L), no mutual inductance, so it reads
  low. Without a counted via, the nearest one alone.
- Overshoot V = (L stub + L ground) x 37.5 A/ns. 37.5 A/ns is IEC 61000-4-2 at 8 kV contact: about 30 A first peak
  with a 0.8 ns rise. The figure is second-hand: from kicad-happy's ES-001 / ES-002 docstrings, which cite TI SLVA680
  and ST AN5686. The note-09 research did not read those sources; check them before a limit is set from them.
- Not in the estimate: the TVS package and its bond wires, the connector, the pad itself, the plane's spreading
  inductance, the clamp voltage. It ranks layouts; it is not the voltage at the pin.

Blind spots: dangling tracks with no pad are not branches. Distances through a pour are straight lines (a pour with
a cut-out reads short). The ground via must reach a layer where the ground net has zone copper within 0.6 mm of the via pad;
what lies beyond that plane is not followed.

### crystal

`{"kind": "crystal", "crystal": "Y201", "pins": ["U201.20", "U201.21"], "caps": ["C215", "C216"], "mm_max": 5, "cap_mm_max": 2.5, "len_mm_max": 10, "aggressor_mm_min": 3}`

A recipe of checks that exist elsewhere, in one rule:

| Check | Measured | Limit |
|---|---|---|
| near PIN | crystal pad to the IC pin, pad centres, pads on a shared net first (as `near`) | `mm_max` |
| near CAP | the cap's signal pad to the crystal's pad on the same net | `cap_mm_max` (default `mm_max`) |
| len NET | routed length of each crystal net (the crystal's own signal nets and the pins' nets), as `len` | `len_mm_max` |
| no_cross | track and vias of other nets inside the hull round crystal and caps (`no_cross` with `hull`), on the crystal's side only (`cross_layers` to change) | 0 |
| ground | area of the hull with no zone copper of the ground net on the next layer (`gnd_layer`), less the antipads of the crystal nets' own vias | 0.05 mm2 |
| aggressors | smallest distance in the board plane from the hull to any copper (track, pad, via, zone) of an aggressor net, any layer | `aggressor_mm_min` |

Aggressors: the `aggressors` list, else the constraints nets of kind `switching` (less the crystal's own nets).
The ground net: `gnd_net`, else the crystal's or caps' pad on a net named like GND. On a placed board only the
`near` checks are judged.

Blind spots: no stray capacitance or load computation (`expect` in the constraints does the load); "next layer" is
the layer under the crystal's side; the hull of an L-shaped group covers more than the parts; aggressors are judged
by distance only, not by edge rate or the coupling solver.

### antenna

`{"kind": "antenna", "part": "U5", "edge_mm_max": 0.5, "metal_mm_min": 10}`

| Key | Meaning | Default |
|---|---|---|
| `part` | module whose footprint carries a rule area (keep-out zone); all its rule areas are used | one of three |
| `rule_area` | a board rule area by its name | |
| `poly_mm` | a polygon, board coordinates | |
| `layers`, `what`, `allow_nets`, `allow_parts` | as `keepout` (the module itself is always allowed) | all layers, copper and parts |
| `edge_mm_max` | distance from the keep-out to the board edge | none (reported) |
| `metal_mm_min` | distance from the keep-out to metal in `mech.json` | none |
| `mech`, `hole_metal_mm` | mech.json path (default: beside the constraints, `designs/<x>/mech.json`); radius of metal round each mounting hole | 2.5 mm |

Checks: `copper`, `parts` (as `keepout`, inside the polygon), `edge` (0 when the keep-out reaches the outline or
goes past it; the line says how much lies beyond), `metal`. Metal is the mounting holes of `mech.json` (each a disc
of `hole_metal_mm`, a screw head or standoff) and an optional `"metal": [{"name": ..., "box_mm" | "poly_mm" |
"circle_mm": [x, y, r]}]` list, a key the kit's mech files do not have yet.

Blind spots: footprint rule areas are read as the board file stores them (board coordinates, KiCad 9/10); the
rule area's own allowed / not-allowed settings are not read (everything is not allowed); no part of the test
designs has an antenna, so the kind is tested on hand-made boards only; ground under the module's own pads and
the feed line are not judged.

### What the EMC rules found on the routed boards (2026-12-26)

Run on 27 routed boards: `testset/suite/r1` to `r4-opus56` for each design, the usbdev and sensor smoke boards,
`generalize/bench-pdtap`, `generalize/bench-hbridge` and `second-board/pdtap.kicad_pcb`, with the rules in each
design's `budgets.json`. Real means a reviewer would ask for the change; noise means the checker is wrong or too
strict.

| Design | Rule | Result | Real or noise |
|---|---|---|---|
| usbdev | esd_path USB data | passes on all 7: U101 flow-through, 2.6 to 5.6 mm from the receptacle; its GND via 0.05 to 1 mm from pin 2; estimate 4 to 68 V | real pass |
| usbdev | esd_path VBUS | fails on all 7: U101 pin 5 hangs off VBUS on a 3.2 to 6.1 mm stub, mostly through 1 or 2 vias | real, minor: the array's rail clamp acts late |
| usbdev | crystal | r2, r3, r4 pass. r1: a RUN via under the hull (its antipad also holes the In1 GND, 0.17 mm2). s1 to s3: 5V and GP13 tracks through the hull. s1, s2: ground read as missing | real, except the ground on s1 and s2: their zones are not filled |
| usbdev | return_path | r1, r2: QSPI_SCLK goes from F.Cu (over In1 GND) to B.Cu (over In2 3V3) with the nearest GND or 3V3 via 2.7 and 2.35 mm away. r3: USB_DP's via lands where In2 has no copper. r4, s3 pass. s1, s2: no fill on In1 | r1 to r3 real, minor; s1, s2 noise (unfilled) |
| usbdev, sensor | plane_cut | no named net over a cut on any board. Listed cuts: two clusters of via antipads near the RP2040 (r2, r3) | real pass; on s1, s2 a false pass (no fill to look at) |
| pdtap | esd_path VBUS, 5V_OUT | all 6 boards: one GND via at the SMAJ anode where two are asked. r3, r4: R101 and R102 leave VBUS at the receptacle pins, before D101 | via count real (a surge TVS wants two); the R101 / R102 order is real but debatable (high-value series resistors into the PD controller) |
| hbridge | esd_path CAN | r1 to r3: PESD1CAN on stubs of 2.3 to 9.8 mm; r4 and bench: flow-through, pass | real |
| hbridge | esd_path VIN | all 5: one GND via at the SMBJ anode. Before Q101 was put in `allow_before`, r2, r4 and bench also failed the order by 0.5 to 2.2 mm through the VIN pour | via count real; the pour order was checker noise (straight lines through a wide pour) |
| sensor | esd_path | D401 passes on all 5. D402: stubs 2.0 to 7.4 mm on r1, r2, r4, smoke (r3 passes). D601: stubs 2.5 to 4.6 mm on r1, r2, r4 (r3 and smoke flow-through) | real |
| sensor | return_path | r2: SIG_P changes to B.Cu with the nearest return 2.7 mm away. r4: SIG_N on B.Cu over a hole in the In2 pour (0.57 mm) and its via over no In2 copper | real but strict: B.Cu is judged against In2 only |
| hvboost | none added | the TVS D101 sits behind the fuse F101, on V12, not on the connector net VIN, so esd_path as written would fail by design | not applied |

## Checklist for a design

1. Write `designs/<x>/budgets.json` beside `top.py` with an `operating_point`, a `loss` budget and its `why`,
   `rise_k_max`, limits for the loops that matter, pickup limits for the victims, and the rules the circuit
   really has (an `esd_path` per protected connector, a `crystal` per crystal, `return_path` and `plane_cut` for
   the fast and quiet nets). State where each number comes from.
2. A bridge or anything with exclusive current paths: `modes`.
3. `layout.sh rules <run> cu` after `place`; `layout.sh grade <run> --hot` on the routed board; read `rules.txt`
   and the budget list under the table in `score.md`.

# tools/requirements: the requirements stage's gate and compiler

`req.py` checks a design's `requirements.yaml` in code and compiles it into the keys of `budgets.json` and
`mech.json` that the requirements own. The dialogue that fills the file is `skills/requirements-dialogue`.
Only PyYAML is needed.

```
R=tools/requirements/req.py
python3 $R coverage designs/<board>/requirements.yaml      # slot map and the next questions
python3 $R gate     designs/<board>/requirements.yaml --draft
python3 $R gate     designs/<board>/requirements.yaml      # stage gate (sign-off included)
python3 $R summary  designs/<board>/requirements.yaml --out=summary.md
python3 $R emit     designs/<board>/requirements.yaml designs/<board> [--write]
python3 tools/requirements/test_req.py                    # round trip, seeded faults, as-prompted boards
```

| File | What |
|---|---|
| `req.py` | the gate, coverage, summary and emit |
| `slots.yaml` | the slot taxonomy: what a board must settle, which tags make a slot mandatory, impact, phase, the question |
| `area_table.json` | median courtyard area (mm2) per package class and per KiCad footprint, measured on the five test boards |
| `courtyards.py` | measures courtyards on any `.kicad_pcb` (no KiCad needed) and rebuilds `area_table.json` |
| `test_req.py` | the tests |

## requirements.yaml

Worked example: `designs/hvboost/requirements.yaml`; all five test designs have one.

```yaml
schema: requirements/1
design: hvboost
tags: [power, hv, mcu]          # power hv motor analog usb mcu battery rf: they make slots mandatory
prompt: >
  the owner's opening statement, verbatim
requirements:
  - id: SRC-001                 # 2-6 capitals, dash, 3 digits; unique
    slot: source.input          # a slot from slots.yaml, or a sub-slot of one (source.input.aux covers source.input)
    text: The board shall run from 9 V to 16 V DC in steady state.   # EARS: The / When / While / If..then / Where
    value: {min: 9, typ: 12, max: 16, unit: V}   # or {eq: 2, unit: count}; a list per dimension: {max: [50, 30], unit: mm}
    source: assumed             # stated | default-accepted | derived | assumed
    status: open                # open | agreed | waived (waived needs waiver: {date, by, reason})
    priority: must              # must (default) | should
    rationale: why this number
    verification: {method: analysis, check: what proves it}   # analysis simulation solver bench inspection gate
    consumers: [top.py, budgets.json:operating_point]         # who reads it
clarifications:                 # the dialogue log, one session per date
  - session: 2026-12-26
    qa:
      - {q: "Q1 input range", a: "yes", applied_to: [SRC-001]}
budgets:
  power:   {req, operating_point, inputs: [{name, v_min, v_nom, v_max, i_max, model: power|current, v_op, req}],
            outputs: [{name, v, i, req}], efficiency_min, losses: [{what, w}], copper_w_max, copper_req, copper_why}
  thermal: {req_ambient, req_limit, ambient_c, board_max_c, airflow: still|fan, enclosure: open|vented|sealed, why,
            parts: [{ref, w, theta_ja_k_per_w, tj_max_c, margin_k}]}
  area:    {req, util_max, spacing_factor, keepout_mm2,
            parts: [{what, n, class | footprint | area_mm2, length_mm, between_holes}]}
  cost:    {req, qty, unit_max_usd, pcb_usd_total, assembly_usd_total, bom: [{what, n, usd_each}]}
  voltage: {clamps: [{net, clamp_v, derate_pct, req, parts: [{what, rating_v}]}],
            headroom: [{what, v_in_min, drops: [{what, v}], v_out, dropout_v, req}]}
parts_fixed: [{part, ref, why, req}]   # parts the owner named; the summary lists them
actions: [{what, who}]                 # work outside the dialogue (a quote, a datasheet check)
mech:
  req: MECH-001
  origin_mm: [100, 100]         # KiCad page coordinates of the top-left corner
  outline_mm: [66, 40]
  layers: 4
  copper_oz: {outer: 1, inner: 1}
  sides: top
  holes: {fp: "MountingHole:MountingHole_2.7mm_M2.5", at: corners, inset_mm: 3}   # or at: [[dx, dy], ...]; keepout_mm
  connectors: [{ref: J101, what: supply terminal, edge: left, at: 0.24, req: MECH-003}]   # at: fraction along the edge
```

Quote any text that has `: ` in it, or write it as a block (`text: >`): YAML reads an unquoted `a: b` as a key.

`source` says where an answer came from: `stated` (the owner said it), `default-accepted` (the owner said yes to
the proposed default), `derived` (computed from other requirements or a part rating), `assumed` (the agent's
default, not yet seen by the owner). An assumed requirement cannot be `agreed`: when the owner accepts it, it
becomes `default-accepted`.

## What the gate checks

Per requirement: id form and uniqueness; slot exists; source, status, priority, verification method known; a
verification check named; at least one consumer; units known; min <= typ <= max (per dimension); a waiver has
date, by and reason; text lint (vague words such as "small", "about", "TBD", "and/or"; no "shall"; more than one
"shall"; not an EARS opening) as warnings.

Per slot: a numeric slot with no value anywhere warns. A mandatory slot is Clear only when every must-requirement
in it is agreed or waived and none is assumed; otherwise Partial, or Missing when nothing names it.

Budgets, all in code (an LLM judge misses most requirement defects):

| Check | Fails when |
|---|---|
| `power.closure` | listed part losses exceed what `efficiency_min` allows (P_out / eff - P_out) |
| `power.copper` | the copper loss budget plus part losses exceed the allowed loss |
| `power.input` | the source cannot give the input current: P_in / v_min for a constant-power load (a converter), P_in / v_op for `model: current` (a motor, a linear chain) |
| `thermal.board` | board-average rise, total loss / (h x 2 faces x area), h = 12 W/m2K still air or 30 with a fan, is over board_max_c - ambient_c |
| `thermal.<ref>` | ambient + w x theta_ja (or board-average temperature + w x theta_jb_k_per_w) is over tj_max_c - margin_k |
| `area` | courtyards x spacing_factor over (outline - hole lands - keepout_mm2) is over util_max; the message gives a board size 3 points under the limit |
| `area.length` | a part with `length_mm` is longer than the board's longest edge (less the corner holes with `between_holes`) |
| `cost` | parts + (fab + assembly) / qty is over unit_max_usd |
| `voltage.clamp` | a part on a clamped net is rated under the clamp level (plus derate_pct) |
| `voltage.headroom` | lowest input less the series drops is under the regulator's output plus dropout |
| `mech` | outline larger than the requirement it cites (per dimension when the value is a list); connector edge or `at` invalid |
| `trace` | a budget, mech entry or clarification cites an id that does not exist; a number lies outside the value of the requirement it cites (same unit) |

Sign-off (skipped by `--draft`): any open must-requirement, any mandatory slot not Clear, any assumed answer.

`util_max` 0.60 is calibrated on the five test boards: their start boards sit at 40-57 % courtyard utilisation
and all were routed; HV Boost at 58 x 34 mm (75 %) was too full before its 1.25 mm gaps. On a high-voltage board
set `spacing_factor` above 1 (1.15 to 1.3) for the extra gaps the courtyards do not show.

## What emit writes

`emit` runs the draft gate (it refuses on any failure) and prints the diff against the files already in the
design folder. With `--write` it merges, replacing only these keys:

- `budgets.json`: `operating_point`, `loss` (`copper_w_max`, `why`), `rise_k_max`, `rise_why`, `_req`.
- `mech.json`: `outline`, `hole_fp`, `holes`, `edges` (connector edge per ref), `_req`.

Hot loops, noise limits, `modes`, layout `rules` and the `fixed` connector coordinates come from the schematic
stage and are kept. When `fixed` exists, emit checks that each fixed connector sits on the edge its requirement
names (within 10 mm) and near its `at` fraction.

Round trip on the five test designs (2026-12-26): `emit` reproduces every owned key of their hand-written
`budgets.json` and `mech.json`, and every fixed connector sits on its declared edge.

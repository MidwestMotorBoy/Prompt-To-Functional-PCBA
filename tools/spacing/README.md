# tools/spacing: clearance and creepage rules from a voltage-domain table

The rules follow **IEC 60664-1** (the owner's choice over IPC-2221, 2026-12-29). **Values are PROVISIONAL until the
owner signs off the design's `spacing.json`.** `tables.json` was not read from the standard itself: the creepage rows
match a published reproduction row by row, the clearance rows are partly from memory; each table's `status` says what
was compared with what. Only **functional** insulation (between conductors of one circuit) is generated; basic and
reinforced, pollution degree 3, material group IIIb and altitudes over 2000 m are refused.

```
python3 tools/spacing/spacing.py designs/<board>/spacing.json --constraints designs/<board>/out/constraints.json \
    --pro tools/layout/boards/<board>/template/board.kicad_pro --dru tools/layout/boards/<board>/template/board.kicad_dru \
    --budgets designs/<board>/budgets.json --report designs/<board>/spacing_report.md       # or --check: gate only
python3 tools/spacing/test_spacing.py          # generator + clearance reader on the HV Boost board, in a temp folder
```

What one run gives (format and policy keys in `spacing.py`'s docstring; example: `designs/hvboost/spacing.json`):

- **Gate.** Every net of the constraints with `max_v` over `lv_max_v` (30 V) sits in a domain that covers it, every
  domain net is under its domain's `v_peak`, unless `waivers` names it with a reason. `build.sh` can run `--check`.
- **Distances per domain.** Air clearance = Table F.8 at `v_peak`, or Table F.2 at `impulse_v` when that is larger.
  Creepage = Table F.5, printed-wiring column, at `v_rms` (a DC voltage counts as it is). Outer layers keep the
  larger of the two; at these voltages creepage decides. The board edge gets the outer value (the tool's choice).
  A voltage between two rows takes the higher row. Set `impulse_v` when the circuit sees mains or surge transients.
- **Inner layers** use the pollution degree 1 creepage column. IEC 60664-1 has no table for conductors inside the
  laminate, so this is the tool's choice; `"inner": "outer"` keeps the outer value on every layer instead.
- **Rules** in the `.kicad_dru` between the `# >>> spacing.py` markers, lowest voltage first so that the higher domain
  of a pair wins: `clearance` with `(layer outer)` and `(layer inner)`, `creepage` with `(layer outer)` (KiCad 10
  applies creepage on inner layers too, which would undo the inner value), `edge_clearance`; then pair overrides.
  The domains become net classes (clearance = the outer value, highest priorities) in the `.kicad_pro`.
- **Budget rules** of kind `clearance` per domain and layer kind (ids `spacing:*`), which the grade checks.

Who holds what: KiCad's DRC is the verdict (clearance per layer and creepage both checked by `kicad-cli pcb drc`,
2026-12-26, KiCad 10.0 image). `tools/copper/clearance.py` reads the `(layer ...)` clause and the per-net
`edge_clearance` rules, so the planner, router (`route/er.py`: per-layer pair clearance, per-net edge distance),
cleanup and the placement check (`SPACING` per layer, `EDGE`) keep the same numbers. On an outer layer with no slot
the shortest surface path is the straight line, so routing to the outer clearance (>= creepage) meets creepage by
construction; KiCad's creepage check catches paths over edges and holes.

Not done yet: IEC 60664-4 (switching above 30 kHz; the gate warns), slots (cut a slot where creepage fails and straight-line clearance passes), coating credit, altitude
factors, basic / reinforced insulation, the connector pitch-vs-voltage check, standoff and screw distances (hvboost
keeps its `keepouts.py`), and a per-layer clearance for KiCad zone pull-back in the planner's own estimates (it uses
the largest value over the layers, which is safe).

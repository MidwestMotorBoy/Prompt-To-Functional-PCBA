# tools/spacing: clearance and creepage rules from a voltage-domain table

**Every value is PROVISIONAL.** `tables.json` was not transcribed from the standards: the IPC-2221 rows are from
memory, cross-checked against one secondary source, and the IEC 60664-1 creepage rows are from memory only. The owner
checks each row against the purchased standard and signs off the design's `spacing.json` (`signoff`) before a board
relies on them. Until then every generated rule and report says PROVISIONAL. The spacing is **functional** (between
conductors of one circuit); basic and reinforced insulation are refused.

```
python3 tools/spacing/spacing.py designs/<board>/spacing.json --constraints designs/<board>/out/constraints.json \
    --pro tools/layout/boards/<board>/template/board.kicad_pro --dru tools/layout/boards/<board>/template/board.kicad_dru \
    --budgets designs/<board>/budgets.json --report designs/<board>/spacing_report.md       # or --check: gate only
python3 tools/spacing/test_spacing.py          # generator + clearance reader on the HV Boost board, in a temp folder
```

What one run gives (format and policy keys in `spacing.py`'s docstring; example: `designs/hvboost/spacing.json`):

- **Gate.** Every net of the constraints with `max_v` over `lv_max_v` (30 V) sits in a domain that covers it, every
  domain net is under its domain's `v_peak`, unless `waivers` names it with a reason. `build.sh` can run `--check`.
- **Distances per domain.** Outer clearance = max(IPC-2221 `outer` column at `v_peak`, creepage at `v_rms`), inner
  clearance = IPC-2221 `inner` column, creepage = IEC 60664-1 printed-wiring column for the pollution degree, edge
  clearance = the outer value. A voltage between two rows takes the higher row. For the same outer value on every
  layer (the earlier hvboost rule) set `"inner": "B2"`.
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

Not done yet: slots (cut a slot where creepage fails and straight-line clearance passes), coating credit, altitude
factors, basic / reinforced insulation, the connector pitch-vs-voltage check, standoff and screw distances (hvboost
keeps its `keepouts.py`), and a per-layer clearance for KiCad zone pull-back in the planner's own estimates (it uses
the largest value over the layers, which is safe).

# Spike 8: does a drawn sheet survive a code change? Diode `pcb` reconcile against our drawer

Run 2026-12-26 in the cloud container. KiCad 10.0.9 `kicad-cli` in Docker for netlists, ERC and PDF plots.
Nothing here touched hardware, signed in anywhere, priced or ordered anything.

## Question

When one part is added to (or removed from) a block in code, how much of the existing sheet moves, and does a
person's tidy-up of the sheet survive? Diode's open-source `pcb` (Zener, MIT) keeps the KiCad sheet and reconciles
it with the code. Our spike-01 drawer redraws the sheet from `netlist.json` every time. Is Diode's approach worth
copying into our drawer?

## What was run

- `pcb` built from source: `git clone --depth 1 https://github.com/diodeinc/pcb` (HEAD b0c9180, `pcbc 0.4.121`),
  `cargo build --release -p pcb -p pcb-launcher -p pcbc` (12 min, exit 0), `lib/std` copied beside `pcbc`.
  The installer was not used. Every `pcbc` call ran with `--offline`.
- One block, both tools: the spike-01 3V3 rail (TPS62177, L, 2 caps, 6 bulk caps: 10 parts, 4 multi-pin nets).
  `ours/rail_top.py` is a copy of `spikes/01-blocks-as-code/design/blocks/rail_3v3.py` with change variants; it
  uses spike 01's kernel and drawer unchanged. `zener/rail_base.zen` is the same block in Zener (same parts, pins
  and nets; KiCad's TPS62177DQC symbol and two KiCad footprints copied beside it, because `pcbc` wants file paths).
- A simulated human tidy-up, done by text edit (`tools/tidy.py`): parts moved with their stubs (wire islands only
  that part touches move with it, shared wires stretch as in KiCad's drag), labels moved with a new wire back to
  their pin. Diode: L1 and C207 moved next to U1, 2 labels moved. Ours: C206 and C207 moved down, 3 labels moved.
  KiCad's netlist of each tidied sheet equals the code (0 differences).
- Four code changes, each applied to the generated sheet and to the tidied sheet: add C214 (second 22 uF output
  cap), add R215 (10k pull-up on 3V3_SLEEP), remove C213, rename net SW_3V3 to SW_BUCK.
- Measurements: `tools/sch_diff.py` (coordinate diff; parts matched by symbol uuid, then reference), 
  `tools/tidy_kept.py` (are the tidied items still where the person put them), `tools/kicad_check.sh` (KiCad
  netlist of the sheet compared by pin groups with the code's `netlist.json`, ERC, PDF to PNG). Diode sheets are
  compared after mapping each reference to its Zener instance name (the symbol's `Path` field).
- `refdes_test.py`: are references kept when parts are added (two naming styles). `careless_test.py`: a symbol
  moved without its wires, no code change, then apply.

## Results (from the tidied sheet)

| Change | Tool | Existing parts moved | Tidy-up kept (parts, other items) | Connectivity = code | Refdes stable | New ERC errors |
|---|---|---|---|---|---|---|
| add C214 | Diode | 0 of 10 | 2/2, 11/11 | yes | yes | 0 |
| add C214 | ours | 2 of 10 (the tidied ones, reverted) | 0/2, 0/10 | yes | yes | 0 |
| add R215 pull-up | Diode | 0 of 10 | 2/2, 11/11 | yes | yes | 0 |
| add R215 pull-up | ours | 4 of 10 | 0/2, 0/10 | yes | yes | 0 |
| remove C213 | Diode | 0 of 9 | 2/2, 11/11 | yes (2 dangling wire ends left) | yes | 0 |
| remove C213 | ours | 9 of 9 | 0/2, 0/10 | yes | yes | 0 |
| rename SW_3V3 | Diode | 0 of 10 | 2/2, 9/11 (moved label put back on its pin) | yes (1 dangling wire end) | yes | 0 |
| rename SW_3V3 | ours | 2 of 10 | 0/2, 0/10 | yes | yes | 0 |

From the untouched generated sheet, our drawer moved 0 parts for C214 (the buck template appends it), 3 for the
pull-up, 9 for the removal, 0 for the rename. Diode moved 0 in every case. Baseline ERC errors (3 ours, 4 Diode)
are the same kinds in every sheet: the block stands alone, so PACK_P/GND have no power flag and 3V3_SLEEP has
no driver.

Findings:

1. **Diode keeps the sheet; ours cannot.** Diode kept every existing symbol, label and wire in place in all 8 runs
   and only added items. Our drawer reads only `netlist.json`, so every rebuild throws the tidy-up away (0 of 12
   tidied items kept, in all 4 changes). Confirmed by measurement.
2. **Diode places new parts badly.** C214 and R215 land in the first free space, away from their neighbours,
   with power symbols on their pins. Ours put C214 beside C207 and R215 in line on the SLEEP pin.
3. **Diode leaves litter.** Removing C213 left its two bank wire stubs; renaming a net after the tidy-up deleted the
   moved label, put a new one on the pin, and left the person's stub wire dangling. A careless move (symbol shifted
   without its wires) was repaired with new power-symbol stubs; the old stubs stayed (2 ERC warnings). Connectivity
   was right in every case.
4. **Diode's references depend on naming.** References are recomputed from the code each build, not read from
   the sheet. With refdes-like module names (C206) they stayed fixed. With descriptive names (CIN, COUT, CBULK1),
   adding a part named CA_FILTER renumbered 9 existing caps (C1..C8 became C2..C9). A top-level `Component(name="U204")`
   became U1. Positions survive renumbering because identity is the instance path, not the reference.
5. **Side finding (ours):** `draw.py` names power symbols with Python's salted `hash()`, so two runs of the same
   code give different `#PWR` references and the sheet file is not byte-identical. One-line fix (crc32), not done
   here (spike 01 is not this spike's folder).

## Run it

```
export SYMBOL_DIRS=<KiCad 10 symbols folder>        # e.g. copied out of kicad/kicad:10.0.9
python3 run_trial.py /tmp/diode/run <dir holding pcbc and lib/std>   # all runs, ~40 s; writes results_both.json and PNGs
python3 refdes_test.py /tmp/diode/run <pcbc dir>
python3 careless_test.py /tmp/diode/run <pcbc dir>
```

Write-up with pictures: `/mnt/project-files/diode-reconcile-trial/RESULTS.md`.

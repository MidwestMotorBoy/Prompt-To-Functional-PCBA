# Spike 9: the drawer keeps a person's tidy-up across rebuilds (DRAW_KEEP)

Run 2026-12-26 in the cloud container. KiCad 10.0.9 `kicad-cli` in Docker for netlists, ERC and PDF plots.
Follows spike 08 (`spikes/08-diode-reconcile`, on another branch), which measured that our drawer kept 0 of 12
tidied items on every code change while Diode's reconcile kept them all. Diode's code was not copied; the method
is the same idea (reduce sheet and code to connectivity, keep what matches, add, delete, repair, verify).

## How to use it

```
DRAW_KEEP=1 ./build.sh                 # designs/<d>/build.sh or spikes/01-blocks-as-code/design/build.sh
DRAW_KEEP=/abs/path/to/old/sheets python3 draw.py <build dir> <out dir> <project>
```

- `DRAW_KEEP=1`: the sheets already in the output folder are the previous version (edit them in KiCad, save,
  rebuild). The build scripts no longer delete `out/sheets` when `DRAW_KEEP` is set.
- `DRAW_KEEP=<folder>`: take the previous sheets from that folder (use an absolute path).
- Without `DRAW_KEEP` the drawer writes exactly the bytes it wrote before (`identity_test.sh`: all 5 designs and
  the rail, against main's `draw.py`).
- Each sheet prints one line: parts kept / new / removed, wire islands dropped, pins wired, labels renamed or
  added. If a sheet cannot be made to match the code it prints
  `!!! DRAW_KEEP: <sheet>: could not keep the previous sheet; FULL REDRAW, edits on this sheet are lost !!!`
  and writes the normal drawing. `check.sh` still compares KiCad's netlist of the result with `netlist.json`.

Code: `spikes/01-blocks-as-code/design/reconcile.py` (new); `draw.py` gained 10 lines in `main()`.

## What it does (per sheet)

1. Draw the sheet as today (the "fresh" drawing). Read the previous sheet (our format or KiCad's own save format).
2. Match parts by symbol uuid (ours are made from sheet, reference, unit), then reference + unit, same `lib_id`.
   A kept part keeps position, rotation, mirror and field positions; value, footprint, MPN etc. are refreshed.
3. Delete parts that left the code, then prune what joins nothing: wire ends touching nothing, labels and ground
   symbols left alone, junctions with fewer than 3 branches (repeat until stable). No dangling stubs remain.
4. Cut the old wiring into islands (KiCad 10's rules, measured here: ends, pins, labels, power pins and junctions
   join where they coincide; labels and junctions join a wire anywhere; a wire end or pin on the middle of a wire
   does **not** join it). Keep an island when its pins are all on one code net and its names belong to that net.
   Renamed net: the labels are renamed where they stand. A pin moved to another net: the labels on its island are
   renamed to the new net where they stand. Anything else (would short two nets) is dropped.
5. New parts come from the fresh drawing with the wiring that touches only new parts, moved as a group by the
   offset of the nearest connected kept part (so a new cap lands by the cap it sat next to in the template), then
   to the nearest free spot on the 2.54 mm grid. A pin on an existing net gets a straight wire to that net when a
   wire of the net runs right in front of it with nothing in the way, else a label (ground symbol for GND).
6. Repair: loose pins of kept parts get the same treatment; a net in several unnamed pieces gets a label on each
   piece; a wire end on the middle of a same-net wire gets a junction.
7. Verify with the same reduction against `netlist.json` (every part present, no shorts, each net in one piece,
   global names present). If not equal: full redraw of that sheet, loudly. A sheet with no change at all is
   written back byte for byte. The root sheet keeps moved/resized sheet boxes.

## Tests

```
export SYMBOL_DIRS=/tmp/k11/sym10       # KiCad 10 symbols
python3 run_tests.py /tmp/recon-work/t  # ~6 min, 4 KiCad jobs in parallel; results.md/json + PNGs
./identity_test.sh /tmp/recon-work/ident <folder with main's draw.py, kernel.py, symlib.py, sx.py>
```

`variants/rail_top.py` (spike 08's rail + `rewire`), `variants/pdtap_variant.py` (patches `designs/pdtap/top.py`
in memory), `tools/` copied from spike 08 (`tidy.py` simulated tidy-up, `sch_diff.py`, `tidy_kept.py`,
`pin_compare.py`). The five designs also get a netlist-level change (add a 100n cap on 3V3, remove a part not in
a template) applied to `netlist.json` directly. Results: `/mnt/project-files/drawer-reconcile/RESULTS.md`.

## Limits

- New parts are labelled, not wired, unless a same-net wire runs straight in front of the pin (C214 on the rail
  is wired; C406 on pdtap gets a 3V3 label beside the bank because the bank line ends in a global label).
- A dropped island is replaced by labels on the pins, not redrawn wires. Only happens when the person's wiring
  would now short two nets.
- A global label whose net no longer leaves the sheet is dropped and replaced by a local label (kind changes are
  not done in place). Power symbols other than GND are never renamed.
- Our generated text (section titles, "for U204.VIN") is kept from the old sheet; new sections get no title.
- The tidy-up in the tests is simulated by text edits (plus one KiCad re-save), not done in KiCad's editor.
  A real edit session by the owner is still to be tried.
- Free-space search uses approximate text boxes; a placed group can sit close to field text.
- Side finding: the drawer's own Buck 5V sheet on pdtap has a wire end lying on a wire of another net without a
  joint (105.41, 49.53); reconcile warns about it and leaves it. PR 28's T-touch check is aimed at this.

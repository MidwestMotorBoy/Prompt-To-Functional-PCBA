# tools/mech: mechanical fit check, board STEP against an enclosure in code

Made 2026-12-26 for recommendation 4 of `/mnt/project-files/research-2026-12-26/notes/10-thermal-mechanical.md`.
It takes the KiCad board's 3D STEP (exported headless with kicad-cli), puts it into a two-part enclosure generated in
build123d from `designs/pdtap/mech.json`, and checks the fit with exact OpenCascade distances and booleans. Results go
to JSON, in KiCad board coordinates, so the layout owner can act on them. Tried on PD Tap. Nothing was printed or built.

## Files

| File | What | Generic? |
|---|---|---|
| `board_dump.py` | pcbnew script (run in the KiCad 10 Docker image). Dumps footprint poses, 3D model entries, courtyards, F.Fab boxes, pads, and outer-layer copper (tracks, vias, pads, filled zones) to JSON | generic |
| `model_resolve.py` | Looks up every footprint's 3D model in a local copy of the KiCad library and builds the folder kicad-cli reads. A missing model is an **ERROR**. `--subst REF=H` swaps in a box (F.Fab outline x H mm) that is marked SUBSTITUTED | generic |
| `enclosure_pdtap.py` | Parametric base + lid + M2.5 screws. Writes `enclosure_pdtap.step` (labelled solids `base`, `lid`, `screw_H1..H4`) and `enclosure_pdtap.spec.json`, which is what the check reads. Every dimension is a named parameter with a comment (`P`), and `--set NAME=VALUE` overrides one | PD Tap-specific: the connector table and the choice of which wall or lid each opening goes in. The rest comes from mech.json |
| `fitcheck.py` | The check. It contains no board names; everything comes from the board dump and the enclosure spec | generic |
| `render.py` | PNGs from a saved scene: top view, sections through each connector row, 3D view | generic |
| `move_fp.py` | pcbnew helper that writes a copy of a board with footprints moved (for seeded faults) | generic |
| `run_pdtap.sh` | Runs everything end to end, including the seeded faults and the pictures (about 80 s) | PD Tap driver |

## Rerun

```sh
# once: KiCad 3D models for the board (tag 10.0.9), only the files the board names, into $WORK/models3d/<lib>.3dshapes/
#   curl https://gitlab.com/api/v4/projects/kicad%2Flibraries%2Fkicad-packages3D/repository/files/<url-encoded path>/raw?ref=10.0.9
tools/mech/run_pdtap.sh /home/user/work/mech      # outputs in /home/user/work/mech/run/{out,enc,enc_lowlid}
```

Single check, e.g. for another board/enclosure pair:

```sh
docker run --rm -u 0:0 -e HOME=/tmp -v $RUN:/w -v $PWD/tools/mech:/t:ro -w /w kicad/kicad:10.0 python3 /t/board_dump.py b.kicad_pcb b.json
$PY tools/mech/model_resolve.py b.json $LIB $RUN/models report.json [--subst REF=H:why ...]
docker run ... kicad-cli pcb export step -D KICAD10_3DMODEL_DIR=/w/models --user-origin 0x0mm -f -o b.step b.kicad_pcb
$PY tools/mech/fitcheck.py --board-step b.step --board-dump b.json --enclosure-step E.step --spec E.spec.json \
    --model-report report.json [--accept-substitutes] [--placement moves.json] [--parts J101,U3] --out fit.json
```

`PY=/home/user/venv-mech/bin/python` (build123d 0.15.0, cadquery-ocp 8.0.1.2, trimesh, shapely, matplotlib).

## What the check does

1. **Matches parts to references.** I checked this: KiCad 10 labels each component in its STEP with the **model file
   name**, not the reference (for example `C_0603_1608Metric`, used 16 times). So each part is matched by model name
   plus its position and rotation from the board dump. A footprint with a model entry but no part at its position is an
   ERROR. That is how a missing model gets caught even when the model report is not supplied. kicad-cli itself only
   prints `Could not add 3D model for X`, still writes the STEP and exits 0. That is a silent pass unless something
   looks for it, and `run_pdtap.sh` greps for it.
2. **Places the board on the bosses** with a best rigid 2D fit (Kabsch) of the mounting-hole centres to the boss axes.
   The board's bottom surface (PCB body minus half the copper and mask build-up) sits on the boss tops. The enclosure
   uses its own frame (origin on the inner floor); everything is reported back in KiCad coordinates, with z measured up
   from the board top.
3. **Checks**, each with PASS / FAIL / WARN / ERROR:
   - `model_coverage`: a missing model is ERROR. A substituted one is also ERROR, or WARN with `--accept-substitutes`.
   - `holes_vs_bosses`: offset of each hole from its boss after the fit (limit 0.1 mm), and screw shank against hole drill.
   - `interference`: common volume of every part and of the bare board with each body (base, lid, screws). It uses an
     exact OCC boolean, run only where the exact distance is 0, and a failed boolean counts as a failure.
   - `clearance`: exact BRepExtrema minimum distance per part, with the body region (floor, wall, boss Hn, lid wall,
     lid ceiling, edge of cut-out X) and both closest points. Limit 0.25 mm. The bare board is checked against the base
     with the bosses removed, because it rests on them.
   - `lid_height`: top of each part against the lid ceiling (needs at least 1.0 mm).
   - `connector_faces`: for each cut-out, the mating-face position along the axis comes from the 3D model's front along
     the mating axis. The sideways position comes from the footprint pose and the spec's mating point. The axis comes
     from the footprint rotation. Each is compared with the cut-out's expected face and axis (±0.3 mm, 1°), and the
     JSON gives the move that would fix it.
   - `plug_envelopes`: the mating body (plug overmold, wire, header plug, plunger, screwdriver) is drawn as a box from
     the actual connector face. It must not hit the enclosure, the board or another part. An envelope marked advisory
     gives WARN instead of FAIL.
   - `keepouts`: screw-head circle (head radius + 0.4 mm) on F.Cu copper and courtyards, and boss-face circle (boss
     radius + 0.25 mm) on B.Cu copper, with a list of allowed nets for each side. Copper of any net closer than 0.3 mm to
     a screw-hole edge gives WARN.

## Results on PD Tap

Board: `designs/pdtap/layout/pdtap.kicad_pcb`. This is the routed board the fab package in `designs/pdtap/fab` was made
from (0 DRC, 0 unconnected). `generalize/bench-pdtap/clean.kicad_pcb`, the 4-layer re-layout, was also run against the
same enclosure and gives the same verdicts (`fit_bench_clean.json`).
Enclosure: 63.0 x 41.0 x 24.9 mm outside, 2 mm walls, floor and lid, 0.5 mm gap around the board, 4 mm bosses
(5.5 mm OD, 2.1 mm pilot), lid ceiling 15.3 mm above the board top (tallest part J301 is 13.8 mm, measured from the
board STEP, plus a stated margin of 1.5 mm), split 4 mm above the board top. Openings: USB-C overmold window (left
wall), wire-entry window for J301 (right wall), lid slots for J401 and J402, a plunger hole over SW401, and two
screwdriver holes over J301's screws.

| Check | Result | Worst numbers |
|---|---|---|
| model_coverage | **ERROR** | 2 of 60 models are not in KiCad's library (10.0.9, 9.0.0, 8.0.0 or master): `Connector_USB.3dshapes/USB_C_Receptacle_HRO_TYPE-C-31-M-12.step` (J101) and `Inductor_SMD.3dshapes/L_Bourns_SRP7028A_7.3x6.6mm.step` (L201). Both are substituted: J101 is F.Fab 9.04 x 7.4 x 3.2 mm, L201 is F.Fab 6.8 x 6.7 x 2.8 mm |
| holes_vs_bosses | PASS | 0.000 mm offset at all four holes; 2.7 mm drill for a 2.5 mm screw |
| interference | PASS | 0 mm³ for all 61 solids |
| clearance | PASS | bare board 0.50 mm to the wall; J301 1.10 mm to the plane of its window; SW401 1.45 mm and J401/J402 1.53 mm to the wall; J101 2.16 mm to the edge of the USB window |
| lid_height | PASS | J301 top is 13.84 mm above the board, 1.46 mm below the ceiling |
| connector_faces | PASS | offsets: J101 0.00 mm, J301 0.00 mm, header pin tips +0.04 mm, SW401 +0.04 mm, J301 screws +0.14 mm; axes 0.0° |
| plug_envelopes | **WARN** (advisory) | J101: a USB-C overmold of 12.35 x 6.5 mm (assumed) hits the board edge, 9.0 mm³ in x 100.0 to 100.5 |
| keepouts | **WARN** | F.Cu is clear under all four screw heads. The B.Cu GND pour (allowed under a plastic boss) comes to 0.20 mm from the edge of each NPTH hole, at 1.55 mm from the hole centre |

Overall verdict: ERROR, because 2 models are substituted. The geometry checks alone give WARN.

Runtime for one full check on 4 cores (clean board): STEP load 2.0 s, clearance (exact OCC, 61 solids x 6 bodies) 7.8 s,
interference 0.0 s (no contacts to test), lid 0.02 s, connector faces 0.22 s, envelopes 0.25 s, keep-outs 0.11 s;
total **10.5 s**. Board STEP export 1.2 s. Enclosure generation 3 s.

## Seeded faults (all caught)

| Fault | How it was made | Caught by | Numbers |
|---|---|---|---|
| F1: J101 moved 1.5 mm back from the left edge | board edited with `move_fp.py`, then dumped and STEP re-exported | connector_faces FAIL | axial −1.50 mm, sideways 0.00, axis 0°. Fix given: "move J101 by [−1.5, 0] mm". The envelope overlap with the board grows to 36 mm³ |
| F1 again, by re-posing | `--placement {"J101": [105.7, 118, -90]}` on the clean STEP | same | same numbers as the re-exported run |
| F1, placer mode | re-posed, `--parts J101` | same | 2.8 s, of which 2.4 s is loading the STEP |
| F2: lid 2 mm below the tallest part | `enclosure_pdtap.py --set LID_MARGIN=-2` | lid_height, interference, clearance FAIL | J301 is 2.04 mm above the ceiling; 42 mm³ overlap with the lid at x 149.9–155.9, y 112.9–123.0 |
| F3: J401 moved onto boss H3 (pin 1 at 104.5, 133.7) | re-posed | interference, clearance, keepouts, connector_faces, plug_envelopes FAIL | pin tail 0.52 mm³ into boss H3; header body 9.7 mm³ into screw_H3; pad J401.1 (3V3) 0.38 mm from the hole centre on both outer layers; courtyard over the screw head; the header plug hits the lid (the slot was not moved) |

## Findings about PD Tap's mechanics

1. **USB-C mouth sits 0.5 mm behind the board edge.** J101's F.Fab front is at x = 100.5 and the board edge is at
   x = 100.0. The footprint has no "PCB edge" mark, and the courtyard is what was placed on the edge. A plug overmold
   that reaches the mouth plane when mated hits the 0.5 mm strip of board in front of the receptacle. The overmold size
   (12.35 x 6.5 mm) and the mated stand-off (0 assumed) were not checked against the USB-C drawings, so this is a WARN.
   The fix is either to move J101 0.5 mm left so the mouth is flush with the edge (mech.json: 103.7, 118), or to confirm
   from the HRO drawing that the mated overmold stands off by at least 0.5 mm.
2. **SW401 is a top-push B3U-1000P**, and its actuator is only 1.64 mm above the board, under a lid whose ceiling is
   15.3 mm up (set by J301). It needs a plunger about 13.7 mm long, plus 2 mm through the lid. mech.json says "button
   at the top edge", which reads more like a side-push part (B3U-3000P) through the top wall. Decide which was meant.
3. **J301 (MKDS-1,5, 13.8 mm tall) sets the box height.** Without it the lid could be about 6 mm lower: the headers'
   pin tips are at 8.6 mm. Its wire entries (z 1.8–6.4 mm) end 1.1 mm inside the inner wall, so the wire goes through a
   2 mm wall plus a 1.1 mm gap; that is fine for ferrules. The screws are reached through lid holes.
4. **GND pour on B.Cu reaches 0.20 mm from the edge of every NPTH mounting hole.** That is harmless under printed
   bosses with floating screws. It is not fine with metal standoffs or a chassis that is not at GND, and a thread can
   scrape the hole wall. Inner layers were not checked. A rule area of about 3.0 mm radius at each hole would clear it.
5. **Models:** HRO TYPE-C-31-M-12 and Bourns SRP7028A have no 3D model in KiCad's library at any tag. Get vendor STEP
   files (LCSC/EasyEDA or the makers) before trusting J101's face and envelope numbers. The L201 result does not depend
   much on the exact shape.

## Limits

- The connector table in `enclosure_pdtap.py` (mating points, apertures, plug envelopes) is hand-made from the KiCad
  footprints and models. It is the one place where knowledge of each part sits. Plug sizes are assumptions, and each
  one is stated in its entry.
- The sideways position of a connector face comes from the footprint pose, not from the geometry, because asymmetric
  bodies (J301's tab) would bias a bounding-box centre. The axial position is measured on the geometry (tessellated,
  0.02 mm).
- Only outer copper layers are checked for keep-outs. A re-posed part moves its pads and courtyard but not its tracks.
- Screw threads against the boss pilot are not checked (by design they overlap), nor the screw shank against the board
  hole beyond drill > shank + 0.1.
- The lid is a plain cap with no lip, snaps or gasket. Parts on the bottom side were never exercised (PD Tap is
  top-only), but the code does not exclude them.
- Clearance is exact but costs about 0.13 s per part. Parts more than 5 mm from a body's bounding box are skipped, but
  the base encloses everything, so nearly every part is measured.

## How a placer could call it per move (re-pose trick)

Export the board STEP once (1.2 s) and load it and the enclosure once (2 s). After each move, re-pose only the moved
parts: a rigid transform from the board's pose to the new `[x, y, rot]`, which is what `load_board(..., placement)` does
(the same idea as `tools/battery-bank/groundup/mechcheck.py`). Then run the per-part checks for those parts only
(`--parts`). F1 in placer mode took 0.4 s of checking after the load. A placer would import `fitcheck` and keep the
loaded shapes in memory rather than calling the CLI. For a cheaper screen, tessellate once and use trimesh/manifold
distances, and keep the OCC run for the accepted placement. Re-export the STEP only when the footprint set or a model
changes.

## Outputs (copied to `/mnt/project-files/thermal-mech-2026-12-26/mech/`)

`enclosure_pdtap.step`, `enclosure_pdtap.spec.json`, `model_report.json`, `fit_clean.json`, `fit_bench_clean.json`,
`fit_f1_usb_back.json`, `fit_f1_repose.json`, `fit_f1_repose_J101only.json`, `fit_f2_low_lid.json`, `fit_f3_boss.json`,
`clean_top.png`, `clean_section_y118.0.png` (J101 and J301), `clean_section_y133.7.png` (headers and lid slots),
`clean_section_y102.2.png` (SW401), `clean_3d.png`, `f3_section_y133.7.png`, `f3_top.png`.

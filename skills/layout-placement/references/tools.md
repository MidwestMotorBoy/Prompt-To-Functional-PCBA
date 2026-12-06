# Placement tools: call forms

All under `tools/layout/` (code in `place/`, details in `tools/layout/docs/place.md`). `L` = `tools/layout/layout.sh`.
A run is `$RUNS/<run>` (env.sh: `RUNS` defaults to `$LAYOUT_RUNS`, else `<repo>/../runs`).

| Command | Time | What you get |
|---|---|---|
| `L init <run> example` | 5 s | run folder, template dump `base.e.json`, the board's example moves/copper/routes |
| `L pinmap <REF or glob...> [run]` | 1 s | pads by side (N up, S down, W left, E right) with nets; `centre` = exposed pads |
| `L check-place <run>` | 1 s | FAIL / WARN lines, `PLACECHECK` summary; `placecheck.txt`, `placecheck.json` |
| `L render-place <run> [--window=x0,y0,x1,y1]` | 3 s | `place.png`: both sides, power parts coloured, FAIL parts red, failed `near` pairs joined by a red line |
| `L place <run> <moves.txt>` | 2 min | placement -> copper plan -> DRC -> DC loss; `SCORE` line, `cu.F.png`, `cu.B.png` |
| `L loose <run>` | 1 s | power pads not on the planned copper (after `L place`) |
| `L yard <run> x0,y0,x1,y1` | 2 s | whether planned power copper can leak into an escape yard |
| `L apply-place <run>` | 5 s | `bare.kicad_pcb`: the template with the parts moved and flipped, no copper |
| `L view <run> x0 y0 x1 y1 [nets]` | 5 s | copper picture of a window with net names (after `L place`) |
| `tools/score/score_board.sh <out> <run>/bare.kicad_pcb --no-hot --route=0` | 7 min | shared scorecard: loss, power_open, DRC, blocked edges; drop `--no-hot` for the seven loops (+5 to 10 min) |

`check-place` and `render-place` also take a board file (`<name>.kicad_pcb`); outputs go beside it.

## Moves file

```
# reason for the next line(s)
U404 117.25 68.9 r90            # absolute origin, turn from the template orientation
C446 115.35 69.2 r180
L402 @U404 +0.53 +5.0 r180      # at U404's current origin + offset
R402,R403,R404,R441 +0 +1.9     # group shift from the TEMPLATE spots
nudge C410 -0.3 0               # shift from the current spot
U406 114.7 84.5 r270 B          # flip to the bottom side
beside C403 U401.38 N           # C403's 3V3 pad straight north of U401 pin 38, courtyards 0.15 mm apart
beside R402 C403 E 0.1          # east of C403, centred on it
row R403,R404 R402 E            # a row continuing east
twin Q401,Q402,C430,C438,U403   # Port 2 copies at the port offset (R4xx -> R5xx)
```
Turns: 90 = clockwise as drawn. B mirrors the part (local x) first, then turns. Lines run top to bottom, so a
`twin` line goes after the Port 1 lines it copies. Globs: `twin C4[23]?` copies C420..C439.

## Reading the check

- FAIL `OVERLAP`, `OFFBOARD`, `KEEPOUT`, `FIXED`: illegal; fix before anything else.
- FAIL `HOTCAP`: the first capacitor of a hot loop is not pad to pad with its switch (limit 1.5 mm).
- FAIL `FAR`: a power part away from its partner (rules `near`); the picture will show it as a sprawl.
- WARN `NOVIA`: a pin with nowhere to drop its via; `WALLED`: a pin with no straight 1 mm way out; `FRONT`: a two-pad
  part parked in front of pins it does not serve; `DECAP`: a served capacitor too far from its pin.
- WARN lines on the template's own parts are the starting board's faults; fix those of the block you work on.
- `twins n of m`: how many Port 2 parts repeat Port 1 exactly; `bottom n`: movable parts on the bottom side.

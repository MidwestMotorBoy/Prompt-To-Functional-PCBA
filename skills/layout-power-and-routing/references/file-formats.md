# File formats: copper.txt, routes.txt, board.sh

Both text files: one item per line, `#` starts a comment. Coordinates in mm, board coordinates (KiCad), and they
belong to one placement: if a part moves, its hand copper must move with it.

## Net names

Full board name (`/USB Port 1/AC_SNS_N`) or its end (`AC_SNS_N` if unique). `NAME@N` expands with board.sh
`NET_AT_FMT` (Monolith: `/USB Port N/NAME`; a board with flat net names, such as PD Tap, sets it so `NAME@N` is just `NAME`). An ambiguous short name stops the run with the candidates listed.
A full name with spaces in it is taken as one word, with or without quotes (`via /USB Port 1/VBUS 1,2`). Nets
KiCad named itself (`Net-(U403-FB)`) have no port prefix: write them as they are.

## copper.txt (hand copper, applied after the planner, before KiCad writes the copper)

```
zone  NET LAYER PRIO  x,y x,y x,y ...      pour outline; KiCad fills it with the board's clearances
box   NET LAYER PRIO  x0,y0,x1,y1          rectangular pour
track NET LAYER W     x,y x,y ...          hard track, width W (a polyline: one segment per pair of points)
via   NET x,y [x,y ...]                    0.45/0.3 mm through via(s)
drop  NET LAYER|*  x0,y0,x1,y1             remove the planner's tracks of NET that touch the box AND its vias
                                           inside the box; its zones on that layer are clipped to outside the box
dropz NET LAYER|*  x0,y0,x1,y1             the same, but the planner's vias stay
unvia NET x,y ...                          remove the planner's via of NET at each point (within 0.06 mm)
shift dx dy                                add dx, dy to every coordinate on the lines below; `shift 0 0` ends it
```

- Widths and clearances come from the board's `.kicad_pro` / `.kicad_dru`; Monolith's (PD Tap copied them): tracks at least 0.15 mm (the router lays every signal at 0.15 mm; draw
  hand signal tracks at 0.15 mm too, a net with mixed widths costs Cleanliness); 0.15 mm copper to copper, pads
  included (every net class's clearance in the board's `.kicad_pro`); 0.25 mm between the tracks, vias and pours
  of HighCurrent nets (on Monolith VBUS, PPHV, PACK_P, cell taps) and the tracks and vias of small signals
  (nets in no class), not to pads (the rule in the board's `.kicad_dru`); 0.25 mm to the edge. KiCad DRC, the
  router and `L hcheck` all use these numbers; `L hcheck` prints them.
- `unvia` removes any via the copper plan has laid by the time the hand copper is applied, the ground-escape vias
  at small parts' ground pads included (they are planned before your file is read). Parallel copies do not get the same
  ground-escape vias, so a block of hand copper copied to the other port with `shift` can land on one there: run
  `L hcheck <run>` on the file before the rebuild.
- Planner vias move when a part near them moves, so an `unvia` written for one placement can miss on the next.
  `L place` then prints `hand copper: unvia NET ... MISSED (nearest via of the net: x,y, d mm off)`: correct the
  point; never leave a missed line in the file.
- **`drop` deletes the planner's vias in the box, `dropz` keeps them.** A via joins every layer, so the LAYER word
  of a `drop` does not protect it: `drop NET F.Cu box` takes the F.Cu tracks and pour of NET in the box and every
  planner via of NET inside it, and the pads those vias fed are open afterwards (`power_open`, `L loose`). Use
  `dropz` when you only want copper off one layer (a pour off a filter resistor pad, a tree out of an escape
  channel) and `drop` only when the vias must go too; then check the `ecopper` line of `L place`
  (`drop NET: n tracks, m vias`) against what you meant to remove.
- `drop` / `dropz` remove a planner track when any part of it touches the box (a track that only crosses the box
  goes too, whole: its ends outside the box are then loose). Keep the box tight.
- `drop`, `dropz` and `unvia` never remove the tracks and vias your own file lays, wherever in the file they stand.
- `L hcheck <run>` applies the `drop`, `dropz`, `unvia` lines (and the planner tracks a hand zone removes) before
  it measures, so it does not report copper the rebuild will remove. It reads the board of the last `L place`.
- LAYER: `F.Cu`, `In1.Cu` ... `B.Cu`, as many inner layers as the board has. PRIO: zone priority; 40+ is above every planner pour.
- A hand zone or box removes planner tracks of OTHER nets on its layer that cross it (the router reconnects
  those pads); their vias stay and the pour fills round them.
- Parallel blocks: write the first copy, then `shift <offset>` and the same lines (with `@2` where `NET_AT_FMT` names
  copies), then `shift 0 0`.

Examples (the form only; the coordinates are not spots on any board):

```
# input path: shunt pad straight down the gap between the inductor pads, F.Cu and B.Cu
zone AC_SNS_N@1 F.Cu 40  50.62,48.3 53,48.3 53,56.6 50.85,56.6 50.85,58.5 49.76,58.5 49.76,56.45 50.62,56.45
# Kelvin tap via at the inner edge of the shunt pad (the tap track itself is in routes.txt)
via PPHV@1 49,43.95
# keep PACK_P's pour off the filter resistor pad so the tap is its only way in
dropz PACK_P F.Cu 57.35,70.35,58.6,71.7
# a CC via by hand in a 0.05 mm window (track narrowed to 0.7 mm for it)
via CC2@2 26.4,37.33
track CC2@2 F.Cu 0.2 26.511,38 26.511,37.7 26.4,37.55 26.4,36.6
```

## routes.txt (laid by the router before anything else, pinned)

```
NET x,y REF.PAD [layers]   Kelvin tap from pad REF.PAD to the tap via at x,y (the via itself goes in copper.txt);
                           arrives on an inner layer; every other piece of NET is an obstacle; 0.52 mm pour void
                           (rule area on every layer) round each via of the tap
join NET x,y LAYERS W      join the piece of NET that has copper at x,y to the rest of the net, on the given
                           layer indices (e.g. 0,5), width W
void x,y [r]               extra pour void, radius r (default 0.52 mm), round a hand tap via
shift dx dy                add dx, dy to every x,y on the lines below (a mirrored port); `shift 0 0` ends it
```

`L joins <run>` is the dry run of this file (4 min, no KiCad): it lays the taps and joins on `cu.kicad_pcb`, then
tries every signal net on its own against the result. A `SHUT IN` line is a net that can no longer be routed at
all, with the tap or join that shuts it in ("opens when lifted: join NET x,y"). Picture: `<run>/joins.png`
(`L joins <run> x0 y0 x1 y1` zooms). Run it after every change to `routes.txt` and before every `L route`.
It ends with the via-site check on the planned board and a trial route of the signals (`SITES ...`, see
layout-placement tools): a `SHUTIN` or `NOSITE` line here that the bare placement did not have means planned or
hand copper took a pin's way out or its via sites; a `BOXED` line is a net the trial route left open, with the
nets in its way. `JOINS_TRIAL=0 L joins <run>` leaves the trial route out (2 min).

Layer indices in the router count copper layers from the top: 0 is F.Cu, the last is B.Cu (Monolith: 0 F.Cu,
1 In1, 2 In2, 3 In3, 4 In4, 5 B.Cu; signals on 0, 2, 3, 5; a 4-layer board has 0 to 3). Which layers take signals
and which are planes comes from the board; check a layer index against the board before writing it.

Example (form only): `PPHV@1 49.0,43.95 R425.1` and, for a tap with a hand via, `void 58.75,71.3`.

## Run outputs

| File | What |
|---|---|
| `cu.kicad_pcb` | placed board with power copper (input to route) |
| `terms.json` | power/return net -> terminals `{ref, pads, kind, current_a}` for the power pass |
| `r<i>.routes.json`, `rt.routes.json` | `{"routes": [{"net", "items": [["T", L, ax, ay, bx, by, w] or ["V", -1, x, y, size, drill]], "meta"}], "voids": [{"x","y","r"}]}` |
| `rt.kicad_pcb` | routed + trimmed board; `clean.kicad_pcb` after cleanup |
| `<board>.score.json` | `loss_W`, `power_open`, `drc_errors`, `drc_error_types`, `drc_warnings`, `unconnected` |
| `<board>.dc.json` | per power net: loss, open parts, `peak_A_per_mm` |
| `<board>.e.json` | exact geometry dump (pads per layer, zone fills, tracks, vias) for the viewer and router |

## board.sh (board pack) keys used by this skill

`BOARD_TEMPLATE_DIR`, `BOARD_CONSTRAINTS`, `SOFTNETS`, `ROUTE_SKIP`, `NET_AT_FMT`, `PLANNER`, `PLAN_C`,
`PLAN_OPTS`, `BUS4`, `BUS4B`, `EROUTE_OPTS_DEFAULT`. Any of them can be overridden by setting it
in the environment before calling `layout.sh`. See `tools/layout/README.md` for the full table.

## plan.env (optional, beside moves.txt)

Plain bash assignments, sourced by `copper/plan.sh` after `board.sh`, for this run only. `L place` copies it into the
run folder (and removes a stale one when the moves folder has none).

```
PLAN_C=$BOARD_CONSTRAINTS            # planner constraints: the scoring ones instead of the board's planner overrides
PLAN_OPTS="--sealed=1 --taps=1 ..."  # planner options (see board.sh for the default list)
BUS4="--mode=strip+copy --w=3 --box=x0,y0,x1,y1"   # Monolith: second copy of the pack net on In4, box round the
                                     # pack switch; empty on a board without such a copy
ORTHO_OPTS="--tol=0.2 --snap=0.4 --grow=0.4"       # the 45/90 step (defaults shown); ORTHO=0 turns it off
```

The last plan step (`copper/planner/ortho.py`) redraws every planned and hand-drawn track and every pour outline on
0, 45 and 90 degrees, so the board reads as drawn by a person: an odd-angle track becomes a two-piece dogleg, a
blob outline becomes a few straight edges (a tenth of the corners). It prints one `ortho:` line with what it
redrew and what it had to keep. Measured on two bench boards it costs nothing (loss within 0.005 W, loops within
0.03 nH). Turn it off (`ORTHO=0` in `plan.env`) only to check whether a copper fault comes from it.

# Adding a core to tools/planar/cores.json

Copy the E22 record and replace every number from the maker's data sheet of the E half with its plate, never from memory. Give the source and the date. mm, mm2, mm3, nH.

| Field | Where it is on the sheet |
|---|---|
| `parts` | order numbers of E half, plate, clamp, each with seller, stock, price, date read |
| `Ae`, `Amin`, `le`, `Ve` | effective core parameters **of the E + plate set** (E + E is a different table) |
| `leg`, `inner`, `outer`, `depth` | centre leg width, distance between the outer legs (use the smallest), overall length, depth along the leg |
| `window_h`, `back`, `plate` | leg height of the E half (smallest), its back thickness, plate thickness |
| `cutout.centre` | recommended slot for the centre leg, x then y |
| `cutout.inner_max`, `outer_min` | outer slots: largest inside distance, smallest outside distance |
| `cutout.clamp_min` | overall length and width of the clamp's notch |
| `maker_gapped` | rows [gap, AL, tolerance %] of the gapped versions; used to test the model |
| `AL_ungapped`, or `AL` with `AL_tol` and `gap` for a pre-gapped core | |
| `Bmax_T` | material sheet, saturation at **100 C** |
| `loss_fit` | `kW_m3` typical at 100 C at one point `f`, `B` (peak, half of the swing), exponents `a` (f) and `b` (B), `max_over_typ`. Fit through points around your own frequency; say what is assumed |

If the sheet has no cut-out drawing: slot = largest leg size + 0.2 mm on each dimension, and say so. `wind.py` assumes a rectangular centre leg; round and oval
legs (ER, EQ, PQ) are not supported.

Test the record: a one-turn spec with `leg_gap` set to each `maker_gapped` gap must give the maker's AL within about 10 % (`solve`, `AL_nH`).
A misread dimension shows up here. Then print the footprint 1:1 and lay a real core on it before ordering boards.
Sites that refuse the cloud container: ask for the PDF, or use a distributor or university copy, and write which one you read.

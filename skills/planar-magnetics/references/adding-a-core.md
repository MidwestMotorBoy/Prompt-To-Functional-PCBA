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

Use the nominal sizes: `maker_gapped` is measured on nominal cores. Then take the height tolerance (0.1 to 0.2 mm) off the room that `check` prints. No gapped rows for your grade: another grade of the same shape will do, AL depends on the gap.
Text copies of the sheet scramble the numbers. Match cut-out figures to features by the pattern of the E14, E18 and E22 records, and read loss rows from two copies: frequency and flux get swapped between rows.

Test the record: `python3 wind.py coretest <key>` compares the model with the maker's AL. Over 10 % off means a misread dimension.
Then print the footprint 1:1 and lay a real core on it before ordering boards.
Sites that refuse the cloud container: read them through the web reader, use a distributor or university copy, or ask for the PDF. Write which one you read.

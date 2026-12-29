# tools/planar: inductors and transformers made of board copper around bought cores

**Start with `wind.py`**: draws, checks and solves any winding set on a rectangular-leg E core from one JSON spec (format in its header). How to design with it: `skills/planar-magnetics`.
`inductor.py`, `design.py` and `winding6.py` are the fixed generators of the two example boards.

- `cores.json`: cores that can be bought, with maker's data, stock and price. Add a core here first.
- `inductor.py footprint <core> <out.kicad_mod>`: 3-turn winding on 4 layers as a KiCad net-tie footprint with the routed slots; stops if a turn is a closed ring or a via touches a wrong turn. `resistance` solves its DC ohms.
- `window.py`: 2-D eddy-current solve of the core window (AC resistance, inductance fall with frequency, sharing between parallel layers).
- `design.py`: ripple, flux, saturation at the chip's current limit, copper and core loss for one buck.
- `picture.py`: drawing of the turns and the core cut.


Transformers and 6-layer parts (example `designs/planarllc`):

- `winding6.py footprints|resistance <core>`: 4 : 2 + 2 turn transformer and 2-turn inductor for an E22 core, with the same shorted-turn, via and pad checks.
- `box3d.py`: 3-D field model for self and leakage inductance, fringing and end turns included. Run it alone to compare with the maker's AL values.
- `window.py` `admittance()` / `windings()`: AC resistance of coupled windings.
- `copper_dump.py` (KiCad's python) and `heat3d.py`: 3-D temperature of a finished board with its cores. Job file format in the script; `designs/planarllc/layout/heat.sh` shows the use. A core can have its own `core` and `spacer`, and `windings` names a file with other windings (8 layers, two core sizes: `designs/planarllc8`).
- `picture6.py`: drawing of all six layers.

Needs pyamg, numpy, scipy, shapely, gmsh (`apt-get install libglu1-mesa libxrender1 libxcursor1 libxft2 libxinerama1`), scikit-fem. `inductor.py`'s pattern is fixed at three turns; use `wind.py` for any other.
The outline and slots come from the core's data sheet cut-out drawing. Example: `designs/planarbuck`.

**Always run on a finished board:** `copper_items.py` (KiCad's python), then `short_check.py`. KiCad's rule check does not see a pour that bridges two turns of a net-tie winding; this does. Both example boards' `make_board.sh` call it.

**Copper as drawn:** `drawn.sh <board.kicad_pcb> <job.json>` runs that short check and then works out turns, inductance, leakage and resistance from the finished board's copper (pours, pads, vias, turns, whatever is there), with the core.
It exits 1 when the board is more than 15 % off what the job says was designed, or when a ring closes round a leg. Works for any winding on a core in `cores.json`: name the part, its core and the pads of each port (see `designs/*/layout/drawn_job.json`). Runs in 1 to 2 minutes a part, about 2 GB.
Accuracy: within 2 % of `drawn_check.py` (a Neumann sum over the same currents in air, no core) and of the sheet solver's resistance; +2 to +8 % against the maker's AL on E22; -10 % on the E14, whose gap length is an estimate. Leakage from it includes the terminals; `box3d.py` alone does not and read 46 nH where the drawn copper has 110.
Not in it: skin and proximity loss (`window.py`), and gaps under about 0.1 mm (`short_check.py`). `wind.py job` writes the job file from a winding spec.

`coupon.py <spec.json> <folder>`: a small checked KiCad board of one `wind.py` part, with settings and rules to copy. `examples/`: three specs with operating points.

`look.py`: every copper layer of the finished board round its windings, as one picture.

**Before choosing a board winding at all**, read `payoff/README.md`: when it beats a bought inductor or transformer, and when it does not.

# tools/planar: inductors made of board copper around bought cores

- `cores.json`: cores that can be bought, with maker's data, stock and price. Add a core here first.
- `inductor.py footprint <core> <out.kicad_mod>`: 3-turn winding on 4 layers as a KiCad net-tie footprint with the routed slots; stops if a turn is a closed ring or a via touches a wrong turn. `resistance` solves its DC ohms.
- `window.py`: 2-D eddy-current solve of the core window (AC resistance, inductance fall with frequency, sharing between parallel layers).
- `design.py`: ripple, flux, saturation at the chip's current limit, copper and core loss for one buck.
- `picture.py`: drawing of the turns and the core cut.

Needs numpy, scipy, shapely, gmsh (`apt-get install libglu1-mesa libxrender1 libxcursor1 libxft2 libxinerama1`), scikit-fem. The winding pattern is fixed at three turns; another count needs new `TABS`.
The outline and slots come from the core's data sheet cut-out drawing. Example: `designs/planarbuck`.

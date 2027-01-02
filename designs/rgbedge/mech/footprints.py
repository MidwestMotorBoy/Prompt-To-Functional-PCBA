"""footprints.py: writes the two contact footprints of a side into rgbset.pretty. Plain python + shapely. Both: +y points out of the board.
SidePost: Sinhoo SMTWE2060MTJ, 4.35 mm across, 6.00 mm tall, 2.80 x 1.40 mm stub. The stub sits in a 3.0 mm notch in the board's edge (drawn by the board's geometry.py). Origin: the post's middle, 1.425 mm inside the edge.
SideSpring: Hanbo BAT-03P30H54Y, recommended layout of its drawing. Origin: middle of the land pattern, 2.3 mm behind the housing's front face, which stands 0.15 mm outside the edge; so the clip's pad stops at the edge instead of 0.25 mm past the housing."""
import os, re
from shapely.geometry import Point, box
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../rgbset.pretty/")
def head(n, d, h): return f'''(footprint "{n}" (version 20240108) (generator "hand") (layer "F.Cu")
	(descr "{d}")
	(property "Reference" "REF**" (at 0 {h} 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.15))))
	(property "Value" "{n}" (at 0 4 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.15))))
	(attr smd)
'''
rect = lambda l, w, a, b, c, d: f'\t(fp_rect (start {a} {b}) (end {c} {d}) (stroke (width {w}) (type solid)) (fill no) (layer "{l}"))\n'
EDGE = 1.425; c = Point(0, 0).buffer(2.7, 24) - Point(0, 0).buffer(1.75, 24) - box(-1.75, 0, 1.75, 9) - box(-9, EDGE - .3, 9, 9)
pts = " ".join(f"(xy {x:.3f} {y + 2.2:.3f})" for x, y in c.exterior.coords[:-1]); assert not c.interiors
s = head("SidePost_SMTWE2060MTJ", "Sinhoo SMTWE2060MTJ C2928185, tinned steel post 4.35 x 6.0 mm, stub 2.8 x 1.4 mm in a 3.0 mm notch of the board edge", -3.6)
s += '\t(fp_circle (center 0 0) (end 2.175 0) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))\n' + rect("F.CrtYd", .05, -2.85, -2.85, 2.85, 2.35)
s += f'''	(pad "1" smd custom (at 0 -2.2) (size 0.9 0.9) (layers "F.Cu" "F.Mask" "F.Paste") (options (clearance outline) (anchor circle))
		(primitives (gr_poly (pts {pts}) (width 0) (fill yes)))))
'''
open(P + "SidePost_SMTWE2060MTJ.kicad_mod", "w").write(s)
s = head("SideSpring_BAT-03P30H54Y", "Hanbo BAT-03P30H54Y C56124464, three gold springs 3 mm apart, 9.0 x 3.5 x 5.4 mm, two locating pegs in 0.8 mm holes. Springs stand 1.92 mm out of the front face when free, 3.8 mm above the board", -5.8)
s += rect("F.Fab", .1, -4.5, -3.5, 4.5, 0) + "".join(rect("F.Fab", .1, x - .35, 0, x + .35, 1.92) for x in (-3, 0, 3)) + rect("F.CrtYd", .05, -4.65, -5, 4.65, 2.1)
for i, x in enumerate((-3, 0, 3), 1): s += f'\t(pad "{i}" smd rect (at {x} -4.25) (size 1.2 1.3) (layers "F.Cu" "F.Mask" "F.Paste"))\n'
a, b = -2.1, -.15 - .25; s += f'\t(pad "MP" smd rect (at 0 {(a + b) / 2:.3f}) (size 3.8 {b - a:.2f}) (layers "F.Cu" "F.Mask" "F.Paste"))\n'
for x in (-1.5, 1.5): s += f'\t(pad "" np_thru_hole circle (at {x} -2.9) (size 0.8 0.8) (drill 0.8) (layers "*.Cu" "*.Mask"))\n'
s = re.sub(r"\((at|start|end) ([-\d.]+) ([-\d.]+)", lambda m: f"({m[1]} {m[2]} {round(float(m[3]) + 2.3, 3)}", s)      # origin to the middle of the maker's land pattern, which is what a placement file wants
open(P + "SideSpring_BAT-03P30H54Y.kicad_mod", "w").write(s + ")\n")

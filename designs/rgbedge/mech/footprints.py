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
# SidePlug: Amphenol RotaConnect 10120045, six way. Land pattern of the 4 way drawing 10120045-400C sheet 2, stretched by two positions of 3 mm: NOT from a 6 way drawing, which must be read before any order.
# Seen from above with the fingers pointing at you: blades at -7.5, -1.5, 4.5, forks at -4.5, 1.5, 7.5. Blade and fork touch 2.2 mm behind the fingertips.
# Origin: middle of the pad group, 4.325 mm behind the body's front (the drawing's board edge). The fingers reach 4.4 mm further out. Pin 1 at -x: the left end seen from outside the board.
Y = 4.325; s = head("SidePlug_10120045-600LF", "Amphenol RotaConnect 10120045-600LF, genderless 6 way right-angle board-to-board connector, 3 mm pitch, 3.7 mm high. Land pattern stretched from the 4 way drawing", -5)
s += rect("F.Fab", .1, -10.5, -.025, 10.5, Y) + "".join(rect("F.Fab", .1, round(x - 1.45, 3), Y, round(x + 1.45, 3), 8.725) for x in (-4.5, 1.5, 7.5)) + rect("F.Fab", .1, -10.5, Y, -9.05, 8.725) + "\t(fp_poly (pts " + " ".join(f"(xy {x} {y})" for x, y in ((-8.55, -4.4), (8.55, -4.4), (8.55, -.1), (10.6, -.1), (10.6, .75), (12.65, .75), (12.65, 4.35), (-12.65, 4.35), (-12.65, .75), (-10.6, .75), (-10.6, -.1), (-8.55, -.1))) + ') (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n'
for i in range(6): s += f'\t(pad "{i + 1}" smd rect (at {3 * i - 7.5} {Y - 6.5:.3f}) (size 1.6 4.0) (layers "F.Cu" "F.Mask"))\n'
for x in (-11.5, 11.5): s += f'\t(pad "MP" smd rect (at {x} {Y - 2.15:.3f}) (size 2.0 2.6) (layers "F.Cu" "F.Mask"))\n'
# No paste: the plug is soldered by hand after the factory's oven, and paste would leave bumps under it. Add F.Paste back if the factory fits it.
# Corner marks around the body, so that a plug that sits wrong shows before it is soldered.
for g in (-1, 1): s += "".join(f'\t(fp_line (start {g * x1} {y1}) (end {g * x2} {y2}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n' for x1, y1, x2, y2 in ((8.7, -.13, 10.62, -.13), (10.62, -.13, 10.62, .7), (10.62, 3.65, 10.62, 4.0)))
open(P + "SidePlug_10120045-600LF.kicad_mod", "w").write(s + ")\n")

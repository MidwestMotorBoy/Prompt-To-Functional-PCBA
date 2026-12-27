"""make_footprints.py: writes kvm.pretty/USB3_B_Wuerth_692221030100_Horizontal.kicad_mod. KiCad has no USB 3.0 Type-B footprint.
Hole pattern from the Wuerth 692221030100 datasheet, page 1 "Recommended Hole Pattern" (read 2026-12-27):
row 5..9 at x -4.25 -2.5 0 2.5 4.25, drill 0.70; 2 and 1 at -1.25 / +1.25, 2.00 below; 3 and 4 2.00 below that, drill 0.92;
shell holes 12.04 apart, 2.71 below that, drill 2.30; mating edge 10.30 below the shell holes. Origin: pin 7. Body 14.4 wide."""
import os
os.makedirs("kvm.pretty", exist_ok=True)
N = "USB3_B_Wuerth_692221030100_Horizontal"
pads = [(5, -4.25, 0, 1.2, .7), (6, -2.5, 0, 1.2, .7), (7, 0, 0, 1.2, .7), (8, 2.5, 0, 1.2, .7), (9, 4.25, 0, 1.2, .7),
        (2, -1.25, 2, 1.5, .92), (1, 1.25, 2, 1.5, .92), (3, -1.25, 4, 1.5, .92), (4, 1.25, 4, 1.5, .92), ("SH", -6.02, 6.71, 3.5, 2.3), ("SH", 6.02, 6.71, 3.5, 2.3)]
L = ['(footprint "%s"' % N, '\t(version 20241229)\n\t(generator "make_footprints.py")\n\t(layer "F.Cu")',
     '\t(descr "USB 3.0 Type-B receptacle, right angle, through-hole, Wuerth 692221030100, https://www.we-online.com/catalog/datasheet/692221030100.pdf")',
     '\t(property "Reference" "REF**" (at 0 -2.5 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
     '\t(property "Value" "%s" (at 0 9 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))' % N, '\t(attr through_hole)']
def rect(x0, y0, x1, y1, layer, w):
    L.append('\t(fp_rect (start %g %g) (end %g %g) (stroke (width %g) (type solid)) (fill no) (layer "%s"))' % (x0, y0, x1, y1, w, layer))
rect(-7.2, -1.3, 7.2, 17.01, "F.Fab", 0.1); rect(-8.05, -1.8, 8.05, 17.5, "F.CrtYd", 0.05)
for a in ((-7.32, -1.42, 7.32, -1.42), (-7.32, -1.42, -7.32, 4.6), (7.32, -1.42, 7.32, 4.6)):
    L.append('\t(fp_line (start %g %g) (end %g %g) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))' % a)
for n, x, y, s, d in pads:
    L.append('\t(pad "%s" thru_hole %s (at %g %g) (size %g %g) (drill %g) (layers "*.Cu" "*.Mask") (remove_unused_layers no))' % (n, "rect" if n == 1 else "circle", x, y, s, s, d))
open("kvm.pretty/%s.kicad_mod" % N, "w").write("\n".join(L) + "\n)\n")

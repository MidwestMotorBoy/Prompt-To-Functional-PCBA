"""make_footprints.py: writes the two footprints KiCad does not have into kvm.pretty: a USB 3.0 Type-B socket and TI's RPA0010A package.
USB3_B_Wuerth_692221030100_Horizontal:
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

# TPS56637, package RPA0010A: land pattern from TI SLVSEG1A page 29 (drawing 4224047/A, read 2026-12-27). Origin: package centre.
# Pad 8 is one bar with three fingers, drawn as four overlapping pads. The two long pads 8 and 9 get split paste windows (page 30).
N = "Texas_RPA0010A_VQFN-HR-10_3x3mm_P0.5mm"
pads = [("1", -1.4, -.75, .6, .25), ("2", -1.4, -.25, .6, .25), ("3", -1.4, .25, .6, .25), ("4", -1.4, .75, .6, .25), ("5", -.93, 1.4, .25, .6),
        ("6", .37, .85, .25, 1.7), ("7", .87, 1.4, .25, .6), ("8", .95, -.65, .4, 2.1), ("8", 1.42, -.75, .56, .25), ("8", 1.42, -.25, .56, .25),
        ("8", 1.42, .25, .56, .25), ("9", -.21, -.65, .4, 2.1), ("10", -.93, -1.4, .25, .6)]
L = ['(footprint "%s"' % N, '\t(version 20241229)\n\t(generator "make_footprints.py")\n\t(layer "F.Cu")',
     '\t(descr "VQFN-HR, 10 pins, 3 x 3 mm, TI RPA0010A, https://www.ti.com/lit/ds/symlink/tps56637.pdf#page=29")',
     '\t(property "Reference" "REF**" (at 0 -2.8 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
     '\t(property "Value" "%s" (at 0 2.8 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))' % N, '\t(attr smd)']
rect(-1.5, -1.5, 1.5, 1.5, "F.Fab", 0.1); rect(-1.95, -1.95, 1.95, 1.95, "F.CrtYd", 0.05)
for a in ((1.62, -1.62, 1.62, -1.1), (1.35, -1.62, 1.62, -1.62), (-1.62, 1.62, -1.62, 1.1), (-1.62, 1.62, -1.25, 1.62), (1.62, 1.62, 1.62, 1.1), (1.2, 1.62, 1.62, 1.62)):
    L.append('\t(fp_line (start %g %g) (end %g %g) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))' % a)
L.append('\t(fp_circle (center -1.75 -1.35) (end -1.65 -1.35) (stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS"))')
for n, x, y, w, h in pads:
    lay = '"F.Cu" "F.Mask"' if h > 2 else '"F.Cu" "F.Paste" "F.Mask"'
    L.append('\t(pad "%s" smd roundrect (at %g %g) (size %g %g) (layers %s) (roundrect_rratio %.4f))' % (n, x, y, w, h, lay, .05 / min(w, h)))
    if h > 2:
        for d in (-.525, .525): L.append('\t(pad "" smd roundrect (at %g %g) (size %g 0.95) (layers "F.Paste") (roundrect_rratio 0.125))' % (x, y + d, w))
open("kvm.pretty/%s.kicad_mod" % N, "w").write("\n".join(L) + "\n)\n")

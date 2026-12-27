"""make_footprints.py: writes the footprint KiCad does not have into kvm.pretty: TI's RPA0010A package (TPS56637)."""
import os
os.makedirs("kvm.pretty", exist_ok=True)

def rect(x0, y0, x1, y1, layer, w):
    L.append('\t(fp_rect (start %g %g) (end %g %g) (stroke (width %g) (type solid)) (fill no) (layer "%s"))' % (x0, y0, x1, y1, w, layer))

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

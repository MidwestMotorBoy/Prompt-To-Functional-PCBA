"""make_rjr.py: TI RJR0014A land pattern (SNVSBD5D, drawing 4223976/H, example board layout and stencil). Run from this folder."""
o = ['(footprint "VQFN-HR-14_RJR_3.5x4mm" (version 20241229) (generator "make_rjr.py") (layer "F.Cu")',
     '\t(descr "TI RJR0014A VQFN-HR 14 pins 3.5 x 4 mm, land pattern from drawing 4223976/H")',
     '\t(property "Reference" "REF**" (at 0 -3.2 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
     '\t(property "Value" "VQFN-HR-14_RJR" (at 0 3.4 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))', '\t(attr smd)']
def line(a, b, l, w): o.append('\t(fp_line (start %g %g) (end %g %g) (stroke (width %g) (type solid)) (layer "%s"))' % (*a, *b, w, l))
def rect(x, y, l, w): o.append('\t(fp_rect (start %g %g) (end %g %g) (stroke (width %g) (type solid)) (fill no) (layer "%s"))' % (-x, -y, x, y, w, l))
rect(2.0, 1.75, "F.Fab", 0.1); rect(2.5, 2.25, "F.CrtYd", 0.05)
for a, b in (((-0.25, -2.1), (0.1, -2.1)), ((-0.25, 2.1), (0.1, 2.1))): line(a, b, "F.SilkS", 0.12)
o.append('\t(fp_circle (center -2.55 -1.95) (end -2.45 -1.95) (stroke (width 0.2) (type solid)) (fill yes) (layer "F.SilkS"))')
def pad(n, x, y, w, h): o.append('\t(pad "%s" smd roundrect (at %g %g) (size %g %g) (layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio %.3f))' % (n, x, y, w, h, 0.05 / min(w, h)))
def ell(n, sx, sy, wide, leg):
    """Corner pad: a bar 0.4 high and `wide` wide on the side edge plus a leg up to the end edge, one custom pad."""
    ox, ix = sx * 2.2, sx * (2.2 - wide); y0, y1, ye = sy * 0.95, sy * 1.35, sy * 1.95      # bar 0.95..1.35, leg to 1.95
    pts = [(ox, y0), (ox, y1), (ix + sx * leg, y1), (ix + sx * leg, ye), (ix, ye), (ix, y0)]
    cx, cy = (ix + sx * leg / 2), sy * 1.15
    o.append('\t(pad "%s" smd custom (at %g %g) (size 0.3 0.3) (layers "F.Cu" "F.Mask" "F.Paste") (options (clearance outline) (anchor rect)) (primitives (gr_poly (pts %s) (width 0) (fill yes))))'
             % (n, cx, cy, " ".join("(xy %g %g)" % (round(x - cx, 4), round(y - cy, 4)) for x, y in pts)))
# drawing: x from the package centre, pin 1 top left. Side bars start 2.2 mm out; corner legs 0.35 (left) and 0.4 (right) wide
ell("1", -1, -1, 0.7, 0.35); ell("5", -1, 1, 0.7, 0.35); ell("9", 1, 1, 0.8, 0.4); ell("11", 1, -1, 0.8, 0.4)
for n, y in (("2", -0.525), ("3", 0), ("4", 0.525)): pad(n, -1.85, y, 0.7, 0.25 if n != "3" else 0.3)
for n, x, y in (("14", -1.125, -1.6), ("13", -0.625, -1.6), ("6", -1.125, 1.6), ("7", -0.625, 1.6)): pad(n, x, y, 0.25, 0.7)
pad("12", 0.45, -1.45, 0.4, 1.0); pad("8", 0.45, 1.45, 0.4, 1.0); pad("10", 1.0, 0, 2.4, 0.4)
o.append('\t(embedded_fonts no)\n)')
open("VQFN-HR-14_RJR_3.5x4mm.kicad_mod", "w").write("\n".join(o) + "\n")

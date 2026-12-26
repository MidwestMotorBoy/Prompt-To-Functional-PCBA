"""make_boards.py: writes the small test boards in boards/ (run it again only to change them; the files are kept in
git so the tests read exactly what is checked in). Each board is a few hand-placed pads, tracks, vias and zone fills
with distances that can be checked by hand; test_rules.py states the expected numbers beside each rule.
All boards: 4 copper layers F.Cu, In1.Cu (typed power = the plane layer), In2.Cu, B.Cu."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = '''(kicad_pcb (version 20241229) (generator "handwritten_rules_test")
 (general (thickness 1.6))
 (layers (0 "F.Cu" signal) (4 "In1.Cu" power) (6 "In2.Cu" signal) (2 "B.Cu" signal) (25 "Edge.Cuts" user) (31 "F.CrtYd" user "F.Courtyard"))
'''
def pad(num, x, y, net, w=0.3, h=0.3, rot=0, pin="", thru=False, shape="rect"):
    pf = ' (pinfunction "%s")' % pin if pin else ""
    if thru: return '  (pad "%s" thru_hole circle (at %g %g %g) (size %g %g) (drill 0.8) (layers "*.Cu" "*.Mask") (net "%s")%s)\n' % (num, x, y, rot, w, h, net, pf)
    return '  (pad "%s" smd %s (at %g %g %g) (size %g %g) (layers "F.Cu" "F.Mask") (net "%s")%s)\n' % (num, shape, x, y, rot, w, h, net, pf)
def fp(ref, x, y, pads, rot=0, crt=None):
    s = ' (footprint "T:%s" (layer "F.Cu") (at %g %g %g)\n  (property "Reference" "%s" (at 0 0 0) (layer "F.SilkS"))\n  (property "Value" "v" (at 0 0 0) (layer "F.Fab"))\n' % (ref, x, y, rot, ref)
    if crt: s += '  (fp_rect (start %g %g) (end %g %g) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n' % crt
    return s + "".join(pads) + " )\n"
def seg(x1, y1, x2, y2, net, w=0.2, layer="F.Cu"):
    return ' (segment (start %g %g) (end %g %g) (width %g) (layer "%s") (net "%s"))\n' % (x1, y1, x2, y2, w, layer, net)
def via(x, y, net, size=0.6, a="F.Cu", b="B.Cu"):
    return ' (via (at %g %g) (size %g) (drill 0.3) (layers "%s" "%s") (net "%s"))\n' % (x, y, size, a, b, net)
def zone(net, layer, *rects):
    s = ' (zone (net "%s") (layer "%s") (name "z") (polygon (pts (xy %g %g) (xy %g %g) (xy %g %g) (xy %g %g)))\n' % ((net, layer) + (rects[0][0], rects[0][1], rects[0][2], rects[0][1], rects[0][2], rects[0][3], rects[0][0], rects[0][3]))
    for (x0, y0, x1, y1) in rects:
        s += '  (filled_polygon (layer "%s") (pts (xy %g %g) (xy %g %g) (xy %g %g) (xy %g %g)))\n' % (layer, x0, y0, x1, y0, x1, y1, x0, y1)
    return s + " )\n"
def write(name, body):
    open(os.path.join(HERE, "boards", name + ".kicad_pcb"), "w").write(HEAD + body + ")\n")

# ---- pair: D_P straight 20 mm; D_N beside it at a 0.2 mm copper gap (0.2 mm tracks, centres 0.4 apart), then 1.5 mm
# on to its pad: 21.5 mm. Skew 1.5 mm. GND plane on In1 under all of it. No vias.
PAIR_PADS = fp("J1", 10, 10, [pad("1", 0, 0, "D_P"), pad("2", 0, 0.4, "D_N")]) + fp("U1", 30, 10, [pad("1", 0, 0, "D_P"), pad("2", 0, 1.9, "D_N")])
P = seg(10, 10, 30, 10, "D_P")
write("pair", PAIR_PADS + P + seg(10, 10.4, 30, 10.4, "D_N") + seg(30, 10.4, 30, 11.9, "D_N") + zone("GND", "In1.Cu", (5, 5, 35, 15)))
# ---- pair_split: the same tracks over a plane cut in two, slot from x 19.8 to 20.2 (0.4 mm of each track over no copper)
write("pair_split", PAIR_PADS + P + seg(10, 10.4, 30, 10.4, "D_N") + seg(30, 10.4, 30, 11.9, "D_N") + zone("GND", "In1.Cu", (5, 5, 19.8, 15), (20.2, 5, 35, 15)))
# ---- pair_vias: D_N leaves the top at x 15, runs 10 mm on B.Cu, comes back at x 25 (2 vias; 5 + 10 + 5 + 1.5 = 21.5 mm).
# D_P has no partner beside it from x 15 to 25: 10 of its 20 mm are off the gap (50 % coupled); D_N 10 of 21.5 mm (47 %)
write("pair_vias", PAIR_PADS + P + seg(10, 10.4, 15, 10.4, "D_N") + via(15, 10.4, "D_N") + seg(15, 10.4, 25, 10.4, "D_N", layer="B.Cu") + via(25, 10.4, "D_N")
      + seg(25, 10.4, 30, 10.4, "D_N") + seg(30, 10.4, 30, 11.9, "D_N") + zone("GND", "In1.Cu", (5, 5, 35, 15)))
# ---- hv: HV track 0.5 mm wide along y 20 on F.Cu, an HV via at (30, 20) and 5 mm of HV on In2.Cu.
#   SIG track (0.25 wide) at y 21.25, x 12..18: gap 1.25 - 0.25 - 0.125 = 0.875 mm
#   SIG via (0.6) at (20, 18.6): gap 1.4 - 0.25 - 0.3 = 0.85 mm                 <- worst on F.Cu, at (20, 19.325)
#   GND pad of R1 (0.6 square) at (25, 21.9): gap 1.9 - 0.25 - 0.3 = 1.35 mm
#   GND zone on F.Cu from y 23: gap 2.75 mm
#   In2.Cu: HV track (0.5) at x 30, y 20..25; AUX track (0.2) at x 31: gap 1 - 0.25 - 0.1 = 0.65 mm; the HV via (0.6)
#   is on In2.Cu too: 1 - 0.3 - 0.1 = 0.6 mm                                    <- worst of all, at (30.6, 20)
#   HV2 track at y 19.3 (0.2 wide): 0.35 mm from HV, but in the same rule's net group
write("hv", fp("J2", 10, 20, [pad("1", 0, 0, "HV", 0.5, 0.5)]) + fp("R1", 25, 21.9, [pad("1", 0, 0, "GND", 0.6, 0.6), pad("2", 3, 3, "SIG", 0.6, 0.6)])
      + seg(10, 20, 30, 20, "HV", 0.5) + via(30, 20, "HV") + seg(30, 20, 30, 25, "HV", 0.5, "In2.Cu") + seg(31, 20, 31, 25, "AUX", 0.2, "In2.Cu")
      + seg(12, 21.25, 18, 21.25, "SIG", 0.25) + via(20, 18.6, "SIG") + seg(12, 19.3, 18, 19.3, "HV2", 0.2) + zone("GND", "F.Cu", (5, 23, 35, 30)))
# ---- misc: an IC, two capacitors, a crystal (turned 90 degrees), a test point
#   U1 pads: 1 VDD (50, 50), 2 GND (50, 51), 3 XIN (52, 50), 4 XOUT (52, 51), 5 CLK (50, 53)   (pin names on the pads)
#   C5: 1 VDD (48, 50), 2 GND (47, 50); GND via at (47, 49.2)  -> 2.0 mm to U1.VDD, return via 0.8 mm away
#   C6: 1 VDD (50, 45), 2 GND (50, 44); no via, no pour        -> 5.0 mm to U1.VDD, nearest GND via 6.0 mm away
#   C7: 1 VDD (44, 50), 2 GND (43, 50) on a GND pour (F.Cu)    -> 6.0 mm to U1.VDD, pour at the pad
#   Y1 at (55, 50.5) turned 90: pads 1 XIN (55, 50), 2 XOUT (55, 51), courtyard x 54..56, y 49..52 -> 3.0 mm from U1.XIN
#   SIG on B.Cu along y 50.5 from x 50 to 60 (0.2 wide): 2.0 mm inside Y1's courtyard (2.2 with the half width each
#   side); a SIG via at (55.5, 50.5) inside it, another at (59, 50.5) outside
#   XIN track U1.3 -> Y1.1: 3.0 mm. CLK: U1.5 (50, 53) -> (50, 58) -> (54, 58) R9.1, with a branch from (50, 55) to
#   TP1 (48, 55): U1.5 to R9.1 9.0 mm, TP1 to R9.1 9.0 mm, all track 11.0 mm
write("misc", fp("U1", 51, 50.5, [pad("1", -1, -0.5, "VDD", pin="VDD"), pad("2", -1, 0.5, "GND", pin="GND"), pad("3", 1, -0.5, "XIN", pin="XIN"), pad("4", 1, 0.5, "XOUT", pin="XOUT"), pad("5", -1, 2.5, "CLK", pin="PA8/CLK")])
      + fp("C5", 47.5, 50, [pad("1", 0.5, 0, "VDD"), pad("2", -0.5, 0, "GND")], crt=(-0.9, -0.4, 0.9, 0.4))
      + fp("C6", 50, 44.5, [pad("1", 0, 0.5, "VDD"), pad("2", 0, -0.5, "GND")])
      + fp("C7", 43.5, 50, [pad("1", 0.5, 0, "VDD"), pad("2", -0.5, 0, "GND")])
      + fp("Y1", 55, 50.5, [pad("1", 0.5, 0, "XIN", rot=90), pad("2", -0.5, 0, "XOUT", rot=90)], rot=90, crt=(-1.5, -1, 1.5, 1))
      + fp("R9", 54, 58, [pad("1", 0, 0, "CLK"), pad("2", 1, 0, "GND")]) + fp("TP1", 48, 55, [pad("1", 0, 0, "CLK")])
      + via(47, 49.2, "GND") + seg(47, 50, 47, 49.2, "GND") + zone("GND", "F.Cu", (42, 49, 43.2, 51))
      + seg(50, 50.5, 60, 50.5, "SIG", 0.2, "B.Cu") + via(55.5, 50.5, "SIG") + via(59, 50.5, "SIG")
      + seg(52, 50, 55, 50, "XIN") + seg(52, 51, 55, 51, "XOUT")
      + seg(50, 53, 50, 58, "CLK") + seg(50, 58, 54, 58, "CLK") + seg(50, 55, 48, 55, "CLK"))
# ---- impedance boards (rules_si.py). Tracks 0.25 mm wide on F.Cu over In1 (no stack-up block: the default
# JLC04161H-7628 stack, 0.2104 mm prepreg er 4.4, 15 um mask er 3.8, 35 um copper).
#   imp_pair: D_P and D_N side by side for 20 mm, centres 0.4 apart: copper gap 0.15 mm all along, pads at both ends
IMP_PADS = fp("J3", 10, 10, [pad("1", 0, 0, "D_P"), pad("2", 0, 0.4, "D_N")]) + fp("U3", 30, 10, [pad("1", 0, 0, "D_P"), pad("2", 0, 0.4, "D_N")])
write("imp_pair", IMP_PADS + seg(10, 10, 30, 10, "D_P", 0.25) + seg(10, 10.4, 30, 10.4, "D_N", 0.25) + zone("GND", "In1.Cu", (5, 5, 35, 15)))
#   imp_split: D_N leaves F.Cu at x 15 and runs x 15..25 on B.Cu (two vias), D_P stays on F.Cu. On B.Cu D_N has no
#   partner: 10 mm uncoupled. D_P from x 25 - 1.18 to x 15 + 1.18 has no D_N within 1 mm on F.Cu either: the
#   partner's track ends at x 15 and x 25, so D_P is coupled (gap under 1 mm to the end of D_N) for 1.18 mm past each
#   end: sqrt(1.25^2 - 0.4^2) = 1.184 (centre distance 1 + 0.25)
write("imp_split", IMP_PADS + seg(10, 10, 30, 10, "D_P", 0.25) + seg(10, 10.4, 15, 10.4, "D_N", 0.25) + via(15, 10.4, "D_N")
      + seg(15, 10.4, 25, 10.4, "D_N", 0.25, "B.Cu") + via(25, 10.4, "D_N") + seg(25, 10.4, 30, 10.4, "D_N", 0.25) + zone("GND", "In1.Cu", (5, 5, 35, 15)))
#   imp_se: CLK 10 mm at 0.36 mm wide (about 50 ohm), then 10 mm at 0.20 mm (about 66 ohm), on F.Cu
write("imp_se", fp("J4", 10, 20, [pad("1", 0, 0, "CLK")]) + fp("U4", 30, 20, [pad("1", 0, 0, "CLK")])
      + seg(10, 20, 20, 20, "CLK", 0.36) + seg(20, 20, 30, 20, "CLK", 0.2) + zone("GND", "In1.Cu", (5, 15, 35, 25)))
#   imp_stack: imp_pair with its own stack-up block: 0.15 mm prepreg er 4.0 under F.Cu, 18 um copper, 20 um mask er 3.5
STACK = """ (setup (stackup
  (layer "F.Mask" (type "Top Solder Mask") (thickness 0.02) (epsilon_r 3.5))
  (layer "F.Cu" (type "copper") (thickness 0.018))
  (layer "dielectric 1" (type "prepreg") (thickness 0.15) (material "FR4") (epsilon_r 4.0) (loss_tangent 0.02))
  (layer "In1.Cu" (type "copper") (thickness 0.018))
  (layer "dielectric 2" (type "core") (thickness 1.2) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
  (layer "In2.Cu" (type "copper") (thickness 0.018))
  (layer "dielectric 3" (type "prepreg") (thickness 0.15) (material "FR4") (epsilon_r 4.0) (loss_tangent 0.02))
  (layer "B.Cu" (type "copper") (thickness 0.018))
  (layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.02) (epsilon_r 3.5))
 ))
"""
write("imp_stack", STACK + IMP_PADS + seg(10, 10, 30, 10, "D_P", 0.25) + seg(10, 10.4, 30, 10.4, "D_N", 0.25) + zone("GND", "In1.Cu", (5, 5, 35, 15)))
print("boards written to", os.path.join(HERE, "boards"))

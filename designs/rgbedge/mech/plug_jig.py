"""plug_jig.py <out folder>: printed guide that holds one side plug (Amphenol 10120045-600LF) in place while it is soldered. STEP, STL and a picture. Needs cadquery.
Frame: u along the edge (the footprint's -x), v outward from the board's tab, w up from the board's top face.
The plug's fingers go into the pocket first, then the guide slides onto the 28 mm wide tab until it stops. Print it standing on its flat outer face: no overhangs, no supports."""
import cadquery as cq, os, sys
out = sys.argv[1]; os.makedirs(out, exist_ok=True); # three fits, each on its own; print one guide and try it on a loose plug before the boards come
TAB_SLIP = .1                                                          # play a side on the board's tab
POCKET_SLIP = .1                                                       # play a side at the ends of the plug's fingers: this sets the place along the edge
POCKET_TOP = 3.85                                                      # height of the pocket's ceiling above the board; the plug's fingers end at 3.75
box = lambda u1, u2, v1, v2, w1, w2: cq.Workplane("XY").box(u2 - u1, v2 - v1, w2 - w1, centered=False).translate((u1, v1, w1))
HALF, TAB, T, FRONT, TIP = 17.5, 14.0, 1.6, .2, 4.6                    # guide half width, tab half width, board, body front and fingertips ahead of the tab's edge
b = box(-HALF, HALF, 0, 8, -5, 7)                                       # the block in front of the tab; its face v = 0 is the stop
b = b.union(box(-HALF, HALF, -4.6, 0, -5, -T - .1))                    # shelf under the board
SLIM = 15.5                                                            # on the +u side everything behind the tab's edge ends here: beside side 4 the board grows wider again at 16.05 for the Wi-Fi module (rev U)
b = b.cut(box(SLIM, 20, -5, 0, -6, 8))
for g in (-1, 1):
    a = sorted((g * (TAB + TAB_SLIP), g * (SLIM if g > 0 else HALF))); b = b.union(box(*a, -4.6, 0, -T - .1, 3))                   # cheeks beside the tab
    a = sorted((g * 12.95, g * (SLIM if g > 0 else HALF))); b = b.union(box(*a, -4.6, 0, .15, 3))                              # lips over the tab's corners, outside the hold-down pads
b = b.edges("|Y and >Z").chamfer(.6)
b = b.cut(box(-12.95, 12.95, -.01, FRONT + .1, 0, 7.01))                # room for the plug's body, which hangs over the edge by 0.2 mm
U1, U2 = -8.95 - POCKET_SLIP, 10.5 + POCKET_SLIP
b = b.cut(box(U1, U2, -.01, TIP + .05, .1, POCKET_TOP))                 # pocket: end faces and tips of the fingers set the place
mouth = cq.Workplane("XZ", origin=((U1 + U2) / 2, FRONT + .1, (.1 + POCKET_TOP) / 2)).rect(U2 - U1 + .6, POCKET_TOP - .1 + .6).workplane(offset=-.3).rect(U2 - U1, POCKET_TOP - .1).loft()
b = b.cut(mouth.intersect(box(-20, 20, 0, 8, .1, 7)))                  # 0.3 mm slope at the pocket's mouth; not on the board's side
b = b.cut(cq.Workplane("XY", origin=(0, 4.2, 7)).text("THIS SIDE UP", 3.2, -.4))
board = box(-TAB, TAB, -12, 0, -T, 0).edges("|Z and >Y").fillet(1)
hit = lambda s: b.intersect(s).val().Volume() if b.intersect(s).vals() else 0
W4 = box(16.05, 39, -40, -2.75, -T, 0).union(box(15.95, 39.95, -20.4, -3.65, 0, 3.5))     # side 4: the wider board beside the tab, and the module standing on it
print("touches the wider board and module beside side 4: %.3f mm3" % hit(W4)); assert hit(W4) < .01
P = cq.importers.importStep(os.path.dirname(os.path.abspath(__file__)) + "/../3d/SidePlug_10120045-600LF.step").rotate((0, 0, 0), (0, 0, 1), 180).translate((0, FRONT - 4.325, 0))
print("solid", b.val().isValid(), "pieces", b.solids().size(), "touches board %.3f, plug %.3f mm3" % (hit(board), hit(P))); assert hit(board) < .01 and hit(P) < .01 and b.solids().size() == 1
for d in ("u", "-u"):                                                   # shifted by 0.3 mm the plug must run into the guide, or it guides nothing
    s = P.translate((.3 if d == "u" else -.3, 0, 0)); print("plug 0.3 mm off,", d, "overlap %.2f mm3" % hit(s)); assert hit(s) > .05
pr = b.rotate((0, 0, 0), (1, 0, 0), -90); z = pr.val().BoundingBox().zmin; pr = pr.translate((0, 0, -z))
cq.exporters.export(pr, out + "/plug-guide.stl", tolerance=.02); cq.exporters.export(pr, out + "/plug-guide.step"); bb = pr.val().BoundingBox(); print("size", [round(x, 1) for x in (bb.xlen, bb.ylen, bb.zlen)])
A = cq.Assembly(); A.add(b, name="guide", color=cq.Color(.9, .5, .15)); A.add(board, name="board", color=cq.Color(.3, .6, .4)); A.add(P, name="plug", color=cq.Color(.86, .82, .7)); A.export(out + "/plug-guide-in-use.step")

# A piece of make-believe board: to try guide, plug and footprint against each other, and two plugs against each other, before any board is ordered. Print two, flat. Grooves 0.3 mm deep where the footprint has pads
import re
fp = open(os.path.dirname(os.path.abspath(__file__)) + "/../rgbset.pretty/SidePlug_10120045-600LF.kicad_mod").read(); d = box(-TAB, TAB, -32, 0, -T, 0).edges("|Z and >Y").fillet(1); n = 0
for x, y, w, h in re.findall(r'\(pad "\w+" smd rect \(at (\S+) (\S+)\) \(size (\S+) (\S+)\)', fp):
    x, y, w, h = -float(x), float(y) + FRONT - 4.325, float(w), float(h); d = d.cut(box(x - w / 2, x + w / 2, y - h / 2, y + h / 2, -.3, .1)); n += 1
d = d.cut(cq.Workplane("XY", origin=(0, -24, -T - 1)).pushPoints([(-9, 0), (9, 0)]).circle(1.7).extrude(5)); assert n == 8 and d.solids().size() == 1
feet = P.intersect(box(-20, 20, -12, 0, -.05, .15)); pads = [s.BoundingBox() for s in box(-TAB, TAB, -12, 0, -.3, 0).cut(d).solids().vals()]; out_of = 0
for s in feet.solids().vals():
    f = s.BoundingBox(); out_of += not any(q.xmin - .01 <= f.xmin and f.xmax <= q.xmax + .01 for q in pads)
print("dummy tab:", n, "pads,", feet.solids().size(), "pieces of the plug at board level,", out_of, "not over a pad")
cq.exporters.export(d, out + "/dummy-tab.stl", tolerance=.02); cq.exporters.export(d, out + "/dummy-tab.step")

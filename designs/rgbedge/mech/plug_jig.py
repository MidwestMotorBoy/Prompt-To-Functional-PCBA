"""plug_jig.py <out folder>: printed guide that holds one side plug (Amphenol 10120045-600LF) in place while it is soldered. STEP, STL and a picture. Needs cadquery.
Frame: u along the edge (the footprint's -x), v outward from the board's tab, w up from the board's top face.
The plug's fingers go into the pocket first, then the guide slides onto the 28 mm wide tab until it stops. Print it standing on its flat outer face: no overhangs, no supports."""
import cadquery as cq, os, sys
out = sys.argv[1]; os.makedirs(out, exist_ok=True); SLIP = .1          # play per side; raise it if the print is too tight
box = lambda u1, u2, v1, v2, w1, w2: cq.Workplane("XY").box(u2 - u1, v2 - v1, w2 - w1, centered=False).translate((u1, v1, w1))
HALF, TAB, T, FRONT, TIP = 17.5, 14.0, 1.6, .2, 4.6                    # guide half width, tab half width, board, body front and fingertips ahead of the tab's edge
b = box(-HALF, HALF, 0, 8, -5, 7)                                       # the block in front of the tab; its face v = 0 is the stop
b = b.union(box(-HALF, HALF, -4.6, 0, -5, -T - .1))                    # shelf under the board
for g in (-1, 1):
    a = sorted((g * (TAB + SLIP), g * HALF)); b = b.union(box(*a, -4.6, 0, -T - .1, 3))                   # cheeks beside the tab
    a = sorted((g * 12.95, g * HALF)); b = b.union(box(*a, -4.6, 0, .15, 3))                              # lips over the tab's corners, outside the hold-down pads
b = b.cut(box(-12.95, 12.95, -.01, FRONT + .1, 0, 7.01))                # room for the plug's body, which hangs over the edge by 0.2 mm
b = b.cut(box(-8.95 - SLIP, 10.5 + SLIP, -.01, TIP + .05, .1, 3.85))    # pocket: end faces and tips of the fingers set the place
b = b.edges("|Y and >Z").chamfer(.6)
board = box(-TAB, TAB, -12, 0, -T, 0).edges("|Z and >Y").fillet(1)
hit = lambda s: b.intersect(s).val().Volume() if b.intersect(s).vals() else 0
P = cq.importers.importStep(os.path.dirname(os.path.abspath(__file__)) + "/../3d/SidePlug_10120045-600LF.step").rotate((0, 0, 0), (0, 0, 1), 180).translate((0, FRONT - 4.325, 0))
print("solid", b.val().isValid(), "pieces", b.solids().size(), "touches board %.3f, plug %.3f mm3" % (hit(board), hit(P))); assert hit(board) < .01 and hit(P) < .01 and b.solids().size() == 1
for d in ("u", "-u"):                                                   # shifted by 0.3 mm the plug must run into the guide, or it guides nothing
    s = P.translate((.3 if d == "u" else -.3, 0, 0)); print("plug 0.3 mm off,", d, "overlap %.2f mm3" % hit(s)); assert hit(s) > .05
pr = b.rotate((0, 0, 0), (1, 0, 0), -90); z = pr.val().BoundingBox().zmin; pr = pr.translate((0, 0, -z))
cq.exporters.export(pr, out + "/plug-guide.stl", tolerance=.02); cq.exporters.export(pr, out + "/plug-guide.step"); bb = pr.val().BoundingBox(); print("size", [round(x, 1) for x in (bb.xlen, bb.ylen, bb.zlen)])
A = cq.Assembly(); A.add(b, name="guide", color=cq.Color(.9, .5, .15)); A.add(board, name="board", color=cq.Color(.3, .6, .4)); A.add(P, name="plug", color=cq.Color(.86, .82, .7)); A.export(out + "/plug-guide-in-use.step")

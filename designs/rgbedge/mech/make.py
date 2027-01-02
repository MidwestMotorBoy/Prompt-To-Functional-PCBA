"""make.py <out folder>: 3D file, DXF and dimensioned drawing of the contact board for the printed tile. Simple bodies at the data sheet sizes. Needs cadquery and matplotlib; run layout first (geo.json).
Frame: seen from outside the tile. X right, Z up, Y into the tile. Origin: middle of the board's outer face, so Y = 0 lies 2.0 mm behind the tile's outer face and Z = 0 is 7.5 mm above the table."""
import cadquery as cq, json, sys, os
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
H = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[1]; os.makedirs(out, exist_ok=True); G = json.load(open(H + "/../layout/geo.json"))["place"]
box = lambda x0, x1, y0, y1, z0, z1: cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
cyl = lambda x, r, y0, y1: cq.Workplane("XZ").circle(r).extrude(-(y1 - y0)).translate((x, y0, 0))
A = cq.Assembly(name="rgbedge"); C = lambda *c: cq.Color(*c); A.add(box(-20, 20, 0, 1.6, -6, 6), name="board", color=C(.95, .95, .95))
D, PAD = (6, 11, 16), 1.7
for d in D:
    pin = cyl(d, 1.0, -.5, 0).union(cyl(d, .75, -3.5, -.5)).union(cyl(d, .45, -5.0, -3.5)); A.add(pin, name=f"spring_pin_{d}", color=C(.85, .65, .2)); A.add(cyl(-d, PAD, -.035, 0), name=f"pad_{d}", color=C(.85, .65, .2))
W = {k: G[f"W{k}"][0] for k in (1, 2, 3)}           # wire pads on the back; the layout is seen from outside, so x is the same here
for k, x in W.items(): A.add(box(x - 1.5, x + 1.5, 1.6, 2.6, -2, 2), name=f"wire_joint_{k}", color=C(.7, .7, .7))
rx, ry = G["R1"][0], -G["R1"][1]; A.add(box(rx - .5, rx + .5, -.4, 0, ry - .25, ry + .25), name="resistor_0402", color=C(.2, .2, .2))
A.export(out + "/contact-board.step")
s = cq.Workplane("XY").rect(40, 12); 
for d in D: s = s.moveTo(d, 0).circle(1.0).moveTo(-d, 0).circle(PAD)
cq.exporters.exportDXF(s, out + "/contact-board-outer-face.dxf")

fig = plt.figure(figsize=(16.5, 11.7)); ax = fig.add_axes([.02, .02, .96, .96]); ax.set_xlim(-42, 58); ax.set_ylim(-48, 23); ax.set_aspect("equal"); ax.axis("off")
def dim(x0, y0, x1, y1, t, off=.5, ha="center"):
    ax.annotate("", (x0, y0), (x1, y1), arrowprops=dict(arrowstyle="<->", lw=.8, shrinkA=0, shrinkB=0)); v = x0 == x1
    ax.text((x0 + x1) / 2 + (off if v else 0), (y0 + y1) / 2 + (0 if v else off), t, ha="left" if v and off > 0 else "right" if v else "center", va="center" if v else "bottom", fontsize=11)
ext = lambda *l: [ax.plot((a, c), (b, d), color=".5", lw=.5) for a, b, c, d in l]
ax.text(-40, 21, "Contact board for the 150 mm tile, draft, millimeters", fontsize=18, weight="bold"); ax.text(-40, 18.8, "Nothing here is an order file. The 3D file holds the same shapes.", fontsize=11)
# outer face
ax.text(-27, 14.8, "Outer face, seen from outside the tile", fontsize=13, weight="bold"); ax.add_patch(Rectangle((-20, -6), 40, 12, fill=False, lw=1.4)); ax.plot((0, 0), (-7, 7), "-.", color=".5", lw=.6); ax.plot((-21.5, 21.5), (0, 0), "-.", color=".5", lw=.6)
N = ("GND", "DETECT", "15 V")
for d, n in zip(D, N):
    ax.add_patch(Circle((d, 0), 1.0, fc="#d9b24c", ec="k")); ax.add_patch(Circle((d, 0), .45, fill=False)); ax.add_patch(Circle((-d, 0), PAD, fc="#f1dfae", ec="k")); ax.text(d, 2.7, n, ha="center", fontsize=8); ax.text(-d, 2.7, n, ha="center", fontsize=8)
    ext((d, -1, d, -8)); ax.text(d, -9.2, str(d), ha="center", fontsize=11); ext((-d, -PAD, -d, -8)); ax.text(-d, -9.2, str(d), ha="center", fontsize=11)
ax.text(0, -9.2, "0", ha="center", fontsize=11); ax.text(-11, 4.5, "bare pads, 3.4 wide", ha="center", fontsize=10); ax.text(11, 4.5, "spring pins, base 2.0 wide", ha="center", fontsize=10); ext((-20, 6, -20, 9.5), (20, 6, 20, 9.5)); dim(-20, 9, 20, 9, "40"); ext((-20, 6, -24, 6), (-20, -6, -24, -6)); dim(-23, -6, -23, 6, "12", -.6); ext((20, 0, 24, 0), (20, -6, 24, -6)); dim(23, -6, 23, 0, "6")
# end view
X = 42; ax.text(X - 6, 14.8, "End view", fontsize=13, weight="bold"); ax.add_patch(Rectangle((X, -6), 1.6, 12, fc=".9", ec="k", lw=1.2)); ax.add_patch(Rectangle((X - .5, -1), .5, 2, fc="#d9b24c", ec="k")); ax.add_patch(Rectangle((X - 3.5, -.75), 3, 1.5, fc="#d9b24c", ec="k")); ax.add_patch(Rectangle((X - 5, -.45), 1.5, .9, fc="#d9b24c", ec="k"))
ax.add_patch(Rectangle((X + 1.6, -2), 1, 4, fc="#efe6cd", ec="k")); ax.text(X + 3.2, 0, "wire joints,\nabout 1 mm", ha="left", va="center", fontsize=9)
ext((X, 6, X, 11.5), (X + 1.6, 6, X + 1.6, 9.5), (X - 5, .5, X - 5, 11.5)); dim(X - 5, 11, X, 11, "5.0 free"); ax.text(X + .8, 7.6, "1.6", ha="center", fontsize=11)
ax.plot((X - 2, X - 2), (-8, 8), "--", color="#b03030", lw=1); ax.text(X - 2.3, -9.4, "outer face of the tile,\n2.0 in front of the board", ha="center", va="top", fontsize=10, color="#b03030")
ax.add_patch(Rectangle((rx - .5, ry - .25), 1, .5, fc=".3", ec="k")); ax.annotate("resistor, 0.4 tall", (rx, ry - .3), (-2.5, -4.6), fontsize=9, ha="center", arrowprops=dict(arrowstyle="-", lw=.6))
# inner face
Y = -27; ax.text(-27, -14.6, "Inner face, seen from inside the tile", fontsize=13, weight="bold"); ax.add_patch(Rectangle((-20, Y - 6), 40, 12, fill=False, lw=1.4))
for k, n in ((1, "DETECT"), (2, "GND"), (3, "15 V")): ax.add_patch(Rectangle((-W[k] - 1.5, Y - 2), 3, 4, fc="#f1dfae", ec="k")); ax.text(-W[k], Y + 3, n, ha="center", fontsize=9)
for s_ in (-1, 1): ax.add_patch(Rectangle((15 if s_ > 0 else -20, Y - 6), 5, 12, fc="#cfe3cf", ec="none", alpha=.7)); ax.text(s_ * 17.5, Y, "clip", ha="center", va="center", fontsize=11)
ext((-20, Y - 6, -20, Y - 9.5), (-15, Y - 6, -15, Y - 9.5), (15, Y - 6, 15, Y - 9.5), (20, Y - 6, 20, Y - 9.5), (-6.5, Y - 2, -6.5, Y - 9.5), (6.5, Y - 2, 6.5, Y - 9.5)); dim(-20, Y - 9, -15, Y - 9, "5.0"); dim(15, Y - 9, 20, Y - 9, "5.0"); dim(-6.5, Y - 9, 6.5, Y - 9, "13")
ax.text(-27, Y - 13.5, "Green ends stay free, for the clips. The back holds only three soldered wires, about 24 gauge. Glue them down beside the joints.\nAll 6 contacts sit on the board's center line, 7.5 mm above the table. Pin height tolerance is 0.1 mm (maker's drawing).", fontsize=11, va="top", linespacing=1.6)
fig.savefig(out + "/contact-board-drawing.pdf"); fig.savefig("/tmp/draw.png", dpi=95)
bb = A.toCompound().BoundingBox(); print([round(v, 2) for v in (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)])

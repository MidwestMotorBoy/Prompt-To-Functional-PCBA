"""make.py <out folder>: 3D file, DXF and dimensioned drawing of the contact board for the printed tile. Simple bodies at the data sheet sizes. Needs cadquery and matplotlib; run layout first (geo.json).
Frame: seen from outside the tile. X right, Z up, Y into the tile. Origin: middle of the board's outer face, so Y = 0 lies 2.0 mm behind the tile's outer face and Z = 0 is 7.5 mm above the table."""
import cadquery as cq, json, sys, os
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
H = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[1]; os.makedirs(out, exist_ok=True); G = json.load(open(H + "/../layout/geo.json"))["place"]
box = lambda x0, x1, y0, y1, z0, z1: cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
cyl = lambda x, r, y0, y1: cq.Workplane("XZ").circle(r).extrude(-(y1 - y0)).translate((x, y0, 0))
A = cq.Assembly(name="rgbedge"); C = lambda *c: cq.Color(*c); A.add(box(-27, 27, 0, 1.6, -6, 6), name="board", color=C(.95, .95, .95))
D = (4, 8, 12, 16, 20, 24)
for d in D:
    pin = cyl(d, 1.0, -.5, 0).union(cyl(d, .75, -3.5, -.5)).union(cyl(d, .45, -5.0, -3.5)); A.add(pin, name=f"spring_pin_{d}", color=C(.85, .65, .2)); A.add(cyl(-d, 1.4, -.035, 0), name=f"pad_{d}", color=C(.85, .65, .2))
JX, JZ = (-8.975, 8.975), (-1.25, 3.75); A.add(box(*JX, 1.6, 8.2, *JZ), name="cable_socket", color=C(.9, .87, .75)); A.add(box(-6.5, 6.5, 1.6, 2.4, -3.75, -1.25), name="cable_socket_legs", color=C(.7, .7, .7))
SZ = {"Q1": (4.9, 6.0, 1.75), "Q2": (2.0, 2.1, 1.1), "Q3": (2.9, 2.4, 1.2), "Q4": (2.9, 2.4, 1.2), "D1": (1.7, 2.7, 1.1), "C1": (1.25, 2.0, 1.45)}      # along the leads' rows, across, height
parts = []
for r, p in G.items():
    if r[0] in "PTJ": continue
    a, l, h = SZ.get(r, (.8, 1.6, .9)); x, y, ang = p[:3]; w, v = (l, a) if ang % 180 == 0 else (a, l)          # leads run along x at 0 degrees
    q = (-x - w / 2, -x + w / 2, -y - v / 2, -y + v / 2); parts.append((r, *q, h)); A.add(box(q[0], q[1], 1.6, 1.6 + h, q[2], q[3]), name=r, color=C(.2, .2, .2))
A.export(out + "/contact-board.step")
s = cq.Workplane("XY").rect(54, 12); 
for d in D: s = s.moveTo(d, 0).circle(1.0).moveTo(-d, 0).circle(1.4)
cq.exporters.exportDXF(s, out + "/contact-board-outer-face.dxf")

fig = plt.figure(figsize=(16.5, 11.7)); ax = fig.add_axes([.02, .02, .96, .96]); ax.set_xlim(-42, 58); ax.set_ylim(-48, 23); ax.set_aspect("equal"); ax.axis("off")
def dim(x0, y0, x1, y1, t, off=.5, ha="center"):
    ax.annotate("", (x0, y0), (x1, y1), arrowprops=dict(arrowstyle="<->", lw=.8, shrinkA=0, shrinkB=0)); v = x0 == x1
    ax.text((x0 + x1) / 2 + (off if v else 0), (y0 + y1) / 2 + (0 if v else off), t, ha="left" if v and off > 0 else "right" if v else "center", va="center" if v else "bottom", fontsize=11)
ext = lambda *l: [ax.plot((a, c), (b, d), color=".5", lw=.5) for a, b, c, d in l]
ax.text(-40, 21, "Contact board, millimeters", fontsize=18, weight="bold"); ax.text(-40, 18.8, "Nothing here is an order file. The 3D file holds the same shapes.", fontsize=11)
# outer face
ax.text(-27, 14.8, "Outer face, seen from outside the tile", fontsize=13, weight="bold"); ax.add_patch(Rectangle((-27, -6), 54, 12, fill=False, lw=1.4)); ax.plot((0, 0), (-7, 7), "-.", color=".5", lw=.6); ax.plot((-28.5, 28.5), (0, 0), "-.", color=".5", lw=.6)
N = ("DATA", "GND", "GND", "15 V", "15 V", "DETECT")
for d, n in zip(D, N):
    ax.add_patch(Circle((d, 0), 1.0, fc="#d9b24c", ec="k")); ax.add_patch(Circle((d, 0), .45, fill=False)); ax.add_patch(Circle((-d, 0), 1.4, fc="#f1dfae", ec="k")); ax.text(d, 2, n, ha="center", fontsize=9); ax.text(-d, 2, "GND" if d == 24 else n, ha="center", fontsize=9)
    ext((d, -1, d, -8)); ax.text(d, -9.2, str(d), ha="center", fontsize=11); ext((-d, -1.4, -d, -8)); ax.text(-d, -9.2, str(d), ha="center", fontsize=11)
ax.text(0, -9.2, "0", ha="center", fontsize=11); ax.text(-14, 4.2, "bare pads, 2.8 wide", ha="center", fontsize=10); ax.text(14, 4.2, "spring pins, base 2.0 wide", ha="center", fontsize=10); ext((-27, 6, -27, 9.5), (27, 6, 27, 9.5)); dim(-27, 9, 27, 9, "54"); ext((-27, 6, -31, 6), (-27, -6, -31, -6)); dim(-30, -6, -30, 6, "12", -.6); ext((27, 0, 31, 0), (27, -6, 31, -6)); dim(30, -6, 30, 0, "6")
# end view
X = 42; ax.text(X - 6, 14.8, "End view", fontsize=13, weight="bold"); ax.add_patch(Rectangle((X, -6), 1.6, 12, fc=".9", ec="k", lw=1.2)); ax.add_patch(Rectangle((X - .5, -1), .5, 2, fc="#d9b24c", ec="k")); ax.add_patch(Rectangle((X - 3.5, -.75), 3, 1.5, fc="#d9b24c", ec="k")); ax.add_patch(Rectangle((X - 5, -.45), 1.5, .9, fc="#d9b24c", ec="k"))
ax.add_patch(Rectangle((X + 1.6, JZ[0]), 6.6, JZ[1] - JZ[0], fc="#efe6cd", ec="k")); ax.text(X + 4.9, 1.2, "cable\nsocket", ha="center", va="center", fontsize=9); ext((X, 6, X, 11.5), (X + 1.6, 6, X + 1.6, 9.5), (X + 8.2, 3.75, X + 8.2, 11.5), (X - 5, .5, X - 5, 11.5)); dim(X - 5, 11, X, 11, "5.0 free"); dim(X, 11, X + 8.2, 11, "8.2"); ax.text(X + .8, 7.6, "1.6", ha="center", fontsize=11)
ax.plot((X - 2, X - 2), (-8, 8), "--", color="#b03030", lw=1); ax.text(X - 2.3, -9.4, "outer face of the tile,\n2.0 in front of the board", ha="center", va="top", fontsize=10, color="#b03030"); ext((X + 1.6, 3.75, X + 13, 3.75), (X + 1.6, -1.25, X + 13, -1.25), (X + 1.6, 0, X + 10.5, 0)); dim(X + 12, -1.25, X + 12, 3.75, "5.0"); ax.text(X + 10.6, .1, "0", fontsize=11); ax.text(X + 13.4, 3.6, "+3.75", fontsize=10); ax.text(X + 13.4, -1.6, "-1.25", fontsize=10)
# inner face
Y = -27; ax.text(-27, -14.6, "Inner face, seen from inside the tile", fontsize=13, weight="bold"); ax.add_patch(Rectangle((-27, Y - 6), 54, 12, fill=False, lw=1.4)); ax.add_patch(Rectangle((JX[0], Y + JZ[0]), JX[1] - JX[0], 5, fc="#efe6cd", ec="k")); ax.text(0, Y + 1.2, "cable socket", ha="center", va="center", fontsize=10)
for r, x0, x1, z0, z1, h in parts: ax.add_patch(Rectangle((-x1, Y + z0), x1 - x0, z1 - z0, fc=".8", ec=".3", lw=.6))
for s_ in (-1, 1): ax.add_patch(Rectangle((22 if s_ > 0 else -27, Y - 6), 5, 12, fc="#cfe3cf", ec="none", alpha=.7)); ax.text(s_ * 24.5, Y, "clip", ha="center", va="center", fontsize=11)
ext((-27, Y - 6, -27, Y - 9.5), (-22, Y - 6, -22, Y - 9.5), (22, Y - 6, 22, Y - 9.5), (27, Y - 6, 27, Y - 9.5), (JX[0], Y - 1.25, JX[0], Y - 9.5), (JX[1], Y - 1.25, JX[1], Y - 9.5)); dim(-27, Y - 9, -22, Y - 9, "5.0"); dim(22, Y - 9, 27, Y - 9, "5.0"); dim(JX[0], Y - 9, JX[1], Y - 9, "17.95")
ax.text(-27, Y - 13.5, "Green ends stay free of parts, for the clips. Between them, parts other than the socket stand up to %.2f mm off the board.\nAll 12 contacts sit on the board's center line, 7.5 mm above the table. Pin height tolerance is 0.1 mm (maker's drawing).\nThe plugged-in cable needs about 16 mm from the outer face of the tile, bend included (estimate)." % max(p[5] for p in parts), fontsize=11, va="top", linespacing=1.6)
fig.savefig(out + "/contact-board-drawing.pdf"); fig.savefig("/tmp/draw.png", dpi=95)
bb = A.toCompound().BoundingBox(); print([round(v, 2) for v in (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)], max(max(abs(p[1]), abs(p[2])) for p in parts))

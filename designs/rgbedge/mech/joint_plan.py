"""joint_plan.py <png>: two joined side plugs seen from above and from the side, to scale, from the sizes of Amphenol's drawing 10120045-600. Also checks on the plan that nothing of one board or plug lies above the other, so that a park can be lowered straight down."""
import sys, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
from shapely.geometry import box, Polygon
from shapely.ops import unary_union
from shapely.affinity import rotate
BODY, EDGE, HALF = 48.6, 48.4, 50.8          # as in side.py
yf = BODY - HALF                              # body front, seen from the tile's face
def finger(x0, x1, c0, c1): return Polygon([(x0, yf - .1), (x1, yf - .1), (x1, yf + 4.4 - .5 * c1), (x1 - .5 * c1, yf + 4.4), (x0 + .5 * c0, yf + 4.4), (x0, yf + 4.4 - .5 * c0)])
body = box(-10.5, yf - 4.35, 10.5, yf); F = [finger(-10.5, -9.05, 0, 1)]
for x in (-4.5, 1.5, 7.5): F += [finger(x - 1.45, x - .25, 1, 1), finger(x + .25, x + 1.45, 1, 1)]
blades = [box(x - .15, yf, x + .15, yf + 3.0) for x in (-7.5, -1.5, 4.5)]
plug = unary_union([body] + F); board = box(-14, yf - 12, 14, EDGE - HALF); T = lambda g: rotate(g, 180, origin=(0, 0))
over = plug.intersection(T(plug)).area, board.intersection(T(unary_union([plug, board] + blades))).area, unary_union(blades).intersection(T(plug)).area
print("plan overlap mm2: plug on plug %.3f, board under the other side %.3f, blade on plastic %.3f" % over); assert max(over[:2]) < .05 and over[2] < .05
fig, ax = plt.subplots(1, 2, figsize=(15, 7.6), gridspec_kw=dict(width_ratios=(1.25, 1)), dpi=150); a, b = ax
def put(ax, g, **k):
    for q in (g.geoms if hasattr(g, "geoms") else [g]): ax.add_patch(MP(list(q.exterior.coords), closed=True, **k))
C = ("#3b78c4", "#d9822b"); G = "#4c9a62"
for s, c, nm in ((lambda g: g, C[0], "Park A"), (T, C[1], "Park B")):
    put(a, s(board), fc=G, ec="#2f6340", alpha=.55); put(a, s(plug), fc=c, ec="#222", lw=.8, alpha=.9)
    for q in blades: put(a, s(q), fc="#f1c232", ec="#7a5c00", lw=.6)
for i, t in enumerate(("20 V", "GND", "DET", "HERE", "GND", "20 V")):
    x = -7.5 + 3 * i; a.text(x, yf - 2.2, t, ha="center", va="center", fontsize=10, color="w", weight="bold"); a.text(-x, -yf + 2.2, t, ha="center", va="center", fontsize=10, color="w", weight="bold")
a.plot([-15, 15], [0, 0], "--", color="#555", lw=1); a.text(0, -13.0, "dashed: where the two tiles meet", ha="center", fontsize=10, color="#333")
a.text(-13.6, -11.6, "Park A board", fontsize=11, color="#1d4227"); a.text(13.6, 11.2, "Park B board", fontsize=11, ha="right", color="#1d4227")
a.set_xlim(-15, 15); a.set_ylim(-13.6, 12.4); a.set_aspect("equal"); a.axis("off"); a.set_title("Joined, seen from above: both plugs are the same part", fontsize=13, loc="left")
# side view: y to the right, z up
def side(ax, s, dz, c):
    f = lambda p: [(s * y, z + dz) for y, z in p]; import math
    ax.add_patch(MP(f([(yf - 14, -1.6), (EDGE - HALF, -1.6), (EDGE - HALF, 0), (yf - 14, 0)]), closed=True, fc=G, ec="#2f6340", alpha=.55)); ax.add_patch(MP(f([(yf - 4.35, 0), (yf, 0), (yf, 3.7), (yf - 4.35, 3.7)]), closed=True, fc=c, ec="#222", lw=.8))
    n = [(yf + 2.65 + 1.75 * math.cos(math.radians(q)), 1.95 + 1.75 * math.sin(math.radians(q))) for q in range(-90, 91, 6)]; ax.add_patch(MP(f([(yf, .2)] + n + [(yf, 3.7)]), closed=True, fc=c, ec="#222", lw=.8, alpha=.75))
side(b, 1, 0, C[0]); side(b, -1, 9, C[1]); b.annotate("", (9, 3.2), (9, 7.0), arrowprops=dict(arrowstyle="-|>", lw=3, color="#333")); b.text(9.9, 5.0, "lower it\nstraight down", fontsize=11, va="center")
b.plot([0, 0], [-3, 15], "--", color="#555", lw=1); b.text(-15.6, -2.9, "Park A", fontsize=11); b.text(15.6, 13.6, "Park B", fontsize=11, ha="right")
b.set_xlim(-16.5, 16.5); b.set_ylim(-5, 16); b.set_aspect("equal"); b.axis("off"); b.set_title("Joining, seen from the side", fontsize=13, loc="left")
fig.text(.02, .02, "To scale, from Amphenol's 4 contact drawing stretched to 6 contacts. Joining from above is read off the drawing and not tried yet.", fontsize=9.5, color="#444"); fig.tight_layout(rect=(0, .05, 1, .97)); fig.savefig(sys.argv[1])

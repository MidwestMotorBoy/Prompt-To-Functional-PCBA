"""pins.py <out.png>: how the pins connect the three boards. Left: cut through pin group P1, to scale. Right: which copper layers each group touches (from the "want" table of xfmr/three4/geom.py)."""
import sys, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = plt.Rectangle; T, GAP, CU, D = 1.54, .5, (.035, .03, .03, .035), (.505, .40, .505); MAINS, OUT, FR4, PIN, SOL, FILM = "#c0392b", "#1f6fb2", "#cfe3c4", "#d9b13b", "#9aa0a6", "#e8b23a"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12}); f, (a, b) = plt.subplots(1, 2, figsize=(17, 10.5), gridspec_kw=dict(width_ratios=[1, 1.12]))
def tops(z): o = []; t = z + T; [(o.append(t), None) for t in [z + T, z + T - .54, z + T - .97, z + .035]]; return o
p = lambda x, x0, x1, z0, z1, c, z=2, **k: x.add_patch(R((x0, z0), x1 - x0, z1 - z0, fc=c, zorder=z, **k)); X = [2.54 * i - 3.81 for i in range(4)]; L, H = -7.2, 9.5
p(a, L, H, -1.6, 0, "#7fa58a"); a.text(H - .2, -.8, "main board", ha="right", va="center"); p(a, -5.1, 5.1, 0, 8.5, "#33363d"); p(a, -5.1, 5.1, 8.55, 11, "#111317")
a.text(5.5, 4.2, "socket, 8.5 mm\n(soldered to the main board)", va="center"); a.text(5.5, 9.75, "pin header body, 2.5 mm", va="center")
for x in X: p(a, x - .32, x + .32, -2.9, 1.2, SOL, 3); p(a, x - .55, x + .55, .8, 8.5, "#565b66", 3); p(a, x - .32, x + .32, 2.7, 18.6, PIN, 6)
for i in range(3):
    z = 11 + i * (T + GAP); p(a, L, H, z, z + T, FR4, 2, ec="#6d8b62", lw=.6)
    for k, t in enumerate(tops(z)): p(a, L, H, t - .09, t, MAINS, 3)
    for x in X:
        p(a, x - .55, x + .55, z - .03, z + T + .03, MAINS, 4); p(a, x - .5, x + .5, z, z + T, SOL, 5)
        for lo, hi in ((z + T, z + T + .22), (z - .22, z)):
            if lo >= 11: p(a, x - .8, x + .8, lo, hi, SOL, 4)
    if i < 2: p(a, L, -6.1, z + T + .15, z + T + .35, FILM, 5)
    a.text(H + .25, z + T / 2, "board %d" % (3 - i), va="center")
a.annotate("0.5 mm apart: flat solder joints\nfit in here (film ends before the pins)", (5.1, 11 + T + .25), (5.5, 20.4), arrowprops=dict(arrowstyle="-", lw=1), va="center", zorder=9)
a.text(0, 19.6, "pins, trimmed", ha="center"); a.set_xlim(L - .3, 17); a.set_ylim(-3.2, 21.6); a.set_aspect("equal"); a.axis("off"); a.set_title("Cut through pin group P1 (to scale, copper drawn thicker)", loc="left", fontsize=14)
W = [("P1", {1, 2, 3, 4}, MAINS, "mains,\none end"), ("P2", {1, 2, 3, 4}, MAINS, "mains,\nother end"), ("S1", {2}, OUT, "output\nstart"), ("S2", {1, 4}, OUT, "output\nmiddle"), ("S3", {1, 4}, OUT, "output\nmiddle"), ("S4", {3}, OUT, "output\nend")]
Y = [3.2, 2.2, 1.35, .35]
for i, (n, on, c, s) in enumerate(W):
    x = i * 1.5 + (.5 if i > 1 else 0); p(b, x - .62, x + .62, .2, 3.35, FR4, 1, ec="#6d8b62", lw=.6); p(b, x - .17, x + .17, .2, 3.35, c, 3); p(b, x - .12, x + .12, .2, 3.35, SOL, 4); p(b, x - .075, x + .075, -.35, 3.8, PIN, 5)
    for k, y in enumerate(Y):
        if k + 1 in on: p(b, x - .62, x + .62, y - .05, y + .05, c, 3)
        elif k in (0, 3): p(b, x - .27, x + .27, y - .05, y + .05, c, 3)
    b.text(x, 4.05, n, ha="center", weight="bold", color=c, fontsize=15); b.text(x, -.5, s, ha="center", va="top")
for k, y in enumerate(Y): b.text(-.85, y, "L%d" % (k + 1), ha="right", va="center", weight="bold")
b.set_xlim(-1.4, 8.9); b.set_ylim(-3.6, 4.6); b.axis("off"); b.set_title("Which copper layers each pin group joins, on every board", loc="left", fontsize=14)
b.text(-1.2, -1.5, "Every pin is soldered to the same layers of all three boards, so the\nthree boards work in parallel. A short bar on L1 or L4 is only a solder pad.\nThe main board joins S2 to S3. No pin touches both red and blue.", va="top")
plt.tight_layout(); plt.savefig(sys.argv[1], dpi=110, facecolor="white")

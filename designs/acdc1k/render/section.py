"""section.py <out.png>: cross-section through the middle of the big core, to scale, and one board's layers enlarged. Dimensions as in xfmr/three4 and MECHANICAL.md, nominal."""
import sys, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = plt.Rectangle; CU, D = (.035, .03, .03, .035), (.505, .40, .505); T = 1.54; MAINS, OUT, FR4, FE, FILM = "#c0392b", "#1f6fb2", "#cfe3c4", "#4a4d55", "#e8b23a"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12}); f, (a, b) = plt.subplots(2, 1, figsize=(14, 12.2), gridspec_kw=dict(height_ratios=[.62, 1.0]))
turns = {"P": [(5.9 + i * 5.1, 5.9 + i * 5.1 + 4.6) for i in range(4)], "S": [(7.6 + i * 3.38, 7.6 + i * 3.38 + 2.88) for i in range(5)]}; KIND = "PSSP"
def box(x, z0, x1, z1, c, z=2, **k): a.add_patch(R((x, z0), x1 - x, z1 - z0, fc=c, zorder=z, **k))
box(-44, -1.6, 44, 0, "#7fa58a"); a.text(0, -.85, "main board", ha="center", va="center", zorder=5, fontsize=10)
base, back, win = 11 - 1.3 - 5.1, 5.1, 10.2
for lo, hi in ((base, base + back), (base + back + win, base + 2 * back + win)): box(-32, lo, 32, hi, FE)
for x0, x1 in ((-32, -26.9), (-5.1, 5.1), (26.9, 32)): box(x0, base + back, x1, base + back + win, FE)
mid = base + back + win / 2; a.plot([-32, 32], [mid, mid], color="white", lw=0)
for x0, x1 in ((-32, -26.9), (-5.1, 5.1), (26.9, 32)): a.plot([x0, x1], [mid, mid], color="white", lw=1, zorder=4)
for i in range(3):
    z = 11 + i * 2.04
    for x0, x1 in ((-36.5, -32.6), (-26.4, -5.5), (5.5, 26.4), (32.6, 36.5)): box(x0, z, x1, z + T, FR4, 3, ec="#6d8b62", lw=.6)
    t = z + T
    for k in range(4):
        for p, q in turns[KIND[k]]:
            for s in (1, -1): h = max(CU[k], .17); box(min(s * p, s * q), t - CU[k] / 2 - h / 2, max(s * p, s * q), t - CU[k] / 2 + h / 2, MAINS if KIND[k] == "P" else OUT, 5)
        t -= CU[k] + (D[k] if k < 3 else 0)
    if i < 2:
        for x0, x1 in ((-36, -32.2), (-26.7, -5.3), (5.3, 26.7), (32.2, 36)): box(x0, z + T + .15, x1, z + T + .35, FILM, 4)
a.text(0, base + back / 2, "ferrite E half, lower", color="white", ha="center", va="center", zorder=6); a.text(0, base + back * 1.5 + win, "ferrite E half, upper", color="white", ha="center", va="center", zorder=6); a.text(0, mid + 1.6, "centre leg", color="white", ha="center", zorder=6, fontsize=11)
def dim(x, z0, z1, s, side=1):
    a.annotate("", (x, z0), (x, z1), arrowprops=dict(arrowstyle="<->", lw=1.1, shrinkA=0, shrinkB=0)); a.text(x + side * .6, (z0 + z1) / 2, s, va="center", ha="left" if side > 0 else "right")
dim(39.5, 0, 11, "11.0 mm\nsocket and header"); dim(39.5, 11, 16.62, "5.6 mm\nthree boards"); dim(39.5, 16.62, 25, "8.4 mm")
dim(-39.5, 0, base, "4.6 mm air", -1); dim(-39.5, base, 25, "20.4 mm\ncore", -1)
for z, s in ((0, 0), (25, 0), (11, 0), (16.62, 0)): a.plot([33, 41], [z, z], color="#777", lw=.6, zorder=1)
for z in (0, base, 25): a.plot([-41, -33], [z, z], color="#777", lw=.6, zorder=1)
a.annotate("3.3 mm air", (-16, 18.3), ha="center", va="center"); a.text(-16, 10.3, "1.3 mm air", ha="center", va="center", fontsize=9)
a.set_xlim(-54, 58); a.set_ylim(-2.2, 26); a.set_aspect("equal"); a.axis("off"); a.set_title("Cut through the middle of the big core (to scale, copper drawn thicker)", fontsize=15, loc="left")
# one board, thickness enlarged
z, names = 0., [("L1", "mains, 4 turns", MAINS), ("L2", "output, 5 turns", OUT), ("L3", "output, 5 turns", OUT), ("L4", "mains, 4 turns", MAINS)]; dl = ["0.505 mm prepreg, three sheets: SAFETY BARRIER", "0.40 mm fiberglass core, output to output", "0.505 mm prepreg, three sheets: SAFETY BARRIER"]
b.add_patch(R((0, -.2), 100, .2, fc=FILM)); b.text(50, -.1, "0.2 mm polyimide film and 0.3 mm air, then the next identical board", ha="center", va="center", fontsize=11)
b.add_patch(R((0, 0), 100, T, fc=FR4)); t = T
for k, (n, s, c) in enumerate(names):
    m, w = (4, 4.6) if KIND[k] == "P" else (5, 2.88); o = 5.9 if m == 4 else 7.6; h = CU[k]
    for i in range(m): x = (o + i * (w + .5) - 5.5) / 20.9 * 100; b.add_patch(R((x, t - h), w / 20.9 * 100, h, fc=c))
    b.text(-1.5, t - h / 2, n, ha="right", va="center", weight="bold", color=c); b.text(101.5, t - h / 2, "%s, 1 oz" % s, va="center", color=c)
    t -= h
    if k < 3: b.text(50, t - D[k] / 2, dl[k], ha="center", va="center", weight="bold" if k != 1 else "normal"); t -= D[k]
b.add_patch(R((0, T), 100, .2, fc=FILM)); b.text(50, T + .1, "0.2 mm polyimide film and 0.3 mm air", ha="center", va="center", fontsize=11)
b.annotate("", (-9, 0), (-9, T), arrowprops=dict(arrowstyle="<->", lw=1.1, shrinkA=0, shrinkB=0)); b.text(-10, T / 2, "1.54 mm", ha="right", va="center")
b.text(0, -.33, "core centre leg this side", ha="left", va="center", fontsize=11, color="#555"); b.text(100, -.33, "core outer leg this side", ha="right", va="center", fontsize=11, color="#555")
b.set_xlim(-24, 130); b.set_ylim(-.42, 1.85); b.axis("off"); b.set_title("The middle board, thickness stretched to show the layers (all three are identical)", fontsize=15, loc="left"); plt.tight_layout(); plt.savefig(sys.argv[1], dpi=110, facecolor="white")

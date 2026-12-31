"""report.py: draws pics/inductors.png and pics/transformers.png from sweep.json and transformer.json."""
import json, os
import numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle
H = os.path.dirname(os.path.abspath(__file__)); os.makedirs(H + "/pics", exist_ok=True); INK, SUB = "#1f1f1f", "#6b6b6b"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": SUB, "xtick.color": SUB, "ytick.color": SUB})
CM = LinearSegmentedColormap.from_list("d", ["#c23234", "#ea9a98", "#efefef", "#8fbdf0", "#1f66bd"]); LIM = 1.5


def inductors():
    R = json.load(open(H + "/sweep.json")); conv = sorted({(r["vin"], r["vo"]) for r in R}); amps = sorted({r["io"] for r in R}); fs = sorted({r["f"] for r in R})
    fig, ax = plt.subplots(2, 4, figsize=(14, 8.6), sharex=True, sharey=True)
    for row, k in enumerate(("same_area", "same_area_h")):
        for col, c in enumerate(conv):
            a = ax[row, col]; a.set_xlim(0, len(fs)); a.set_ylim(0, len(amps))
            for r in R:
                if (r["vin"], r["vo"]) != c: continue
                x, y = fs.index(r["f"]), amps.index(r["io"]); v = min(r["by_core"].values(), key=lambda v: v["board"]["P"]) if r["by_core"] else None
                if v and v[k]: d = (v[k]["P"] - v["board"]["P"]) / r["W"] * 100; t = "%+.1f" % d if abs(d) >= .05 else "0"
                elif v: d, t = LIM, "only\nboard"
                elif r["bought"]: d, t = -LIM, "only\nbought"
                else: d, t = None, "none"
                a.add_patch(Rectangle((x + .03, y + .03), .94, .94, color="#ffffff" if d is None else CM(.5 + .5 * np.clip(d / LIM, -1, 1))))
                a.text(x + .5, y + .5, t, ha="center", va="center", fontsize=6.3 if len(t) > 4 else 8, color="#ffffff" if d is not None and abs(d) > 1.0 else INK)
            a.set_xticks(np.arange(len(fs)) + .5, ["%g" % (f / 1e6) for f in fs]); a.set_yticks(np.arange(len(amps)) + .5, amps); a.tick_params(length=0); [s.set_visible(False) for s in a.spines.values()]
            if row == 0: a.set_title("%g V to %g V" % c, fontsize=10.5, color=INK)
            if row == 1: a.set_xlabel("switching frequency, MHz")
            if col == 0: a.set_ylabel(("bought part may be any height" if row == 0 else "bought part no thicker overall") + "\nload current, A")
    fig.suptitle("Board winding against bought inductor: efficiency points gained by the board winding", x=.01, ha="left", fontsize=13, y=.985)
    fig.text(.01, .938, "Blue: the board winding loses less. Red: the bought part loses less. Both get the same board area; each side uses its own best design. Calculated, not measured.", color=SUB, fontsize=9.5)
    fig.tight_layout(rect=(0, 0, 1, .935)); fig.savefig(H + "/pics/inductors.png", dpi=170, facecolor="#ffffff"); plt.close(fig)


def transformers():
    R = json.load(open(H + "/transformer.json")); fig, ax = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    S = (("board", "windings in the board", "#257de0"), ("bought", "bought planar part", "#d95d1c"), ("wound", "litz on a PQ core", "#138a72"))
    for a, rn in zip(ax, ("48:12", "48:24")):
        for k, n, col in S:
            p = [(r["W"], r[k]["P"] / r["W"] * 100) for r in R if r["ratio"] == rn and r["f"] == 3e5 and r[k]]; a.plot(*zip(*p), color=col, lw=2, marker="o", ms=5, label=n, mec="#ffffff", mew=.8)
        a.set_xscale("log"); a.set_xticks([15, 30, 60, 100, 200, 500], [15, 30, 60, 100, 200, 500]); a.minorticks_off(); a.set_ylim(0, 2); a.grid(axis="y", color="#e6e6e6", lw=.8); a.set_axisbelow(True); a.tick_params(length=0)
        [a.spines[s].set_visible(False) for s in ("top", "right", "left")]; a.set_title(rn.replace(":", " V to ") + " V, 300 kHz", fontsize=10.5, loc="left"); a.set_xlabel("power, W")
    ax[0].set_ylabel("transformer loss, % of power"); ax[1].legend(frameon=False, loc="upper right")
    fig.suptitle("Transformer loss by how it is made", x=.01, ha="left", fontsize=13); fig.text(.01, .895, "A line stops at 60 K rise in still air, or at the maker's rated power for the bought part. Calculated, not measured.", color=SUB, fontsize=9.5)
    fig.tight_layout(rect=(0, 0, 1, .9)); fig.savefig(H + "/pics/transformers.png", dpi=170, facecolor="#ffffff")


if __name__ == "__main__": inductors(); transformers()

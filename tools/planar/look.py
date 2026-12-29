"""look.py <items.json from copper_items.py> <out.png> [margin mm, default 3]: every copper layer of the finished board round its windings,
turns in yellow, pours and tracks by net. Open it and follow the slit of every turn past the tabs: a pour that crosses one is a short."""
import json, sys
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.path import Path; from matplotlib.patches import PathPatch
D = json.load(open(sys.argv[1])); mg = float(sys.argv[3]) if len(sys.argv) > 3 else 3.; L = list(dict.fromkeys(i[0] for i in D["items"])); L.sort(key=lambda l: (l == "B.Cu", l != "F.Cu", int(l[2:-3]) if l[2:-3].isdigit() else 0))
nets = sorted({i[2] for i in D["items"] if i[2]}); pal = plt.get_cmap("tab20").colors; col = {n: pal[k % 20] for k, n in enumerate(nets)}
P = [q for i in D["items"] if i[1] == "turn" for p in i[4] for q in p[0]] or [q for i in D["items"] for p in i[4] for q in p[0]]; x, y = zip(*P); X, Y = (min(x) - mg, max(x) + mg), (max(y) + mg, min(y) - mg)
nc = min(4, len(L)); nr = -(-len(L) // nc); w = 6.; f, ax = plt.subplots(nr, nc, figsize=(w * nc, w * nr * (Y[0] - Y[1]) / (X[1] - X[0]) + .6), constrained_layout=True, squeeze=False); [a.axis("off") for a in ax.flat]
for a, l in zip(ax.flat, L):
    for kind in ("zone", "track", "turn", "pad", "via"):
        for m, k, n, r, ps in D["items"]:
            if m != l or k != kind: continue
            for p in ps:
                v, c = [], []
                for q in p:
                    if len(q) > 2: v += q + [q[0]]; c += [Path.MOVETO] + [Path.LINETO] * (len(q) - 1) + [Path.CLOSEPOLY]
                if v: a.add_patch(PathPatch(Path(v, c), fc="#e8cf4a" if k == "turn" else col.get(n, "#bbb"), ec="k", lw=.4, alpha=.75))
                if k == "pad" and n and X[0] < p[0][0][0] < X[1] and Y[1] < p[0][0][1] < Y[0] and (max(q[0] for q in p[0]) - min(q[0] for q in p[0])) > 1: a.text(sum(q[0] for q in p[0]) / len(p[0]), sum(q[1] for q in p[0]) / len(p[0]), n, ha="center", fontsize=7)
    for s in D["slots"]: a.fill(*zip(*s), color="#333")
    a.set_xlim(*X); a.set_ylim(*Y); a.set_aspect("equal"); a.set_title(l)
f.savefig(sys.argv[2], dpi=90); print(sys.argv[2])

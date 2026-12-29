"""picture6.py <core> <out.png>: the six copper layers of the transformer and the inductor of winding6.py."""
import sys
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from winding6 import *
COL = dict(P="#c8702a", S1="#2f78b4", S2="#3d9970", L="#8a6bb0")
WHO = dict(T=("P", "S1", "S2", "S1", "S2", "P"), L=("L",) * 6)
SAY = dict(T=("primary, turns 1 and 2", "secondary 1, turn 1", "secondary 2, turn 1", "secondary 1, turn 2", "secondary 2, turn 2", "primary, turns 3 and 4"), L=("turn 1", "turn 1", "turn 1", "turn 2", "turn 2", "turn 2"))
c = core(sys.argv[1]); P = parts(c); fig, ax = plt.subplots(2, 6, figsize=(17, 9.2), constrained_layout=True)
for r, k in enumerate("TL"):
    cop, nodes, pads = P[k]
    for i, l in enumerate(LAYERS):
        a = ax[r][i]; a.fill(*cop[l].exterior.xy, color=COL[WHO[k][i]])
        for s in slots(c): a.fill(*s.exterior.xy, color="#4a4a4a")
        for n, (ls, vs) in nodes.items(): a.plot(*zip(*vs), "o", ms=2.6, color="w" if l in ls else "#999", mec="k", mew=.4)
        for n, (m, q, ls) in pads.items():
            if l in ls and l in ("F.Cu", "B.Cu"): a.text((q[0] + q[2]) / 2, q[3] + .7 if q[1] > 0 else q[1] - 1.8, m, ha="center", fontsize=9)
        a.set_aspect("equal"); a.set_xlim(-13, 13); a.set_ylim(-20.5, 19.5); a.axis("off"); a.set_title("Layer %d: %s" % (i + 1, SAY[k][i]), fontsize=10)
    ax[r][0].text(-14, 0, ("Transformer T1", "Inductor L1")[r], rotation=90, va="center", ha="center", fontsize=12)
fig.savefig(sys.argv[2], dpi=130)

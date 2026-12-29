"""Checkpoint pictures from sizing.json, /tmp/psfb_wave.npz and the system.c traces.  plots.py TRACEDIR OUTDIR"""
import sys, json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
tr, od = sys.argv[1:3]
INK, SEC, GRID = "#191919", "#666666", "#e6e6e6"; B, O, A, Y = "#257de0", "#f47230", "#00b894", "#f2a600"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#bbbbbb", "axes.labelcolor": SEC, "xtick.color": SEC, "ytick.color": SEC, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": .7, "axes.titlesize": 11, "axes.titlelocation": "left", "axes.titlecolor": INK, "lines.linewidth": 2, "axes.axisbelow": True})
def head(f, t, s): f.text(.012, .985, t, fontsize=15, color=INK, va="top", weight="bold"); f.text(.012, .945, s, fontsize=10, color=SEC, va="top")
def rd(n): return np.genfromtxt(tr + "/" + n + ".csv", delimiter=",", names=True)
# 1 output range and losses
f, ax = plt.subplots(1, 2, figsize=(13, 6)); f.subplots_adjust(left=.06, right=.985, top=.82, bottom=.1, wspace=.17)
head(f, "Full power needs about 1,090 to 1,130 W from the outlet", "Calculated from the loss model in sizing.py, 120 V in. Part figures marked ASSUMED in that file still need a check against the makers' sheets.")
v = np.linspace(1, 400, 400); i = np.minimum(10, 1000 / v); ax[0].fill_between(v, i, color=B, alpha=.12, lw=0); ax[0].plot(v, i, color=B); ax[0].plot([400, 400], [0, 2.5], color=B)
for x, y, s, dx, dy in ((100, 10, "100 V, 10 A", 8, .1), (200, 5, "200 V, 5 A", 8, .1), (400, 2.5, "400 V, 2.5 A", -62, .55)): ax[0].plot(x, y, "o", ms=8, color=B, mec="white", mew=2); ax[0].text(x + dx, y + dy, s, color=INK)
ax[0].text(20, 5, "10 A limit", color=SEC); ax[0].text(205, 2, "1000 W limit", color=SEC); ax[0].set(xlim=(0, 420), ylim=(0, 11.5), xlabel="Output voltage (V)", ylabel="Output current (A)", title="Output range")
s = [r for r in json.load(open("sizing.json")) if r["pout"] > 400]; x = np.arange(len(s)); bot = np.zeros(len(s))
grp = [("Power factor stage and line", lambda r: r["pfc120"]["total"] + 6, B), ("Bridge transistors", lambda r: r["loss"]["fet_cond"] + r["loss"]["fet_switch"] + r["loss"]["gate"], O), ("Transformer and choke", lambda r: r["loss"]["xfmr_cu"] + r["loss"]["xfmr_core"] + r["loss"]["Lo"], A), ("Output rectifiers and clamp", lambda r: r["loss"]["rect"] + r["loss"]["clamp_ring"] + r["loss"]["shunt"] + r["loss"]["bleed"], Y)]
for n_, g, c in grp: h = np.array([g(r) for r in s]); ax[1].bar(x, h, .6, bottom=bot, color=c, label=n_, edgecolor="white", lw=1.5); bot += h
for k, r in enumerate(s): ax[1].text(k, bot[k] + 2, "%.0f W\n%.1f %%" % (bot[k], 100 * r["pout"] / (r["pout"] + bot[k])), ha="center", color=INK)
ax[1].set_xticks(x, ["%g V\n%.3g A" % (r["vo"], r["io"]) for r in s]); ax[1].set(ylim=(0, 185), ylabel="Loss (W)", title="Loss and efficiency across the range"); ax[1].grid(axis="x", visible=False); ax[1].legend(frameon=False, ncol=2, loc="upper right", labelcolor=SEC)
f.savefig(od + "/1-range-and-losses.png", dpi=160); plt.close(f)
# 2 switching waveforms
z = np.load("/tmp/psfb_wave.npz"); f, ax = plt.subplots(3, 2, figsize=(13, 8.5), sharex=True); f.subplots_adjust(left=.065, right=.985, top=.87, bottom=.07, hspace=.28, wspace=.13)
head(f, "The clamp keeps the output rectifiers near 930 V, on 1200 V parts", "Circuit simulation (ngspice) of the isolated stage at 100 kHz, 390 V bus, 10 µH leakage, 40 kΩ clamp. Two full cycles.")
for c, (k, t_) in enumerate((("400V_2A5", "400 V, 2.5 A"), ("100V_10A", "100 V, 10 A"))):
    d = z[k]; t = d[:, 0] - d[0, 0]; m = t < 20e-6; t = t[m] * 1e6; w = d[m][:, 2:] if d.shape[1] == 12 and abs(d[0, 1]) == abs(d[0, 0]) else d[m][:, 1:]
    ax[0, c].plot(t, w[:, 0], color=B, lw=1.6); ax[0, c].axhline(1200, color=SEC, lw=1.2, ls="--"); ax[0, c].text(.2, 1215, "1200 V rating", color=SEC, va="bottom"); pk = w[:, 0].max(); ax[0, c].text(19.9, pk + 25, "peak %.0f V" % pk, ha="right", color=INK); ax[0, c].set(ylim=(-60, 1400), title=t_ + ": rectifier voltage (V)")
    ax[1, c].plot(t, w[:, 1], color=O, lw=1.6); ax[1, c].set(ylim=(-19, 19), title="Transformer primary current (A)")
    ax[2, c].plot(t, w[:, 2], color=A, lw=1.6); ax[2, c].set(ylim=(0, 13), title="Output choke current (A)", xlabel="Time (µs)", xlim=(0, 20))
f.savefig(od + "/2-switching-waveforms.png", dpi=160); plt.close(f)
# 3 behaviour
f, ax = plt.subplots(2, 4, figsize=(16, 7.6)); f.subplots_adjust(left=.045, right=.99, top=.85, bottom=.08, hspace=.35, wspace=.24)
head(f, "Regulation, soft start and short-circuit limiting all hold in simulation", "Time-stepped model of the whole converter with its control loops (system.c), 120 V 60 Hz input. Not yet measured on hardware.")
def pr(c, n, t0, top, bot_, ta, tb, un=1e3, xl="Time (ms)", x0=None):
    d = rd(n); t = (d["t"] - t0) * un
    for r, (cols, ti) in enumerate((top, bot_)):
        for col, cc, nm in cols: ax[r, c].plot(t, d[col], color=cc, lw=1.7, label=nm)
        ax[r, c].set_title(ti)
        if len(cols) > 1: ax[r, c].legend(frameon=False, labelcolor=SEC, loc="best")
        ax[r, c].set_xlim(ta, tb)
    ax[1, c].set_xlabel(xl); return d
d = rd("line"); pr(0, "line", d["t"][0], ([("vline", B, 0)], "Full load: outlet voltage (V)"), ([("iline", O, 0)], "Full load: line current ahead of the filter (A)"), 0, 33.3)
pr(1, "start", .35, ([("vo", B, "Output"), ("vbus", O, "Internal bus")], "Start to 400 V, 1000 W load (V)"), ([("il", A, 0)], "Choke current (A)"), -40, 300)
pr(2, "step", .7, ([("vo", B, 0)], "Load 100 W to 1000 W and back: output (V)"), ([("vbus", O, 0)], "Same step: internal bus (V)"), -4, 38); ax[0, 2].set_ylim(395, 405)
pr(3, "short", .7, ([("vo", B, 0)], "Output shorted for 3 ms at 400 V (V)"), ([("il", A, 0)], "Choke current (A)"), -.2, 8); ax[1, 3].axhline(10, color=SEC, lw=1.2, ls="--"); ax[1, 3].text(7.9, 10.2, "10 A limit", ha="right", color=SEC); ax[1, 3].set_ylim(0, 17)
f.savefig(od + "/3-system-behaviour.png", dpi=160)

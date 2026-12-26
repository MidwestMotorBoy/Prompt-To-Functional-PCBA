"""plot_ml.py <fit_ml json> <run name> <out.png>
Two panels: TI LM1117 curve shape (vendor, legacy sheet h = 10, legacy fitted sheet, multilayer, kct), and every
vendor point, multilayer vs vendor (fit and check set), legacy fitted sheet hollow. Reads <work>/fit.json (legacy fits)
and tools/thermal-kct/results/three_way.json (kct)."""
import sys, os, json
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.environ.get("THERMAL_CAL_WORK", "/home/user/work/thermal-cal/run")
R = json.load(open(sys.argv[1]))["runs"][sys.argv[2]]["points"]; F = json.load(open(os.path.join(WORK, "fit.json")))["fits"]
K = {r["name"]: r for r in json.load(open(os.path.join(HERE, "..", "thermal-kct", "results", "three_way.json")))["rows"]}
old = {x["name"]: x for k in ("c_a",) for v in F[k]["per_curve"].values() for x in v["points"]}
o10 = {x["name"]: x for v in F["h10"]["per_curve"].values() for x in v["points"]}
ink, ink2, grid_c = "#191919", "#666666", "#e5e5e5"; S = ["#257de0", "#f47230", "#00b894", "#6a4ce2"]
plt.rcParams.update({"font.size": 9, "axes.edgecolor": ink2, "axes.labelcolor": ink, "xtick.color": ink2, "ytick.color": ink2})
fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.8))
for i, (cid, lab) in enumerate((("ti_lm1117_sot223", "SOT-223 1 oz"), ("ti_lm1117_to252", "TO-252 2 oz"))):
    pts = sorted([x for x in R if x["curve"] == cid and x["use"] == "fit"], key=lambda x: x["area"]); a = [x["area"] for x in pts]
    ax[0].plot(a, [x["target"] for x in pts], "o", ms=8, color=S[i], mec="white", mew=2, label=f"{lab}: vendor")
    ax[0].plot(a, [x["model"] for x in pts], "-", lw=2, color=S[i], label=f"{lab}: multilayer (new)")
    ax[0].plot(a, [old[x["name"]]["model"] for x in pts], "--", lw=1.2, color=S[i], label=f"{lab}: sheet, fitted h 13.7 k 0.7")
    ax[0].plot(a, [o10[x["name"]]["model"] for x in pts], ":", lw=1.2, color=S[i], label=f"{lab}: sheet h = 10 (legacy)")
    ax[0].plot(a, [K[x["name"]]["kct_default"] for x in pts], "-.", lw=1.0, color=ink2 if i else "#aaaaaa", label=f"{lab}: kct defaults")
ax[0].set_xscale("log"); ax[0].set_yscale("log"); ax[0].set_xlabel("top copper area, mm2 (TI 127 x 114 mm board)"); ax[0].set_ylabel("rise under tab per watt, K/W")
ax[0].set_title("Curve shape, TI LM1117 Table 9-2", color=ink, fontsize=10); ax[0].grid(color=grid_c, lw=0.6); ax[0].legend(fontsize=6, frameon=False, ncol=2)
lo, hi = 10, 330
for use, mk in (("fit", "o"), ("check", "s")):
    xs = [x["target"] for x in R if x["use"] == use]
    ax[1].plot(xs, [old[x["name"]]["model"] for x in R if x["use"] == use], mk, ms=6, mfc="white", color=S[1], mew=1.2, ls="none", label=f"{use} set: sheet fitted (old)")
    ax[1].plot(xs, [x["model"] for x in R if x["use"] == use], mk, ms=6, color=S[0], ls="none", label=f"{use} set: multilayer (new)")
ax[1].plot([lo, hi], [lo, hi], color=ink2, lw=1); ax[1].fill_between([lo, hi], [lo * 0.8, hi * 0.8], [lo * 1.2, hi * 1.2], color=grid_c, alpha=0.6, lw=0, label="+-20 %")
ax[1].set_xscale("log"); ax[1].set_yscale("log"); ax[1].set_xlim(lo, hi); ax[1].set_ylim(lo, hi)
ax[1].set_xlabel("vendor theta-JA - theta-JC, K/W"); ax[1].set_ylabel("model rise under tab per watt, K/W"); ax[1].grid(color=grid_c, lw=0.6)
ax[1].set_title("All 64 vendor points", color=ink, fontsize=10); ax[1].legend(fontsize=7, frameon=False, loc="upper left")
fig.tight_layout(); fig.savefig(sys.argv[3], dpi=130)

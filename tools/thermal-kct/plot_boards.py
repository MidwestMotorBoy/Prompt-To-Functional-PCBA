"""plot_boards.py <out.png> label=<compare.json> [label=<compare.json> ...]
Per-part rise (parts with declared heat) and peak / mean rise from compare_board.py results, one panel per board:
ours h10, ours fitted (h 13.7, k_FR4 0.70), kct (window auto) for each compare file given (e.g. as declared, and with
the heat moved to the power pins by split_heat_pads.py)."""
import sys, json
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import numpy as np
out = sys.argv[1]; boards = {}
for a in sys.argv[2:]:
    lab, f = a.split("=", 1); boards.setdefault(lab.split(":")[0], []).append((lab.split(":")[-1], json.load(open(f))))
fig, axs = plt.subplots(len(boards), 1, figsize=(12, 4.2 * len(boards)), squeeze=False)
for ax, (b, runs) in zip(axs[:, 0], boards.items()):
    base = runs[0][1]; refs = list(base["ours"]["h10"]["parts"]) + ["PEAK", "MEAN"]
    series = [("ours h10", [base["ours"]["h10"]["parts"].get(r) for r in refs[:-2]] + [base["ours"]["h10"]["max_rise_K"], base["ours"]["h10"]["mean_rise_K"]], "#999999"),
              ("ours fit", [base["ours"]["fit"]["parts"].get(r) for r in refs[:-2]] + [base["ours"]["fit"]["max_rise_K"], base["ours"]["fit"]["mean_rise_K"]], "#1f77b4")]
    cols = ["#d62728", "#9467bd", "#8c564b"]
    for i, (lab, R) in enumerate(runs):
        k = R["kct"]["auto"]
        series.append(("kct " + lab, [k["parts"].get(r, {}).get("rise_K") for r in refs[:-2]] + [k["peak_K"], k["mean_bottom_K"]], cols[i % 3]))
    x = np.arange(len(refs)); w = 0.8 / len(series)
    for i, (lab, v, c) in enumerate(series):
        ax.bar(x + (i - len(series) / 2 + 0.5) * w, [np.nan if y is None else y for y in v], w, label=lab, color=c)
    ax.set_xticks(x); ax.set_xticklabels(refs, rotation=45, fontsize=8); ax.set_ylabel("rise over ambient, K"); ax.set_title(b + " (MEAN: ours board mean, kct B.Cu-layer mean)"); ax.legend(fontsize=8)
fig.tight_layout(); fig.savefig(out, dpi=110)

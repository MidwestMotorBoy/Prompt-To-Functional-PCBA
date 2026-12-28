"""three_way.py [--cols=default:theta_kct,tabonly:theta_kct_tab,ourphys:theta_kct] [--plot=three_way.png] [--out=three_way.json] [--md]
Vendor (theta_JA - theta_JC) against our thermal.py at h = 10 (calibration fit 'h10'), our thermal.py with the
calibrated correction ('c_a': h = 13.7, k_FR4 = 0.70) and kct 0.1.0 (run_vendor.py results; --cols = tag:field pairs: default = kct defaults, heat on U1's pads as the calibration
did (tab + SOT-223 pin-2 lead), max on those pads; tabonly = heat and reading on the tab pad only; ourphys = kct
with our model's physics settings: h 10 both faces, no radiation, k_FR4 in-plane 0.3).
Errors are model/vendor - 1 as in tools/thermal-cal/fit.py; RMS / mean / signed worst over the 'fit' and 'check' sets;
per curve; curve shape = theta at the smallest copper / theta at 645 mm2 (1 in2) on TI's six-point top-copper curves."""
import sys, os, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); CALD = os.path.join(HERE, "..", "thermal-cal")
WORK = os.environ.get("KCT_WORK", "/home/user/work/kct/vendor"); CAL = "/home/user/work/thermal-cal/run"

def stats(e):
    e = np.array([x for x in e if x is not None and math.isfinite(x)])
    if not len(e): return None
    return dict(rms_pct=round(100 * float(np.sqrt(np.mean(e ** 2))), 1), mean_pct=round(100 * float(np.mean(e)), 1),
                max_pct=round(100 * float(e[np.argmax(np.abs(e))]), 1), n=int(len(e)))

def main():
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    cols = [c.split(":") for c in opt.get("cols", "default:theta_kct,tabonly:theta_kct_tab,ourphys:theta_kct").split(",")]
    tags = sorted({t for t, _ in cols})
    C = json.load(open(os.path.join(CAL, "cases.json"))); F = json.load(open(os.path.join(CALD, "fit_results.json")))["fits"]
    ours = {k: {p["name"]: p["model"] for pc in F[k]["per_curve"].values() for p in pc["points"]} for k in ("h10", "c_a")}
    K = {t: json.load(open(os.path.join(WORK, t, "results.json"))) for t in tags if os.path.exists(os.path.join(WORK, t, "results.json"))}
    rows = []
    for c in C:
        n = c["name"]; tgt = c["theta_ja"] - c["theta_jc"]; p = c["point"]
        r = dict(name=n, curve=c["curve"], use=c["use"], layers=c["layers"], package=c["package"],
                 top_mm2=p.get("top_mm2"), bottom_mm2=p.get("bottom_mm2"), inner_mm2=p.get("inner_mm2"), target=round(tgt, 2),
                 h10=ours["h10"].get(n), fit=ours["c_a"].get(n))
        for t, fld in cols:
            if t not in K: continue
            v = K[t].get(n, {}); r["kct_" + t] = round(v[fld], 2) if fld in v else None
            if t == "default" and "wall_s" in v: r["kct_wall_s"] = v["wall_s"]; r["kct_P_W"] = round(v["P_W"], 4)
        rows.append(r)
    models = ["h10", "fit"] + ["kct_" + t for t, _ in cols if t in K]
    err = lambda r, m: (r[m] / r["target"] - 1) if r.get(m) else None
    summary = {}
    for m in models:
        s = {}
        for use in ("fit", "check"):
            s[use] = stats([err(r, m) for r in rows if r["use"] == use])
        s["all"] = stats([err(r, m) for r in rows])
        s["multilayer_4L"] = stats([err(r, m) for r in rows if r["layers"] == 4])
        # layer coupling: the part's top copper is smaller than the copper on another layer (heat must cross the board)
        s["far_copper_larger"] = stats([err(r, m) for r in rows if max(r["bottom_mm2"] or 0, r["inner_mm2"] or 0) > (r["top_mm2"] or 0)])
        s["all_but_top_only_small"] = stats([err(r, m) for r in rows if not ((r["top_mm2"] or 0) <= 43 and not (r["bottom_mm2"] or r["inner_mm2"]))])
        s["top_only_small_le_43mm2"] = stats([err(r, m) for r in rows if (r["top_mm2"] or 0) <= 43 and not (r["bottom_mm2"] or r["inner_mm2"])])
        s["per_curve"] = {cv: stats([err(r, m) for r in rows if r["curve"] == cv]) for cv in sorted({r["curve"] for r in rows})}
        summary[m] = s
    # curve shape on TI's six-point top-copper curves (rows 1 and 6)
    shape = {}
    for cv in ("ti_lm1117_sot223", "ti_lm1117_to252"):
        a = next(r for r in rows if r["name"] == cv + "_1"); b = next(r for r in rows if r["name"] == cv + "_6")
        shape[cv] = {m: round(a[m] / b[m], 2) for m in ["target"] + models if a.get(m) and b.get(m)}
    out = dict(rows=rows, summary=summary, curve_shape_small_over_1in2=shape, tags=tags)
    json.dump(out, open(opt.get("out", os.path.join(HERE, "results", "three_way.json")), "w"), indent=1)
    # print table
    hdr = f"{'point':34} {'use':5} {'L':1} {'top':>6} {'bot':>6} {'vendor':>7} {'h10':>7} {'fit':>7} " + " ".join(f"{m:>11}" for m in models[2:])
    print(hdr)
    for r in rows:
        print(f"{r['name'][:34]:34} {r['use']:5} {r['layers']:1} {r['top_mm2'] or 0:6.0f} {(r['bottom_mm2'] or 0) + (r['inner_mm2'] or 0):6.0f} {r['target']:7.1f} "
              f"{r['h10'] or float('nan'):7.1f} {r['fit'] or float('nan'):7.1f} " + " ".join(f"{(r.get(m) or float('nan')):11.1f}" for m in models[2:]))
    for m in models: print(m, json.dumps({k: v for k, v in summary[m].items() if k != "per_curve"}))
    for m in models: print(m, "per curve mean%:", {k: (v or {}).get("mean_pct") for k, v in summary[m]["per_curve"].items()})
    print("shape", json.dumps(shape))
    if opt.get("plot"):
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(12, 5))
        colmap = {"h10": "#999999", "fit": "#1f77b4", "kct_default": "#d62728", "kct_tabonly": "#9467bd", "kct_ourphys": "#ff7f0e"}
        for cv, mk in (("ti_lm1117_sot223", "o"), ("ti_lm1117_to252", "s")):
            pts = sorted([r for r in rows if r["curve"] == cv and r["use"] == "fit"], key=lambda r: r["top_mm2"])
            x = [r["top_mm2"] for r in pts]
            ax[0].plot(x, [r["target"] for r in pts], "k" + mk + "-", label=f"vendor {cv.split("_")[-1]}")
            for m in models:
                ax[0].plot(x, [r[m] for r in pts], mk + "--", color=colmap.get(m, None), label=f"{m} {cv.split("_")[-1]}", alpha=0.8)
        ax[0].set_xscale("log"); ax[0].set_xlabel("top copper, mm2"); ax[0].set_ylabel("board theta under tab, K/W"); ax[0].legend(fontsize=7); ax[0].set_title("TI LM1117 curves (fit rows)")
        for m in models:
            for use, mk in (("fit", "o"), ("check", "x")):
                rr = [r for r in rows if r["use"] == use and r.get(m)]
                ax[1].scatter([r["target"] for r in rr], [r[m] for r in rr], marker=mk, color=colmap.get(m, None), label=f"{m} {use}", s=18)
        lim = [5, 400]; ax[1].plot(lim, lim, "k-", lw=0.8); ax[1].plot(lim, [l * 1.3 for l in lim], "k:", lw=0.6); ax[1].plot(lim, [l / 1.3 for l in lim], "k:", lw=0.6)
        ax[1].set_xscale("log"); ax[1].set_yscale("log"); ax[1].set_xlabel("vendor theta_JA - theta_JC, K/W"); ax[1].set_ylabel("model, K/W"); ax[1].legend(fontsize=7); ax[1].set_title("parity (dotted: +-30 %)")
        fig.tight_layout(); fig.savefig(opt["plot"], dpi=110)

if __name__ == "__main__":
    main()

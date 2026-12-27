"""fit.py [--plot=cal.png] [--calibration=calibration.json]   (legacy one-sheet model, thermal.py --model=sheet; the multilayer default is fitted by fit_ml.py)
Reads <work>/cases.json and results.json (run_cal.py) and fits corrections that make tools/copper/thermal.py's rise
under the tab per watt match the vendor theta-JA minus the package's own junction-to-tab resistance:
  a   one effective film coefficient h (both faces), materials as in thermal.py
  b0  h per board = natural convection from the board size + linearised radiation, no free parameter:
      h = 0.955 (dT/L)^0.25 + eps sigma (Ts^2 + Ta^2)(Ts + Ta), L = area / perimeter, dT = 30 K, eps = 0.9,
      Ta = 298 K, Ts = Ta + 15 K (simplified air correlations, hot face up 1.32 and down 0.59, averaged)
  b1  as b0 with the convection term scaled by a fitted c
  c   a or b1 plus a fitted in-plane FR-4 conductivity (the spreading factor; thermal.py uses 0.3 W/mK)
Fit in log space (least squares of log(model/vendor)), reported as model/vendor - 1 (max_pct is the signed worst), on the points marked "fit"; "check" points are only predicted.
Writes <work>/fit.json; with --plot a two-panel PNG."""
import sys, os, json, math
import numpy as np
from scipy import optimize
WORK = os.environ.get("THERMAL_CAL_WORK", "/home/user/work/thermal-cal/run")
SIG = 5.670e-8; EPS = 0.9; TA = 298.15; TS = TA + 15.0; DT_REF = 30.0
H_RAD = EPS * SIG * (TS ** 2 + TA ** 2) * (TS + TA)

def h_conv(board, c=1.0):
    W, H = board; L = (W * H) / (2 * (W + H)) * 1e-3
    return c * 0.955 * (DT_REF / L) ** 0.25

def load():
    C = json.load(open(os.path.join(WORK, "cases.json"))); R = json.load(open(os.path.join(WORK, "results.json")))
    grid = {}
    for k, v in R.items():
        n, h, kf, kc, st = k.split("|")
        if kc != "385" or st != "0.5": continue
        grid.setdefault(n, {}).setdefault(float(kf), {})[float(h)] = v["rise_per_W"]
    return C, grid

def model(grid, n, h, kf):
    """rise per watt by log-log interpolation in h and linear-in-log interpolation in kfr4"""
    G = grid[n]; ks = sorted(G)
    def at(k):
        hs = sorted(G[k]); return math.exp(np.interp(math.log(h), np.log(hs), np.log([G[k][x] for x in hs])))
    if kf <= ks[0]: return at(ks[0])
    if kf >= ks[-1]: return at(ks[-1])
    i = np.searchsorted(ks, kf); k0, k1 = ks[i - 1], ks[i]; t = (math.log(kf) - math.log(k0)) / (math.log(k1) - math.log(k0))
    return math.exp((1 - t) * math.log(at(k0)) + t * math.log(at(k1)))

def stats(e):
    """e: log(model / vendor). Reported as plain relative errors model/vendor - 1, in %."""
    e = np.expm1(np.array(e)); return dict(rms_pct=round(100 * float(np.sqrt(np.mean(e ** 2))), 1), max_pct=round(100 * float(e[np.argmax(np.abs(e))]), 1),
                                 mean_pct=round(100 * float(np.mean(e)), 1), n=int(len(e)))

def main():
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    C, grid = load(); C = [c for c in C if c["name"] in grid]
    for c in C: c["target"] = c["theta_ja"] - c["theta_jc"]
    F = [c for c in C if c["use"] == "fit"]
    hfun = {"a": lambda c, p: p[0], "b0": lambda c, p: h_conv(c["board"]) + H_RAD, "b1": lambda c, p: h_conv(c["board"], p[0]) + H_RAD}
    def err(cs, hf, p, kf): return [math.log(model(grid, c["name"], hf(c, p), kf) / c["target"]) for c in cs]
    fits = {}
    def do(name, hf, p0, free_k):
        if not p0 and not free_k:
            p, kf = [], 0.3
        else:
            f = lambda x: np.array(err(F, hf, x[:len(p0)], x[-1] if free_k else 0.3))
            lo = [0.05] * len(p0) + ([0.3] if free_k else []); hi = [60.0] * len(p0) + ([1.2] if free_k else [])
            r = optimize.least_squares(f, list(p0) + ([0.5] if free_k else []), bounds=(lo, hi)); x = list(r.x)
            p, kf = x[:len(p0)], (x[-1] if free_k else 0.3)
        per = {}
        for c in C:
            m = model(grid, c["name"], hf(c, p), kf)
            per.setdefault(c["curve"], []).append(dict(name=c["name"], use=c["use"], area=c["point"].get("top_mm2"), target=c["target"],
                                                       model=round(m, 1), err_pct=round(100 * (m / c["target"] - 1), 1), h=round(hf(c, p), 2)))
        fe = [math.log(x["model"] / x["target"]) for v in per.values() for x in v if x["use"] == "fit"]
        ce = [math.log(x["model"] / x["target"]) for v in per.values() for x in v if x["use"] == "check"]
        fits[name] = dict(params=dict(zip(["h" if name == "a" or name == "c_a" else "c_conv"], [round(v, 3) for v in p])) | ({"k_fr4_inplane": round(kf, 3)} if free_k else {}),
                          fit_set=stats(fe), check_set=stats(ce),
                          per_curve={k: dict(fit=stats([math.log(x["model"] / x["target"]) for x in v if x["use"] == "fit"]) if any(x["use"] == "fit" for x in v) else None,
                                             check=stats([math.log(x["model"] / x["target"]) for x in v if x["use"] == "check"]) if any(x["use"] == "check" for x in v) else None,
                                             points=v) for k, v in per.items()})
    do("h10", lambda c, p: 10.0, [], False)
    do("a", hfun["a"], [10.0], False)
    do("b0", hfun["b0"], [], False)
    do("b1", hfun["b1"], [1.0], False)
    do("c_a", hfun["a"], [10.0], True)
    do("c_b1", hfun["b1"], [1.0], True)
    # shape test on the two six-point TI curves: slope of log(model/vendor) against log(area), and the ratio of
    # theta at the smallest to the largest area, model vs vendor, for each fit
    shape = {}
    for fn, fv in fits.items():
        for cid in ("ti_lm1117_sot223", "ti_lm1117_to252"):
            pts = [x for x in fv["per_curve"][cid]["points"] if x["use"] == "fit"]
            la = np.log([x["area"] for x in pts]); lr = np.log([x["model"] / x["target"] for x in pts])
            shape.setdefault(fn, {})[cid] = dict(slope_log_ratio_per_log_area=round(float(np.polyfit(la, lr, 1)[0]), 3),
                                                 vendor_small_over_large=round(pts[0]["target"] / pts[-1]["target"], 2),
                                                 model_small_over_large=round(pts[0]["model"] / pts[-1]["model"], 2))
    out = dict(h_rad_W_m2K=round(H_RAD, 2), dT_ref_K=DT_REF, fits=fits, shape=shape)
    json.dump(out, open(os.path.join(WORK, "fit.json"), "w"), indent=1)
    for fn, fv in fits.items():
        print(f'{fn:5s} {fv["params"]}  fit {fv["fit_set"]}  check {fv["check_set"]}')
        for k, v in fv["per_curve"].items(): print(f'      {k:22s} fit {v["fit"]}')
    print(json.dumps(shape, indent=0))
    if opt.get("plot"): plot(fits, opt["plot"])
    if opt.get("calibration"): write_cal(out, opt["calibration"])

def write_cal(out, fn):
    import subprocess
    rev = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(__file__)), "log", "-1", "--format=%h", "--", "../copper/thermal.py"],
                         capture_output=True, text=True).stdout.strip()
    F = out["fits"]; g = lambda k: {kk: float(v) for kk, v in F[k]["params"].items()}
    cal = dict(date="2026-12-26", model="tools/copper/thermal.py", model_version=rev, grid_step_mm=0.5,
               scope="bare FR-4 board, still air, heat entering through the part's tab / exposed pad; quantity = rise of the board under the pad per watt (add the part's own theta-JC for the junction)",
               recommended=dict(fit="c_a", params=g("c_a") | {"k_cu": 385.0}, residual_fit_set=F["c_a"]["fit_set"], residual_check_set=F["c_a"]["check_set"],
                                needs="thermal.py K_FR4 = k_fr4_inplane (today a constant 0.3) and --h=h; until then use h_only",
                                error_bar_pct=dict(one_sigma=round(F["c_a"]["fit_set"]["rms_pct"]), worst_seen=F["c_a"]["fit_set"]["max_pct"])),
               h_only=dict(fit="a", params=g("a"), residual_fit_set=F["a"]["fit_set"], residual_check_set=F["a"]["check_set"],
                           note="no code change: run thermal.py --h=<h>. Over-predicts by +25 to +100 % when the copper is the pad or little more (< ~50 mm2); within about -25..+25 % from ~200 mm2 of copper up"),
               board_size_aware=dict(fit="c_b1", params=g("c_b1"), h_formula=f"h = c_conv * 0.955 * ({DT_REF:g} K / L)^0.25 + {out['h_rad_W_m2K']} (L = board area / perimeter, m)",
                                     residual_fit_set=F["c_b1"]["fit_set"], residual_check_set=F["c_b1"]["check_set"]),
               uncalibrated_default=dict(h=10.0, k_fr4=0.3, residual_fit_set=F["h10"]["fit_set"], residual_check_set=F["h10"]["check_set"]),
               not_covered="multi-layer boards whose far-layer copper is much larger than the copper on the part's side: the model has no layer-to-layer temperature drop and under-predicts by 15-50 % there (check set); enclosures, forced air, board orientation",
               sources="tools/thermal-cal/vendor_curves.json", how="tools/thermal-cal/README.md")
    if os.path.exists(fn):          # since 2026-12-26 calibration.json leads with the multilayer model: update only its legacy part
        cur = json.load(open(fn))
        if str(cur.get("model_version", "")).startswith("multilayer"):
            cur["legacy_sheet"] = {k: cal[k] for k in ("model_version", "recommended", "h_only", "board_size_aware", "uncalibrated_default")}
            cal = cur
    json.dump(cal, open(fn, "w"), indent=1)

def plot(fits, fn):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    ink, ink2, grid_c = "#191919", "#666666", "#e5e5e5"; S = ["#257de0", "#f47230", "#00b894", "#6a4ce2"]
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": ink2, "axes.labelcolor": ink, "xtick.color": ink2, "ytick.color": ink2})
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.6))
    best = "c_b1"
    for i, (cid, lab) in enumerate((("ti_lm1117_sot223", "TI SOT-223, 1 oz"), ("ti_lm1117_to252", "TI TO-252, 2 oz"))):
        for fk, ls, sfx in (("h10", ":", "model, h = 10"), ("b1", "--", "model, fit b1"), (best, "-", "model, fit c (b1 + k_FR4)")):
            pts = [x for x in fits[fk]["per_curve"][cid]["points"] if x["use"] == "fit"]
            ax[0].plot([x["area"] for x in pts], [x["model"] for x in pts], ls, color=S[i], lw=2 if ls == "-" else 1.3, label=f"{lab}: {sfx}")
        ax[0].plot([x["area"] for x in pts], [x["target"] for x in pts], "o", ms=8, color=S[i], mec="white", mew=2, label=f"{lab}: vendor (theta-JA - theta-JC)")
    ax[0].set_xscale("log"); ax[0].set_xlabel("top copper area, mm2 (127 x 114 mm board)"); ax[0].set_ylabel("rise under tab per watt, K/W")
    ax[0].set_title("Curve shape: TI LM1117 Table 9-2, top copper only", color=ink, fontsize=10); ax[0].grid(color=grid_c, lw=0.6); ax[0].legend(fontsize=6.5, frameon=False)
    vend = {"TI": 0, "Analog": 1, "ROHM": 2, "Nexperia": 3}
    lo, hi = 10, 330
    for fk, mk, fill in (("h10", "o", False), (best, "o", True)):
        for k, v in fits[fk]["per_curve"].items():
            vi = next(j for s, j in vend.items() if k.lower().startswith(s.lower()[:2]) or (s == "Analog" and k.startswith("lt")))
            xs = [x["target"] for x in v["points"] if x["use"] == "fit"]; ys = [x["model"] for x in v["points"] if x["use"] == "fit"]
            ax[1].plot(xs, ys, mk, ms=7, color=S[vi], mfc=S[vi] if fill else "white", mew=1.5, alpha=0.9, ls="none")
    for s, j in vend.items(): ax[1].plot([], [], "o", color=S[j], label=s + (" (ADI/LT)" if s == "Analog" else ""))
    ax[1].plot([], [], "o", mfc="white", color=ink2, label="h = 10 (today)"); ax[1].plot([], [], "o", color=ink2, label="fit c (b1 + k_FR4)")
    ax[1].plot([lo, hi], [lo, hi], color=ink2, lw=1); ax[1].fill_between([lo, hi], [lo * 0.75, hi * 0.75], [lo * 1.25, hi * 1.25], color=grid_c, alpha=0.6, lw=0, label="+-25 %")
    ax[1].set_xscale("log"); ax[1].set_yscale("log"); ax[1].set_xlim(lo, hi); ax[1].set_ylim(lo, hi)
    ax[1].set_xlabel("vendor theta-JA - theta-JC, K/W"); ax[1].set_ylabel("model rise per watt, K/W"); ax[1].grid(color=grid_c, lw=0.6)
    ax[1].set_title("All fit points: model vs vendor", color=ink, fontsize=10); ax[1].legend(fontsize=7, frameon=False, loc="upper left")
    fig.tight_layout(); fig.savefig(fn, dpi=130)

if __name__ == "__main__":
    main()

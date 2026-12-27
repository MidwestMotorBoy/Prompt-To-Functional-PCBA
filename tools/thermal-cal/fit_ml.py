"""fit_ml.py [--jobs=4] [--heat=u1|tab] [--nets=0] [--step=0.5] [--only=substr] [--params=c_conv,k_in] [--fit] [--out=fit_ml.json]
Calibration of tools/copper/thermal.py's multilayer model (default since 2026-12-26) on the vendor coupons that
run_cal.py --build made (<work>/boards, <work>/cases.json). Calls thermal.Board in-process (same code as the CLI),
one geometry per coupon, many parameter sets. Heat: P on U1 such that the vendor's board rise under the tab is 30 K
(P = 30 / (theta-JA - theta-JC)), because the model is non-linear (radiation); same convention as
tools/thermal-kct/run_vendor.py. --heat=tab puts the heat on the tab pad only (the largest U1 pad; SOT-223's pin-2
lead pad, which make_coupon.py leaves in U1 because it has the tab's number, gets none).
Free parameters (2): c_conv (scale of the 10 / 8 W/m2K top / bottom convection) and k_in (FR-4 in-plane W/mK);
fixed: eps 0.9, k_z 0.3, plating 0.025 mm, Ta 25 C. Fit = least squares of log(model / vendor) on the 30 "fit" points.
Writes <work>/fit_ml.json (every point, fit/check statistics, TI curve shape, ROHM 2s2p and Nexperia 4-layer)."""
import sys, os, json, math, time
from multiprocessing import Pool
import numpy as np
from scipy import optimize
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "copper"))
import thermal
WORK = os.environ.get("THERMAL_CAL_WORK", "/home/user/work/thermal-cal/run"); RISE = 30.0
_B = {}; NETS = "--nets=0" not in sys.argv          # net-aware in-plane copper, as thermal.py default

def board(name, heat, step):
    k = (name, heat, step)
    if k not in _B:
        D = json.load(open(os.path.join(WORK, "boards", name + ".json")))
        if heat == "tab":          # keep the copper of every U1 pad, heat only the largest
            u1 = [p for p in D["pads"] if p["ref"] == "U1" and p["shapes"].get("F.Cu")]
            ar = lambda p: sum(abs(0.5 * np.sum(np.array(r["ring"])[:, 0] * np.roll(np.array(r["ring"])[:, 1], 1) - np.array(r["ring"])[:, 1] * np.roll(np.array(r["ring"])[:, 0], 1))) for r in p["shapes"]["F.Cu"])
            big = max(u1, key=ar)
            for p in u1:
                if p is not big: p["ref"] = "U1L"
        xs = [q[0] for o in D["outline"] for q in o["ring"]]; ys = [q[1] for o in D["outline"] for q in o["ring"]]
        x0, y0 = min(xs) - 1.0, min(ys) - 1.0; W, H = max(xs) - min(xs), max(ys) - min(ys)
        loss = np.zeros((int(math.ceil((H + 2) / step)), int(math.ceil((W + 2) / step))))
        _B[k] = thermal.Board(os.path.join(WORK, "boards", name + ".kicad_pcb"), D, {"heat": {"U1": {"w": 1.0}}}, loss, x0, y0, step, nets=NETS)
    return _B[k]

def run(arg):
    name, target, heat, step, par = arg; B = board(name, heat, step); P = RISE / target
    L, m, _ = B.heat["U1"]; B.heat["U1"] = (L, m, P)
    T3, info = B.solve(**par); ins = B.inside > 0.5
    return name, dict(rise_per_W=float(T3[L][m > 0].max()) / P, mean_per_W=float(T3[:, ins].mean()) / P, P_W=P,
                      balance_pct=100 * (info["surface_loss_W"] / info["heat_in_W"] - 1), min_K=float(T3[:, ins].min()),
                      layer_max=[float(T3[i].max()) / P for i in range(B.nL)], it=info["iterations"])

def stats(e):
    if not len(e): return None
    e = np.expm1(np.array(e)); return dict(rms_pct=round(100 * float(np.sqrt(np.mean(e ** 2))), 1), mean_pct=round(100 * float(np.mean(e)), 1),
                                            max_pct=round(100 * float(e[np.argmax(np.abs(e))]), 1), n=int(len(e)))

def evaluate(pool, cases, heat, step, par):
    R = dict(pool.map(run, [(c["name"], c["target"], heat, step, par) for c in cases]))
    pts = []
    for c in cases:
        r = R[c["name"]]; pts.append(dict(name=c["name"], curve=c["curve"], use=c["use"], area=c["point"].get("top_mm2"), layers=c["layers"],
                                           target=round(c["target"], 2), model=round(r["rise_per_W"], 2), err_pct=round(100 * (r["rise_per_W"] / c["target"] - 1), 1),
                                           balance_pct=round(r["balance_pct"], 3), min_K=round(r["min_K"], 4), P_W=round(r["P_W"], 3), iterations=r["it"]))
    return pts

def summary(pts):
    le = lambda u: [math.log(x["model"] / x["target"]) for x in pts if x["use"] == u]
    out = dict(fit_set=stats(le("fit")), check_set=stats(le("check")))
    shape = {}
    if len(pts) < 60: return out | dict(points_only=True)
    for cid in ("ti_lm1117_sot223", "ti_lm1117_to252"):
        f = sorted([x for x in pts if x["curve"] == cid and x["use"] == "fit"], key=lambda x: x["area"])
        shape[cid] = dict(vendor=round(f[0]["target"] / f[-1]["target"], 2), model=round(f[0]["model"] / f[-1]["model"], 2))
    out["shape_8_over_645"] = shape
    pick = lambda s: next(x for x in pts if x["name"] == s)
    out["rohm_2s2p"] = {k: pick("rohm_to252_2s2p")[k] for k in ("target", "model", "err_pct")}
    out["nexperia_4L"] = {x["name"]: {k: x[k] for k in ("target", "model", "err_pct")} for x in pts if x["curve"].startswith("nexperia") and x["layers"] == 4}
    out["four_layer"] = stats([math.log(x["model"] / x["target"]) for x in pts if x["layers"] == 4])
    out["per_curve"] = {}
    for cid in sorted({x["curve"] for x in pts}):
        for u in ("fit", "check"):
            e = [math.log(x["model"] / x["target"]) for x in pts if x["curve"] == cid and x["use"] == u]
            if e: out["per_curve"][f"{cid}:{u}"] = stats(e)
    out["worst_energy_balance_pct"] = max(abs(x["balance_pct"]) for x in pts); out["min_rise_K"] = min(x["min_K"] for x in pts)
    return out

def main():
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    heat = opt.get("heat", "u1"); step = float(opt.get("step", 0.5)); fn = opt.get("out", os.path.join(WORK, f"fit_ml_{heat}{'_nets' if NETS else ''}.json"))
    cases = json.load(open(os.path.join(WORK, "cases.json")))
    for c in cases: c["target"] = c["theta_ja"] - c["theta_jc"]
    if opt.get("only"): cases = [c for c in cases if opt["only"] in c["name"]]
    F = [c for c in cases if c["use"] == "fit"]; res = json.load(open(fn)) if os.path.exists(fn) else {}
    with Pool(int(opt.get("jobs", 4))) as pool:
        if "fit" in opt:
            hist = []
            def f(x):
                t = time.time(); pts = evaluate(pool, F, heat, step, dict(c_conv=x[0], k_in=x[1]))
                e = np.array([math.log(p["model"] / p["target"]) for p in pts]); hist.append([*map(float, x), float(np.sqrt(np.mean(np.expm1(e) ** 2)))])
                print(f"c_conv {x[0]:.4f} k_in {x[1]:.4f}  rms {hist[-1][2]*100:.1f} %  ({time.time()-t:.0f} s)", flush=True); return e
            r = optimize.least_squares(f, [float(v) for v in opt.get("x0", "1.0,0.8").split(",")], bounds=([0.2, 0.2], [4.0, 3.0]), diff_step=0.02, xtol=1e-3, ftol=1e-4)
            res["fitted"] = dict(c_conv=round(float(r.x[0]), 3), k_in=round(float(r.x[1]), 3), history=hist)
        sets = {"defaults_c1_k0.8": dict(c_conv=1.0, k_in=0.8), "physics_as_sheet_h10_k0.3_eps0": dict(c_conv=1.0, h_top=10.0, h_bottom=10.0, k_in=0.3, eps=0.0)}
        if "fitted" in res: sets["fitted"] = dict(c_conv=res["fitted"]["c_conv"], k_in=res["fitted"]["k_in"])
        if opt.get("params"): c, k = map(float, opt["params"].split(",")); sets[f"c{c:g}_k{k:g}"] = dict(c_conv=c, k_in=k)
        res.setdefault("runs", {})
        for nm, par in sets.items():
            if "only" in opt or "fit" in opt or nm not in res["runs"] or opt.get("params"):
                pts = evaluate(pool, cases, heat, step, par); res["runs"][nm] = dict(params=par, step=step, heat=heat, summary=summary(pts), points=pts)
                s = res["runs"][nm]["summary"]; print(nm, json.dumps({k: s.get(k) for k in ("fit_set", "check_set", "shape_8_over_645", "rohm_2s2p", "four_layer", "worst_energy_balance_pct", "min_rise_K")}), flush=True)
    if "only" not in opt: json.dump(res, open(fn, "w"), indent=1)

if __name__ == "__main__":
    main()

"""run_vendor.py [--jobs=4] [--only=substr] [--dt=30] [--grid=0.5] [--tag=default] [--set=solver.k_fr4_inplane_w_mk=0.3,...] [--tabonly] [--reuse]
Three-way check on the vendor test boards of tools/thermal-cal: kct 0.1.0 (kct check, installed in /home/user/venv-kct)
on the same generated coupons (.kicad_pcb from /home/user/work/thermal-cal/run/boards, saved KiCad fills, no refill),
heat on U1 (the tab / exposed pad; U1L = leads carries none), still air, ambient 25 C, kct defaults (h 10 top / 8 bottom,
emissivity 0.9, k_FR4 in-plane 0.8 / through 0.3, window full since there is no driven net).
kct is non-linear (radiation), so the power is chosen per board to give the vendor's board rise --dt (default 30 K, the
same reference rise the calibration's radiation term used): P = dt / (theta_JA - theta_JC). Result = max temperature
on the U1 pads (from view.html maps, kct_view.py) minus ambient, per watt.
--tabonly: heat on the tab pad only (split_heat_pads.py U1=*small moves SOT-223's pin-2 lead pad, which make_coupon put in U1
because it has the tab's number, to U1_NH). --reuse: re-measure existing view.html files without rerunning kct.
theta_kct = max on all U1 pads, theta_kct_tab = max on the largest U1 pad (the tab). Writes <work>/<tag>/results.json; <work> = $KCT_WORK or /home/user/work/kct/vendor."""
import sys, os, json, shutil, subprocess, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import kct_view
CAL = "/home/user/work/thermal-cal/run"; KCT = "/home/user/venv-kct/bin/kct"
WORK = os.environ.get("KCT_WORK", "/home/user/work/kct/vendor")

def yaml_for(P, sets, grid):
    sec = {"ambient": {"t_ambient_c": 25}, "solver": {"grid_mm": grid, "window": "full"}}
    for s in sets:
        k, v = s.split("="); a, b = k.split("."); sec.setdefault(a, {})[b] = float(v)
    out = ["version: 1"]
    for a, kv in sec.items():
        out.append(f"{a}:"); out += [f"  {b}: {v}" for b, v in kv.items()]
    out += ["heat_sources:", f"  U1: {P:.6g}"]
    return "\n".join(out) + "\n"

def area(ring):
    x = [p[0] for p in ring]; y = [p[1] for p in ring]
    return abs(sum(x[i] * y[i - 1] - x[i - 1] * y[i] for i in range(len(ring)))) / 2

def run_one(c, tag, dt, grid, sets, tabonly=False, reuse=False):
    n = c["name"]; d = os.path.join(WORK, tag, n); os.makedirs(d, exist_ok=True)
    target = c["theta_ja"] - c["theta_jc"]; P = dt / target; wall = None
    if not (reuse and os.path.exists(os.path.join(d, "out", "view.html"))):
        shutil.copy(os.path.join(CAL, "boards", n + ".kicad_pcb"), os.path.join(d, "b.kicad_pcb"))
        if tabonly:      # heat on the tab pad only: every other U1 pad (SOT-223's pin-2 lead) goes to U1_NH
            subprocess.run([sys.executable, os.path.join(HERE, "split_heat_pads.py"), os.path.join(d, "b.kicad_pcb"), os.path.join(d, "b.kicad_pcb"), "U1=*small"], check=True, capture_output=True)
        open(os.path.join(d, "copper-thermal.yaml"), "w").write(yaml_for(P, sets, grid))
        env = dict(os.environ, NUMBA_NUM_THREADS="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
        t0 = time.time()
        r = subprocess.run([KCT, "check", "b.kicad_pcb", "--refill-zones", "off", "--report", "out", "--view"], cwd=d,
                           capture_output=True, text=True, env=env)
        wall = time.time() - t0
        open(os.path.join(d, "kct.log"), "w").write(r.stdout + r.stderr)
    else:
        class r: returncode = 0; stdout = ""; stderr = ""
    if not os.path.exists(os.path.join(d, "out", "view.html")):
        return n, dict(error=f"exit {r.returncode}: {(r.stdout + r.stderr)[-500:]}")
    M = kct_view.load(os.path.join(d, "out", "view.html"))
    D = json.load(open(os.path.join(CAL, "boards", n + ".json")))
    pads = [s["ring"] for p in D["pads"] if p["ref"] == "U1" for s in p["shapes"].get("F.Cu", [])]
    rep = json.load(open(os.path.join(d, "out", "report.json")))
    tab = [max(pads, key=area)] if pads else []
    t_pad = kct_view.peak(M, "F.Cu", pads); t_tab = kct_view.peak(M, "F.Cu", tab); t_max = kct_view.peak(M)
    old = json.load(open(os.path.join(WORK, tag, "results.json"))).get(n, {}) if reuse and os.path.exists(os.path.join(WORK, tag, "results.json")) else {}
    return n, dict(P_W=P, rise_pad_K=t_pad - 25, rise_tab_K=t_tab - 25, rise_max_K=t_max - 25, theta_kct=(t_pad - 25) / P,
                   theta_kct_tab=(t_tab - 25) / P, exit=r.returncode, wall_s=round(wall, 1) if wall else old.get("wall_s"), runtime_s=rep.get("runtime_s"), iterations=rep.get("iterations"),
                   converged=rep.get("converged"), heat_flows=rep.get("heat_flows"), warnings=rep.get("warnings"),
                   checks=[ch for ch in rep.get("checks", []) if ch["status"] != "PASS"])

def main():
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    tag = opt.get("tag", "default"); dt = float(opt.get("dt", 30)); grid = float(opt.get("grid", 0.5))
    sets = [s for s in opt.get("set", "").split(",") if s]
    cases = json.load(open(os.path.join(CAL, "cases.json")))
    if opt.get("only"): cases = [c for c in cases if opt["only"] in c["name"]]
    rf = os.path.join(WORK, tag, "results.json"); os.makedirs(os.path.dirname(rf), exist_ok=True)
    R = json.load(open(rf)) if os.path.exists(rf) else {}
    reuse = "reuse" in opt; tabonly = "tabonly" in opt
    todo = [c for c in cases if reuse or c["name"] not in R or "error" in R[c["name"]]]
    print(len(todo), "runs", flush=True)
    with ThreadPoolExecutor(int(opt.get("jobs", 4))) as ex:
        for n, v in ex.map(lambda c: run_one(c, tag, dt, grid, sets, tabonly, reuse), todo):
            R[n] = v; print(n, v.get("theta_kct", v.get("error")), v.get("wall_s"), flush=True)
            json.dump(R, open(rf, "w"), indent=1)
    json.dump(dict(dt=dt, grid=grid, sets=sets, tabonly=tabonly), open(os.path.join(WORK, tag, "settings.json"), "w"))

if __name__ == "__main__":
    main()

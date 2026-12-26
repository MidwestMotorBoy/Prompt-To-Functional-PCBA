"""run_cal.py [--build] [--jobs=4] [--h=4,6,...] [--kfr4=0.3,...] [--kcu=385] [--only=substr] [--step=0.5]
Re-creates every vendor test board of vendor_curves.json as a .kicad_pcb (make_coupon.py, KiCad 10 in Docker), dumps
it with the kit's cu_dump.py, then runs the kit's tools/copper/thermal.py on it (unchanged, as a subprocess) with 10 W
declared on U1 (the tab pad) and a zero copper-loss map, for each film coefficient h. With kfr4/kcu other than 0.3/385 it goes through thermal_param.py, which sets
thermal.py's two material constants and calls its main() (the spreading-factor fit); the defaults use thermal.py's
own command line. It calibrates the legacy one-sheet model (--model=sheet, the model up to 2026-12-26); the multilayer
model is calibrated in-process by fit_ml.py on the same coupons. Results (rise under the tab per watt) go to <work>/results.json, cached per (case, h, kfr4, kcu, step).
Work dir: $THERMAL_CAL_WORK (default /home/user/work/thermal-cal/run). Needs numpy, scipy, pillow (thermal.py's own)."""
import sys, os, json, math, subprocess, shutil
from concurrent.futures import ThreadPoolExecutor
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
COPPER = os.path.join(REPO, "tools", "copper"); WORK = os.environ.get("THERMAL_CAL_WORK", "/home/user/work/thermal-cal/run")
P_W = 10.0          # declared heat; the model is linear, so the result is per watt after dividing
OZ = 0.035          # mm per oz

def specs():
    C = json.load(open(os.path.join(HERE, "vendor_curves.json")))["curves"]; out = []
    for c in C:
        bd = c["board"]; t_cu = bd["cu_oz"] * OZ
        for i, p in enumerate(c["points"]):
            name = f'{c["id"]}_{p.get("row", p.get("label", i))}' + (f'_{p["pkg"]}_{p["layers"]}L' if "pkg" in p else "")
            if bd["w_mm"]: W, H = bd["w_mm"], bd["h_mm"]
            else: W = H = round(math.sqrt(p["board_mm2"]), 3)
            fp = c["footprint"] if "fp" not in p else ["Package_TO_SOT_SMD", p["fp"]]
            nl = p.get("layers", 4 if "inner_mm2" in p else 2)
            if nl == 4:
                t_in = 0.035 if c["id"] == "rohm_to252" else t_cu
                layers = [{"name": "F.Cu", "t_mm": t_cu}, {"name": "In1.Cu", "t_mm": t_in}, {"name": "In2.Cu", "t_mm": t_in}, {"name": "B.Cu", "t_mm": t_cu}]
            else: layers = [{"name": "F.Cu", "t_mm": t_cu}, {"name": "B.Cu", "t_mm": t_cu}]
            cu = []; sq = lambda L, a: cu.append({"layer": L, "w": math.sqrt(a), "h": math.sqrt(a)})
            if p.get("top_mm2", 0) > 0: sq("F.Cu", p["top_mm2"])
            if "pkg" in p and nl >= 2:
                for L in [l["name"] for l in layers[1:]]: sq(L, p["top_mm2"])
            else:
                if p.get("bottom_mm2", 0) > 0: sq("B.Cu", p["bottom_mm2"])
                if p.get("inner_mm2", 0) > 0: sq("In1.Cu", p["inner_mm2"]); sq("In2.Cu", p["inner_mm2"])
            s = dict(name=name, board=[W, H], thick_mm=bd["thick_mm"], layers=layers, footprint=fp, copper=cu)
            if len(cu) > 1 or (cu and cu[0]["layer"] != "F.Cu"):    # vendor boards with copper on more than one layer had vias
                s["vias"] = {"pitch": 1.2, "n": [3, 3], "drill": 0.3, "size": 0.6} if "pkg" not in p else {"pitch": 1.2, "n": [5, 5], "drill": 0.3, "size": 0.6}
            jc = c["theta_jc"].get("value", p.get("rth_jmb")); jcu = c["theta_jc"].get("unc", p.get("rth_jmb_unc"))
            out.append(dict(spec=s, curve=c["id"], vendor=c["vendor"], package=p.get("pkg", c["package"]), point=p, theta_ja=p["theta_ja"],
                            theta_jc=jc, theta_jc_unc=jcu, read_unc=c["reading"]["unc_KW"], use=p["use"], layers=nl))
    return out

def build(cases):
    os.makedirs(WORK, exist_ok=True); json.dump([c["spec"] for c in cases], open(os.path.join(WORK, "specs.json"), "w"), indent=1)
    names = " ".join(c["spec"]["name"] for c in cases)
    cmd = (f'python3 /k/make_coupon.py specs.json boards && for n in {names}; do python3 /c/cu_dump.py boards/$n.kicad_pcb boards/$n.json; done')
    r = subprocess.run(["docker", "run", "--rm", "-u", "0", "-v", f"{WORK}:/w", "-v", f"{HERE}:/k:ro", "-v", f"{COPPER}:/c:ro", "-w", "/w",
                        "kicad/kicad:10.0", "sh", "-c", cmd], capture_output=True, text=True)
    print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if "swig" not in l)[-3000:])

def key_of(n, h, kf, kc, step): return f"{n}|{h:g}|{kf:g}|{kc:g}|{step:g}"

def run_one(c, h, kf, kc, step):
    n = c["spec"]["name"]; B = os.path.join(WORK, "boards"); key = key_of(n, h, kf, kc, step)
    d = os.path.join(WORK, "th", f"{n}_h{h:g}_f{kf:g}_c{kc:g}_g{step:g}"); os.makedirs(d, exist_ok=True)
    shutil.copy(os.path.join(B, n + ".json"), os.path.join(d, "dump.json"))
    json.dump({"heat": {"U1": {"w": P_W, "why": f"vendor coupon {c['curve']}: declared test power"}}}, open(os.path.join(d, "cons.json"), "w"))
    W, H = c["spec"]["board"]; x0 = y0 = -1.0
    np.savez(os.path.join(d, "loss.npz"), loss=np.zeros((int(math.ceil((H + 2) / step)), int(math.ceil((W + 2) / step)))), x0=x0, y0=y0, step=step)
    tool = [os.path.join(COPPER, "thermal.py")] if (kf, kc) == (0.3, 385.0) else [os.path.join(HERE, "thermal_param.py"), f"--kfr4={kf}", f"--kcu={kc}"]
    r = subprocess.run([sys.executable] + tool + [os.path.join(B, n + ".kicad_pcb"), os.path.join(d, "dump.json"),
                        os.path.join(d, "cons.json"), os.path.join(d, "loss.npz"), f"--h={h}", "--model=sheet"], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(n + r.stderr[-2000:])
    res = json.loads(r.stdout.strip().splitlines()[-1])
    return key, dict(rise_per_W=res["parts"]["U1"] / P_W, max_per_W=res["max_rise_K"] / P_W, mean_per_W=res["mean_rise_K"] / P_W)

def main():
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    cases = specs()
    if opt.get("only"): cases = [c for c in cases if opt["only"] in c["spec"]["name"]]
    if "build" in opt: build(cases)
    hs = [float(x) for x in opt.get("h", "10").split(",")]; kfs = [float(x) for x in opt.get("kfr4", "0.3").split(",")]
    kcs = [float(x) for x in opt.get("kcu", "385").split(",")]
    steps = [float(x) for x in opt.get("step", "0.5").split(",")]
    rf = os.path.join(WORK, "results.json"); R = json.load(open(rf)) if os.path.exists(rf) else {}
    todo = [(c, h, kf, kc, g) for c in cases for h in hs for kf in kfs for kc in kcs for g in steps if key_of(c["spec"]["name"], h, kf, kc, g) not in R]
    print(len(cases), "cases,", len(todo), "runs to do")
    with ThreadPoolExecutor(int(opt.get("jobs", 4))) as ex:
        for i, (k, v) in enumerate(ex.map(lambda a: run_one(*a), todo)):
            R[k] = v
            if i % 50 == 49: json.dump(R, open(rf, "w"), indent=0); print(i + 1, "done")
    json.dump(R, open(rf, "w"), indent=0)
    json.dump([{k: v for k, v in c.items() if k != "spec"} | {"name": c["spec"]["name"], "board": c["spec"]["board"]} for c in cases],
              open(os.path.join(WORK, "cases.json"), "w"), indent=1)

if __name__ == "__main__":
    main()

"""compare_board.py <work dir> <stem> <constraints.json> [--prep] [--full] [--stage1] [--fit=13.7,0.70] [--grid=0.5] [--tag=]
Our chain and kicad-copper-thermal (kct 0.1.0) on the same routed board, same currents and part heat.
<work dir>/<stem>.kicad_pcb (+ .kicad_pro/.kicad_dru). Steps:
  --prep    refill zones and save (kicad-cli in Docker kicad/kicad:10.0) and dump with tools/copper/cu_dump.py
  ours      dc_score.py --lossmap (budgets off) -> thermal.py --model=sheet at h=10 (legacy), thermal.py default (multilayer, <stem>_th_ml.json) and, with --fit=h,kfr4, thermal_param.py
            (tools/thermal-cal) at the calibrated h / k_FR4
  kct       to_kct_yaml.py (same terminals as dc_score) -> kct check, stage 2, window auto (and --full: window full;
            --stage1: stage 1 for the IPC-2152 segment flags; --pairs: stage 1 once per sink terminal, dc_score's loss definition), saved fills (--refill-zones off; the board was
            refilled by --prep)
  compare   peak rise, mean rise, rise per part with declared heat (max on its pads, on the part's layer; plus kct's
            value on every layer under the part), copper loss per net, IPC-2152 flagged segments vs our width rule.
Writes <work dir>/<stem>_compare.json and prints the tables. Python: one with numpy, scipy, pillow and shapely
(/home/user/venv-mech/bin/python); kct is called as /home/user/venv-kct/bin/kct."""
import sys, os, json, subprocess, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
CU = os.path.join(REPO, "tools", "copper"); CAL = os.path.join(REPO, "tools", "thermal-cal")
sys.path.insert(0, HERE); sys.path.insert(0, CU)
import kct_view
KCT = os.environ.get("KCT", "/home/user/venv-kct/bin/kct"); PY = sys.executable

def sh(cmd, cwd, **kw):
    t0 = time.time(); r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, **kw)
    return r, time.time() - t0

def kct_run(W, S, cfg, out, stage=None):
    cmd = [KCT, "check", S + ".kicad_pcb", "--config", cfg, "--refill-zones", "off", "--report", out, "--view"] + (["--stage", str(stage)] if stage else [])
    r, dt = sh(cmd, W); open(os.path.join(W, out + ".log"), "w").write(r.stdout + r.stderr)
    rep = json.load(open(os.path.join(W, out, "report.json"))) if os.path.exists(os.path.join(W, out, "report.json")) else None
    return dict(exit=r.returncode, wall_s=round(dt, 1), report=rep, view=os.path.join(W, out, "view.html"), tail=(r.stdout + r.stderr)[-1500:])

def part_rises(view, D, refs, ta):
    M = kct_view.load(view); out = {}
    for ref in refs:
        fp = next((f for f in D["fps"] if f["ref"] == ref), None)
        if fp is None: continue
        pads = [s["ring"] for p in D["pads"] if p["ref"] == ref for s in p["shapes"].get(fp["layer"], [])]
        per = {}
        for L in M["layers"]:
            allp = [s["ring"] for p in D["pads"] if p["ref"] == ref for s in next(iter(p["shapes"].values()), [])]
            v = kct_view.peak(M, L, allp)
            if np.isfinite(v): per[L] = round(v - ta, 1)
        out[ref] = dict(rise_K=round(kct_view.peak(M, fp["layer"], pads) - ta, 1), per_layer_under_pads=per)
    lay = {L: dict(max=round(float(np.nanmax(m["T"])) - ta, 1), mean=round(float(np.nanmean(m["T"])) - ta, 1)) for L, m in M["layers"].items()}
    return out, lay

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]; opt = dict((x[2:].split("=", 1) + ["1"])[:2] for x in sys.argv[1:] if x.startswith("--"))
    W, S, C = os.path.abspath(a[0]), a[1], os.path.abspath(a[2]); tag = opt.get("tag", ""); res = dict(board=S, timings={})
    pcb, dump = S + ".kicad_pcb", S + ".json"
    if "prep" in opt:
        r, dt = sh(["docker", "run", "--rm", "-u", "0", "-v", f"{W}:/w", "-v", f"{CU}:/t:ro", "-w", "/w", "kicad/kicad:10.0", "sh", "-c",
                    f"kicad-cli pcb drc --refill-zones --save-board --format json -o {S}_drc.json {pcb} >/dev/null 2>&1; python3 /t/cu_dump.py {pcb} {dump} 2>&1 | grep -v swig"], W)
        print(r.stdout.strip()); res["timings"]["prep_s"] = round(dt, 1)
    # ours
    r, dt = sh([PY, os.path.join(CU, "dc_score.py"), pcb, dump, C, S + "_dc.json", f"--lossmap={S}_loss.npz", "--budgets="], W)
    if r.returncode: sys.exit("dc_score failed: " + r.stderr[-2000:])
    res["timings"]["dc_score_s"] = round(dt, 1)
    r, dt = sh([PY, os.path.join(CU, "thermal.py"), pcb, dump, C, S + "_loss.npz", S + "_th.json", f"--png={S}_th.png", "--model=sheet"], W)
    if r.returncode: sys.exit("thermal.py failed: " + r.stderr[-2000:])
    res["timings"]["thermal_s"] = round(dt, 1)
    ours = {"h10": json.load(open(os.path.join(W, S + "_th.json")))}
    if "fit" in opt:
        h, kf = opt["fit"].split(",")
        r, dt = sh([PY, os.path.join(CAL, "thermal_param.py"), f"--kfr4={kf}", "--kcu=385", pcb, dump, C, S + "_loss.npz", S + "_th_fit.json", f"--h={h}", f"--png={S}_th_fit.png", "--model=sheet"], W)
        r2, _ = sh([PY, os.path.join(CU, "thermal.py"), pcb, dump, C, S + "_loss.npz", S + "_th_ml.json", f"--png={S}_th_ml.png"], W)   # multilayer default
        if r.returncode: sys.exit("thermal_param failed: " + r.stderr[-2000:])
        ours["fit"] = json.load(open(os.path.join(W, S + "_th_fit.json")))
    dc = json.load(open(os.path.join(W, S + "_dc.json")))
    # kct
    cfg = f"{S}_kct{tag}.yaml"
    r, _ = sh([PY, os.path.join(HERE, "to_kct_yaml.py"), dump, C, cfg, f"--grid={opt.get('grid', 0.5)}"] + ([f"--set={opt['set']}"] if opt.get("set") else []), W)
    print(r.stdout.strip()); 
    if r.returncode: sys.exit("to_kct_yaml failed: " + r.stderr[-2000:])
    runs = {"auto": kct_run(W, S, cfg, f"kct{tag}_auto")}
    if "full" in opt:
        open(os.path.join(W, f"{S}_kct{tag}_full.yaml"), "w").write(open(os.path.join(W, cfg)).read().replace("window: auto", "window: full"))
        runs["full"] = kct_run(W, S, f"{S}_kct{tag}_full.yaml", f"kct{tag}_full")
    if "stage1" in opt: runs["stage1"] = kct_run(W, S, cfg, f"kct{tag}_s1", stage=1)
    pairs = {}
    if "pairs" in opt:       # dc_score's loss definition (each sink terminal alone, losses added), kct stage 1
        k = 0
        while True:
            pc = f"{S}_kct{tag}_pair{k}.yaml"
            sh([PY, os.path.join(HERE, "to_kct_yaml.py"), dump, C, pc, f"--pair={k}", "--no-heat"], W)
            if "nets:" not in open(os.path.join(W, pc)).read(): break
            v = kct_run(W, S, pc, f"kct{tag}_pair{k}", stage=1)
            for n in (v["report"] or {}).get("nets", []):
                e = pairs.setdefault(n["name"], dict(loss_W=0.0, runs=0, statuses=[])); e["loss_W"] += n["power_w"] or 0.0; e["runs"] += 1; e["statuses"].append(n["status"])
            k += 1
        res["kct_pairs_stage1"] = pairs
    D = json.load(open(os.path.join(W, dump))); Cn = json.load(open(C)); heat = list(Cn.get("heat", {}))
    K = {}
    for k, v in runs.items():
        rep = v["report"]
        if rep is None: K[k] = dict(error=v["tail"], exit=v["exit"]); continue
        e = dict(exit=v["exit"], wall_s=v["wall_s"], runtime_s=rep["runtime_s"], timings=rep["timings"], warnings=rep["warnings"],
                 checks=[c for c in rep["checks"] if c["status"] != "PASS"], heat_flows=rep.get("heat_flows"),
                 nets={n["name"]: dict(status=n["status"], dT_K=n["delta_t_k"], self_dT_K=n["self_delta_t_k"], loss_W=n["power_w"], R_mohm=n["resistance_mohm"],
                                       hotspot=n["hotspot"], messages=n["messages"], warnings=n["warnings"],
                                       segments=n["segments"], pad_currents=n["pad_currents"]) for n in rep["nets"]})
        if rep["stage"] == 2 and os.path.exists(v["view"]):
            e["parts"], e["layers"] = part_rises(v["view"], D, heat, rep["t_ambient_c"])
            e["peak_K"] = max(x["max"] for x in e["layers"].values())
            e["mean_bottom_K"] = e["layers"].get("B.Cu", {}).get("mean")
        K[k] = e
    res.update(ours=ours, kct=K, dc={n: dict(loss_W=r.get("loss_W"), worst_drop_mV=r.get("worst_drop_mV"), source=r.get("source"),
                                              terminals=r.get("terminals"), peak_A_per_mm=r.get("peak_A_per_mm")) for n, r in dc.items()})
    # IPC flags vs our width rule
    if "stage1" in K and "nets" in K["stage1"]:
        from roles import width_mm
        th = {s["layer"]: s["t_mm"] for s in D["stackup"]}; flags = []
        for n, v in K["stage1"]["nets"].items():
            for s in v["segments"]:
                flags.append(dict(net=n, **s))
        res["ipc_segments"] = flags
    json.dump(res, open(os.path.join(W, S + f"_compare{tag}.json"), "w"), indent=1, default=float)
    # print
    o = ours["h10"]; f = ours.get("fit", {})
    print(f"\nPEAK rise: ours h10 {o['max_rise_K']} K, fit {f.get('max_rise_K')} K; " + ", ".join(f"kct {k} {v.get('peak_K')} K" for k, v in K.items() if "peak_K" in v))
    print(f"MEAN rise: ours h10 {o['mean_rise_K']}, fit {f.get('mean_rise_K')}; " + ", ".join(f"kct {k} B.Cu mean {v.get('mean_bottom_K')}" for k, v in K.items() if "peak_K" in v))
    print("PART      ours h10   ours fit   " + "   ".join(f"kct {k}" for k in K if "parts" in K[k]))
    for ref in heat:
        print(f"{ref:8} {o['parts'].get(ref)!s:>9} {f.get('parts', {}).get(ref)!s:>9}   " + "   ".join(f"{K[k]['parts'].get(ref, {}).get('rise_K')!s:>7}" for k in K if "parts" in K[k])
              + "   per layer (kct auto): " + json.dumps(K["auto"].get("parts", {}).get(ref, {}).get("per_layer_under_pads")))
    print("NET                      dc_score W   kct W (all sinks at once, stage 2)   kct W (pairs, stage 1)   kct dT K")
    for n in sorted(set(dc) | set(K["auto"].get("nets", {}))):
        kn = K["auto"].get("nets", {}).get(n, {})
        print(f"{n[-24:]:24} {dc.get(n, {}).get('loss_W')!s:>10} {kn.get('loss_W') and round(kn['loss_W'], 5)!s:>20} {pairs.get(n, {}).get('loss_W') and round(pairs[n]['loss_W'], 5)!s:>20} {kn.get('dT_K') and round(kn['dT_K'], 1)!s:>10}")
    print("TOTAL", round(sum(v.get("loss_W", 0) for v in dc.values()), 4), round(sum(v.get("loss_W") or 0 for v in K["auto"].get("nets", {}).values()), 4),
          round(sum(v["loss_W"] for v in pairs.values()), 4) if pairs else None)
    for k, v in K.items(): print(k, "wall", v.get("wall_s"), "s, runtime", v.get("runtime_s") and round(v["runtime_s"], 1), "exit", v.get("exit"), v.get("error", "")[:300])

if __name__ == "__main__":
    main()

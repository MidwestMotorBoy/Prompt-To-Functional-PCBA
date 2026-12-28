"""to_kct_yaml.py <cu_dump.json> <constraints.json> <out copper-thermal.yaml> [--ambient=25] [--h-top=10] [--h-bottom=8]
    [--emissivity=0.9] [--grid=0.5] [--window=auto|full] [--margin=10] [--no-heat] [--no-nets] [--nets=a,b] [--set=sec.key=val,...]
    [--pair=k]   only the k-th sink terminal of each net (0-based, dc_score's order), its pads auto; nets with fewer
                 sinks are left out. Running k = 0, 1, ... and adding each net's loss gives dc_score's sum of R_k I_k^2.
Writes kicad-copper-thermal's copper-thermal.yaml from our circuit-code constraints, with the same current terminals as
tools/copper/dc_score.py (both use roles.Design, so kct and our chain see the same sources, sinks and currents):
  - every power net (declare(..., current_a=...)) and the return net(s) with at least two series terminals;
  - source = the series terminal with the largest current (dc_score's order: current, pad count, ref), all its pads
    'auto' (tied); sinks = every other series terminal at its own current (roles.part_current);
  - irms_a = sum of the sink currents. One sink terminal: its pads are 'auto' (tied, split by the copper). Several:
    each pad gets a fixed current, the terminal's current split by pad area (dc_score injects a terminal's current
    uniformly over its pads' cells, which is the same split). Pads that share a number (REF.PAD matches several pads
    in kct) are summed under one key;
  - heat_sources = constraints["heat"] (heat() in the circuit code), W per part.
Difference to keep in mind: dc_score solves each sink terminal alone against the source and adds the losses (an upper
bound, sum of R_k I_k^2); kct drives all sinks at once (shared copper carries the sum of the currents: (sum I)^2 R).
Prints a summary. Needs shapely (roles.py); run it with the python that runs dc_score.py."""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "copper"))
from roles import Design

def q(s): return json.dumps(str(s))     # JSON string = valid YAML double-quoted scalar

def build(dump, cons, opt):
    D = Design(dump, cons); C = D.C
    nets = {}; notes = []
    want = set(opt["nets"].split(",")) if opt.get("nets") else None
    for net in sorted(D.power) + sorted(D.ret):
        if want and net not in want and net.lstrip("/") not in want: continue
        T = [g for g in D.terminals(net) if g["kind"] == "series"]
        if len(T) < 2: notes.append(f"{net}: fewer than two series terminals, not driven"); continue
        T.sort(key=lambda g: (-g["current_a"], -len(g["pads"]), g["ref"])); src, sinks = T[0], T[1:]
        if "pair" in opt:          # dc_score's own definition: one sink terminal at a time, losses added over the runs
            k = int(opt["pair"])
            if k >= len(sinks): continue
            sinks = [sinks[k]]
        irms = sum(g["current_a"] for g in sinks)
        if irms <= 0: continue
        source = sorted({f'{src["ref"]}.{p["num"]}' for p in src["pads"]})
        if len(sinks) == 1:
            sink = sorted({f'{sinks[0]["ref"]}.{p["num"]}' for p in sinks[0]["pads"]})
        else:
            sink = {}
            for g in sinks:
                ar = [max(D.area(p), 1e-6) for p in g["pads"]]; tot = sum(ar)
                for p, a in zip(g["pads"], ar):
                    k = f'{g["ref"]}.{p["num"]}'; sink[k] = sink.get(k, 0.0) + g["current_a"] * a / tot
            s = sum(sink.values()); k0 = max(sink, key=sink.get); sink[k0] += irms - s     # exact balance after rounding
        nets[net] = dict(irms_a=irms, source=source, sink=sink, terminals={g["ref"]: g["current_a"] for g in T})
    heat = {r: float(h["w"]) for r, h in C.get("heat", {}).items() if r in D.fp} if not opt.get("no-heat") else {}
    return nets, heat, notes

def write(path, nets, heat, opt):
    L = ["# written by tools/thermal-kct/to_kct_yaml.py from our constraints.json (roles.py terminals); do not edit by hand",
         "version: 1", "ambient:", f"  t_ambient_c: {float(opt.get('ambient', 25)):g}", f"  h_top_w_m2k: {float(opt.get('h-top', 10)):g}",
         f"  h_bottom_w_m2k: {float(opt.get('h-bottom', 8)):g}", f"  emissivity: {float(opt.get('emissivity', 0.9)):g}",
         "limits:", "  delta_t_max_k: 60", "  t_max_c: 105", "solver:", "  stage: 2", f"  grid_mm: {float(opt.get('grid', 0.5)):g}",
         f"  window: {opt.get('window', 'auto')}", f"  window_margin_mm: {float(opt.get('margin', 10)):g}"]
    extra = {}
    for s in [s for s in opt.get("set", "").split(",") if s]:
        k, v = s.split("="); a, b = k.split("."); extra.setdefault(a, {})[b] = v
    for a, kv in extra.items():       # appended keys override the block above (kct: last key wins? no - so rewrite)
        for b, v in kv.items():
            for i, l in enumerate(L):
                if l.strip().startswith(b + ":"): L[i] = f"  {b}: {v}"; break
            else:
                j = L.index(a + ":") if a + ":" in L else None
                if j is None: L += [a + ":", f"  {b}: {v}"]
                else: L.insert(j + 1, f"  {b}: {v}")
    if nets and not opt.get("no-nets"):
        L.append("nets:")
        for n, v in nets.items():
            L.append(f"  {q(n)}:"); L.append(f"    irms_a: {v['irms_a']:.6g}")
            L.append("    source: [" + ", ".join(q(p) for p in v["source"]) + "]")
            if isinstance(v["sink"], list): L.append("    sink: [" + ", ".join(q(p) for p in v["sink"]) + "]")
            else: L.append("    sink: {" + ", ".join(f"{q(p)}: {a:.6g}" for p, a in v["sink"].items()) + "}")
    if heat:
        L.append("heat_sources:"); L += [f"  {q(r)}: {w:g}" for r, w in heat.items()]
    open(path, "w").write("\n".join(L) + "\n")

if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + ["1"])[:2] for x in sys.argv[1:] if x.startswith("--"))
    nets, heat, notes = build(a[0], a[1], opt); write(a[2], nets, heat, opt)
    for n, v in nets.items(): print(f"{n}: {v['irms_a']:g} A, source {v['source'][0].split('.')[0]}, terminals {v['terminals']}")
    for x in notes: print("note:", x)
    print("heat:", heat)

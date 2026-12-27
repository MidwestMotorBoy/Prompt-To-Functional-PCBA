"""Seeded-fault bench across every test design: which gate notices each fault, per class and per design.

usage: bench.py run  [--designs a,b] [--n 5] [--seed 1] [--out /tmp/schbench] [--gates struct,constraints,intent,domains,pins]
       bench.py table <out dir> [--md file]        print (or write) the tables from saved results
       bench.py one  <design> <out dir> ...         (internal: one design in its own process, so symbol caches don't mix)

Designs are listed in designs.json next to this file. One design is marked "held_out": rules must be written without
looking at it, and its numbers are reported on their own line. Needs SYMBOL_DIRS for the KiCad library (each design's
own symbols/ folder is added) and MONOLITH_SYMBOLS for the folder holding MonolithDev.kicad_sym.

Gates (each compared with what it says about the good build; only NEW findings count, waived ones never count):
  struct       a pin with no net, or a net with one pin (spike 2 score.py)
  constraints  serves/hot-loop/kelvin declarations broken (spike 2 score.py)
  intent       the build gate (spike 2 intent_check.py)
  domains      voltages propagated from sources, without trusting max_v (rules/domains.py)
  pins         typed pin-function rules (rules/pins.py)
ERC is left out (it needs Docker and drawing every mutant; spike 2 showed it adds almost nothing over struct).
"""
import importlib, json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
S2 = os.path.join(ROOT, "spikes", "02-seeded-faults"); S1 = os.path.join(ROOT, "spikes", "01-blocks-as-code", "design")
ALL_GATES = ["struct", "constraints", "intent", "domains", "pins"]


def cfg():
    return json.load(open(os.path.join(HERE, "designs.json")))


def env_for(c):
    e = dict(os.environ)
    dirs = [e.get("SYMBOL_DIRS", "")] + [os.path.join(ROOT, x) for x in c.get("symbols", [])]
    if c.get("monolith_symbols"): dirs.append(e.get("MONOLITH_SYMBOLS", ""))
    e["SYMBOL_DIRS"] = os.pathsep.join(x for x in dirs if x)
    e["PYTHONPATH"] = S1
    return e


def build_dir(name, c, out):
    if c.get("build"): return os.path.join(ROOT, c["build"])
    b = os.path.join(out, name, "good")                         # designs with no committed build: run top.py
    if not os.path.exists(f"{b}/netlist.json"):
        subprocess.run([sys.executable, "top.py", b], cwd=os.path.join(ROOT, c["design"]), env=env_for(c), check=True, capture_output=True)
    return b


def gates_for(names):
    sys.path.insert(0, S2); sys.path.insert(0, HERE)
    import score, intent_check
    fns = {}
    for g in names:
        if g == "struct": fns[g] = lambda d, c, x: score.struct(d)
        elif g == "constraints": fns[g] = lambda d, c, x: score.constraints(d, c, x["pinnum"])
        elif g == "intent": fns[g] = lambda d, c, x: intent_check.check(d, c, x["limits"], x["kbmap"], x["symlib"])
        else: fns[g] = importlib.import_module(f"rules.{g}").check
    return fns


def waived(found, cons):
    return {f for f in found if not any(f.startswith(p) for p in cons.get("waive", {}))}


def one(name, out, n, seed, gate_names):
    c = cfg()[name]; sys.path.insert(0, S1); sys.path.insert(0, S2)
    import symlib, intent_check, faults
    good = build_dir(name, c, out)
    limits = intent_check.load_limits(os.path.join(ROOT, c["limits"])); kbmap = json.load(open(os.path.join(ROOT, c["limitsmap"])))
    base = json.load(open(f"{good}/netlist.json")); bcons = json.load(open(f"{good}/constraints.json"))
    muts_dir = os.path.join(out, name, "muts")
    muts = faults.main(good, muts_dir, S1, n, seed, None, os.path.join(ROOT, c["limits"]))
    gates = gates_for(gate_names)
    def ctx(d):
        def pinnum(r, pin):
            if r not in d["comps"]: return []
            return [p["num"] for p in symlib.pins(*d["comps"][r]["lib"].split(":")) if p["name"] == pin or p["num"] == pin]
        return {"limits": limits, "kbmap": kbmap, "symlib": symlib, "pinnum": pinnum, "design": name}
    def run_all(d, cons):
        res, t = {}, {}
        for g, f in gates.items():
            t0 = time.time()
            try: res[g] = waived(set(f(d, cons, ctx(d))), cons)
            except Exception as e: res[g] = {f"CRASH {type(e).__name__}: {e}"}
            t[g] = time.time() - t0
        return res, t
    b, bt = run_all(base, bcons)
    rows = []
    for m in muts:
        d = json.load(open(f"{muts_dir}/{m['id']}/netlist.json")); cons = json.load(open(f"{muts_dir}/{m['id']}/constraints.json"))
        r, _ = run_all(d, cons)
        new = {g: sorted(r[g] - b[g]) for g in gates}
        rows.append({**m, "design": name, "found": {g: v[:4] for g, v in new.items()}, "caught_by": [g for g, v in new.items() if v]})
    res = {"design": name, "held_out": bool(c.get("held_out")), "base": {g: sorted(v) for g, v in b.items()},
           "base_seconds": bt, "mutants": rows}
    json.dump(res, open(os.path.join(out, name, "results.json"), "w"), indent=1)
    print(f"{name}: {len(rows)} mutants, good build findings " + ", ".join(f"{g} {len(v)}" for g, v in b.items()))


def table(out, md=None, gate_names=None):
    rs = [json.load(open(os.path.join(out, n, "results.json"))) for n in sorted(os.listdir(out)) if os.path.exists(os.path.join(out, n, "results.json"))]
    gates = gate_names or [g for g in ALL_GATES if g in rs[0]["base"]]
    L = []
    def pct(a, b): return f"{a}/{b}" if b else "-"
    L.append("### Good builds: unwaived findings (false alarms) per gate\n")
    L.append("| design | " + " | ".join(gates) + " |\n|---|" + "---|" * len(gates))
    for r in rs:
        L.append(f"| {r['design']}{' (held out)' if r['held_out'] else ''} | " + " | ".join(str(len(r["base"].get(g, []))) for g in gates) + " |")
    for title, pick in (("Development designs", lambda r: not r["held_out"]), ("Held-out design", lambda r: r["held_out"])):
        ms = [m for r in rs if pick(r) for m in r["mutants"] if not m.get("benign")]
        if not ms: continue
        classes = sorted({m["class"] for m in ms}, key=lambda c: (c.startswith("decl") or c in ("part_choice", "polarity", "support", "strap"), c))
        L.append(f"\n### {title}: real faults caught, by class (benign mutants left out)\n")
        old = [g for g in ("struct", "constraints", "intent") if g in gates]
        L.append("| class | n | " + " | ".join(gates) + " | old gates | all gates |\n|---|---|" + "---|" * (len(gates) + 2))
        for c in classes + ["all"]:
            mm = [m for m in ms if c in (m["class"], "all")]
            L.append(f"| {c} | {len(mm)} | " + " | ".join(str(sum(g in m["caught_by"] for m in mm)) for g in gates)
                     + f" | {sum(bool(set(m['caught_by']) & set(old)) for m in mm)} | **{sum(bool(m['caught_by']) for m in mm)}** |")
        L.append(f"\n### {title}: by design\n")
        L.append("| design | n | old gates | all gates |\n|---|---|---|---|")
        for r in rs:
            if not pick(r): continue
            mm = [m for m in r["mutants"] if not m.get("benign")]
            L.append(f"| {r['design']} | {len(mm)} | {sum(bool(set(m['caught_by']) & set(old)) for m in mm)} | {sum(bool(m['caught_by']) for m in mm)} |")
    s = "\n".join(L); print(s)
    if md: open(md, "w").write(s + "\n")


def missed(out, held=False):
    for n in sorted(os.listdir(out)):
        p = os.path.join(out, n, "results.json")
        if not os.path.exists(p): continue
        r = json.load(open(p))
        if r["held_out"] != held: continue
        for m in r["mutants"]:
            if not m["caught_by"] and not m.get("benign"): print(f"{n} {m['id']}: {m['note']}")


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = lambda k, dflt: (a[a.index(k) + 1] if k in a else dflt)
    gate_names = opt("--gates", ",".join(ALL_GATES)).split(",")
    if a[0] == "one":
        one(a[1], a[2], int(opt("--n", 5)), int(opt("--seed", 1)), gate_names)
    elif a[0] == "run":
        out = opt("--out", "/tmp/schbench"); C = cfg()
        names = opt("--designs", ",".join(C)).split(",")
        if "--with-held-out" not in a: names = [x for x in names if not C[x].get("held_out")]
        os.makedirs(out, exist_ok=True)
        procs = [subprocess.Popen([sys.executable, __file__, "one", x, out, "--n", opt("--n", "5"), "--seed", opt("--seed", "1"),
                                   "--gates", ",".join(gate_names)], env=env_for(C[x])) for x in names]
        if any(p.wait() for p in procs): sys.exit("a design failed")
        table(out, opt("--md", None), gate_names)
    elif a[0] == "table": table(a[1], opt("--md", None))
    elif a[0] == "missed": missed(a[1], "--held-out" in a)

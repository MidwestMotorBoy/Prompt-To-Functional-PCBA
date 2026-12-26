"""Wider seeded faults: wrong copies of a good build, in the netlist AND in the declarations the gate trusts.

usage: faults.py <build dir> <out dir> --design <spike 1 design dir> --limits <limits dir> [--n 5] [--seed 1] [--classes a,b,...]
       (SYMBOL_DIRS must be set as for the build)

Writes <out>/<id>/netlist.json and <out>/<id>/constraints.json per mutant, and <out>/mutants.json.
Classes. The first six are spike 2's (mutate.py); the rest are new (2026-12-26):
  pin_swap     two pins of one IC exchange nets
  miswire      one IC pin moves to another net of its block
  open         one IC pin is taken off its net
  value        a resistor value times or divided by ten
  rating       a capacitor's voltage rating drops to 6.3 V
  remove       a resistor or capacitor is deleted
  decl_vmax    a net's declared max_v is lowered to the next lower rail (the declaration lies; the gate trusts it)
  decl_expect  a divider's target is moved to another rail voltage AND its top resistor changed to match, so
               the expectation passes and the rail runs at the wrong voltage
  part_choice  the wrong variant: a fixed regulator's voltage suffix (3.3 for 5.0), a clamp of the wrong voltage
  polarity     a diode, TVS, LED or polarised capacitor is turned round
  support      every capacitor that serves one IC (or one IC's bootstrap capacitor) is deleted
  strap        an IC pin that sits on ground moves to the IC's supply rail, or one on a rail moves to ground
Every mutant here changes what the circuit does; "benign" marks the ones that may still work (a 6.3 V capacitor
on a net of 5.5 V or less), so they can be left out of a catch rate.
"""
import copy, json, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "spikes", "02-seeded-faults"))
import mutate  # noqa: E402  (apply, scale, pin_net)

GNDS = {"GND", "PGND", "AGND", "VSS", "DGND", "AVSS", "EP", "PAD"}
OLD = ["pin_swap", "miswire", "open", "value", "rating", "remove"]
NEW = ["decl_vmax", "decl_expect", "part_choice", "polarity", "support", "strap"]


def apply(d, c, op):
    """Netlist ops go to mutate.apply; declaration ops change constraints.json."""
    k = op[0]
    if k == "vmax":
        c["nets"][op[1]]["max_v"] = op[2]
        if "normal_v" in c["nets"][op[1]]: c["nets"][op[1]]["normal_v"] = min(c["nets"][op[1]]["normal_v"], op[2])
    elif k == "target": c["expect"][op[1]]["target"] = op[2]
    elif k == "lib": d["comps"][op[1]]["lib"] = op[2]
    elif k == "drop_serves":
        c.get("serves", {}).pop(op[1], None)
    else:
        mutate.apply(d, op)
        if k == "remove":
            c.get("serves", {}).pop(op[1], None)


def generate(d, c, n, rng, symlib, classes, limits=None):
    limits = limits or {}
    pn = mutate.pin_net(d)
    pins_of = {}
    for (r, p), net in pn.items(): pins_of.setdefault(r, []).append(p)
    comps = d["comps"]
    vmax = {k: v["max_v"] for k, v in c["nets"].items() if "max_v" in v}
    def spins(r):
        try: return {p["num"]: p for p in symlib.pins(*comps[r]["lib"].split(":"))}
        except Exception: return {}
    ics = sorted(r for r in comps if len(pins_of.get(r, [])) >= 5 and not r.startswith("J"))
    out = []
    def add(cls, note, ops, benign=False):
        i = len([m for m in out if m["class"] == cls]) + 1
        out.append({"id": f"{cls}-{i:02d}", "class": cls, "note": note, "ops": ops, **({"benign": True} if benign else {})})
    def take(cls, cands):
        rng.shuffle(cands)
        for note, ops, *b in cands[:n]: add(cls, note, ops, bool(b and b[0]))

    old = [x for x in classes if x in OLD]
    if old:
        base = mutate.generate(d, n, rng)
        for m in base:
            if m["class"] in old:
                m = dict(m)
                if m["class"] == "rating":
                    r = m["ops"][0][1]; worst = max((vmax.get(pn.get((r, p)), 0) for p in pins_of.get(r, [])), default=0)
                    if worst <= 5.5: m["benign"] = True
                out.append(m)

    rails = sorted({v for v in vmax.values() if v > 0})
    if "decl_vmax" in classes:
        cands = []
        for net, v in sorted(vmax.items()):
            if v <= 1: continue
            if not any(r in ics or comps[r]["lib"].startswith("Device:C") for r, p in d["nets"].get(net, [])): continue
            lower = [x for x in rails if x <= 0.8 * v and x >= 1.2]
            nv = lower[-1] if lower else round(v / 2, 2)
            cands.append((f"{net} declared {v:g} V becomes {nv:g} V", [["vmax", net, nv]]))
        take("decl_vmax", cands)

    if "decl_expect" in classes:
        cands = []
        for name, e in sorted(c.get("expect", {}).items()):
            b = e["bind"]
            if not ("Rtop" in b and "Rbot" in b and b["Rtop"] in comps and b["Rbot"] in comps): continue
            env = {}
            for k, ref in b.items():
                if ref in comps: env[k] = mutate_ohms(comps[ref]["value"])
                elif "." in ref and ref.split(".")[0] in limits: env[k] = limits[ref.split(".")[0]].get("facts", {}).get(ref.split(".")[1], {}).get("value")
                else: env[k] = None
            if None in env.values(): continue
            # pick a wrong target: the next standard rail up or down from the real one
            std = [1.2, 1.8, 2.5, 3.3, 5.0, 12.0, 15.0, 20.0, 24.0]
            t = e["target"]
            ups = [x for x in std if x > 1.25 * t]; downs = [x for x in std if x < 0.8 * t]
            for nt in ([ups[0]] if ups else []) + ([downs[-1]] if downs else []):
                # Rtop scales so that the expectation is met at the new target: (nt/VREF - 1) / (t/VREF - 1)
                # find VREF from the expression by solving at the current values
                f = solve_rtop_factor(e, env, nt)
                if not f: continue
                f = float(f"{env['Rtop'] * f:.3g}") / env["Rtop"]          # a value someone would write: 3 digits
                nv = mutate.scale(comps[b["Rtop"]]["value"], f)
                if not nv: continue
                x = dict(env); x["Rtop"] = env["Rtop"] * f
                got = round(eval(e["expr"], {"__builtins__": {}}, x), 4)  # the target written to match the new value
                cands.append((f"{name}: target {t:g} becomes {got:g} {e['unit']} and {b['Rtop']} {comps[b['Rtop']]['value']} becomes {nv}",
                              [["target", name, got], ["set", b["Rtop"], "value", nv]]))
        take("decl_expect", cands)

    if "part_choice" in classes:
        cands = []
        for r, cc in sorted(comps.items()):
            v = cc["value"]; mpn = cc["fields"].get("MPN", "")
            m = re.search(r"(-|\b)(1\.8|2\.5|3\.3|5\.0|1V8|3V3|33|50|18)(?=[^0-9]|$)", v)
            if r.startswith("U") and m:
                swap = {"3.3": "5.0", "5.0": "3.3", "1.8": "3.3", "2.5": "3.3", "33": "50", "50": "33", "18": "33", "1V8": "3V3", "3V3": "1V8"}[m.group(2)]
                nv = v[:m.start(2)] + swap + v[m.end(2):]
                ops = [["set", r, "value", nv]]
                if mpn and m.group(2) in mpn: ops.append(["field", r, "MPN", mpn.replace(m.group(2), swap, 1)])
                cands.append((f"{r} {v} becomes {nv} (other fixed-voltage variant)", ops))
            mt = re.match(r"^(SMBJ|SMAJ|SMCJ|P6KE|SMF)(\d+(?:\.\d+)?)(C?A)$", v)
            if mt:
                vv = float(mt.group(2)); nvv = {True: vv * 2, False: vv / 2}[vv < 12]
                nvv = min([5.0, 6.0, 8.0, 10, 12, 15, 18, 24, 28, 33, 36, 48, 58, 100, 150, 180, 220], key=lambda x: abs(x - nvv))
                nv = f"{mt.group(1)}{nvv:g}{mt.group(3)}"
                cands.append((f"{r} {v} becomes {nv} (clamp of the wrong voltage)", [["set", r, "value", nv]] +
                              ([["field", r, "MPN", mpn.replace(v, nv)]] if v in mpn else [])))
        take("part_choice", cands)

    if "polarity" in classes:
        cands = []
        for r, cc in sorted(comps.items()):
            lib = cc["lib"]
            if re.match(r"Device:(D|D_Schottky|D_Zener|D_TVS|LED|C_Polarized)$", lib) and len(pins_of.get(r, [])) == 2:
                a, b = sorted(pins_of[r])
                if pn[(r, a)] != pn[(r, b)]:
                    bidir = bool(re.search(r"\d+C?A$", cc["value"]) and re.search(r"CA$", cc["value"])) or "Dual" in lib
                    cands.append((f"{r} ({cc['value']}) turned round", [["swap", r, a, b]], bidir))
        take("polarity", cands)

    if "support" in classes:
        cands = []
        serves = c.get("serves", {})
        by_ic = {}
        for cap, tgt in serves.items():
            if cap in comps and comps[cap]["lib"].startswith("Device:C"):
                by_ic.setdefault(tgt.split(".")[0], []).append(cap)
        for ic, caps in sorted(by_ic.items()):
            if ic not in ics: continue
            cands.append((f"every capacitor serving {ic} deleted ({', '.join(sorted(caps))})", [["remove", x] for x in sorted(caps)]))
        for cap, tgt in sorted(serves.items()):
            pin = tgt.split(".", 1)[1] if "." in tgt else ""
            if re.search(r"^(BST|BOOT|CB|BS|BOOT\d|BST\d|HB|VB)$", pin) and cap in comps:
                cands.append((f"bootstrap capacitor {cap} on {tgt} deleted", [["remove", cap]]))
        take("support", cands)

    if "strap" in classes:
        cands = []
        for r in ics:
            sp = spins(r)
            supply = None
            for num, p in sp.items():
                net = pn.get((r, num))
                if p["type"] == "power_in" and net and vmax.get(net, 0) > 0 and re.search(r"V(DD|CC|IN|IO|DDA)?", p["name"]):
                    supply = supply or net
            if not supply: continue
            for num, p in sorted(sp.items()):
                net = pn.get((r, num))
                if not net or p["type"] in ("power_in", "power_out") or re.sub(r"[~{}]", "", p["name"]) in GNDS: continue
                if vmax.get(net) == 0:
                    cands.append((f"{r} pin {num} ({p['name']}) moved from {net} to {supply}", [["move", r, num, supply]]))
                elif net == supply:
                    gnd = next((x for x in d["nets"] if vmax.get(x) == 0), None)
                    if gnd: cands.append((f"{r} pin {num} ({p['name']}) moved from {net} to {gnd}", [["move", r, num, gnd]]))
        # a strap resistor (one end on an IC pin, the other on ground or the IC's rail) moves its far end to the other
        for r, cc in sorted(comps.items()):
            if not cc["lib"].startswith("Device:R") or len(pins_of.get(r, [])) != 2: continue
            ends = [pn[(r, p)] for p in sorted(pins_of[r])]
            for i, far in enumerate(ends):
                near = ends[1 - i]
                ic = [(x, p) for x, p in d["nets"].get(near, []) if x in ics]
                if not ic or len(d["nets"].get(near, [])) > 3: continue
                sup = next((pn.get((ic[0][0], num)) for num, p in spins(ic[0][0]).items()
                            if p["type"] == "power_in" and vmax.get(pn.get((ic[0][0], num)), 0) > 0), None)
                gnd = next((x for x in d["nets"] if vmax.get(x) == 0), None)
                pin = f"{r}." + sorted(pins_of[r])[i]
                if vmax.get(far) == 0 and sup: cands.append((f"{r} pulls {near} to {sup} instead of {far}", [["move", r, sorted(pins_of[r])[i], sup]]))
                elif far == sup and gnd: cands.append((f"{r} pulls {near} to {gnd} instead of {far}", [["move", r, sorted(pins_of[r])[i], gnd]]))
        take("strap", cands)
    return out


def mutate_ohms(v):
    m = re.match(r"^(\d+(?:\.\d+)?)\s*([mRkM]?)", v)
    return float(m.group(1)) * {"": 1, "R": 1, "m": 1e-3, "k": 1e3, "M": 1e6}[m.group(2)] if m else None


def solve_rtop_factor(e, env, new_target):
    """Factor on Rtop that makes expr hit new_target, by bisection on a scale; None if it cannot."""
    def val(f):
        x = dict(env); x["Rtop"] = env["Rtop"] * f
        try: return eval(e["expr"], {"__builtins__": {}}, x)
        except Exception: return None
    lo, hi = 1e-3, 1e3; vlo, vhi = val(lo), val(hi)
    if vlo is None or vhi is None or (vlo - new_target) * (vhi - new_target) > 0: return None
    for _ in range(80):
        mid = (lo * hi) ** 0.5; vm = val(mid)
        if (vm - new_target) * (vlo - new_target) > 0: lo, vlo = mid, vm
        else: hi = mid
    return (lo * hi) ** 0.5


def main(build, out, design, n=5, seed=1, classes=None, limits_dir=None):
    sys.path.insert(0, design); import symlib, glob
    limits = {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(f"{limits_dir}/*.json")} if limits_dir else {}
    base = json.load(open(f"{build}/netlist.json")); cons = json.load(open(f"{build}/constraints.json"))
    classes = classes or OLD + NEW
    muts = generate(base, cons, n, random.Random(seed), symlib, classes, limits)
    os.makedirs(out, exist_ok=True)
    for m in muts:
        d, c = copy.deepcopy(base), copy.deepcopy(cons)
        for op in m["ops"]: apply(d, c, op)
        os.makedirs(f"{out}/{m['id']}", exist_ok=True)
        json.dump(d, open(f"{out}/{m['id']}/netlist.json", "w"), indent=0, sort_keys=True)
        json.dump(c, open(f"{out}/{m['id']}/constraints.json", "w"), indent=0, sort_keys=True)
    json.dump(muts, open(f"{out}/mutants.json", "w"), indent=1)
    return muts


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = lambda k, dflt: (a[a.index(k) + 1] if k in a else dflt)
    ms = main(a[0], a[1], opt("--design", None), int(opt("--n", 5)), int(opt("--seed", 1)),
              opt("--classes", None) and opt("--classes", None).split(","), opt("--limits", None))
    print(len(ms), "mutants in", a[1])

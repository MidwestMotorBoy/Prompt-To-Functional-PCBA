"""Blind review packets for the LLM reviewer: one design (good or seeded), grouped per IC, with its declarations and
datasheet limits, and nothing that says whether or where a fault was put in.

usage: packet.py <netlist dir with netlist.json + constraints.json> <limits dir> <limitsmap.json> <out.md> [--brief README.md]
       (SYMBOL_DIRS as for the build; PYTHONPATH must hold spikes/01-blocks-as-code/design for symlib)

Groups follow DRCY (AllSpice, arXiv 2603.15672): an IC, transistor or connector with every pin, the net on it and the
other parts on that net, so a reviewer can judge one functional group at a time against the datasheet extract.
"""
import glob, json, os, re, sys

# Seeded faults change a part's value but not its order code, so with codes in the packet a reviewer finds every value
# fault by the mismatch alone. Codes are left out by default (--with-mpn puts them back); checking value against
# order code is the BOM stage's job (tools/datasheet/second_source.py).
WITH_MPN = "--with-mpn" in sys.argv

def main(build, limits_dir, kbmap_f, out, brief=None):
    import symlib
    d = json.load(open(f"{build}/netlist.json")); c = json.load(open(f"{build}/constraints.json"))
    kbmap = json.load(open(kbmap_f))
    limits = {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(f"{limits_dir}/*.json")}
    on = {}
    for n, nodes in d["nets"].items():
        for r, p in nodes: on.setdefault(r, {})[p] = n
    def pins(r):
        try: return symlib.pins(*d["comps"][r]["lib"].split(":"))
        except Exception: return [{"num": p, "name": p, "type": "?"} for p in sorted(on.get(r, {}))]
    def label(r): x = d["comps"][r]; return f"{r} ({x['value']})"
    def mates(n, r, p):
        return ", ".join(f"{x}.{q} {d['comps'][x]['value']}" for x, q in sorted(d["nets"].get(n, [])) if (x, q) != (r, p))
    L = ["# Design review packet", ""]
    if brief and os.path.exists(brief):
        t = open(brief).read(); m = re.search(r"## The prompt.*?\n(.*?)\n## ", t, re.S)
        q = [x for x in (m.group(1).splitlines() if m else []) if x.startswith(">")]   # the prompt only, not the design notes
        if q: L += ["## What the board is for (the requirement)", ""] + q + [""]
    nets = c.get("nets", {})
    L += ["## Declared net voltages (max_v = highest the net can reach, faults included; normal_v = normal running)", ""]
    L += ["| net | max_v | normal_v | kind | current_a |", "|---|---|---|---|---|"]
    for n in sorted(d["nets"]):
        v = nets.get(n, {})
        L.append(f"| {n} | {v.get('max_v', '-')} | {v.get('normal_v', '')} | {v.get('kind', '')} | {v.get('current_a', '')} |")
    if c.get("expect"):
        L += ["", "## Declared expectations (what part values are meant to produce)", ""]
        for k, e in sorted(c["expect"].items()):
            L.append(f"- {k}: {e['expr']} = {e['target']} {e['unit']} +/- {e['tol'] * 100:g} %, bound {e['bind']}" + (f", for pin {e['at']}" if e.get("at") else ""))
    if c.get("serves"):
        L += ["", "## Capacitors and resistors declared to serve a pin", "", ", ".join(f"{k} -> {v}" for k, v in sorted(c["serves"].items()))]
    if c.get("across"):
        L += ["", "## Declared voltage across parts", "", ", ".join(f"{k}: {v} V" for k, v in sorted(c["across"].items()))]
    if c.get("waive"):
        L += ["", "## Waived gate findings (accepted in writing)", ""] + [f"- {k}: {v}" for k, v in sorted(c["waive"].items())]
    groups = sorted(r for r in d["comps"] if re.match(r"(U|Q|J|IC)\d", r))
    L += ["", "## Functional groups (one per IC, transistor and connector)", ""]
    for r in groups:
        x = d["comps"][r]
        L += [f"### {label(r)}  [{x['lib']}, {x['footprint'].split(':')[-1]}, block {x['block']}]"]
        if x["fields"].get("MPN") and WITH_MPN: L[-1] += f"  MPN {x['fields']['MPN']}"
        if x["fields"].get("Notes"): L.append(f"Note: {x['fields']['Notes']}")
        L += ["", "| pin | name | type | net | also on the net |", "|---|---|---|---|---|"]
        for p in sorted(pins(r), key=lambda p: (len(p["num"]), p["num"])):
            n = on.get(r, {}).get(p["num"])
            L.append(f"| {p['num']} | {p['name']} | {p['type']} | {n or 'not connected'} | {mates(n, r, p['num']) if n else ''} |")
        lim = limits.get(kbmap.get(x["lib"]))
        if lim:
            rows = []
            for k in ("abs_max", "rec_max", "tested_max", "ceiling", "cap_on"):
                for a in lim.get(k, []):
                    rows.append(f"{k} {','.join(a['pins'])}: " + ", ".join(f"{q}={a[q]}" for q in ("max_v", "min_uf", "max_uf", "rating_v", "follows", "ref") if q in a) + f" (p.{a.get('page')}: \"{a.get('quote', '')[:120]}\")")
            for k, f in lim.get("facts", {}).items(): rows.append(f"fact {k} = {f['value']} (p.{f.get('page')}: \"{f.get('quote', '')[:120]}\")")
            if lim.get("waiver"): rows.append(f"no datasheet facts: {lim['waiver']}")
            if rows: L += ["", "Datasheet extract:"] + [f"- {s}" for s in rows]
        L.append("")
    others = sorted(r for r in d["comps"] if r not in groups)
    L += ["## Every other part", "", "| ref | value | lib | footprint | MPN | pins -> nets | note |", "|---|---|---|---|---|---|---|"]
    mpn = lambda x: x["fields"].get("MPN", "") if WITH_MPN else "-"
    for r in others:
        x = d["comps"][r]
        L.append(f"| {r} | {x['value']} | {x['lib']} | {x['footprint'].split(':')[-1]} | {mpn(x)} | "
                 + ", ".join(f"{p}:{n}" for p, n in sorted(on.get(r, {}).items())) + f" | {x['fields'].get('Notes', '')} |")
    open(out, "w").write("\n".join(L) + "\n")

if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], a[2], a[3], a[a.index("--brief") + 1] if "--brief" in a else None)

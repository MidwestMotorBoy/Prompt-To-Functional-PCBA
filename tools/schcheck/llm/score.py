"""Score blind LLM reviews of seeded-fault packets.

usage: score.py <key.json> <reviews dir> [--runs 1,2,3] [--min 2]
A mutant counts as found by a run when one of that run's findings names a part or net the fault changed (word match on
refs, refs with pins, and nets). The same match applied to the clean packet of the same design gives the chance rate:
how often a reviewer names those parts anyway. Consensus: found in at least --min of the runs.
Prints per case, per class, and the totals, and the number of findings per clean packet (all of them unconfirmed).
"""
import collections, json, os, re, sys

def targets(m):
    refs, nets = set(), set()
    for op in m["ops"]:
        k = op[0]
        if k in ("move", "open", "swap", "set", "field", "remove", "lib"): refs.add(op[1])
        if k == "move" and op[3]: nets.add(op[3])
        if k == "vmax": nets.add(op[1])
        if k == "target": pass
    for x in re.findall(r"\b([A-Z_][A-Z0-9_]*[0-9A-Z])\b", m["note"]):
        if x not in refs and not re.match(r"^[A-Z]+\d+$", x) and len(x) > 2: nets.add(x)
    return refs, nets

def hit(findings, refs, nets):
    for f in findings:
        text = " ".join([f.get("what", "")] + f.get("refs", []) + f.get("nets", []))
        if any(re.search(rf"(?<![A-Za-z0-9]){re.escape(r)}(?![0-9])", text) for r in refs): return f
        if any(re.search(rf"(?<![A-Za-z0-9_]){re.escape(n)}(?![A-Za-z0-9_])", text) for n in nets): return f
    return None

def load(d, case, k):
    p = f"{d}/{case}_r{k}.json"
    try: return json.load(open(p))["findings"]
    except Exception: return None

def main(keyf, d, runs, need):
    key = json.load(open(keyf)); clean = {v["design"]: c for c, v in key.items() if v["mutant"] == "clean"}
    rows = []
    for c, v in sorted(key.items()):
        if v["mutant"] == "clean": continue
        refs, nets = targets(v)
        got = {k: load(d, c, k) for k in runs}; base = {k: load(d, clean[v["design"]], k) for k in runs}
        h = {k: bool(got[k] is not None and hit(got[k], refs, nets)) for k in runs}
        ch = {k: bool(base[k] is not None and hit(base[k], refs, nets)) for k in runs}
        rows.append({**v, "case": c, "hits": h, "chance": ch, "first": next((hit(got[k], refs, nets) for k in runs if h[k]), None)})
    def rate(rs, f): return sum(map(f, rs))
    n = len(rows)
    print(f"{n} seeded faults the rules miss; runs {runs}")
    for k in runs: print(f"  run {k} alone: {rate(rows, lambda r: r['hits'][k])}/{n}, chance (same match on the clean packet) {rate(rows, lambda r: r['chance'][k])}/{n}")
    print(f"  any run: {rate(rows, lambda r: any(r['hits'].values()))}/{n}")
    print(f"  at least {need} runs: {rate(rows, lambda r: sum(r['hits'].values()) >= need)}/{n}, chance {rate(rows, lambda r: sum(r['chance'].values()) >= need)}/{n}")
    by = collections.defaultdict(list)
    for r in rows: by[r["class"]].append(r)
    print("\n| class | n | run 1 | any run | 2 of 3 | chance 2 of 3 |\n|---|---|---|---|---|---|")
    for cl, rs in sorted(by.items()):
        print(f"| {cl} | {len(rs)} | {rate(rs, lambda r: r['hits'][runs[0]])} | {rate(rs, lambda r: any(r['hits'].values()))} | {rate(rs, lambda r: sum(r['hits'].values()) >= need)} | {rate(rs, lambda r: sum(r['chance'].values()) >= need)} |")
    for held in (False, True):
        rs = [r for r in rows if (r["design"] == "usbdev") == held]
        print(f"{'held-out usbdev' if held else 'dev designs'}: run 1 {rate(rs, lambda r: r['hits'][runs[0]])}/{len(rs)}, 2 of 3 {rate(rs, lambda r: sum(r['hits'].values()) >= need)}/{len(rs)}")
    print("\nfindings per clean packet (no seeded fault):")
    for des, c in sorted(clean.items()):
        fs = {k: load(d, c, k) or [] for k in runs}
        print(f"  {des}: " + ", ".join(f"run {k} {len(fs[k])} ({sum(f['severity'] == 'blocks' for f in fs[k])} blocks)" for k in runs))
    print("\nper case:")
    for r in rows:
        print(f"  {r['case']} {r['design']} {r['mutant']}: {''.join('X' if r['hits'][k] else '.' for k in runs)} | {r['note']}"
              + (f"\n      -> {r['first']['severity']}: {r['first']['what'][:160]}" if r["first"] else ""))
    json.dump(rows, open(f"{d}/score.json", "w"), indent=1)

if __name__ == "__main__":
    a = sys.argv[1:]; opt = lambda k, x: a[a.index(k) + 1] if k in a else x
    main(a[0], a[1], [int(x) for x in opt("--runs", "1,2,3").split(",")], int(opt("--min", 2)))

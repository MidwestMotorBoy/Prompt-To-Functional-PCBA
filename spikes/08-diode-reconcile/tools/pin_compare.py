"""Connectivity equality by pin groups (net names ignored; single-pin nets ignored, as KiCad's 'unconnected-' nets).
usage: pin_compare.py CODE.json SHEET.json   (both {comps:{ref:..}, nets:{name:[[ref,pin,...],...]}})
Exit 1 on any difference."""
import json, sys
def groups(p):
    d = json.load(open(p))
    g = {frozenset((x[0], str(x[1])) for x in nodes) for nodes in d["nets"].values()}
    return set(d["comps"]), {x for x in g if len(x) > 1}
ca, ga = groups(sys.argv[1]); cb, gb = groups(sys.argv[2])
diffs = [f"part only in code: {r}" for r in sorted(ca - cb)] + [f"part only in sheet: {r}" for r in sorted(cb - ca)]
fmt = lambda g: " ".join(sorted(f"{r}.{p}" for r, p in g))
diffs += [f"net only in code: [{fmt(g)}]" for g in ga - gb] + [f"net only in sheet: [{fmt(g)}]" for g in gb - ga]
print(f"connectivity: {len(ca)} parts / {len(ga)} nets in code, {len(cb)} parts / {len(gb)} nets in sheet, {len(diffs)} differences")
for d in diffs: print("  " + d)
sys.exit(1 if diffs else 0)

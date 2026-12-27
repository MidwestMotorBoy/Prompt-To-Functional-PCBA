"""Rename the refs in a KiCad-netlist truth JSON to the Zener instance name stored in each symbol's 'Path' field
(first path segment), so a Zener sheet can be compared with the spike-01 code netlist (U204, L201, C206 ...).
usage: path_remap.py IN.json OUT.json   (prints the ref -> name map, which is also the refdes check)"""
import json, sys
d = json.load(open(sys.argv[1]))
m = {}
for r, c in d["comps"].items():
    p = c.get("fields", {}).get("Path") or c.get("props", {}).get("Path")
    m[r] = p.split(".")[0] if p else r
d["comps"] = {m[r]: c for r, c in d["comps"].items()}
d["nets"] = {n: [[m.get(x[0], x[0])] + x[1:] for x in nodes] for n, nodes in d["nets"].items()}
json.dump(d, open(sys.argv[2], "w"), indent=1)
print("refdes (sheet -> code name):", ", ".join(f"{a}->{b}" for a, b in sorted(m.items()) if a != b) or "all equal")

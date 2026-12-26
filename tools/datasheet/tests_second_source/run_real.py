#!/usr/bin/env python3
"""Run second_source.compare on every limits file named in real_parts.json (needs SS_PCBPARTS / SS_STPINS).
usage: run_real.py <repo root> [--json out.json]"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import second_source as ss

def main(root, out=None):
    plan = json.loads(ss.read_text(os.path.join(os.path.dirname(os.path.abspath(__file__)), "real_parts.json")))
    allres, found, counts = [], 0, {}
    for path, spec in plan.items():
        if path.startswith("_"): continue
        specs = spec if isinstance(spec[0], list) else [spec]
        for mpn, lcsc in specs:
            sec = ss.lookup(mpn, lcsc)
            res = ss.compare(os.path.join(root, path), sec, mpn)
            hit = bool(sec["rows"])
            found += hit
            rec = sec["record"] or {}
            print(f"== {path}  {mpn} {lcsc or ''} -> {rec.get('lcsc', '-')} {rec.get('mpn', '')} ({rec.get('maker', '')})")
            for w in sec["warnings"]: print("   warning:", w[:200])
            for x in res:
                counts[x["verdict"]] = counts.get(x["verdict"], 0) + 1
                if x["verdict"] == "no_match": continue
                r, s = x["row"], x["second"]
                where = "" if r is None else (f"{r['table']} {','.join(r['pins'])[:40]}={r['max_v']}" if r.get("pins")
                                              else f"{r['table']} {r.get('key')}={r.get('max_v', r.get('clamp_v', r.get('value')))}")
                print(f"   {x['verdict']:10} {s['what']:9} {s['value']:<10g} {where}  {x['note'][:90]}")
            allres.append({"limits": path, "mpn": mpn, "lcsc": lcsc, "second": sec, "compare": res})
    n = sum(1 for p in plan if not p.startswith("_"))
    print(f"\n{found} part numbers with second-source rows; verdicts: {counts}")
    if out:
        json.dump(allres, open(out, "w"), indent=1, ensure_ascii=False)

if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if a else ".", a[a.index("--json") + 1] if "--json" in a else None)

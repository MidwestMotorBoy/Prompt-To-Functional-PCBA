"""Coordinate diff of two KiCad schematic sheets (before -> after a code change).

usage: sch_diff.py BEFORE.kicad_sch AFTER.kicad_sch [--json out.json]

Parts (symbols whose reference does not start with '#') are matched by symbol uuid, then by reference.
A matched part 'moved' if its (x, y, rotation, mirror) differs. A matched part whose reference changed counts
as a refdes change. Everything else (power symbols, labels, wires, junctions, no-connects) is compared as a
multiset of exact geometry: an item of BEFORE with no identical item in AFTER was moved or deleted.
"""
import json, sys, collections, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sx import parse, find, first, get, val

def r2(v): return round(float(v), 2)

def load(path):
    t = parse(open(path).read())
    parts, other = {}, collections.Counter()
    for s in find(t, "symbol"):
        lib = get(s, "lib_id")
        at = first(s, "at"); pos = (r2(at[1]), r2(at[2]), int(float(at[3])) if len(at) > 3 else 0)
        mir = get(s, "mirror", "")
        ref = None
        for p in find(s, "property"):
            if val(p[1]) == "Reference": ref = val(p[2])
        inst = first(s, "instances")
        if inst:   # instance reference wins (KiCad uses it)
            for pr in find(inst, "project"):
                for pa in find(pr, "path"):
                    r = get(pa, "reference")
                    if r: ref = r
        uid = get(s, "uuid")
        if ref and not ref.startswith("#"):
            parts[uid] = dict(ref=ref, lib=lib, pos=pos + (mir,))
        else:
            pval = next((val(p[2]) for p in find(s, "property") if val(p[1]) == "Value"), "")
            other[("power", lib + ":" + pval, pos, mir)] += 1
    for kind in ("label", "global_label", "hierarchical_label"):
        for l in find(t, kind):
            at = first(l, "at")
            other[(kind, val(l[1]), r2(at[1]), r2(at[2]), int(float(at[3])))] += 1
    for w in find(t, "wire"):
        pts = first(w, "pts"); a, b = [(r2(x[1]), r2(x[2])) for x in find(pts, "xy")]
        other[("wire",) + tuple(sorted([a, b]))] += 1
    for kind in ("junction", "no_connect"):
        for j in find(t, kind):
            at = first(j, "at"); other[(kind, r2(at[1]), r2(at[2]))] += 1
    return parts, other

def diff(a_path, b_path):
    pa, oa = load(a_path); pb, ob = load(b_path)
    by_ref_b = {v["ref"]: k for k, v in pb.items()}
    matched, moved, refchg, removed = [], [], [], []
    used = set()
    for k, v in pa.items():
        kb = k if k in pb else by_ref_b.get(v["ref"])
        if kb is None or kb in used: removed.append(v["ref"]); continue
        used.add(kb); w = pb[kb]; matched.append(v["ref"])
        if w["pos"] != v["pos"]: moved.append(f'{v["ref"]} {v["pos"][:3]}->{w["pos"][:3]}')
        if w["ref"] != v["ref"]: refchg.append(f'{v["ref"]}->{w["ref"]}')
    added = [pb[k]["ref"] for k in pb if k not in used]
    gone = oa - ob; new = ob - oa
    kinds = lambda c: dict(collections.Counter(k[0] for k in c.elements()))
    return dict(parts_before=len(pa), parts_after=len(pb), parts_moved=len(moved), moved=moved,
                parts_removed=removed, parts_added=added, refdes_changed=refchg,
                other_before=sum(oa.values()), other_after=sum(ob.values()),
                other_moved_or_deleted=sum(gone.values()), other_moved_or_deleted_by_kind=kinds(gone),
                other_new_or_moved=sum(new.values()), other_new_or_moved_by_kind=kinds(new))

if __name__ == "__main__":
    d = diff(sys.argv[1], sys.argv[2])
    if "--json" in sys.argv: json.dump(d, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
    for k, v in d.items(): print(f"{k}: {v}")

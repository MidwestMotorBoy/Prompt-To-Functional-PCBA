import json, sys, re, math, statistics as st
sys.path.insert(0, "/home/claude/repo/tools/layout/place"); import plib
L = "/home/claude/runs-lead"
rules = json.load(open("/home/claude/repo/tools/layout/place/rules/monolith.json"))
def fixed(r):
    m = re.match(r"[A-Z]+", r); return r in rules["fixed"] or m.group() in rules["fixed_prefix"]
hand = {f["ref"]: (f["x"], f["y"]) for f in json.load(open(L + "/rb_t2o/base.e.json"))["fps"]}
def absol(pj, base=hand):
    P = dict(base); d = json.load(open(pj))
    for r, v in d.items():
        if not r.startswith("_"): P[r] = (float(v[0]), float(v[1]))
    return P
sets = {"hand": hand, "teamB": absol(L + "/rb_t1a/placement.json"), "teamE": absol("/tmp/e_place.json"),
        "t2-opus": absol(L + "/rb_t2o/placement.json"), "t2-fable": absol(L + "/rb_t2f/placement.json"),
        "clean-opus": absol("/home/bench/c1o/runs/p7/placement.json", {}), "clean-fable": absol("/home/bench/c1f/runs/p6/placement.json", {})}
mov = [r for r in hand if not fixed(r)]
print("movable parts:", len(mov), "| placed: clean-opus", sum(r in sets["clean-opus"] for r in mov), "clean-fable", sum(r in sets["clean-fable"] for r in mov))
def cmp(a, b):
    d = [math.dist(sets[a][r], sets[b][r]) for r in mov if r in sets[a] and r in sets[b]]
    return "median %5.1f mm | within 0.05 mm: %3d | within 1 mm: %3d | within 3 mm: %3d of %d" % (st.median(d), sum(x < 0.05 for x in d), sum(x < 1 for x in d), sum(x < 3 for x in d), len(d))
for a, b in (("clean-opus", "clean-fable"), ("clean-opus", "hand"), ("clean-opus", "teamB"), ("clean-opus", "teamE"), ("clean-fable", "hand"), ("clean-fable", "teamB"), ("clean-fable", "teamE"),
             ("t2-opus", "t2-fable"), ("t2-opus", "hand"), ("t2-fable", "hand"), ("teamB", "hand")):
    print("%-12s vs %-12s %s" % (a, b, cmp(a, b)))
key = ["U401", "U501", "U403", "U503", "Q401", "Q402", "Q501", "Q502", "U404", "L402", "U504", "L502", "R424", "R427", "R524", "R527", "Q101", "Q102", "F102", "RS101", "U101", "U102", "U204", "L201", "U405", "U406", "U402"]
print("\npart        " + "".join("%-18s" % n for n in ("clean-opus", "clean-fable", "teamB", "hand")))
for r in key: print("%-6s      " % r + "".join("%-18s" % ("(%.1f, %.1f)" % sets[n][r]) for n in ("clean-opus", "clean-fable", "teamB", "hand")))

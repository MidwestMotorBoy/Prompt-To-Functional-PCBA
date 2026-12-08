"""compare_placements.py name=board_dump.e.json ...     how far apart are placements, part by part?
Each dump is an edump.py dump of a placed board ('fps' with ref, x, y). Fixed parts (placement rules) are left out.
Prints, for every pair: parts on the same spot (under 0.05 mm), within 1 mm, within 3 mm, and the median distance."""
import json, sys, re, math, os, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__))
rules = json.load(open(os.path.join(HERE, "..", "..", "tools", "layout", "place", "rules", "monolith.json")))
def fixed(r):
    m = re.match(r"[A-Z]+", r); return r in rules["fixed"] or (m and m.group() in rules["fixed_prefix"])
sets = {}
for a in sys.argv[1:]:
    n, p = a.split("=", 1); sets[n] = {f["ref"]: (f["x"], f["y"]) for f in json.load(open(p))["fps"] if not fixed(f["ref"])}
names = list(sets)
print("%-12s %-12s %5s %6s %6s %6s %8s" % ("a", "b", "parts", "same", "<1mm", "<3mm", "median"))
for i, a in enumerate(names):
    for b in names[i + 1:]:
        rs = sorted(set(sets[a]) & set(sets[b])); d = [math.dist(sets[a][r], sets[b][r]) for r in rs]
        print("%-12s %-12s %5d %6d %6d %6d %7.1f mm" % (a, b, len(rs), sum(x < 0.05 for x in d), sum(x < 1 for x in d), sum(x < 3 for x in d), st.median(d)))

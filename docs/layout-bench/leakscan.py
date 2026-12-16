"""leakscan.py <checkout dir> <placement.json or start dump.json>:name ...
Does any text file of a bench checkout hold a spot of a movable part from an earlier placement? For every given
placement ({ref: [x, y, ...]}, or a board dump with 'fps') it looks for the part's x and y, as written with 2 to 4
decimals, within 60 characters of each other in any text file. Fixed parts (rules) are skipped. Exit 1 on a hit."""
import sys, os, re, json
root = sys.argv[1]
# fixed parts: every board pack's placement rules in the checkout (tools/layout/boards/*/place_rules.json)
import glob
rules = dict(fixed=[], fixed_prefix=[])
for f in glob.glob(os.path.join(root, "tools/layout/boards/*/place_rules.json")):
    r = json.load(open(f)); rules["fixed"] += r.get("fixed", []); rules["fixed_prefix"] += r.get("fixed_prefix", [])
def fixed(r):
    m = re.match(r"[A-Z]+", r); return r in rules["fixed"] or (m and m.group() in rules["fixed_prefix"])
spots = {}
for a in sys.argv[2:]:
    path, name = a.rsplit(":", 1); d = json.load(open(path))
    P = {f["ref"]: [f["x"], f["y"]] for f in d["fps"]} if "fps" in d else {r: v for r, v in d.items() if not r.startswith("_")}
    for r, v in P.items():
        if not fixed(r): spots.setdefault((round(float(v[0]), 2), round(float(v[1]), 2)), []).append("%s %s" % (name, r))
def forms(v):
    out = set()
    for nd in (2, 3, 4):
        s = "%.*f" % (nd, v); out.add(s); out.add(s.rstrip("0").rstrip("."))
    return {s for s in out if "." in s and len(s.split(".")[1]) >= 2}
hits = 0; nfiles = 0
for dp, dn, fn in os.walk(root):
    if ".git" in dp.split(os.sep): continue
    for f in fn:
        p = os.path.join(dp, f)
        try: t = open(p, encoding="utf-8").read()
        except Exception: continue
        nfiles += 1
        nums = [(m.start(), m.group()) for m in re.finditer(r"(?<![\d.])\d{2,3}\.\d{2,6}(?![\d])", t)]
        byval = {}
        for pos, s in nums: byval.setdefault(round(float(s), 2), []).append(pos)
        for (x, y), who in spots.items():
            if x in byval and y in byval and any(abs(a - b) < 60 for a in byval[x] for b in byval[y]):
                hits += 1
                if hits <= 25: print("LEAK %s: (%.2f, %.2f) %s" % (os.path.relpath(p, root), x, y, "; ".join(who[:3])))
print("leakscan: %d text files, %d part spots checked, %d hits" % (nfiles, len(spots), hits)); sys.exit(1 if hits else 0)

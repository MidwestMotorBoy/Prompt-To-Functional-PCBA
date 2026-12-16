"""leakscan.py <checkout dir> [--repo=<full repository>] <placement>:name ...
Does any text file of a bench checkout hold a spot of a movable part from an earlier placement? For every given
placement it looks for the part's x and y, as written with 2 to 4 decimals, within 60 characters of each other in any
text file, or as a pair "x y" with at most one decimal each (not both whole numbers). Fixed parts (the placement rules of every pack in the checkout, and in --repo) are skipped. Exit 1 on a hit.
A placement is a placement.json ({ref: [x, y, ...]}), a board dump with 'fps', a .kicad_pcb (footprint origins) or a
moves.txt (its absolute 'REF x y' lines). --repo=<dir> adds every earlier placement that repository holds: each pack's
examples/*/moves.txt and every designs/*/layout*/*.kicad_pcb (and moves.txt) there; give a scratch run's
placement.json or moves.txt by hand."""
import sys, os, re, json, glob
args = [a for a in sys.argv[1:] if not a.startswith("--")]; opts = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
root = args[0]; srcs = args[1:]
if opts.get("repo"):
    R0 = opts["repo"]
    for f in sorted(glob.glob(os.path.join(R0, "tools/layout/boards/*/examples/*/moves.txt"))):
        srcs.append("%s:%s" % (f, os.path.relpath(f, R0)))
    for f in sorted(glob.glob(os.path.join(R0, "designs/*/layout*/*.kicad_pcb")) + glob.glob(os.path.join(R0, "designs/*/layout*/moves.txt"))):
        srcs.append("%s:%s" % (f, os.path.relpath(f, R0)))
# fixed parts: every board pack's placement rules in the checkout (tools/layout/boards/*/place_rules.json) and the repo
rules = dict(fixed=[], fixed_prefix=[])
for f in glob.glob(os.path.join(root, "tools/layout/boards/*/place_rules.json")) + (glob.glob(os.path.join(opts["repo"], "tools/layout/boards/*/place_rules.json")) if opts.get("repo") else []):
    r = json.load(open(f)); rules["fixed"] += r.get("fixed", []); rules["fixed_prefix"] += r.get("fixed_prefix", [])
def fixed(r):
    m = re.match(r"[A-Z]+", r); return r in rules["fixed"] or (m and m.group() in rules["fixed_prefix"])
def load(path):
    if path.endswith(".kicad_pcb"):
        t = open(path, encoding="utf-8").read(); P = {}
        for blk in re.split(r"\n\s*\(footprint ", t)[1:]:
            m = re.search(r"\(at ([-\d.]+) ([-\d.]+)", blk); n = re.search(r'\(property "Reference" "([^"]+)"', blk)
            if m and n: P[n.group(1)] = [float(m.group(1)), float(m.group(2))]
        return P
    if path.endswith(".txt"):
        P = {}
        for l in open(path):
            m = re.match(r"\s*([A-Z]+\d+)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)(\s|$)", l)
            if m: P[m.group(1)] = [float(m.group(2)), float(m.group(3))]
        return P
    d = json.load(open(path))
    return {f["ref"]: [f["x"], f["y"]] for f in d["fps"]} if "fps" in d else {r: v for r, v in d.items() if not r.startswith("_")}
spots = {}; nsrc = 0
for a in srcs:
    path, name = a.rsplit(":", 1); P = load(path); nsrc += 1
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
        # spots written with fewer decimals (a hand placement's "C21 145 105.2"): both numbers as a pair, at most one
        # decimal each, one after the other within 12 characters (x then y), so plain numbers elsewhere do not match
        pairs = set()
        for m in re.finditer(r"(?<![\d.])(\d{2,3}(?:\.\d)?)(?![\d.])[^\d\n]{1,10}?(?<![\d.])(\d{2,3}(?:\.\d)?)(?![\d.])", t):
            pairs.add((round(float(m.group(1)), 2), round(float(m.group(2)), 2)))
        for (x, y), who in spots.items():
            if (x, y) in pairs and (x != int(x) or y != int(y)) or x in byval and y in byval and any(abs(a - b) < 60 for a in byval[x] for b in byval[y]):
                hits += 1
                if hits <= 25: print("LEAK %s: (%.2f, %.2f) %s" % (os.path.relpath(p, root), x, y, "; ".join(who[:3])))
print("leakscan: %d text files, %d placements, %d part spots checked, %d hits" % (nfiles, nsrc, len(spots), hits)); sys.exit(1 if hits else 0)

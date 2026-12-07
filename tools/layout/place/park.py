"""park.py <base dump.json> <out placement.json> [--gap=0.6] [--x=<mm east of the outline, default 6>]
Clean start: takes every part that is not mechanically fixed (rules fixed / fixed_prefix) off the board and parks it
east of the outline, turned back to 0 degrees, one column group per block (hundreds digit of the ref), sorted by
kind and number. Writes a placement file for place/apply.py. The parked board is a board pack's start board: a
placement then names every movable part once, and nothing of an earlier placement is left to lean on."""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plib
a = [x for x in sys.argv[1:] if not x.startswith("--")]; opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
d = json.load(open(a[0])); B = plib.Board(d); gap = float(opt.get("gap", 0.6))
rot0 = {f["ref"]: int(round(f.get("rot", 0))) % 360 for f in d["fps"]}
mov = [r for r in B.fp if not B.fixed(r)]
odd = [r for r in mov if rot0[r] % 90]
if odd: sys.exit("parts not at a multiple of 90 degrees: %s" % odd)
key = lambda r: (re.match(r"[A-Z]+", r).group(), int(re.search(r"\d+", r).group()))
groups = {}
for r in mov: groups.setdefault(re.search(r"\d", r).group(), []).append(r)
x = B.box[2] + float(opt.get("x", 6)); P = {}; H = B.box[3] - B.box[1]
for g in sorted(groups):
    y = B.box[1]; colw = 0; x0 = x
    for r in sorted(groups[g], key=key):
        c = B.fp[r]["court"]; s = max(c[2] - c[0], c[3] - c[1]) + gap          # a square cell: any turn fits
        if y + s > B.box[1] + H: x0 += colw + gap; y = B.box[1]; colw = 0
        q = rot0[r] % 360; B.P[r] = [0.0, 0.0, q, B.fp[r]["side0"]]; cc = B.court(r)   # courtyard about the origin after the turn
        P[r] = [round(x0 + s / 2 - (cc[0] + cc[2]) / 2, 3), round(y + s / 2 - (cc[1] + cc[3]) / 2, 3), q]
        y += s; colw = max(colw, s)
    x = x0 + colw + 3.0
json.dump(P, open(a[1], "w"), indent=0)
print("parked %d parts in %d groups, x %.1f .. %.1f; %d fixed parts stay" % (len(P), len(groups), B.box[2] + float(opt.get("x", 6)), x, len(B.fp) - len(P)))

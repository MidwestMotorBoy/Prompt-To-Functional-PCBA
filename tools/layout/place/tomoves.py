"""tomoves.py <placement.json> <out moves.txt> [title]
A placement file as plain absolute moves ('REF x y [rN] [B]'), sorted by block and ref: the way to carry a placement
from one start board to another (fromboard.py against the new start board first)."""
import sys, json, re
P = {r: v for r, v in json.load(open(sys.argv[1])).items() if not r.startswith("_")}
key = lambda r: (re.search(r"\d", r).group(), re.match(r"[A-Z]+", r).group(), int(re.search(r"\d+", r).group()))
out = ["# %s" % (sys.argv[3] if len(sys.argv) > 3 else "absolute moves"), "# %d parts; REF x y [rN] [B]" % len(P)]
for r in sorted(P, key=key):
    v = P[r]; out.append("%s %s %s%s%s" % (r, ("%.4f" % v[0]).rstrip("0").rstrip("."), ("%.4f" % v[1]).rstrip("0").rstrip("."),
                                         " r%d" % v[2] if int(v[2]) % 360 else "", " " + str(v[3])[:1] if len(v) > 3 and v[3] else ""))
open(sys.argv[2], "w").write("\n".join(out) + "\n"); print("%s: %d moves" % (sys.argv[2], len(P)))

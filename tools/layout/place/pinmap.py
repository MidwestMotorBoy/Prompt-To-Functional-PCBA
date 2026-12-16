"""pinmap.py <base dump.json> [--p placement.json] REF [REF...]
Which pad of a part is on which side, with nets, in the part's orientation on the given placement (default: the
template). Run it for every chip before placing anything around it: the side a pin is on is the side its part goes.
Sides: N = up in the pictures (smaller y), S = down, W = left, E = right. 'centre' = exposed pads.
Net names of a hierarchy are shortened by plib.short_net: '/USB Port 1/VBUS' -> 'P1:VBUS'."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plib
from pcheck import pad_side

def short(n):
    return plib.short_net(n) if (n or "").startswith("/") or "/" in (n or "") else (n or "nc")

def pinmap(B, r):
    c = B.court(r); ps = B.pads(r); x, y, a, s = B.P[r]
    out = ["%s (%s) origin (%.3f, %.3f) turn %d side %s, courtyard %.2f x %.2f mm at %s, %s" % (
        r, B.value(r), x, y, a, s, c[2] - c[0], c[3] - c[1], [round(v, 2) for v in c], B.block(r))]
    sd = pad_side(B, r, ps); groups = {k: [] for k in "NESWC"}
    for i, p in enumerate(ps): groups[sd[i]].append(p)
    key = {"N": lambda p: p["x"], "S": lambda p: p["x"], "E": lambda p: p["y"], "W": lambda p: p["y"]}
    for k in "NESW":
        if groups[k]:
            out.append("  %s side (%s): %s" % (k, "left to right" if k in "NS" else "top to bottom",
                       ", ".join("%s=%s" % (p["num"], short(p["net"])) for p in sorted(groups[k], key=key[k]))))
    if groups["C"]:
        out.append("  centre: " + ", ".join(sorted({"%s=%s" % (p["num"], short(p["net"])) for p in groups["C"]})))
    return "\n".join(out)

if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2: sys.exit(__doc__)
    B = plib.Board(a[0], netlist=os.environ.get("BOARD_NETLIST")); a = a[1:]
    if a and a[0] in ("--p", "-p"):
        if os.path.exists(a[1]): B.set(json.load(open(a[1])))
        a = a[2:]
    for r in a:
        for x in B.refs(r): print(pinmap(B, x))

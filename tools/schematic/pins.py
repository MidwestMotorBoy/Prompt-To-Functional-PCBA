"""pins.py <design dir> [ref ...]: where the pins of each part's symbol sit, in page units from the symbol's origin (y down, rotation 0).
Run it before you choose coordinates. Without refs: every part of 3 pins or more, one line per symbol."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); D = os.path.abspath(sys.argv[1]); os.environ["SYMBOL_DIRS"] += os.pathsep + D + "/symbols"
from board import U, Netlist, symlib
nl = Netlist(D + "/out/netlist.json"); seen = {}
for r, c in nl.comps.items():
    if sys.argv[2:] and r not in sys.argv[2:]: continue
    seen.setdefault(c["lib"], []).append(r)
for lib, refs in seen.items():
    ps = symlib.pins(*lib.split(":"))
    if len(ps) < 3 and not sys.argv[2:]: continue
    print(f"{lib}  {' '.join(refs)}")
    for p in sorted(ps, key=lambda p: (p["unit"], p["x"], -p["y"])):
        nets = {nl.pin.get((r, p["num"]), "NC") for r in refs} if len(refs) < 4 else {"..."}
        print(f"  u{p['unit']} pin {p['num']:>4} {p['name']:<12} at {p['x'] / U:6.1f},{-p['y'] / U:6.1f} {'hidden ' if p['hidden'] else ''}{' '.join(sorted(nets))}")

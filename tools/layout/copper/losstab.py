#!/usr/bin/env python3
"""losstab.py <run dir> [board]     copper loss per power net of <run>/<board>.dc.json (default cu), largest first,
beside the lowest loss a bench board reached on that kind of net (LOSS_REF of the board pack: "NAME=W ...", NAME =
the net's last name part) and the terminal that carries most of it. A net more than LOSS_OVER (0.02 W) over its
reference is marked: that copper is long or narrow because the parts it joins sit far apart or have other parts
between them, which is a placement matter (the planner cannot shorten it). Same idea as the per-loop table of
`layout.sh hot`. Printed by `layout.sh place` and by `layout.sh loss <run> [board]`."""
import sys, os, json
R = sys.argv[1]; b = sys.argv[2] if len(sys.argv) > 2 else "cu"
f = os.path.join(R, b + ".dc.json")
if not os.path.exists(f): sys.exit("no %s (run layout.sh place first)" % f)
dc = json.load(open(f)); ref = dict(kv.split("=") for kv in os.environ.get("LOSS_REF", "").split())
over = float(os.environ.get("LOSS_OVER", 0.02)); rows = []
for net, v in dc.items():
    T = [t for t in v.get("terminals", []) if t.get("loss_W")]
    if not T: continue
    l = sum(t["loss_W"] for t in T); w = max(T, key=lambda t: t["loss_W"]); k = net.split("/")[-1]
    rows.append((l, net, k, w))
rows.sort(key=lambda r: -r[0]); tot = sum(r[0] for r in rows); gain = 0.0; work = []
print("LOSS %s: W per power net | best bench board | largest terminal (mohm from the net's source)" % b)
for l, net, k, w in rows:
    r = float(ref[k]) if k in ref else None; mark = ""
    if r is not None and l > r + over: mark = "  <- %.3f over the best" % (l - r); gain += l - r; work.append(net.lstrip("/"))
    print("  %-26s %.3f | %s | %s %.2f mohm%s" % (net.lstrip("/")[-26:], l, "%.3f" % r if r is not None else "  -  ", w["ref"], w.get("R_mohm") or 0, mark))
print("LOSS sum %.3f W over %d nets%s" % (tot, len(rows), "; %.3f W of it is over the best on %d nets: the parts those nets join are far apart or walled off (placement)" % (gain, len(work)) if work else ""))

"""losscmp.py <run dir> <board name>     where the loss of a routed board differs from the copper plan (cu.dc.json):
nets that were whole in the plan (the difference is copper the routing took away: tracks and via holes in the
sheets) apart from nets that were open in the plan and carried nothing there (their plan loss is 0 until the router joins them:
the join's own loss, no cut). Prints one LOSS line; the first figure is the one to hold against the routing target."""
import json, sys, os
d, name = sys.argv[1], sys.argv[2]
try:
    cu = json.load(open(os.path.join(d, "cu.dc.json"))); rt = json.load(open(os.path.join(d, name + ".dc.json")))
except Exception as e:
    print("LOSS %s: no comparison (%s)" % (name, e)); sys.exit(0)
cu = cu.get("nets", cu); rt = rt.get("nets", rt)
w = lambda v: v.get("loss_W", 0.0) if isinstance(v, dict) else 0.0
short = lambda n: n.replace("/USB Port ", "P").replace("/Cells and Gauge/", "").lstrip("/")
cut, joined = [], []
for n in sorted(set(cu) | set(rt)):
    a, b = cu.get(n, {}), rt.get(n, {})
    if not isinstance(a, dict) and not isinstance(b, dict): continue
    dl = w(b) - w(a)
    (joined if isinstance(a, dict) and a.get("open") and w(a) < 0.01 else cut).append((dl, short(n)))
fmt = lambda L: ", ".join("%s %+.3f" % (n, v) for v, n in sorted(L, reverse=True)[:4] if abs(v) >= 0.004) or "none over 0.004"
print("LOSS %s against the plan: %+.3f W taken out of planned copper by tracks and via holes (%s); %+.3f W in nets the plan left open and the router joined (%s)"
      % (name, sum(v for v, n in cut), fmt(cut), sum(v for v, n in joined), fmt(joined)))

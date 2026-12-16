#!/usr/bin/env python3
"""losstab.py <run dir> [board]     copper loss per power net of <run>/<board>.dc.json (default cu), largest first,
beside the lowest loss a bench board reached on that kind of net (LOSS_REF of the board pack: "NAME=W ...", NAME =
the net's last name part) and the terminal that carries most of it. A net more than LOSS_OVER (0.02 W) over its
reference is marked: that copper is long or narrow because the parts it joins sit far apart or have other parts
between them, which is a placement matter (the planner cannot shorten it). Same idea as the per-loop table of
`layout.sh hot`. Printed by `layout.sh place` and by `layout.sh loss <run> [board]`.
Last, one `WARN POWEROPEN` line per power net the copper leaves open (dc.json `open`), other than the nets the
board pack lists in POWER_OPEN_OK (short names; default the pack's SOFTNETS, its plane nets; Monolith sets GND and
3V3, which land on their planes by via in the route): the open part's pads, the source's pads and the island the part sits on. On the planned board (cu) such a
net is hand-copper work before routing: left open, the router closes it with a signal-width track (tenth bench
run: CELL_N between RS101 and J108, 10 A through 0.15 mm, +0.23 W)."""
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
if not ref: print("  (no bench reference for this board: LOSS_REF is not set in its pack, so the middle column is empty; the grade scores the sum, see its rubric's ref_W)")
for l, net, k, w in rows:
    r = float(ref[k]) if k in ref else None; mark = ""
    if r is not None and l > r + over: mark = "  <- %.3f over the best" % (l - r); gain += l - r; work.append(net.lstrip("/"))
    print("  %-26s %.3f | %s | %s %.2f mohm%s" % (net.lstrip("/")[-26:], l, "%.3f" % r if r is not None else "  -  ", w["ref"], w.get("R_mohm") or 0, mark))
print("LOSS sum %.3f W over %d nets%s" % (tot, len(rows), "; %.3f W of it is over the best on %d nets: the parts those nets join are far apart or walled off (placement)" % (gain, len(work)) if work else ""))

# ---- power nets left open (see the docstring)
ok = set(os.environ.get("POWER_OPEN_OK", os.environ.get("LAYOUT_SOFTNETS", "GND").replace(",", " ")).split()); pads = {}   # board pack; default its plane nets
try:
    for p in json.load(open(os.path.join(R, b + ".json")))["pads"]: pads.setdefault((p["ref"], p["net"]), []).append(p)
except Exception: pass
def where(ref, net):
    ps = pads.get((ref, net), [])
    return "%s pad%s %s" % (ref, "s" if len(ps) > 1 else "", ", ".join("%s at %.2f,%.2f" % (p["num"], p["x"], p["y"]) for p in ps[:4]) + (" (+%d more)" % (len(ps) - 4) if len(ps) > 4 else "")) if ps else ref
nopen = 0
for net, v in dc.items():
    if not isinstance(v, dict) or not v.get("open") or net.split("/")[-1] in ok: continue
    for t in v.get("terminals", []):
        if not t.get("open"): continue
        nopen += 1; why = t.get("why", ""); isl = why.split("its island: ")[1] if "its island: " in why else ""
        print("WARN POWEROPEN %s: %s (%g A) has no copper path to %s%s" % (net.lstrip("/"), where(t["ref"], net), t.get("current_a") or 0,
              where(v.get("source", "?"), net), ("; it sits on the island " + isl[:90]) if isl else ""))
if nopen and b == "cu":
    print("  -> a power net the planner left open: join it with hand copper in copper.txt (a box or zone on a layer with room, or a wide track, pad or via "
          "centre to pad or via centre), run place again and see the line gone BEFORE routing. Left open, the router joins it with one signal-width track.")
elif nopen:
    print("  -> a power path is open on this board: the gate fails on it (power_opens)")

# ---- pours that filled nothing: KiCad drops a pour piece no pad, via or track of its net touches, and the plane of
# that layer fills the spot instead (twelfth bench runs: hand In3 / B.Cu boxes whose anchor via had moved, 2.5-7.7 mm2)
try:
    from shapely.geometry import Polygon
    E = json.load(open(os.path.join(R, b + ".e.json")))
    for z in E.get("zones", []):
        if z.get("fill") or z.get("name", "").startswith("plane"): continue
        for p in z.get("outline", []):
            g = Polygon(p["ring"], p.get("holes", [])).buffer(0)
            if g.area < float(os.environ.get("EMPTYZONE_MM2", 1.0)): continue
            c = g.centroid
            print("WARN EMPTYZONE %s %s: a %.1f mm2 pour round %.2f,%.2f filled nothing: no pad, via or track of its net touches it, "
                  "so KiCad dropped it (the layer's plane fills the spot). Tie it to its net (a via or track end inside it), or drop the zone or box line in copper.txt if it is yours"
                  % (z["net"].lstrip("/"), z["layer"], g.area, c.x, c.y))
except Exception as ex:
    print("(empty-pour check skipped: %s)" % ex)

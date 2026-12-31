"""hvlinks.py <board.kicad_pcb>   (python with pcbnew, KiCad 10; rebuild.sh runs it in Docker)
Takes out one via or one track of net HV at a time and looks what loses the output (pads of C208): the fault of review
finding L1. Fails when one break takes the feedback (R209) together with the over-voltage sensor (D202), the sensor without
the monitor (R401), or the bleeder (R213) together with the warning light (R215); also when a layer change has one via only."""
import sys, itertools, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); NAME = "HV"; LAY = [l for l in b.GetEnabledLayers().CuStack()]
items = [t for t in b.GetTracks() if t.GetNetname() == NAME]; pads = [p for p in b.GetPads() if p.GetNetname() == NAME]
fills = [(z.GetLayer(), i, z.GetFilledPolysList(z.GetLayer())) for z in b.Zones() if z.GetNetname() == NAME for i in [z.GetFirstLayer()] if z.GetFilledPolysList(z.GetLayer()).OutlineCount()]
nodes = [("item", t) for t in items] + [("pad", p) for p in pads]
zones = []
for ly, _, ps in fills:
    for k in range(ps.OutlineCount()):
        q = pcbnew.SHAPE_POLY_SET(); q.AddOutline(ps.Outline(k)); zones.append((ly, q))
def shape(n, ly): return n[1].GetEffectiveShape(ly) if n[1].IsOnLayer(ly) else None
N = nodes + [("zone", z) for z in zones]; E = set()
def touch(a, c):
    for ly in LAY:
        if a[0] == "zone" and a[1][0] != ly or c[0] == "zone" and c[1][0] != ly: continue
        sa = a[1][1] if a[0] == "zone" else shape(a, ly); sc = c[1][1] if c[0] == "zone" else shape(c, ly)
        if sa is None or sc is None: continue
        if sa.Collide(sc, 1000): return True
    return False
for i, j in itertools.combinations(range(len(N)), 2):
    if touch(N[i], N[j]): E.add((i, j))
WATCH = {"feedback": "R209", "over-voltage": "D202", "monitor": "R401", "bleeder": "R213", "light": "R215", "terminal": "J301"}
idx = {p.GetParentFootprint().GetReference(): i for i, n in enumerate(N) if n[0] == "pad" for p in [n[1]]}
def reach(skip):
    seen = {idx["C208"]}; st = list(seen)
    while st:
        u = st.pop()
        for a, c in E:
            v = c if a == u else a if c == u else None
            if v is not None and v != skip and v not in seen: seen.add(v); st.append(v)
    return seen
lost0 = [k for k, r in WATCH.items() if idx[r] not in reach(-1)]; bad = 0
if lost0: print("OPEN with nothing removed:", lost0); bad = 1
for i, n in enumerate(N):
    if n[0] != "item": continue
    s = reach(i); lost = {k for k, r in WATCH.items() if idx[r] not in s}; t = n[1]; p = t.GetPosition()
    if not lost: continue
    f = {"feedback", "over-voltage"} <= lost or {"bleeder", "light"} <= lost or ("over-voltage" in lost and "monitor" not in lost) or t.GetClass() == "PCB_VIA"
    bad |= f; print("BAD " if f else "ok  ", t.GetClass(), f"({pcbnew.ToMM(p.x):.2f},{pcbnew.ToMM(p.y):.2f})", b.GetLayerName(t.GetLayer()) if t.GetClass() != "PCB_VIA" else "", "-> loses", sorted(lost))
print("HV links:", "FAIL" if bad else "pass", f"({len(items)} tracks and vias, one removed at a time)"); sys.exit(bad)

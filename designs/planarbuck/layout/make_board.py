"""make_board.py: the whole planarbuck layout as code. Run by make_board.sh inside KiCad's python (needs pcbnew).
Coordinates are millimetres from the centre of U1; the core's centre is at (4.2, 13.0)."""
import sys, json, pcbnew
OX, OY = 126.0, 110.5
PLACE = {"U1": (0, 0, 270), "L1": (4.2, 13.0, 0), "C2": (-2.9, 1.1, 270), "C3": (2.9, 1.1, 270), "C4": (-7.0, 0.6, 270), "C5": (6.3, 0.6, 270),
         "R1": (3.0, -1.3, 270), "C7": (4.3, -1.1, 270), "C6": (0.175, -3.6, 180), "C8": (3.4, -3.6, 0), "R2": (-4.1, -1.15, 180),
         "R7": (-2.6, -3.985, 90), "R6": (-4.2, -3.985, 270), "C9": (-5.8, -3.985, 270), "R8": (-7.4, -3.985, 90),
         "J1": (-25.3, -1.7, 270), "F1": (-12.6, -1.7, 0), "D1": (-15.2, 10.25, 270), "C1": (-9.0, 8.2, 270), "J3": (-12.0, -8.6, 90),
         "R4": (-12.0, -5.3, 270), "R3": (-13.7, -5.3, 90), "R5": (-3.5, -8.6, 180), "C10": (9.3, 0.75, 90), "C11": (12.55, 0.75, 90), "C12": (15.8, 0.75, 90),
         "J2": (27.3, 5.3, 90), "R9": (15.2, -5.0, 0), "D2": (18.6, -5.0, 180), "TP1": (-3.15, 4.4, 0)}
EDGE = (-30, -13.0, 32, 35.0); HOLES = {"H1": (-26.6, -9.6), "H2": (28.6, -9.6), "H3": (-26.6, 31.6), "H4": (28.6, 31.6)}   # larger than the parts need: the area is U1's heat sink

if sys.argv[1] == "mech":
    r = lambda p: [round(OX + p[0], 4), round(OY + p[1], 4), *p[2:]]
    json.dump({"_doc": "written by layout/make_board.py", "outline": [EDGE[0] + OX, EDGE[1] + OY, EDGE[2] + OX, EDGE[3] + OY], "hole_fp": "MountingHole:MountingHole_2.7mm_M2.5",
               "holes": {k: r(v) for k, v in HOLES.items()}, "fixed": {k: r(v) for k, v in PLACE.items()}}, open(sys.argv[2], "w"), indent=1); sys.exit()

b = pcbnew.LoadBoard(sys.argv[2])
if sys.argv[1] == "thermal":
    # analysis copy only: the winding is footprint copper with no net, which the heat model skips. Redraw it as filled zones.
    l1 = b.FindFootprintByReference("L1"); own = {"F.Cu": "SW", "In1.Cu": "W2", "In2.Cu": "W2", "B.Cu": "W3"}
    for z in list(l1.Zones()): l1.Remove(z)
    for n in ("W2", "W3"): b.Add(pcbnew.NETINFO_ITEM(b, n))
    for g in list(l1.GraphicalItems()):
        if g.GetLayerName() not in own and b.GetStandardLayerName(g.GetLayer()) not in own: continue
        ln = b.GetStandardLayerName(g.GetLayer()); z = pcbnew.ZONE(b); z.SetLayer(g.GetLayer()); z.SetNet(b.FindNet(own[ln])); z.SetAssignedPriority(9)
        ps = g.GetPolyShape(); o = z.Outline(); o.NewOutline(); q = ps.Outline(0)
        for i in range(q.PointCount()): o.Append(q.CPoint(i))
        z.SetLocalClearance(pcbnew.FromMM(0.1)); z.SetMinThickness(pcbnew.FromMM(0.1)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); b.Add(z); l1.Remove(g)
    for d in l1.Pads():
        if d.GetNumber() in "34": d.SetNet(b.FindNet("W2"))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[3], b); sys.exit()
mm = pcbnew.FromMM; V = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
net = lambda n: b.FindNet(n); L = {n: b.GetLayerID(n) for n in ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")}
def track(n, pts, w, layer="F.Cu"):
    for p, q in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*p)); t.SetEnd(V(*q)); t.SetWidth(mm(w)); t.SetLayer(L[layer]); t.SetNet(net(n)); b.Add(t)
def via(n, *pts, d=0.5, h=0.3):
    for p in pts:
        v = pcbnew.PCB_VIA(b); v.SetPosition(V(*p)); v.SetWidth(mm(d)); v.SetDrill(mm(h)); v.SetNet(net(n)); b.Add(v)
def zone(n, layers, pts, pri, clear=0.25, solid=False):
    z = pcbnew.ZONE(b); s = pcbnew.LSET()
    for l in layers: s.AddLayer(L[l])
    z.SetLayerSet(s); o = z.Outline(); o.NewOutline()
    for p in pts: o.Append(V(*p))
    z.SetNet(net(n)); z.SetAssignedPriority(pri); z.SetLocalClearance(mm(clear)); z.SetMinThickness(mm(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THT_THERMAL)
    z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(1.0)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); b.Add(z); return z
box = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

e = 0.35; whole = box(EDGE[0] + e, EDGE[1] + e, EDGE[2] - e, EDGE[3] - e)
zone("GND", ["F.Cu"], whole, 0); zone("GND", ["In1.Cu"], whole, 0); zone("GND", ["In2.Cu"], whole, 0); zone("GND", ["B.Cu"], whole, 0)
# input: terminal, fuse, bulk, both chip inputs; a strap on In2 joins the two sides under the chip
zone("VIN_CONN", ["F.Cu"], [(-28.0, -4.2), (-17.0, -4.2), (-17.0, -2.8), (-13.0, -2.8), (-13.0, -0.5), (-17.0, -0.5), (-17.0, 0.6), (-28.0, 0.6)], 4)
zone("VIN", ["F.Cu"], [(-14.1, -5.3), (-12.9, -5.3), (-12.9, -3.9), (-9.4, -3.9), (-9.4, -1.9), (-5.4, -1.9), (-5.4, 0.15), (-1.0, 0.15), (-1.0, 0.78), (-2.3, 0.78), (-2.3, 1.05), (-5.4, 1.05), (-7.9, 1.2), (-7.9, 7.4), (-13.0, 7.4), (-13.0, 9.3), (-16.6, 9.3), (-16.6, 6.2), (-12.3, 6.2), (-12.3, -3.05), (-14.1, -3.05)], 4)
zone("VIN", ["F.Cu"], [(1.0, 0.27), (5.2, 0.27), (5.2, -1.7), (7.4, -1.7), (7.4, 0.9), (5.2, 0.9), (5.2, 1.05), (2.3, 1.05), (2.3, 0.78), (1.0, 0.78)], 4)
zone("VIN", ["In2.Cu"], box(-9.0, -0.7, 7.4, 1.6), 4)
zone("SW", ["F.Cu"], [(-0.6, 0.0), (0.6, 0.0), (0.6, 2.6), (1.8, 3.2), (1.8, 5.0), (-3.8, 5.0), (-3.8, 3.75), (-1.8, 3.4), (-0.6, 2.6)], 5, solid=True)
out = [(6.55, 3.05), (8.0, 1.5), (18.5, 1.5), (18.5, 2.35), (29.6, 2.35), (29.6, 8.2), (14.0, 9.5), (11.4, 9.5), (11.4, 6.0), (6.55, 6.0)]
zone("3V3", ["F.Cu"], out, 4); zone("3V3", ["In2.Cu", "B.Cu"], [(6.55, 3.4), (29.6, 3.4)] + out[5:], 4)
# chip signals
track("SW", [(0, -0.05), (0.3, -0.125), (3.6, -0.125), (4.1, -0.325)], 0.3)
track("RBOOT", [(1.7, -0.625), (2.4, -0.625), (3.0, -0.79)], 0.25)
track("BOOT", [(1.7, -1.125), (2.3, -1.125), (2.55, -1.6), (3.0, -1.81), (4.3, -1.88)], 0.25)
track("VCC", [(0.525, -1.9), (0.525, -2.6), (0.95, -3.2), (0.95, -3.6)], 0.3)
track("GND", [(0, -1.9), (0, -2.6), (-0.6, -3.3), (-0.6, -3.6)], 0.25)
track("FB", [(-0.525, -1.9), (-0.525, -2.3), (-1.275, -3.05), (-2.6, -3.2), (-5.8, -3.2)], 0.2)
track("PGOOD", [(-1.6, -1.88), (-2.5, -1.88)], 0.2); track("RT", [(-1.7, -1.125), (-3.3, -1.15)], 0.2); track("EN", [(-1.7, -0.625), (-2.1, -0.5), (-2.4, -0.4)], 0.2)
track("FF", [(-5.8, -4.76), (-7.4, -4.76)], 0.25)
via("PGOOD", (-2.5, -1.88)); via("EN", (-2.4, -0.4))
track("PGOOD", [(-2.5, -1.88), (-6.92, -6.3), (-6.92, -8.6)], 0.2, "B.Cu"); track("EN", [(-2.4, -0.4), (-3.2, -1.2), (-8.2, -1.2), (-12.0, -5.0), (-12.0, -8.6)], 0.2, "B.Cu")
track("PGOOD", [(-6.92, -8.6), (-4.3, -8.6)], 0.25); track("EN", [(-12.0, -8.6), (-12.0, -6.1), (-13.7, -6.1)], 0.25)
# 3V3 back to BIAS, the divider, the pull-up and the LED on In2
track("3V3", [(1.6, -1.95), (1.75, -2.6), (2.6, -3.55)], 0.3); via("3V3", (1.75, -2.6), (-4.2, -5.4), (-8.35, -3.05), (-2.0, -7.9), (13.6, -5.0))
track("3V3", [(-4.2, -4.76), (-4.2, -5.4)], 0.25); track("3V3", [(-7.4, -3.2), (-8.35, -3.05)], 0.25); track("3V3", [(-2.7, -8.6), (-2.0, -7.9)], 0.25); track("3V3", [(14.4, -5.0), (13.6, -5.0)], 0.25)
track("LED_A", [(16.0, -5.0), (17.8, -5.0)], 0.25)
track("3V3", [(10.95, 4.5), (10.95, -5.0), (10.05, -5.9), (-4.2, -5.9), (-6.0, -5.9), (-8.35, -3.55), (-8.35, -3.05)], 0.4, "In2.Cu"); track("3V3", [(10.95, -5.0), (13.6, -5.0)], 0.3, "In2.Cu")
track("3V3", [(1.75, -2.6), (1.75, -5.9)], 0.3, "In2.Cu"); track("3V3", [(-4.2, -5.4), (-4.2, -5.9)], 0.3, "In2.Cu"); track("3V3", [(-2.0, -7.9), (-2.0, -5.9)], 0.3, "In2.Cu")
# power vias: both VIN sides to the strap, ground beside every switching capacitor, output layers together
via("VIN", (-4.1, 0.55), (-4.9, 0.55), (-8.4, 0.2), (-8.4, 0.9), (4.1, 0.67), (4.9, 0.67), (5.7, 0.4), (6.6, 0.4))
via("GND", *[(s * x, y) for s in (-1, 1) for x, y in ((3.7, 1.8), (3.7, 2.5), (2.9, 2.35), (2.2, 2.45), (4.5, 1.8), (4.5, 2.5))], (-0.6, -4.5), (0.1, -4.5), (-1.3, -3.9), (5.2, -3.6), (-2.6, -5.2), (-5.35, -1.95),
    *[(x + d, -1.85) for x in (9.3, 12.55, 15.8) for d in (-0.9, 0, 0.9)])
via("3V3", *[(x, y) for x in (12.1, 13.0, 13.9, 14.8, 15.7) for y in (5.4, 6.3, 7.2)])
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())

# ground stitching: a via wherever all four ground fills have room for one, on a 2.5 mm grid
gz = {z.GetFirstLayer(): z for z in b.Zones() if z.GetNetname() == "GND"}
def clear(p, r=0.45):
    import math
    for k in range(9):
        q = p if k == 8 else pcbnew.VECTOR2I(p.x + mm(r * math.cos(k * math.pi / 4)), p.y + mm(r * math.sin(k * math.pi / 4)))
        for l, z in gz.items():
            if not z.GetFilledPolysList(l).Contains(q): return False
    for f in b.GetFootprints():
        for d in f.Pads():
            if d.GetBoundingBox().GetInflated(mm(0.45)).Contains(p): return False
    return all((t.GetPosition() - p).EuclideanNorm() > mm(0.9) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T)
new = 0; y = EDGE[1] + 1.2
while y < EDGE[3] - 1:
    x = EDGE[0] + 1.2
    while x < EDGE[2] - 1:
        if clear(V(x, y)): via("GND", (x, y)); new += 1
        x += 2.5
    y += 2.5
def text(s, x, y, h=1.0, layer=pcbnew.F_SilkS, just=0):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(V(x, y)); t.SetLayer(layer); t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(0.15)); t.SetMirrored(layer == pcbnew.B_SilkS); b.Add(t)
text("+", -18.7, -1.7, 1.2); text("8-18V IN", -24.4, -5.6); text("GND", -18.0, 3.4, 0.9); text("3.3V 6A", 25.5, 9.4); text("GND", 20.2, 0.2, 0.9); text("+", 20.6, 5.3, 1.2)
text("EN", -14.6, -8.6, 0.9); text("GND", -9.46, -6.35, 0.8); text("PG", -6.4, -6.35, 0.8); text("SW", -5.0, 4.4, 0.8)
text("PLANAR BUCK 2.1MHz", -15.0, 20.0, 1.2); text("E14/3.5/5/R-3F4-A100-P", -15.0, 22.5, 0.9); text("PLT14/5/1.5/S-3F4 below", -15.0, 24.3, 0.9)
text("Plate PLT14/5/1.5/S-3F4 this side", 4.2, 20.9, 0.8, pcbnew.B_SilkS)
# reference texts: the first free spot round each part, clear of pads, other parts' outlines and other texts
bb = lambda i: i.GetBoundingBox()
pads = [bb(d) for f in b.GetFootprints() for d in f.Pads()]; busy = [bb(d) for d in b.GetDrawings() if d.GetClass() == "PCB_TEXT"]
cut = [bb(g) for f in b.GetFootprints() for g in f.GraphicalItems() if g.GetLayer() == pcbnew.Edge_Cuts]
body = {f.GetReference(): (f.GetCourtyard(pcbnew.F_CrtYd).BBox() if f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else bb(f)) for f in b.GetFootprints()}
edge = pcbnew.BOX2I(V(EDGE[0] + .4, EDGE[1] + .4), pcbnew.VECTOR2I(mm(EDGE[2] - EDGE[0] - .8), mm(EDGE[3] - EDGE[1] - .8))); lost = []
for f in sorted(b.GetFootprints(), key=lambda f: body[f.GetReference()].GetWidth()):
    r = f.GetReference(); t = f.Reference()
    if r[0] == "H": continue
    t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); t.SetTextThickness(mm(0.15)); t.SetKeepUpright(False); c = body[r]; ok = False
    for ring in (0.55, 0.8, 1.2, 1.8, 2.6):
        for ang in (0, 90):
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (-.6, -1), (.6, -1), (-.6, 1), (.6, 1)):
                h = mm(0.75 if (ang == 0) == (dx != 0 and abs(dx) == 1) else 0)
                t.SetTextAngleDegrees(ang); t.SetPosition(pcbnew.VECTOR2I(int(c.Centre().x + dx * (c.GetWidth() / 2 + mm(ring)) + (h if dx == 1 else -h if dx == -1 else 0)), int(c.Centre().y + dy * (c.GetHeight() / 2 + mm(ring)))))
                q = bb(t); q.Inflate(mm(0.08))
                if edge.Contains(q) and not any(q.Intersects(o) for o in pads + busy + cut) and not any(q.Intersects(o) for k, o in body.items() if k != r): ok = True; break
            if ok: break
        if ok: break
    if ok: busy.append(bb(t))
    else: lost.append(r); t.SetLayer(pcbnew.F_Fab)
print("references with no free spot, moved to the assembly drawing:", lost)
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[3], b); print("stitching vias:", new)

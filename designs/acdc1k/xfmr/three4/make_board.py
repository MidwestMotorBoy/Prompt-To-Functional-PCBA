"""make_board.py <geom.json> <out.kicad_pcb> (KiCad's python): the transformer board from geom.py's polygons, every polygon one solid zone."""
import pcbnew as p, json, sys
G = json.load(open(sys.argv[1])); X0, Y0 = 60.0, 100.0; mm = p.FromMM; V = lambda x, y: p.VECTOR2I(mm(X0 + x), mm(Y0 - y))
b = p.BOARD(); b.SetCopperLayerCount(4); ds = b.GetDesignSettings(); ds.SetBoardThickness(mm(1.54)); ds.m_CopperEdgeClearance = mm(.3); ds.m_MinClearance = mm(.2)
LAY = {1: p.F_Cu, 2: b.GetLayerID("In1.Cu"), 3: b.GetLayerID("In2.Cu"), 4: p.B_Cu}
nets = {}; KEEP = []
for n in ("PRI", "SEC"): nets[n] = p.NETINFO_ITEM(b, n); b.Add(nets[n])
def seg(a, c, layer=p.Edge_Cuts, w=.1): s = p.PCB_SHAPE(b, p.SHAPE_T_SEGMENT); s.SetStart(V(*a)); s.SetEnd(V(*c)); s.SetLayer(layer); s.SetWidth(mm(w)); b.Add(s)
def rrect(x0, y0, x1, y1, r):
    k = r * (1 - 2 ** -.5)
    for a, c in (((x0 + r, y0), (x1 - r, y0)), ((x1, y0 + r), (x1, y1 - r)), ((x1 - r, y1), (x0 + r, y1)), ((x0, y1 - r), (x0, y0 + r))): seg(a, c)
    for a, m_, c in (((x0, y0 + r), (x0 + k, y0 + k), (x0 + r, y0)), ((x1 - r, y0), (x1 - k, y0 + k), (x1, y0 + r)), ((x1, y1 - r), (x1 - k, y1 - k), (x1 - r, y1)), ((x0 + r, y1), (x0 + k, y1 - k), (x0, y1 - r))):
        s = p.PCB_SHAPE(b, p.SHAPE_T_ARC); s.SetArcGeometry(V(*a), V(*m_), V(*c)); s.SetLayer(p.Edge_Cuts); s.SetWidth(mm(.1)); b.Add(s)
rrect(*G["out"], 2); [rrect(*s, .8) for s in G["slots"]]
def pad(fp, num, net, x, y, size, drill, shape=p.PAD_SHAPE_CIRCLE, npth=False):
    d = p.PAD(fp); d.SetNumber(str(num)); d.SetAttribute(p.PAD_ATTRIB_NPTH if npth else p.PAD_ATTRIB_PTH); d.SetShape(shape); d.SetSize(p.VECTOR2I(mm(size), mm(size))); d.SetDrillSize(p.VECTOR2I(mm(drill), mm(drill)))
    d.SetLayerSet(p.PAD.UnplatedHoleMask() if npth else p.PAD.PTHMask()); d.SetPosition(V(x, y)); d.SetLocalZoneConnection(p.ZONE_CONNECTION_FULL)
    if net: d.SetNet(nets[net])
    fp.Add(d)
def text(s, x, y, z=1.5, layer=p.F_SilkS):
    t = p.PCB_TEXT(b); t.SetText(s); t.SetPosition(V(x, y)); t.SetTextSize(p.VECTOR2I(mm(z), mm(z))); t.SetTextThickness(mm(z * .15)); t.SetLayer(layer); t.SetMirrored(layer == p.B_SilkS); b.Add(t)
def foot(ref, val, x, y):
    f = p.FOOTPRINT(b); f.SetReference(ref); f.SetValue(val); f.SetPosition(V(x, y)); f.Reference().SetVisible(False); f.Value().SetVisible(False); b.Add(f); return f
t = foot("T1", "2x E64/10/50, 8T : 5T + 5T, one of three in parallel", 0, 0); seen = set()
for s, n, net, x, y in G["pins"]: pad(t, n, net, x, y, 1.9, 1.1, p.PAD_SHAPE_RECT if s not in seen else p.PAD_SHAPE_CIRCLE); seen.add(s)
t0 = [v for v in G["vias"] if v[5] == "tab 0"]; t4 = [v for v in G["vias"] if v[5] == "tab 4"]; mid = lambda q: (sum(v[1] for v in q) / len(q), sum(v[2] for v in q) / len(q))
l = foot("L1", "2x E32/6/20, 4T, 4 uH", 0, -76.5); pad(l, 1, "PRI", *mid(t0), .8, .4); pad(l, 2, "PRI", *mid(t4), .8, .4)
h = foot("H1", "holes", 0, 0); [pad(h, "", None, x, y, 3.2, 3.2, npth=True) for x, y in G["holes"]]
for net, x, y, dr, d, tag in G["vias"]:
    if (x, y) in [tuple(round(c, 3) for c in mid(q)) for q in (t0, t4)]: continue
    v = p.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetDrill(mm(dr)); v.SetWidth(mm(d)); v.SetNet(nets[net]); v.SetLayerPair(p.F_Cu, p.B_Cu); b.Add(v)
for ly, d in G["cu"].items():
    for net, polys in d.items():
        for rings in polys:
            ps = p.SHAPE_POLY_SET()
            for i, r in enumerate(rings):
                lc = p.SHAPE_LINE_CHAIN(); [lc.Append(V(x, y)) for x, y in r[:-1]]; lc.SetClosed(True); ps.AddOutline(lc) if i == 0 else ps.AddHole(lc, 0)
            z = p.ZONE(b); z.SetLayer(LAY[int(ly)]); z.SetNet(nets[net]); z.Outline().Append(ps); KEEP.append(z); z.SetLocalClearance(mm(.2)); z.SetMinThickness(mm(.25)); z.SetPadConnection(p.ZONE_CONNECTION_FULL); z.SetIslandRemovalMode(p.ISLAND_REMOVAL_MODE_NEVER)
            z.SetCornerSmoothingType(p.ZONE_SETTINGS.CORNER_SMOOTHING_FILLET); z.SetCornerRadius(mm(1.0)); b.Add(z)
text("ACDC1K TRANSFORMER, ONE OF THREE", 0, 46.8, 1.4); text("LIVE MAINS SIDE", 0, -47.5, 1.8); text("ISOLATED SIDE", 0, 66, 1.8)
for s, x in (("S2", -28.5), ("S4", -9.5), ("S3", 9.5), ("S1", 28.5)): text(s, x, 69.4)
text("P2", -28.5, -91.6); text("P1", 28.5, -91.6); text("CORE 2x E64/10/50", 0, -44.6, 1.2); text("CORE 2x E32/6/20, FILM GAP", 0, -95.5, 1.1); text("400 V", 0, -98.5, 1.4)
for y in (47.0 + .4,): pass
p.SaveBoard(sys.argv[2], b); b = p.LoadBoard(sys.argv[2]); p.ZONE_FILLER(b).Fill(b.Zones()); p.SaveBoard(sys.argv[2], b)

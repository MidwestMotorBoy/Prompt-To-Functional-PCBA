"""make_board.py <netlist.json> <geo.json> <out.kicad_pcb> [--no-islands]   (KiCad's python). Board from geometry.py's coordinates."""
import sys, json, math, re, pcbnew
nl, G, dst = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), sys.argv[3]; ISL = "--no-islands" not in sys.argv
OX, OY = 150.0, 100.0; mm = pcbnew.FromMM; V = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y)); FP = "/usr/share/kicad/footprints/"
b = pcbnew.BOARD(); b.SetCopperLayerCount(2); b.GetDesignSettings().SetBoardThickness(mm(1.6)); b.GetDesignSettings().SetAuxOrigin(V(0, 0))
L = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
nets = {}
for n in nl["nets"]: nets[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(nets[n])
# outline: circle with the connector cutout, inner corners rounded 1 mm for the router bit
R, hw, yi, q = G["R"], G["CW"] / 2, G["R"] - G["CD"], 1.0; ye = math.sqrt(R * R - hw * hw)
def shape(kind, *p):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(kind); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
    if kind == pcbnew.SHAPE_T_ARC: s.SetArcGeometry(V(*p[0]), V(*p[1]), V(*p[2]))
    else: s.SetStart(V(*p[0])); s.SetEnd(V(*p[1]))
    b.Add(s)
SEG, ARC = pcbnew.SHAPE_T_SEGMENT, pcbnew.SHAPE_T_ARC; k = q * (1 - math.sqrt(.5))
E = [math.degrees(math.asin(hw / R)) + (360 - 2 * math.degrees(math.asin(hw / R))) * i / 8 for i in range(9)]      # four arcs: one arc of 346 degrees is misread by some tools
C = [(R * math.sin(math.radians(t)), R * math.cos(math.radians(t))) for t in E]
for i in (0, 2, 4, 6): shape(ARC, C[i], C[i + 1], C[i + 2])
shape(SEG, (-hw, ye), (-hw, yi + q)); shape(ARC, (-hw, yi + q), (-hw + k, yi + k), (-hw + q, yi))
shape(SEG, (-hw + q, yi), (hw - q, yi)); shape(ARC, (hw - q, yi), (hw - k, yi + k), (hw, yi + q)); shape(SEG, (hw, yi + q), (hw, ye))
def txt(s, x, y, h, w=None, ang=0):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(pcbnew.F_SilkS); t.SetPosition(V(x, y)); t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(w or max(0.153, h * 0.16))); b.Add(t)
pin = {(r, str(p)): n for n, nodes in nl["nets"].items() for r, p in nodes}; nc = {(r, str(p)) for r, p in nl.get("nc", [])}
SHOW = ("J1", "F1", "D1", "C1", "C2", "SW1", "Q1", "Q2", "Q3", "R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8")
for ref, c in nl["comps"].items():
    lib, name = c["footprint"].split(":"); f = pcbnew.FootprintLoad(FP + lib + ".pretty", name); f.SetFPID(pcbnew.LIB_ID(lib, name)); f.SetReference(ref); f.SetValue(c["value"])
    for key in ("LCSC", "MPN"):
        v = c.get("fields", {}).get(key)
        if v:
            f.SetField(key, v)
            for fl in f.GetFields():
                if fl.GetName() == key: fl.SetVisible(False); fl.SetLayer(pcbnew.F_Fab)
    seen = set()
    for p in f.Pads():
        m = p.GetNumber(); seen.add(m)
        if (ref, m) in pin: p.SetNet(nets[pin[ref, m]])
        elif (ref, m) in nc:
            u = f"unconnected-({ref}-Pad{m})"
            if u not in nets: nets[u] = pcbnew.NETINFO_ITEM(b, u); b.Add(nets[u])
            p.SetNet(nets[u])
        elif m: sys.exit(f"pad {ref}.{m} has no net")
    miss = [k for k in pin if k[0] == ref and k[1] not in seen]
    if miss: sys.exit(f"pins without pad {miss}")
    x, y, a = G["place"][ref]; b.Add(f); f.SetPosition(V(x, y)); f.SetOrientationDegrees(a)
    t = f.Reference(); t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); t.SetTextThickness(mm(0.153)); t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T)); t.SetKeepUpright(True); t.SetVisible(ref in SHOW)
    if ref not in SHOW: t.SetLayer(pcbnew.F_Fab)
    if ref == "J1":                       # its silk runs over the cutout edge: stop it 0.2 mm inside
        for g in f.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS and hasattr(g, "GetEnd"):
                lim = mm(OY + G["R"] - G["CD"] - 0.4)
                if min(g.GetStart().y, g.GetEnd().y) > lim: g.SetLayer(pcbnew.F_Fab); continue
                if g.GetEnd().y > lim: g.SetEnd(pcbnew.VECTOR2I(g.GetEnd().x, lim))
                if g.GetStart().y > lim: g.SetStart(pcbnew.VECTOR2I(g.GetStart().x, lim))
    if ref in G.get("refs", {}): t.SetPosition(V(*G["refs"][ref][:2])); t.SetTextAngle(pcbnew.EDA_ANGLE((G["refs"][ref] + [0])[2], pcbnew.DEGREES_T))
for ref, (x, y) in G["holes"].items():
    f = pcbnew.FootprintLoad(FP + "MountingHole.pretty", "MountingHole_3.2mm_M3"); f.SetReference(ref); f.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_3.2mm_M3")); f.Reference().SetVisible(False); b.Add(f); f.SetPosition(V(x, y))
    z = pcbnew.ZONE(b); s = pcbnew.LSET(); s.AddLayer(pcbnew.F_Cu); s.AddLayer(pcbnew.B_Cu); z.SetLayerSet(s); z.SetIsRuleArea(True); z.SetZoneName("screw head " + ref)
    z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    o = z.Outline(); o.NewOutline()
    for i in range(72): o.Append(V(x + 3.505 * math.cos(i * math.pi / 36), y + 3.505 * math.sin(i * math.pi / 36)))
    b.Add(z)
for z0 in G["zones"]:
    if z0["island"] and not ISL: continue
    z = pcbnew.ZONE(b); z.SetLayer(L[z0["layer"]]); o = z.Outline(); o.NewOutline()
    for p in z0["pts"]: o.Append(V(*p))
    z.SetNet(nets[z0["net"]]); z.SetAssignedPriority(z0["pri"]); z.SetLocalClearance(mm(0.2)); z.SetMinThickness(mm(0.25)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
    z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.6)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); b.Add(z)
for t0 in G["tracks"]:
    for p, q1 in zip(t0["pts"], t0["pts"][1:]):
        if math.dist(p, q1) < 1e-3: continue
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*p)); t.SetEnd(V(*q1)); t.SetWidth(mm(t0["w"])); t.SetLayer(L[t0["layer"]]); t.SetNet(nets[t0["net"]]); b.Add(t)
for n, x, y in G["vias"]:
    if n.startswith("K") and not ISL: continue
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(nets[n]); b.Add(v)
for s, x, y, h in G["texts"]: txt(s, x, y, h)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(dst, b)
# the stack-up goes in as text: white mask, black silk, 1 oz copper both sides
s = open(dst, encoding="utf-8").read()
st = '''(setup
		(stackup
			(layer "F.SilkS" (type "Top Silk Screen") (color "Black"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (color "White") (thickness 0.01))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (color "White") (thickness 0.01))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen") (color "Black"))
			(copper_finish "HAL lead-free") (dielectric_constraints no))'''
assert "(setup" in s and "(stackup" not in s; open(dst, "w", encoding="utf-8").write(s.replace("(setup", st, 1))

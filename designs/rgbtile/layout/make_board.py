"""make_board.py <netlist.json> <geo.json> <out.kicad_pcb>   (KiCad's python). Any of the rgb set's boards from its geometry.py. Copied from designs/ledring and made general."""
import sys, json, math, re, pcbnew
nl, G, dst = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), sys.argv[3]
OX, OY = 150.0, 100.0; mm = pcbnew.FromMM; V = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y)); FP = "/usr/share/kicad/footprints/"
b = pcbnew.BOARD(); b.SetCopperLayerCount(2); b.GetDesignSettings().SetBoardThickness(mm(1.6)); b.GetDesignSettings().SetAuxOrigin(V(0, 0))
L = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
nets = {}
for n in nl["nets"]: nets[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(nets[n])
for e in G["outline"]:                    # 2 points: line, 3 points: arc through the middle one, ["circle", r]
    c = pcbnew.PCB_SHAPE(b); c.SetLayer(pcbnew.Edge_Cuts); c.SetWidth(mm(0.1))
    if len(e) == 3: c.SetShape(pcbnew.SHAPE_T_ARC); c.SetArcGeometry(V(*e[0]), V(*e[1]), V(*e[2]))
    else: c.SetShape(pcbnew.SHAPE_T_SEGMENT); c.SetStart(V(*e[0])); c.SetEnd(V(*e[1]))
    b.Add(c)
def txt(s, x, y, h, ang=0, back=0, w=None):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(pcbnew.B_SilkS if back else pcbnew.F_SilkS); t.SetMirrored(bool(back)); t.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T)); t.SetPosition(V(x, y)); t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(w or max(0.153, h * 0.16))); b.Add(t)
pin = {(r, str(p)): n for n, nodes in nl["nets"].items() for r, p in nodes}; nc = {(r, str(p)) for r, p in nl.get("nc", [])}
SHOW = G.get("show", [])
for ref, c in nl["comps"].items():
    lib, name = c["footprint"].split(":"); f = pcbnew.FootprintLoad(("./" if lib == "rgbset" else FP) + lib + ".pretty", name); f.SetFPID(pcbnew.LIB_ID(lib, name)); f.SetReference(ref); f.SetValue(c["value"])
    if c["value"].startswith("DNP"): f.Models().clear()                        # not fitted: bare holes in the 3D view too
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
        elif m == "SH": p.SetNet(nets["GND"])          # a switch's metal frame, not in its symbol
        elif m: sys.exit(f"pad {ref}.{m} has no net")
    miss = [k for k in pin if k[0] == ref and k[1] not in seen]
    if miss: sys.exit(f"pins without pad {miss}")
    if name.startswith("ESP-12"):
        for p in f.Pads(): p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)                                 # the module may be soldered by hand: its ground pad must get hot
    if name.startswith("Vishay_PowerPAK"):
        for p in f.Pads():
            if p.GetNumber() == "5" and p.GetSize().x > mm(1): p.SetLocalSolderPasteMarginRatio(-.1)          # about 64 % paste on the large pad, so that the part does not float
    x, y, a = G["place"][ref][:3]; back = len(G["place"][ref]) > 3; b.Add(f); f.SetPosition(V(x, y))
    if back: f.Flip(V(x, y), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetOrientationDegrees(a)
    t = f.Reference(); t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); t.SetTextThickness(mm(0.153)); t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T)); t.SetKeepUpright(True); t.SetVisible(ref in SHOW)
    if ref not in SHOW: t.SetLayer(pcbnew.F_Fab)
    lim = G.get("silk_y", {}).get(ref)     # parts at the edge: their silk stops here [low y, high y]
    if lim:
        lo, hi = mm(OY + lim[0]), mm(OY + lim[1])
        for g in f.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS and hasattr(g, "GetEnd"):
                ys = (g.GetStart().y, g.GetEnd().y)
                if max(ys) < lo or min(ys) > hi or g.GetShape() != pcbnew.SHAPE_T_SEGMENT and (min(ys) < lo or max(ys) > hi): g.SetLayer(pcbnew.F_Fab); continue
                g.SetStart(pcbnew.VECTOR2I(g.GetStart().x, min(max(ys[0], lo), hi))); g.SetEnd(pcbnew.VECTOR2I(g.GetEnd().x, min(max(ys[1], lo), hi)))
    if ref in G.get("refs", {}): t.SetPosition(V(*G["refs"][ref][:2])); t.SetTextAngle(pcbnew.EDA_ANGLE((G["refs"][ref] + [0])[2], pcbnew.DEGREES_T))
for ref, (x, y) in G["holes"].items():
    f = pcbnew.FootprintLoad(FP + "MountingHole.pretty", "MountingHole_3.2mm_M3"); [(p.SetSize(pcbnew.VECTOR2I(mm(4.3), mm(4.3))), p.SetDrillSize(pcbnew.VECTOR2I(mm(4.3), mm(4.3)))) for p in f.Pads()]; f.SetReference(ref); f.SetFPID(pcbnew.LIB_ID("rgbset", "Hole_4.3mm_for_2.5mm_pin")); f.SetValue("PIN 4.3"); f.Reference().SetVisible(False); b.Add(f); f.SetPosition(V(x, y))
    z = pcbnew.ZONE(b); s = pcbnew.LSET(); s.AddLayer(pcbnew.F_Cu); s.AddLayer(pcbnew.B_Cu); z.SetLayerSet(s); z.SetIsRuleArea(True); z.SetZoneName("screw head " + ref)
    z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    o = z.Outline(); o.NewOutline()
    for i in range(72): o.Append(V(x + 3.505 * math.cos(i * math.pi / 36), y + 3.505 * math.sin(i * math.pi / 36)))
    b.Add(z)
for i, (x, y) in enumerate(G.get("tool", []), 1):          # the factory's locating holes, 1.152 mm without copper: where we put them it drills none of its own
    f = pcbnew.FootprintLoad(FP + "MountingHole.pretty", "MountingHole_3.2mm_M3"); f.SetReference(f"TOOL{i}"); f.SetValue("TOOLING HOLE"); f.SetFPID(pcbnew.LIB_ID("rgbset", "ToolingHole_1.152mm")); f.Reference().SetVisible(False)
    for g in list(f.GraphicalItems()): f.Remove(g)
    for p in f.Pads(): p.SetSize(pcbnew.VECTOR2I(mm(1.152), mm(1.152))); p.SetDrillSize(pcbnew.VECTOR2I(mm(1.152), mm(1.152))); p.SetLocalSolderMaskMargin(mm(.148)); p.SetLocalClearance(mm(.5))
    b.Add(f); f.SetPosition(V(x, y))
for z0 in G["zones"]:
    z = pcbnew.ZONE(b); z.SetLayer(L[z0["layer"]]); o = z.Outline(); o.NewOutline()
    for p in z0["pts"]: o.Append(V(*p))
    z.SetNet(nets[z0["net"]]); z.SetAssignedPriority(z0["pri"]); z.SetLocalClearance(mm(z0.get("clr", 0.2))); z.SetMinThickness(mm(0.25)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
    z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(0.6)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); b.Add(z)
for t0 in G["tracks"]:
    for p, q1 in zip(t0["pts"], t0["pts"][1:]):
        if math.dist(p, q1) < 1e-3: continue
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*p)); t.SetEnd(V(*q1)); t.SetWidth(mm(t0["w"])); t.SetLayer(L[t0["layer"]]); t.SetNet(nets[t0["net"]]); b.Add(t)
for n, x, y, *d in G["vias"]:
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(mm(d[0] if d else 0.6)); v.SetDrill(mm(0.3)); v.SetNet(nets[n]); b.Add(v)
for q in G["texts"]: txt(*q)
def white_ink(bars):
    """White print on the green board as one filled shape, so that the LEDs' light comes back up: everything but parts, pads, holes and a window round each label. bars: [x0, y0, x1, y1] printed also under parts, as a second layer of insulation"""
    P, E, R = pcbnew.SHAPE_POLY_SET, mm(.01), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS; gap = P(); pads = P(); ink = P()
    def rect(x0, y0, x1, y1): r = P(); r.NewOutline(); [r.Append(int(x), int(y)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]; return r
    def box_(t, d): q = t.GetBoundingBox(); return rect(q.GetLeft() - d, q.GetTop() - d, q.GetRight() + d, q.GetBottom() + d)
    b.GetBoardPolygonOutlines(ink, True); ink.Deflate(mm(.5), R, E)
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(pcbnew.F_Mask): p.TransformShapeToPolygon(pads, pcbnew.F_Mask, mm(.25) + max(0, p.GetLocalSolderMaskMargin() or 0), E, pcbnew.ERROR_OUTSIDE)
        f.BuildCourtyardCaches(); gap.BooleanAdd(f.GetCourtyard(pcbnew.F_CrtYd))
        for g in list(f.GraphicalItems()) + list(f.GetFields()):
            if g.GetLayer() == pcbnew.F_SilkS and (not hasattr(g, "IsVisible") or g.IsVisible()): gap.BooleanAdd(box_(g, mm(.25)) if hasattr(g, "GetText") else box_(g, mm(.2)))
    for t in b.GetDrawings():
        if t.GetLayer() == pcbnew.F_SilkS: gap.BooleanAdd(box_(t, mm(.25)))
    ink.BooleanSubtract(gap)
    for x0, y0, x1, y1 in bars: ink.BooleanAdd(rect(*(mm(OX + x0), mm(OY + y0), mm(OX + x1), mm(OY + y1))))
    pads.Simplify(); ink.BooleanSubtract(pads); ink.Deflate(mm(.25), R, E); ink.Inflate(mm(.25), R, E); ink.BooleanSubtract(pads); a = ink.Area() / 1e12; ink.Fracture()
    for i in range(ink.OutlineCount()):
        s_ = pcbnew.PCB_SHAPE(b); s_.SetShape(pcbnew.SHAPE_T_POLY); s_.SetLayer(pcbnew.F_SilkS); q = P(); q.AddOutline(ink.Outline(i)); s_.SetPolyShape(q); s_.SetFilled(True); s_.SetWidth(0); b.Add(s_)
    print("white ink", ink.OutlineCount(), "pieces, %.0f mm2" % a)
if "ink" in G: white_ink(G["ink"])
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(dst, b)
# the stack-up goes in as text: green mask, white silk, 1 oz copper both sides
s = open(dst, encoding="utf-8").read()
st = '''(setup
		(stackup
			(layer "F.SilkS" (type "Top Silk Screen") (color "White"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.01))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (color "Green") (thickness 0.01))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))
			(copper_finish "HAL lead-free") (dielectric_constraints no))'''
assert "(setup" in s and "(stackup" not in s; open(dst, "w", encoding="utf-8").write(s.replace("(setup", st, 1))

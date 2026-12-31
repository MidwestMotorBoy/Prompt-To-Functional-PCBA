"""cl_dump.py <board.kicad_pcb> <out.json>      (KiCad's python: needs pcbnew)
Everything the trace cleanup pass needs as exact geometry: board outline, every pad's copper per layer with net and
hole, every track and via with uuid, every zone's filled copper per layer with its net and clearance, keep-outs."""
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
cu = list(b.GetEnabledLayers().CuStack()); name = {l: pcbnew.BOARD.GetStandardLayerName(l) for l in cu}
def polys(sps):
    out = []
    for i in range(sps.OutlineCount()):
        o = sps.Outline(i); ring = [(round(mm(o.CPoint(k).x), 5), round(mm(o.CPoint(k).y), 5)) for k in range(o.PointCount())]
        holes = []
        for h in range(sps.HoleCount(i)):
            hh = sps.Hole(i, h); holes.append([(round(mm(hh.CPoint(k).x), 5), round(mm(hh.CPoint(k).y), 5)) for k in range(hh.PointCount())])
        out.append(dict(ring=ring, holes=holes))
    return out
edge = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(edge, True)
out = dict(board=sys.argv[1], layers=[name[l] for l in cu], outline=polys(edge), pads=[], tracks=[], vias=[], zones=[], keepouts=[])
for f in b.GetFootprints():
    for p in f.Pads():
        shapes = {}
        for l in cu:
            if not p.IsOnLayer(l): continue
            s = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(s, l, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_OUTSIDE); shapes[name[l]] = polys(s)
        dr = p.GetDrillSize(); hole = None
        if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) and dr.x > 0:
            hs = p.GetEffectiveHoleShape(); hole = dict(a=(mm(hs.GetSeg().A.x), mm(hs.GetSeg().A.y)), b=(mm(hs.GetSeg().B.x), mm(hs.GetSeg().B.y)), r=mm(hs.GetWidth()) / 2)
        out["pads"].append(dict(ref=f.GetReference(), num=p.GetNumber(), net=p.GetNetname(), x=mm(p.GetPosition().x), y=mm(p.GetPosition().y), w=mm(p.GetSize().x), h=mm(p.GetSize().y), rot=p.GetOrientationDegrees(),
                                shape={pcbnew.PAD_SHAPE_CIRCLE: 'circle', pcbnew.PAD_SHAPE_OVAL: 'oval'}.get(p.GetShape(), 'rect'),
                                npth=p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH, hole=hole, shapes=shapes))
for t in b.GetTracks():
    u = t.m_Uuid.AsString()
    if t.GetClass() == "PCB_VIA":
        top, bot = t.TopLayer(), t.BottomLayer()
        lay = [name[l] for l in cu if t.IsOnLayer(l)]
        out["vias"].append(dict(uuid=u, x=mm(t.GetPosition().x), y=mm(t.GetPosition().y), size=mm(t.GetWidth(pcbnew.F_Cu)) if hasattr(t, "GetWidth") else 0.45,
                                drill=mm(t.GetDrillValue()), net=t.GetNetname(), layers=lay, locked=t.IsLocked()))
    elif t.GetClass() == "PCB_ARC":
        out["tracks"].append(dict(uuid=u, arc=True, layer=name.get(t.GetLayer(), "?"), net=t.GetNetname(), w=mm(t.GetWidth()),
                                  a=(mm(t.GetStart().x), mm(t.GetStart().y)), b=(mm(t.GetEnd().x), mm(t.GetEnd().y)), m=(mm(t.GetMid().x), mm(t.GetMid().y)), locked=t.IsLocked()))
    else:
        out["tracks"].append(dict(uuid=u, layer=name.get(t.GetLayer(), "?"), net=t.GetNetname(), w=mm(t.GetWidth()),
                                  a=(mm(t.GetStart().x), mm(t.GetStart().y)), b=(mm(t.GetEnd().x), mm(t.GetEnd().y)), locked=t.IsLocked()))
for zn in list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()]:
    lays = [name[l] for l in cu if zn.IsOnLayer(l)]
    if zn.GetIsRuleArea():
        out["keepouts"].append(dict(name=zn.GetZoneName(), layers=lays, poly=polys(zn.Outline()), no_tracks=bool(zn.GetDoNotAllowTracks()), no_vias=bool(zn.GetDoNotAllowVias())))
        continue
    fills = {}
    for l in cu:
        if zn.IsOnLayer(l) and zn.HasFilledPolysForLayer(l):
            fills[name[l]] = polys(zn.GetFilledPolysList(l))
    out["zones"].append(dict(name=zn.GetZoneName(), net=zn.GetNetname(), layers=lays, clearance=mm(zn.GetLocalClearance() or 0) if zn.GetLocalClearance() is not None else 0,
                             teardrop=bool(zn.IsTeardropArea()), fills=fills, outline=polys(zn.Outline())))
json.dump(out, open(sys.argv[2], "w"))
print(f"{sys.argv[2]}: {len(out['pads'])} pads, {len(out['tracks'])} tracks, {len(out['vias'])} vias, {len(out['zones'])} zones, {len(out['keepouts'])} keep-outs")

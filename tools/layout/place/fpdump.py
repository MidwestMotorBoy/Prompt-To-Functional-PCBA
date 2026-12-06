"""fpdump.py <board.kicad_pcb> <out.json>      (KiCad's python: needs pcbnew)
Footprints of a board for the placement tools (no copper): outline polygon, footprints (ref, value, layer, origin,
orientation, courtyard box), pads (number, net, centre, box, copper layers), no-footprint keep-outs.
The fps/pads/outline keys are the same as route/edump.py writes, so either dump works as a placement base."""
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM
R = lambda v: round(mm(v), 5)
cu = list(b.GetEnabledLayers().CuStack()); name = {l: pcbnew.BOARD.GetStandardLayerName(l) for l in cu}
def polys(sps):
    out = []
    for i in range(sps.OutlineCount()):
        o = sps.Outline(i)
        out.append(dict(ring=[(R(o.CPoint(k).x), R(o.CPoint(k).y)) for k in range(o.PointCount())], holes=[]))
    return out
edge = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(edge, True)
out = dict(layers=[name[l] for l in cu], outline=polys(edge), fps=[], pads=[], keepouts=[])
for f in b.GetFootprints():
    cy = f.GetCourtyard(f.GetLayer())
    bb = cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
    out["fps"].append(dict(ref=f.GetReference(), value=f.GetValue(), layer=name.get(f.GetLayer(), "?"),
                           x=R(f.GetPosition().x), y=R(f.GetPosition().y), rot=f.GetOrientationDegrees(),
                           court=[R(bb.GetLeft()), R(bb.GetTop()), R(bb.GetRight()), R(bb.GetBottom())], npads=len(f.Pads())))
    for p in f.Pads():
        ls = [name[l] for l in cu if p.IsOnLayer(l)]
        if not ls: continue                      # paste-only apertures
        bq = p.GetBoundingBox(); dr = p.GetDrillSize()
        out["pads"].append(dict(ref=f.GetReference(), num=p.GetNumber(), net=p.GetNetname(), x=R(p.GetPosition().x), y=R(p.GetPosition().y),
                                box=[R(bq.GetLeft()), R(bq.GetTop()), R(bq.GetRight()), R(bq.GetBottom())], layers=ls,
                                drill=[R(dr.x), R(dr.y)] if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH) else [0, 0]))
for zn in b.Zones():
    if not zn.GetIsRuleArea() or not zn.GetDoNotAllowFootprints(): continue
    bb = zn.GetBoundingBox()
    out["keepouts"].append(dict(name=zn.GetZoneName(), layers=[name[l] for l in cu if zn.IsOnLayer(l)],
                                box=[R(bb.GetLeft()), R(bb.GetTop()), R(bb.GetRight()), R(bb.GetBottom())], no_footprints=True))
json.dump(out, open(sys.argv[2], "w"))
print("%s: %d footprints, %d pads, %d no-footprint keep-outs" % (sys.argv[2], len(out["fps"]), len(out["pads"]), len(out["keepouts"])))

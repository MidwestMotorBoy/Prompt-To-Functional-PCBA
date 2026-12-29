"""copper_items.py <board.kicad_pcb> <out.json> (KiCad's python): every piece of copper on its own, with what it is, its net and its part,
the plated holes, and where each part sits. Input of short_check.py and drawn.py."""
import pcbnew, json, sys
b = pcbnew.LoadBoard(sys.argv[1]); o = []; m = lambda v: v / 1e6
def polys(ps): return [[[[m(l.CPoint(i).x), m(l.CPoint(i).y)] for i in range(l.PointCount())] for l in [ps.Outline(k)] + [ps.Hole(k, h) for h in range(ps.HoleCount(k))]] for k in range(ps.OutlineCount())]
for l in [x for x in range(64) if pcbnew.IsCopperLayer(x) and b.IsLayerEnabled(x)]:
    ln = b.GetStandardLayerName(l)
    def add(kind, net, ref, it): ps = pcbnew.SHAPE_POLY_SET(); it.TransformShapeToPolygon(ps, l, 0, 1000, pcbnew.ERROR_INSIDE); o.append([ln, kind, net, ref, polys(ps)])
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.IsOnLayer(l): o.append([ln, "zone", z.GetNetname(), "", polys(z.GetFilledPolysList(l))])
    for t in b.GetTracks():
        if t.IsOnLayer(l): add("via" if t.Type() == pcbnew.PCB_VIA_T else "track", t.GetNetname(), "", t)
    for f in b.GetFootprints():
        for d in f.Pads():
            if d.IsOnLayer(l): add("pad", d.GetNetname(), f.GetReference() + "." + d.GetNumber(), d)
        for g in f.GraphicalItems():
            if g.GetLayer() == l: add("turn", "", f.GetReference(), g)
holes = [[m(t.GetPosition().x), m(t.GetPosition().y), m(t.GetDrillValue())] for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T] + [[m(d.GetPosition().x), m(d.GetPosition().y), m(d.GetDrillSize().x)] for f in b.GetFootprints() for d in f.Pads() if d.GetDrillSize().x and d.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
at = {f.GetReference(): [m(f.GetPosition().x), m(f.GetPosition().y), f.GetOrientationDegrees()] for f in b.GetFootprints()}
ps = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ps, False); json.dump(dict(items=o, holes=holes, at=at, slots=[h for p in polys(ps) for h in p[1:]]), open(sys.argv[2], "w"))

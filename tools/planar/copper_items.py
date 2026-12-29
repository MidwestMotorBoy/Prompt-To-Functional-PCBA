"""copper_items.py <board.kicad_pcb> <out.json> (KiCad's python): every piece of copper on its own, with what it is, its net and its part. Input of short_check.py."""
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
ps = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ps, False); json.dump(dict(items=o, slots=[h for p in polys(ps) for h in p[1:]]), open(sys.argv[2], "w"))

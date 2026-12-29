"""copper_dump.py <board.kicad_pcb> <out.json> (KiCad's python): every copper layer as polygons with everything on it (pours, tracks, pads,
footprint copper), the plated holes, the outline with its cut-outs and the pads of each part. Input of heat3d.py. Millimetres."""
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); m = lambda v: round(v / 1e6, 4)
def polys(ps): return [[[[m(l.CPoint(i).x), m(l.CPoint(i).y)] for i in range(l.PointCount())] for l in [ps.Outline(k)] + [ps.Hole(k, h) for h in range(ps.HoleCount(k))]] for k in range(ps.OutlineCount())]
names = ["F.Cu"] + ["In%d.Cu" % i for i in range(1, b.GetCopperLayerCount() - 1)] + ["B.Cu"]; out = dict(layers=names, copper={}, holes=[], parts={})
for n in names: ps = pcbnew.SHAPE_POLY_SET(); b.ConvertBrdLayerToPolygonalContours(b.GetLayerID(n), ps); ps.Simplify(); out["copper"][n] = polys(ps)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T: out["holes"].append([m(t.GetPosition().x), m(t.GetPosition().y), m(t.GetDrillValue())])
for f in b.GetFootprints():
    out["parts"][f.GetReference()] = [[d.GetNumber(), m(d.GetBoundingBox().GetX()), m(d.GetBoundingBox().GetY()), m(d.GetBoundingBox().GetRight()), m(d.GetBoundingBox().GetBottom())] for d in f.Pads() if d.IsOnLayer(pcbnew.F_Cu)]
    for d in f.Pads():
        if d.GetDrillSize().x and d.GetAttribute() == pcbnew.PAD_ATTRIB_PTH: out["holes"].append([m(d.GetPosition().x), m(d.GetPosition().y), m(d.GetDrillSize().x)])
ps = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ps, False); out["outline"] = polys(ps); json.dump(out, open(sys.argv[2], "w")); print(len(out["holes"]), "plated holes,", len(out["outline"][0]) - 1, "cut-outs")

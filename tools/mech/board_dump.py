"""Dump what the mechanical fit check needs from a .kicad_pcb, as JSON.  Runs under KiCad's python (pcbnew):

  docker run --rm -v <dir>:/w -w /w kicad/kicad:10.0 python3 /w/board_dump.py board.kicad_pcb board.json

All coordinates are KiCad board coordinates in mm (x right, y DOWN, page origin), angles in degrees (KiCad sense).
Per footprint: ref, footprint id, position, rotation, side, 3D model entries (path, offset, rotation, scale), courtyard
polygon(s) (front or back), fab-layer bounding box, pads.  Board: outline polygon, thickness, copper per outer layer
(tracks, arcs, vias, pads, filled zones) as polygons so screw-head / boss keep-outs can be checked off-KiCad.
"""
import json
import sys

import pcbnew

MM = 1e-6
ARC_DEF = 5000  # max arc-to-chord error, nm (5 um)


def poly_set_to_lists(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        out.append([[o.CPoint(k).x * MM, o.CPoint(k).y * MM] for k in range(o.PointCount())])
    return out


def main(src, dst):
    b = pcbnew.LoadBoard(src)
    bs = b.GetDesignSettings()
    res = {"source": src, "thickness": bs.GetBoardThickness() * MM, "footprints": [], "copper": {}}
    outline = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(outline, True)
    res["outline"] = poly_set_to_lists(outline)
    bb = b.GetBoardEdgesBoundingBox()
    res["outline_bbox"] = [bb.GetLeft() * MM, bb.GetTop() * MM, bb.GetRight() * MM, bb.GetBottom() * MM]
    for f in b.GetFootprints():
        p = f.GetPosition()
        back = f.GetLayer() == pcbnew.B_Cu
        d = {"ref": f.GetReference(), "fpid": f.GetFPIDAsString(), "value": f.GetValue(),
             "x": p.x * MM, "y": p.y * MM, "rot": f.GetOrientationDegrees(), "side": "B" if back else "F",
             "attrs": {"smd": bool(f.GetAttributes() & pcbnew.FP_SMD), "tht": bool(f.GetAttributes() & pcbnew.FP_THROUGH_HOLE),
                       "board_only": bool(f.GetAttributes() & pcbnew.FP_BOARD_ONLY)},
             "models": [], "pads": []}
        for m in f.Models():
            d["models"].append({"path": m.m_Filename, "show": bool(m.m_Show),
                                "offset": [m.m_Offset.x, m.m_Offset.y, m.m_Offset.z],
                                "rotation": [m.m_Rotation.x, m.m_Rotation.y, m.m_Rotation.z],
                                "scale": [m.m_Scale.x, m.m_Scale.y, m.m_Scale.z]})
        cy = f.GetCourtyard(pcbnew.B_CrtYd if back else pcbnew.F_CrtYd)
        d["courtyard"] = poly_set_to_lists(cy)
        fab = pcbnew.B_Fab if back else pcbnew.F_Fab
        xs, ys = [], []
        for g in f.GraphicalItems():
            if g.GetLayer() == fab and g.GetClass() != "PCB_TEXT" and "TEXT" not in g.GetClass():
                gb = g.GetBoundingBox()
                xs += [gb.GetLeft() * MM, gb.GetRight() * MM]
                ys += [gb.GetTop() * MM, gb.GetBottom() * MM]
        d["fab_bbox"] = [min(xs), min(ys), max(xs), max(ys)] if xs else None
        for pad in f.Pads():
            pp = pad.GetPosition()
            ps = pcbnew.SHAPE_POLY_SET()
            layers = [ly for ly in (pcbnew.F_Cu, pcbnew.B_Cu) if pad.IsOnLayer(ly)]
            if layers:
                pad.TransformShapeToPolygon(ps, layers[0], 0, ARC_DEF, pcbnew.ERROR_INSIDE)
            d["pads"].append({"num": pad.GetNumber(), "x": pp.x * MM, "y": pp.y * MM, "net": pad.GetNetname(),
                              "layers": ["F.Cu" if ly == pcbnew.F_Cu else "B.Cu" for ly in layers],
                              "drill": pad.GetDrillSize().x * MM, "poly": poly_set_to_lists(ps)})
        res["footprints"].append(d)
    for lname, lid in (("F.Cu", pcbnew.F_Cu), ("B.Cu", pcbnew.B_Cu)):
        items = []
        for t in b.GetTracks():
            if not t.IsOnLayer(lid):
                continue
            ps = pcbnew.SHAPE_POLY_SET()
            t.TransformShapeToPolygon(ps, lid, 0, ARC_DEF, pcbnew.ERROR_INSIDE)
            kind = "via" if t.GetClass() == "PCB_VIA" else "track"
            items.append({"kind": kind, "net": t.GetNetname(), "poly": poly_set_to_lists(ps)})
        for z in b.Zones():
            if z.GetIsRuleArea() or not z.IsOnLayer(lid):
                continue
            fp = z.GetFilledPolysList(lid)
            if fp is None or fp.OutlineCount() == 0:
                continue
            items.append({"kind": "zone", "net": z.GetNetname(), "poly": poly_set_to_lists(fp)})
        res["copper"][lname] = items
    json.dump(res, open(dst, "w"), indent=0)
    print("footprints", len(res["footprints"]), "copper items", {k: len(v) for k, v in res["copper"].items()})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

#!/usr/bin/env python3
"""silkprep.py <in.kicad_pcb> <labels.json> <out.kicad_pcb>   (KiCad python; before tools/fab/labels.py)
labels.py keeps texts apart by their full bounding boxes, which leaves no room between header J302 and the parts below it. So this
board's function texts have fixed spots: labels.json "exact" = [text, x, y, size, angle, "F"|"B"]. labels.py then places the references round them.
Also takes away: the printed frames of the three loose headers (J301 and J302 are fitted from below; pin 1 is the square pad) and the
top line and corner mark of U102 (the tab side shows which way round it goes)."""
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); n = 0; MM = pcbnew.FromMM
for f in b.GetFootprints():
    r = f.GetReference()
    if r not in ("J301", "J302", "J303", "U102"): continue
    for g in list(f.GraphicalItems()):
        if g.GetLayer() != pcbnew.F_SilkS or isinstance(g, pcbnew.PCB_TEXT): continue
        if r == "U102" and pcbnew.ToMM(g.GetBoundingBox().GetTop()) > 108.3: continue
        f.Delete(g); n += 1
L = json.load(open(sys.argv[2]))["exact"]
for s, x, y, h, ang, ly in L:
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(pcbnew.F_SilkS if ly == "F" else pcbnew.B_SilkS); t.SetTextSize(pcbnew.VECTOR2I(MM(h), MM(h)))
    t.SetTextThickness(MM(h * 0.15)); t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    t.SetMirrored(ly == "B"); t.SetTextAngleDegrees(ang); t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); b.Add(t)
b.Save(sys.argv[3]); print("silk items removed:", n, "texts placed:", len(L))

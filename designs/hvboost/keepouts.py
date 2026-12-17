"""keepouts.py <in.kicad_pcb> <mech.json> <out.kicad_pcb>      (KiCad's python: needs pcbnew)
Adds the hole-land keep-outs of mech.json ("hole_lands": {"H2": half side in mm, ...}) to the start board: a square
rule area on every copper layer around each mounting hole that allows no tracks, vias or pours (parts and pads are not
forbidden: the hole's own courtyard keeps parts away). The squares are clipped to the outline."""
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); m = json.load(open(sys.argv[2])); FM = pcbnew.FromMM
x0, y0, x1, y1 = m["outline"]
for ref, half in sorted(m["hole_lands"]["half_side_mm"].items()):
    hx, hy = m["holes"][ref]
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetZoneName("land_" + ref)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    # every copper layer: the kit's bare-board step (place/apply.py --strip) drops a pour keep-out that is not on all of them
    ls = pcbnew.LSET()
    for l in b.GetEnabledLayers().Seq():
        if pcbnew.IsCopperLayer(l): ls.AddLayer(l)
    z.SetLayerSet(ls)
    o = z.Outline(); o.NewOutline()
    for px, py in ((hx - half, hy - half), (hx + half, hy - half), (hx + half, hy + half), (hx - half, hy + half)):
        o.Append(FM(min(max(px, x0), x1)), FM(min(max(py, y0), y1)))
    z.SetHatchStyle(pcbnew.ZONE_BORDER_DISPLAY_STYLE_DIAGONAL_EDGE)
    b.Add(z)
pcbnew.SaveBoard(sys.argv[3], b)
print("keep-outs:", ", ".join("%s +-%.2f mm" % kv for kv in sorted(m["hole_lands"]["half_side_mm"].items())))

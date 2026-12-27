"""finish.py <in.kicad_pcb> <out.kicad_pcb>       (KiCad's python: pcbnew)
Last changes to the routed KVM board, before silk.py:
- the names of the two inner supply layers say what is on them (they also end up in the gerber file names);
- every connector pin through the board joins the planes and pours by four spokes, not solid copper, so that it can be
  soldered by hand. The vias under the chips' thermal pads stay solid.
Then all zones are filled again."""
import sys, pcbnew
MM = pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1])
b.SetLayerName(pcbnew.In2_Cu, "In2.Cu (5V + port supplies + signal)")
b.SetLayerName(pcbnew.In3_Cu, "In3.Cu (3V3 + 1V1 + port supplies + signal)")
n = 0
for f in b.GetFootprints():
    if f.GetReference()[0] != "J": continue
    for p in f.Pads():
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH: continue
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        p.SetLocalThermalSpokeWidthOverride(MM(0.5)); n += 1
for z in b.Zones(): z.SetThermalReliefGap(MM(0.3))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(sys.argv[2]); print("through-hole pins on spokes:", n)

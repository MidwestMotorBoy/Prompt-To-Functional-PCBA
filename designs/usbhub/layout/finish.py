#!/usr/bin/env python3
"""finish.py <in.kicad_pcb> <out.kicad_pcb>: thermal relief at the plated through-hole GND legs of the connectors
(0.5 mm spokes, the zone's own gap), zones refilled. The shield legs are soldered by hand or by wave: joined solidly to
three ground sheets they take the iron's heat away. Also a short B.Cu piece that ties the third VBUS_DN4 via (117.6, 125.4) to its lane. The one open via in the LDO tab's
paste is taken out (ten ground vias stand beside the tab). Needs pcbnew: run it in kicad/kicad:10.0."""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); n = 0
for f in b.GetFootprints():
    if not f.GetReference().startswith("J"): continue
    for p in f.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetNetname() == "GND":
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL); p.SetLocalThermalSpokeWidthOverride(pcbnew.FromMM(0.5))
            n += 1
t = pcbnew.PCB_TRACK(b); mm = pcbnew.FromMM; t.SetLayer(pcbnew.B_Cu); t.SetWidth(mm(0.8)); t.SetNet(b.FindNet("VBUS_DN4"))
t.SetStart(pcbnew.VECTOR2I(mm(116.8), mm(125.4))); t.SetEnd(pcbnew.VECTOR2I(mm(117.6), mm(125.4))); b.Add(t)
tab = max((p for p in b.FindFootprintByReference("U102").Pads()), key=lambda p: p.GetSize().x * p.GetSize().y)
for v in [v for v in b.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND" and tab.HitTest(v.GetPosition())]: b.Delete(v); print("via out of the LDO tab")
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(sys.argv[2]); print(f"relief: {n} pads")

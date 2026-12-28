#!/usr/bin/env python3
"""finish.py <in.kicad_pcb> <out.kicad_pcb>: the last copper step, after the cleanup. Needs pcbnew: run it in kicad/kicad:10.0.
1. A GND pour on F.Cu over what is left free, header rows left out (lowest priority, islands removed; relief at small parts, solid at the
   power parts in SOLID, whose GND pads carry heat or ripple current): spreads U201's heat and shields.
2. The planner's GND pour on B.Cu gets a plain rectangle as its outline: it still had openings for 5 V patches that copper.txt drops.
3. Thermal relief (0.5 mm spokes) at every plated hole of the hand-soldered connectors that sits in a pour: J401, J402, J301's ground pin and
   J101's shell legs. J301.1 keeps its solid pour on F.Cu: it carries the 3 A."""
import sys, zlib, pcbnew
SOLID = "U201 C201 C202 C204 C205 C207 C208 C304 C309 U302 D101 D301 U101".split()
pcbnew.KIID.SeedGenerator(zlib.crc32(b"pdtap finish") & 0x7fffffff)
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.FromMM; n = 0
z = pcbnew.ZONE(b); z.SetLayer(pcbnew.F_Cu); z.SetNet(b.FindNet("GND")); z.SetZoneName("top_GND"); z.SetAssignedPriority(0)
o = z.Outline(); o.NewOutline()
for x, y in ((100.3, 100.3), (157.7, 100.3), (157.7, 135.7), (139.0, 135.7), (139.0, 131.6), (107.0, 131.6), (107.0, 135.7), (100.3, 135.7)): o.Append(mm(x), mm(y))
z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetThermalReliefGap(mm(0.2)); z.SetThermalReliefSpokeWidth(mm(0.3))
z.SetLocalClearance(mm(0.2)); z.SetMinThickness(mm(0.2)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); b.Add(z)
for g in b.Zones():
    if g.GetNetname() == "GND" and g.GetLayer() == pcbnew.B_Cu:
        o = g.Outline(); o.RemoveAllContours(); o.NewOutline()
        for x, y in ((100.6, 100.6), (157.4, 100.6), (157.4, 135.4), (100.6, 135.4)): o.Append(mm(x), mm(y))
for f in b.GetFootprints():
    if f.GetReference() in SOLID:
        for p in f.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.GetNetname() == "GND": p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    if not f.GetReference().startswith("J"): continue
    for p in f.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetNetname() in ("GND", "3V3"):
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL); p.SetLocalThermalSpokeWidthOverride(mm(0.8 if f.GetReference() == "J301" else 0.5)); n += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(sys.argv[2]); print(f"top GND pour {z.GetFilledArea() / 1e12:.0f} mm2, relief at {n} plated holes")

"""board_extras.py <board.kicad_pcb>   (KiCad's python; run by make_start_board.sh, writes in place)
What the netlist cannot say, put on the start board so that every layout made from it has it: thermal relief at the
hand-soldered through-hole pins (0.4 mm gap, 0.5 mm spokes); SMD pads and vias stay solid.
(The bare 3.0 mm radius round the mounting holes is the rule "Standoff" in the pack's template/board.kicad_dru.)"""
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); m = 0
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetNetname():
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL); p.SetThermalGap(pcbnew.FromMM(0.4)); m += 1
b.Save(sys.argv[1])
# KiCad 10's python has no setter for a pad's spoke width: written into the file beside the gap
t = open(sys.argv[1], encoding="utf-8").read(); assert t.count("(thermal_gap 0.4)") >= m, "thermal gap not in the file"
open(sys.argv[1], "w", encoding="utf-8").write(t.replace("(thermal_gap 0.4)", "(thermal_bridge_width 0.5) (thermal_gap 0.4)"))
print(m, "through-hole pads with thermal relief")

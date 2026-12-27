"""Copy a board with some footprints moved (for seeded-fault tests).  Runs under KiCad's python (pcbnew):

  python3 move_fp.py in.kicad_pcb out.kicad_pcb REF=x,y[,rot] ...      (KiCad mm, degrees)
"""
import sys

import pcbnew

src, dst = sys.argv[1:3]
b = pcbnew.LoadBoard(src)
for arg in sys.argv[3:]:
    ref, v = arg.split("=")
    vals = [float(t) for t in v.split(",")]
    f = b.FindFootprintByReference(ref)
    f.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(vals[0]), pcbnew.FromMM(vals[1])))
    if len(vals) > 2:
        f.SetOrientationDegrees(vals[2])
    print("moved", ref, "to", vals)
b.Save(dst)

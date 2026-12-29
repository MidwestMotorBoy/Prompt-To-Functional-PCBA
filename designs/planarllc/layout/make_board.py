"""make_board.py: the whole planarllc layout as code. Run by make_board.sh inside KiCad's python (needs pcbnew).
Coordinates are millimetres from the centre of the transformer's core, y downwards; the inductor's core is at (-38.9, 0)."""
import sys, json, math, pcbnew
OX, OY = 150.0, 110.0
PLACE = {"T1": (0, 0, 270), "L1": (-38.9, 0, 270),
         # half bridge: Q1 above the inductor's inner tab, Q2 beside it, ceramics on top
         "Q1": (-21.8, -17.3, 90), "Q2": (-28.2, -17.3, 270), "C11": (-24.8, -23.6, 180), "C12": (-24.8, -26.9, 180), "C13": (-19.3, -23.6, 0), "C14": (-19.3, -26.9, 0),
         "R9": (-17.6, -17.08, 270), "R10": (-32.85, -20.2, 0), "C10": (-17.2, -20.365, 270), "U2": (-12.3, -21.0, 0), "C9": (-12.3, -24.9, 0), "TP1": (-32.1, -14.9, 0),
         "C15": (-17.2, -12.6, 90), "C16": (-14.8, -12.6, 90), "C17": (-12.4, -12.6, 90), "C18": (-10.0, -12.6, 90), "TP5": (-8.6, -16.6, 0),
         # controller
         "U1": (-3.5, -21.0, 180), "C7": (-5.4, -17.3, 0), "R6": (1.9, -18.2, 0), "R7": (1.9, -19.9, 0), "R8": (1.9, -21.6, 0), "R28": (1.9, -23.3, 0), "C8": (1.9, -25.0, 0), "R27": (1.9, -26.9, 180), "Q5": (1.6, -29.3, 0), "R29": (-1.2, -31.2, 180), "TP2": (-1.0, -25.4, 0),
         "C19": (-6.1, -14.9, 0), "R11": (-2.7, -14.9, 0), "D2": (0.8, -15.3, 180), "R12": (4.4, -16.3, 0), "C20": (4.4, -14.7, 0),
         # input and bias
         "J1": (-49.1, -36.0, 270), "F1": (-39.6, -37.5, 0), "D1": (-33.42, -34.4, 270), "C1": (-24.5, -34.4, 180),
         "U3": (-43.0, -22.0, 0), "L2": (-35.6, -25.7, 0), "C4": (-37.7, -21.4, 0), "R4": (-37.3, -19.6, 180), "R5": (-37.3, -17.9, 0), "C5": (-29.9, -23.8, 0), "C6": (-29.9, -26.0, 0),
         "C3": (-48.4, -20.6, 180), "C2": (-49.1, -18.2, 180), "R3": (-44.6, -17.6, 0), "R2": (-48.4, -22.6, 180), "R1": (-48.4, -24.4, 0),
         # opto-couplers and the noise capacitor bridge the gap
         "U5": (11.5, -19.9, 180), "U7": (11.5, -25.7, 180), "C36": (11.5, -14.9, 0),
         # rectifier
         "Q3": (23.6, -10.2, 180), "Q4": (23.6, 10.2, 180), "C25": (22.0, -4.95, 0), "C26": (22.0, -1.65, 0), "C27": (22.0, 1.65, 0), "C28": (22.0, 4.95, 0), "C29": (27.0, -4.95, 180), "C30": (27.0, 4.95, 180),
         "U4": (33.6, 0, 0), "C22": (28.1, 0.64, 180), "C21": (39.0, -0.64, 0), "R13": (30.6, -12.1, 180), "R14": (30.6, 8.3, 180),
         "R15": (20.1, -14.9, 0), "C23": (24.2, -14.9, 0), "R16": (20.1, 14.55, 0), "C24": (24.2, 14.55, 0),
         "C31": (39.6, -8.0, 0), "J2": (40.3, 12.1, 90), "R17": (36.0, -14.6, 0), "D3": (39.2, -14.6, 180),
         # feedback and over-voltage
         "R21": (19.6, -19.9, 90), "R20": (22.7, -18.8, 180), "C32": (26.4, -18.8, 0), "R19": (26.0, -20.8, 180), "U6": (22.6, -23.0, 0), "R23": (27.7, -22.9, 0), "R22": (27.7, -24.7, 180), "C33": (28.0, -26.5, 180),
         "C35": (21.8, -25.9, 180), "C34": (21.8, -27.6, 180), "R25": (24.9, -27.6, 180), "R24": (31.1, -26.5, 180), "R18": (34.6, -24.7, 180), "TP4": (32.0, -22.5, 0), "TP3": (37.6, -22.5, 0),
         "R26": (20.8, -30.5, 180), "D4": (25.2, -30.5, 180)}
EDGE = (-54.3, -41.0, 45.7, 16.2); HOLES = {"H1": (-51.2, -13.0), "H2": (-51.2, 13.0), "H3": (-12.0, -37.6), "H4": (42.4, -37.6), "H5": (31.3, 12.9)}

if sys.argv[1] == "mech":
    r = lambda p: [round(OX + p[0], 4), round(OY + p[1], 4), *p[2:]]
    json.dump({"_doc": "written by layout/make_board.py", "outline": [EDGE[0] + OX, EDGE[1] + OY, EDGE[2] + OX, EDGE[3] + OY], "hole_fp": "MountingHole:MountingHole_2.7mm_M2.5",
               "holes": {k: r(v) for k, v in HOLES.items()}, "fixed": {k: r(v) for k, v in PLACE.items()}}, open(sys.argv[2], "w"), indent=1); sys.exit()

b = pcbnew.LoadBoard(sys.argv[2]); mm = pcbnew.FromMM; V = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"); net = lambda n: b.FindNet(n); L = {n: b.GetLayerID(n) for n in LAYERS}
def P(s, dx=0, dy=0):
    ref, num = s.split("."); q = [d.GetPosition() for d in b.FindFootprintByReference(ref).Pads() if d.GetNumber() == num][0]; return (q.x / 1e6 - OX + dx, q.y / 1e6 - OY + dy)
want = []
def track(n, pts, w=0.25, layer="F.Cu"):
    """pts: coordinates or 'REF.pad'; each pair is joined with 45 degree bends, the straight part first"""
    pts = [P(p) if isinstance(p, str) else p for p in pts]; q = [pts[0]]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        dx, dy = x1 - x0, y1 - y0; d = min(abs(dx), abs(dy))
        if d > 0.02 and abs(abs(dx) - abs(dy)) > 0.02: q.append((x1 - math.copysign(d, dx), y0) if abs(dx) > abs(dy) else (x0, y1 - math.copysign(d, dy)))
        q.append((x1, y1))
    for p, r in zip(q, q[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*p)); t.SetEnd(V(*r)); t.SetWidth(mm(w)); t.SetLayer(L[layer]); t.SetNet(net(n)); b.Add(t); want.append((t, n))
def via(n, *pts, d=0.6, h=0.3):
    for p in pts:
        v = pcbnew.PCB_VIA(b); v.SetPosition(V(*(P(p) if isinstance(p, str) else p))); v.SetWidth(mm(d)); v.SetDrill(mm(h)); v.SetNet(net(n)); b.Add(v); want.append((v, n))
def zone(n, layers, pts, pri, clear=0.25, solid=False):
    z = pcbnew.ZONE(b); s = pcbnew.LSET()
    for l in layers: s.AddLayer(L[l])
    z.SetLayerSet(s); o = z.Outline(); o.NewOutline()
    for p in pts: o.Append(V(*p))
    z.SetNet(net(n)); z.SetAssignedPriority(pri); z.SetLocalClearance(mm(clear)); z.SetMinThickness(mm(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THT_THERMAL)
    z.SetThermalReliefGap(mm(0.3)); z.SetThermalReliefSpokeWidth(mm(1.5)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); b.Add(z); return z
box = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
grid = lambda xs, ys: [(x, y) for x in xs for y in ys]

e = 0.4; X0, Y0, X1, Y1 = EDGE[0] + e, EDGE[1] + e, EDGE[2] - e, EDGE[3] - e
# the two grounds; 6 mm or more apart except at the capacitor C36 that joins them
for l in LAYERS:
    f = l == "F.Cu"
    zone("PGND", [l], [(X0, Y0), (8.0, Y0), (8.0, -15.8)] + ([(10.6, -15.8), (10.6, -14.0)] if f else []) + [(8.0, -14.0), (7.7, -13.7), (-9.0, -13.7), (-9.0, -10.0), (-18.6, -10.0), (-18.6, 10.0), (-9.0, 10.0), (-9.0, Y1), (X0, Y1), (X0, 10.0), (-47.0, 10.0), (-47.0, -10.0), (X0, -10.0)], 0)      # open on the left: no closed ground loop round the inductor
    zone("GND", [l], [(15.4, Y0), (X1, Y0), (X1, Y1), (16.5, Y1), (16.5, -13.0), (15.4, -14.0)] + ([(12.4, -14.0), (12.4, -15.8), (15.4, -15.8)] if f else []), 0)
# 48 V side
zone("VIN_CONN", ["F.Cu"], [(-51.5, -38.8), (-41.0, -39.4), (-41.0, -35.6), (-46.5, -33.6), (-51.5, -33.6)], 4)
vin = [(-38.4, -39.5), (-18.0, -39.5), (-18.0, -31.0), (-20.0, -28.6), (-20.0, -22.0), (-19.3, -21.0), (-19.3, -14.9), (-24.3, -14.9), (-24.3, -28.6), (-22.7, -30.0), (-22.7, -37.4), (-31.8, -37.4), (-31.8, -35.2), (-38.4, -35.2)]
zone("VIN", ["F.Cu"], vin, 4)
zone("VIN", ["In2.Cu"], [(-38.4, -39.5), (-18.0, -39.5), (-18.0, -22.0), (-25.4, -22.0), (-25.4, -30.0), (-31.8, -37.4), (-31.8, -35.2), (-38.4, -35.2)], 4)
sw = [(-33.2, -16.0), (-30.8, -18.6), (-25.4, -18.6), (-25.4, -14.65), (-20.75, -14.65), (-20.75, -13.6), (-19.6, -12.4), (-19.6, -3.35), (-24.7, -3.35), (-24.7, -9.0), (-26.5, -10.6), (-33.2, -13.8)]
# SW and LX must end where the inductor's own tabs end (3.3 mm): 0.25 mm further is the next turn. short_check.py guards this.
zone("SW", ["F.Cu"], sw, 5, solid=True); zone("LX", ["F.Cu"], box(-24.7, 3.35, -14.8, 9.7), 5, solid=True); zone("LX", ["In3.Cu", "B.Cu"], box(-24.7, 3.35, -19.4, 9.7), 5, solid=True)
zone("CR", ["F.Cu", "B.Cu"], [(-18.4, -12.2), (-9.1, -12.2), (-9.1, -10.1), (-14.2, -10.1), (-14.2, -4.6), (-18.4, -4.6)], 5, solid=True)
# 12 V side
zone("SR1_D", ["F.Cu"], [(14.4, -9.8), (17.9, -9.8), (17.9, -16.0), (19.3, -16.0), (19.3, -13.6), (25.2, -13.6), (25.2, -7.0), (19.2, -7.0), (18.6, -5.7), (14.4, -5.7)], 5, solid=True)
zone("SR2_D", ["F.Cu"], [(14.4, 9.8), (17.9, 9.8), (17.9, 15.6), (19.3, 15.6), (19.3, 13.4), (25.2, 13.4), (25.2, 7.0), (19.2, 7.0), (18.6, 5.7), (14.4, 5.7)], 5, solid=True)
zone("12V", ["F.Cu"], [(14.2, -2.3), (18.6, -2.3), (19.4, -4.4), (19.4, -6.4), (21.3, -6.4), (21.3, 6.4), (19.4, 6.4), (19.4, 4.4), (18.6, 2.3), (14.2, 2.3)], 5, solid=True)
zone("12V", ["B.Cu"], box(14.2, -2.3, 19.8, 2.3), 5, solid=True); zone("12V", ["In2.Cu"], box(18.9, -32.0, X1, Y1), 4); zone("12V", ["In4.Cu"], box(18.9, -10.5, X1, Y1), 4)
zone("12V", ["F.Cu"], box(33.2, -9.7, 38.3, -6.3), 5, solid=True); zone("12V", ["F.Cu"], box(36.0, 10.0, X1, Y1), 5); zone("12V", ["F.Cu"], box(27.8, -6.4, 30.2, -3.5), 5, solid=True); zone("12V", ["F.Cu"], box(27.8, 3.5, 30.2, 6.4), 5, solid=True)
row = lambda a, z, n: [a + (z - a) * i / (n - 1) for i in range(n)]
via("12V", *grid([19.25], row(-3.6, 3.6, 9)), *grid([29.7], (-5.8, -4.9, -4.0, 4.0, 4.9, 5.8)), *grid([33.8], (-9.1, -8.2, -7.3)), *[(x, 10.7) for x in row(37.0, 43.6, 7)], (38.2, -2.3), (34.2, -14.6), (28.4, -30.5), (36.7, -24.7))
via("GND", *grid([24.5], row(-5.9, 5.9, 8)), *grid([27.7], (-10.9, -10.0, -9.1, -8.2, 9.5, 10.4, 11.3, 12.2)), (32.7, -0.64), (34.6, 1.9), (26.9, 0.64), (40.8, -0.64), (24.9, -23.0), (27.9, -19.9))
track("12V", [(38.2, -2.3), "C21.1", "U4.7"], 0.4); track("12V", [(34.2, -14.6), "R17.1"], 0.4); track("12V", [(28.4, -30.5), "D4.1"], 0.4); track("12V", ["R18.1", (36.7, -24.7), "TP3.1"], 0.3)
track("GND", ["U4.2", (32.7, -0.64)], 0.4); track("GND", ["U4.5", (34.6, 1.9)], 0.4)
track("VG1", ["U4.1", (31.12, -11.0), "R13.1"], 0.4); track("G3", ["R13.2", "Q3.4"], 0.4)
track("VG2", ["U4.8", (34.5, -1.9), (33.6, -1.0), (33.6, 3.6), (31.3, 5.9), "R14.1"], 0.4); track("G4", ["R14.2", "Q4.4"], 0.4); track("REG", ["C22.1", "U4.3"], 0.4)
via("SR1_D", (30.0, 1.9), (22.6, -7.45)); track("SR1_D", ["U4.4", (30.0, 1.9)], 0.25); track("SR1_D", [(30.0, 1.9), (30.6, 1.3), (30.6, -6.9), (30.05, -7.45), (22.6, -7.45)], 0.25, "In3.Cu")
via("SR2_D", (37.5, 1.1), (22.6, 7.45)); track("SR2_D", ["U4.6", (37.5, 1.1)], 0.25); track("SR2_D", [(37.5, 1.1), (31.15, 7.45), (22.6, 7.45)], 0.25, "In3.Cu")
track("SNUB1", ["R15.2", "C23.1"], 0.4); track("SNUB2", ["R16.2", "C24.1"], 0.4); track("LED_A", ["R17.2", "D3.2"])
for y, n in ((-1, "SR1_D"), (1, "SR2_D")):
    zone(n, ["B.Cu"], [(14.4, y * 5.7), (25.2, y * 5.7), (25.2, y * 13.6), (18.4, y * 13.6), (18.4, y * 9.8), (14.4, y * 9.8)], 5, solid=True)
    via(n, *[(x, y * 13.05) for x in row(20.6, 24.6, 5)], *[(19.3, y * z) for z in (8.0, 9.0, 10.0, 11.0, 12.0)])
# feedback
track("OPTO_A", ["U5.1", "R21.1", "R20.2"]); track("TL_K", ["U5.2", "R21.2", (20.2, -22.0), (20.2, -23.6), "U6.1"]); track("TL_K", ["U6.1", "C35.2", "C34.2"])
track("V_LED", ["R20.1", "C32.1", "R19.2"]); track("VSENSE", ["R19.1", (30.3, -20.8), "TP4.1", (32.0, -24.7)]); track("VSENSE", ["R22.1", "R18.2"]); track("VSENSE", ["R24.1", (31.92, -24.7)])
track("TL_REF", ["U6.2", (25.9, -22.05), "R23.1", "R22.2", "C33.2", "R25.1"]); track("TL_REF", ["C35.1", (26.88, -25.9)]); track("COMP", ["C34.1", "R25.2"]); track("FF", ["C33.1", "R24.2"])
track("OVP_Z", ["R26.1", "D4.2"]); track("OVP_LED", ["U7.1", (18.4, -24.9), (18.4, -29.0), "R26.2"])
# bias supply
zone("VIN", ["F.Cu"], [(-48.2, -21.7), (-45.0, -21.7), (-45.0, -21.05), (-46.2, -21.05), (-46.2, -17.3), (-48.2, -17.3)], 5, solid=True); via("VIN", (-46.7, -19.0), (-46.7, -18.1), (-47.6, -19.4), (-49.2, -25.6))
via("VIN", *grid((-37.6, -36.6), (-36.0, -39.0)))
track("VIN", [(-37.2, -35.8), (-41.2, -31.8), (-46.7, -26.3), (-46.7, -18.1)], 1.5, "In2.Cu"); track("VIN", [(-46.7, -25.6), (-49.2, -25.6)], 0.5, "In2.Cu"); track("VIN", ["R1.1", (-49.2, -25.6)], 0.3)
track("EN_BIAS", ["R1.2", "R2.1", "U3.2"]); track("RT_BIAS", ["U3.4", "R3.1"]); track("SW_BIAS", ["U3.8", (-37.85, -23.9)], 0.6); track("SW_BIAS", ["C4.2", (-37.6, -23.2)], 0.4)
track("BOOT_BIAS", ["U3.7", "C4.1"], 0.3); track("FB_BIAS", ["U3.5", "R4.2", "R5.1"]); zone("VCC", ["F.Cu"], box(-34.2, -28.4, -30.3, -23.0), 5, solid=True); track("VCC", ["R4.1", (-34.9, -19.6), (-34.9, -21.9), (-34.0, -22.9)], 0.3)
via("VCC", (-32.0, -24.4), (-32.0, -25.4), (-13.08, -26.1), (-7.4, -20.36), (-7.4, -17.3), (5.2, -24.43))
track("VCC", [(-32.0, -24.4), (-32.0, -28.6), (-30.7, -29.9), (-14.2, -29.9), (-13.08, -28.8), (-13.08, -26.1), (-7.4, -26.1), (-7.4, -17.3)], 0.6, "In3.Cu"); track("VCC", [(-7.4, -26.1), (4.6, -26.1), (5.2, -25.5), (5.2, -24.43)], 0.4, "In3.Cu")
track("VCC", ["U2.1", "C9.1", (-13.08, -26.1)], 0.4); track("VCC", ["U1.7", (-7.4, -20.36)], 0.4); track("VCC", ["C7.1", (-7.4, -17.3)], 0.4); track("VCC", ["U7.4", (5.2, -24.43)], 0.4)
# driver and gates
track("LO", ["U2.8", (-9.82, -24.0)], 0.4); via("LO", (-9.82, -24.0), (-33.76, -21.5)); track("LO", [(-9.82, -24.0), (-16.5, -21.4), (-33.76, -21.4)], 0.8, "In3.Cu"); track("LO", ["R10.1", (-33.76, -21.5)], 0.4)
track("GL", ["R10.2", "Q2.4"], 0.5); track("HO", ["U2.3", (-18.25, -20.365), (-18.25, -18.9), "R9.1"], 0.25); track("GH", ["R9.2", "Q1.4"], 0.4); track("HB", ["U2.2", "C10.1"], 0.25)
track("SW", ["U2.4", "C10.2"], 0.25); track("SW", [(-16.0, -19.2), (-16.0, -18.2)], 0.4); via("SW", (-16.0, -18.2), (-20.1, -12.0), (-20.1, -11.0)); track("SW", [(-16.0, -18.2), (-16.0, -17.0), (-20.1, -12.9), (-20.1, -11.0)], 0.8, "In3.Cu")
track("GD1", ["U1.8", "U2.5"]); track("GD2", ["U1.5", (-7.5, -22.9), (-8.2, -22.2), (-8.2, -21.0), "U2.6"])
track("PGND", ["U2.7", (-11.4, -21.64)], 0.4); track("PGND", ["U1.6", (-4.4, -21.64)], 0.4)
via("PGND", (-11.4, -21.64), (-4.4, -21.64), *grid([-27.5], (-22.7, -23.6, -24.5, -25.4, -26.3, -27.2, -28.1)), *grid([-16.7], (-23.0, -24.0, -25.0, -26.0, -27.0, -28.0)), *[(x, -15.35) for x in row(-15.2, -10.7, 6)])
via("VIN", *grid([-22.05], row(-28.4, -23.0, 7)), *grid((-20.4, -21.3, -22.2), (-37.9, -38.8)))
# controller
track("SS", ["U1.4", "C8.1"]); track("SS", ["U1.4", "TP2.1"]); track("OC", ["U1.3", (0.1, -21.635)]); track("OC", ["R27.2", (0.1, -26.9), (0.1, -25.35)]); track("OC", ["D2.2", (1.74, -17.0)]); track("OC", ["D2.2", "R12.1", "C20.1"])
via("OC", (0.1, -21.635), (0.1, -25.35), (1.74, -17.0)); track("OC", [(0.1, -25.35), (0.1, -18.64), (1.74, -17.0)], 0.25, "In3.Cu")
track("RT", ["U1.2", "R7.1", "R8.1", "R28.1"])
# start-up helper
via("RT_H", (3.7, -23.3), (3.7, -28.0)); track("RT_H", ["R28.2", (3.7, -23.3)]); track("RT_H", [(3.7, -23.3), (3.7, -28.0)], 0.25, "B.Cu"); track("RT_H", [(3.7, -28.0), "Q5.4"])
track("SS", ["TP2.1", (-1.0, -28.6), (-0.3, -29.3), "Q5.2"]); track("SS_F", ["Q5.1", (1.4, -29.95), (1.6, -29.75), (1.6, -29.5), (1.8, -29.3), "Q5.5"]); track("SS_F", ["Q5.1", "R29.1"])
via("VCC", (3.4, -30.6)); track("VCC", [(4.6, -26.1), (4.6, -29.4), (3.4, -30.6)], 0.4, "In3.Cu"); track("VCC", [(3.4, -30.6), "Q5.6"])
track("DT", ["U1.1", "R6.1"]); track("RT_OPTO", ["R8.2", (4.0, -21.6), "U5.4"]); track("OVP_E", ["R27.1", "U7.3"])
track("OC_S", ["C19.2", "R11.1"]); track("OC_A", ["R11.2", "D2.3"]); track("CR", ["C19.1", (-7.6, -15.6), "TP5.1"], 0.3); via("CR", (-8.6, -15.2)); track("CR", ["TP5.1", (-8.6, -15.2)], 0.3); track("CR", [(-8.6, -15.2), (-9.4, -14.4), (-9.4, -11.5)], 0.4, "B.Cu")
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones())

# ground stitching: a via wherever every layer has room for one, on a 2.5 mm grid
fills = {n: {z.GetFirstLayer(): z for z in b.Zones() if z.GetNetname() == n and z.GetAssignedPriority() == 0 and not z.GetIsRuleArea()} for n in ("PGND", "GND")}
padbox = [(d.GetNetname(), d.GetBoundingBox()) for f in b.GetFootprints() for d in f.Pads()]
def clear(n, p, r=0.55):
    pts = [p] + [pcbnew.VECTOR2I(int(p.x + mm(r * math.cos(k * math.pi / 4))), int(p.y + mm(r * math.sin(k * math.pi / 4)))) for k in range(8)]; z = fills[n]
    ok = sum(all(z[l].GetFilledPolysList(l).Contains(q) for q in pts) for l in z)
    if not z[L["F.Cu"]].GetFilledPolysList(L["F.Cu"]).Contains(p) or ok < 3: return False
    for m, q in padbox:
        if q.GetInflated(mm(0.45)).Contains(p): return False
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            if (t.GetPosition() - p).EuclideanNorm() < mm(0.95): return False
        elif t.GetNetname() != n and t.HitTest(p, mm(0.55)): return False
    for zz in b.Zones():
        if zz.GetAssignedPriority() > 0 and zz.GetNetname() != n:
            for l in zz.GetLayerSet().Seq():
                fp = zz.GetFilledPolysList(l)
                if any(fp.Contains(q) for q in pts): return False
    return True
new = 0; y = EDGE[1] + 1.2
while y < EDGE[3] - 1:
    x = EDGE[0] + 1.2
    while x < EDGE[2] - 1:
        for n in ("PGND", "GND"):
            if clear(n, V(x, y)): via(n, (x, y)); new += 1
        x += 2.4
    y += 2.4
print("stitching vias:", new)
def text(s, x, y, h=1.0, layer=pcbnew.F_SilkS, just=0):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(V(x, y)); t.SetLayer(layer); t.SetTextSize(pcbnew.VECTOR2I(mm(h), mm(h))); t.SetTextThickness(mm(0.15)); t.SetMirrored(layer == pcbnew.B_SilkS); b.Add(t)
text("+", -46.6, -39.9, 1.2); text("42-56V IN 5A FUSE", -46.5, -27.0, 0.9); text("GND", -45.0, -29.6, 0.8); text("12V 10A OUT", 40.6, 3.0, 0.9); text("+", 34.0, 14.6, 1.2); text("GND", 33.4, 7.0, 0.8)
text("PLANAR LLC 48V TO 12V 120W", 25.0, -36.6, 1.2); text("CORES 2x E22/6/16/R-3C95 + 2x PLT22/16/2.5/S-3C95", 26.6, -34.4, 0.8)
text("0.127mm FILM UNDER ALL LEGS", -0.4, 15.2, 0.9); text("0.127mm FILM UNDER ALL LEGS", -38.9, 15.2, 0.9)
text("FUNCTIONAL INSULATION ONLY", 11.0, -32.4, 0.8); text("48V SIDE", 3.0, -39.0, 1.0); text("12V SIDE", 20.5, -39.0, 1.0)
for x in (-38.9, 0): text("Plate PLT22/16/2.5/S-3C95 this side", x, 15.0, 0.9, pcbnew.B_SilkS)
bad = [(n, t.GetNetname(), t.GetPosition().x / 1e6 - OX, t.GetPosition().y / 1e6 - OY) for t, n in want if t.GetNetname() != n]
if bad: sys.exit("KiCad moved these to another net, so they touch it: %s" % bad)
# reference texts: the first free spot round each part, clear of pads, other parts' outlines and other texts
bb = lambda i: i.GetBoundingBox()
pads = [bb(d) for f in b.GetFootprints() for d in f.Pads()]; busy = [bb(d) for d in b.GetDrawings() if d.GetClass() == "PCB_TEXT"]
cut = [bb(g) for f in b.GetFootprints() for g in f.GraphicalItems() if g.GetLayer() == pcbnew.Edge_Cuts]
body = {f.GetReference(): (f.GetCourtyard(pcbnew.F_CrtYd).BBox() if f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() else bb(f)) for f in b.GetFootprints()}
edge = pcbnew.BOX2I(V(EDGE[0] + .4, EDGE[1] + .4), pcbnew.VECTOR2I(mm(EDGE[2] - EDGE[0] - .8), mm(EDGE[3] - EDGE[1] - .8))); lost = []
gap = lambda p, q: math.hypot(max(0, p.GetLeft() - q.GetRight(), q.GetLeft() - p.GetRight()), max(0, p.GetTop() - q.GetBottom(), q.GetTop() - p.GetBottom()))      # a label must sit closest to its own part
for f in sorted(b.GetFootprints(), key=lambda f: body[f.GetReference()].GetWidth()):
    r = f.GetReference(); t = f.Reference()
    if r[0] == "H": continue
    t.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8))); t.SetTextThickness(mm(0.15)); t.SetKeepUpright(False); c = body[r]; ok = False
    for ring in (0.55, 0.8, 1.2, 1.8, 2.6):
        for ang in (0, 90):
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0), (-.6, -1), (.6, -1), (-.6, 1), (.6, 1)):
                h = mm(0.75 if (ang == 0) == (dx != 0 and abs(dx) == 1) else 0)
                t.SetTextAngleDegrees(ang); t.SetPosition(pcbnew.VECTOR2I(int(c.Centre().x + dx * (c.GetWidth() / 2 + mm(ring)) + (h if dx == 1 else -h if dx == -1 else 0)), int(c.Centre().y + dy * (c.GetHeight() / 2 + mm(ring)))))
                q = bb(t); q.Inflate(mm(0.08))
                if edge.Contains(q) and not any(q.Intersects(o) for o in pads + busy + cut) and not any(q.Intersects(o) for k, o in body.items() if k != r) and all(gap(q, o) > gap(q, c) for k, o in body.items() if k != r): ok = True; break
            if ok: break
        if ok: break
    if ok: busy.append(bb(t))
    else: lost.append(r); t.SetLayer(pcbnew.F_Fab)
print("references with no free spot, moved to the assembly drawing:", lost)
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[3], b)

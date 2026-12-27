"""finish.py <in.kicad_pcb> <out.kicad_pcb>   (python with pcbnew, KiCad 10; rebuild.sh runs it in Docker)
After the last clean, before tools/fab/labels.py:
 1. thermal relief on the through-hole ground pins (0.3 mm gap, 0.5 mm spokes), so a hand iron can heat them; SMD pads stay solid
 2. a dashed line round the high-voltage area on both silkscreens, and a high-voltage sign (triangle and bolt) on each
 3. the labels that need an exact spot (tools/fab/labels.py keeps wider margins than these gaps have, and moves a text that does not fit)
 4. all pours filled again"""
import sys, math, pcbnew
from pcbnew import VECTOR2I, FromMM as MM, ToMM as mm
b = pcbnew.LoadBoard(sys.argv[1]); n = 0
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname() == "GND" and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL); n += 1
for z in b.Zones():
    if z.GetNetname() == "GND": z.SetThermalReliefGap(MM(0.3)); z.SetThermalReliefSpokeWidth(MM(0.5))
F, B = pcbnew.F_SilkS, pcbnew.B_SilkS
def line(a, c, ly, w=0.2):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT); s.SetStart(VECTOR2I(MM(a[0]), MM(a[1]))); s.SetEnd(VECTOR2I(MM(c[0]), MM(c[1]))); s.SetLayer(ly); s.SetWidth(MM(w)); b.Add(s)
def box(r, g): return (mm(r.GetLeft()) - g, mm(r.GetTop()) - g, mm(r.GetRight()) + g, mm(r.GetBottom()) + g)
pads = {F: [], B: []}
for f in b.GetFootprints():
    for p in f.Pads():
        if p.IsOnLayer(pcbnew.F_Cu) or p.GetDrillSize().x: pads[F].append(box(p.GetBoundingBox(), 0.25))
        if p.IsOnLayer(pcbnew.B_Cu) or p.GetDrillSize().x: pads[B].append(box(p.GetBoundingBox(), 0.25))
    for g in f.GraphicalItems():
        if g.GetLayer() == F: pads[F].append(box(g.GetBoundingBox(), 0.1)) if mm(g.GetBoundingBox().GetWidth()) < 3 else None
    if f.GetReference().startswith("L"): pads[F].append(box(f.GetCourtyard(pcbnew.F_CrtYd).BBox(), -0.3))
EDGE = [(129.4, 100.5), (129.4, 113.75), (137.0, 113.75), (137.0, 111.7), (145.3, 111.7), (145.3, 114.75), (146.6, 114.75), (146.6, 128.8), (133.15, 128.8), (133.15, 131.75), (130.1, 131.75), (130.1, 134.72), (133.1, 134.72), (133.1, 139.5)]
for ly in (F, B):
    for (x0, y0), (x1, y1) in zip(EDGE, EDGE[1:]):
        L = math.hypot(x1 - x0, y1 - y0); k = max(1, round(L / 1.4))
        for i in range(k):
            t0, t1 = i / k, (i + 0.7) / k; a = (x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0); c = (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)
            q = (min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1]))
            if not any(q[0] < p[2] and p[0] < q[2] and q[1] < p[3] and p[1] < q[3] for p in pads[ly]): line(a, c, ly)
def sign(cx, cy, s, ly):                                   # triangle of side s (mm) centred on cx, cy, with a bolt in it
    h = s * 0.866; T = [(cx, cy - h * 0.6), (cx + s / 2, cy + h * 0.4), (cx - s / 2, cy + h * 0.4)]; w = max(0.15, s * 0.06)
    for i in range(3): line(T[i], T[(i + 1) % 3], ly, w)
    k = s / 10; m = -1 if ly == B else 1
    P = [(0.7, -3.0), (-1.0, 0.4), (0.5, 0.1), (-0.6, 2.6)]
    for a, c in zip(P, P[1:]): line((cx + m * a[0] * k, cy + a[1] * k), (cx + m * c[0] * k, cy + c[1] * k), ly, max(0.15, s * 0.07))
SIGNS = [(153.2, 133.6, 2.8, F), (149.8, 122.0, 5.2, B)]
for s in SIGNS: sign(*s)
# spaces round a name: labels.py deletes a text that is word for word one of its own
TEXTS = [("+12V IN", 108.6, 101.2, 0.8, 0), ("9-16V", 108.6, 102.6, 0.8, 0), (" DANGER ", 161.3, 107.0, 1.0, 0), ("HV 171V DC", 161.3, 108.45, 0.8, 0),
         ("OUT2", 153.55, 113.45, 0.8, 90), (" 2 OUT1 ", 162.0, 132.9, 0.8, 0), (" 1 GND ", 162.0, 131.5, 0.8, 0), ("R212", 131.3, 128.7, 0.8, 0),
         (" GND ", 123.5, 135.42, 0.8, 0), (" 3V3 ", 126.04, 135.42, 0.8, 0), ("SDA", 128.58, 135.42, 0.8, 0), ("SCL", 131.12, 135.42, 0.8, 0)]
for t, x, y, h, ang in TEXTS:
    q = pcbnew.PCB_TEXT(b); q.SetText(t); q.SetLayer(F); q.SetTextSize(VECTOR2I(MM(h), MM(h))); q.SetTextThickness(MM(0.13)); q.SetPosition(VECTOR2I(MM(x), MM(y)))
    q.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); q.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER); q.SetTextAngleDegrees(ang); b.Add(q)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(sys.argv[2]); print("finish:", n, "ground pins with thermal relief,", len(SIGNS), "signs")

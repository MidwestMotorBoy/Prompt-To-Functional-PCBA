"""silk.py <in.kicad_pcb> <out.kicad_pcb>       (KiCad's python: pcbnew)
Readable silkscreen for the KVM board: every reference 0.8 mm high, moved to the first spot beside its part that is
clear of pads, holes, part outlines and the other texts, inside the board; hidden when there is none (the assembly
drawing on the Fab layer keeps it). Then the words a user needs at the connectors, the button and the headers."""
import sys, pcbnew
MM, mm = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); eb = b.GetBoardEdgesBoundingBox(); F = pcbnew.F_SilkS
H, T = 0.8, 0.15


def box(i, g=0.0):
    r = i.GetBoundingBox(); return (mm(r.GetLeft()) - g, mm(r.GetTop()) - g, mm(r.GetRight()) + g, mm(r.GetBottom()) + g)


def hit(a, c): return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]


taken = []
for f in b.GetFootprints():
    for p in f.Pads(): taken.append(box(p, 0.1))
    for g in f.GraphicalItems():
        if g.GetLayer() == F and not isinstance(g, pcbnew.PCB_TEXT):
            r = box(g, 0.05)
            if min(r[2] - r[0], r[3] - r[1]) < 1.5: taken.append(r)
            else: taken += [(r[0], r[1], r[2], r[1] + 0.2), (r[0], r[3] - 0.2, r[2], r[3]), (r[0], r[1], r[0] + 0.2, r[3]), (r[2] - 0.2, r[1], r[2], r[3])]
for f in b.GetFootprints():             # no text under a part's body: it would be hidden once the part is on
    if f.GetReference()[0] in "CLUYDFQ" and f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount():
        r = f.GetCourtyard(pcbnew.F_CrtYd).BBox(); r = tuple(mm(v) for v in (r.GetLeft(), r.GetTop(), r.GetRight(), r.GetBottom()))
        if (r[2] - r[0]) * (r[3] - r[1]) > 6: taken.append((r[0] + 0.3, r[1] + 0.3, r[2] - 0.3, r[3] - 0.3))
taken += [box(t, 0.05) for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetDrillValue() > MM(0.35)]
inside = (mm(eb.GetLeft()) + 0.4, mm(eb.GetTop()) + 0.4, mm(eb.GetRight()) - 0.4, mm(eb.GetBottom()) - 0.4)
free = lambda r: r[0] > inside[0] and r[1] > inside[1] and r[2] < inside[2] and r[3] < inside[3] and not any(hit(r, q) for q in taken)

LABELS = (("HDMI OUT", 116, 116.9 + 1.4), ("HDMI 1", 134.0, 117.6), ("HDMI 2", 152.0, 117.6), ("USB 1", 170, 104), ("USB 2", 187, 104), ("12V 2.5A", 208.4, 110.5),
          ("USB-A 1/2", 163.0, 169.5), ("USB-A 3/4", 180.7, 169.5), ("SELECT", 118, 165.6), ("KVM", 125, 140), ("SWD", 106.2, 140.4), ("REMOTE", 107.2, 156.5))
for s, x, y in LABELS:
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(F); big = 2.5 if s == "KVM" else 1.2
    t.SetTextSize(pcbnew.VECTOR2I(MM(big), MM(big))); t.SetTextThickness(MM(big * 0.15))
    spots = [(x + dx * k, y + dy * k) for k in [0] + [i * 0.5 for i in range(1, 13)] for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, 1))]
    for q in spots:
        t.SetPosition(pcbnew.VECTOR2I(MM(q[0]), MM(q[1])))
        if free(box(t, 0.1)): b.Add(t); taken.append(box(t, 0.1)); break
    else: print("no room for label", s)

moved = hidden = 0
for f in sorted(b.GetFootprints(), key=lambda f: -len(f.Pads())):
    r = f.Reference(); ref = f.GetReference()
    for t in f.GraphicalItems():
        if isinstance(t, pcbnew.PCB_TEXT) and t.GetLayer() == F: t.SetVisible(False) if hasattr(t, "SetVisible") else None
    if ref.startswith("H") or not len(f.Pads()): r.SetVisible(False); continue
    r.SetLayer(F); r.SetVisible(True); r.SetTextSize(pcbnew.VECTOR2I(MM(H), MM(H))); r.SetTextThickness(MM(T)); r.SetKeepUpright(True)
    xs = [box(p) for p in f.Pads()]; c = (min(q[0] for q in xs), min(q[1] for q in xs), max(q[2] for q in xs), max(q[3] for q in xs))
    cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2; done = False
    for g in (0.25, 0.45, 0.7, 1.0, 1.4):
        for ang in (0, 90):
            r.SetTextAngleDegrees(ang); w = len(ref) * H * 0.95; a, d = (w / 2, H / 2) if not ang else (H / 2, w / 2)
            sl = [k * 0.4 for k in (0, 1, -1, 2, -2, 3, -3)]
            for q in [(cx + s, c[1] - g - d) for s in sl] + [(cx + s, c[3] + g + d) for s in sl] + [(c[0] - g - a, cy + s) for s in sl] + [(c[2] + g + a, cy + s) for s in sl]:
                r.SetPosition(pcbnew.VECTOR2I(MM(q[0]), MM(q[1])))
                if free(box(r)): done = True; break
            if done: break
        if done: break
    if done: taken.append(box(r, 0.05)); moved += 1
    else: r.SetVisible(False); hidden += 1; print("hidden", ref)
b.Save(sys.argv[2]); print("references placed", moved, "hidden", hidden)

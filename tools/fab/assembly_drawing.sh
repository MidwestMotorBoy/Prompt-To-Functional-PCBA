#!/bin/bash
# assembly_drawing.sh <board.kicad_pcb> <out.pdf>: a page a person can read: part outlines, pads and reference names from the top, board size only. Needs Docker and cairosvg (pip).
set -e; B=$(realpath "$1"); O=$(realpath -m "$2"); W=$(mktemp -d); cp "$B" "$W/a.kicad_pcb"
cat > "$W/t.py" <<'P'
import pcbnew, math
b = pcbnew.LoadBoard("/w/a.kicad_pcb"); mm = pcbnew.FromMM; V = pcbnew.VECTOR2I
box = {}
for f in b.GetFootprints():
    q = [p.GetPosition() for p in f.Pads()]; h = [max(p.GetSize().x, p.GetSize().y) / 2 for p in f.Pads()]
    if q: box[f.GetReference()] = (min(a.x - r for a, r in zip(q, h)), min(a.y - r for a, r in zip(q, h)), max(a.x + r for a, r in zip(q, h)), max(a.y + r for a, r in zip(q, h)))
hits = lambda x, y, w, h, me: sum(1 for r, k in box.items() if r != me and k[0] < x + w and k[2] > x - w and k[1] < y + h and k[3] > y - h)
for f in b.GetFootprints():
    ref = f.GetReference(); name = str(f.GetFPID().GetLibItemName())
    for t in list(f.GraphicalItems()):
        if hasattr(t, "GetText"): f.Remove(t)
    for t in (f.Reference(), f.Value()): t.SetLayer(pcbnew.Dwgs_User)
    if ref not in box or name.startswith("MountingHole"): continue
    x0, y0, x1, y1 = box[ref]; x, y = (x0 + x1) // 2, (y0 + y1) // 2; tall = y1 - y0 > 1.3 * (x1 - x0)
    size = .62 if max(x1 - x0, y1 - y0) < mm(4) else .9; w, h = mm(size * len(ref) * .45), mm(size * .6)
    if name.startswith(("D_", "TestPoint")):          # the body holds a symbol: write beside it
        o = mm(1.15 if "SOD-323" in name else 1.7 if "SOD-123" in name else 3.6 if "SM" in name else 1.4)
        x, y = min(((x + a * (o + w - h), y + c * o) for a, c in ((0, -1), (0, 1), (1, 0), (-1, 0))), key=lambda p: hits(p[0], p[1], w, h, ref)); tall = False
    t = pcbnew.PCB_TEXT(b); t.SetText(ref); t.SetLayer(pcbnew.F_Fab); t.SetPosition(V(int(x), int(y))); t.SetTextSize(V(mm(size), mm(size))); t.SetTextThickness(mm(size * .15))
    if tall: t.SetTextAngle(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    b.Add(t)
b.Save("/w/a.kicad_pcb")
P
docker run --rm -u 0 -v "$W:/w" kicad/kicad:10.0 sh -c 'python3 /w/t.py 2>/dev/null >/dev/null; kicad-cli pcb export svg -l F.Mask,F.Fab,Edge.Cuts --mode-single --page-size-mode 2 --exclude-drawing-sheet -o /w/a.svg /w/a.kicad_pcb >/dev/null; chmod -R a+rw /w'
python3 - "$W/a.svg" "$O" <<'P'
import re, sys, cairosvg
s = open(sys.argv[1]).read()
s = re.sub("#D864FF", "#dddddd", s, flags=re.I); s = re.sub("#AFAFAF", "#202020", s, flags=re.I); s = re.sub("#D0D2CD", "#000000", s, flags=re.I)
w, h = (float(x) for x in re.search(r'viewBox="0(?:\.0+)? 0(?:\.0+)? ([\d.]+) ([\d.]+)"', s).groups()); m = 5         # margin for parts that hang over the edge
s = re.sub(r'width="[\d.]+mm" height="[\d.]+mm" viewBox="[^"]+"', f'width="{w + 2 * m}mm" height="{h + 2 * m}mm" viewBox="{-m} {-m} {w + 2 * m} {h + 2 * m}"', s, count=1)
cairosvg.svg2pdf(bytestring=s.encode(), write_to=sys.argv[2], scale=2, background_color="white")
P
rm -rf "$W"

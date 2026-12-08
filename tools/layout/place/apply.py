"""apply.py <in.kicad_pcb> <out.kicad_pcb> [placement.json] [--strip]      (KiCad's python: needs pcbnew)
Same call form as tools/floorplan/apply_placement.py, plus flips: moves footprints to a placement
{ref: [x, y, turn] or [x, y, turn, side]} (turn relative to the input board; side "F"/"B" other than the part's
side flips it: local x mirrored first, then turned, as plib.py computes). With --strip every track, via and copper
pour is removed first (keep-outs stay). A keep-out that forbids pours but not parts, on every copper layer and
centred inside one part's courtyard, moves (and flips) with that part. Each moved part is checked pad by pad against
the computed spots; any pad off by over 0.01 mm stops the run (exit 1). The .kicad_pro / .kicad_dru beside the
output are kept as they were."""
import sys, json, os, pcbnew
# KiCad breaks ties between zones of equal priority by their ids, and ids are random: two builds of the same
# files then fill differently. Seed the id generator from what this call is asked to do.
import zlib; pcbnew.KIID.SeedGenerator(zlib.crc32(" ".join([os.path.basename(a) for a in sys.argv]).encode()) & 0x7fffffff)
a = [x for x in sys.argv[1:] if not x.startswith("--")]; strip = "--strip" in sys.argv
P = {r: v for r, v in (json.load(open(a[2])) if len(a) > 2 else {}).items() if not r.startswith("_")}
mm = pcbnew.ToMM; FM = pcbnew.FromMM; src = a[0]
def rot(x, y, q):
    for _ in range(q % 4): x, y = -y, x
    return x, y
if strip:                      # by text: removing tracks through pcbnew crashes KiCad 10's python
    out, block = [], None
    for line in open(a[0], encoding="utf-8"):
        if block is None and line.rstrip("\n") in ("\t(segment", "\t(via", "\t(arc", "\t(zone"): block = [line]; continue
        if block is None: out.append(line); continue
        block.append(line)
        if line.rstrip("\n") == "\t)":
            if block[0].strip() == "(zone" and any("(keepout" in l for l in block): out += block
            block = None
    src = a[1][:-10] + "_bare.kicad_pcb"; open(src, "w", encoding="utf-8").write("".join(out))
keep = {}
for e in ("kicad_pro", "kicad_dru"):
    f = a[1][:-10] + "." + e
    if os.path.exists(f): keep[f] = open(f, "rb").read()
b = pcbnew.LoadBoard(src); ncu = b.GetCopperLayerCount(); own = {}; drop = []
for z in b.Zones():
    if not z.GetIsRuleArea() or z.GetDoNotAllowFootprints() or not z.GetDoNotAllowZoneFills(): continue
    if len([l for l in z.GetLayerSet().Seq() if pcbnew.IsCopperLayer(l)]) < ncu:
        if strip: drop.append(z)
        continue
    c = z.GetBoundingBox().Centre(); inside = [(f.GetBoundingBox(False).GetArea(), f) for f in b.GetFootprints() if f.GetBoundingBox(False).Contains(c)]
    if inside: own.setdefault(min(inside, key=lambda t: t[0])[1].GetReference(), []).append(z)
for z in drop: b.Remove(z)
fps = {f.GetReference(): f for f in b.GetFootprints()}
missing = [r for r in P if r not in fps]
if missing: sys.exit("placement refs not on the board: %s" % missing)
bad = []; flipped = []
for r, v in P.items():
    f = fps[r]; x, y = float(v[0]), float(v[1]); q = int(round(float(v[2]))) // 90 % 4
    cur = "B" if f.GetLayer() == pcbnew.B_Cu else "F"
    side = str(v[3])[:1] if len(v) > 3 and v[3] else cur; flip = side != cur
    p0 = f.GetPosition(); want = {}
    for pad in f.Pads():
        lx, ly = mm(pad.GetPosition().x - p0.x), mm(pad.GetPosition().y - p0.y)
        if flip: lx = -lx
        lx, ly = rot(lx, ly, q); want.setdefault(pad.GetNumber(), []).append((x + lx, y + ly))
    zl = []
    for z in own.get(r, []):
        o = z.Outline(); pts = []
        for i in range(o.TotalVertices()):
            vv = o.CVertex(i); lx, ly = mm(vv.x - p0.x), mm(vv.y - p0.y)
            if flip: lx = -lx
            lx, ly = rot(lx, ly, q); pts.append((x + lx, y + ly))
        zl.append((z, pts))
    f.SetPosition(pcbnew.VECTOR2I(FM(x), FM(y)))
    if flip: f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT); flipped.append(r)
    ok = lambda: all(min(abs(mm(pad.GetPosition().x) - wx) + abs(mm(pad.GetPosition().y) - wy) for wx, wy in want[pad.GetNumber()]) < 0.01 for pad in f.Pads())
    o0 = f.GetOrientationDegrees(); hit = False
    for k in ((0, -1, 1, 2, -2, 3, -3) if flip else (-q, q, 0, 2, -2, 1, -1, 3, -3)):
        f.SetOrientationDegrees(o0 + 90 * k)
        if ok(): hit = True; break
    if not hit: bad.append(r); print("pad mismatch", r)
    if (f.GetLayer() == pcbnew.B_Cu) != (side == "B"): bad.append(r); print("side wrong", r)
    for z, pts in zl:
        o = z.Outline()
        for i, (px, py) in enumerate(pts): o.SetVertex(i, pcbnew.VECTOR2I(FM(px), FM(py)))
        z.UnHatchBorder(); z.HatchBorder()
if bad: sys.exit("%d footprints did not land where the placement puts them: %s" % (len(set(bad)), sorted(set(bad))))
b.Save(a[1])
for f, data in keep.items(): open(f, "wb").write(data)      # pcbnew's Save rewrites the project file; put it back
if strip: os.remove(src)
print("%s: %d footprints placed, %d flipped%s" % (a[1], len(P), len(flipped), (" " + " ".join(flipped[:30])) if flipped else ""))

"""silk_fix.py <board.kicad_pcb> [out.kicad_pcb] [--margin MM] [--keep-stuck] [--dry]       (KiCad's python: pcbnew)
Pull silkscreen back inside the board before fab. JLC trims silk that runs past the edge without asking, and
tools/fab/gerber_dfm.py fails a package that has any. For each footprint whose visible reference text sticks out
past the outline (or closer than --margin to it, default 0: KiCad's text box already has some air):
  - mounting holes and fiducials (no pads with nets): the reference is hidden (nobody reads "H1" on a board);
  - any other part: the reference moves to the first spot beside the part's courtyard (below, above, right, left,
    then the same turned 90 deg) that is inside the board and clear of every pad and of the other references;
  - no free spot: the reference is hidden (JLC would trim it anyway; this way the report says so), unless --keep-stuck.
Small footprint marks (pin-1 arrows, dots, up to 1.5 mm across) that stick out slide straight in until they are
inside. Larger footprint graphics (body outlines) are listed, not moved: fix those by hand or in the footprint. Writes in place unless an output is given. Run through tools/layout/kicad.sh in docker mode, e.g.
  tools/layout/kicad.sh <dir> "python3 silk_fix.py board.kicad_pcb\""""
import sys, argparse, pcbnew

ap = argparse.ArgumentParser(); ap.add_argument("pcb"); ap.add_argument("out", nargs="?"); ap.add_argument("--margin", type=float, default=0.0)
ap.add_argument("--dry", action="store_true"); ap.add_argument("--keep-stuck", action="store_true"); a = ap.parse_args()
b = pcbnew.LoadBoard(a.pcb); MM = pcbnew.FromMM; mm = pcbnew.ToMM
eb = b.GetBoardEdgesBoundingBox()
outline = pcbnew.SHAPE_POLY_SET()
try: ok_poly = b.GetBoardPolygonOutlines(outline, True)
except TypeError: ok_poly = b.GetBoardPolygonOutlines(outline)   # KiCad 9
have_poly = ok_poly and outline.OutlineCount() > 0
M = MM(a.margin)

rings = []   # board outline and cutouts as point lists (nm)
if have_poly:
    for i in range(outline.OutlineCount()):
        for ch in [outline.Outline(i)] + [outline.Hole(i, h) for h in range(outline.HoleCount(i))]:
            rings.append([(ch.CPoint(k).x, ch.CPoint(k).y) for k in range(ch.PointCount())])

def seg_d2(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    x, y = ax + t * dx - px, ay + t * dy - py; return x * x + y * y

def inside_pt(x, y):
    """inside the board (even-odd over outline and cutouts) and at least the margin from every edge"""
    c = False
    for r in rings:
        for k in range(len(r)):
            (ax, ay), (bx, by) = r[k], r[(k + 1) % len(r)]
            if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay): c = not c
            if seg_d2(x, y, ax, ay, bx, by) < M * M: return False
    return c

def box_inside(bb):
    if rings:
        # corners and edge midpoints (texts and silk shapes are small next to the board)
        xs, ys = (bb.GetLeft(), bb.GetCenter().x, bb.GetRight()), (bb.GetTop(), bb.GetCenter().y, bb.GetBottom())
        return all(inside_pt(x, y) for x in xs for y in ys)
    return bb.GetLeft() >= eb.GetLeft() + M and bb.GetRight() <= eb.GetRight() - M and bb.GetTop() >= eb.GetTop() + M and bb.GetBottom() <= eb.GetBottom() - M

def is_mech(fp):
    lib = str(fp.GetFPID().GetLibItemName()).lower()
    return "mountinghole" in lib or "fiducial" in lib or not any(p.GetNetname() for p in fp.Pads())

pads = [p.GetBoundingBox() for p in b.GetPads()]
def refbox(fp):
    t = fp.Reference(); return t.GetBoundingBox()
texts = {fp.GetReference(): refbox(fp) for fp in b.GetFootprints() if fp.Reference().IsVisible() and fp.Reference().GetLayer() == pcbnew.F_SilkS}

def clear(bb, me):
    g = pcbnew.BOX2I(bb.GetPosition(), bb.GetSize()); g.Inflate(MM(0.1))
    if any(g.Intersects(p) for p in pads): return False
    return not any(r != me and g.Intersects(t) for r, t in texts.items())

moved, hidden, stuck, graphics = [], [], [], []
for fp in b.GetFootprints():
    ref = fp.GetReference(); t = fp.Reference()
    for it in fp.GraphicalItems():
        if it.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS) or it.GetClass() in ("PCB_FIELD", "PCB_TEXT", "FP_TEXT"): continue
        bb = it.GetBoundingBox()
        if not box_inside(bb) and max(bb.GetWidth(), bb.GetHeight()) <= MM(1.5):
            # a small mark (pin-1 arrow, polarity dot): slide it straight in from the edge it crosses
            for step in range(1, 16):
                d = MM(0.1) * step
                for vx, vy in ((-d, 0), (d, 0), (0, -d), (0, d)):
                    nb = pcbnew.BOX2I(pcbnew.VECTOR2I(bb.GetX() + vx, bb.GetY() + vy), bb.GetSize())
                    if box_inside(nb):
                        it.Move(pcbnew.VECTOR2I(vx, vy)); moved.append("%s mark by (%.2f, %.2f) mm" % (ref, mm(vx), mm(vy))); break
                else: continue
                break
            bb = it.GetBoundingBox()
        if not box_inside(bb):
            graphics.append("%s %s at (%.2f, %.2f)" % (ref, it.GetClass(), mm(bb.GetCenter().x), mm(bb.GetCenter().y)))
    if not t.IsVisible() or t.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS) or box_inside(t.GetBoundingBox()): continue
    if is_mech(fp):
        t.SetVisible(False); hidden.append(ref); texts.pop(ref, None); continue
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    body = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False, False)
    old_pos, old_ang = t.GetTextPos(), t.GetTextAngle()
    cx, cyy = body.GetCenter().x, body.GetCenter().y
    gap = MM(0.2)
    done = False
    for ang in (0, 90):
        t.SetTextAngle(pcbnew.EDA_ANGLE(ang, pcbnew.DEGREES_T))
        tb = t.GetBoundingBox(); hw, hh = tb.GetWidth() // 2, tb.GetHeight() // 2
        for x, y in ((cx, body.GetBottom() + gap + hh), (cx, body.GetTop() - gap - hh), (body.GetRight() + gap + hw, cyy), (body.GetLeft() - gap - hw, cyy)):
            t.SetTextPos(pcbnew.VECTOR2I(int(x), int(y)))
            nb = t.GetBoundingBox()
            if box_inside(nb) and clear(nb, ref):
                moved.append("%s -> (%.2f, %.2f)%s" % (ref, mm(x), mm(y), " turned 90" if ang else "")); texts[ref] = nb; done = True; break
        if done: break
    if not done:
        t.SetTextPos(old_pos); t.SetTextAngle(old_ang); stuck.append(ref)
        if not a.keep_stuck: t.SetVisible(False); texts.pop(ref, None)

print("silk_fix: %d moved, %d references hidden (holes/fiducials), %d with no free spot, %d footprint graphics past the edge"
      % (len(moved), len(hidden), len(stuck), len(graphics)))
for m in moved: print("  moved", m)
if hidden: print("  hidden", ", ".join(hidden))
if stuck: print("  no free spot, %s:" % ("left as is" if a.keep_stuck else "hidden"), ", ".join(stuck))
for g in graphics: print("  graphic past the edge (fix by hand):", g)
if not a.dry and (moved or hidden or (stuck and not a.keep_stuck)): pcbnew.SaveBoard(a.out or a.pcb, b)
sys.exit(1 if (stuck and a.keep_stuck) or graphics else 0)

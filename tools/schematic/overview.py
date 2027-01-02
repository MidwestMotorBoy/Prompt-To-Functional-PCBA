"""overview.py: page 1 of a drawing of several pages, a block diagram; each box is a KiCad sheet (a double click opens it).

OVERVIEW = dict(title="...", purpose="one or two plain sentences: what the board does",
  boxes={"page": (x, y, w, h, "what the page holds")},                      units as on the pages, A3 = 165 x 117
  arrows=[([(x, y), ...], "what flows", (label x, label y)[, colour])],     the last point carries the arrow head
  words=[("text", x, y, size[, colour])], notes=["..."], barriers=[(x, y1, y2)])      the last three are optional
Lay the boxes out as the power flows, left to right; control below what it controls."""
from board import *
import board
def write(path, root, sheets, ov):
    o, bad = [], 0
    def text(s, x, y, size, color=GREY, just="left", bold=False): o.append(f'(text {q(s)} (exclude_from_sim no) (at {mm(x)} {mm(y)} 0) (effects (font (size {size} {size}){" (bold yes)" if bold else ""} {col(color)}) (justify {just} top)) (uuid {q(uid("ov", s, x, y))}))')
    def line(pts, c, w, dash="solid"): o.append(f'(polyline (pts {" ".join(f"(xy {mm(a)} {mm(b)})" for a, b in pts)}) (stroke (width {w}) (type {dash}) {col(c)}) (fill (type none)) (uuid {q(uid("ovl", pts, c))}))')
    def wrap(s, size, width):
        lines, cur = [], ""
        for wd in s.split():
            if cur and tw(cur + " " + wd, size) > width * U: lines.append(cur); cur = wd
            else: cur = (cur + " " + wd).strip()
        return lines + [cur]
    text(ov["title"], 6, 5.4, 4, (0, 0, 0), bold=True); text("\n".join(wrap(ov["purpose"], 2.2, 150)), 6, 9, 2.2)
    for x, a, b in ov.get("barriers", ()):
        for d in (-.15, .15): line([(x + d, a), (x + d, b)], (200, 0, 0), .4, dash="dash")
        text("SAFETY BARRIER", x, a - 2.2, 1.9, (200, 0, 0), "", True)
    for s, page, m in sheets:
        if s.name not in ov["boxes"]: print(f"  overview: no box for page {s.name}"); bad += 1; continue
        x, y, w, h, what = ov["boxes"][s.name]; c = s.side; lines = wrap(what, 1.9, w - 1.6)
        if len(lines) * 1.9 * 1.62 / U + 3 > h: print(f"  overview: the text of box {s.name} needs a height of {len(lines) * 1.9 * 1.62 / U + 3:.0f}"); bad += 1
        o.append(f'(sheet (at {mm(x)} {mm(y)}) (size {mm(w)} {mm(h)}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (stroke (width 0.5) (type solid) {col(c)}) (fill (color 255 255 255 1)) (uuid {q(s.uuid)}) '
                 f'(property "Sheetname" {q(m.TITLE_TEXT)} (at {mm(x)} {mm(y) - .8} 0) (effects (font (size 2 2) (bold yes) {col(c)}) (justify left bottom))) (property "Sheetfile" {q(s.name + ".kicad_sch")} (at {mm(x)} {mm(y + h) + 1} 0) (effects (font (size 1.27 1.27)) (justify left top) (hide yes))) '
                 f'(instances (project {q(board.PROJECT)} (path {q("/" + root)} (page {q(page)})))))')
        text("\n".join(lines), x + .8, y + .9, 1.9); text(f"page {page}", x + w - .8, y + h - 1.6, 1.8, c, "right", True)
    for pts, s, at, *c in ov["arrows"]:
        c = c[0] if c else ISO; (a, b), (e, f) = pts[-2:]; dx, dy = (e > a) - (e < a), (f > b) - (f < b); base = (e - dx * 1.1, f - dy * 1.1)
        line(pts[:-1] + [base], c, .5); [line([(e, f), (base[0] + dy * k / 10, base[1] + dx * k / 10)], c, .35) for k in range(-4, 5)]
        if s: text(s, *at, 1.8, c)
    for s, x, y, size, *c in ov.get("words", ()): text(s, x, y, size, c[0] if c else GREY, bold=True)
    if ov.get("notes"): text("\n".join(l for n in ov["notes"] for l in wrap(n, 2.2, 104)), 6, 84, 2.2)
    open(path, "w").write(f'(kicad_sch (version {VERSION}) (generator "sheets_by_hand") (generator_version "10.0") (uuid {q(root)}) (paper "A3") (title_block (title "Overview") (company {q(board.COMPANY)}) (comment 1 "Drawn by sheets/pages.py; the circuit itself is in top.py")) (lib_symbols)\n' + "\n".join(o) + '\n(sheet_instances (path "/" (page "1"))) (embedded_fonts no))\n')
    return bad

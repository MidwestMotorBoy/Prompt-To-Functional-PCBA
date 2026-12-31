"""The root page: the design as a block diagram; each box is a KiCad sheet (a double click opens it)."""
from lib import *
import json
# sheet: x, y, w, h, what it holds
BOX = {"mains": (18, 27, 24, 12, "Fuse, filter, inrush limiter, 15 V bias supplies"), "pfc_power": (52, 27, 24, 12, "Active bridge, boost converter, 390 V bus"),
       "bridge": (86, 27, 24, 12, "Four transistors at 150 kHz and the transformer"), "rectifier": (124, 27, 24, 12, "Rectifier, clamp, output filter, shunt"),
       "pfc_control": (52, 47, 24, 11, "Holds the bus at 390 V, sine-wave line current"), "bridge_control": (86, 47, 24, 11, "Phase-shift controller, demand across the barrier"),
       "loops": (124, 47, 24, 11, "The lower of voltage and current loop becomes DEMAND"), "start_logic": (86, 66, 24, 11, "Relay, start delays, bus monitor, RUN across the barrier"),
       "protection": (124, 66, 24, 11, "425 V trip, run gate, supplies, fan"), "mcu": (124, 85, 13, 11, "Set points, 1000 W limit"), "usb": (142, 85, 13, 11, "USB-C, isolator")}
ARROWS = [([(6, 33), (18, 33)], "120 V AC", (6.5, 30.8), LIVE), ([(42, 33), (52, 33)], "filtered\nmains", (43, 29.4), LIVE), ([(76, 33), (86, 33)], "390 V\nbus", (77, 29.4), LIVE),
          ([(110, 33), (124, 33)], "T302\n890 V", (111, 29.4), ISO), ([(148, 33), (159, 33)], "0 to 400 V", (149, 30.8), ISO), ([(73.5, 47), (73.5, 39)], "PFC_DRV", (67, 41.6), LIVE), ([(107.5, 47), (107.5, 39)], "DRV_A to DRV_D", (96, 41.6), LIVE),
          ([(145.5, 39), (145.5, 47)], "VOUT, ISENSE_OUT", (132, 41.6), ISO), ([(124, 53), (110, 53)], "DEMAND", (111, 50.8), ISO), ([(107.5, 66), (107.5, 58)], "BRIDGE_OFF", (98.5, 60.8), LIVE),
          ([(86, 72), (73.5, 72), (73.5, 58)], "holds the stage off\nuntil 0.45 s", (59.5, 68.4), LIVE), ([(124, 68), (119.5, 68), (119.5, 56), (110, 56)], "OVP_TRIP", (111, 56.6), ISO), ([(136, 85), (136, 80.5), (153, 80.5), (153, 53), (148, 53)], "set\npoints", (154, 65), ISO), ([(124, 72), (110, 72)], "RUN", (111, 69.8), ISO),
          ([(132.5, 85), (132.5, 77)], "MCU_RUN", (126, 79.8), ISO), ([(142, 91), (137, 91)], "", (0, 0), USB)]
def write(path, root, sheets, nl):
    o = []; ov = json.load(open(os.path.join(HERE, "../out/constraints.json")))["overview"]
    def text(s, x, y, size, color=GREY, just="left", bold=False): o.append(f'(text {q(s)} (exclude_from_sim no) (at {mm(x)} {mm(y)} 0) (effects (font (size {size} {size}){" (bold yes)" if bold else ""} {col(color)}) (justify {just} top)) (uuid {q(uid("ov", s, x, y))}))')
    def line(pts, c, w, fill="none", dash="solid"): o.append(f'(polyline (pts {" ".join(f"(xy {mm(a)} {mm(b)})" for a, b in pts)}) (stroke (width {w}) (type {dash}) {col(c)}) (fill (type {fill})) (uuid {q(uid("ovl", pts, c))}))')
    o.append(f'(rectangle (start {mm(117)} {mm(17)}) (end {mm(160.5)} {mm(98.5)}) (stroke (width -1) (type solid) {col((238, 244, 253))}) (fill (type color) {col((238, 244, 253))}) (uuid {q(uid("ovtint"))}))')
    text(ov["title"], 6, 5.4, 4, (0, 0, 0), bold=True)
    text("LIVE MAINS SIDE", 18, 18, 2.6, LIVE, bold=True); text("ISOLATED OUTPUT SIDE", 124, 18, 2.6, ISO, bold=True)
    for x, a, b in ((117, 17, 98.5), (139.5, 83.5, 97.5)):
        for d in (-.15, .15): line([(x + d, a), (x + d, b)], (200, 0, 0), .4, dash="dash")
    text("SAFETY BARRIER", 117, 14.8, 1.9, (200, 0, 0), "", True)
    for s, page, m in sheets:
        x, y, w, h, what = BOX[s.name]; c = USB if s.name == "usb" else ISO if x > 117 else LIVE
        o.append(f'(sheet (at {mm(x)} {mm(y)}) (size {mm(w)} {mm(h)}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (stroke (width 0.5) (type solid) {col(c)}) (fill (color 255 255 255 1)) (uuid {q(s.uuid)}) '
                 f'(property "Sheetname" {q(m.TITLE_TEXT)} (at {mm(x)} {mm(y) - .8} 0) (effects (font (size 2 2) (bold yes) {col(c)}) (justify left bottom))) (property "Sheetfile" {q(s.name + ".kicad_sch")} (at {mm(x)} {mm(y + h) + 1} 0) (effects (font (size 1.27 1.27)) (justify left top) (hide yes))) '
                 f'(instances (project {q(PROJECT)} (path {q("/" + root)} (page {q(page)})))))')
        lines, cur = [], ""
        for wd in what.split():
            if cur and tw(cur + " " + wd, 1.9) > (w - 1.6) * U: lines.append(cur); cur = wd
            else: cur = (cur + " " + wd).strip()
        text("\n".join(lines + [cur]), x + .8, y + .9, 1.9); text(f"page {page}", x + w - .8, y + h - 1.6, 1.8, c, "right", True)
    for pts, s, at, c in ARROWS:
        (a, b), (e, f) = pts[-2:]; dx, dy = (e > a) - (e < a), (f > b) - (f < b); base = (e - dx * 1.1, f - dy * 1.1)
        line(pts[:-1] + [base], c, .5); [line([(e, f), (base[0] + dy * k / 10, base[1] + dx * k / 10)], c, .35) for k in range(-4, 5)]
        if s: text(s, *at, 1.8, c)
    lines = []
    for n in ov["notes"][:-1]:
        cur = ""; n = n.replace("AC Input, Power Factor Stage, Isolated Bridge and Primary Control are", "everything on pages 3 to 8 left of the barrier is")
        for wd in n.split():
            if cur and tw(cur + " " + wd, 2.2) > 104 * U: lines.append(cur); cur = wd
            else: cur = (cur + " " + wd).strip()
        lines.append(cur)
    text("\n".join(lines), 6, 84, 2.2)
    open(path, "w").write(f'(kicad_sch (version {VERSION}) (generator "acdc1k_sheets") (generator_version "10.0") (uuid {q(root)}) (paper "A3") (title_block (title "Overview") (company "acdc1k: 1000 W isolated supply") (comment 1 "Drawn by sheets/overview.py; the circuit itself is in top.py")) (lib_symbols)\n' + "\n".join(o) + '\n(sheet_instances (path "/" (page "2"))) (embedded_fonts no))\n')

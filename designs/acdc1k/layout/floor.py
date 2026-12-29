"""floor.py: explicit coordinates of the power path of the main board (mm from the board's top left corner, y down, KiCad degrees) and the zones. usage: floor.py dump.json picture.png
A choke's place is one line each (L201, L501): their 61 mm boxes are estimates until the maker's drawings are read."""
import json, sys, math
W, H = 345, 217
T = (200, 103)                                            # transformer board: primary pins at the top, secondary pins at the bottom
PUT = {
 "T302": (*T, 180),
 # bridge and power factor transistors: tabs to the top edge, one earthed heatsink outside the board
 "Q201": (44, 6.5, 0), "D202": (65, 7.5, 0), "Q301": (88, 6.5, 0), "Q302": (106, 6.5, 0), "Q303": (124, 6.5, 0), "Q304": (142, 6.5, 0),
 "L201": (33, 65, 0), "C203": (75, 16, 270), "C204": (85, 71, 0), "C205": (123, 71, 0), "C301": (101.5, 43, 0), "U201": (36, 20, 0),
 "R201": (12, 20, 0), "R202": (12, 25, 0), "R203": (22, 28, 0), "C202": (63, 14, 180), "D201": (68, 93.5, 0),
 "U301": (100, 25, 270), "U302": (136, 25, 270), "T301": (93, 41, 0),
 # mains: terminal at the left edge, filter along the bottom, back to the left through relay and bridge
 "J101": (14, 178, 270), "F101": (26, 211, 0), "RV101": (32, 200, 0), "C101": (27, 186, 0), "L101": (72, 199, 90), "C102": (99, 180, 270), "L102": (117, 199, 90), "C103": (143, 182, 270),
 "C104": (72, 178, 0), "C105": (72, 171.5, 0), "C106": (112, 178, 0), "C107": (112, 171.5, 0), "F102": (150, 205, 90),
 "K101": (101, 162, 90), "RT101": (74, 163, 0), "Q101": (6, 152, 0), "Q102": (24, 152, 0), "Q103": (42, 152, 0), "Q104": (60, 152, 0), "U101": (36, 164, 0), "C201": (8, 137, 0),
 "PS101": (56, 111.5, 0), "PS102": (181, 199, 0),
 # control on the live side, isolators on the barrier
 "U401": (122, 120, 0), "U404": (122, 105, 0), "U402": (158, 142, 180), "U403": (158, 156, 0), "C414": (152, 168, 0), "U407": (140, 100, 0),
 # output side
 "D501": (257, 209, 180), "D502": (269, 209, 180), "D503": (281, 209, 180), "D504": (293, 209, 180), "D505": (308, 209, 180), "C501": (314, 196, 180),
 "L501": (277, 159, 0), "R501": (312, 189, 90), "R502": (319, 189, 90), "R503": (326, 189, 90), "C505": (312.5, 148, 0), "C503": (324, 128, 0), "C504": (302, 114, 0), "J501": (331, 98, 90), "R506": (321, 209, 0) , "U501": (321, 203, 0),
 "D506": (272, 98, 0), "C509": (329, 78, 0), "C510": (329, 72, 0),
 "U601": (280, 80, 0), "U603": (262, 80, 0), "U605": (252, 12, 0), "U606": (252, 21, 0), "J601": (270, 6, 0), "U701": (290, 50, 0), "J701": (290, 6, 0), "J702": (312, 6, 90), "J703": (312, 14.5, 90), "U703": (326, 57, 0), "U704": (335, 45, 0), "J704": (339, 32, 90),
}
ZONES = [("MAINS IN", 0, 97, 150, 217, "#c0392b"), ("POWER FACTOR + BUS", 0, 0, 82, 97, "#d35400"), ("BRIDGE", 82, 0, 162, 97, "#b9770e"), ("LIVE CONTROL", 105, 97, 162, 156, "#884ea0"), ("RECTIFIER + OUTPUT", 242, 97, W, H, "#1f618d"), ("OUTPUT CONTROL, USB", 242, 0, W, 97, "#117a65")]
HOLES = {"H1": (7, 8), "H2": (338, 7), "H3": (7, 210), "H4": (338, 211), "H5": (156, 92), "H6": (246, 118)}   # M4, 5.5 mm half side kept free
def rot(x, y, a): c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); return x * c + y * s, -x * s + y * c
class DB:
    def __init__(s, f):
        d = json.load(open(f)); s.c = {}; s.p = {}
        for q in d["fps"]: s.c[q["ref"]] = (q["court"][0] - q["x"], q["court"][1] - q["y"], q["court"][2] - q["x"], q["court"][3] - q["y"])
        o = {q["ref"]: q for q in d["fps"]}
        for p in d["pads"]: q = o[p["ref"]]; s.p.setdefault(p["ref"], []).append((p["num"], p["net"], p["x"] - q["x"], p["y"] - q["y"], p["box"][2] - p["box"][0], p["box"][3] - p["box"][1]))
    def box(s, r, x, y, a):
        c = s.c[r]; q = [rot(u, v, a) for u in (c[0], c[2]) for v in (c[1], c[3])]; return min(k[0] for k in q) + x, min(k[1] for k in q) + y, max(k[0] for k in q) + x, max(k[1] for k in q) + y
    def pads(s, r, x, y, a):
        for n, net, u, v, w, h in s.p.get(r, []): du, dv = rot(u, v, a); w, h = (h, w) if a % 180 == 90 else (w, h); yield n, net, x + du, y + dv, w, h
LOW_UNDER_T = 3.0                                          # parts under this height may stand under the transformer board
FLAT = {"U402", "U403"}
def check(db, P):
    B = {r: db.box(r, *p) for r, p in P.items()}; bad = []
    B.update({h: (x - 5.5, y - 5.5, x + 5.5, y + 5.5) for h, (x, y) in HOLES.items()}); L = list(B)
    for i, a in enumerate(L):
        x = B[a]
        if x[0] < -.01 or x[1] < -.01 or x[2] > W + .01 or x[3] > H + .01: bad.append("%s over the edge %s" % (a, [round(v, 1) for v in x]))
        for b in L[:i]:
            y = B[b]; ox, oy = min(x[2], y[2]) - max(x[0], y[0]), min(x[3], y[3]) - max(x[1], y[1])
            if ox > .01 and oy > .01 and not ("T302" in (a, b) and FLAT & {a, b}): bad.append("%s on %s (%.1f x %.1f)" % (a, b, ox, oy))
    return bad
def side(net, block=None):
    live = net in PRI
    return "live" if live else "out"
def draw(db, P, png, title=""):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    f, ax = plt.subplots(figsize=(17, 11)); ax.add_patch(plt.Rectangle((0, 0), W, H, fc="#fbfaf6", ec="k", lw=2))
    for n, x0, y0, x1, y1, c in ZONES: ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fc=c, alpha=.10, ec="none")); 
    for r, p in P.items():
        x0, y0, x1, y1 = db.box(r, *p); t = r == "T302"; ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fc="none" if t else "white", ec="#7d3c98" if t else "#444", lw=2 if t else .9, ls="--" if t else "-"))
        if min(x1 - x0, y1 - y0) > 4: ax.text((x0 + x1) / 2, (y0 + y1) / 2, r, ha="center", va="center", fontsize=8.5)
        for n, net, x, y, w, h in db.pads(r, *p): ax.add_patch(plt.Rectangle((x - w / 2, y - h / 2), w, h, fc="#b87333", ec="none"))
    for h, (x, y) in HOLES.items(): ax.add_patch(plt.Circle((x, y), 4, fc="#ddd", ec="k")); ax.text(x, y, h, ha="center", va="center", fontsize=7)
    for n, x0, y0, x1, y1, c in ZONES: ax.text(x0 + 1.5, y1 - 1.5, n, color=c, fontsize=10, weight="bold")
    ax.set_xlim(-3, W + 3); ax.set_ylim(H + 3, -3); ax.set_aspect("equal"); ax.set_title(title); plt.tight_layout(); plt.savefig(png, dpi=85)
if __name__ == "__main__":
    db = DB(sys.argv[1]); print("\n".join(check(db, PUT)) or "floor plan: no overlaps"); draw(db, PUT, sys.argv[2])

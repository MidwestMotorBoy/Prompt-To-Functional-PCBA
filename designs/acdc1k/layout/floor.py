"""floor.py: explicit coordinates of the power path of the main board (mm from the board's top left corner, y down, KiCad degrees) and the zones. usage: floor.py dump.json picture.png
A choke's place is one line each (L201, L501): their 61 mm boxes are estimates until the maker's drawings are read."""
import json, sys, math
W, H = 345, 217
T = (200, 103)                                            # transformer board: primary pins at the top, secondary pins at the bottom
PUT = {
 "T302": (*T, 180),
 # bridge and power factor transistors: tabs to the top edge, one earthed heatsink outside the board
 "Q201": (44, 6.5, 0), "D202": (65, 7.5, 0), "Q301": (88, 6.5, 0), "Q302": (106, 6.5, 0), "Q303": (124, 6.5, 0), "Q304": (142, 6.5, 0),
 "L201": (33, 65, 0), "C203": (75, 16, 270), "C204": (85, 71, 0), "C205": (123, 71, 0), "C301": (109, 43, 0), "D302": (101.6, 38.8, 90), "R302": (105, 39.5, 90), "D301": (101.8, 43.7, 180), "U201": (30, 22, 0),
 "R201": (58, 30.5, 0), "R202": (58, 26, 180), "R203": (58, 21.5, 0), "C202": (63, 14, 180), "D201": (68, 93.5, 0),
 "U301": (100, 25, 90), "U302": (136, 25, 90), "C305": (103.15, 17.4, 0), "C309": (139.15, 17.4, 0), "C304": (92.39, 20.5, 180), "C308": (128.39, 20.5, 180), "D303": (92.7, 25.7, 270), "D304": (128.7, 25.7, 270), "T301": (93, 41, 180), "TP201": (72, 49.6, 0),
 # mains: terminal at the bottom edge, then fuse, filter, relay and bridge from right to left; nothing doubles back
 "J101": (133, 203.7, 0), "F101": (139, 188, 180), "RV101": (109, 198.5, 270), "C101": (94, 184.2, 270), "L101": (76, 189, 270), "C102": (50.5, 183.5, 270), "L102": (35.5, 189, 270), "C103": (10.5, 182, 270),
 "C104": (41, 208.2, 180), "C105": (57.4, 208.2, 0), "C106": (3.2, 187.5, 270), "C107": (26, 208.2, 180), "F102": (103, 181, 90),
 "K101": (53, 165.5, 270), "RT101": (36, 181.5, 180), "Q101": (6, 152, 0), "Q102": (24, 152, 0), "Q103": (42, 152, 0), "Q104": (60, 152, 0), "U101": (42, 139, 0), "C201": (8, 137, 0),
 "PS101": (120, 178, 90), "PS102": (181, 199, 0), "H3": (7, 210, 0), "H4": (338, 210.5, 0),
 # control on the live side, isolators on the barrier
 "U401": (122, 120, 0), "U404": (122, 105, 0), "U402": (158, 142, 180), "U403": (158, 156, 0), "C414": (152, 162.5, 0), "C415": (146, 168.3, 0), "U407": (140, 100, 0),
 # output side
 "D501": (257, 209, 180), "D502": (269, 209, 180), "D503": (281, 209, 180), "D504": (293, 209, 180), "D505": (307, 209, 180), "C501": (314, 200.9, 180),
 "L501": (277, 159, 0), "R501": (312, 189, 90), "R502": (319, 163.6, 270), "R503": (326, 189, 90), "C505": (312.5, 148, 0), "C503": (324, 128, 0), "C504": (302, 114, 0), "J501": (331, 98, 90), "R506": (321, 209, 180) , "U501": (321, 203, 0),
 "D506": (272, 98, 0), "R601": (272.6, 92.7, 90), "R602": (272.6, 88.05, 90), "R603": (272.6, 83.4, 90), "R614": (267.5, 92.7, 90), "R615": (267.5, 88.0, 90), "R616": (267.5, 83.3, 90), "C509": (331, 172, 0), "C510": (331, 178, 0),
 "U601": (280, 80, 0), "U603": (261.8, 80, 0), "U605": (252, 12, 0), "U606": (252, 21, 0), "J601": (270, 6, 0), "U701": (290, 50, 0), "J701": (290, 6, 0), "J702": (312, 6, 90), "J703": (312, 14.5, 90), "U703": (325.8, 57, 180), "U704": (335, 45, 0), "J704": (339, 32, 90),
}
# gate parts: the same small block under every bridge transistor (offsets from the gate pin): pull-up, pull-down, turn-off resistor and diode
for q, g, rg, rpd, roff, d in (("Q301", 88, "R310", "R312", "R311", "D310"), ("Q302", 106, "R315", "R317", "R316", "D315"), ("Q303", 124, "R330", "R332", "R331", "D330"), ("Q304", 142, "R335", "R337", "R336", "D335")):
    PUT.update({rg: (g, 12.1, 90), rpd: (g + 2.2, 12.1, 270), roff: (g - 2.4, 12.1, 270), d: (g - 1.2, 15.2, 180)})
# each leg: 10 nF straight below the drain pin, ground end over the ground plane; its 2 W resistor and 100 nF damper just behind
PUT.update({"R308": (120.6, 22.7, 90), "C314": (114.9, 20, 180), "C311": (95.3, 12.4, 0), "C313": (131.3, 12.4, 0)})
# room kept free of small parts for vias and wide copper on the top side
RESERVE = {"bus_d202": (63.4, 16.1, 69, 22.4), "shunt": (62, 17, 63.4, 23.5), "bus_br": (87, 31, 98.6, 39.8), "bus_ct": (91, 45.5, 111.5, 50.5), "drv_a": (104.6, 29.6, 107.4, 32.6), "y_cap": (329.7, 160, 332.3, 172), "pfc_sw": (46.8, 10, 51.4, 34), "line_neg": (49.8, 28.5, 56, 34), "leg_c": (150.5, 13, 162, 22), "gnd_a": (106.4, 15.5, 112, 17.6), "gnd_c": (142.4, 15.5, 148, 17.6), "c311": (94, 13.7, 97.2, 15), "c313": (130.4, 13.7, 133.5, 15), "r506": (313.6, 206, 317.4, 212), "vout": (298, 100, 327, 166), "n_2": (32, 143, 36.5, 149)}
ZONES = [("MAINS IN", 0, 97, 162, 217, "#c0392b"), ("POWER FACTOR + BUS", 0, 0, 82, 97, "#d35400"), ("BRIDGE", 82, 0, 162, 97, "#b9770e"), ("LIVE CONTROL", 105, 97, 162, 156, "#884ea0"), ("RECTIFIER + OUTPUT", 242, 97, W, H, "#1f618d"), ("OUTPUT CONTROL, USB", 242, 0, W, 97, "#117a65")]
HOLES = {"H1": (7, 8), "H2": (338, 7), "H5": (156, 92), "H6": (246, 118)}   # M4, 5.5 mm half side kept free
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
PUT.update({"R430": (91.5, 91.2, 0), "R431": (112.0, 95.5, 0), "C420": (112.0, 97.7, 0)})      # foot of the second bus divider at its comparator U404, not at the gate driver
# places small.py found, held so that finished routes stay valid when one part moves; delete held.json to place the small parts afresh
import os, json
_h = os.path.join(os.path.dirname(os.path.abspath(__file__)), "held.json")
if os.path.exists(_h):
    for _r, _p in json.load(open(_h)).items(): PUT.setdefault(_r, tuple(_p))

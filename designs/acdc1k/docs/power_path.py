"""power_path.py [out.pdf]: the main current path on one page, drawn by hand with the part numbers of top.py. For reading only: the sheets hold every part."""
import os, sys
import schemdraw, schemdraw.elements as e
from schemdraw import flow
schemdraw.config(margin=.6)
P, S, SG = "#b3261e", "#0b57a4", "#444444"     # live side, isolated side, notes
d = schemdraw.Drawing(show=False, fontsize=11, unit=2.4)
def W(*pts, c=P):
    for a, b in zip(pts, pts[1:]): d.add(e.Line().at(a).to(b).color(c))
def dot(p, c=P): d.add(e.Dot().at(p).color(c))
def el(E, a, b, lab, c=P, loc="top", ofst=.1, **k): d.add(E(**k).endpoints(a, b).color(c).label(lab, loc=loc, ofst=ofst, fontsize=10))
def txt(p, s, size=11, c=SG, h="left"): d.add(e.Label().at(p).label(s, fontsize=size, color=c, halign=h, valign="center"))
def fet(x, y, lab, c=P):
    """n-channel transistor, drain at the top (x, y), source 1.4 below, gate to the left"""
    a, b = y - .4, y - 1.0; W((x, y), (x, a), (x - .4, a), c=c); W((x - .4, b), (x, b), (x, y - 1.4), c=c); W((x - .4, a + .15), (x - .4, b - .15), c=c); W((x - .55, a + .05), (x - .55, b - .05), c=c); W((x - .55, y - .7), (x - .95, y - .7), c=c)
    txt((x + .15, y - .7), lab, 10, c); return (x, y), (x, y - 1.4)
txt((0, 9.6), "Power path: the main current only. Every small part is on the pages that follow.", 15, "#000000")
txt((0, 8.9), "Red = live mains side.  Blue = isolated output side.", 11)
# ---- row 1: mains to bus
T, B = 7, 2.6
txt((-.2, T), "L", 12, P, "right"); txt((-.2, B), "N", 12, P, "right"); txt((-.7, (T + B) / 2), "120 V AC\nJ101", 11, P, "right")
el(e.Fuse, (0, T), (2.2, T), "F101 15 A"); W((0, B), (3, B)); W((2.2, T), (3, T))
d.add(flow.Box(w=3.4, h=5.2).at((3, (T + B) / 2)).anchor("W").color(P).label("noise filter\n\nL101  L102\nC101 to C107\n\nsurge clamp\nRV101", fontsize=10))
W((6.4, T), (7, T)); el(e.Resistor, (7, T), (9.4, T), "RT101 inrush"); W((7, T), (7, T - 1.2)); W((9.4, T), (9.4, T - 1.2)); el(e.Switch, (7, T - 1.2), (9.4, T - 1.2), "K101", loc="bottom"); dot((7, T)); dot((9.4, T))
W((6.4, B), (10.2, B)); W((9.4, T), (10.2, T))
d.add(flow.Box(w=3, h=5.2).at((10.2, (T + B) / 2)).anchor("W").color(P).label("active bridge\nrectifier\n\nQ101 to Q104\nU101", fontsize=10))
W((13.2, T), (15.4, T)); W((13.2, B), (13.6, B)); el(e.Capacitor, (14.6, T), (14.6, B), "C201", loc="bottom"); dot((14.6, T)); el(e.Resistor, (15.6, B), (18.4, B), "R201 to R203\ncurrent sense", loc="bottom"); W((13.6, B), (15.6, B)); dot((14.6, B))
el(e.Inductor2, (15.4, T), (18.4, T), "L201 355 µH", loops=4); W((18.4, T), (20, T)); dot((19.2, T)); dr, so = fet(19.2, 5.6, "Q201"); W((19.2, T), dr); W(so, (19.2, B)); dot((19.2, B))
el(e.Schottky, (20, T), (22, T), "D202"); W((22, T), (28.6, T)); W((18.4, B), (28.6, B))
for x, l in ((23.4, "C202, C203\nfast"), (25.8, "C204, C205\n2 x 680 µF")): el(e.Capacitor, (x, T), (x, B), l, loc="bottom"); dot((x, T)); dot((x, B))
txt((28.8, T), "BUS 390 V", 12, P); txt((28.8, B), "PGND", 12, P); txt((15.2, T + 1.2), "Power factor stage, 65 kHz (U201)", 12, P)
# ---- row 2: bus to output
T, B = -2, -8.6; M = (T + B) / 2
txt((-.2, T), "BUS", 12, P, "right"); txt((-.2, B), "PGND", 12, P, "right"); W((0, T), (1.4, T)); el(e.Capacitor, (.7, T), (.7, B), "C301", loc="bottom"); dot((.7, T)); dot((.7, B))
d.add(flow.Box(w=1.6, h=.9).at((1.4, T)).anchor("W").color(P).label("T301", fontsize=10)); txt((2.2, T + .85), "current sense 1:100", 10, P, "center"); W((3, T), (8.6, T)); W((0, B), (8.6, B))
mids = {}
for x, a, b, n in ((5, "Q301", "Q302", "LEG_A"), (8.6, "Q303", "Q304", "LEG_C")):
    dr, so = fet(x, T - .5, a); W((x, T), dr); d2, s2 = fet(x, M - 1, b); W(so, d2); W(s2, (x, B)); mids[n] = (x, M); dot((x, M)); dot((x, T)); dot((x, B))
txt((4.2, T + 1.7), "Bridge, 150 kHz (U401, U301, U302)", 12, P)
W((5, M), (7.2, M), (7.2, M + .9), (8.35, M + .9)); W((8.85, M + .9), (10.2, M + .9)); d.add(e.Arc2(k=.8).at((8.35, M + .9)).to((8.85, M + .9)).color(P)); el(e.Inductor2, (10.2, M + .9), (12.4, M + .9), "4 µH", loops=3); W((8.6, M), (10.2, M), (10.2, M - 1.6), (12.4, M - 1.6))
W((12.4, M + .9), (13, M + .9)); W((12.4, M - 1.6), (13, M - 1.6)); el(e.Inductor2, (13, M + .9), (13, M - 1.6), "", loops=5)
for x in (13.45, 13.6): W((x, T - .4), (x, B + .2), c=SG)
txt((13.2, T + .45), "T302  8 : 5 + 5 turns", 11, SG, "center"); txt((13.2, B - .4), "barrier", 11, SG, "center")
def rect(yt, yb, names, up):
    ym = (yt + yb) / 2; el(e.Inductor2, (14.1, ym + .9), (14.1, ym - .9), "", c=S, loops=4); xs = (16, 17.8)
    for x, (dn1, dn2) in zip(xs, names):
        el(e.Schottky, (x, ym), (x, yt), dn1, c=S, loc="bottom"); el(e.Schottky, (x, yb), (x, ym), dn2, c=S, loc="bottom"); dot((x, ym), S)
    W((14.1, ym + .9), (15.1, ym + .9), (15.1, ym), (16, ym), c=S); W((14.1, ym - .9), (14.1, yb - .25), (17.4, yb - .25), (17.4, ym), (17.8, ym), c=S); W((16, yt), (17.8, yt), c=S); W((16, yb), (17.8, yb), c=S)
YA, Ya, YB, Yb = -1.2, -4.6, -6, -9.4
rect(YA, Ya, (("D501", "D503"), ("D502", "D504")), 1); rect(YB, Yb, (("D510", "D512"), ("D511", "D513")), 0)
W((17.8, YA), (26, YA), c=S); W((17.8, Yb), (24.6, Yb), c=S)
# range switches: Q502 RECT_P to MID_B, Q501 MID_B to MID_A, Q503 MID_A to RECT_N
W((17.8, YB), (21.6, YB), c=S); W((17.8, Ya), (23.8, Ya), c=S)
dr, so = fet(21.6, YA - .9, "Q502", S); W((21.6, YA), dr, c=S); W(so, (21.6, YB), c=S); dot((21.6, YA), S); dot((21.6, YB), S)
dr, so = fet(23.8, Ya - 1.9, "Q503", S); W((23.8, Ya), dr, c=S); W(so, (23.8, Yb), c=S); dot((23.8, Yb), S)
el(e.Switch, (19.4, YB), (19.4, Ya), "Q501", c=S, loc="bottom"); dot((19.4, YB), S); dot((19.4, Ya), S)
txt((18.2, YA + 1.9), "Two rectifiers and the range switch (U502, U503)", 12, S)
txt((18.2, YA + 1.2), "under 175 V: Q502 + Q503 on, in parallel.  Over 175 V: Q501 on, in series", 10, S)
el(e.Inductor2, (26, YA), (28.6, YA), "L501 355 µH", c=S, loops=4); W((28.6, YA), (31.2, YA), c=S); el(e.Resistor, (24.6, Yb), (27.4, Yb), "R506 4 mΩ", c=S, loc="bottom"); W((27.4, Yb), (31.2, Yb), c=S)
el(e.Capacitor, (29.4, YA), (29.4, Yb), "C503 to C506\n200 µF", c=S, loc="bottom"); dot((29.4, YA), S); dot((29.4, Yb), S)
txt((31.4, YA), "+  0 to 400 V", 13, S); txt((31.4, Yb), "–  GND", 13, S); txt((32.6, (YA + Yb) / 2), "J501\n10 A up to 100 V\n1000 W above", 11, S)
o = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "power_path.pdf"); d.save(o)

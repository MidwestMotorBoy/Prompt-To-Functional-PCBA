"""make_models.py <folder>: simple 3D bodies for the parts KiCad's library has no model of. Pictures only, not for fit checks.
Model axes: x right, y up (footprint y turned round), z up from the board, mm. Sizes marked GUESS have no drawing behind them."""
import sys, math, os
import cadquery as cq
OUT = sys.argv[1]; Q = cq.Workplane; C = lambda r, g, b: cq.Color(r, g, b)
BLACK, DARK, FERR = C(.05, .05, .06), C(.1, .1, .11), C(.13, .13, .15)
COPPER, TIN, ALU, BLUE = C(.62, .27, .10), C(.75, .75, .76), C(.60, .62, .65), C(.07, .16, .35)
def bx(x0, y0, z0, x1, y1, z1): return Q("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
def cyl(x, y, z0, z1, d): return Q("XY").circle(d / 2).extrude(z1 - z0).translate((x, y, z0))
def save(name, *parts):
    a = cq.Assembly()
    for s, c in parts: a.add(s, color=c)
    a.export(os.path.join(OUT, name + ".step"))
def loops(rm, half_r, half_z, z, d, angles):
    """wire turns round a ring lying flat: rounded rectangles standing on radii"""
    w = Q("XZ").rect(2 * half_r, 2 * half_z).extrude(d / 2, both=True).edges("|Y").fillet(d * 1.3)
    w = w.cut(Q("XZ").rect(2 * (half_r - d), 2 * (half_z - d)).extrude(d, both=True)).edges().fillet(d * .32)
    return cq.Compound.makeCompound([w.val().moved(cq.Location(cq.Vector(0, 0, z), cq.Vector(0, 0, 1), a) * cq.Location(cq.Vector(rm, 0, 0))) for a in angles])
def choke():
    """Wuerth WE-TORPFC T37: GUESS, 60 mm across lying flat with a middle screw; the maker's drawing is not read"""
    zc, ri, ro, h = 14.5, 13.5, 28.0, 18.0
    core = Q("XY").circle(ro - 2.4).circle(ri + 2.4).extrude(h).translate((0, 0, zc - h / 2)).edges().fillet(1.5)
    base = Q("XY").circle(29).circle(5).extrude(2)
    wire = loops((ri + ro) / 2, (ro - ri) / 2 + 1.2, h / 2 + 2.3, zc, 2.0, [18 + i * 324 / 35 for i in range(36)])
    screw = cyl(0, 0, 25.5, 28.5, 7).union(cyl(0, 0, 0, 26, 4)); wash = Q("XY").circle(14.5).circle(2.1).extrude(1.5).translate((0, 0, 24))
    legs = cyl(-12, 0, -3, 6, 2).union(cyl(12, 0, -3, 6, 2))
    save("choke_t37", (core, BLUE), (base, BLACK), (cq.Workplane(obj=wire), COPPER), (screw, TIN), (wash, BLACK), (legs, COPPER))
def transformer():
    """core sets in place on the 2.46 mm transformer board, whose underside is LIFT above the main board (socket + header)"""
    L, T = LIFT, 5.02; top = L + T                       # three 1.54 mm boards, 0.2 mm film between them
    def halves(cx, cy, w, d, back, win, film, under, legs, turn):
        """two E halves, leg to leg; under = air between the lower back and the boards"""
        z0 = L - under - back; zm = z0 + back + win / 2; o = []
        for lo, hi, ya, yb in ((z0, z0 + back, z0 + back, zm), (z0 + back + win + film, z0 + 2 * back + win + film, zm + film, z0 + back + win + film)):
            h = bx(-w / 2, -d / 2, lo, w / 2, d / 2, hi)
            for a, b in legs: h = h.union(bx(a, -d / 2, ya, b, d / 2, yb))
            o.append(h.edges("|Z").fillet(.6).rotate((0, 0, 0), (0, 0, 1), turn).translate((cx, cy, 0)))
        return o
    a, b = halves(0, 0, 64, 50.8, 5.1, 10.2, .05, 1.3, [(-32, -26.9), (-5.1, 5.1), (26.9, 32)], 0)
    c, d = halves(0, -76.5, 32, 20.3, 3.18, 6.36, .4, .87, [(-16, -12.7), (-3.2, 3.2), (12.7, 16)], 90)
    import json; G = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "xfmr", "three4", "geom.json")))
    pins = cq.Compound.makeCompound([bx(x - .32, y - .32, -3, x + .32, y + .32, top + 4.6).val() for *_, x, y in G["pins"]])
    names = sorted({p[0] for p in G["pins"]}); hd = []
    for n in names:
        xs = [p[3] for p in G["pins"] if p[0] == n]; ys = [p[4] for p in G["pins"] if p[0] == n]
        hd += [bx(min(xs) - 1.27, min(ys) - 1.27, u, max(xs) + 1.27, max(ys) + 1.27, v).val() for u, v in ((0, 8.45), (8.55, L))]
    posts = cq.Compound.makeCompound([cyl(x, y, 0, L, 5.5).val() for x, y in G["holes"]]); scr = cq.Compound.makeCompound([cyl(x, y, top, top + 2, 5.5).val() for x, y in G["holes"]])
    save("transformer_parts", (a, FERR), (b, FERR), (c, FERR), (d, FERR), (cq.Workplane(obj=pins), C(.8, .65, .25)), (cq.Workplane(obj=cq.Compound.makeCompound(hd)), BLACK), (cq.Workplane(obj=posts), C(.85, .85, .82)), (cq.Workplane(obj=scr), TIN))
def heatsink(name, x0, x1, y, out, short=None, plate=None):
    """piece of Wakefield extrusion 14228 (57.9 x 23.75 mm), fins along the board edge; y = its flat face, out = +1 / -1 the side the fins point to.
    Eight fins and the 4 mm base follow from the maker's 443.6 mm perimeter, not from a drawing. short = (x, n): the n lowest fins start at x. plate = (x0, x1): clamp plate over TO-220 parts, screwed on above them"""
    z0, H, D, B, F = 6.0, 57.9, 23.75, 4.0, 1.8
    s = lambda ya, yb: (min(y + out * ya, y + out * yb), max(y + out * ya, y + out * yb)); a, b = s(0, B); r = bx(x0, a, z0, x1, b, z0 + H); a, b = s(B - .1, D)
    for i in range(8): z = z0 + (H - F) * i / 7; r = r.union(bx(short[0] if short and i < short[1] else x0, a, z, x1, b, z + F))
    parts = [(r, ALU)]
    if plate:
        a, b = s(-4.6, -7.1); c, d = s(-7.1, -9.3); xs = (plate[0] + 5, plate[1] - 5)
        parts += [(bx(plate[0], a, 8, plate[1], b, 28), TIN), (cq.Workplane(obj=cq.Compound.makeCompound([Q("XZ").circle(2.75).extrude(d - c).translate((x, d, 23.5)).val() for x in xs])), DARK)]
    save(name, *parts)
def small():
    save("irm10", (bx(-3.6, -14.2, .3, 42.1, 11.2, 21.5).edges("|Z or >Z").fillet(.8), BLACK), (bx(2, -8, 21.5, 36, 5, 21.55), C(.8, .8, .8)))
    save("g2rl", (bx(-2.5, -26.5, .3, 10, 2.3, 15.7).edges("|Z or >Z").fillet(.5), DARK), (bx(0, -20, 15.7, 7.5, -5, 15.75), C(.7, .7, .7)))
    clip = lambda x: bx(x - 1.5, -3.9, 0, x + 9.1, 3.9, 1).union(bx(x, -3.9, 0, x + 7.6, -3.3, 9.5)).union(bx(x, 3.3, 0, x + 7.6, 3.9, 9.5))
    tube = lambda a, b, d: Q("YZ").circle(d / 2).extrude(b - a).translate((a, 0, 6))
    save("fuse_6x32", (clip(0).union(clip(26.6)), TIN), (tube(1.1, 8.5, 6.4).union(tube(25.7, 33.1, 6.4)), C(.8, .8, .82)), (tube(8.5, 25.7, 6), C(.88, .88, .84)))
    save("fuse_395", (bx(-1.7, -2, .3, 6.8, 2, 8).edges("|Z or >Z").fillet(.5), DARK))
    ring = Q("YZ").circle(12.6).circle(6.6).extrude(9).translate((1.8, -5, 15)); tur = []
    w = loops(9.6, 4.6, 6.3, 0, 1.3, [25 + i * 13 for i in range(11)] + [205 + i * 13 for i in range(11)])
    w = cq.Workplane(obj=w).rotate((0, 0, 0), (0, 1, 0), 90).translate((6.3, -5, 15))
    save("cm_choke", (ring, C(.1, .25, .15)), (w, COPPER), (bx(-3.2, -18.5, 0, 15.8, 8.5, 2), BLACK))
    save("ct_8x7", (bx(-3.2, -3.6, .6, 3.2, 3.6, 5.2).edges("|Z").fillet(.6), FERR), (bx(-4.2, -2.6, .1, 4.2, 2.6, 1.4), BLACK), (bx(-2, -2, 5.2, 2, 2, 5.4), C(.7, .7, .7)))
    save("usb_c", (Q("XZ").rect(8.94, 3.2).extrude(7.3).edges("|Y").fillet(1.4).cut(Q("XZ").rect(8.2, 2.5).extrude(6.3).edges("|Y").fillet(1.1)).translate((0, 3.65, 1.65)).rotate((0, 0, 0), (0, 0, 1), 180).translate((0, 0, 0)).mirror("XZ"), TIN),)
LIFT = 11.0   # 8.5 mm socket on the main board plus the 2.5 mm body of the pin header, see ../MECHANICAL.md
if __name__ == "__main__":
    choke(); transformer(); small()
    # these three count from the main board's top left corner
    heatsink("hs_live", 40, 158, -3.9, 1, plate=(60, 75))
    heatsink("hs_bridge", 2, 77, -149.4, 1, short=(34, 2))
    heatsink("hs_rect", 247, 299, -212.4, -1, plate=(248.5, 296.5))

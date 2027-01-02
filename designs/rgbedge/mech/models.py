"""models.py: 3D models (STEP, in color) of our own footprints, for KiCad's 3D viewer and its STEP export. Needs cadquery. Writes rgbedge/3d/*.step and points the footprints at them.
KiCad's model axes: x right, y UP (a footprint's +y is the model's -y), z = 0 on the board's top face. Main sizes are from the makers' drawings; the shape of the springs and the inside of the socket are simplified.
models.py [name ...]: only these, the others stay as they are."""
import cadquery as cq, math, os, re, sys
from shapely.geometry import LineString
H = os.path.dirname(os.path.abspath(__file__)); D = H + "/../3d/"; os.makedirs(D, exist_ok=True); W = lambda p="XY", **k: cq.Workplane(p, **k)
steel, gold, black, tin = cq.Color(.72, .74, .76), cq.Color(.9, .7, .25), cq.Color(.1, .1, .11), cq.Color(.62, .64, .67)
box = lambda x1, x2, y1, y2, z1, z2: W().box(x2 - x1, y2 - y1, z2 - z1, centered=False).translate((x1, y1, z1))
def save(name, parts):
    if sys.argv[1:] and name not in sys.argv[1:]: return
    A = cq.Assembly(name=name)
    for n, (s, c) in parts.items(): A.add(s, name=n, color=c)
    A.export(D + name + ".step"); b = A.toCompound().BoundingBox(); print(name, [round(v, 2) for v in (b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax)])
    p = f"{H}/../rgbset.pretty/{name}.kicad_mod"; s = open(p).read().rstrip(); s = re.sub(r"\n\t\(model .*?\n\t\)", "", s, flags=re.S).rstrip(); assert s.endswith(")")
    open(p, "w").write(s[:-1].rstrip() + f'\n\t(model "${{KIPRJMOD}}/3d/{name}.step"\n\t\t(offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0))\n\t)\n)\n')
# post: 4.35 x 6.0 mm, stub 2.8 x 1.4 mm
save("SidePost_SMTWE2060MTJ", {"post": (W().circle(2.175).extrude(6).faces(">Z").edges().chamfer(.2).union(W().circle(1.4).extrude(-1.4)), tin)})
# spring connector: housing 9.0 x 3.5 x 5.4, front at model y = -2.3, springs free 1.92 out with the nose 3.8 up, 0.7 wide, 3 mm apart
h = box(-4.5, 4.5, -2.3, 1.2, 0, 5.4).edges("|Z").fillet(.25); pegs = W().pushPoints([(-1.5, .6), (1.5, .6)]).circle(.35).extrude(-.9); P = {}
arc = [(-3.995 + 1.7 * (1 - math.cos(math.radians(a))), 3.8 + 1.15 * math.sin(math.radians(a))) for a in range(-70, 91, 10)]      # nose at 3.8, 4.145 + half the sheet out: 1.92 from the front
band = LineString([(-1.5, 1.5), (-2.2, 2.1)] + [(y - .15, z) for y, z in arc] + [(-1.5, 4.95)]).buffer(.075, cap_style=2)
for i, x in enumerate((-3, 0, 3), 1):
    h = h.cut(box(x - .6, x + .6, -2.31, -1.2, .9, 5.1))
    P[f"spring{i}"] = (W("YZ").polyline(list(band.exterior.coords)[:-1]).close().extrude(.7).translate((x - .35, 0, 0)), gold); P[f"tail{i}"] = (box(x - .35, x + .35, 1.2, 2.3, 0, .15), gold)
P = {"housing": (h.union(pegs), black), "clip": (box(-1.7, 1.7, -1.9, -.4, 0, .05), tin), **P}; save("SideSpring_BAT-03P30H54Y", P)
# genderless plug: body 21.0 x 4.35 x 3.7, fingers 4.4 long with a full round nose, blades and forks that meet 2.2 behind the tips. Front of the body at model y = -4.325
yf = -4.325; nose = lambda x1, x2: (W("YZ").moveTo(yf + .1, .2).lineTo(yf - 2.65, .2).threePointArc((yf - 4.4, 1.95), (yf - 2.65, 3.7)).lineTo(yf + .1, 3.7).close().extrude(x2 - x1).translate((x1, 0, 0)))
# every finger has 0.5 mm 45 degree corners on top and underneath (front view of Amphenol's drawing 10120045-600), the lead-in when a park is lowered
octa = lambda x1, x2, c1, c2: W("XZ", origin=(0, yf + 1, 0)).polyline([(x1 + c1, .2), (x2 - c2, .2), (x2, .2 + c2), (x2, 3.7 - c2), (x2 - c2, 3.7), (x1 + c1, 3.7), (x1, 3.7 - c1), (x1, .2 + c1)][0:8]).close().extrude(6)
h = box(-10.5, 10.5, yf, .025, .2, 3.7).edges("|Y and >Z").fillet(.5).union(nose(-10.5, -9.05).intersect(octa(-10.5, -9.05, .001, .5))); b = f = None
for x in (-4.5, 1.5, 7.5): h = h.union(nose(x - 1.45, x - .25).intersect(octa(x - 1.45, x - .25, .5, .5))).union(nose(x + .25, x + 1.45).intersect(octa(x + .25, x + 1.45, .5, .5))); q = box(x - .2, x - .08, yf - 3.0, yf + .1, 1, 2.8).union(box(x + .08, x + .2, yf - 3.0, yf + .1, 1, 2.8)); f = q if f is None else f.union(q)
for x in (-7.5, -1.5, 4.5): q = box(x - .15, x + .15, yf - 3.0, yf + .1, 1, 2.8); b = q if b is None else b.union(q)
t = None
for i in range(6): q = box(-7.9 + 3 * i, -7.1 + 3 * i, 0, 2.525, 0, .2); t = q if t is None else t.union(q)
for x in (-11.1, 11.1): t = t.union(box(x - .6, x + .6, -3.15, -1.2, 0, .2))
save("SidePlug_10120045-600LF", {"housing": (h, cq.Color(.86, .82, .7)), "forks": (f, gold), "blades": (b, gold), "tails": (t, tin)})
# USB-C socket: shell 8.94 x 3.26 x 6.8, opening 8.34 x 2.56, mouth at model y = -3.4, four legs 0.95 down
zc = 1.63; tube = lambda w, t, y1, y2: W("XZ", origin=(0, y1, 0)).center(0, zc).rect(w, t).extrude(-(y2 - y1)).edges("|Y").fillet(t / 2 - .01)
s = tube(8.94, 3.26, -3.4, 3.4).cut(tube(8.34, 2.56, -3.41, 2.4))
for x in (-4.32, 4.32):
    for y in (3.0, -.8): s = s.union(box(x - .15, x + .15, y - .4, y + .4, -.95, zc))
t = box(-3.35, 3.35, -2.7, 2.5, zc - .35, zc + .35); c = W()
L = None
for x in (-2.7, -1.5, -.5, .5, 1.5, 2.7):
    for q in (box(x - .13, x + .13, -2.4, 1, zc - .38, zc + .38), box(x - .2, x + .2, 2.9, 3.9, 0, .2)): L = q if L is None else L.union(q)
save("USB_C_6P_HH-Y026X", {"shell": (s, steel), "tongue": (t, black), "contacts": (L, gold)})
# push button pressed from the side: body 4.7 x 2.25 x 1.9, button 2.0 x 0.9 with its middle 0.95 up, tip at model y = 0, two pegs 0.5 wide and 0.4 down
b = box(-2.05, 2.05, -3.5, -1.35, 0, 1.9).union(W().pushPoints([(-.85, -2.15), (.85, -2.15)]).circle(.25).extrude(-.4)); k = box(-1, 1, -1.35, 0, .5, 1.4).edges("|Z and >Y").fillet(.15)
v = box(-2.35, 2.35, -1.45, -1.25, .05, 1.9).cut(box(-1.05, 1.05, -2, 0, .45, 1.45)); l = None
for x in (-2.3, 2.1): v = v.union(box(x, x + .2, -2.4, -1.3, 0, 1.9))
for x in (-1.675, 1.675): q = box(x - .175, x + .175, -3.65, -2.95, 0, .15); l = q if l is None else l.union(q)
save("SW_TS24CA", {"body": (b, black), "button": (k, cq.Color(.9, .9, .88)), "cover": (v, steel), "legs": (l, tin)})

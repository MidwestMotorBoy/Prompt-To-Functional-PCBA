"""side.py: copper and parts of one switched side with its contacts, the same on the LED board and the power board. S(t, r): t along the edge, to the right seen from outside, r outwards;
the board's edge is at r = EDGE, the 20 V copper it feeds from ends at r = 33.6. a: KiCad angle of the frame. g: the calling geometry.py's own names (place, texts, Z, tr, via, gnd)."""
import math
from shapely.geometry import Polygon
BODY, EDGE, TABW, B = 48.6, 48.4, 14.0, "B.Cu"
# Rev R, the plug (Amphenol 10120045-600LF). Tiles stand 101.6 mm apart and a joined pair is 13.10 mm from back to back, 4.35 of it body on each side: the front of each body is at 50.8 - 2.2 = 48.6.
# The board stops 0.2 mm behind it, so that the neighbour's fingers can come down past the edge. TABW: half the width of a side's tab.
PING_L, PING_R = lambda S: S(-13.2, 43.45), lambda S: S(12.7, 43.4)
# ---- the backup joint, springs on solder posts (rev P and Q), still used by side_live: EDGE was 50.0 and TABW 21.3
POST, SPRING = 48.575, 50.15
# Depth of the contact, in the frame where the tile's printed face is at 50.8. A post's front is at POST + 2.175 = 50.75, a spring housing's front at SPRING = 50.15, a free spring's nose at 52.07.
# Two tiles face to face press a spring in by 52.07 - 50.8 - 0.2 - 0.05 = 1.02 mm of its 1.27. POST and SPRING are the numbers to change after a bench test.
T_GND, T_MID, T_20V = 4, 10, 16.3                                    # contacts along the edge: springs at +t, posts at -t
NOTCHES = (-T_GND, -T_MID, -T_20V)
def parts(k, a, S, place):
    place[f"J{k}1"] = (*S(7, SPRING - 2.3), a); place[f"J{k}2"] = (*S(T_20V, SPRING - 2.3), a)
    for j, t in ((1, T_20V), (2, T_MID), (3, T_GND)): place[f"B{k}{j}"] = (*S(-t, POST), a)
def side(k, a, S, g, so8=False, td=-11.1):       # td: where the map link's diode D5k stands. -11.1 leaves 1 mm to the foot of the printed ring, which starts at 12.75 (at -11.9, to rev U, the feet stopped the board after 0.2 mm of the 0.9 mm the plugs need)
    place, texts, Z, tr, via, gnd = (g[x] for x in ("place", "texts", "Z", "tr", "via", "gnd"))
    n = lambda x: f"{x}{k}"; ps = lambda *q: Polygon([S(*x) for x in q]); bx = lambda t0, r0, t1, r1: ps((t0, r0), (t1, r0), (t1, r1), (t0, r1)); IN, OUT = a - 90, a + 90
    P_ = lambda ref, t, r, th: place.__setitem__(ref, (*S(t, r), th))
    P_(f"Q5{k}", -12.6, 36.0, IN); P_(f"R4{k}6", -10.0, 35.4, IN); P_(f"R4{k}7", -8.2, 35.4, OUT); P_(f"R4{k}2", -6.4, 35.4, IN); P_(f"R4{k}4", -4.9, 35.4, IN); P_(f"Q4{k}", -2.4, 35.4, OUT); P_(f"C4{k}1", .3, 35.4, IN)
    P_(f"R4{k}1", 2.05, 35.4, IN); P_(f"C4{k}2", 3.55, 35.4, IN); P_(f"Q{k}", *((7.2, 36.9) if so8 else (6.1, 35.75)), IN); P_(f"D4{k}", -2.4, 38.4, a); P_(f"R4{k}3", x3 := 10.75 if so8 else 10.0, 36.9, OUT); P_(f"R4{k}5", 11, 42.4, OUT); P_(f"Q6{k}", 13.0, 36.9, a + 180); P_(f"R4{k}8", 15.7, 37.1, OUT); P_(f"D5{k}", td, 42.4, OUT); P_(f"J{k}1", 0, BODY - 4.325, a)
    Z("20V", 21, bx(-5.4, 33, 2.5, 34.95), bx(*((5.95, 33, 9.6, 35.3) if so8 else (4.5, 33, 5.9, 35.4)))); Z("20V", 25, bx(-13.9, 33.35, -4.7, 34.0), bx(-13.9, 33.35, -13.2, 35.4), bx(-10.4, 33.35, -9.6, 34.95))
    tr(n("LOCK"), .25, S(-8.2, 36.2), S(-10.0, 36.2), S(-11.65, 35.06)); d0, d1 = S(-6.4, 37.6), S(-3.0, 41.6); via(n("DETECT"), d0, d1, d=.5); tr(n("DETECT"), .25, S(-8.2, 34.6), S(-6.4, 36.2), d0); tr(n("DETECT"), .25, d0, S(-6.4, 38.2), d1, layer=B); tr(n("DETECT"), .25, d0, S(-7.1, 38.3), S(-9.0, 38.3), S(td, 38.3 - td - 9.0), S(td, 41.2)); tr(n("DETECT"), .3, d1, S(-1.5, 41.6))
    tr(n("OFF"), .25, S(-3.45, 38.4), S(-3.35, 36.34), S(-4.9, 36.2), S(-5.65, 35.9), S(-5.65, 34.6), S(-6.4, 34.6)); tr(n("GATE"), .3, S(-1.35, 38.4), S(-1.45, 36.34), S(2.05, 36.3)); tr(n("GATE"), .25, S(2.05, 36.2), S(3.55, 34.62), *([S(5.28, 34.5)] if so8 else []))
    g0, g1 = S(-12.6, 37.9), S(.3, 37.6); via(n("GATE"), g0, g1, d=.5); tr(n("GATE"), .25, S(-12.6, 36.94), g0); tr(n("GATE"), .25, S(.3, 36.3), g1); tr(n("GATE"), .25, g0, S(-11.6, 36.9), S(-.4, 36.9), g1, layer=B)
    if not so8: g2 = S(8.4, 37.0); via(n("GATE"), g2, d=.5); tr(n("GATE"), .25, g1, S(7.8, 37.6), g2, layer=B); tr(n("GATE"), .25, S(7.05, 34.6), S(8.0, 34.9), S(8.4, 35.5), g2)          # SOT-23 has its gate on the far side
    # 20 V to the plug's two outer contacts: a bar behind the pads. Ground: the second contact from each end, three vias each
    Z(n("EDGE"), 21, *((bx(4.6, 36.3, 9.6, 39.8), bx(3.1, 35.85, 4.6, 39.8)) if so8 else (bx(3.1, 35.85, 9.0, 39.8),)), bx(-8.4, 39.05, 9.0, 39.8), bx(6.7, 39.05, 8.4, 44.1), bx(-8.4, 39.05, -6.7, 44.1))
    tr(n("EDGE"), .4, S(x3, 37.7), S(8.7, 39.0)); tr(n("HERE"), .3, S(1.5, 43.3), h0 := S(3.0, 43.3)); via(n("HERE"), h0, h1 := S(9.7, 43.2), d=.5); tr(n("HERE"), .25, h0, S(3.7, 44.0), S(8.9, 44.0), h1, layer=B); tr(n("HERE"), .3, h1, S(11, 43.2))
    for t in (-4.5, 4.5):
        q = math.copysign(6.0, t); Z("GND", 30, bx(min(t, q) - .3, 40.1, max(t, q) + .3, 44.1)); via("GND", S(q, 40.7), S(q, 41.9), S(q, 43.1), d=.5)
    # map link: listener beside the big transistor, sender diode beside the plug, the shared PING line across the tab on top, under the plug's body, so that the ground below stays whole
    tr(n("LISTEN"), .25, S(11, 41.6), S(13.94, 38.66), S(14.9, 38.6)); tr(n("LISTEN"), .25, S(13.94, 37.85), S(14.9, 38.6), S(15.7, 37.9))
    gnd(S(15.7, 36.3), S(17.0, 37.6)); tr("GND", .4, S(13.94, 35.95), S(15.7, 36.3)); c0 = S(12.06, 37.9); via(n("HEARD"), c0, d=.5); tr(n("HEARD"), .25, S(12.06, 36.9), c0)
    if k < 4: tr("PING", .25, S(td, 43.45), S(-10.85, 44.5), S(11.6, 44.5), PING_R(S)); via("PING", PING_R(S), d=.5)          # side 4 is fed from its diode end
    if k < 3: tr("PING", .25, PING_L(S), S(td, 43.45)); via("PING", PING_L(S), d=.5)
    via("GND", *[S(t, r) for t in (-9, -6, -3, 0, 3, 6, 9) for r in (46.3,)], S(0, 42.1), S(-9.9, 37.5), S(-9.7, 42), S(-13.2, 40.5), S(13.1, 41.5), d=.5)
    fl = 0 if a in (0, 180) else 90
    texts.append((f"SIDE {k}", *S(-16.3, 41.2), 1.0, fl))
    for h, t in zip(("20V", "GND", "DET", "HERE", "GND", "20V"), range(-15, 16, 6)): texts.append((h, *S(t / 2, 47.4), .8, fl, 1))

def side_live(k, a, S, g):
    """The same side without its switch: 20 V copper runs straight to its spring and its post. HERE is a 27k resistor to ground for the park to find; the middle post has 22k to 20 V, which a park hears as a neighbor that never says its number."""
    place, texts, Z, via = (g[x] for x in ("place", "texts", "Z", "via"))
    tr, gnd = g["tr"], g["gnd"]
    bx = lambda t0, r0, t1, r1: Polygon([S(t0, r0), S(t1, r0), S(t1, r1), S(t0, r1)]); fl = 0 if a in (0, 180) else 90
    Z("20V", 21, bx(-17.6, 33, 17.6, 36)); Z("20V", 22, bx(12.75, 35.5, 18.1, 44.8), bx(14.5, 44, 18.1, 46.5), bx(-18.9, 35.5, -14.4, 45.5), bx(-18.9, 45, -13.7, 47.4))
    via("GND", *[S(t, r) for t in (-10.5, -3.5, 0, 3.5, 8.5) for r in (38, 41.5)], *[S(t, r) for t in (-7.4, -4, -1.2, 2, 4) for r in (44.4,)], *[S(0, r) for r in (46.6, 48.4)])
    parts(k, a, S, place); place[f"R4{k}9"] = (*S(-12.6, 43), a); tr("20V", .4, S(-13.4, 43), S(-14.8, 43)); tr(f"SILENT{k}", .25, S(-11.8, 43), S(-10.4, 44.2), S(-10, 46.3))
    place[f"R4{k}5"] = (*S(11, 42.4), a + 90); tr(f"HERE{k}", .3, S(11, 43.2), S(10, 44.3), S(10, 45.6)); gnd(S(11, 41.6), S(11, 40.4))
    for h, t in (("20V", 20), ("GND", 2)): texts.append((h, *S(t, 44.3), .8, fl))
    texts.append((f"SIDE {k}", *S(0, 42.6), 1.2, fl)); texts.append(("ALWAYS LIVE", *S(0, 37.2), .8, fl))

"""side.py: copper and parts of one switched side with its contacts, the same on the LED board and the power board. S(t, r): t along the edge, to the right seen from outside, r outwards;
the board's edge is at r = EDGE, the 20 V copper it feeds from ends at r = 33.6. a: KiCad angle of the frame. g: the calling geometry.py's own names (place, texts, Z, tr, via, gnd)."""
from shapely.geometry import Polygon
EDGE, PIN, B = 49.0, 48.4, "B.Cu"
# Depth of the contact, in the frame where the tile's printed face is at 50.8. The gold card stands on the board's edge, so its face is at EDGE + 1.6 = 50.6. A pin's free tip is at PIN + 3.75 = 52.15 and its barrel ends at PIN + 1.75 = 50.15.
# Two tiles face to face press a pin in by 52.15 - 50.8 - 0.2 = 1.15 mm. PIN is the one number to change once a loose pin has been measured.
def side(k, a, S, g, so8=False):
    place, texts, Z, tr, via, gnd = (g[x] for x in ("place", "texts", "Z", "tr", "via", "gnd"))
    n = lambda x: f"{x}{k}"; ps = lambda *q: Polygon([S(*x) for x in q]); bx = lambda t0, r0, t1, r1: ps((t0, r0), (t1, r0), (t1, r1), (t0, r1)); IN, OUT = a - 90, a + 90
    P_ = lambda ref, t, r, th: place.__setitem__(ref, (*S(t, r), th))
    P_(f"Q5{k}", -12.6, 36.0, IN); P_(f"R4{k}6", -10.0, 35.4, IN); P_(f"R4{k}7", -8.2, 35.4, OUT); P_(f"R4{k}2", -6.4, 35.4, IN); P_(f"R4{k}4", -4.9, 35.4, IN); P_(f"Q4{k}", -2.4, 35.4, OUT); P_(f"C4{k}1", .3, 35.4, IN)
    P_(f"R4{k}1", 2.05, 35.4, IN); P_(f"C4{k}2", 3.55, 35.4, IN); P_(f"Q{k}", *((7.2, 36.9) if so8 else (6.1, 35.75)), IN); P_(f"D4{k}", -2.4, 38.4, a); P_(f"R4{k}3", x3 := 10.75 if so8 else 10.0, 36.9, OUT); P_(f"R4{k}5", 11, 42.6, OUT); P_(f"Q6{k}", 13.0, 36.9, a + 180); P_(f"R4{k}8", 15.7, 37.1, OUT); P_(f"D5{k}", -11.9, 43.6, IN)
    Z("20V", 21, bx(-5.4, 33, 2.5, 34.95), bx(*((5.95, 33, 9.6, 35.3) if so8 else (4.5, 33, 5.9, 35.4)))); Z("20V", 25, bx(-13.9, 33.35, -4.7, 34.0), bx(-13.9, 33.35, -13.2, 35.4), bx(-10.4, 33.35, -9.6, 34.95))
    tr(n("LOCK"), .25, S(-8.2, 36.2), S(-10.0, 36.2), S(-11.65, 35.06)); d0, d1 = S(-6.4, 37.6), S(-9.9, 44.65); via(n("DETECT"), d0, d1, d=.5); tr(n("DETECT"), .25, S(-8.2, 34.6), S(-6.4, 36.2), d0); tr(n("DETECT"), .25, d0, S(-9.9, 41.1), d1, layer=B); tr(n("DETECT"), .25, d1, S(-11.9, 44.65)); tr(n("DETECT"), .25, S(-11, 44.65), S(-11, 47))
    tr(n("OFF"), .25, S(-3.45, 38.4), S(-3.35, 36.34), S(-4.9, 36.2), S(-5.65, 35.9), S(-5.65, 34.6), S(-6.4, 34.6)); tr(n("GATE"), .3, S(-1.35, 38.4), S(-1.45, 36.34), S(2.05, 36.3)); tr(n("GATE"), .25, S(2.05, 36.2), S(3.55, 34.62), *([S(5.28, 34.5)] if so8 else []))
    g0, g1 = S(-12.6, 37.9), S(.3, 37.6); via(n("GATE"), g0, g1, d=.5); tr(n("GATE"), .25, S(-12.6, 36.94), g0); tr(n("GATE"), .25, S(.3, 36.3), g1); tr(n("GATE"), .25, g0, S(-11.6, 36.9), S(-.4, 36.9), g1, layer=B)
    if not so8: g2 = S(8.4, 37.0); via(n("GATE"), g2, d=.5); tr(n("GATE"), .25, g1, S(7.8, 37.6), g2, layer=B); tr(n("GATE"), .25, S(7.05, 34.6), S(8.0, 34.9), S(8.4, 35.5), g2)          # SOT-23 has its gate on the far side
    Z(n("EDGE"), 21, *((bx(4.6, 36.3, 9.6, 40), bx(3.1, 35.85, 4.6, 40)) if so8 else (bx(3.1, 35.85, 9.0, 40),)), bx(-17.4, 39.5, 17.4, 40.8), bx(12.75, 39.5, 17.4, 46.6), bx(-17.4, 39.5, -14.6, 48.4), bx(-17.4, 38.5, -4.3, 40.8), bx(-3.9, 39.1, 10.0, 42.0))
    tr(n("EDGE"), .4, S(x3, 37.7), S(x3, 40)); tr(n("HERE"), .3, S(11, 43.4), S(11, 45.6))
    # map link: listener beside the big transistor, sender diode beside the card, the shared PING line across the tab on top so that the ground under it stays whole
    l0, l1 = S(12.0, 41.8), S(14.9, 38.6); via(n("LISTEN"), l0, l1, d=.5); tr(n("LISTEN"), .25, S(11, 41.8), l0); tr(n("LISTEN"), .25, l0, S(12.0, 41.5), l1, layer=B); tr(n("LISTEN"), .25, S(13.94, 37.85), l1, S(15.7, 37.9))
    gnd(S(15.7, 36.3), S(17.0, 37.6)); tr("GND", .4, S(13.94, 35.95), S(15.7, 36.3)); c0 = S(12.06, 37.9); via(n("HEARD"), c0, d=.5); tr(n("HEARD"), .25, S(12.06, 36.9), c0)
    if k < 4: tr("PING", .25, S(-11.9, 42.65), S(9.7, 42.65))          # side 4 is fed from its card end
    via("GND", S(4.2, 46), S(7.8, 46), S(4.2, 44.6), S(7.8, 44.6), S(0, 44.8), S(0, 46.6), S(-1.8, 44.8), S(-1.8, 46.6), S(-3.6, 44.8), S(-3.6, 46.6), S(-8.5, 44), S(-8.5, 47), S(2.2, 46), S(-9.3, 37.9), S(-15.2, 36))
    fl = 0 if a in (0, 180) else 90
    for j, t, h in ((1, 16, "20V"), (2, 6, "GND"), (3, 11, "HERE")): P_(f"P{k}{j}", t, PIN, a); texts.append((h, *S(t, 43.6 if j < 3 else 47.6), .8, fl) if j < 3 else (h, *S(8.5, 47.7), .8, fl))
    P_(f"B{k}", -11, EDGE, a)
    for h, t in (("20V", -16), ("DET", -8.7), ("GND", -6)): texts.append((h, *S(t, 45.9 if h != "GND" else 45.2), .8, fl))
    texts.append((f"SIDE {k}", *S(0, 44), 1.2, fl))


def side_live(k, a, S, g):
    """The same side without its switch: 20 V copper runs from the ring straight to the contacts at t = 16 (pin) and -16 (block); ground at 6 and -6. HERE at 11 is a 27k resistor to ground for the park to find; the pad at -11 has 22k to 20 V, which a park hears as a neighbor that never says its number."""
    place, texts, Z, via = (g[x] for x in ("place", "texts", "Z", "via"))
    tr, gnd = g["tr"], g["gnd"]
    bx = lambda t0, r0, t1, r1: Polygon([S(t0, r0), S(t1, r0), S(t1, r1), S(t0, r1)]); fl = 0 if a in (0, 180) else 90
    Z("20V", 21, bx(-17.6, 33, 17.6, 36)); Z("20V", 22, bx(12.75, 35.5, 17.6, 46.6), bx(-17.6, 35.5, -14.4, 48.4))
    via("GND", *[S(t, r) for t in (-10.5, -3.5, 0, 3.5, 8.5) for r in (38, 41.5)], *[S(t, r) for t in (-8.6, -2.5, 2.2) for r in (44.6, 47)])
    for j, t, h in ((1, 16, "20V"), (2, 6, "GND")): place[f"P{k}{j}"] = (*S(t, PIN), a); texts.append((h, *S(t, 43.6), .8, fl))
    place[f"B{k}"] = (*S(-11, EDGE), a); place[f"R4{k}9"] = (*S(-12.6, 43), a); tr("20V", .4, S(-13.4, 43), S(-14.8, 43)); tr(f"SILENT{k}", .25, S(-11.8, 43), S(-11, 43.8), S(-11, 47))
    for t, h in ((-16, "20V"), (-6, "GND")): texts.append((h, *S(t, 45.4), .8, fl))
    place[f"P{k}3"] = (*S(11, PIN), a); place[f"R4{k}5"] = (*S(11, 42.6), a + 90); tr(f"HERE{k}", .3, S(11, 43.4), S(11, 45.6)); gnd(S(11, 41.8), S(11, 40.6)); texts.append(("HERE", *S(8.5, 47.7), .8, fl))
    texts.append((f"SIDE {k}", *S(0, 43), 1.2, fl)); texts.append(("ALWAYS LIVE", *S(0, 37.2), .8, fl))

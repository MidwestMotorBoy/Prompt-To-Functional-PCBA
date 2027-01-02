"""sidecell.py: the drawing of one switched side of a park. x, y: where the 20 V rail starts; 78 wide, 36 high."""
def cell(s, x, y, k, title):
    X = lambda *p: [(x + a, y + b) for a, b in p]; pt = lambda a, b: (x + a, y + b); n = lambda t: f"{t}{k}"; r = lambda t, j: f"{t}4{k}{j}"
    s.title(title, *pt(0, -5)); s.pwr("20V", pt(2, 0))
    s.add(n("Q"), *pt(49, 1), rot=90, mirror=True, text=(x + 49.7, y + 5.5, "l")); s.w(pt(2, 0), n("Q") + ".S", bold=True)
    s.v(r("R", 6), x + 4, y, y + 7, text="r"); s.v(r("R", 7), x + 4, y + 7, y + 22, c=y + 17, text="r"); s.lab(n("LOCK"), pt(4, 12), "r")
    s.add(n("Q5"), *pt(11, 7), rot=180, mirror=True, text=(x + 13, y + 6.4, "l")); s.w(pt(4, 7), n("Q5") + ".B"); s.w(n("Q5") + ".E", pt(12, 0)); s.w(n("Q5") + ".C", pt(12, 14))
    s.v(r("R", 1), x + 21, y, y + 14, c=y + 9.5, text="r"); s.v(r("C", 1), x + 27, y, y + 14, c=y + 4, text="r")
    s.add(n("Q4"), *pt(34, 7), mirror=True, text=(x + 32.4, y + 11, "r")); s.w(n("Q4") + ".C", pt(33, 0)); s.w(n("Q4") + ".E", pt(33, 14)); s.w(n("Q4") + ".B", pt(38, 7)); s.lab(n("OFF"), pt(39, 7), "r")
    s.v(r("R", 4), x + 38, y, y + 7, text="r"); s.v(n("D4"), x + 38, y + 7, y + 14, text="r"); s.w(*X((38, 7), (45, 7))); s.v(r("R", 2), x + 45, y + 7, y + 22, c=y + 18, text="r")
    s.w(*X((12, 14), (55.5, 14))); s.w(n("Q") + ".G", pt(49, 14)); s.lab(n("GATE"), pt(22, 14), "d")
    s.w(n("Q") + ".D", pt(66, 0), bold=True); s.v(r("C", 2), x + 55.5, y, y + 14, c=y + 10, flip=True, text="r"); s.v(r("R", 3), x + 59, y, y + 7, text="r"); s.gnd("GND", pt(59, 7)); s.lab(n("EDGE"), pt(51.5, 0), "r")
    # contacts: pin 20V, the card (20V, DETECT, GND), pin GND, pin HERE
    s.w(*X((66, 0), (66, 5)), bold=True); s.add(f"P{k}1", *pt(68, 0), mirror=True, text=(x + 70, y, "l")); s.add(f"B{k}", *pt(68, 6), mirror=True, text=(x + 70, y + 6, "l")); s.w(f"B{k}.2", pt(64.5, 6)); s.gnd("GND", f"B{k}.3")
    s.add(f"P{k}2", *pt(68, 13), mirror=True, text=(x + 70, y + 13, "l")); s.gnd("GND", pt(66, 13))
    s.w(*X((4, 22), (64.5, 22), (64.5, 6))); s.lab(n("DETECT"), pt(52, 22), "r")
    # map link: the talking diode, and the listener on the HERE pin
    s.v(n("D5"), x + 27, y + 22, y + 28, flip=True, text="r"); s.lab("PING", pt(27, 28), "d")
    s.add(f"P{k}3", *pt(68, 27), mirror=True, text=(x + 70, y + 27, "l")); s.h(r("R", 5), y + 27, x + 57, x + 63, flip=True, text="t"); s.w(*X((63, 27), (66, 27))); s.lab(n("HERE"), pt(64, 27), "d")
    s.w(*X((57, 27), (54, 27))); s.v(r("R", 8), x + 54, y + 27, y + 33, text="r"); s.gnd("GND", pt(54, 33)); s.add(n("Q6"), *pt(49, 27), mirror=True, text=(x + 46.8, y + 27, "r")); s.w(n("Q6") + ".B", pt(54, 27)); s.gnd("GND", n("Q6") + ".E"); s.lab(n("LISTEN"), pt(51.5, 27), "d")
    c = s.at(n("Q6") + ".C"); s.w(c, (c[0], y + 24.5), (x + 43, y + 24.5)); s.lab(n("HEARD"), (x + 43, y + 24.5), "l")


def live(s, x, y, k, title):
    """a side without a switch: 20 V and ground straight on two pins and the card, the HERE resistor on the third pin, 22k to 20 V on the card's middle pad. 26 wide, 26 high"""
    s.title(title, x, y - 6); s.pwr("20V", (x + 2, y)); s.w((x + 2, y), (x + 14, y), bold=True); s.w((x + 14, y), (x + 14, y + 6), bold=True)
    s.add(f"P{k}1", x + 16, y, mirror=True, text=(x + 18, y, "l")); s.add(f"B{k}", x + 16, y + 7, mirror=True, text=(x + 18, y + 7, "l")); s.gnd("GND", f"B{k}.3")
    s.pwr("20V", (x + 2, y + 7)); s.h(f"R4{k}9", y + 7, x + 2, x + 9, text="b"); s.w((x + 9, y + 7), f"B{k}.2"); s.lab(f"SILENT{k}", (x + 9, y + 7), "r")
    s.add(f"P{k}2", x + 16, y + 14, mirror=True, text=(x + 18, y + 14, "l")); s.gnd("GND", (x + 14, y + 14))
    s.h(f"R4{k}5", y + 22, x + 2, x + 10, flip=True, text="t"); s.w((x + 10, y + 22), (x + 14, y + 22)); s.gnd("GND", (x + 2, y + 22)); s.lab(f"HERE{k}", (x + 10.5, y + 22), "d"); s.add(f"P{k}3", x + 16, y + 22, mirror=True, text=(x + 18, y + 22, "l"))

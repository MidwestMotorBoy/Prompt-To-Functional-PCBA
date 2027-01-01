"""sidecell.py: the drawing of one switched side (LED board and power board use the same circuit). x, y: where the 20 V rail starts; 78 wide, 40 high."""
def cell(s, x, y, k, title):
    X = lambda *p: [(x + a, y + b) for a, b in p]; pt = lambda a, b: (x + a, y + b); n = lambda t: f"{t}{k}"; r = lambda t, j: f"{t}4{k}{j}"
    s.title(title, *pt(0, -6)); s.pwr("20V", pt(2, 0))
    s.add(n("Q"), *pt(49, 1), rot=90, mirror=True, text=(x + 49.7, y + 4, "l")); s.w(pt(2, 0), n("Q") + ".S", bold=True)
    s.v(r("R", 6), x + 4, y, y + 7, text="r"); s.v(r("R", 7), x + 4, y + 7, y + 28, c=y + 20, text="r"); s.lab(n("LOCK"), pt(4, 13), "r")
    s.add(n("Q5"), *pt(11, 7), rot=180, mirror=True, text=(x + 13, y + 6.4, "l")); s.w(pt(4, 7), n("Q5") + ".B"); s.w(n("Q5") + ".E", pt(12, 0)); s.w(n("Q5") + ".C", pt(12, 14))
    s.v(r("R", 1), x + 21, y, y + 14, c=y + 9.5, text="r"); s.v(r("C", 1), x + 27, y, y + 14, c=y + 4, text="r")
    s.add(n("Q4"), *pt(34, 7), mirror=True, text=(x + 32.4, y + 11, "r")); s.w(n("Q4") + ".C", pt(33, 0)); s.w(n("Q4") + ".E", pt(33, 14)); s.w(n("Q4") + ".B", pt(38, 7)); s.lab(n("OFF"), pt(39, 7), "r")
    s.v(r("R", 4), x + 38, y, y + 7, text="r"); s.v(n("D4"), x + 38, y + 7, y + 14, text="r"); s.w(*X((38, 7), (45, 7))); s.v(r("R", 2), x + 45, y + 7, y + 28, c=y + 20, text="r")
    s.w(*X((12, 14), (58, 14))); s.w(n("Q") + ".G", pt(49, 14)); s.lab(n("GATE"), pt(22, 14), "d")
    s.w(n("Q") + ".D", pt(66, 0), bold=True); s.v(r("C", 2), x + 58, y, y + 14, c=y + 10, flip=True, text="r"); s.v(r("R", 3), x + 63.5, y, y + 7, text="l"); s.gnd("GND", pt(63.5, 7)); s.lab(n("EDGE"), pt(51, 0), "r")
    s.w(*X((4, 28), (66, 28))); s.lab(n("DETECT"), pt(52, 28), "r"); s.h(r("R", 5), y + 33, x + 54, x + 62, flip=True, text="t"); s.w(*X((62, 33), (66, 33))); s.gnd("GND", pt(54, 33)); s.lab(n("HERE"), pt(62.5, 33), "d")
    for ref, dy in ((f"P{k}1", 0), (f"B{k}1", 4), (f"P{k}2", 13), (f"B{k}2", 17), (f"B{k}3", 28), (f"P{k}3", 33)): s.add(ref, *pt(68, dy), mirror=True, text=(x + 70, y + dy, "l"))
    s.w(*X((66, 0), (66, 4)), bold=True); s.w(*X((66, 13), (66, 17))); s.w(*X((66, 17), (66, 19))); s.gnd("GND", pt(66, 19))


def live(s, x, y, k, title):
    """a side without a switch: 20 V and ground straight on two pins and two blocks, and the HERE resistor on a third pin. 26 wide, 26 high"""
    s.title(title, x, y - 6); s.pwr("20V", (x + 2, y)); s.w((x + 2, y), (x + 14, y), bold=True); s.w((x + 14, y), (x + 14, y + 4), bold=True)
    s.w((x + 14, y + 10), (x + 14, y + 14), bold=True); s.w((x + 14, y + 14), (x + 14, y + 16)); s.gnd("GND", (x + 14, y + 16))
    for ref, dy in ((f"P{k}1", 0), (f"B{k}1", 4), (f"P{k}2", 10), (f"B{k}2", 14)): s.add(ref, x + 16, y + dy, mirror=True, text=(x + 18, y + dy, "l"))
    s.h(f"R4{k}5", y + 22, x + 2, x + 10, flip=True, text="t"); s.w((x + 10, y + 22), (x + 14, y + 22)); s.gnd("GND", (x + 2, y + 22)); s.lab(f"HERE{k}", (x + 10.5, y + 22), "d"); s.add(f"P{k}3", x + 16, y + 22, mirror=True, text=(x + 18, y + 22, "l"))

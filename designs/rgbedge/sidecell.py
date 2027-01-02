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
    # the plug: the same six contacts on every side, read the other way round by the neighbour
    J = f"J{k}1"; s.add(J, *pt(70, 13), text=(x + 69, y + 23, "l")); P = lambda q: s.at(f"{J}.{q}"); R_ = lambda q: P(q)[1]
    s.w(pt(66, 0), pt(67, 0), (x + 67, R_(1)), P(1), bold=True); s.w(pt(67, 0), pt(76, 0), pt(76, 21), pt(67, 21), (x + 67, R_(6)), P(6), bold=True)
    s.w(pt(59, 7), pt(62, 7), (x + 62, R_(2)), P(2)); s.w(P(5), (x + 65.5, R_(5)), (x + 65.5, R_(5) + 1.5)); s.gnd("GND", (x + 65.5, R_(5) + 1.5)); s.gnd("GND", f"{J}.MP")
    s.w(P(3), (x + 61, R_(3)), pt(61, 22), pt(4, 22)); s.lab(n("DETECT"), pt(50, 22), "r")
    # map link: the talking diode, and the listener on the HERE pin
    s.v(n("D5"), x + 27, y + 22, y + 28, flip=True, text="r"); s.lab("PING", pt(27, 28), "d")
    s.h(r("R", 5), y + 27, x + 57, x + 63, flip=True, text="t"); s.w(pt(63, 27), pt(64, 27), (x + 64, R_(4)), P(4)); s.lab(n("HERE"), pt(64, 25), "r")
    s.w(*X((57, 27), (54, 27))); s.v(r("R", 8), x + 54, y + 27, y + 33, text="r"); s.gnd("GND", pt(54, 33)); s.add(n("Q6"), *pt(49, 27), mirror=True, text=(x + 46.8, y + 27, "r")); s.w(n("Q6") + ".B", pt(54, 27)); s.gnd("GND", n("Q6") + ".E"); s.lab(n("LISTEN"), pt(51.5, 27), "d")
    c = s.at(n("Q6") + ".C"); s.w(c, (c[0], y + 24.5), (x + 43, y + 24.5)); s.lab(n("HEARD"), (x + 43, y + 24.5), "l")


def live(s, x, y, k, title):
    """a side without a switch: 20 V and ground straight on springs and posts, the HERE resistor on a spring, 22k to 20 V on the middle post. 30 wide, 30 high"""
    def one(j, yy): s.add(f"B{k}{j}", x + 16, y + yy, mirror=True, text=(x + 18, y + yy, "l"))
    s.title(title, x, y - 6); s.pwr("20V", (x + 2, y)); s.w((x + 2, y), (x + 14, y), bold=True); s.w((x + 12, y), (x + 12, y + 5), (x + 14, y + 5), bold=True); one(1, 0); s.add(f"J{k}2", x + 16, y + 5, text=(x + 18, y + 5, "l"))
    s.pwr("20V", (x + 1, y + 12.5)); s.h(f"R4{k}9", y + 12.5, x + 1, x + 8, text="b"); one(2, 12.5); s.w((x + 8, y + 12.5), f"B{k}2.1"); s.lab(f"SILENT{k}", (x + 9, y + 12.5), "r"); one(3, 17.5); s.w((x + 14, y + 17.5), (x + 13, y + 17.5), (x + 13, y + 25), (x + 14, y + 25)); s.w((x + 13, y + 20.5), (x + 15.5, y + 20.5)); s.gnd("GND", (x + 15.5, y + 20.5))
    s.add(f"J{k}1", x + 16, y + 26, text=(x + 18, y + 26, "l")); s.h(f"R4{k}5", y + 27, x + 1, x + 8, flip=True, text="t"); s.w((x + 8, y + 27), (x + 14, y + 27)); s.gnd("GND", (x + 1, y + 27)); s.lab(f"HERE{k}", (x + 9, y + 27), "d")

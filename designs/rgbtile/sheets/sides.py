"""Six equal switches, one per side of the tile, three rows of two."""
from board import *
TITLE_TEXT = "Six sides"
def draw(s):
    s.head(purpose="Each side of the park has its own switch. A side puts out 15 V only while a neighbor's DETECT contact is touching it, so an open side is always dead. The three wires go to a small contact board behind that side of the tile.")
    for k in range(1, 7):
        x, y = 8 + 78 * ((k - 1) % 2), 23 + 26 * ((k - 1) // 2); X = lambda *p: [(x + a, y + b) for a, b in p]; pt = lambda a, b: (x + a, y + b); n = lambda t: f"{t}{k}"; r = lambda t, j: f"{t}4{k}{j}"
        s.title(f"Side {k}", *pt(0, -6)); s.pwr("15V", pt(4, 0)); s.add(n("Q"), *pt(26, 1), rot=90, mirror=True, text=(x + 27.5, y + 4, "l")); s.w(pt(4, 0), n("Q") + ".1", bold=True)
        s.v(r("R", 1), x + 10, y, y + 10, text="l"); s.v(r("C", 1), x + 18, y, y + 10, text="l"); s.w(*X((10, 10), (18, 10))); s.w(*X((18, 10), (26, 10))); s.w(*X((26, 10), (36, 10))); s.w(n("Q") + ".4", pt(26, 10)); s.lab(n("GATE"), pt(20, 10), "r")
        s.w(n("Q") + ".5", pt(62, 0), bold=True); s.v(r("C", 2), x + 36, y, y + 10, flip=True, text="r"); s.v(r("R", 3), x + 45, y, y + 10, text="r"); s.gnd("GND", pt(45, 10)); s.lab(n("EDGE"), pt(50, 0), "r")
        s.v(r("R", 2), x + 26, y + 10, y + 18, text="r"); s.w(*X((26, 18), (62, 18))); s.lab(n("DETECT"), pt(48, 18), "r")
        for j, dy in ((1, 0), (2, 9), (3, 18)): w = f"W{k}{j}"; s.add(w, *pt(66, dy), mirror=True, text=(x + 68, y + dy, "l")); s.w(pt(62, dy), w + ".1", bold=j == 1)
        s.gnd("GND", pt(62, 9))

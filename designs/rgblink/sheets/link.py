from board import *
TITLE_TEXT = "Link board"
def draw(s):
    s.paper = (297, 210, "A4")
    s.head(); s.para("Two five-pin headers, joined pin to pin. It passes 15 V, ground and the data wire from one park to the next, and works either way round because the pins read the same from both ends.", 6, 8.4, 104)
    s.title("Plugs into one park", 8, 21); s.title("Plugs into the next park", 80, 21)
    s.add("J1", 14, 45, mirror=True, text=(11, 50, "l")); s.add("J2", 100, 45, text=(99, 50, "l"))
    for p, y in ((1, 27), (2, 36), (3, 45), (4, 54), (5, 63)):
        a, c = (16 + 9 - 2.5 * abs(p - 3), 89 + 2.5 * abs(p - 3)); k = dict(bold=p != 3)
        s.w(f"J1.{p}", (a, 42 + p), (a, y), (c, y), (c, 42 + p), f"J2.{p}", **k) if p != 3 else s.w("J1.3", "J2.3")
    s.pwr("15V", (40, 27)); s.pwr("15V", (40, 63)); s.gnd("GND", (56, 36)); s.gnd("GND", (56, 54)); s.lab("DATA", (66, 45), "r")
    s.para("Pins 1 and 5 carry 15 V, pins 2 and 4 carry ground, so the current splits over two pins each way. Made for 3 A.", 30, 70, 40)

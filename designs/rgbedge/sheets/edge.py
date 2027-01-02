from board import *
TITLE_TEXT = "Contact board"
def draw(s):
    s.paper = (297, 210, "A4")
    s.head(purpose="One per side of a tile, touching the same board on the next tile. The 15 V switch sits on the LED board.")
    s.title("Wires to the LED board", 8, 14)
    for r, y in (("W3", 24), ("W1", 42), ("W2", 57)): s.add(r, 12, y, text=(12, y - 2.6, "l"))
    def con(r, y): p = r[0] == "P"; s.add(r, 90 if p else 88, y, mirror=p, rot=0 if p else 270, text=(92, y, "l"))
    s.title("To the neighbor", 82, 14)
    s.w("W3.1", (58, 24), bold=True); s.lab("15V_EDGE", (26, 24), "r"); s.w((58, 24), (58, 20), bold=True); s.w((58, 24), (58, 28), bold=True)
    for r, y in (("P3", 20), ("TP3", 28)): con(r, y); s.w((58, y), f"{r}.1", bold=True)
    con("TP2", 42); s.w("W1.1", "TP2.1"); s.lab("DETECT", (26, 42), "r")
    con("P2", 49); s.w("P2.1", (54, 49)); s.h("R1", 49, 46, 54, flip=True, text="t"); s.lab("HERE", (57, 49), "r"); s.w((46, 49), (40, 49), (40, 57))
    s.w("W2.1", (58, 57)); s.w((58, 57), (58, 54)); s.w((58, 57), (58, 60)); s.gnd("GND", (30, 57))
    for r, y in (("P1", 54), ("TP1", 60)): con(r, y); s.w((58, y), f"{r}.1")
    s.para("The neighbor's DETECT pin is ground through its own 10k. When it lands on this board's DETECT pad, the LED board turns the 15 V on.", 82, 34, 29)
    s.title("The outer face, seen from outside the tile", 6, 66); s.box(6, 68.5, 68.5, 77.5, color=(120, 120, 120), dash="solid")
    for k, d, n in ((1, 6, "GND"), (2, 11, "DETECT"), (3, 16, "15 V")):
        for g in (-1, 1):
            x = 37 + g * k * 9; s.txt(n, x, 71, just="c"); s.txt("pad" if g < 0 else "pin", x, 73.5, just="c", size=1.7); s.txt(f"{g * d} mm", x, 76, just="c", size=1.7)

from board import *
TITLE_TEXT = "Contact board"
def draw(s):
    s.head(purpose="One sits on each side of a park tile and touches the same board on the next tile. Its 15 V pins stay dead until a neighbor has been there for about a second, so loose tiles cannot short out.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    # power path
    s.title("Cable to the LED board", 6, 23); s.add("J1", 12, 33, mirror=True, text=(6, 28, "l"))
    s.add("Q1", 100, 31, rot=90, mirror=True, text=(101.5, 34, "l")); s.w("J1.1", "Q1.1", bold=True); s.w("J1.7", (24, 36), (24, 30), bold=True); s.pwr("15V", (30, 30))
    for p in (2, 3, 5, 6): s.w(f"J1.{p}", (17, 28 + p + 1))
    s.w((17, 31), (17, 32)); s.w((17, 32), (17, 34)); s.w((17, 34), (17, 35)); s.w((17, 35), (17, 40)); gnd(17, 40); s.gnd("GND", "J1.MP"); s.w("J1.4", (19, 33)); s.lab("DATA", (19, 33), "r")
    s.title("15 V switch, slow turn-on", 86, 23); s.w("Q1.5", (138, 30), bold=True); s.lab("15V_EDGE", (121, 30), "r")
    s.v("R6", 92, 30, 40, text="l"); s.w((88, 40), (92, 40)); s.w((92, 40), (100, 40)); s.w((100, 40), (108, 40)); s.w("Q1.4", (100, 40)); s.v("C2", 108, 30, 40, flip=True, text="r"); s.v("R8", 116, 30, 40, text="r"); gnd(116, 40); s.lab("GATE", (94, 40), "r")
    s.v("R5", 100, 40, 50, text="r"); s.add("Q3", 99, 54, text=(101, 55, "l")); s.w((100, 50), "Q3.3"); s.gnd("GND", "Q3.2"); s.lab("GATE_ON", (100, 50.5), "r")
    # neighbour detection
    s.title("Is a neighbor there?", 6, 47); s.add("P6", 10, 58, text=(6, 55, "l")); s.w("P6.1", (29, 58)); s.v("D1", 18, 58, 66, text="r"); gnd(18, 66); s.pwr("15V", (26, 49)); s.v("R1", 26, 49, 58, text="r"); s.h("R9", 58, 29, 37); s.w((37, 58), (39, 58)); s.lab("DETECT", (19, 58), "r")
    s.add("Q2", 44, 58, unit=1, text=(46.5, 58, "l")); s.w((39, 58), "Q2.2"); s.gnd("GND", "Q2.1")
    # timer
    s.title("Waits about a second", 52, 37); s.w("Q2.6", (45, 50), (56, 50)); s.pwr("15V", (56, 43)); s.v("R2", 56, 43, 50, text="r"); s.w((56, 50), (64, 50)); s.w((64, 50), (72, 50)); s.lab("TIMER", (47, 50), "r")
    s.v("C1", 64, 50, 58, text="r"); gnd(64, 58); s.v("R3", 72, 47 + 3, 57, text="r"); s.v("R4", 72, 57, 64, text="r"); gnd(72, 64); s.w((72, 57), (94, 57), (94, 54), "Q3.1"); s.lab("TIMER_G", (77, 57), "r")
    # hold
    s.title("Holds the switch off while nobody is there", 43, 71); s.add("Q2", 44, 82, unit=2, text=(46.5, 82, "l")); s.w((39, 58), (39, 82), "Q2.5"); s.gnd("GND", "Q2.4"); s.lab("DET_G", (39, 70), "r")
    s.w("Q2.3", (45, 78), (56, 78))
    s.pwr("15V", (60, 75)); s.v("R7", 60, 75, 82, text="r"); s.w((56, 78), (56, 82), (60, 82)); s.lab("HOLD", (66, 82), "r")
    s.add("Q4", 79, 82, rot=180, mirror=True, text=(81.5, 82, "l")); s.w((60, 82), "Q4.1"); s.w("Q4.2", (80, 77)); s.pwr("15V", (80, 77)); s.w("Q4.3", (80, 86), (88, 86), (88, 40))
    # contacts
    s.title("To the neighbor", 132, 23)
    def con(r, y): s.add(r, 145 if r[0] == "P" else 143, y, mirror=r[0] == "P", rot=0 if r[0] == "P" else 270, text=(146, y, "l"))
    def group(refs, y0, x=138):
        ys = [y0 + 3.5 * i for i in range(len(refs))]
        for r, y in zip(refs, ys): con(r, y); s.w((x, y), f"{r}.1", bold=refs[0] == "P4")
        for a, b in zip(ys, ys[1:]): s.w((x, a), (x, b), bold=refs[0] == "P4")
        return ys[-1]
    group(["P4", "P5", "TP4", "TP5"], 30); y = group(["P2", "P3", "TP2", "TP3", "TP6"], 47); s.w((138, y), (138, y + 2)); gnd(138, y + 2); group(["P1", "TP1"], 70); s.w((133, 70), (138, 70)); s.lab("DATA", (133, 70), "l")
    # map of the outer face
    s.title("The outer face, seen from outside the tile", 6, 92); s.box(6, 99, 96, 109, color=(120, 120, 120), dash="solid")
    names = {4: "DATA", 8: "GND", 12: "GND", 16: "15 V", 20: "15 V", 24: "DETECT"}
    for d, n in names.items():
        for sgn in (-1, 1):
            x = 51 + sgn * d * 1.7; m = n if n != "DETECT" or sgn > 0 else "GND"; s.txt(m, x, 102, just="c"); s.txt(f"{sgn * d} mm", x, 107, just="c", size=1.7)
            s.txt("pad" if sgn < 0 else "pin", x, 104.5, just="c", size=1.7)
    s.para("Each pin lands on the pad that is the same distance from the middle on the next tile. DETECT lands on a ground pad, and that is how a board knows it has a neighbor.", 6, 94.5, 150)

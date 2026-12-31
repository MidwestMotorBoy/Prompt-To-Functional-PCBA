"""Mains terminal, noise filter, inrush limiter and the two bias supplies."""
from lib import *
TITLE_TEXT, BLOCK = "Mains input and filter", "AC Input"
def draw(s):
    s.head("LIVE MAINS SIDE", BLOCK + "|", [0, 1], swap={"the next three is LIVE": "the next five (to page 8) is LIVE"})
    T, B, E = 34, 64, 73
    s.title("Mains terminal, fuse and surge clamp", 6, 16); s.note(BLOCK + "|Mains terminal, fuse and surge clamp", 6, 18.4, 48)
    s.title("Conducted noise filter", 60, 16); s.note(BLOCK + "|Conducted noise filter", 60, 18.4, 62)
    s.title("Inrush limiter", 126, 16); s.note(BLOCK + "|Inrush limiter", 126, 18.4, 34)
    # terminal and fuse
    s.add("J101", 11, 52, mirror=True, text=(6, 59.5, "l"))
    s.w("J101.1", (15, 51), (15, T), bold=True); s.h("F101", T, 15, 26, bold=True); s.w((26, T), (62, T), bold=True)
    s.w("J101.2", (20, 52), (20, B), (62, B), bold=True); s.w("J101.3", (15, 53), (15, 55)); s.gnd("PE", (15, 55))
    s.lab("N", (21, B), "r"); s.lab("L_F", (36, T), "r"); s.value("120 V AC, 11 A", 16, 30)
    s.v("RV101", 34, T, B); s.chain(["R101", "R102"], 43, T, B); s.v("C101", 52, T, B)
    # two filter stages
    def choke(ref, x):
        s.add(ref, x, 52, 270, mirror=True, text=(x + 3, 52, "l"))
        s.w((x - 4, T), (x - 1, T), ref + ".1", bold=True); s.w((x - 4, B), (x - 1, B), ref + ".4", bold=True); s.w(ref + ".2", (x + 1, T), (x + 4, T), bold=True); s.w(ref + ".3", (x + 1, B), (x + 4, B), bold=True)
    choke("L101", 66); s.w((70, T), (99, T), bold=True); s.w((70, B), (99, B), bold=True)
    s.v("C102", 79, T, B); choke("L102", 103)
    for a, b, x in (("C104", "C105", 87), ("C106", "C107", 123)):
        s.v(a, x, T, E, c=69); s.v(b, x + 9, B, E, c=69); s.w((x, E), (x + 9, E)); s.gnd("PE", (x + 4.5, E))
    s.v("C103", 116, T, B); s.w((107, T), (136, T), bold=True); s.w((107, B), (152, B), bold=True)
    s.lab("L_1", (71, T), "r"); s.lab("N_1", (71, B), "r"); s.lab("L_2", (108, T), "r")
    # inrush limiter and its relay
    s.h("RT101", T, 136, 147, text="t", bold=True); s.w((147, T), (152, T), bold=True); s.lab("L_3", (152, T), "r"); s.lab("N_2", (152, B), "r")
    s.add("K101", 141.5, 47, 90, mirror=True, text=(134.5, 41.4, "l")); s.w("K101.13", (133.5, 45), (133.5, T), bold=True); s.w("K101.14", (149, 44), (149, T), bold=True)
    s.w("K101.A2", (138.5, 54)); s.w("K101.A1", (144.5, 54)); s.h("D101", 54, 138.5, 144.5, flip=True); s.h("R103", 54, 144.5, 153, flip=True); s.pwr("15VP", (153, 54))
    s.lab("RELAY_N", (138.5, 54), "l"); s.txt("contact", 145.2, 45, 1.5); s.txt("coil", 145.2, 50, 1.5); s.txt("to the active bridge", 146, 31.2, 1.6)
    # earth screws
    s.add("H3", 9, 71, text="r"); s.add("H4", 9, 77, text="r");
    s.gnd("PE", "H3.1"); s.gnd("PE", "H4.1")
    # bias supplies
    s.w((29, T), (29, 90)); s.h("F102", 90, 29, 41); s.lab("L_BIAS", (41, 90), "r")
    s.add("PS101", 56, 91); s.add("PS102", 56, 105); s.w((41, 90), "PS101.AC/L"); s.w((46, 90), (46, 104), "PS102.AC/L")
    s.w((24, B), (24, 96), (49, 96)); s.w("PS101.AC/N", (49, 92), (49, 106), "PS102.AC/N"); s.lab("N", (25, 96), "r")
    for ps, y, c, v, g in (("PS101", 90, "C108", "15VP", "PGND"), ("PS102", 104, "C109", "15VS", "GND")):
        s.side = ISO if g == "GND" else LIVE
        s.w(ps + ".+Vo", (73, y)); s.v(c, 66, y, y + 6); s.pwr(v, (73, y)); s.w(ps + ".-Vo", (62, y + 2), (62, y + 6), (66, y + 6)); s.gnd(g, (66, y + 6))
    s.side = LIVE; s.txt("live side", 76, 89.4, 2.0, LIVE, bold=True); s.txt("output side", 76, 103.4, 2.0, ISO, bold=True)
    s.barrier(56, 97.5, 100); s.txt("PS102 bridges the safety barrier", 76, 105.8, 1.9, (200, 0, 0), bold=True); s.barrier(56, 108.5, 112)
    s.title("Bias supplies", 86, 86); s.note(BLOCK + "|Bias supplies", 86, 88.4, 60)

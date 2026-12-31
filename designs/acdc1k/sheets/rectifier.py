"""Rectifier bridge, clamp, output filter, shunt with amplifier, output terminal."""
from lib import *
TITLE_TEXT, BLOCK = "Rectifier and output", "Rectifier and Output"
def draw(s):
    s.side = ISO; s.head("ISOLATED OUTPUT SIDE, ground is GND", BLOCK + "|")
    T, B = 29, 67
    s.title("Rectifier bridge with clamp", 6, 12); s.note(BLOCK + "|Rectifier bridge with clamp", 6, 14.5, 49)
    s.title("Output filter", 58, 12); s.note(BLOCK + "|Output filter", 58, 14.5, 44)
    s.title("Output terminal and protection", 108, 12); s.note(BLOCK + "|Output terminal and protection", 108, 14.5, 52)
    s.lab("SEC_1", (11, 43), "l"); s.w((11, 43), (22, 43), bold=True); s.lab("SEC_2", (11, 53), "l"); s.w((11, 53), (36, 53), bold=True); s.value("890 V peak", 7, 47.3)
    s.txt("from T302", 7, 40.4, 1.7)
    s.v("D501", 22, T, 43, bold=True); s.v("D503", 22, 43, B, bold=True, c=60); s.v("D502", 36, T, 53, bold=True, c=36); s.v("D504", 36, 53, B, bold=True)
    s.w((22, T), (62, T), bold=True); s.h("L501", T, 62, 78, bold=True); s.w((78, T), (152, T), bold=True); s.lab("RECT_P", (41, T), "r"); s.lab("RECT_N", (41, B), "r")
    s.v("D505", 52, T, 41, flip=True); s.v("C501", 52, 41, B); s.lab("CLAMP", (53, 41), "r")
    for i, r in enumerate(("R501", "R502", "R503")): s.h(r, 41, 58 + 8 * i, 66 + 8 * i)
    s.w((52, 41), (58, 41)); s.w((82, 41), (85, 41), (85, T)); s.w((22, B), (66, B), bold=True); s.h("R506", B, 66, 77, flip=True, bold=True, text="t"); s.w((77, B), (147, B), bold=True)
    for c, x in (("C503", 95), ("C504", 103), ("C505", 111), ("C506", 119)): s.v(c, x, T, B)
    s.v("D506", 127, T, B); s.chain(["R509", "R510", "R511", "D507"], 134, T, B, flip=("D507",)); s.chain(["C509", "C510"], 140, T, B, flip=("C510",))
    s.w((140, 48), (138, 48)); s.gnd("PE", (138, 48))
    s.add("J501", 154, T, text=(160, 25.6, "r")); s.w("J501.2", (148.5, 30), (148.5, B), (147, B), bold=True)
    s.add("TP501", 90, T, text="t"); s.add("TP502", 90, B, text="t"); s.gnd("GND", (85, B)); s.w((142.5, T), (142.5, 26)); s.lab("VOUT", (142.5, 26), "r"); s.value("0 to 400 V, 5 A up to 200 V, 1000 W above", 101, 26.4)
    # amplifier
    s.title("Current shunt and amplifier", 6, 77); s.note(BLOCK + "|Current shunt and amplifier", 6, 79.5, 44)
    s.v("R508", 66, B, 75); s.v("R507", 77, B, 75); s.w((66, 75), (66, 89), (83, 89), (83, 86)); s.w((77, 75), (77, 81), (83, 81), (83, 84))
    s.add("U501", 86, 85, text=(87, 88, "l")); s.v("C507", 80, 81, 89, text="l"); s.lab("SH_P", (78, 81), "r"); s.lab("SH_N", (69, 89), "r")
    s.w("U501.V+", (85, 76)); s.pwr("5VS", (85, 76)); s.w((85, 76), (95, 76)); s.v("C508", 95, 76, 82); s.gnd("GND", (95, 82)); s.gnd("GND", "U501.GND")
    s.w("U501.1", (104, 85)); s.add("TP503", 101, 85, text="t"); s.lab("ISENSE_OUT", (104, 85), "r"); s.value("0.4 V per ampere: 2.0 V at 5 A", 104, 87)

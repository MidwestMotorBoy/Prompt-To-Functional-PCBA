"""The power path in two rows: charger to 5 V on top, 5 V to the terminal below."""
from board import *
TITLE_TEXT = "Power path: USB-C to the 5 V output"
def draw(s):
    s.head(purpose="Top row: the charger is asked for 9 V, and a converter makes 5 V from it. Bottom row: the 5 V passes a current sensor and an electronic switch on its way to the terminal.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    # ---- top row: rail VBUS at y 24
    T = 24
    s.title("USB-C input, asks for 9 V", 6, 16); s.add("J101", 14, 38, text="tl"); s.gnd("GND", "J101.SHIELD"); s.gnd("GND", "J101.GND")
    s.w("J101.VBUS", (23, 32), (23, T)); s.w((23, T), (96, T), bold=True); s.pwr("VBUS", (23, T))
    s.add("D101", 29, 27, text="r"); s.gnd("GND", "D101.GND"); s.v("C101", 39, T, 30); gnd(39, 30)
    U = lambda p: "U101." + p
    s.add("U101", 62, 46, text="t"); s.w("J101.CC1", (41, 34), (41, 46), U("CC1")); s.w("J101.CC2", (40, 35), (40, 47), U("CC2"))
    s.v("R102", 46, T, 34); s.w((46, 34), (46, 44), U("VBUS")); s.v("R101", 56, T, 34); s.w((56, 34), (56, 43), U("VHV")); s.w((56, 34), (51, 34)); s.v("C102", 51, 34, 40, text="r"); gnd(51, 40)
    s.w(U("DP"), (55, 48), (55, 49), U("DM"))
    s.w(U("PG"), (80, 43)); s.lab("PD_OK_N", (80, 43), "r"); s.v("R104", 71, 36, 43); s.pwr("3V3", (71, 36)); s.add("TP7", 77, 43, text="t")
    s.w(U("CFG1"), (73, 45)); s.v("R103", 73, 45, 51); gnd(73, 51); s.w(U("GND"), (68, 49)); s.gnd("GND", (68, 49), down=1)
    s.txt("6.8k asks for 9 V", 74, 52.5, 1.8)
    # converter
    s.title("5 V, 3 A converter, 400 kHz", 84, 16); V = lambda p: "U201." + p
    s.add("TP3", 78, T, text="t"); s.v("C202", 83, T, 30); gnd(83, 30); s.v("C201", 89.5, T, 30); gnd(89.5, 30)
    s.add("U201", 104, 38, text="t"); s.w((96, T), (96, 36), V("VIN"), bold=True); s.w((96, 36), (96, 38), V("EN")); s.gnd("GND", V("GND"))
    s.w(V("VCC"), (96, 40)); s.v("C206", 96, 40, 46, text="l"); gnd(96, 46)
    s.w(V("BOOT"), (110, 36), (110, 32)); s.h("C203", 32, 110, 117); s.w((117, 32), (117, 37)); s.w(V("SW"), (117, 37), bold=True); s.lab("SW", (112, 37), "r")
    s.h("L201", 37, 117, 126, bold=True); s.w((126, 37), (155, 37), bold=True); s.pwr("5V", (133, 37)); s.value("5.02 V", 135, 34.4); s.add("TP4", 144, 37, text="t")
    s.w(V("FB"), (111, 39), (111, 43), (133, 43)); s.lab("FB", (113, 43), "r")
    s.v("C209", 126, 37, 43, text="l"); s.v("R201", 133, 37, 43); s.v("R202", 133, 43, 49); gnd(133, 49)
    for r, x in (("C204", 138.5), ("C205", 144), ("C207", 149.5), ("C208", 155)): s.v(r, x, 37, 43); gnd(x, 43)
    s.para("C209 is an empty place, to be filled only if the 5 V rings on the bench.", 137, 48, 22)
    # ---- bottom row: rail 5V to 5V_OUT at y 68
    R = 68
    s.title("Current sensor: 0.5 V per ampere", 6, 60); s.pwr("5V", (12, R)); s.w((12, R), (18, R), bold=True); s.h("R301", R, 18, 28, bold=True); s.w((28, R), (72, R), bold=True); s.lab("5V_SW", (32, R), "r")
    s.add("U301", 40, 82, text=(41.2, 85.5, "l")); 
    s.v("R302", 18, R, 75, text="l"); s.v("R303", 28, R, 75, text="r"); s.w((18, 75), (18, 81), "U301.+"); s.w((28, 75), (28, 83), "U301.-"); s.h("C301", 78, 18, 28, text="t")
    s.lab("SNS_P", (30, 81), "r"); s.lab("SNS_N", (30, 83), "r")
    s.w("U301.V+", (39, 73), (44, 73)); s.pwr("3V3", (39, 73)); s.v("C302", 44, 73, 79); gnd(44, 79); s.gnd("GND", "U301.GND")
    s.w("U301.1", (49, 82)); s.h("R304", 82, 49, 56); s.v("C303", 57, 82, 88); s.w((56, 82), (62, 82)); gnd(57, 88); s.lab("ISENSE", (62, 82), "r"); s.add("TP8", 60, 82, text="t")
    s.title("Output switch, soft start 9 ms", 60, 60); W = lambda p: "U302." + p
    s.v("C309", 63, R, 74, text="l"); gnd(63, 74); s.add("U302", 78, 71, text="t")
    for p, y in (("1", R), ("2", 69), ("4", 70)): s.w((72, y), W(p))
    s.w((72, R), (72, 70)); s.w(W("ON"), (71, 72), (71, 80)); s.v("R307", 71, 80, 86); gnd(71, 86); s.lab("OUT_EN", (79, 80), "r"); s.w((71, 80), (79, 80)); s.add("TP9", 75, 80, text="r")
    s.w((84, R), (84, 69), W("8")); s.w(W("5"), (84, 72), (84, 73), W("9")); s.gnd("GND", (84, 73)); s.w(W("CT"), (89, 71)); s.v("C308", 89, 71, 77); gnd(89, 77)
    s.w(W("7"), (122, R), bold=True); s.title("5 V output", 100, 60); s.pwr("5V_OUT", (98, R)); s.add("TP5", 103, R, text="t")
    s.v("C304", 104, R, 74); gnd(104, 74); s.v("D301", 112, R, 74); gnd(112, 74)
    s.add("J301", 124, R, text="r"); s.w("J301.2", (120, 69)); s.gnd("GND", (120, 69), down=2)
    for r, x in (("TP1", 136), ("TP2", 142)): s.add(r, x, 74, text="t"); gnd(x, 74)
    s.txt("ground test points", 139, 69.5, 1.8, just="c")
    s.para("R302 and R303 pick up the voltage right at the shunt R301 (10 milliohm). U301 multiplies it by 50, so 3 A reads as 1.5 V.", 6, 94, 48)
    s.para("U302 is off until the controller raises OUT_EN: R307 holds it low while the controller is blank or in reset. C308 sets the slow rise.", 60, 94, 48)

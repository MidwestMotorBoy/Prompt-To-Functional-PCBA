"""The whole board on one page: USB-C in at the left, 5 V rail along the top, three switched groups of 12 LEDs."""
from board import *
TITLE_TEXT = "LED light board"
def draw(s):
    s.head(purpose="5 V from USB-C feeds 36 white LEDs in three groups of 12. Each switch turns on one group's transistor, so one, two or three groups light: 1/3, 2/3 or full brightness. There is no microcontroller.")
    T = (24, 52, 80)                                              # the 5 V rail of each group; the return rail is 13 below, its transistor below that
    # input: connector, fuse, clamp, capacitors, and on into the rail of group 1
    s.title("USB-C input, 5 V only", 6, 15); s.add("J1", 14, 34, text="tl")
    s.w("J1.VBUS", (23, 28), (23, 24)); s.lab("VBUS", (23, 24), "u"); s.h("F1", 24, 23, 34, bold=True, text="t")
    s.w("J1.CC1", (31, 30)); s.v("R1", 31, 30, 36); s.gnd("GND", (31, 36)); s.w("J1.CC2", (24, 31)); s.v("R2", 24, 31, 36); s.gnd("GND", (24, 36))
    for p in ("J1.SHIELD", "J1.GND"): s.gnd("GND", p)
    for r, x, f in (("D1", 38, False), ("C1", 46, False), ("C2", 54, False)): s.v(r, x, 24, 31, flip=f); s.gnd("GND", (x, 31))
    s.w((34, 24), (154, 24), bold=True); s.pwr("5V", (36, 24)); s.value("0.75 A at full brightness", 39, 21.6)
    s.w((154, 24), (154, 80), bold=True)
    # switch
    s.title("Brightness switch", 6, 58); s.add("SW1", 19, 71, text="b")
    for p in "123": s.w("SW1." + p, (13, s.at("SW1." + p)[1]))
    s.w((13, 72), (13, 70)); s.pwr("5V", (13, 70), up=2)
    s.w("SW1.6", (30, 70), (30, 43), (38, 43)); s.w("SW1.5", (38, 71)); s.w("SW1.4", (30, 72), (30, 99), (38, 99))
    # three groups
    for g, t in enumerate(T, 1):
        ret, gy = t + 13, t + 19
        s.title(f"Group {g}: 12 white 6000 K LEDs, 20 mA each", 66, t - 4.5)
        if g > 1: s.w((66, t), (154, t), bold=True)
        for i in range(12):
            x = 66 + 7.5 * i; n = 100 * g + i + 1
            s.v(f"D{n}", x, t, t + 6.5, flip=True, text="r", hide_value=True); s.v(f"R{n}", x, t + 6.5, ret)
        s.w((61, ret), (148.5, ret), bold=True); s.lab(f"LED_RTN{g}", (61, ret), "l")
        s.add(f"Q{g}", 60, gy, text="r"); s.w((61, ret), f"Q{g}.D", bold=True); s.gnd("GND", f"Q{g}.S")
        s.lab(f"SW{g}", (33, gy), "r"); s.h(f"R{2 + g}", gy, 38, 46); s.w((46, gy), f"Q{g}.G"); s.lab(f"GATE{g}", (47, gy), "r")
        s.v(f"R{5 + g}", 52, gy, gy + 6); s.gnd("GND", (52, gy + 6))
    s.para("With a switch open, the 100k resistor holds the gate at ground and the group stays off.", 6, 80, 22)

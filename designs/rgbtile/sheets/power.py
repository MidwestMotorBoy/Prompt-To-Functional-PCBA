"""Main power left to right, 3.3 V below, sockets at the bottom."""
from board import *
TITLE_TEXT = "Links and power"
def draw(s):
    s.head(purpose="Top: this park takes 15 V through its own small fuse, makes 5 V, and feeds the LEDs through a switch with a current limit. Middle: 3.3 V for the Wi-Fi chip. Bottom: the six sockets, joined pin to pin, so power and data pass straight through to the neighbors without a fuse.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    s.title("This park's fuse", 8, 17); s.pwr("15V", (10, 24)); s.h("F1", 24, 10, 20, bold=True, text="t"); s.w((20, 24), (44, 24), bold=True); s.lab("15V_TILE", (21, 24), "r")
    s.v("C1", 24, 24, 31, text="l"); gnd(24, 31); s.v("C2", 30, 24, 31, text="r"); gnd(30, 31)
    s.title("15 V to 5 V, 2 A converter", 36, 17); s.chain(["R1", "R2"], 40, 24, 38); gnd(40, 38);
    s.add("U1", 48, 25, text="t"); s.w((40, 31), (42.5, 31), (42.5, 26), "U1.EN"); s.lab("START", (42.5, 31), "r"); s.gnd("GND", "U1.GND"); s.w("U1.SW", (62, 24), bold=True); s.h("L1", 24, 62, 70, bold=True, text="t"); s.lab("SW", (55, 24), "r")
    s.w("U1.BST", (55, 25), (55, 32), (60, 32)); s.v("C3", 60, 24, 32, flip=True, text="r"); s.lab("BOOT", (56, 32), "d"); s.w("U1.FB", (53, 26), (53, 36), (72, 36), (72, 24))
    s.w((70, 24), (95.5, 24), bold=True); s.pwr("5V", (78, 24)); s.v("C4", 78, 24, 31, text="l"); gnd(78, 31); s.v("C5", 84, 24, 31, text="r"); gnd(84, 31)
    s.para("R1 and R2 keep the converter off below about 10 V, so a park never drags down a weak or wrong supply.", 38, 42, 40)
    s.title("LED supply, cut off above 0.79 A", 92, 17); s.add("U2", 100, 26, text=(100, 30.5, "c")); s.w("U2.GND", (94, 27)); gnd(94, 27); s.w("U2.EN", (90, 25), (90, 33)); s.lab("LED_EN", (90, 33), "d")
    s.w("U2.ILIM", (108, 25)); s.v("R3", 108, 25, 32, text="r"); gnd(108, 32); s.w("U2.OUT", (128, 24), bold=True); s.v("C8", 119, 24, 31, text="l"); gnd(119, 31); s.v("C10", 128, 24, 31); gnd(128, 31); s.pwr("5V_LED", (119, 24))
    s.para("If the LEDs ask for too much, U2 turns them off and keeps them off until the power is cycled or the module switches them on again.", 96, 38, 42)
    y = 56; s.title("3.3 V supply", 8, y - 7); s.pwr("5V", (10, y)); s.h("D2", y, 10, 20, flip=True, text="t"); s.lab("USB_5V", (10, y + 7), "l"); s.h("D3", y + 7, 10, 20, flip=True, text="t"); s.w((20, y + 7), (22, y + 7), (22, y))
    s.w((20, y), (39, y)); s.lab("5V_OR", (24, y), "r"); s.v("C11", 32, y, y + 7, text="l"); gnd(32, y + 7); s.add("U3", 42, y + 1, text="t"); s.w("U3.EN", (37, y + 1), (37, y)); s.gnd("GND", "U3.GND"); s.w("U3.VOUT", (52, y)); s.pwr("3V3", (52, y)); s.v("C12", 52, y, y + 7); gnd(52, y + 7)
    s.para("D2 feeds the chip in normal use. D3 feeds it from a USB cable while the first firmware is loaded, with the LEDs dark.", 62, 56, 40)
    s.title("Test points", 112, y - 7)
    for i, n in enumerate(("5V", "5V_LED", "3V3", "GND")):
        x = 115 + 8 * i; s.add(f"TP{i + 1}", x, y, text="t"); s.w((x, y), (x, y + 1)); s.gnd(n, (x, y + 1)) if n == "GND" else s.lab(n, (x, y + 1), "d")
    s.title("Six link sockets on the bottom, one per side of the tile, all in parallel", 8, 75)
    for i in range(6):
        x, y = 20 + 25 * i, 85; J = f"J{i + 1}"; s.add(J, x, y, text="r")
        s.w(J + ".1", (x - 11, y - 2), (x - 11, y + 2), J + ".5"); s.pwr("15V", (x - 11, y - 2)); s.w(J + ".2", (x - 9, y - 1), (x - 9, y + 5)); s.w(J + ".4", (x - 9, y + 1)); gnd(x - 9, y + 5); s.lab("DATA", J + ".3", "l")

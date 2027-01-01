"""Main power left to right, 3.3 V below."""
from board import *
TITLE_TEXT = "Power"
def draw(s):
    s.head(purpose="Top: this park takes 20 V through its own small fuse, makes 5 V, and feeds the LEDs through a switch with a current limit. Middle: 3.3 V for the Wi-Fi module. Bottom: what turns the LEDs on and off. The 20 V passes on to the four sides without going through this fuse.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    s.title("This park's fuse", 8, 17); s.pwr("20V", (10, 24)); s.h("F1", 24, 10, 20, bold=True, text="t"); s.w((20, 24), (44, 24), bold=True); s.lab("20V_TILE", (21, 24), "r")
    s.v("C1", 24, 24, 31, text="l"); gnd(24, 31); s.v("C2", 30, 24, 31, text="r"); gnd(30, 31)
    s.title("20 V to 5 V, 2 A converter", 36, 17); s.chain(["R1", "R2"], 40, 24, 38); gnd(40, 38);
    s.add("U1", 48, 25, text="t"); s.w((40, 31), (42.5, 31), (42.5, 26), "U1.EN"); s.lab("START", (42.5, 31), "r"); s.gnd("GND", "U1.GND"); s.w("U1.SW", (62, 24), bold=True); s.h("L1", 24, 62, 70, bold=True, text="t"); s.lab("SW", (55, 24), "r")
    s.w("U1.BST", (55, 25), (55, 32), (60, 32)); s.v("C3", 60, 24, 32, flip=True, text="r"); s.lab("BOOT", (56, 32), "d"); s.w("U1.FB", (53, 26), (53, 36), (72, 36), (72, 24))
    s.w((70, 24), (95.5, 24), bold=True); s.pwr("5V", (78, 24)); s.v("C4", 78, 24, 31, text="l"); gnd(78, 31); s.v("C5", 84, 24, 31, text="r"); gnd(84, 31)
    s.para("R1 and R2 keep the converter off below about 12.8 V, so a park never drags down a weak or wrong supply.", 38, 42, 40)
    s.title("LED supply, cut off above 0.35 A", 92, 17); s.add("U2", 100, 26, text=(100, 30.5, "c")); s.w("U2.GND", (94, 27)); gnd(94, 27); s.w("U2.EN", (90, 25), (90, 33)); s.lab("LED_EN", (90, 33), "d")
    s.w("U2.ILIM", (108, 25)); s.v("R3", 108, 25, 32, text="r"); gnd(108, 32); s.w("U2.OUT", (128, 24), bold=True); s.v("C8", 119, 24, 31, text="l"); gnd(119, 31); s.v("C10", 128, 24, 31); gnd(128, 31); s.pwr("5V_LED", (119, 24))
    s.para("If the LEDs ask for too much, U2 turns them off and keeps them off until the power is cycled or the module switches them on again.", 96, 38, 42)
    y = 56; s.title("3.3 V supply", 8, y - 7); s.pwr("5V", (10, y)); s.h("D2", y, 10, 20, flip=True, text="t"); s.lab("USB_5V", (10, y + 7), "l"); s.h("D3", y + 7, 10, 20, flip=True, text="t"); s.w((20, y + 7), (22, y + 7), (22, y))
    s.w((20, y), (39, y)); s.lab("5V_OR", (24, y), "r"); s.v("C11", 32, y, y + 7, text="l"); gnd(32, y + 7); s.add("U3", 42, y + 1, text="t"); s.w("U3.EN", (37, y + 1), (37, y)); s.gnd("GND", "U3.GND"); s.w("U3.VOUT", (52, y)); s.pwr("3V3", (52, y)); s.v("C12", 52, y, y + 7); gnd(52, y + 7)
    s.para("D2 feeds the chip in normal use. D3 feeds it from a USB cable while the first firmware is loaded, with the LEDs dark.", 62, 56, 40)
    s.title("Test points", 112, y - 7)
    for i, n in enumerate(("5V", "5V_LED", "3V3", "GND")):
        x = 115 + 8 * i; s.add(f"TP{i + 1}", x, y, text="t"); s.w((x, y), (x, y + 1)); s.gnd(n, (x, y + 1)) if n == "GND" else s.lab(n, (x, y + 1), "d")
    s.title("Heat cut-off: 50 °C as built, 60 °C with R13", 8, 76); s.pwr("3V3", (12, 84)); s.v("C14", 12, 84, 91, text="r"); gnd(12, 91); s.v("R13", 21, 84, 93, text="r"); s.v("R14", 21, 93, 100, text="r"); gnd(21, 100)
    s.add("U6", 36, 93, text=(36, 87, "c")); s.w((12, 84), (21, 84)); s.w((21, 84), (30, 84), (30, 91), "U6.VS"); s.w((21, 93), "U6.TRIPSET1"); s.w("U6.TRIPSET0", (28, 92), (28, 94)); s.w("U6.HYSTSET", (28, 94)); s.w((28, 94), (28, 95)); s.w("U6.GND", (28, 95)); s.w((28, 95), (28, 98)); gnd(28, 98)
    s.title("LED supply on or off", 56, 76); s.lab("MCU_LED_EN", (58, 86), "l"); s.w((58, 86), (62, 86)); s.h("R12", 86, 62, 70, text="t"); s.w((70, 86), (73, 86)); s.w((73, 86), (78, 86)); s.v("R4", 78, 79, 86, text="r"); s.pwr("3V3", (78, 79)); s.w((78, 86), (86, 86)); s.lab("LED_EN", (86, 86), "r")
    s.w("U6.OUT", (73, 91), (73, 86))
    s.para("LED_EN high lights the LEDs. The Wi-Fi module can pull it low through R12 to turn them off. If the board gets too hot, U6 holds it low until the board is 5 °C cooler, whatever the module says.", 98, 82, 46)
    s.para("R13 is NOT fitted: the LEDs go off at 50 °C, which is safe for any park. Fit R13 to raise that to 60 °C only when BOTH are true: the park is a hollow PLA shell at least 20 mm above the board, and the base is PETG.", 98, 91, 46)

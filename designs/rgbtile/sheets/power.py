"""Main power left to right, 3.3 V below."""
from board import *
TITLE_TEXT = "Power"
def draw(s):
    s.head(purpose="Top: this park takes 20 V from its sides or its USB-C socket, makes 4 V, and feeds the LEDs. Middle: 3.3 V for the Wi-Fi module. Bottom: the temperature sensor. There is no fuse: the USB charger's own limit is the only protection.")
    gnd = lambda x, y: s.gnd("GND", (x, y)); Y = 26                     # the supply rail; the switch node and everything after it lies one unit lower, as the chip's pins do
    s.title("20 V from a side or USB", 8, 17); s.pwr("20V", (10, Y)); s.w((10, Y), (44, Y), bold=True)
    s.v("C1", 21, Y, Y + 7, text="l"); gnd(21, Y + 7); s.v("C2", 26, Y, Y + 7, text="r"); gnd(26, Y + 7); s.v("D1", 33, Y, Y + 7, text=(33, Y + 11.5, "c")); gnd(33, Y + 7)
    s.para("If a tile is ever yanked sideways and gets 20 V backwards, D1 takes the current until the charger cuts off.", 8, 43, 26)
    s.title("20 V to 4 V, 2 A converter", 38, 17); s.chain(["R1", "R2"], 40, Y, Y + 14); gnd(40, Y + 14)
    s.add("U1", 48, Y + 1, text=(44.5, Y - 4.2, "l")); s.w((40, Y + 7), (42.5, Y + 7), (42.5, Y + 2), "U1.EN"); s.lab("START", (42.5, Y + 7), "r"); s.gnd("GND", "U1.GND")
    Y += 1; s.w("U1.SW", (62, Y), bold=True); s.lab("SW", (53, Y), "r"); s.w("U1.BOOT", (54, Y - 1), (54, Y - 6), (59, Y - 6)); s.v("C3", 59, Y - 6, Y, text="r"); s.lab("BOOT", (54.5, Y - 6), "r")
    s.h("L1", Y, 64, 72, bold=True, text="t"); s.w((62, Y), (64, Y), bold=True); s.w((72, Y), (98, Y), bold=True)
    s.v("R28", 74, Y, Y + 8, flip=True, text="l"); s.v("C18", 79, Y, Y + 8, flip=True, text="r"); s.v("R27", 74, Y + 8, Y + 15, text="r"); gnd(74, Y + 15)
    s.w("U1.FB", (53.5, Y + 1), (53.5, Y + 8), (74, Y + 8)); s.w((74, Y + 8), (79, Y + 8)); s.lab("FB", (55, Y + 8), "r")
    s.pwr("4V", (89, Y)); s.v("C4", 89, Y, Y + 7, text="r"); gnd(89, Y + 7); s.v("C5", 96, Y, Y + 7, text="r"); gnd(96, Y + 7)
    s.para("R1 and R2 keep the converter off below about 13 V, so a park never drags down a weak or wrong supply.", 38, 47, 34)
    s.para("R28 over R27 sets the 4 V: 0.596 V x (1 + 27/4.7) = 4.02 V. C18 lets the converter answer quickly when the load jumps.", 77, 42, 32)
    s.title("LED supply", 108, 17); s.w((98, Y), (128, Y), bold=True); s.pwr("4V", (128, Y)); s.v("C10", 110, Y, Y + 7, text="r"); gnd(110, Y + 7); s.v("D4", 120, Y, Y + 7, text="r"); gnd(120, Y + 7)
    s.para("The LEDs hang straight on the 4 V. They would take up to 7.5 V, but at 4 V they waste less as heat and understand the module's 3.3 V signal. The firmware turns them off by sending black, and a restart does the same. If U1 ever lets 20 V through, D4 shorts the 4 V and the charger cuts off.", 114, 42, 42)
    y = 66; s.title("3.3 V supply", 8, y - 8); s.pwr("4V", (20, y)); s.w((20, y), (34, y)); s.v("C11", 26, y, y + 7, text="l"); gnd(26, y + 7); s.add("U3", 40, y, text="t"); s.w((34, y), "U3.VI"); s.gnd("GND", "U3.GND"); s.w("U3.VO", (54, y)); s.pwr("3V3", (50, y)); s.v("C12", 54, y, y + 7, text="r"); gnd(54, y + 7)
    s.para("U3 needs only 0.1 V more than it gives out, 0.4 V in a radio burst, so 4 V is enough for it.", 66, 66, 30)
    s.title("Test points", 112, y - 8)
    for i, (k, n) in enumerate(((1, "4V"), (2, "20V"), (3, "3V3"), (4, "GND"))):
        x = 114 + 8 * i; s.add(f"TP{k}", x, y, text="t"); s.w((x, y), (x, y + 1)); s.gnd(n, (x, y + 1)) if n == "GND" else s.lab(n, (x, y + 1), "d")
    y = 88; s.title("Board temperature", 8, y - 6); s.pwr("3V3", (14, y)); s.v("RT1", 14, y, y + 7, text="r"); s.v("R24", 14, y + 7, y + 14, text="r"); s.v("R13", 14, y + 14, y + 20, text="r"); gnd(14, y + 20); s.lab("TEMP", (14, y + 7), "r"); s.w((14, y + 14), (34, y + 14)); s.v("C14", 29, y + 14, y + 20, text="r"); gnd(29, y + 20); s.lab("TEMP_ADC", (34, y + 14), "r")
    s.para("RT1 sits between two LEDs. TEMP_ADC rises as the board warms: 0.13 V at 25 °C, 0.32 V at 50 °C, 0.42 V at 60 °C. A broken part or joint turns the LEDs off.", 48, y + 3, 40)
    s.para("The firmware dims the LEDs as the board nears the limit and turns them off at the limit. The limit is a setting, changed over Wi-Fi.", 48, y + 12, 40)

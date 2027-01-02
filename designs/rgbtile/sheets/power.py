"""Main power left to right, 3.3 V below."""
from board import *
TITLE_TEXT = "Power"
def draw(s):
    s.head(purpose="Top: this park takes 20 V from its sides or its USB-C socket, makes 5 V, and feeds the LEDs. Middle: 3.3 V for the Wi-Fi module. Bottom: the temperature sensor. There is no fuse: the USB charger's own limit is the only protection.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    s.title("20 V from a side or USB", 8, 17); s.pwr("20V", (10, 24)); s.w((10, 24), (44, 24), bold=True)
    s.v("C1", 21, 24, 31, text="l"); gnd(21, 31); s.v("C2", 26, 24, 31, text="r"); gnd(26, 31); s.v("D1", 33, 24, 31, text=(33, 35.5, "c")); gnd(33, 31)
    s.para("If a tile is ever yanked sideways and gets 20 V backwards, D1 takes the current until the charger cuts off.", 8, 39.5, 26)
    s.title("20 V to 5 V, 2 A converter", 36, 17); s.chain(["R1", "R2"], 40, 24, 38); gnd(40, 38);
    s.add("U1", 48, 25, text="t"); s.w((40, 31), (42.5, 31), (42.5, 26), "U1.EN"); s.lab("START", (42.5, 31), "r"); s.gnd("GND", "U1.GND"); s.w("U1.SW", (62, 24), bold=True); s.h("L1", 24, 62, 70, bold=True, text="t"); s.lab("SW", (55, 24), "r")
    s.w("U1.BST", (55, 25), (55, 32), (60, 32)); s.v("C3", 60, 24, 32, flip=True, text="r"); s.lab("BOOT", (56, 32), "d"); s.w("U1.FB", (53, 26), (53, 36), (72, 36), (72, 24))
    s.w((70, 24), (95.5, 24), bold=True); s.pwr("5V", (78, 24)); s.v("C4", 78, 24, 31, text="l"); gnd(78, 31); s.v("C5", 84, 24, 31, text="r"); gnd(84, 31)
    s.para("R1 and R2 keep the converter off below about 12.8 V, so a park never drags down a weak or wrong supply.", 38, 42, 40)
    s.title("LED supply", 96, 17); s.w((95.5, 24), (121, 24), bold=True); s.pwr("5V", (121, 24)); s.v("C10", 102, 24, 31, text="r"); gnd(102, 31); s.v("D4", 113, 24, 31, text="r"); gnd(113, 31)
    s.para("The LEDs hang straight on the 5 V. The firmware turns them off by sending black, and a restart does the same. The converter and the charger are the last limits. If U1 ever lets 20 V through, D4 shorts the 5 V and the charger cuts off.", 92, 38, 44)
    y = 56; s.title("3.3 V supply", 8, y - 7); s.pwr("5V", (20, y)); s.w((20, y), (34, y)); s.v("C11", 26, y, y + 7, text="l"); gnd(26, y + 7); s.add("U3", 40, y, text="t"); s.w((34, y), "U3.VI"); s.gnd("GND", "U3.GND"); s.w("U3.VO", (54, y)); s.pwr("3V3", (52, y)); s.v("C12", 54, y, y + 7, text="r"); gnd(54, y + 7)
    s.para("While the first firmware is loaded, the USB adapter feeds the 5 V line itself. The side contacts stay dead.", 64, 56, 24)
    s.title("Test points", 112, y - 7)
    for i, (k, n) in enumerate(((1, "5V"), (2, "20V"), (3, "3V3"), (4, "GND"))):
        x = 112 + 8 * i; s.add(f"TP{k}", x, y, text="t"); s.w((x, y), (x, y + 1)); s.gnd(n, (x, y + 1)) if n == "GND" else s.lab(n, (x, y + 1), "d")
    s.title("Board temperature", 8, 75); s.pwr("3V3", (14, 81)); s.v("RT1", 14, 81, 88, text="r"); s.v("R24", 14, 88, 95, text="r"); s.v("R13", 14, 95, 102, text="r"); gnd(14, 102); s.lab("TEMP", (14, 88), "r"); s.w((14, 95), (34, 95)); s.v("C14", 29, 95, 102, text="r"); gnd(29, 102); s.lab("TEMP_ADC", (34, 95), "r")
    s.para("RT1 sits between two LEDs. TEMP_ADC rises as the board warms: 0.13 V at 25 °C, 0.32 V at 50 °C, 0.42 V at 60 °C. A broken part or joint turns the LEDs off.", 48, 84, 40)
    s.para("The firmware dims the LEDs as the board nears the limit and turns them off at the limit. The limit is a setting, changed over Wi-Fi.", 48, 93, 40)

"""The Wi-Fi module in the middle, inputs left, LED data right."""
from board import *
TITLE_TEXT = "Wi-Fi control"
def draw(s):
    s.head(purpose="The Wi-Fi module runs WLED and sends one data line to all 36 LEDs. Its built-in address makes this park different from every other, and its name is set in the app.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    s.add("U4", 62, 54, mirror=True, text=(62, 69.5, "c")); s.gnd("GND", "U4.GND")
    s.title("First firmware only", 6, 25); s.add("J7", 14, 40, mirror=True, text=(8, 34, "l")); s.w("J7.1", (18, 39), (18, 32)); s.lab("USB_5V", (18, 32), "r"); s.w("J7.4", (18, 42), (18, 44)); gnd(18, 44)
    s.w("J7.2", (44, 40)); s.w("J7.3", (38, 41)); s.v("R7", 44, 40, 47, text="r"); s.v("R6", 38, 41, 48, text="l"); s.lab("USB_D-", (22, 40), "r"); s.lab("USB_D+", (30, 41), "d"); s.w((44, 47), "U4.USB_D-"); s.w((38, 48), "U4.USB_D+"); s.lab("MCU_D-", (45, 47), "r"); s.lab("MCU_D+", (40, 48), "d")
    s.para("Four bare holes for a USB cable with loose pins. Used once per board. Later updates come over Wi-Fi.", 6, 50, 27)
    s.title("Wi-Fi module", 50, 25);
    s.w("U4.3V3", (62, 33), (56, 33)); s.w((62, 33), (66, 33)); s.pwr("3V3", (62, 33)); s.v("C6", 56, 33, 39, text="l"); s.v("C7", 66, 33, 39, text="r"); gnd(56, 39); gnd(66, 39)
    s.title("Start-up delay", 74, 25); s.w("U4.EN", (73, 44), (73, 37), (84, 37)); s.v("R5", 76, 31, 37); s.pwr("3V3", (76, 31)); s.v("C13", 84, 37, 43); gnd(84, 43); s.lab("EN", (78, 37), "r")
    s.title("Button", 97, 25); s.w("U4.IO0", (106, 46)); s.v("R8", 98, 39, 46); s.pwr("3V3", (98, 39)); s.v("SW1", 106, 46, 52, text="r"); gnd(106, 52); s.lab("BUTTON", (88, 46), "r")
    s.para("Short press: light on or off. Hold 6 s: open the setup Wi-Fi. Hold longer than 10 s: erase all settings. Hold while power comes on: load firmware over USB.", 116, 43, 40)
    s.w("U4.IO12", (88, 58)); s.v("R4", 78, 51, 58); s.pwr("3V3", (78, 51)); s.lab("LED_EN", (88, 58), "r")
    s.title("LED data, 3.3 V to 5 V", 112, 52); s.w("U4.IO16", (118, 62)); s.lab("LED_DATA_3V3", (80, 62), "r"); s.v("R9", 100, 62, 68); gnd(100, 68)
    s.add("U5", 124, 62, text=(125, 66.5, "l")); s.w("U5.VCC", (122, 55), (110, 55)); s.pwr("5V_LED", (110, 55)); s.v("C9", 110, 55, 60, text="l"); gnd(110, 60)
    s.gnd("GND", "U5.GND"); s.w("U5.1", (128, 58)); gnd(128, 58); s.w("U5.4", (131, 62)); s.w((131, 62), (138, 62)); s.h("R10", 62, 138, 146, text="t"); s.w((146, 62), (153, 62)); s.add("TP5", 150, 62, text="t"); s.lab("LED_DATA", (153, 62), "r"); s.lab("LED_DATA_5V", (129.5, 62), "r")
    s.para("The module gives 3.3 V signals and the LEDs run on 5 V. U5 lifts the level so the first LED always reads it.", 116, 74, 40)
    s.title("Shared data wire to the other parks", 79, 78); s.w("U4.IO17", (76, 63), (76, 84), (92, 84)); s.lab("MCU_DATA", (77, 84), "r"); s.v("D4", 86, 84, 90, text="r"); gnd(86, 90); s.h("R12", 84, 92, 100, flip=True, text="t"); s.lab("DATA", (100, 84), "r")
    s.para("A wired link between the parks, ready for later. The parks already talk to each other over Wi-Fi, so WLED leaves this wire idle. D4 and R12 protect the chip from static.", 112, 84, 44)

"""The Wi-Fi module on the left, its button and setup holes top right, LED data middle right."""
from board import *
TITLE_TEXT = "Wi-Fi control"
def draw(s):
    s.head(purpose="The Wi-Fi module runs WLED and sends one data line to all 15 LEDs. Its built-in address makes this park different from every other, and its name is set in the app.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    s.title("Wi-Fi module", 50, 27); s.add("U4", 62, 52, text=(64, 61, "l")); s.gnd("GND", "U4.GND")
    s.w("U4.VCC", (62, 34)); s.w((62, 34), (54, 34)); s.w((62, 34), (70, 34)); s.pwr("3V3", (62, 34)); s.v("C6", 54, 34, 40, text="l"); s.v("C7", 70, 34, 40, text="r"); gnd(54, 40); gnd(70, 40)
    s.title("Start-up delay", 24, 34); s.w("U4.EN", (32, 48)); s.v("R5", 40, 41, 48, text="l"); s.pwr("3V3", (40, 41)); s.v("C13", 32, 48, 54, text="l"); gnd(32, 54); s.lab("EN", (43, 48), "r"); s.w("U4.~{RST}", (52, 46), (52, 48))
    s.pwr("3V3", (78, 38)); s.v("R16", 78, 38, 45, text="l"); s.w((78, 45), (78, 48), "U4.GPIO2"); s.lab("BOOT_HIGH", (69, 48), "r")
    s.title("Button", 88, 23); s.w("U4.GPIO0", (82, 46), (82, 36), (100, 36)); s.v("R8", 90, 29, 36); s.pwr("3V3", (90, 29)); s.v("SW1", 100, 36, 42, text="r"); gnd(100, 42); s.lab("BUTTON", (91, 36), "r")
    s.para("Short press: light on or off. Hold 6 s: open the setup Wi-Fi. Hold longer than 10 s: erase all settings. Hold while power comes on: load firmware through the setup holes.", 112, 27, 44)
    s.title("First firmware only", 112, 38); s.add("J7", 130, 47, text=(133, 44, "l")); s.w("U4.GPIO1/TXD", (102, 47)); s.lab("MCU_TX", (86, 47), "r"); s.h("R7", 47, 102, 110, flip=True, text="t"); s.w((110, 47), "J7.2"); s.lab("SET_TX", (112, 47), "r")
    s.w("U4.GPIO3/RXD", (90, 49)); s.w((90, 49), (90, 53)); s.w((90, 53), (102, 53)); s.h("R6", 53, 102, 110, flip=True, text="b"); s.w((110, 53), (123, 53), (123, 48), "J7.3"); s.lab("SET_RX", (112, 53), "r")
    s.w("J7.1", (125, 46), (125, 42)); s.lab("USB_5V", (125, 42), "r"); s.w("J7.4", (126, 49), (126, 53)); gnd(126, 53)
    s.para("Four bare holes for a USB serial adapter with 3.3 V signals. Used once per board. Later updates come over Wi-Fi.", 135, 48, 25)
    s.w("U4.GPIO15", (76, 55)); s.v("R11", 76, 55, 61, text="r"); gnd(76, 61); s.lab("BOOT_LOW", (69, 55), "r")
    s.title("LED data, 3.3 V to 5 V", 117, 61); s.w((90, 53), (90, 70), (118, 70)); s.lab("LED_DATA_3V3", (91, 70), "r"); s.v("R9", 104, 70, 76); gnd(104, 76)
    s.add("U5", 124, 70, text=(125, 74.5, "l")); s.w("U5.VCC", (122, 64), (112, 64)); s.pwr("5V_LED", (112, 64)); s.v("C9", 112, 64, 69, text="l"); gnd(112, 69)
    s.gnd("GND", "U5.GND"); s.w("U5.1", (128, 66)); gnd(128, 66); s.w("U5.4", (131, 70)); s.w((131, 70), (138, 70)); s.h("R10", 70, 138, 146, text="t"); s.w((146, 70), (153, 70)); s.add("TP5", 150, 70, text="t"); s.lab("LED_DATA", (153, 70), "r"); s.lab("LED_DATA_5V", (129.5, 70), "r")
    s.para("The module gives 3.3 V signals and the LEDs run on 5 V. U5 lifts the level so the first LED always reads it.", 116, 80, 40)
    s.w("U4.GPIO13", (84, 53), (84, 78)); s.lab("MCU_LED_EN", (84, 78), "d")

"""Microcontroller with its reference, measurements, lights and headers."""
from lib import *
TITLE_TEXT, BLOCK = "Controller", "Controller and USB"
def draw(s):
    s.side = ISO; s.head("ISOLATED OUTPUT SIDE, ground is GND", BLOCK + "|")
    s.title("STM32G071 microcontroller", 6, 13); s.note(BLOCK + "|STM32G071 microcontroller", 6, 15.5, 64)
    s.title("Heatsink sensor, lights, headers", 104, 13); s.note(BLOCK + "|Heatsink sensor, lights, headers", 104, 15.5, 56)
    O = 65; s.add("U701", 82, O, text=(84, 86, "l")); P = lambda n: f"U701.{n}"
    # supply, reference, reset
    s.w(P(4), P(6)); s.w((82, 46), (82, 37)); s.pwr("3V3", (82, 37)); s.w((82, 37), (66, 37)); s.v("C701", 66, 37, 43); s.v("C702", 74, 37, 43); s.gnd("GND", P(7))
    for x in (66, 74): s.gnd("GND", (x, 43))
    s.add("U702", 34, 49, text=(36, 46, "l")); s.w("U702.OUT", P(5)); s.gnd("GND", "U702.GND"); s.w("U702.IN", (33, 40)); s.pwr("3V3", (33, 40)); s.w((33, 40), (24, 40)); s.v("C705", 24, 40, 47); s.gnd("GND", (24, 47)); s.v("C703", 46, 49, 55); s.gnd("GND", (46, 55)); s.lab("REF25_ADC", (52, 49), "r")
    s.w(P(10), (57, 53)); s.v("C704", 57, 53, 59); s.gnd("GND", (57, 59)); s.lab("NRST", (61, 53), "r")
    # measurements
    s.w(P(11), (97, 49), (97, 27), (118, 27)); s.v("C706", 104, 27, 33); s.gnd("GND", (104, 33)); s.h("R701", 27, 118, 128, flip=True); s.lab("VSENSE", (128, 27), "r"); s.lab("ADC_V", (98, 27), "r")
    s.w(P(12), (99, 50), (99, 39), (118, 39)); s.v("C707", 107, 39, 45); s.gnd("GND", (107, 45)); s.h("R702", 39, 118, 128, flip=True); s.lab("ISENSE_OUT", (128, 39), "r"); s.lab("ADC_I", (100, 39), "r")
    s.txt("output voltage", 137, 26.4, 1.8); s.txt("output current", 137.5, 38.4, 1.8)
    s.w(P(13), (150, 51)); s.v("C708", 122, 51, 57); s.gnd("GND", (122, 57)); s.v("R703", 136, 44, 51); s.pwr("3V3", (136, 44)); s.add("J701", 152, 52, text=(160, 48, "r")); s.w("J701.2", (147, 52), (147, 53), "J701.3"); s.gnd("GND", (147, 53)); s.lab("HEATSINK_T", (110, 51), "r")
    # links to the other pages
    for n, net in ((15, "DAC_V"), (16, "DAC_I"), (17, "FAN_G"), (18, "FAN_TACH"), (29, "UART_TX"), (32, "UART_RX"), (19, "MCU_RUN"), (20, "BUS_OK_S"), (21, "OVP_N")):
        y = s.at(P(n))[1]; s.w(P(n), (96, y)); s.lab(net, (96, y), "r")
    # programming
    s.w(P(35), (110, 62), (110, 65), (150, 65)); s.w(P(36), (108, 63), (108, 66), (150, 66)); s.lab("SWDIO", (128, 65), "r")
    s.add("J702", 152, 66, text=(160, 61, "r")); s.w("J702.1", (143, 64), (143, 63)); s.pwr("3V3", (143, 63)); s.lab("NRST", "J702.4", "l"); s.w("J702.5", (148, 68)); s.gnd("GND", (148, 68))
    # lights
    s.w(P(42), (106, 69), (106, 72), (112, 72)); s.h("R704", 72, 112, 120); s.h("D701", 72, 120, 130, flip=True); s.gnd("GND", (130, 72)); s.w(P(43), (104, 70), (104, 77), (112, 77)); s.h("R705", 77, 112, 120); s.h("D702", 77, 120, 130, flip=True); s.gnd("GND", (130, 77))
    s.txt("RUN", 132.5, 71.4, 1.8); s.txt("FAULT", 132.5, 76.4, 1.8)
    # panel
    s.add("J703", 152, 91, text=(160, 81, "r"))
    for n, x, y in ((45, 102, 92), (46, 100, 91), (22, 98, 93), (23, 97, 94), (24, 96, 95)): s.w(P(n), (x, s.at(P(n))[1]), (x, y), (150, y))
    for r, x, y in (("R706", 108, 91), ("R707", 114, 92), ("R708", 120, 93), ("R709", 126, 94), ("R710", 132, 95)): s.v(r, x, 83, 89, text="r"); s.w((x, 89), (x, y))
    s.pwr("3V3", (108, 83)); s.w((108, 83), (132, 83))
    for net, y in (("SDA", 91), ("SCL", 92), ("ENC_A", 93), ("ENC_B", 94), ("BUTTON", 95)): s.lab(net, (139, y), "r")
    s.w("J703.1", (142, 88), (142, 84)); s.pwr("5VS", (142, 84)); s.w("J703.2", (146, 89), (146, 86)) ; s.pwr("3V3", (146, 86)); s.w("J703.3", (140, 90), (140, 86), (138.5, 86)); s.gnd("GND", (138.5, 86))

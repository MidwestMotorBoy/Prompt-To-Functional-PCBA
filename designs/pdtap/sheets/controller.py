"""Controller page: supply, microcontroller in the middle, measurements top right, headers bottom right."""
from board import *
TITLE_TEXT = "Controller, measurements and headers"
def draw(s):
    s.head(purpose="The STM32G030 reads the output current, both voltages and the board temperature, turns the output on, and talks over I2C or UART. The two status lights at the top work without any firmware.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    s.title("3.3 V supply and status lights", 6, 16)
    s.add("U401", 20, 25, text="t"); s.w((10, 24), "U401.VIN"); s.pwr("5V", (10, 24)); s.w("U401.EN", (15, 25), (15, 24)); s.v("C401", 10, 24, 31); gnd(10, 31); s.gnd("GND", "U401.GND")
    s.w("U401.VOUT", (43, 24)); s.v("C402", 28, 24, 31); gnd(28, 31); s.pwr("3V3", (28, 24)); s.add("TP6", 32, 24, text="t")
    s.chain(["R405", "D403"], 35, 24, 38, flip=("D403",)); gnd(35, 38); s.chain(["R406", "D404"], 43, 24, 38, flip=("D404",)); s.w((43, 38), (45, 38)); s.lab("PD_OK_N", (45, 38), "r")
    s.txt("3.3 V present", 35, 41, 1.8, just="c"); s.txt("9 V agreed", 45, 41, 1.8, just="l")
    # controller
    U = lambda p: "U402." + str(p)
    s.title("Microcontroller", 66, 16); s.add("U402", 82, 50, text=(83, 60, "l")); s.w(U("VDD"), (82, 30), (96, 30)); s.pwr("3V3", (82, 30)); s.v("C403", 89, 30, 36); s.v("C404", 96, 30, 36); gnd(89, 36); gnd(96, 36); s.gnd("GND", U("VSS"))
    s.v("C405", 55, 44, 50, text="r"); gnd(55, 50)
    s.w(U(20), (62, 48)); s.lab("LED_R", (66, 48), "r"); s.chain(["R404", "D402"], 62, 48, 62, flip=("D402",)); gnd(62, 62)
    s.w(U(1), (70, 49)); s.v("SW401", 70, 49, 57, text="l") ; gnd(70, 57)
    # measurements: each divider's node is led down to its pin, so no line crosses another
    s.title("Measurements", 104, 16)
    for top, sig, y, x, rt, rb, c, what in (("5V_OUT", "VOUT_SNS", 45, 104, "R308", "R309", "C305", "output voltage / 2"), ("VBUS", "VIN_SNS", 48, 122, "R310", "R311", "C306", "input voltage / 7.7"), ("3V3", "NTC", 49, 140, "R312", "TH301", "C307", "board temperature")):
        s.w((92, y), (x, y), (x, 30), (x + 11, 30)); s.v(rt, x + 3, 23, 30); s.pwr(top, (x + 3, 23)); s.v(rb, x + 3, 30, 37); gnd(x + 3, 37); s.v(c, x + 11, 30, 37); gnd(x + 11, 37)
        s.lab(sig, (x - 5, y), "r"); s.txt(what, x + 1, 40, 1.8)
    for net, y in (("ISENSE", 44), ("UART_TX", 46), ("UART_RX", 47), ("OUT_EN", 50), ("PD_OK_N", 51)): s.w((92, y), (94, y)); s.lab(net, (94, y), "r")
    s.w(U(15), (108, 52)); s.lab("LED_G", (101, 52), "r"); s.chain(["R403", "D401"], 108, 52, 66, flip=("D401",)); gnd(108, 66)
    # headers
    s.title("I2C and UART header", 124, 64); s.add("J402", 128, 78, text="r"); s.w(U("PA9/PA11"), (102, 53), (102, 79), "J402.4"); s.w(U("PA10/PA12"), (100, 54), (100, 78), "J402.3")
    s.v("R402", 112, 71, 78); s.v("R401", 117, 71, 79); s.w((112, 71), (122, 71), (122, 77), "J402.2"); s.pwr("3V3", (112, 71)); s.lab("SDA", (103, 78), "r"); s.lab("SCL", (103, 79), "r")
    s.w("J402.1", (124, 76), (124, 71), (134, 71)); gnd(134, 71)
    for n, p in (("UART_TX", 5), ("UART_RX", 6)): s.w(f"J402.{p}", (122, 75 + p)); s.lab(n, (122, 75 + p), "l")
    s.title("Programming header (SWD)", 124, 86); s.add("J401", 128, 92, text="r"); s.w(U("PA14/PA15"), (96, 56), (96, 91), "J401.2"); s.w(U("PA13"), (98, 55), (98, 93), "J401.4")
    s.lab("SWCLK", (104, 91), "r"); s.lab("SWDIO", (104, 93), "r"); s.w("J401.1", (118, 90)); s.pwr("3V3", (118, 90)); s.w("J401.3", (120, 92), (120, 96)); gnd(120, 96)
    s.w(U("NRST"), (48, 44), (48, 94), "J401.5"); s.lab("NRST", (50, 44), "r"); s.lab("NRST", (104, 94), "r")
    s.para("Button SW401 and the two lights D401 (green) and D402 (red) are free for the firmware to use.", 6, 50, 34)
    s.para("SCL and SDA have 4.7k pull-ups to 3.3 V on this board.", 6, 58, 34)

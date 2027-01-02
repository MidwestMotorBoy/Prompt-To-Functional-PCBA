import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbedge"))
from board import *
from sidecell import live
TITLE_TEXT = "USB-C power board"
def draw(s):
    s.paper = (297, 210, "A4")
    s.head(purpose="One of these feeds the whole set. It asks a USB-C charger for 20 V and passes it straight on. There is no fuse: the charger is the only limit, so use one of 45 W or less. The yellow light shows that the charger is connected. If the parks stay dark, the charger cannot give 20 V.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    s.title("USB-C input", 6, 22); s.add("J1", 14, 37, text="tl"); s.gnd("GND", "J1.GND"); s.gnd("GND", "J1.SHIELD")
    s.w("J1.VBUS", (26, s.at("J1.VBUS")[1]), (26, 28), (68, 28), bold=True); s.pwr("20V", (28, 28))
    s.title("Surge clamp", 32, 22); s.v("D1", 36, 28, 34, text="r"); gnd(36, 34); s.v("C1", 46, 28, 34); gnd(46, 34); s.v("C2", 52, 28, 34, text="r"); gnd(52, 34)
    s.title("Charger connected", 64, 22); s.chain(["R1", "D2"], 68, 28, 42, flip=("D2",)); gnd(68, 42); s.lab("LED_USB", (68, 35), "r")
    s.title("Asks the charger for 20 V", 36, 43); s.add("U1", 48, 54, text=(48, 48, "c"))
    s.w("J1.CC1", (30, s.at("J1.CC1")[1]), (30, 54), "U1.CC1"); s.w("J1.CC2", (28, s.at("J1.CC2")[1]), (28, 55), "U1.CC2"); s.lab("CC1", (33, 54), "r"); s.lab("CC2", (33, 55), "d")
    s.w("U1.VHV", (38, 51), (38, 49)); s.pwr("20V", (38, 49)); s.w("U1.VBUS", (38, 52), (38, 51)); s.w("U1.DP", (43.5, 57), "U1.DM"); s.lab("PD_DPDM", (43.5, 57), "l")
    s.w("U1.CFG1", (58, 53)); s.v("R2", 58, 53, 60, text="r"); gnd(58, 60); s.lab("PD_CFG", (53, 53), "r"); s.w("U1.GND", (53, 57), (53, 58)); gnd(53, 58)
    s.pwr("20V", (68, 51)); s.v("C3", 68, 51, 58, text="r"); gnd(68, 58)
    live(s, 84, 28, 1, "Contacts to the first park")
    s.para("These contacts are live as long as the charger is plugged in. R415 tells the park that a neighbor is here, so its own switch turns fully on. R419 lets the park feel a neighbor that never says a number: the map shows that as the power board.", 82, 54.5, 28)
    s.title("Test points", 6, 52)
    for i, n in enumerate(("20V", "GND")):
        x = 9 + 8 * i; s.add(f"TP{i + 2}", x, 57.5, text="t"); s.w((x, 57.5), (x, 58.5)); s.gnd(n, (x, 58.5)) if n == "GND" else s.lab(n, (x, 58.5), "d")

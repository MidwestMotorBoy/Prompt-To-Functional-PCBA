import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbedge"))
from board import *
from sidecell import cell
TITLE_TEXT = "USB-C power board"
def draw(s):
    s.head(purpose="One of these feeds the whole set. It asks a USB-C charger for 20 V and passes it on through a fuse. Its spring pins and blocks stay dead until a park touches them. The yellow light shows that the charger is connected. If the parks stay dark, the switch is off or the charger cannot give 20 V.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    s.title("USB-C input", 6, 22); s.add("J1", 14, 37, text="tl"); s.gnd("GND", "J1.GND"); s.gnd("GND", "J1.SHIELD")
    s.w("J1.VBUS", (26, s.at("J1.VBUS")[1]), (26, 28), (88, 28), bold=True); s.pwr("VBUS", (28, 28))
    s.title("Surge clamp", 32, 22); s.v("D1", 36, 28, 34, text="r"); gnd(36, 34); s.v("C1", 46, 28, 34); gnd(46, 34); s.v("C2", 52, 28, 34, text="r"); gnd(52, 34)
    s.title("Charger connected", 64, 22); s.chain(["R1", "D2"], 68, 28, 42, flip=("D2",)); gnd(68, 42); s.lab("LED_USB", (68, 35), "r")
    s.title("Asks the charger for 20 V", 36, 43); s.add("U1", 48, 54, text=(48, 48, "c"))
    s.w("J1.CC1", (30, s.at("J1.CC1")[1]), (30, 54), "U1.CC1"); s.w("J1.CC2", (28, s.at("J1.CC2")[1]), (28, 55), "U1.CC2"); s.lab("CC1", (33, 54), "r"); s.lab("CC2", (33, 55), "d")
    s.w("U1.VHV", (38, 51), (38, 49)); s.pwr("VBUS", (38, 49)); s.w("U1.VBUS", (38, 52), (38, 51)); s.w("U1.DP", (43.5, 57), "U1.DM"); s.lab("PD_DPDM", (43.5, 57), "l")
    s.w("U1.CFG1", (58, 53)); s.v("R2", 58, 53, 60, text="r"); gnd(58, 60); s.lab("PD_CFG", (53, 53), "r"); s.w("U1.GND", (53, 57), (53, 58)); gnd(53, 58)
    s.pwr("VBUS", (68, 51)); s.v("C3", 68, 51, 58, text="r"); gnd(68, 58)
    s.title("Fuse", 86, 22); s.h("F1", 28, 88, 98, bold=True, text="t"); s.w((98, 28), (132, 28), bold=True)
    s.title("Output, on to the side switch", 106, 22); s.pwr("20V", (112, 28)); s.v("C6", 118, 28, 35, text="r"); gnd(118, 35)
    s.para("F1 holds 1.1 A, enough for 10 parks. For 11 to 14 parks fit a 1.5 A fuse, for 15 to 19 a 2 A fuse. A hard short is cut off by the charger itself.", 86, 40, 50)
    s.title("On / off slide switch", 86, 56); s.add("SW1", 96, 62, text=(98, 67, "l")); s.w((90, 62), "SW1.B"); s.lab("OFF1", (90, 62), "l"); s.w("SW1.A", (103, 61), (103, 60)); s.pwr("20V", (103, 60)); s.w("SW1.FRAME", (96, 68)); gnd(96, 68)
    s.para("The slide switch ties OFF1 to 20 V, which shuts Q1. It never carries the supply current.", 86, 71, 34)
    cell(s, 8, 74, 1, "Dead until a park is there")
    s.para("On: the park's 27k resistor pulls DETECT down, and C411 makes the big transistor Q1 open slowly. Off: when that pin leaves, Q41 shuts Q1 within milliseconds. Locked: if a ground pin slips onto DETECT, the pull is too strong and Q51 keeps the side off.", 90, 84, 66)
    s.title("Test points", 122, 55)
    for i, n in enumerate(("20V", "GND")):
        x = 125 + 8 * i; s.add(f"TP{i + 2}", x, 62, text="t"); s.w((x, 62), (x, 63)); s.gnd(n, (x, 63)) if n == "GND" else s.lab(n, (x, 63), "d")

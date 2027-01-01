import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../rgbedge"))
from board import *
from sidecell import cell
TITLE_TEXT = "USB-C power board"
def draw(s):
    s.head(purpose="One of these feeds the whole set. It asks a USB-C charger for 20 V, checks that it got it, then switches the parks on slowly. Its spring pins and blocks stay dead until a park touches them. If only the yellow light is on, the switch is off or the charger cannot give 20 V.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    s.title("USB-C input", 6, 22); s.add("J1", 14, 40, text="tl"); s.gnd("GND", "J1.GND"); s.gnd("GND", "J1.SHIELD")
    s.w("J1.VBUS", (24, 34), (24, 28), (87, 28), bold=True); s.pwr("VBUS", (28, 28))
    s.title("Surge clamp", 30, 22); s.v("D1", 34, 28, 34, text="r"); gnd(34, 34); s.v("C1", 42, 28, 34); gnd(42, 34); s.v("C2", 48, 28, 34, text="r"); gnd(48, 34)
    s.title("Charger connected", 55, 22); s.chain(["R1", "D2"], 58, 28, 42, flip=("D2",)); gnd(58, 42); s.lab("LED_USB", (58, 35), "r")
    s.title("Asks the charger for 20 V", 28, 45); s.add("U1", 40, 56, text=(40, 50, "c")); s.w("J1.CC1", (26, 36), (26, 56), "U1.CC1"); s.w("J1.CC2", (24, 37), (24, 57), "U1.CC2"); s.lab("CC1", (27, 56), "r"); s.lab("CC2", (27, 57), "d")
    s.w("U1.VHV", (30, 53), (30, 51)); s.pwr("VBUS", (30, 51)); s.w("U1.VBUS", (30, 54), (30, 53)); s.w("U1.DP", (35.5, 59), "U1.DM"); s.lab("PD_DPDM", (35.5, 59), "l")
    s.w("U1.CFG1", (50, 55)); s.v("R2", 50, 55, 62, text="r"); gnd(50, 62); s.lab("PD_CFG", (45, 55), "r"); s.w("U1.GND", (45, 59), (45, 60)); gnd(45, 60)
    s.pwr("VBUS", (58, 53)); s.v("C3", 58, 53, 60, text="r"); gnd(58, 60)
    s.para("R3 and R4: on above 17.2 V. R5 and R6: off above 22.6 V.", 62, 69, 23)
    s.add("U2", 96, 34, text=(96, 42.5, "c")); s.w((87, 28), "U2.1", bold=True); s.w("U2.2", (88, 29), (88, 28)); s.w("U2.3", (88, 30), (88, 29)); s.w("U2.P_IN", (88, 31), (88, 30))
    s.title("Main switch, 0.9 or 1.5 A limit", 84, 22)
    s.chain(["R3", "R4"], 74, 50, 64); s.pwr("VBUS", (74, 50)); gnd(74, 64); s.w((74, 57), (79, 57), (79, 33), "U2.UVLO"); s.lab("UVLO", (79, 54), "r")
    s.chain(["R5", "R6"], 68, 28, 42); gnd(68, 42); s.w((68, 35), "U2.OVP"); s.lab("OVP", (72, 35), "r")
    s.w("U2.9", (90.5, 40), "U2.21"); s.gnd("GND", "U2.21")
    s.w("U2.ILIM", (106, 36)); s.v("R7", 106, 36, 43, text="r"); gnd(106, 43); s.w((106, 36), (113, 36)); s.chain(["JP1", "R9"], 113, 36, 50); gnd(113, 50); s.lab("ILIM_HIGH", (113, 43), "r"); s.w("U2.dVdT", (103, 37), (103, 47)); s.v("C4", 103, 47, 53, text="r"); gnd(103, 53); s.lab("ILIM", (102, 36), "r"); s.lab("RAMP", (103, 46), "r")
    s.para("R7 alone: 0.9 A, up to 10 parks. Solder JP1 closed: 1.5 A, 11 to 19 parks.", 107, 54, 24)
    s.title("On / off slide switch", 86, 57); s.w("U2.~{SHDN}", (84, 37), (84, 62)); s.add("SW1", 90, 62, text=(92, 67, "l")); s.w((84, 62), "SW1.B"); s.lab("ON_OFF", (84, 49), "r"); s.w("SW1.A", (94, 61), (97, 61), (97, 64)); gnd(97, 64); s.w("SW1.FRAME", (90, 68)); gnd(90, 68)
    s.para("The slide switch only pulls a 2.7 V signal low, so it never carries the supply current. After an overload, slide it off and on again.", 86, 71.5, 30)
    s.title("Output, on to the side switch", 118, 22); s.w("U2.18", (132, 28), bold=True); s.w("U2.19", (103, 29), (103, 28)); s.w("U2.20", (103, 30), (103, 29)); s.pwr("20V", (118, 28))
    s.v("C5", 118, 28, 35, text="l"); gnd(118, 35); s.v("C6", 124, 28, 35, text="r"); gnd(124, 35); s.chain(["R8", "D3"], 132, 28, 42, flip=("D3",)); gnd(132, 42); s.lab("LED_ON", (132, 35), "r")
    cell(s, 8, 75, 1, "Dead until a park is there")
    s.para("On: the park's 27k resistor pulls DETECT down, and C411 makes the big transistor Q1 open slowly. Off: when that pin leaves, Q41 shuts Q1 within milliseconds. Locked: if a ground pin slips onto DETECT, the pull is too strong and Q51 keeps the side off.", 90, 84, 66)
    s.title("Test points", 120, 64)
    for i, n in enumerate(("20V", "GND")):
        x = 123 + 8 * i; s.add(f"TP{i + 2}", x, 71, text="t"); s.w((x, 71), (x, 72)); s.gnd(n, (x, 72)) if n == "GND" else s.lab(n, (x, 72), "d")

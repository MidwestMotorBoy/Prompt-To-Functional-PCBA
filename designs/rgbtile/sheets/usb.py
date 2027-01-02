"""USB-C input: socket left, what it feeds to the right, the chip that asks for 20 V below."""
from board import *
TITLE_TEXT = "USB-C input"
def draw(s):
    s.paper = (297, 210, "A4")
    s.head(purpose="Every park has this, and one park of the set gets the charger. The chip asks the charger for 20 V. There is no fuse: the charger is the only limit, so use one of 45 W or less.")
    gnd = lambda x, y: s.gnd("GND", (x, y))
    s.title("USB-C socket", 6, 22); s.add("J1", 14, 37, text="tl"); s.gnd("GND", "J1.GND"); s.gnd("GND", "J1.SHIELD")
    s.w("J1.VBUS", (26, s.at("J1.VBUS")[1]), (26, 28), (68, 28), bold=True); s.lab("VBUS", (27, 28), "r")
    s.title("Surge clamp", 32, 22); s.v("D2", 36, 28, 34, text="r"); gnd(36, 34); s.v("C16", 48, 28, 34, text="r"); gnd(48, 34)
    s.title("Charger here?", 96, 22); s.lab("VBUS", (100, 28), "u"); s.chain(["R18", "R19"], 100, 28, 42); gnd(100, 42); s.w((100, 35), (105, 35)); s.lab("CHARGER", (105, 35), "r")
    s.title("In, never out", 60, 22); s.add("Q6", 70, 29, rot=90, text=(71, 32.6, "l")); s.w("Q6.S", (93, 28), bold=True); s.pwr("20V", (93, 28))
    s.v("R23", 62, 28, 35, text="r"); s.v("D3", 62, 35, 42, flip=True, text="r"); s.v("R20", 62, 42, 49, text="r"); gnd(62, 49); s.lab("USB_SENSE", (62, 35), "l"); s.lab("USB_NODE", (74, 42), "d")
    s.add("Q7", 78, 42, rot=180, mirror=True, text=(80, 41.5, "l")); s.w((62, 42), "Q7.B"); s.w("Q7.E", (79, 28)); s.w("Q7.C", (79, 48)); s.w("Q6.G", (70, 48), (89, 48)); s.lab("USB_GATE", (80, 48), "d")
    s.v("R22", 89, 28, 48, text="r"); s.v("R21", 89, 48, 55, text="r"); gnd(89, 55)
    s.title("Asks the charger for 20 V", 36, 46); s.add("U6", 48, 57, text=(48, 51, "c"))
    s.w("J1.CC1", (30, s.at("J1.CC1")[1]), (30, 57), "U6.CC1"); s.w("J1.CC2", (28, s.at("J1.CC2")[1]), (28, 58), "U6.CC2"); s.lab("CC1", (33, 57), "r"); s.lab("CC2", (33, 58), "d")
    s.w("U6.VHV", (38, 54), (38, 52)); s.lab("VBUS", (38, 52), "u"); s.w("U6.VBUS", (38, 55), (38, 54)); s.w("U6.DP", (43.5, 60), "U6.DM"); s.lab("PD_DPDM", (43.5, 60), "l")
    s.w("U6.CFG1", (58, 56)); s.v("R17", 58, 56, 63, text="r"); gnd(58, 63); s.lab("PD_CFG", (53, 56), "r"); s.w("U6.GND", (53, 60), (53, 61)); gnd(53, 61)
    s.lab("VBUS", (70, 54), "u"); s.v("C17", 70, 54, 61, text="r"); gnd(70, 61)
    s.para("Q7 compares the two sides and closes Q6 only while VBUS is the higher one. So an unused socket stays dead, and two chargers cannot feed each other. Use one charger all the same.", 78, 60, 33)
    s.para("CHARGER is high only while 20 V is there. The map puts that park at the back.", 96, 48, 15)

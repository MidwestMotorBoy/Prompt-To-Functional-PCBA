"""Controller of the boost converter with the bus divider."""
from lib import *
TITLE_TEXT, BLOCK = "Power factor controller", "Power Factor Stage"
def draw(s):
    s.paper = (297, 210, "A4"); s.head("LIVE MAINS SIDE, ground is PGND")
    s.title("Bus voltage feedback", 6, 10.5); s.note(BLOCK + "|Bus voltage feedback", 6, 13, 32)
    s.title("UCC28180 controller", 44, 10.5); s.note(BLOCK + "|UCC28180 controller", 44, 13, 66)
    s.add("U201", 70, 48, text="t")
    # bus divider
    s.pwr("BUS", (12, 23)); s.chain(["R213", "R214", "R215", "R216"], 12, 23, 47); s.v("R217", 12, 47, 54); s.v("C214", 21, 47, 54); s.w((12, 54), (21, 54)); s.gnd("PGND", (12, 54))
    s.w((12, 47), "U201.VSENSE"); s.w((33, 47), (33, 42)); s.lab("PFC_FB", (33, 42), "r"); s.value("390 V", 13.5, 21); s.value("5 V", 25, 45)
    # supply
    s.pwr("15VP", (60, 27)); s.w((60, 27), (60, 45), "U201.VCC"); s.decouple(["C206", "C207"], 46, 30, None, "PGND"); s.w((53, 30), (60, 30)); s.add("TP203", 57, 30, text="t")
    # line current
    s.lab("LINE_NEG", (34, 59), "l"); s.h("R207", 59, 34, 44); s.w((44, 59), (55, 59), (55, 49), "U201.ISENSE"); s.v("C208", 47, 59, 65); s.gnd("PGND", (47, 65))
    s.w("U201.FREQ", (60, 51)); s.v("R208", 60, 51, 57); s.gnd("PGND", (60, 57)); s.gnd("PGND", "U201.GND")
    s.w("U201.GATE", (80, 45)); s.lab("PFC_DRV", (80, 45), "r")
    # compensation
    s.w("U201.ICOMP", (79, 50)); s.v("C209", 79, 50, 57); s.gnd("PGND", (79, 57))
    s.w("U201.VCOMP", (98, 48)); s.v("C213", 88, 48, 55); s.gnd("PGND", (88, 55)); s.chain(["R212", "C212"], 98, 48, 61); s.gnd("PGND", (98, 61))
    s.lab("PFC_VCOMP", (81, 48), "r")

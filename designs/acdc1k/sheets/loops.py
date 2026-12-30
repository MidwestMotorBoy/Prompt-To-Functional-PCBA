"""Voltage sense, set points, and the two loops of which the lower wins."""
from lib import *
TITLE_TEXT, BLOCK = "Voltage and current loops", "Output Control"
def draw(s):
    s.side = ISO; s.head("ISOLATED OUTPUT SIDE, ground is GND", BLOCK + "|")
    s.title("Voltage sense", 6, 13); s.note(BLOCK + "|Voltage sense", 6, 15.5, 34)
    s.title("Set points", 46, 13); s.note(BLOCK + "|Set points", 46, 15.5, 38)
    s.title("Voltage loop, current loop, lowest wins", 92, 13); s.note(BLOCK + "|Voltage loop, current loop, lowest wins", 92, 15.5, 66)
    s.pwr("VOUT", (11, 26)); s.chain(["R601", "R602", "R603"], 11, 26, 46); s.v("R604", 11, 46, 53); s.v("C601", 19, 46, 53); s.w((11, 53), (19, 53)); s.gnd("GND", (11, 53)); s.lab("VOUT_DIV", (20, 46), "r")
    s.value("0 to 400 V", 13, 24)
    s.add("U601", 33, 47, unit=1, text="t"); s.w((11, 46), "U601.3"); s.w("U601.2", (29, 48), (29, 52), (39, 52), (39, 47)); s.w("U601.1", (47, 47))
    s.w((42, 47), (42, 41)); s.lab("VSENSE", (42, 41), "r"); s.add("TP602", 45, 47, 180, text="b")
    # voltage loop
    s.h("R605", 47, 47, 57); s.add("U601", 80, 46, unit=2, text="t"); s.w((57, 47), "U601.6"); s.w((62, 47), (62, 57)); s.lab("CV_N", (63, 47), "r")
    s.h("R606", 53, 62, 72); s.h("C603", 53, 72, 82); s.w((82, 53), (92, 53)); s.h("C604", 58, 62, 82, c=72); s.w((62, 57), (62, 58)); s.w((82, 58), (92, 58))
    s.lab("DAC_V", (47, 31), "l"); s.h("R610", 31, 47, 57); s.w((57, 31), (74, 31), (74, 45), "U601.5"); s.v("R612", 60, 31, 37); s.v("C606", 66, 31, 37); s.lab("VSET", (69, 31), "r")
    for x in (60, 66): s.gnd("GND", (x, 37))
    # current loop
    s.add("U601", 80, 80, unit=3, text="t"); s.lab("ISENSE_OUT", (47, 81), "l"); s.h("R607", 81, 47, 57); s.w((57, 81), "U601.9"); s.w((62, 81), (62, 88)); s.lab("CC_N", (63, 81), "r")
    s.h("R608", 88, 62, 72); s.h("C605", 88, 72, 82); s.w((82, 88), (92, 88))
    s.lab("DAC_I", (47, 66), "l"); s.h("R611", 66, 47, 57); s.w((57, 66), (74, 66), (74, 79), "U601.10"); s.v("R613", 60, 66, 72); s.v("C607", 66, 66, 72); s.lab("ISET", (69, 66), "r")
    for x in (60, 66): s.gnd("GND", (x, 72))
    # lowest wins
    s.add("D601", 104, 64, 270, mirror=True, text=(102.5, 64, "r")); s.w("U601.7", (104, 46), "D601.1"); s.w("U601.8", (104, 80), "D601.2"); s.lab("CV_OUT", (85, 46), "r"); s.lab("CC_OUT", (85, 80), "r")
    s.w("D601.3", (124, 64)); s.w((110, 64), (110, 92), (92, 92), (92, 53)); s.lab("DEMAND", (124, 64), "r"); s.add("TP601", 121, 64, text="t"); s.v("R609", 115, 55, 64); s.w((115, 55), (115, 53)); s.lab("REF25_OVP", (115, 53), "r")
    s.txt("to the isolated amplifier", 124, 65.2, 1.8); s.txt("pulls DEMAND up, the loops pull it down", 117.5, 57.4, 1.7)
    s.txt("both loops integrate from DEMAND", 93.5, 93, 1.7)
    # rest of the chip
    s.add("U601", 146, 41, unit=5, text=(147, 41, "l")); s.pwr("5VS", (145, 33)); s.w((145, 33), "U601.4"); s.w((145, 33), (133, 33)); s.v("C602", 133, 33, 40); s.gnd("GND", (133, 40)); s.gnd("GND", "U601.11")
    s.add("U601", 146, 80, unit=4, text="t"); s.w("U601.12", (141, 79)); s.gnd("GND", (141, 79)); s.w("U601.13", (143, 85), (151, 85), (151, 80), "U601.14"); s.txt("spare amplifier, parked", 139, 86.5, 1.7)

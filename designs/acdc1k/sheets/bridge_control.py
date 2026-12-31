"""Phase-shift controller, demand amplifier and the isolated amplifier that brings the demand across the barrier."""
from lib import *
TITLE_TEXT, BLOCK = "Bridge controller and demand", "Primary Control"
def draw(s):
    s.tint(5, 22, 38, 62); s.head("LIVE MAINS SIDE, ground is PGND. Left of the barrier: output side.", BLOCK + "|")
    # isolated amplifier: output side on the left
    s.side = ISO; s.add("U402", 38, 50, text="b"); s.txt("OUTPUT SIDE", 7, 24, 2.4, ISO, bold=True)
    s.lab("DEMAND", (12, 49), "l"); s.h("R414", 49, 12, 22); s.w((22, 49), "U402.IN"); s.v("C407", 24, 49, 56, c=53.5, text="r"); s.gnd("GND", (24, 56))
    s.lab("OVP_TRIP", "U402.SHTDN", "l"); s.gnd("GND", "U402.GND1")
    s.pwr("5VS", (31, 35)); s.w((31, 35), (31, 48), "U402.VDD1"); s.decouple(["C408", "C409"], 14, 35, None, "GND", pitch=8); s.w((22, 35), (31, 35))
    s.side = LIVE; s.barrier(38, 24, 45, "SAFETY BARRIER"); s.barrier(38, 57, 62)
    s.pwr("5VP", (45, 33)); s.w((45, 33), (45, 48), "U402.VDD2"); s.w((45, 33), (52, 33)); s.decouple(["C410", "C411"], 52, 33, None, "PGND", pitch=8); s.gnd("PGND", "U402.GND2")
    # demand amplifier
    s.w("U402.OUTP", (50, 49), (50, 45), (53, 45)); s.h("R410", 45, 53, 63)
    s.add("U401", 106, 58, text=(107.5, 66.5, "l"))
    s.w((63, 45), (92, 45), (92, 54), "U401.EA+"); s.v("R411", 68, 45, 51); s.v("C405", 76, 45, 51)
    for x in (68, 76): s.gnd("PGND", (x, 51))
    s.w("U402.OUTN", (50, 50), (50, 55), (53, 55)); s.h("R412", 55, 53, 63); s.w((63, 55), "U401.EA-")
    s.lab("DEM_P", (45, 49), "r")
    s.w((70, 55), (70, 67)); s.h("R413", 61, 70, 90); s.h("C406", 67, 70, 90); s.w("U401.COMP", (90, 56), (90, 67)); s.lab("COMP", (84, 61), "r"); s.add("TP401", 90, 67, 180, text="l")
    # soft start
    s.w("U401.SS/EN", (92, 57), (92, 72), (77, 72)); s.v("C403", 85, 72, 78); s.gnd("PGND", (85, 78)); s.add("Q402", 76, 75, text="r"); s.w("Q402.D", (77, 72)); s.gnd("PGND", "Q402.S")
    s.lab("BRIDGE_OFF", (72, 75), "l"); s.w((72, 75), "Q402.G"); s.lab("SS", (88, 72), "r")
    # current sense and dead time
    s.lab("CT_SENSE", (62, 85), "l"); s.h("R407", 85, 62, 72); s.w((72, 85), (94, 85), (94, 58), "U401.CS"); s.v("C404", 76, 85, 91); s.gnd("PGND", (76, 91)); s.add("TP402", 90, 85, text="t")
    s.lab("CS", (73, 85), "r"); s.w((85, 85), (85, 93)); s.h("R408", 93, 85, 96); s.w("U401.ADEL", (96, 59), (96, 93)); s.v("R409", 96, 93, 99); s.gnd("PGND", (96, 99))
    s.w("U401.ADELEF", (98.5, 60), (98.5, 61), "U401.DCM"); s.w((98.5, 61), (98.5, 64)); s.gnd("PGND", (98.5, 64)); s.gnd("PGND", "U401.GND")
    # supply and reference
    s.pwr("15VP", (98, 36)); s.w((98, 36), (98, 52), "U401.VDD"); s.w((98, 36), (105, 36)); s.v("C401", 105, 36, 42); s.gnd("PGND", (105, 42))
    s.w("U401.VREF", (95, 53), (95, 32), (84, 32)); s.v("C402", 84, 32, 38); s.gnd("PGND", (84, 38)); s.lab("VREF_P", (85, 32), "r")
    # outputs
    for n, p in zip("ABCD", ("OUTA", "OUTB", "OUTC", "OUTD")): s.w("U401." + p, (126, s.at("U401." + p)[1])); s.lab("DRV_" + n, (126, s.at("U401." + p)[1]), "r")
    s.add("TP403", 119, 52, text="t"); s.txt("to the gate drivers", 133, 52.8, 1.8)
    # programming resistors
    for p, r, x in (("RSUM", "R406", 116), ("RT", "R401", 123), ("TMIN", "R405", 130), ("DELEF", "R404", 137), ("DELCD", "R403", 144), ("DELAB", "R402", 151)):
        s.w("U401." + p, (x, s.at("U401." + p)[1]), (x, 72)); s.v(r, x, 72, 78, flip=(r == "R401"))
        if r == "R401": s.w((x, 78), (x, 80)); s.lab("VREF_P", (x, 80), "l")
        else: s.gnd("PGND", (x, 78))
    for x, t in ((116, "slope"), (123, "150 kHz"), (130, "shortest\npulse"), (137, "delay E, F\n(unused)"), (144, "delay\nC to D"), (151, "delay\nA to B")): s.txt(t, x, 82, 1.6, just="c")
    # words
    s.title("Isolated signals across the barrier", 6, 66); s.note(BLOCK + "|Isolated signals across the barrier", 6, 68.5, 44, swap={"The left half of each sits on the output side, the right half on the live side.": "In U402 the left half sits on the output side; in U403 (page 8) it is the right half."})
    s.title("Demand amplifier", 52, 14); s.note(BLOCK + "|Demand amplifier", 52, 16.5, 40)
    s.title("UCC28951 phase-shift controller", 100, 14); s.note(BLOCK + "|UCC28951 phase-shift controller", 100, 16.5, 58)

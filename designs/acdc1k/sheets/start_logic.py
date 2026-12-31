"""Start order, bus supervision, run logic, 5 V and the digital isolator."""
from lib import *
TITLE_TEXT, BLOCK = "Start order and supervision", "Primary Control"
def draw(s):
    s.tint(118, 58, 160.5, 98); s.head("LIVE MAINS SIDE, ground is PGND. Right of the barrier: output side.")
    k = BLOCK + "|Start order and bus supervision"; sw = {"U404C": "U404D", "U404D": "U404C"}     # the symbol's letters: C has pins 10, 11, 13
    s.title("Start order", 6, 10); s.note(k, 6, 12.4, 88, [0, 2], swap=sw)
    # timer
    s.add("J401", 10, 30, mirror=True, text=(6, 35, "l")); s.w("J401.1", (14, 30), (14, 26)); s.pwr("15VP", (14, 26)); s.w("J401.2", (18, 31)); s.h("R415", 31, 18, 27)
    s.add("U404", 64, 32, unit=1, text="t"); s.add("U404", 64, 46, unit=2, text="t")
    s.w((27, 31), "U404.5"); s.v("D401", 29, 24, 31); s.pwr("15VP", (29, 24)); s.v("R416", 34, 31, 37); s.v("C416", 41, 31, 37); s.w((34, 37), (41, 37)); s.gnd("PGND", (34, 37)); s.lab("TIMER", (43, 31), "r")
    s.lab("REF25_P", "U404.4", "l"); s.w((50, 31), (50, 45), "U404.7"); s.w("U404.6", (47, 47)); s.pwr("5VP", (47, 47)); s.w("U404.1", (71, 46)); s.lab("PFC_FB", (71, 46), "r"); s.txt("holds the power factor stage off", 71, 47.2, 1.7)

    s.add("Q401", 80, 32, text="r"); s.w("U404.2", "Q401.G"); s.v("R417", 72, 25, 32); s.pwr("15VP", (72, 25)); s.w("Q401.D", (81, 27)); s.lab("RELAY_N", (81, 27), "r"); s.gnd("PGND", "Q401.S")
    s.txt("inrush relay", 88, 26.4, 1.7)
    # 5 V and reference
    s.title("5 V and 2.5 V reference", 101, 10)
    s.add("U407", 113, 20, text="t"); s.w((102, 20), "U407.IN"); s.pwr("15VP", (102, 20)); s.v("C422", 105, 20, 26); s.gnd("PGND", (105, 26)); s.gnd("PGND", "U407.GND")
    s.w("U407.OUT", (129, 20)); s.v("C423", 120, 20, 26); s.gnd("PGND", (120, 26)); s.pwr("5VP", (129, 20)); s.add("TP404", 126, 20, text="t")
    s.pwr("5VP", (140, 17)); s.v("R418", 140, 17, 24); s.v("U405", 140, 24, 31, text="l"); s.v("C418", 147, 24, 31); s.w((140, 24), (152, 24)); s.lab("REF25_P", (152, 24), "r"); s.w((140, 31), (147, 31)); s.gnd("PGND", (140, 31))
    s.add("U404", 114, 42, unit=5, text=(114.5, 42, "l")); s.pwr("15VP", (113, 36)); s.w((113, 36), "U404.3"); s.w((113, 36), (105, 36)); s.v("C417", 105, 36, 45); s.w((105, 45), "U404.12"); s.gnd("PGND", (113, 45))
    s.pwr("5VP", (129, 38)); s.v("C421", 129, 38, 45); s.gnd("PGND", (129, 45)); s.txt("beside U406", 130, 43.4, 1.5)
    s.add("TP405", 140, 42, text="t"); s.gnd("PGND", (140, 42)); s.h("C415", 38, 146, 156); s.gnd("PGND", (146, 38)); s.gnd("PE", (156, 38))
    # bus monitor
    s.title("Bus supervision", 6, 52)
    s.pwr("BUS", (12, 58)); s.chain(["R419", "R420", "R421", "R422"], 12, 58, 84); s.v("R423", 12, 84, 90); s.gnd("PGND", (12, 90)); s.w((12, 84), (15, 84)); s.h("R424", 84, 15, 24)
    s.add("U404", 43, 85, unit=4, text="b"); s.w((24, 84), "U404.9"); s.v("C419", 27, 84, 90); s.gnd("PGND", (27, 90)); s.lab("REF25_P", "U404.8", "l")
    s.w((36, 84), (36, 77), (38, 77)); s.h("R425", 77, 38, 52); s.w((52, 77), (52, 85)); s.w("U404.14", (72, 85)); s.v("R426", 57, 78, 85); s.pwr("5VP", (57, 78)); s.lab("BUS_OK_P", (59, 85), "r")
    # run logic
    s.title("Run logic", 68, 52); s.note(BLOCK + "|Run logic and 5 V", 68, 54.6, 44)
    s.add("U406", 88, 71, text=(90, 67, "l")); s.pwr("5VP", "U406.VCC"); s.gnd("PGND", "U406.GND")
    s.w((72, 85), (72, 72), "U406.2"); s.w((66, 70), "U406.1"); s.v("R432", 66, 70, 76); s.gnd("PGND", (66, 76)); s.w("U406.4", (97, 71)); s.lab("BRIDGE_OFF", (97, 71), "r")
    s.add("U403", 118, 85, text="b"); s.w((72, 85), "U403.INB"); s.w("U403.OUTA", (110, 84), (110, 79), (79, 79), (79, 70)); s.lab("RUN_P", (96, 79), "r")
    s.pwr("5VP", (112, 68)); s.w((112, 68), (112, 83), "U403.VCC1"); s.w((112, 68), (105, 68)); s.v("C412", 105, 68, 74, text="r"); s.gnd("PGND", (105, 74)); s.gnd("PGND", "U403.GND1")
    s.side = ISO
    s.pwr("3V3", (124, 71)); s.w((124, 71), (124, 83), "U403.VCC2"); s.w((124, 71), (131, 71)); s.v("C413", 131, 71, 77); s.gnd("GND", (131, 77)); s.w("U403.INA", (138, 84)); s.w("U403.OUTB", (138, 85)); s.lab("RUN_S", (138, 84), "r"); s.lab("BUS_OK_S", (138, 85), "r"); s.gnd("GND", "U403.GND2")
    s.txt("OUTPUT SIDE", 138, 60, 2.4, ISO, bold=True); s.txt("from and to the controller", 138, 81.6, 1.7, ISO)
    s.side = LIVE; s.barrier(118, 60, 79, "SAFETY BARRIER")
    s.h("C414", 95, 116.5, 119.5, text="tb"); s.w((108, 95), "C414.1"); s.gnd("PGND", (108, 95)); s.side = ISO; s.w("C414.2", (128, 95)); s.gnd("GND", (128, 95)); s.side = LIVE
    # over-voltage guard
    s.pwr("BUS", (9, 104)); s.w((9, 104), (11, 104))
    for i, r in enumerate(("R427", "R428", "R429", "R430")): s.h(r, 104, 11 + 8 * i, 19 + 8 * i)
    s.v("R431", 45, 104, 110); s.v("C420", 53, 104, 110); s.w((45, 110), (53, 110)); s.gnd("PGND", (45, 110)); s.add("U404", 71, 103, unit=3, text="b"); s.w((43, 104), "U404.10"); s.lab("REF25_P", "U404.11", "l")
    s.w("U404.13", (80, 103)); s.lab("PFC_FB", (80, 103), "r"); s.txt("stops the power factor stage", 80, 104.2, 1.7); s.note(k, 6, 97.6, 100, [1], swap=sw)

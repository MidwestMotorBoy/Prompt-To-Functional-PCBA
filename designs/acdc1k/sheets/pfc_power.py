"""Active bridge rectifier and boost converter: the main current from mains to the 390 V bus."""
from lib import *
TITLE_TEXT, BLOCK = "Active bridge and boost converter", "Power Factor Stage"
def draw(s):
    s.head("LIVE MAINS SIDE, ground is PGND", BLOCK + "|")
    T, B = 26, 78
    s.title("Active bridge rectifier", 6, 14)
    s.add("U101", 26, 52, text="t"); P = lambda p: "U101." + p
    for q_, x, y in (("Q101", 48, 34), ("Q102", 66, 34), ("Q103", 48, 68), ("Q104", 66, 68)): s.add(q_, x, y, text=(x + 2, y - 3, "l"))
    s.w((20, T), (86, T), bold=True); s.w((20, B), (80, B), bold=True)
    for a, b, x in (("Q101", "Q103", 49), ("Q102", "Q104", 67)): s.w((x, T), a + ".D", bold=True); s.w(a + ".S", b + ".D", bold=True); s.w(b + ".S", (x, B), bold=True)
    s.lab("L_3", (9, 43), "l"); s.w((9, 43), (49, 43), bold=True); s.lab("N_2", (9, 62), "l"); s.w((9, 62), (67, 62), bold=True)
    s.w(P("VR"), (20, 47), (20, T)); s.w(P("L"), (18, 49), (18, 43)); s.w(P("R"), (9, 51), (9, 62)); s.w(P("GND"), (20, 57), (20, B))
    s.w(P("VCC"), (16, 54)); s.v("C110", 16, 54, 60, text="l"); s.w((16, 60), (20, 60))
    s.w(P("VCCHL"), (33, 47), (33, 39)); s.h("C111", 39, 33, 49, c=41.5); s.w(P("GATEHL"), (36, 48), (36, 34), "Q101.G")
    s.w(P("VCCHR"), (39, 50), (39, 47)); s.h("C112", 47, 39, 67, c=60); s.w(P("GATEHR"), (54, 51), (54, 34), "Q102.G")
    s.w(P("GATELL"), (39, 54), (39, 68), "Q103.G"); s.w(P("GATELR"), (35, 56), (35, 73), (56, 73), (56, 68), "Q104.G")
    s.lab("VRECT", (21, T), "r"); s.lab("LINE_NEG", (20, B), "l")
    s.title("Boost converter, 65 kHz", 74, 14)
    # boost
    s.v("C201", 80.5, T, B, text="l"); s.h("L201", T, 86, 98, bold=True); s.w((98, T), (109, T), bold=True); s.h("D202", T, 109, 117, flip=True, bold=True); s.w((117, T), (155, T), bold=True)
    s.w((84, T), (84, 20)); s.h("D201", 20, 84, 120, flip=True); s.w((120, 20), (120, T))
    s.w((80, B), (81, B), bold=True)
    for r, x in (("R201", 81), ("R202", 88), ("R203", 95)): s.h(r, B, x, x + 7, bold=True)
    s.w((102, B), (149, B), bold=True); s.gnd("PGND", (149, B))
    s.add("Q201", 103, 52, text="r"); s.w((104, T), "Q201.D", bold=True); s.w("Q201.S", (104, B), bold=True)
    s.lab("PFC_DRV", (86, 52), "l"); s.w((86, 52), (86, 52)); s.h("R204", 52, 86, 97); s.w((86, 52), (86, 56)); s.h("D204", 56, 86, 91.5); s.h("R205", 56, 91.5, 97, flip=True); s.w((97, 56), (97, 52)); s.w((97, 52), "Q201.G")
    s.v("R206", 99.5, 52, 60, c=57); s.w((99.5, 60), (104, 60))
    s.lab("PFC_SW", (99, T), "r")
    for c, x in (("C202", 122), ("C203", 130), ("C204", 140), ("C205", 149)): s.v(c, x, T, B)
    s.lab("BUS", (155, T), "r"); s.value("390 V", 150, 22.8); s.value("65 kHz, 0 to 390 V", 105, 28)
    s.add("TP201", 136, T, text="t"); s.add("TP202", 136, B, text="t")
    # notes
    y = s.note("AC Input|Active bridge rectifier", 6, 83.5, 44)
    s.note(BLOCK + "|Boost converter, 65 kHz", 54, 83.5, 44)
    s.title("Bus discharge and warning light", 117, 83.5); s.note(BLOCK + "|Bus discharge and warning light", 117, 86, 42)
    s.pwr("BUS", (104, 84)); s.chain(["R218", "R219", "R220", "D203"], 104, 84, 110, flip=("D203",)); s.gnd("PGND", (104, 110))

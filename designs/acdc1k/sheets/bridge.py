"""Isolated bridge: bus feed with current transformer, two legs with their drivers, transformer."""
from lib import *
TITLE_TEXT, BLOCK = "Isolated bridge, 150 kHz", "Isolated Bridge"

def leg(s, x, L, u, qh, ql, n, c, r, dboot, snub):
    """one half bridge: driver at x, transistors at x + 29. n = first number of the high gate parts, c and r = first capacitor and resistor"""
    M, top, bot = 58, 20, 87; lx = x + 30
    s.add(u, x, 60, text="b")
    P = lambda p: f"{u}.{p}"
    # supply and logic side
    s.w(P("VCCI"), (x - 17, 56)); s.v(f"C{c}", x - 17, 56, 62); s.pwr("15VP", (x - 17, 56)); s.gnd("PGND", (x - 17, 62))
    s.lab("DRV_" + L[0], P("INA"), "l"); s.lab("DRV_" + L[1], P("INB"), "l"); s.lab("BRIDGE_OFF", P("DIS"), "l")
    s.w(P("DT"), (x - 7.5, 63), (x - 7.5, 66), (x - 16, 66)); s.v(f"R{r}", x - 9, 66, 72); s.v(f"C{c + 3}", x - 16, 66, 72, text="r")
    for xx in (x - 9, x - 16): s.gnd("PGND", (xx, 72))
    s.gnd("PGND", P("GND")); s.lab("DT_" + L[0], (x - 15.5, 66), "r")
    # bootstrap supply of the high side
    s.pwr("15VP", (x - 12, 51)); s.h(f"R{r + 1}", 51, x - 12, x - 6); s.h(dboot, 51, x - 6, x + 1, flip=True); s.w((x + 1, 51), (x + 10, 51)); s.w(P("VDDA"), (x + 6.5, 56), (x + 6.5, 51))
    s.v(f"C{c + 1}", x + 10, 51, M, text="r"); s.w(P("VSSA"), (lx, M))
    # low side supply
    s.w(P("VDDB"), (x + 13, 62)); s.pwr("15VP", (x + 13, 62)); s.v(f"C{c + 2}", x + 13, 62, 68); s.gnd("PGND", (x + 13, 68)); s.w(P("VSSB"), (x + 6, 64)); s.gnd("PGND", (x + 6, 64))
    # gates
    for q_, y, k, out, yb in ((qh, 43, n, "OUTA", 57), (ql, 77, n + 5, "OUTB", 63)):
        g0, g1 = x + 9.5, x + 21
        s.w(P(out), (x + 8, yb), (x + 8, y), (g0, y)); s.h(f"R{k}", y, g0, g1); s.w((g0, y), (g0, y + 4)); s.h(f"D{k}", y + 4, g0, x + 15); s.h(f"R{k + 1}", y + 4, x + 15, g1, flip=True); s.w((g1, y + 4), (g1, y))
        s.add(q_, lx - 1, y, text="r"); s.w((g1, y), f"{q_}.G"); s.v(f"R{k + 2}", x + 24, y, y + 7, text="r"); s.w((x + 24, y + 7), (lx, y + 7))
    s.w((lx, top), f"{qh}.D", bold=True); s.w(f"{qh}.S", f"{ql}.D", bold=True); s.w(f"{ql}.S", (lx, bot), bold=True)
    # local bus capacitors
    a, b, r2, dx = snub
    s.v(a, lx + dx, top, 27); s.gnd("PGND", (lx + dx, 27)); s.chain([r2, b], lx + dx + 7.5, top, 33); s.gnd("PGND", (lx + dx + 7.5, 33))

def draw(s):
    s.head("LIVE MAINS SIDE, ground is PGND. The barrier runs through T302.", BLOCK + "|")
    # feed and current transformer
    s.lab("BUS", (13, 20), "l"); s.w((13, 20), (26, 20), bold=True); s.v("C301", 16, 20, 27); s.gnd("PGND", (16, 27))
    s.add("T301", 28, 23, 270, mirror=True, text=(31.5, 23, "l")); s.w("T301.P2", (127.5, 20), bold=True)
    s.gnd("PGND", "T301.S2", down=.5); s.w("T301.S1", (26, 32), (41, 32)); s.v("D302", 27, 32, 38); s.v("R302", 35, 32, 38)
    s.h("D301", 32, 41, 46, flip=True); s.v("R301", 47, 32, 38); s.w((46, 32), (49, 32)); s.lab("CT_SENSE", (49, 32), "r")
    for x in (27, 35, 47): s.gnd("PGND", (x, 38))
    s.lab("BUS_BR", (40, 20), "r"); s.value("390 V bus", 13, 17.4)
    leg(s, 25, ("A", "B"), "U301", "Q301", "Q302", 310, 303, 303, "D303", ("C311", "C312", "R307", 11))
    leg(s, 82, ("C", "D"), "U302", "Q303", "Q304", 330, 307, 305, "D304", ("C313", "C314", "R308", 8))
    s.w((55, 87), (112, 87), bold=True); s.gnd("PGND", (112, 87)); 
    # transformer
    s.tint(137, 16, 160.5, 89); s.add("T302", 137, 55, text=(139.5, 47, "l"))
    s.w((55, 58), (63.5, 58), (63.5, 37), (131, 37), (131, 52), "T302.P1", bold=True); s.w((112, 58), "T302.P2", bold=True)
    s.lab("LEG_A", (65, 37), "r"); s.lab("LEG_C", (114, 58), "r")
    s.side = ISO
    s.w("T302.S1", (144, 51), bold=True); s.w("T302.S4", (144, 59), bold=True); s.lab("SEC_1", (144, 51), "r"); s.lab("SEC_2", (144, 59), "r")
    s.w("T302.S2", (141.5, 54), (141.5, 56), "T302.S3", bold=True)
    s.barrier(137, 19, 49, "SAFETY BARRIER"); s.barrier(137, 62, 86)
    s.txt("OUTPUT SIDE", 144, 24, 2.4, ISO, bold=True); s.txt("to the rectifier", 144, 54.4, 1.8, ISO); s.value("890 V peak", 144, 60.5)
    s.side = LIVE
    s.title("Bus feed and current sensing", 6, 91); s.note(BLOCK + "|Bus feed and current sensing", 6, 93, 46)
    s.title("Leg A and leg C", 58, 91); s.note(BLOCK + "|Leg A and leg C", 58, 93, 54)
    s.side = ISO; s.title("Transformer", 142, 65); s.note(BLOCK + "|Transformer", 142, 67.5, 18)
    s.side = LIVE

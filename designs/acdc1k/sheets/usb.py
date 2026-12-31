"""USB socket, USB to serial chip, and the isolator to the controller."""
from lib import *
TITLE_TEXT, BLOCK = "Isolated USB", "Controller and USB"
def draw(s):
    s.paper = (297, 210, "A4"); s.tint(90, 17, 112.2, 60); s.side = USB; s.head("USB SIDE, ground is UGND, safe to touch"); s.note(BLOCK + "|USB, isolated", 6, 9, 106)
    s.add("J704", 13, 44, text=(8, 35, "l")); V = 26
    s.w("J704.VBUS", (21, 38), (21, V), (22, V)); s.h("F701", V, 22, 33); s.w((33, V), (85, V)); s.lab("USB_5V", (34, V), "r")
    s.w("J704.CC1", (23, 40), (23, 33)); s.h("R711", 33, 23, 32); s.gnd("UGND", (32, 33)); s.w("J704.CC2", (24, 41), (24, 38.5)) ; s.h("R712", 38.5, 24, 32); s.gnd("UGND", (32, 38.5))
    s.w("J704.A7", (21, 43), (21, 44), "J704.B7"); s.w("J704.A6", (21, 45), (21, 46), "J704.B6")
    s.add("D703", 41, 43, text=(42.5, 38, "l")); s.w((21, 45), (37, 45), (37, 43), "D703.1"); s.w((21, 43), (35, 43), (35, 44), "D703.3"); s.w((41, V), "D703.VBUS"); s.gnd("UGND", "D703.GND"); s.lab("USB_DP", (24, 45), "r"); s.lab("USB_DM", (24.5, 43), "r")
    s.add("U704", 64, 44, text=(65.5, 50.5, "l")); s.w("D703.6", "U704.UD+"); s.w("D703.4", "U704.UD-"); s.lab("USB_DP", (46, 43), "r"); s.lab("USB_DM", (53, 44), "r"); s.gnd("UGND", "U704.GND"); s.w("U704.VCC", (63, V)); s.w("U704.V3", (64, 31), (71, 31)); s.v("C712", 71, 31, 36); s.gnd("UGND", (71, 36))
    for c, x in (("C710", 48), ("C711", 56)): s.v(c, x, V, V + 6); s.gnd("UGND", (x, V + 6))
    s.add("U703", 90, 42, text="b"); s.w("U704.RXD", "U703.OUTA"); s.w("U704.TXD", (79, 40), (79, 42), "U703.INB"); s.lab("U_TXD", (69, 40), "r")
    s.w((85, V), (85, 40), "U703.VCC1"); s.v("C713", 78, V, V + 6); s.gnd("UGND", (78, V + 6)); s.gnd("UGND", "U703.GND1")
    s.w("J704.SH", (10, 57), (26, 57)); s.gnd("UGND", (13, 53)); s.v("R713", 18, 57, 63); s.v("C709", 26, 57, 63); s.w((18, 63), (26, 63)); s.gnd("UGND", (18, 63))
    s.side = ISO; s.pwr("3V3", (95, V)); s.w((95, V), (95, 40), "U703.VCC2"); s.w((95, V), (102, V)); s.v("C714", 102, V, V + 6); s.gnd("GND", (102, V + 6)); s.w("U703.INA", (99, 41)); s.w("U703.OUTB", (99, 42)); s.lab("UART_TX", (99, 41), "r"); s.lab("UART_RX", (99, 42), "r"); s.gnd("GND", "U703.GND2")
    s.txt("OUTPUT SIDE\nground is GND,\nup to 400 V\nfrom earth", 97, 47, 2.0, ISO, bold=True); s.side = USB; s.barrier(90, 19, 37, "SAFETY BARRIER"); s.barrier(90, 48, 60)

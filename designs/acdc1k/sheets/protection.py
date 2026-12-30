"""Independent over-voltage trip, run gate, supplies of the output side and the fan."""
from lib import *
TITLE_TEXT, BLOCK = "Over-voltage trip, supplies, fan", "Output Control"
def draw(s):
    s.side = ISO; s.head("ISOLATED OUTPUT SIDE, ground is GND")
    s.title("Independent over-voltage trip, 425 V", 6, 10); s.note(BLOCK + "|Independent over-voltage trip, 425 V", 6, 12.5, 104)
    s.pwr("VOUT", (11, 26)); s.chain(["R614", "R615", "R616"], 11, 26, 47); s.v("R617", 11, 47, 54); s.v("C608", 19, 47, 54); s.w((11, 54), (19, 54)); s.gnd("GND", (11, 54)); s.lab("OVP_S", (28, 47), "r")
    s.pwr("5VS", (34, 22)); s.v("R618", 34, 22, 29); s.v("U602", 34, 29, 36, text="l"); s.v("C609", 41, 29, 36); s.w((34, 36), (41, 36)); s.gnd("GND", (34, 36))
    s.w((34, 29), (52, 29)); s.h("R619", 29, 52, 62); s.v("R620", 65, 29, 36); s.gnd("GND", (65, 36)); s.w((48, 29), (48, 25)); s.lab("REF25_OVP", (48, 25), "r"); s.w((62, 29), (74, 29), (74, 41), (85, 41)) ; s.lab("OVP_REF", (67, 29), "r")
    s.add("U603", 88, 42, unit=1, text="b"); s.add("U603", 88, 60, unit=2, text="b")
    s.w((74, 41), (74, 61), "U603.6"); s.w((11, 47), (78, 47)); s.w((78, 43), (78, 59), "U603.5"); s.w((78, 43), "U603.2")
    s.w((81, 41), (81, 33)); s.h("D602", 33, 81, 95, flip=True); s.w((95, 33), (95, 42))
    s.add("U604", 128, 41, text=(130, 36.5, "l")); s.w("U603.1", "U604.2"); s.v("R621", 102, 35, 42); s.pwr("3V3", (102, 35)); s.w((99, 42), (99, 47)); s.lab("OVP_N", (99, 47), "r")
    s.lab("MCU_RUN", (112, 31), "l"); s.w((112, 31), (118, 31), (118, 40), "U604.1"); s.v("R623", 114, 31, 37); s.gnd("GND", (114, 37)); s.pwr("3V3", "U604.VCC"); s.gnd("GND", "U604.GND"); s.w("U604.4", (139, 41)); s.lab("RUN_S", (139, 41), "r")
    s.txt("RUN only with the controller's\nword and no trip", 139, 43, 1.8); s.pwr("3V3", (146, 24)); s.v("C611", 146, 24, 31); s.gnd("GND", (146, 31)); s.txt("beside U604", 147, 29.4, 1.5)
    s.w("U603.7", (106, 60)); s.v("R622", 99, 53, 60); s.pwr("5VS", (99, 53)); s.lab("OVP_TRIP", (106, 60), "r"); s.txt("shuts the isolated amplifier", 106, 61.4, 1.8)
    s.add("U603", 130, 59, unit=3, text=(131, 59, "l")); s.pwr("5VS", (129, 53)); s.w((129, 53), "U603.8")
    s.w((129, 54), (142, 54)); s.v("C610", 142, 54, 62); s.w((142, 62), (129, 62)); s.gnd("GND", "U603.4")
    # supplies
    s.title("Supplies and fan", 6, 70); s.note(BLOCK + "|Supplies and fan", 6, 72.5, 110)
    Y = 82
    s.pwr("15VS", (9, Y)); s.w((9, Y), (23, Y)); s.add("U605", 26, Y, text="t"); s.v("C612", 12, Y, Y + 7); s.gnd("GND", (12, Y + 7)); s.gnd("GND", "U605.GND"); s.v("C613", 33, Y, Y + 7); s.gnd("GND", (33, Y + 7)); s.w("U605.VO", (64, Y)); s.lab("12V_FAN", (40, Y), "r")
    s.add("J601", 66, Y, text=(65, 79, "l")); s.w("J601.1", (61, Y - 1), (61, Y - 4), (57, Y - 4)); s.gnd("GND", (57, Y - 4))
    s.w("J601.3", (57, Y + 1), (57, Y + 11), (44, Y + 11)); s.v("R625", 48, Y + 4, Y + 11); s.pwr("3V3", (48, Y + 4)); s.lab("FAN_TACH", (44, Y + 11), "l")
    s.w("J601.4", (62, Y + 2), (62, Y + 15)); s.add("Q601", 61, Y + 17, text="r"); s.gnd("GND", "Q601.S"); s.lab("FAN_G", (46, Y + 17), "l"); s.w((46, Y + 17), "Q601.G"); s.v("R624", 50, Y + 17, Y + 23); s.gnd("GND", (50, Y + 23))
    s.pwr("15VS", (78, Y)); s.w((78, Y), (91, Y)); s.add("U606", 94, Y, text="t"); s.v("C614", 84, Y, Y + 7, text="l"); s.gnd("GND", (84, Y + 7)); s.gnd("GND", "U606.GND"); s.w("U606.VO", (125, Y)); s.v("C615", 101, Y, Y + 7); s.gnd("GND", (101, Y + 7)); s.pwr("5VS", (109, Y)); s.add("TP603", 105, Y, text="t")
    s.add("TP604", 88, Y, text="t"); s.add("U607", 128, Y + 1, text="t"); s.w("U607.EN", (123, Y + 1), (123, Y)); s.v("C616", 115, Y, Y + 7); s.gnd("GND", (115, Y + 7)); s.gnd("GND", "U607.GND"); s.w("U607.VOUT", (145, Y)); s.v("C617", 137, Y, Y + 7); s.gnd("GND", (137, Y + 7)); s.pwr("3V3", (145, Y))

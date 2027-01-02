"""Four rows, as on the board; the capacitor beside each LED is drawn in a row below it."""
from board import *
TITLE_TEXT = "16 LEDs in one data chain"
def draw(s):
    s.head(purpose="Each LED takes its own color from the data line and passes the rest on, so one wire controls all 16. The chain runs along the four rows, there and back again. Every LED is a TZ-5050S2RGB (red, green, blue) with a 100 nF capacitor beside it.")
    P = 34
    for (title, base, n), y in zip((("Row 1: LEDs 1 to 4", 100, 4), ("Row 2: LEDs 5 to 8", 200, 4), ("Row 3: LEDs 9 to 12", 300, 4), ("Row 4: LEDs 13 to 16", 400, 4)), (23, 43.5, 64, 84.5)):
        X = [34 + P * i for i in range(n)]; s.title(title, 6, y - 3.5); a, b = y - 4, y + 4
        s.w((X[0], a), (X[-1], a), bold=True); s.w((X[0], b), (X[-1], b), bold=True); s.pwr("4V", (X[0], a)); s.gnd("GND", (X[0] - 6, b)); s.w((X[0] - 6, b), (X[0], b), bold=True)
        for i, x in enumerate(X):
            r = base + i + 1; s.add(f"D{r}", x, y, text=(x + .5, y - 2.8, "l"), hide_value=True); s.w((x, a), f"D{r}.VDD"); s.w((x, b), f"D{r}.VSS")
            if i: s.w(f"D{r - 1}.DOUT", f"D{r}.DIN")
            s.v(f"C{r}", x, y + 7, y + 13, text="r", hide_value=True)
        for yy in (y + 7, y + 13): s.w((X[0], yy), (X[-1], yy))
        s.pwr("4V", (X[0], y + 7)); s.gnd("GND", (X[-1], y + 13))
    s.lab("LED_DATA", "D101.DIN", "l")
    for r, q in (("D104", "D201"), ("D204", "D301"), ("D304", "D401")): s.lab("DO" + r[1:], r + ".DOUT", "r"); s.lab("DO" + r[1:], q + ".DIN", "l")
    s.title("More LEDs, later", 143, 76); s.add("TP7", 146, 81, text="t"); s.w("D404.DOUT", (146, 84.5)); s.w((146, 84.5), (146, 81)); s.lab("DO404", (140.3, 84.5), "r")
    for x, k, n in ((152, 6, "4V"), (158, 8, "GND")): s.add(f"TP{k}", x, 81, text="t"); s.w((x, 81), (x, 82)); s.gnd(n, (x, 82)) if n == "GND" else s.lab(n, (x, 82), "d")
    s.para("Three bare holes with 4 V, data and ground, for a few more LEDs of this kind inside the model.", 143, 90, 16)

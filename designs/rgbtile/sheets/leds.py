"""Four rows, as on the board; the capacitor beside each LED is drawn in a row below it."""
from board import *
TITLE_TEXT = "15 LEDs in one data chain"
def draw(s):
    s.head(purpose="Each LED takes its own color from the data line and passes the rest on, so one wire controls all 15. The chain runs along the four rows, there and back again. Every LED is an XL-5050RGBC (red, green, blue) with a 100 nF capacitor beside it.")
    P = 34
    for (title, base, n), y in zip((("Row 1: LEDs 1 to 3", 100, 3), ("Row 2: LEDs 4 to 7", 200, 4), ("Row 3: LEDs 8 to 11", 300, 4), ("Row 4: LEDs 12 to 15", 400, 4)), (23, 43.5, 64, 84.5)):
        X = [34 + P * i for i in range(n)]; s.title(title, 6, y - 3.5); a, b = y - 4, y + 4
        s.w((X[0], a), (X[-1], a), bold=True); s.w((X[0], b), (X[-1], b), bold=True); s.pwr("5V_LED", (X[0], a)); s.gnd("GND", (X[0] - 6, b)); s.w((X[0] - 6, b), (X[0], b), bold=True)
        for i, x in enumerate(X):
            r = base + i + 1; s.add(f"D{r}", x, y, text=(x + .5, y - 2.8, "l"), hide_value=True); s.w((x, a), f"D{r}.VDD"); s.w((x, b), f"D{r}.VSS")
            if i: s.w(f"D{r - 1}.DOUT", f"D{r}.DIN")
            s.v(f"C{r}", x, y + 7, y + 13, text="r", hide_value=True)
        for yy in (y + 7, y + 13): s.w((X[0], yy), (X[-1], yy))
        s.pwr("5V_LED", (X[0], y + 7)); s.gnd("GND", (X[-1], y + 13))
    s.lab("LED_DATA", "D101.DIN", "l")
    for r, q in (("D103", "D201"), ("D204", "D301"), ("D304", "D401")): s.lab("DO" + r[1:], r + ".DOUT", "r"); s.lab("DO" + r[1:], q + ".DIN", "l")

"""slide_cases.py: two tiles dragged along each other, s mm out of place. Which contacts touch, and does any touch pull a DETECT pad low, which is the only thing that can switch a side on?
Pins at +6 GND, +11 HERE (10k to ground), +16 15V; blocks at -6 GND, -11 DETECT, -16 15V, seen from outside. The other tile faces it, so its contact at t sits at s - t."""
PIN, BLK = {6: "GND", 11: "HERE", 16: "15V"}, {-6: "GND", -11: "DETECT", -16: "15V"}
def touch(s):
    out = []
    for a, x in PIN.items():
        out += [(f"pin {x}", f"pin {y}") for b, y in PIN.items() if abs(a - (s - b)) < 1.0]
        out += [(f"pin {x}", f"block {y}") for b, y in BLK.items() if abs(a - (s - b)) < 1.8]
    for b, y in BLK.items(): out += [(f"block {y}", f"pin {x}") for a, x in PIN.items() if abs(b - (s - a)) < 1.8]
    return out
last = None
for i in range(-400, 401):
    t = touch(i / 10)
    if t != last: print(f"{i / 10:6.1f} mm", " | ".join(f"{a} on {b}" for a, b in t) or "nothing touches", "  <- a side can switch on" if any("DETECT" in a + b for a, b in t) else ""); last = t

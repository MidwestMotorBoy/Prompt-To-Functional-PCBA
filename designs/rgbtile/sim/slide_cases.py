"""slide_cases.py: two tiles dragged along each other, s mm out of place. Which contacts touch, and does any touch pull a DETECT post low, which is the only thing that can switch a side on?
Springs at +4 GND, +10 HERE (27k to ground), +16.3 20V, the other fingers are not connected; posts at -4 GND, -10 DETECT, -16.3 20V, seen from outside. The other tile faces it, so its contact at t sits at s - t.
A spring is 0.7 mm wide, a post 4.35 mm: they can touch up to 2.5 mm out of line. The steel gap between two posts is 1.65 mm or more, so one spring never joins two posts."""
S, P = {4: "GND", 10: "HERE", 16.3: "20V"}, {-4: "GND", -10: "DETECT", -16.3: "20V"}
def touch(s):
    out = []
    for a, x in S.items():
        out += [(f"spring {x}", f"spring {y}") for b, y in S.items() if abs(a - (s - b)) < 1.0]
        out += [(f"spring {x}", f"post {y}") for b, y in P.items() if abs(a - (s - b)) < 2.5]
    for b, y in P.items():
        out += [(f"post {y}", f"spring {x}") for a, x in S.items() if abs(b - (s - a)) < 2.5]
        out += [(f"post {y}", f"post {x}") for c, x in P.items() if abs(b - (s - c)) < 4.35]
    return out
if __name__ == "__main__":
    last = None
    for i in range(-400, 401):
        t = touch(i / 10)
        if t != last: print(f"{i / 10:6.1f} mm", " | ".join(f"{a} on {b}" for a, b in t) or "nothing touches", "  <- a side can switch on" if any({"spring HERE", "post DETECT"} == {a, b} for a, b in t) else "  <- ground on DETECT" if any("DETECT" in a + b and "GND" in a + b for a, b in t) else ""); last = t

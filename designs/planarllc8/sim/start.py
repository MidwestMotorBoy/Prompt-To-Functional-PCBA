"""start.py: cold start in llc.c with the board's own parts, at the corners. Exit 1 if a start could trip a protection or overstress a part.
python3 start.py [name=value ...]; css=47e-9 rse=0 gives the first version of the board, which fails."""
import sys, json, loop
from operating import TANK, CTRL
from concurrent.futures import ThreadPoolExecutor
K = dict(x.split("=") for x in sys.argv[1:]); BASE = dict(TANK, **CTRL, loop=1, vo0=0, vc0=0, rload=1.2, t=.36, tm=.36)
CASES = [("%d V, full load" % v, dict(vin=v)) for v in (42, 48, 56)] + [("%d V, 0.1 A" % v, dict(vin=v, rload=120)) for v in (42, 56)] + [
    ("56 V, 12 A", dict(vin=56, rload=1.0)), ("56 V, resonant capacitor at half", dict(vin=56, vc0=28)), ("56 V, resonant capacitor full", dict(vin=56, vc0=56)),
    ("56 V, small Lr and Cr", dict(vin=56, lr=2.1e-6, cr=.57e-6)), ("56 V, helper 0.1 V early", dict(vin=56, vbe=-.1)), ("42 V, opto gain 2.6", dict(vin=42, ctr=2.6)), ("42 V, opto gain 1.0", dict(vin=42, ctr=1.0)), ("42 V, C8 20 % small", dict(vin=42, css=376e-9))]
# limits: lowest possible over-voltage trip about 13 V less 0.24 V set-point error; over-current level 1 is 0.9 V at its lowest; resonant capacitors 100 V; L1 0.39 T at 100 C is 28 A; RT pin 5 mA absolute maximum
LIM = dict(vtop=12.75, vocmax=0.9, vcmax=100, ipk=28, rtmax_mA=4.9); out = {}; bad = 0
with ThreadPoolExecutor(4) as p:
    for (name, _), r in zip(CASES, p.map(lambda c: loop.sim(**{**BASE, **K, **c[1]}), CASES)):
        o = {k: r[k] for k in LIM}; over = [k for k in LIM if o[k] > LIM[k]]; bad += bool(over); out[name] = o
        print("%-34s peak out %.2f V   tank %.1f A   Cr %.0f V   OC pin %.2f V   RT pin %.1f mA   %s" % (name, o["vtop"], o["ipk"], o["vcmax"], o["vocmax"], o["rtmax_mA"], "FAIL " + ",".join(over) if over else "ok"))
if not K: json.dump(out, open(loop.H + "/start.json", "w"), indent=1)
print("start-up:", "%d of %d FAIL" % (bad, len(CASES)) if bad else "pass"); sys.exit(bad > 0)

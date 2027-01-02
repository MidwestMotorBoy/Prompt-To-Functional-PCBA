"""trim_side.py: does the side switch still work with the no-fee SOT-23 transistor HL3407A (data sheet: threshold 1.0 to 2.4 V, 40 mOhm typical, 55 at most at 10 V, 15 A pulsed), and can its fast-off parts (Q4k, D4k, R4k4) go?
Answer: the transistor yes. The fast-off parts no: without them the gate capacitor must be small to switch off in time, then the side switches on while the contacts still bounce, and tens of amps flow.
Same seam and measures as seam_lean.py, slide_short.py. Needs ngspice."""
import seam_lean as S, slide_short as H
from concurrent.futures import ThreadPoolExecutor
full, LOSS = S.deck, ("Rd=6m Rs=2m", "Rd=35m Rs=5m")
def same(**k): return full(**k).replace(*LOSS)
def bare(**k):
    o = []
    for l in same(**k).splitlines():
        w = l.split() or [""]
        if w[0] in ("Dga", "Dgb", "Rpa", "Rpb", "Qfa", "Qfb"): continue
        if w[0] in ("Rda", "Rdb"): l = f"{w[0]} g{w[0][-1]} c{w[0][-1]} {w[3]}"
        o.append(l.replace("v(ga)-v(da)", "v(ga)-v(ga)"))
    return "\n".join(o) + "\n"
def table(name, deck, cs, cd):
    S.deck = deck; b = dict(cgd=cd); lo = dict(cgs=.67 * cs, vtp=-1.0)
    C = {"nominal": dict(cgs=cs, **b), "low threshold": dict(**lo, **b), "high threshold": dict(cgs=cs, vtp=-2.4, **b), "slow corner": dict(cgs=1.6 * cs, vtp=-1.0, beta=60, **b), "23.7 V, low": dict(**lo, vb=23.7, **b), "ten dark, low": dict(**lo, cload=390, iload=.7, **b), "17.2 V, high": dict(cgs=cs, vb=17.2, vtp=-2.4, **b)}
    print(f"\n{name}\n{'case':18}{'on ms':>8}{'peak A':>8}{'peak W':>8}{'mJ':>8}{'gate V':>8}{'under 1 A ms':>14}")
    with ThreadPoolExecutor(8) as ex: R = list(ex.map(S.run, C.values()))
    for n, m in zip(C, R):
        g = lambda x, s=1, o=0: "-" if m.get(x) is None else f"{(m[x] - o) * s:.2f}"
        print(f"{n:18}{g('ton',1e3,.2):>8}{g('ipk'):>8}{g('ppk'):>8}{g('eq',1e3):>8}{g('gon'):>8}{g('weak',1e3,.9):>14}")
if __name__ == "__main__":
    table("HL3407A in the circuit as it is", same, 6e-6, 100e-9)
    table("HL3407A, no fast-off parts, 1 uF and 47 nF", bare, 1e-6, 47e-9)
    print("\nA live pin dragged onto ground before the side is off (slide_short.py)")
    J = [(n, i, .34, .09, 40e-9, 0) for n in (1, 8, 19) for i in (25, 40)]
    with ThreadPoolExecutor(6) as ex:
        for j, m in zip(J, ex.map(H.run, J)): print("tiles %d, saturates at %d A:" % j[:2], {k: round(v * (1e3 if k[0] == "e" and k != "end" else 1), 2) for k, v in m.items()})

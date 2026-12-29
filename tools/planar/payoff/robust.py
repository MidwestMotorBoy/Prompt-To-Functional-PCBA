"""robust.py: how many verdicts change when the weakest assumptions are pushed? Also prints the tables the report quotes."""
import sys, numpy as np
from multiprocessing import Pool
import model as M, sweep as S
TIE = .0025                                             # a difference under 0.25 % of the output power is called a tie


def verdict(r, k="same_area"):
    """k: same_area = the bought part may be any height; same_area_h = nor thicker overall"""
    if not r["by_core"]: return "bought" if r["bought"] else "none"
    v = min(r["by_core"].values(), key=lambda v: v["board"]["P"]); o = v[k]
    if not o: return "board"
    d = (o["P"] - v["board"]["P"]) / r["W"]; return "board" if d > TIE else "bought" if d < -TIE else "tie"


def one(kn):
    M.K.update(core_bought=1., core_planar=1., endturn=.5, planar_dc=1., ac_bought=1.); M.K.update(kn); S.PL = M.all_planar(); return [(verdict(r), verdict(r, "same_area_h")) for r in S.run()]
CASES = {"as modelled": {}, "bought core loss x2": dict(core_bought=2.), "bought core loss x0.5": dict(core_bought=.5), "bought AC copper x2.5": dict(ac_bought=2.5), "board core loss x2": dict(core_planar=2.), "board DC copper +15 %": dict(planar_dc=1.15), "end turns as lossy as in the core": dict(endturn=1.)}
if __name__ == "__main__":
    from collections import Counter
    with Pool(4) as p: R = p.map(one, CASES.values(), 1)
    for i, n in ((0, "same board area, any height"), (1, "same board area and same total thickness (core through the board against part on top of a 1.6 mm board)")):
        print(n)
        for c, r in zip(CASES, R): print("  %-34s %s   changed %d" % (c, dict(Counter(x[i] for x in r)), sum(a[i] != b[i] for a, b in zip(r, R[0]))))

"""sweep.py: board winding or bought inductor, over voltage, current and frequency. Writes sweep.json; report.py draws it.

For every point each side picks its own best inductance (ripple 20 to 60 % of the load current), turns, layers, gap or part number. A design counts only
if it stays under saturation with 25 % to spare and under 60 K rise in still air.
python3 sweep.py            about a minute on 4 cores"""
import json, sys, itertools, numpy as np
from multiprocessing import Pool
import model as M
CONV = [(12, 1.0), (12, 3.3), (24, 5), (48, 12)]; AMPS = [1, 2, 4, 6, 10, 15, 20, 30, 40, 60]; FSW = [2e5, 3e5, 5e5, 7e5, 1e6, 1.5e6, 2e6, 3e6]
PL = M.all_planar(); BO = M.catalogue()
LP, LB = np.array([p["L"] for p in PL]), np.array([p["L"] for p in BO]); IS = np.array([p["Isat"] * p["n"] for p in BO]); LB = LB / np.array([p["n"] for p in BO])


def best(rows, key=lambda x: x[1]["P"]): return min(rows, key=key) if rows else None


def slim(x):
    if x is None: return None
    p, r = x; o = {k: (round(float(r[k]), 4)) for k in ("P", "dc", "ac", "core", "dT", "dI", "L")}
    o.update({k: (round(float(p[k]), 5) if isinstance(p[k], (float, np.floating)) else p[k]) for k in ("core mat stack N per gap" if p["kind"] == "board" else "mpn lcsc maker").split()} if p["kind"] == "board" else {k: p[k] for k in ("mpn", "lcsc", "maker", "ferrite")})
    if p["kind"] == "board": o["core_W"] = o.pop("core") if not isinstance(o["core"], str) else round(float(r["core"]), 4)
    o.update(area=round(p["area"], 2), h=p["h"], usd=p["usd"] and round(p["usd"], 2), Rdc_m=round(p["Rdc"] * 1e3, 2)); return o


def point(a):
    (vin, vo), io, f = a; lo, hi = (vo * (1 - vo / vin) / f * 1e6 / (io * k) for k in (.6, .2))
    pl = [(PL[i], r) for i in np.where((LP > lo * .95) & (LP < hi * 1.2))[0] if (r := M.run_planar(PL[i], vin, vo, io, f))]
    bo = [(BO[i], r) for i in np.where((LB > lo) & (LB < hi) & (IS > io * 1.3))[0] if (r := M.run_bought(BO[i], vin, vo, io, f))]
    o = dict(vin=vin, vo=vo, io=io, f=f, W=vo * io, board=slim(best(pl)), bought=slim(best(bo)), by_core={})
    for c in M.CORES:
        b = best([x for x in pl if x[0]["core"] == c])
        if not b: continue
        ar, h, us = b[0]["area"], b[0]["h"], b[0]["usd"]
        o["by_core"][c] = dict(board=slim(b), same_area=slim(best([x for x in bo if x[0]["area"] <= ar])), same_area_h=slim(best([x for x in bo if x[0]["area"] <= ar and x[0]["h"] and x[0]["h"] <= h])), same_loss_cheapest=slim(best([x for x in bo if x[1]["P"] <= b[1]["P"] and x[0]["usd"]], key=lambda x: x[0]["usd"])))
    return o


def run(pool=None):
    J = [(c, i, f) for c in CONV for i in AMPS for f in FSW]
    return pool.map(point, J, 8) if pool else [point(j) for j in J]


if __name__ == "__main__":
    with Pool(4) as p: R = run(p)
    json.dump(R, open(M.H + "/sweep.json", "w")); print(len(PL), "board designs,", len(BO), "bought parts,", len(R), "points")

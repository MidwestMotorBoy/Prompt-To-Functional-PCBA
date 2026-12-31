"""transformer.py: isolated 48 V full bridge, 100 kHz to 1 MHz, sine currents as in an LLC, one full-bridge secondary.
Compares windings in a 6-layer 2 oz board, a bought planar transformer soldered on, and litz wire on a PQ core. Writes transformer.json."""
import json, numpy as np, model as M
from window import windings
POWER = [15, 30, 60, 100, 150, 200, 300, 500]; FSW = [1e5, 1.5e5, 2e5, 3e5, 5e5, 7e5, 1e6]; RATIO = {"48:12": 4, "48:24": 2}
FORM = np.pi / 2 / np.sqrt(2)                              # rms of a half-sine train over its mean


def core_loss(mat, f, V, N, Ae, Ve): return M.material(mat, f, V / (4 * f * N * Ae * 1e-6)) * M.tri(.5, M.slope(mat, f)) * Ve * 1e-6


def board(ratio):
    out = []
    for core in ("E18", "E22", "E32"):
        c = M.CORES[core]; w, li, lo, fw, fd = M.ends(c)
        for p, s in ((1, 1), (2, 1), (3, 1), (4, 1), (4, 2)):
            y = M.Y[M.key(core, "6L", [p, s] * 3, .05)]; idx = np.cumsum([0] + [p, s] * 3); lay = [list(range(a, b)) for a, b in zip(idx[:-1], idx[1:])]
            for jp in (1, 3):
                for js in (1, 3):
                    Np, Ns = p * jp, s * js
                    if Np != ratio * Ns: continue
                    # layers from the bottom: P S P S P S. Series: every conductor its own turn. Parallel: the same turn number of each layer joined
                    P = [[x] for l in lay[0::2] for x in l] if jp == 3 else [list(t) for t in zip(*lay[0::2])]
                    S = [[x] for l in lay[1::2] for x in l] if js == 3 else [list(t) for t in zip(*lay[1::2])]
                    z = np.array([windings(q, [P, S]).real for q in y]); ln = li + lo; v = np.array([1, -ratio])
                    r = np.array([v @ q @ v for q in z]) * ln * 1e-3 * 1.06        # ohm seen by the primary current
                    # parallel layers are not placed evenly here; the solve lets current crowd as it would
                    F = 1 + (r / r[0] - 1) * (li + M.K["endturn"] * lo) / ln
                    for mat, m in c["mat"].items(): out.append(dict(kind="board", name="%s %d:%d %s" % (core, Np, Ns, mat), Np=Np, Ns=Ns, mat=mat, core=core, r=r[0], F=F, Ae=c["Ae"], Ve=c["Ve"], w=fw, d=fd, usd=m["usd"] + M.CLAMP + fw * fd / 100 * M.AREA_USD["6L"], scale=1.))
    return out


# Coilcraft summary 1280-2: turns, DCR at 25 C. Ae from its flux formula (Doc 1280-3, B = K V D / f N: 5800 for PL300, 8000 for PL160). PL140 is taken as the same core as PL160, which weighs the same. Ve and the AC factor are assumed
def cc(name, Np, Ns, rp, rs, Ae, Ve, usd, w=29.5, d=26.7): return dict(kind="bought planar", name=name, Np=Np, Ns=Ns, mat="3C95", r0=(rp + rs * (Np / Ns) ** 2) * 1e-3 * 1.22, Ae=Ae, Ve=Ve, w=w, d=d, usd=usd, scale=1.5)
BUY = [cc("PL300-104L 16:4", 16, 4, 27.6, 4.2, 86, 3000, 10.46), cc("PL300-104L 8:4", 8, 4, 6.9, 4.2, 86, 3000, 10.46), cc("PL300-100L 8:4", 8, 4, 14.4, 4.2, 86, 3000, 10.46), cc("PL300-100L 4:4", 4, 4, 3.6, 4.2, 86, 3000, 10.46), cc("PL160-100L 8:4", 8, 4, 29.4, 6.8, 62, 2000, 13.47, 23.4, 20.6),
       cc("POE120PL-50L 8:2", 8, 2, 18.9, 1.26, 62, 2000, None, 23.4, 20.6), cc("PL140-110L 8:2", 8, 2, 24., 1.0, 62, 2000, None, 23.4, 20.6), cc("PL140-100L 8:4", 8, 4, 24., 4.0, 62, 2000, None, 23.4, 20.6)]


def bought(ratio, acf): return [dict(p, r=p["r0"], F=np.array([1] + [1 + (acf - 1) * np.sqrt(f / 3e5) for f in M.FREQ[1:]])) for p in BUY if p["Np"] == ratio * p["Ns"] and p["Ae"]]


# TDK B65875/B65877 with one-section former: Ae, Ve, winding area, mean turn (Dexter/EPCOS PQ sheet). Copper fill 0.25 of the former for litz with insulation; litz AC factor 1 + (f / 700 kHz)^2 (0.05 mm strands, assumed)
PQ = {"PQ20/16": (64, 2367, 21, 44, 21, 21), "PQ20/20": (62.9, 2843, 35, 44, 21, 21), "PQ26/20": (122.3, 5435, 33, 56, 27, 27)}
def wound(ratio):
    out = []
    for n, (Ae, Ve, An, ln, w, d) in PQ.items():
        for Ns in range(1, 9):
            Np = Ns * ratio; r = 1.1 * 2 * M.RHO80 * Np ** 2 * ln * 1e-3 / (An * .5 * .25 * 1e-6)          # half the space each
            out.append(dict(kind="wound", name="%s %d:%d litz" % (n, Np, Ns), Np=Np, Ns=Ns, mat="3C95", r=r, F=1 + (np.array(M.FREQ) / 7e5) ** 2, Ae=Ae, Ve=Ve, w=w + 6, d=d + 2, usd=None, scale=1.))
    return out


RATED = {"PL300": 300, "PL160": 160, "PL140": 140, "POE12": 120}                       # maker's watts


def run(p, W, f):
    if p["kind"] == "bought planar" and W > RATED[p["name"][:5]]: return None
    if p["mat"] == "3C95" and f > 6e5 or p["mat"] == "3F36" and (f < 2e5 or f > 1.5e6): return None
    I = W / 48 * FORM; F = np.interp(np.sqrt(f), np.sqrt(M.FREQ), p["F"]); cu = I * I * p["r"] * F; co = core_loss(p["mat"], f, 48, p["Np"], p["Ae"], p["Ve"]) * p["scale"]; P = cu + co; dT = P * M.rth(p["w"], p["d"])
    if 48 / (4 * f * p["Np"] * p["Ae"] * 1e-6) > .25 or dT > M.TMAX: return None
    return dict(kind=p["kind"], name=p["name"], P=round(P, 3), cu=round(cu, 3), core=round(co, 3), dT=round(dT, 1), usd=p["usd"] and round(p["usd"], 2), area=round(p["w"] * p["d"] / 100, 1))


def sweep(acf=2.0):
    R = []
    for rn, ra in RATIO.items():
        sets = dict(board=board(ra), bought=bought(ra, acf), wound=wound(ra))
        for W in POWER:
            for f in FSW:
                o = dict(ratio=rn, W=W, f=f)
                for k, v in sets.items(): x = [q for p in v if (q := run(p, W, f))]; o[k] = min(x, key=lambda q: q["P"]) if x else None
                R.append(o)
    return R


if __name__ == "__main__":
    R = sweep(); json.dump(R, open(M.H + "/transformer.json", "w"))
    for rn in RATIO:
        print(rn)
        for W in POWER: print("%4d W " % W, "  ".join("%4.0fk %s" % (f / 1e3, "/".join("%5.2f" % r[k]["P"] if r[k] else "  -  " for k in ("board", "bought", "wound"))) for f in FSW for r in R if (r["ratio"], r["W"], r["f"]) == (rn, W, f)))

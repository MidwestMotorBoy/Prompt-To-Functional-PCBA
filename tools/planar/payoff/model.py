"""model.py: loss, size, price and temperature of one inductor, either bought or made of board copper. All inputs and shortcuts are named here."""
import os, sys, json, re, sqlite3, csv
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H))
from fields import CORES, FREQ, STACKS, OZ, GAPS, copper, key
MU0 = 4e-7 * np.pi; RHO80 = 1.724e-8 * (1 + .00393 * 60)
Y = dict(np.load(H + "/fields.npz")) if os.path.exists(H + "/fields.npz") else {}
CLAMP = 0.5
# USD per cm2 of board, 100 pieces. 4 layers 1 oz: JLCPCB 149 USD for 100 boards of 100 x 100 mm (pcbtools.eu, 2026-12). x1.3 for 2 oz outside, x1.5 all layers (AtlasPCB), x1.4 for two more layers (Havugimana, COMPEL 2023)
AREA_USD = {"4L1oz": .0149, "4L": .0149 * 1.3, "6L": .0149 * 1.4 * 1.5}
BSAT = 0.33                                             # T, 100 C, all three materials
TMAX = 60.                                              # K over still air
K = dict(core_bought=1.0, core_planar=1.0, endturn=0.5, planar_dc=1.0, ac_bought=1.0)      # knobs for the what-if runs


def material(mat, f, B):
    """typical kW/m3 at 100 C for a sine of peak B"""
    if mat == "3C95": return 290 * (f / 1e5) ** 1.45 * (B / .2) ** 2.6                      # as planarllc; sheet limit is about twice
    if mat == "3F36": return 90 * (f / 5e5) ** (1.8 if f < 1e6 else 2.4) * (B / .05) ** 2.96 # sheet: 90 at 500 kHz 50 mT, 700 at 100 mT, 60 at 400 kHz. Above 1 MHz the steeper slope is assumed
    if mat == "3F4": return 130 * (f / 1e6) ** (2.98 if f > 1e6 else 1.5) * (B / .03) ** 2.5 # sheet: 130 at 1 MHz 30 mT, 220 at 3 MHz 10 mT


def slope(mat, f): return {"3C95": 1.45, "3F36": 1.8 if f < 1e6 else 2.4, "3F4": 2.98 if f > 1e6 else 1.5}[mat]


def tri(D, a):
    """iGSE: loss of a triangle of duty D over that of a sine with the same peak and frequency"""
    th = np.linspace(0, 2 * np.pi, 721); s = np.trapezoid(abs(np.cos(th)) ** a, th)
    return (D ** (1 - a) + (1 - D) ** (1 - a)) * 2 ** a * (1 / ((2 * np.pi) ** (a - 1) * s))


def harmonics(dI, D, n=5):
    h = np.arange(1, n + 1); return h, dI * abs(np.sin(h * np.pi * D)) / (np.pi ** 2 * h ** 2 * D * (1 - D)) / np.sqrt(2)


def rth(w, d): return 1 / (2 * 13.7 * (w + 20) * (d + 20) * 1e-6)      # both board faces, 10 mm of copper around it, 13.7 W/m2K (tools/thermal-cal)


# ---- winding in the board
def patterns(stack, per):
    """(turns, how each layer's conductors join). Every turn lists conductor numbers in parallel."""
    n = len(STACKS[stack]); c = lambda l, i: l * per + i; out = []
    groups = {"4L": {1: [[0, 1, 2, 3]], 2: [[0, 1], [2, 3]], 3: [[0], [1, 2], [3]], 4: [[0], [1], [2], [3]]},
              "6L": {1: [[0, 1, 2, 3, 4, 5]], 2: [[0, 1, 2], [3, 4, 5]], 3: [[0, 1], [2, 3], [4, 5]], 4: [[0], [1, 2], [3, 4], [5]], 6: [[i] for i in range(6)]}}[stack]
    for k, g in groups.items():
        if per > 1 and k == 1: continue                    # a one-layer spiral has its inner end buried
        out.append((k * per, [[c(l, i) for l in ls] for ls in g for i in range(per)]))
    return out


def al(c, m, gap):
    """nH per turn squared. Fringing by (a + 2g)(d + 2g), which follows the maker's five gapped E22 values within 7 %."""
    if "AL_fixed" in m: return m["AL_fixed"]
    a, d, g = c["leg"], c["depth"], gap; o = (c["outer"] - c["inner"]) / 2; r = lambda x, y: g / ((x + 2 * g) * (y + 2 * g))
    return 1 / ((r(a, d) + r(o, d) / 2) / (MU0 * 1e6) + 1 / m["AL0"])


def ends(c):
    """winding width, length of one turn inside the core and outside it, footprint (mm)"""
    x0, x1 = copper(c); w = x1 - x0; dc = c["cutout"]["centre"]; inside = 2 * dc[1]; outside = 2 * (dc[0] + 1.0) + np.pi * w
    return w, inside, outside, c["cutout"]["outer_min"], dc[1] + 2 * w + 1.5


_f = {}
def ratio(core, stack, per, gap, turns, tid):
    """R and L per metre against frequency for one way of joining the conductors, at a solved gap"""
    k = (core, stack, per, gap, tid)
    if k not in _f:
        from window import windings
        z = np.array([windings(y, [turns])[0, 0] for y in Y[key(core, stack, per, gap)]]); _f[k] = z.real, z.imag / (2 * np.pi * np.array(FREQ))
    return _f[k]


def planar(core, mat, stack, per, pat, gap):
    """One design, everything that does not depend on the converter."""
    c = CORES[core]; m = c["mat"][mat]; N, turns = pat; w, li, lo, fw, fd = ends(c); fixed = "AL_fixed" in m
    gs = [g for g in GAPS.get(core, [.05, .2, .6]) if not isinstance(g, str)]
    if fixed: z = ratio(core, stack, per, "g0.3", turns, N)
    else:
        g = np.clip(gap, gs[0], gs[-1]); i = min(np.searchsorted(gs, g, "right") - 1, len(gs) - 2); u = np.log(g / gs[i]) / np.log(gs[i + 1] / gs[i])
        a, b = (ratio(core, stack, per, x, turns, N) for x in gs[i:i + 2]); z = [np.exp((1 - u) * np.log(p) + u * np.log(q)) for p, q in zip(a, b)]
    R, Lm = z; Rdc_m = R[0]                              # ohm per metre for the half window: both sides of a turn see this
    Rdc = Rdc_m * (li + lo) * 1e-3 * 1.06 * K["planar_dc"]   # x1.06: terminals, vias and corners, from the two solved boards (see check.py)
    fac = np.array(R) / R[0]
    return dict(kind="board", core=core, mat=mat, stack=stack, N=N, per=per, gap=gap, L=al(c, m, gap) * N * N * 1e-3, Lf=np.array(Lm) / Lm[0], Rdc=Rdc, fac=fac, share=li / (li + lo),
                Ae=c["Ae"], Ve=c["Ve"], area=fw * fd / 100, w=fw, d=fd, h=round(c["back"] + c["window_h"] + c["plate"] - 1.6, 2), usd_core=m["usd"] + CLAMP, usd=m["usd"] + CLAMP + fw * fd / 100 * AREA_USD[stack])


def run_planar(p, vin, vo, io, f):
    D = vo / vin; L = p["L"] * np.interp(np.sqrt(f), np.sqrt(FREQ), p["Lf"]); et = vo * (1 - D) / f * 1e6; dI = et / L; pk = io + dI / 2
    B = p["L"] * (pk * 1.25) / (p["N"] * p["Ae"])                      # uH A / mm2 = T; 25 % over the peak for the current limit
    if B > BSAT: return None
    h, I = harmonics(dI, D); F = np.exp(np.interp(np.log(h * f), np.log(FREQ), np.log(p["fac"]))); F = p["share"] * F + (1 - p["share"]) * (1 + K["endturn"] * (F - 1))
    pdc = io ** 2 * p["Rdc"]; pac = float((I ** 2 * F).sum() * p["Rdc"]); b = p["L"] * dI / 2 / (p["N"] * p["Ae"])
    if p["mat"] == "3C95" and f > 6e5 or p["mat"] == "3F36" and f > 1.5e6: return None                                     # outside the material's data
    pc = material(p["mat"], f, b) * tri(D, slope(p["mat"], f)) * p["Ve"] * 1e-6 * K["core_planar"]
    P = pdc + pac + pc; dT = P * rth(p["w"], p["d"])
    if dT > TMAX: return None
    return dict(P=P, dc=pdc, ac=pac, core=pc, dT=dT, dI=dI, L=L)


def all_planar():
    out = []
    for core, c in CORES.items():
        for mat, m in c["mat"].items():
            for st in STACKS:
                for per in (1, 2, 3):
                    for pat in patterns(st, per):
                        for g in ([m["gap"]] if "AL_fixed" in m else [.05, .075, .1, .127, .2, .25, .35, .5, .75, 1.0]): out.append(planar(core, mat, st, per, pat, g))
    return out


# ---- bought
IH = np.array([[float(x) for x in r[1:]] for r in csv.reader(open(H + "/ihlp_loss.csv")) if not r[0].startswith("#")]).T
_A = np.c_[np.ones(IH.shape[1]), np.log(IH[1]), np.log(IH[0])]
FC = np.linalg.lstsq(_A, np.log(IH[4] / IH[3] ** 2.118), rcond=None)[0]; FK = np.linalg.lstsq(_A, np.log(IH[5]), rcond=None)[0]
MAKERS = "Sunlord|cjiang|TDK|Coilcraft|Chilisin|Wurth|BOURNS|Sumida|Murata|Vishay|Taiyo|TAI-TECH|Sunltech|ABC|Pulse"
IMP = {"0603": (1.6, .8), "0805": (2, 1.25), "0806": (2, 1.6), "1008": (2.5, 2), "1210": (3.2, 2.5), "1812": (4.5, 3.2), "2525": (6.9, 6.5), "2020": (5.5, 5.2)}
SER = [("SER2915L-152", 1.5, 1.5, 100), ("SER2915L-222", 2.2, 1.5, 84), ("SER2915L-332", 3.3, 1.5, 54), ("SER2915H-332", 3.3, 1.86, 66.9), ("SER2915L-472", 4.7, 1.5, 36.9), ("SER2915H-472", 4.7, 1.86, 48), ("SER2918H-472", 4.7, 2.6, 61.2),
       ("SER2915L-682", 6.8, 1.5, 26), ("SER2915H-682", 6.8, 1.86, 34.5), ("SER2918H-682", 6.8, 2.6, 45), ("SER2915L-103", 10, 1.5, 16.2), ("SER2915H-103", 10, 1.86, 21.5), ("SER2918H-103", 10, 2.6, 31.2), ("SER2915H-153", 15, 1.86, 14), ("SER2918H-153", 15, 2.6, 21.2), ("SER2918H-223", 22, 2.6, 14)]


def num(s, unit):
    m = re.match(r"^([\d.]+)\s*([munµkM]?)" + unit + "$", s or ""); return float(m[1]) * {"": 1, "m": 1e-3, "u": 1e-6, "µ": 1e-6, "n": 1e-9, "k": 1e3, "M": 1e6}[m[2]] if m else None


def height(mpn, w, d):
    """mm, from the size code in the part number (0630 = 6 x 6 x 3.0, 252012 = 2.5 x 2.0 x 1.2); None when it can't be read"""
    for m in re.finditer(r"(?<!\d)(\d{2})(\d{2})(\d{2})(?!\d)", mpn):
        a, b, h = int(m[1]) / 10, int(m[2]) / 10, int(m[3]) / 10
        if abs(max(a, b) - max(w, d)) < .8 and .5 <= h <= 6: return h
    for m in re.finditer(r"(?<!\d)(\d{2})(\d{2})(?!\d)", mpn):
        h = int(m[2]) / 10; h = float(m[2]) if h < .16 * min(w, d) else h      # 1365 = 6.5 mm but 1210 and 1206 = 10 and 6 mm
        for a in (int(m[1]), int(m[1]) / 10):
            if abs(a - min(w, d)) < 1.3 and .5 <= h <= 15 and h < 1.1 * max(w, d): return h
    m = re.search(r"IHLP-?(\d{4})(\w\w)", mpn)
    return {"AH": 1.8, "BZ": 2, "AB": 1.2, "CZ": 3, "DZ": 4, "CE": 3.5, "EZ": 5, "FD": 6.4, "GZ": 7, "MZ": 13}.get(m[2]) if m else None


def catalogue(db=os.path.expanduser("~/.cache/pcb-sourcing/parts.db"), stock=100):
    out = []
    for lcsc, mpn, maker, pkg, st, usd, at, sub in sqlite3.connect(db).execute("select lcsc,mpn,maker,pkg,stock,price,attrs,subcat from parts where subcat in ('Power Inductors','Molding Power Inductors') and stock>=?", (stock,)):
        if not re.search(MAKERS, maker) or not usd: continue
        a = dict(json.loads(at)); L = num(a.get("Inductance"), "H"); R = num(a.get("DC Resistance(DCR)"), "Ω"); Is = num(a.get("Current - Saturation(Isat)") or a.get("Current - Saturation (Isat)"), "A"); Ir = num(a.get("Current Rating"), "A")
        m = re.search(r"([\d.]+)x([\d.]+)", pkg); wd = (float(m[1]), float(m[2])) if m else IMP.get(pkg)
        if not (L and R and Is and wd) or not 5e-8 < L < 1e-4: continue
        h = height(mpn, *wd); fer = "erri" in a.get("Magnetic Core", "") or not (sub.startswith("Mold") or "olded" in a.get("Type", "") or "Metal" in a.get("Magnetic Core", "") or re.match("IHLP|XAL|XGL|XFL|XEL|FXL|SPM|WHC|MWSA|MHCC|SWPA0", mpn))
        out.append(dict(kind="bought", mpn=mpn, lcsc=lcsc, maker=maker.split()[0], L=L * 1e6, Rdc=R * 1.2, Isat=Is, Irms=Ir, w=wd[0], d=wd[1], h=h, area=wd[0] * wd[1] / 100, usd=usd, ferrite=fer, stock=st))
    for n, L, r, Is in SER: out.append(dict(kind="bought", mpn=n, lcsc="", maker="Coilcraft", L=L, Rdc=r * 1.2e-3, Isat=Is, Irms=30, w=29.2, d=28.6, h=15.4 if "15" in n[:7] else 18.4, area=8.35, usd=3.11, ferrite=True, stock=0))
    for n, L, r, Is, w, h in (("IHLP6767GZ 0.47", .47, .84, 123, 17.2, 7), ("IHLP6767GZ 1.0", 1, 1.28, 73, 17.2, 7), ("IHLP6767GZ 2.2", 2.2, 2.4, 62, 17.2, 7), ("IHLP6767GZ 4.7", 4.7, 4.84, 41, 17.2, 7), ("IHLP6767GZ 10", 10, 11.05, 25, 17.2, 7),
                              ("IHLP8787MZ 1.0", 1, .82, 71, 22, 13), ("IHLP8787MZ 2.2", 2.2, 1.23, 48, 22, 13), ("IHLP8787MZ 4.7", 4.7, 1.69, 37, 22, 13), ("IHLP8787MZ 10", 10, 4.04, 28, 22, 13)):       # Vishay's table; price not read
        out.append(dict(kind="bought", mpn=n, lcsc="", maker="Vishay", L=L, Rdc=r * 1.22e-3, Isat=Is, Irms=None, w=w, d=w, h=h, area=w * w / 100, usd=None, ferrite=False, stock=0))
    # a listing whose copper is implausibly good for its body is a typing mistake or a different test: drop the best 1 % on L / (R * volume^(5/3)) and on L Isat^2 / volume
    v = np.array([p["area"] * 100 * (p["h"] or .45 * min(p["w"], p["d"])) for p in out]); q1 = np.array([p["L"] / p["Rdc"] for p in out]) / v ** (5 / 3); q2 = np.array([p["L"] * p["Isat"] ** 2 for p in out]) / v
    keep = (q1 < np.quantile(q1, .99)) & (q2 < np.quantile(q2, .99))
    for p, x in zip(out, v): p["vol"] = x
    out = [dict(p, n=1) for p, k in zip(out, keep) if k]
    return out + [dict(p, n=2, area=2 * p["area"], usd=p["usd"] and 2 * p["usd"], mpn="2x " + p["mpn"]) for p in out if p["area"] > .3]      # two in parallel, each with half the current


def run_bought(p, vin, vo, io, f):
    if p.get("n", 1) == 2:
        r = run_bought(dict(p, n=1), vin, vo, io / 2, f); return r and dict(r, **{k: 2 * r[k] for k in ("P", "dc", "ac", "core", "dI")}, L=r["L"] / 2)
    D = vo / vin; et = vo * (1 - D) / f * 1e6; dI = et / p["L"]; pk = io + dI / 2
    if pk * 1.25 > p["Isat"]: return None
    lx, lv = np.log(p["L"]), np.log(p["vol"]); k1 = np.exp(FK[0] + FK[1] * lx + FK[2] * lv)
    pdc = io ** 2 * p["Rdc"]; pac = k1 * dI ** 2 * np.sqrt(f) * p["Rdc"] * K["ac_bought"]
    if p["ferrite"]:                                                                    # flux from the ripple's share of the saturation current, half the body is ferrite, 3C95-class loss x1.5
        pc = material("3C95", f, .35 * dI / 2 / p["Isat"]) * 1.5 * tri(D, 1.45) * p["vol"] * .5e-6
    else: fe = .1789 * f / (D * (1 - D)); pc = np.exp(FC[0] + FC[1] * lx + FC[2] * lv) * fe ** .188 * (et * 100) ** 2.118 * f * 1e-14
    pc *= K["core_bought"]; P = pdc + pac + pc; dT = P * rth(p["w"], p["d"])
    if dT > TMAX: return None
    return dict(P=P, dc=pdc, ac=pac, core=pc, dT=dT, dI=dI, L=p["L"])

"""sizing.py: steady-state stresses, magnetics and losses of acdc1k over the output envelope. Closed-form sums; psfb.cir / psfb.c check them.
Marks: DS = maker's data sheet, JLC = parts-table figure, ASSUMED = not looked up; see README 'Open'."""
import json, math, os
pi = math.pi
VBUS, FS, FPFC = 390.0, 150e3, 65e3
NP, NS = 8, 10; n = NS / NP
# board-copper transformer (planar_xfmr.py) on TDK ELP64/10/50 + I64/5/50 N87: Ae 519 mm2, 23 W max at 100 kHz 200 mT 100 C (DS); 3.7 W at 100 mT (like grade 3C94, DS) gives the exponent
X = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "planar_xfmr.json")))
AE, P200, BEXP, FEXP = 519e-6, 23.0, 2.6, 1.4        # frequency exponent ASSUMED
LSER, RSER = 4.0e-6, 0.012                   # series inductor, 4 turns of board copper on E32/6/20 + plate, 3C95: keeps leg A switching softly and slows the rectifier edges
RP, RS, LLK, LM = X["Rp"] + RSER, X["Rs"], X["Llk"] + 0.05e-6 + LSER, NP ** 2 * 14000e-9 * 0.75   # 0.05 uH of tracks ASSUMED
RDS = 0.060                                   # C3M0045065D hot, JLC lists 60 mohm max; 
EOSS, QG = 12e-6, 63e-9                       # half of C V^2 with 160 pF, as in psfb_wave.py, ASSUMED; Qg JLC
CLAMP = lambda vo, par: 10 - 0.027 * vo if par else 8 - 0.0186 * (vo - 185)   # both clamps, 20 k each, fitted to psfb_wave.py
QC = 100e-9                                   # rectifier capacitive charge, ASSUMED
class Tor:                                    # bought choke, Wuerth 760801403: 355 uH, 35 mohm max, -30 % at 23 A (DS). Curve shape and core loss ASSUMED
    L0, RDC = 355e-6, 0.035 * 1.25            # copper at 80 C
    @classmethod
    def L(c, I): return c.L0 / (1 + (I / 23) ** 1.8 * 0.43)
    # core loss: T37 class powder core, about 9 cm3 and 40 turns on 1 cm2 (ASSUMED), Kool Mu 60u law
    @classmethod
    def core(c, L, dI, f):
        b = L * dI / 2 / (40 * 1.0e-4); return 44.3 * b ** 1.988 * (f / 1e3) ** 1.541 * 1e3 * 9e-6, b
RLO = RPFC = Tor.RDC

VSPLIT = 180.0                                # output voltage where the range switch moves the two half windings from parallel to series
VF8 = lambda i: 0.85 + 0.055 * i              # IDH08G65C6 hot, ASSUMED from 1.25 V at 8 A (25 C)
def dcdc(vo, io, vbus=VBUS):
    par = vo < VSPLIT; k = 2 if par else 1; n = NS / NP / k   # two 5-turn half windings, each with its own 650 V bridge
    ib = io / k; vf = (2 if not par else 1) * VF8(ib) + RDS * ib * .5   # half of the drop round the loop
    vs = vbus * n
    d = (vo + 2 * vf + io * RLO) / (vs - n * io * n * 2 * RDS)
    lo = Tor.L(io); dI = vs * d * (1 - d) / (lo * 2 * FS)
    im = vbus * d / (LM * 4 * FS)
    ipk = n * (io + dI / 2) + im
    irms_p = n * math.sqrt(io ** 2 + dI ** 2 / 12)                # circulates in the freewheel too
    dloss = 2 * LLK * 2 * n * io / (vbus / (2 * FS)) / 2          # duty lost to leakage, one commutation per half cycle
    bpk = vbus * d / (4 * FS * NP * AE)
    p = {}
    p["fet_cond"] = 2 * RDS * irms_p ** 2
    e_avail = 0.5 * LLK * (n * max(io - dI / 2, 0)) ** 2
    short = max(0, 1 - e_avail / (2 * EOSS))
    p["fet_switch"] = 2 * 4 * EOSS / 2 * 2 * FS * short / 2 + 0.5 * vbus * ipk * 12e-9 * 2 * FS * 1.0   # lagging leg partly hard; turn-off overlap 12 ns ASSUMED
    p["Lser_core"] = 2.0 * (ipk * LSER / (4 * 129e-6) / 0.1) ** 2.6            # 5.4 cm3 of 3C95, 100 mT, 150 kHz: about 2 W, ASSUMED from the 100 kHz figure
    p["gate"] = 4 * QG * 15 * FS
    p["xfmr_cu"] = RP * irms_p ** 2 + RS * (irms_p / n / k) ** 2
    p["xfmr_core"] = P200 * (bpk / 0.2) ** BEXP * (FS / 100e3) ** FEXP
    p["rect"] = 2 * vf * io
    p["clamp_ring"] = CLAMP(vo, par)
    core, bl = Tor.core(lo, dI, 2 * FS); p["Lo"] = RLO * (io ** 2 + dI ** 2 / 12) + core
    p["shunt"] = 0.004 * io ** 2; p["bleed"] = vo ** 2 / 100e3
    return dict(vo=vo, io=io, d=round(d, 3), d_lost=round(dloss, 3), ipk=round(ipk, 2), irms_p=round(irms_p, 2), dI=round(dI, 2), Lo_uH=round(lo * 1e6), bpk_mT=round(bpk * 1e3), pout=vo * io, loss={k: round(v, 2) for k, v in p.items()}, total=round(sum(p.values()), 1))

def pfc(pout, vac):
    eta = 0.965
    iin = pout / eta / vac / 0.99; ip = iin * math.sqrt(2); vp = vac * math.sqrt(2)
    L = Tor.L(ip); d = 1 - vp / VBUS; dI = VBUS * d * (1 - d) / (L * FPFC)
    isw = iin * math.sqrt(1 - 8 * vp / (3 * pi * VBUS)); idc = pout / VBUS
    core, b = Tor.core(L, dI * 0.8, FPFC)
    p = dict(bridge=2 * 0.038 * iin ** 2 + 0.3, L=RPFC * iin ** 2 + core, fet_cond=RDS * isw ** 2,
             fet_switch=FPFC * (0.5 * VBUS * iin * 0.9 * 30e-9 + EOSS + 0.5 * 30e-9 * VBUS), diode=1.5 * idc, sense=0.015 * iin ** 2,
             emi=2 * 2 * 8.5e-3 * iin ** 2 + 0.02 * iin ** 2, ntc_relay=0.005 * iin ** 2)
    return dict(vac=vac, iin=round(iin, 2), ipk=round(ip + dI / 2, 1), L_uH=round(L * 1e6), dI=round(dI, 1), loss={k: round(v, 2) for k, v in p.items()}, total=round(sum(p.values()), 1))

if __name__ == "__main__":
    print("transformer %d:%d  Rp %.0f mohm Rs %.0f mohm  Lm %.2f mH" % (NP, NS, RP * 1e3, RS * 1e3, LM * 1e3)); out = []
    for vo, io in ((5, 10), (50, 10), (100, 10), (150, 6.667), (179, 5.587), (200, 5), (300, 3.333), (400, 2.5), (400, .25)):
        r = dcdc(vo, io); out.append(r); print(r)
        q = pfc(r["pout"] + r["total"] + 6, 120); q8 = pfc(r["pout"] + r["total"] + 6, 108)
        print("    PFC 120 V:", q["iin"], "A", q["total"], "W   108 V:", q8["iin"], "A pk", q8["ipk"], q8["total"], "W   overall eff %.1f %%" % (100 * r["pout"] / (r["pout"] + r["total"] + 6 + q["total"])))
        r["pfc120"], r["pfc108"] = q, q8
    print(q8 if 0 else out[2]["pfc108"])
    print("max output at bus 375 V, D 0.92: %.0f V" % (375 * n * (0.92 - 2 * LLK * 2 * n * 2.5 * 2 * FS / 375 / 2) - 4 * VF8(2.5)))
    json.dump(out, open("sizing.json", "w"), indent=1)

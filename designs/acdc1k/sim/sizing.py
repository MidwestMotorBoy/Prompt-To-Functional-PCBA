"""sizing.py: steady-state stresses, magnetics and losses of acdc1k over the output envelope. Closed-form sums; psfb.cir / psfb.c check them.
Marks: DS = maker's data sheet, JLC = parts-table figure, ASSUMED = not looked up; see README 'Open'."""
import json, math
pi = math.pi
VBUS, FS, FPFC = 390.0, 100e3, 65e3
NP, NS = 24, 30; n = NS / NP
# ferrite ETD49 3C95: Ae, Ve (DS, Ferroxcube ETD49); 14.4 W max at 100 kHz 200 mT 100 C (DS). Exponent 2.5 ASSUMED
AE, VE, P200, BEXP = 211e-6, 24e-6, 14.4, 2.5
LN = 0.085                                    # mean turn (DS coil former)
RHO = 2.3e-8                                  # copper, 100 C
AP, AS = 150 * pi * 0.05e-3 ** 2, 150 * pi * 0.05e-3 ** 2   # 150 x 0.1 mm litz each side
FR = 1.15                                     # litz AC factor at 100 kHz, 0.1 mm strands, ASSUMED
RP, RS = NP * LN * RHO / AP * FR, NS * LN * RHO / AS * FR
# leakage of a plain primary | secondary winding: mu0 N^2 lN / width * (sum of heights / 3 + barrier); no interleaving, so 10 uH comes free
LLK, LM = 10e-6, NP ** 2 * 5140e-9 * 0.75
RDS = 0.060                                   # C3M0045065D hot, JLC lists 60 mohm max; 
EOSS, QG = 15e-6 * 0.7, 63e-9                 # Eoss at 400 V ASSUMED ~10 uJ; Qg JLC
VF20 = lambda i: 0.95 + 0.035 * i             # 1200 V 20 A SiC hot, ASSUMED from 1.5 V at 20 A (25 C)
QC = 100e-9                                   # rectifier capacitive charge, ASSUMED
class Tor:                                    # Magnetics 0077439A7, Kool Mu 60u (DS: AL 135 nH, Ae 199, le 107.4, Ve 21.3 cm3)
    AL, AE, LE, VE = 135e-9, 199e-6, 0.1074, 21.3e-6
    @staticmethod
    def mu(h_oe): return 1 / (1 + (h_oe / 76) ** 1.8)          # ASSUMED fit: 80 % at 35 Oe, 50 % at 76 Oe
    @classmethod
    def L(c, N, I, stack=1): return stack * c.AL * N * N * c.mu(N * I / c.LE / 79.577)
    @classmethod
    def core(c, L, dI, N, f, stack=1):
        b = L * dI / 2 / (N * c.AE * stack); return 44.3 * b ** 1.988 * (f / 1e3) ** 1.541 * 1e3 * c.VE * stack, b   # fit: Magnetics catalogue example, 60u
NLO, NPFC = 50, 42
RLO = NLO * 0.075 * RHO / 1.5e-6 * 1.1; RPFC = NPFC * 0.118 * RHO / 2.5e-6 * 1.1

def dcdc(vo, io, vbus=VBUS):
    ilo = io; vf = VF20(io)
    vs = vbus * n
    d = (vo + 2 * vf + io * RLO) / (vs - n * io * n * 2 * RDS)
    lo = Tor.L(NLO, io); dI = vs * d * (1 - d) / (lo * 2 * FS)
    im = vbus * d / (LM * 4 * FS)
    ipk = n * (io + dI / 2) + im
    irms_p = n * math.sqrt(io ** 2 + dI ** 2 / 12)                # circulates in the freewheel too
    dloss = 2 * LLK * 2 * n * io / (vbus / (2 * FS)) / 2          # duty lost to leakage, one commutation per half cycle
    bpk = vbus * d / (4 * FS * NP * AE)
    p = {}
    p["fet_cond"] = 2 * RDS * irms_p ** 2
    e_avail = 0.5 * LLK * (n * max(io - dI / 2, 0)) ** 2 + 0.5 * LM * im ** 2 * 0
    short = max(0, 1 - e_avail / (2 * EOSS))
    p["fet_switch"] = 2 * 2 * EOSS * FS * short + 0.5 * vbus * ipk * 12e-9 * 2 * FS * 1.0   # lagging leg partly hard; turn-off overlap 12 ns ASSUMED
    p["gate"] = 4 * QG * 15 * FS
    p["xfmr_cu"] = RP * irms_p ** 2 + RS * (irms_p / n) ** 2
    p["xfmr_core"] = P200 * (bpk / 0.2) ** BEXP
    p["rect"] = 2 * vf * io
    vcl = 700.0
    p["clamp_ring"] = 40e3 * ((min(930, 640 + 0.75 * vo) - vo) / 40e3) ** 2 * (vo > 50) + 3.5 * (vo <= 50)   # fit to psfb_wave.py, 40 k clamp resistor
    core, bl = Tor.core(lo, dI, NLO, 2 * FS); p["Lo"] = RLO * (io ** 2 + dI ** 2 / 12) + core
    p["shunt"] = 0.004 * io ** 2; p["bleed"] = vo ** 2 / 100e3
    return dict(vo=vo, io=io, d=round(d, 3), d_lost=round(dloss, 3), ipk=round(ipk, 2), irms_p=round(irms_p, 2), dI=round(dI, 2), Lo_uH=round(lo * 1e6), bpk_mT=round(bpk * 1e3), pout=vo * io, loss={k: round(v, 2) for k, v in p.items()}, total=round(sum(p.values()), 1))

def pfc(pout, vac):
    eta = 0.965
    iin = pout / eta / vac / 0.99; ip = iin * math.sqrt(2); vp = vac * math.sqrt(2)
    L = Tor.L(NPFC, ip, 2); d = 1 - vp / VBUS; dI = VBUS * d * (1 - d) / (L * FPFC)
    isw = iin * math.sqrt(1 - 8 * vp / (3 * pi * VBUS)); idc = pout / VBUS
    core, b = Tor.core(L, dI * 0.8, NPFC, FPFC, 2)
    p = dict(bridge=2 * 0.9 * iin * 0.9, L=RPFC * iin ** 2 + core, fet_cond=RDS * isw ** 2,
             fet_switch=FPFC * (0.5 * VBUS * iin * 0.9 * 30e-9 + EOSS + 0.5 * 30e-9 * VBUS), diode=1.5 * idc, sense=0.015 * iin ** 2,
             emi=2 * 2 * 8.5e-3 * iin ** 2 + 0.02 * iin ** 2, ntc_relay=0.005 * iin ** 2)
    return dict(vac=vac, iin=round(iin, 2), ipk=round(ip + dI / 2, 1), L_uH=round(L * 1e6), dI=round(dI, 1), loss={k: round(v, 2) for k, v in p.items()}, total=round(sum(p.values()), 1))

if __name__ == "__main__":
    print("transformer %d:%d  Rp %.0f mohm Rs %.0f mohm  Lm %.2f mH" % (NP, NS, RP * 1e3, RS * 1e3, LM * 1e3)); out = []
    for vo, io in ((5, 10), (50, 10), (100, 10), (150, 6.667), (200, 5), (300, 3.333), (400, 2.5), (400, .25)):
        r = dcdc(vo, io); out.append(r); print(r)
        q = pfc(r["pout"] + r["total"] + 6, 120); q8 = pfc(r["pout"] + r["total"] + 6, 108)
        print("    PFC 120 V:", q["iin"], "A", q["total"], "W   108 V:", q8["iin"], "A pk", q8["ipk"], q8["total"], "W   overall eff %.1f %%" % (100 * r["pout"] / (r["pout"] + r["total"] + 6 + q["total"])))
        r["pfc120"], r["pfc108"] = q, q8
    print(q8 if 0 else out[2]["pfc108"])
    print("max output at bus 375 V, D 0.92: %.0f V" % (375 * n * (0.92 - 2 * LLK * 2 * n * 2.5 * 2 * FS / 375 / 2) - 2 * VF20(2.5)))
    json.dump(out, open("sizing.json", "w"), indent=1)

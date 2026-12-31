"""operating.py: closed-loop operating points of the LLC, where every watt goes, load step, start-up. Writes operating.json.
Copper loss uses the 3-winding impedance of the core window at each harmonic (tools/planar/window.py), scaled to the solved DC resistance."""
import json, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "../../../tools/planar")]
from loop import sim, EXE
import subprocess
from winding6 import core, parts, resistance, frame
from window import mesh, admittance, windings
KEY, SP, CU, UP = "E22/PLT22-3C95", 0.127, (.07,) * 6, 80.0
F1, FQ, QG = dict(ron=7.0e-3, k=1.5), 1, None
c = dict(core(KEY), spacer=SP, gap=0)

def stack(total=1.6, cu=CU, d=(.12, .5, .12, .5, .12)):
    """copper positions from the plate's face, board held up against the E half (0.03 mm of mask between)"""
    s = (total - sum(cu)) / sum(d); z = c["window_h"] + SP - .03; o = []
    for i, t in enumerate(cu): o.append((z - t, t)); z -= t + (d[i] * s if i < 5 else 0)
    return o

def windows():
    xi, _, xw = frame(c); xm = (xi + xw) / 2; st = stack(); lay = []; pi = []; k = {}
    for i, (z, t) in enumerate(st):
        if i in (0, 5): lay += [(z, t, xi, xm - .125), (z, t, xm + .125, xw)]; pi += [len(lay) - 2, len(lay) - 1]
        else: lay.append((z, t, xi, xw)); k[i] = len(lay) - 1
    T = (*mesh(c, lay, 0, 0, .025), [[[j] for j in pi], [[k[1]], [k[3]]], [[k[2]], [k[4]]]])
    L = (*mesh(c, [(z, t, xi, xw) for z, t in st], 0, 0, .025), [[[0, 1, 2], [3, 4, 5]]]); return T, L

class Z:
    """winding impedance at any frequency, interpolated between solved ones"""
    F = np.array([1., 5e4, 1.2e5, 2.2e5, 4e5, 8e5, 1.4e6])
    def __init__(s, w):
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(3) as p: s.z = np.array(list(p.map(lambda f: windings(admittance(w[0], w[1], f), w[2]).real, s.F)))
    def __call__(s, f): return np.array([[np.interp(f ** .5, s.F ** .5, s.z[:, i, j]) for j in range(s.z.shape[2])] for i in range(s.z.shape[1])])

def wave(vin, f, r):
    o = subprocess.run([EXE, "vin=%g" % vin, "f=%g" % f, "rload=%g" % r, "trace=1", "tm=%g" % (1 / f)], capture_output=True, text=True).stdout
    a = np.array([[float(x) for x in l.split()] for l in o.splitlines()]); return a[:, 2], a[:, 4]

def har(x, n=5): X = np.fft.rfft(x) / len(x); X[1:] *= 2; return X[:n + 1]

def pv(f, B):
    """3C95 at 100 C, typical: 290 kW/m3 at 100 kHz, 200 mT; exponents 1.45 and 2.6 are assumed, and the maker's limit is about twice typical"""
    return 290 * (f / 1e5) ** 1.45 * (B / .2) ** 2.6

def points():
    P = parts(core(KEY)); R = [resistance(P["T"], x, temp=UP) for x in (("1", "2"), ("3", "4"), ("4", "5"))] + [resistance(P["L"], ("1", "2"), temp=UP)]
    T, L = map(Z, windows()); Z0 = T(1.); Zl0 = L(1.)[0, 0]; sc = np.array(R[:3]) / np.diag(Z0); out = []
    for vin, io in ((42, 10), (48, 10), (56, 10), (48, 5), (48, 1), (56, 0.2)):
        s = sim(loop=1, vin=vin, iout=io, t=8e-3); f = s["fs"]; w = dict(vin=vin, iout=io, f_kHz=f / 1e3, vout=s["vo"], ripple_mVpp=s["ripple_mV"], Ipri_rms=s["irms"], Ipri_pk=s["ipk"], Isec_rms=s["isrms"], Cr_pk_V=[s["vcmin"], s["vcmax"]], zvs_leftover_V=s["hard_V"], turn_off_A=s["ioff"], Icer_rms=s["icer"], Ipoly_rms=s["ipoly"])
        i, j = wave(vin, f, 12 / io); A = [har(i), har(np.maximum(j, 0)), har(np.maximum(-j, 0))]; pc = 0
        for k in range(6):
            I = np.array([A[0][k] if k else 0, -A[1][k], A[2][k]]); z = T(max(1., k * f)) * np.sqrt(np.outer(sc, sc)); pc += (1 if k == 0 else .5) * np.real(I.conj() @ z @ I)
        w["T_copper_W"] = pc; w["T_copper_dc_only_W"] = s["irms"] ** 2 * R[0] + s["isrms"] ** 2 / 2 * (R[1] + R[2])
        w["L_copper_W"] = sum(.5 * abs(A[0][k]) ** 2 * L(k * f)[0, 0] for k in range(1, 6)) * R[3] / Zl0
        Bt = s["impk"] * 7.0e-6 / 4 / (c["Ae"] * 1e-6); Bl = s["ipk"] * 1.81e-6 / 2 / (c["Ae"] * 1e-6); w["B_T_mT"], w["B_L_mT"] = Bt * 1e3, Bl * 1e3
        w["T_core_W"], w["L_core_W"] = (pv(f, b) * c["Ve"] * 1e-6 for b in (Bt, Bl))
        w["Q_pri_W_each"] = s["irms"] ** 2 / 2 * 7e-3 * 1.5 + s["ioff"] * vin * 6e-9 * f / 2 + 38e-9 * 12 * f / 2     # conduction hot, 6 ns turn-off overlap (a guess), part of the gate drive
        w["Q_sr_W_each"] = s["isrms"] ** 2 / 2 * 2.6e-3 * 1.4 + 0.8 * 0.3 * io * 175e-9 * f * 2                          # conduction, body diode for 155 ns at turn-on and ~20 ns at the end
        w["gate_pri_W"], w["gate_sr_W"] = 2 * 42e-9 * 12 * f, 2 * 50e-9 * 12 * f                                             # taken from the 12 V rails; ZVS makes the real figure a little lower
        w["other_W"] = 0.25 + w["gate_pri_W"] / .85 - 38e-9 * 12 * f + w["gate_sr_W"] + s["irms"] ** 2 * 1e-3 + 2 * 1e-9 * 24 ** 2 * f + s["isrms"] ** 2 * .8e-3 + io ** 2 * 1e-3      # control and bias, gate drive outside the FETs, resonant capacitors, snubbers, board copper
        w["loss_W"] = pc + w["L_copper_W"] + w["T_core_W"] + w["L_core_W"] + 2 * w["Q_pri_W_each"] + 2 * w["Q_sr_W_each"] + w["other_W"]; po = 12.05 * io; w["eff"] = po / (po + w["loss_W"])
        out.append(w); print({k: (np.round(v, 2).tolist()) for k, v in w.items()}, flush=True)
    return dict(R_80C_mohm=dict(zip(("primary", "sec1", "sec2", "inductor"), [r * 1e3 for r in R])), points=out)

if __name__ == "__main__":
    o = points(); s = {}
    for v in (42, 48, 56):
        a = sim(loop=1, vin=v, iout=5, i2=10, t=12e-3, t2=8e-3, t3=12e-3, tm=4e-3); b = sim(loop=1, vin=v, iout=10, i2=5, t=12e-3, t2=8e-3, t3=12e-3, tm=4e-3); s[v] = dict(step_5_to_10A_total_mVpp=a["ripple_mV"], step_10_to_5A_total_mVpp=b["ripple_mV"])
    o["load_step"] = s; print(s); json.dump(o, open(os.path.join(H, "operating.json"), "w"), indent=1, default=float)

"""planar_xfmr.py: the board-copper transformer. 8 primary turns on L1 L2 L7 L8, 10 secondary turns buried on L3 to L6, TDK ELP64/10/50 + I64/5/50 N87.
Solves the cross-section inside the core (tools/planar/window.py, 2-D finite elements) for AC resistance and leakage and adds the end turns by length.
usage: PYTHONPATH=<folder of window.py> python3 planar_xfmr.py [frequency]"""
import sys, json, numpy as np, window as w
CORE = dict(leg=10.2, inner=53.8, outer=64.0, window_h=5.1, back=5.1, plate=5.1, gap=0.0)
CU, PP, BAR, MID = .07, .2, .45, .2                     # 2 oz everywhere; prepreg in a pair; barrier L2-L3 and L6-L7 (needs 0.4 mm); L4-L5
PX, SX, PG, SG = (5.8, 25.8), (7.5, 24.1), .4, .4       # copper from/to (mm from the centre), gap between turns
P_IN, S_IN, P_OUT, S_OUT = 101.6, 101.6, 75.0, 130.0    # mm of one turn inside the core and outside it (secondary passes round its inner vias, 8 mm clear of the primary)
def layers(z0=1.2):
    z = [z0]
    for d in (PP, BAR, PP, MID, PP, BAR, PP): z.append(z[-1] + CU + d)
    n = [2, 2, 3, 2, 2, 3, 2, 2]; L, P, S = [], [], []
    for k in range(8):
        pri = k in (0, 1, 6, 7); (a, b), g = (PX, PG) if pri else (SX, SG); t = (b - a - g * (n[k] - 1)) / n[k]
        for i in range(n[k]): (P if pri else S).append([len(L)]); L.append((z[k], CU, a + i * (t + g), a + i * (t + g) + t))
    return L, P, S, z[-1] + CU - z0
if __name__ == "__main__":
    f0 = float(sys.argv[1]) if len(sys.argv) > 1 else 150e3; L, P, S, th = layers(); m, r = w.mesh(CORE, L, 0, 0, .06)
    out = {}
    for f in (f0, 3 * f0):
        Z = w.windings(w.admittance(m, r, f), [P, S]); n = 10 / 8
        zl = Z[0, 0] - Z[0, 1] / 1 * Z[1, 0] / Z[1, 1]                 # secondary shorted: leakage and load loss, per metre of half window
        # load current split: Ip = 1, Is = -1/n
        i = np.array([1, -1 / n]); u = Z @ i; out[f] = (abs(i[0]) * u[0].real, (i[1] * u[1]).real * n * n, zl.imag / (2 * np.pi * f))
    rho = 1 / w.SIG
    for f, (rp, rs, l) in out.items(): print("%7.0f Hz  Rp %.1f  Rs %.1f mohm/m  leakage %.3f uH/m (to the primary)" % (f, rp * 1e3, rs * 1e3, l * 1e6))
    rp0, rs0 = sum(rho / (L[t[0]][3] - L[t[0]][2]) / CU * 1e6 for t in P), sum(rho / (L[t[0]][3] - L[t[0]][2]) / CU * 1e6 for t in S)
    # the split between the windings shifts with the magnetising current, so one factor for both, from the total loss
    a = out[f0]; Fp = Fs = (a[0] + a[1] / n ** 2) / (rp0 + rs0 / n ** 2)
    Rp, Rs = Fp * rp0 * (P_IN + P_OUT) / 1e3, Fs * rs0 * (S_IN + S_OUT) / 1e3; Lk = a[2] * (P_IN + (P_OUT + S_OUT) / 2) / 1e3
    print("board %.2f mm; DC %.0f %.0f mohm/m; AC factors %.2f %.2f; Rp %.1f mohm Rs %.1f mohm (80 C); leakage %.2f uH; loss at 12.5 / 10 A rms %.1f W" % (th, rp0 * 1e3, rs0 * 1e3, Fp, Fs, Rp * 1e3, Rs * 1e3, Lk * 1e6, Rp * 12.5 ** 2 + Rs * 100))
    json.dump(dict(f=f0, Rp=round(Rp, 5), Rs=round(Rs, 5), Llk=round(Lk, 9), Fp=round(Fp, 3), Fs=round(Fs, 3), board_mm=round(th, 2)), open("planar_xfmr.json", "w"), indent=1)

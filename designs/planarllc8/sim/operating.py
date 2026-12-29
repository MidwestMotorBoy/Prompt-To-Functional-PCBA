"""operating.py: closed-loop operating points of the LLC, where every watt goes, load steps. Writes operating.json. About a minute.
Copper loss: the 3-winding impedance of the core window at each harmonic (tools/planar/window.py), scaled to the solved DC resistance of the drawn copper.
python3 operating.py reference: the same sums for designs/planarllc (6 layers, E22), so that both boards are judged by one loss model."""
import json, os, sys, subprocess, logging
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..")]; logging.disable(logging.WARNING)
import windings as D
from loop import sim, EXE
from window import mesh, admittance, windings
CU, UP = .07, 80.0
LEAK = 114.5      # nH, primary with either secondary shorted, from the same solve
TANK = dict(lm=11.2e-6, lr=1.81e-6, cr=0.6e-6)      # overwritten from the drawn copper below
_d = {p["part"]: p for p in json.load(open(os.path.join(H, "../layout/drawn.json")))}      # tools/planar/drawn.sh: the finished copper, terminals and barrels included
TANK.update(lm=_d["T1"]["L_uH"][0][0] * 1e-6, lr=(_d["L1"]["L_uH"][0][0] + LEAK * 1e-3) * 1e-6)
CTRL = dict(r2=2200, r1=620, css=470e-9, rse=620, r11=13e3, cb=940e-6, rcb=.009)
RON, QGP, QGS = (7.0e-3, 2.6e-3), (38e-9, 42e-9), 50e-9
film = lambda c: D.SPACER["T" if c is D.CT else "L"]
cores = lambda c: dict(c, spacer=film(c), gap=0)

def stack(c, total=1.6, n=8):
    """copper positions from the plate's face, board held up against the E half (0.03 mm of mask between)"""
    d = (total - n * CU) / (n - 1); z = c["window_h"] + film(c) - .03; return [(z - CU - i * (CU + d), CU) for i in range(n)]

def conductors(what):
    """copper rectangles and, per winding, its turns as lists of rectangles in parallel. Layer 1 first."""
    c = D.CT if what == "T" else D.CL; xi, _, xw = D.W.frame(c); xm = (xi + xw) / 2; lay, w = [], []
    if what == "L": return c, [(z, t, xi, xw) for z, t in stack(c)], [[[0, 3, 4, 7], [1, 2, 5, 6]]]
    ix = {}
    for i, (z, t) in enumerate(stack(c)):
        if i in (0, 3, 4, 7): ix[i] = (len(lay), len(lay) + 1); lay += [(z, t, xi, xm - .125), (z, t, xm + .125, xw)]
        else: ix[i] = len(lay); lay.append((z, t, xi, xw))
    return c, lay, [[[ix[0][0], ix[7][0]], [ix[0][1], ix[7][1]], [ix[3][0], ix[4][0]], [ix[3][1], ix[4][1]]], [[ix[1]], [ix[5]]], [[ix[2]], [ix[6]]]]

F = np.array([1., 5e4, 1.2e5, 2.4e5, 5e5, 1e6])
def solve(a):
    logging.disable(logging.WARNING); w, f = a; c, lay, g = conductors(w); m, r = mesh(cores(c), lay, 0, 0, .04); return windings(admittance(m, r, f), g).real

class Z:
    """winding resistance matrix at any frequency; dc = solved ohms of the drawn windings"""
    def __init__(s, z, dc): s.z = np.array(z); s.sc = np.sqrt(np.array(dc) / np.diag(s.z[0]))
    def __call__(s, f): f = min(max(f, 1.), F[-1]); n = s.z.shape[1]; return np.array([[np.interp(f ** .5, F ** .5, s.z[:, i, j]) for j in range(n)] for i in range(n)]) * np.outer(s.sc, s.sc)

def wave(vin, f, r, tank):
    o = subprocess.run([EXE, "vin=%g" % vin, "f=%g" % f, "rload=%g" % r, "trace=1", "tm=%g" % (1 / f)] + ["%s=%g" % x for x in tank.items()], capture_output=True, text=True).stdout
    a = np.array([[float(x) for x in l.split()] for l in o.splitlines()]); return a[:, 2], a[:, 4]

def har(x, n=9): X = np.fft.rfft(x) / len(x); X[1:] *= 2; return X[:n + 1]

def pv(f, B, T=80.):
    """3C95 typical, W/m3: Steinmetz fit to the maker's curves from the OpenMagnetics material table (PyOpenMagnetics 1.8.0). The maker's guaranteed limit is about 1.7 times its typical value."""
    k, a, b, c0, c1, c2 = (1.935966749676429, 1.477098155, 2.859039077, 1.260423264, .012140642, 6.894845618e-5) if f < 1.5e5 else (.0004165451876, 2.073549437, 2.364236079, 1.133721653, .00666521953, 5.265413676e-5)
    return k * f ** a * B ** b * (c0 - c1 * T + c2 * T * T)

def point(vin, io, T, L, tank, cores_, ctrl):
    s = sim(loop=1, vin=vin, iout=io, t=10e-3, **tank, **ctrl); f = s["fs"]; lm, lr = tank["lm"], cores_[2]; ct, cl = cores_[:2]
    w = dict(vin=vin, iout=io, f_kHz=f / 1e3, vout=s["vo"], ripple_mVpp=s["ripple_mV"], Ipri_rms=s["irms"], Ipri_pk=s["ipk"], Isec_rms=s["isrms"], Cr_pk_V=[s["vcmin"], s["vcmax"]], zvs_leftover_V=s["hard_V"], turn_off_A=s["ioff"], Icer_rms=s["icer"], Ipoly_rms=s["ipoly"])
    i, j = wave(vin, f, 12 / io, tank); A = [har(i), har(np.maximum(j, 0)), har(np.maximum(-j, 0))]; pc = 0
    for k in range(10): I = np.array([A[0][k] if k else 0, -A[1][k], A[2][k]]); pc += (1 if k == 0 else .5) * np.real(I.conj() @ T(k * f) @ I)
    R = np.diag(T(1.)); w["T_copper_W"] = pc; w["T_copper_dc_only_W"] = s["irms"] ** 2 * R[0] + s["isrms"] ** 2 / 2 * (R[1] + R[2]); w["L_copper_W"] = sum(.5 * abs(A[0][k]) ** 2 * L(k * f)[0, 0] for k in range(1, 10))
    Bt = s["impk"] * lm / 4 / (ct["Ae"] * 1e-6); Bl = s["ipk"] * lr / 2 / (cl["Ae"] * 1e-6); w["B_T_mT"], w["B_L_mT"] = Bt * 1e3, Bl * 1e3; w["T_core_W"], w["L_core_W"] = pv(f, Bt) * ct["Ve"] * 1e-9, pv(f, Bl) * cl["Ve"] * 1e-9
    w["Q_pri_W_each"] = s["irms"] ** 2 / 2 * RON[0] * 1.5 + s["ioff"] * vin * 6e-9 * f / 2 + QGP[0] * 12 * f / 2       # conduction hot, 6 ns turn-off overlap (a guess), part of the gate drive
    w["Q_sr_W_each"] = s["isrms"] ** 2 / 2 * RON[1] * 1.4 + 0.8 * 0.3 * io * 175e-9 * f * 2                                # conduction, body diode for 155 ns at turn-on and ~20 ns at the end
    w["gate_pri_W"], w["gate_sr_W"] = 2 * QGP[1] * 12 * f, 2 * QGS * 12 * f; w["bias_W"] = 0.25; w["Cr_W"] = s["irms"] ** 2 * 1e-3; w["snub_W"] = 2 * 1e-9 * 24 ** 2 * f; w["board_W"] = s["isrms"] ** 2 * .8e-3 + io ** 2 * 1e-3
    w["other_W"] = w["bias_W"] + w["gate_pri_W"] / .85 - QGP[0] * 12 * f + w["gate_sr_W"] + w["Cr_W"] + w["snub_W"] + w["board_W"]
    w["loss_W"] = pc + w["L_copper_W"] + w["T_core_W"] + w["L_core_W"] + 2 * w["Q_pri_W_each"] + 2 * w["Q_sr_W_each"] + w["other_W"]; po = 12.05 * io; w["eff"] = po / (po + w["loss_W"])
    w["eff_core_at_limit"] = po / (po + w["loss_W"] + .7 * (w["T_core_W"] + w["L_core_W"])); return w

POINTS = ((42, 10), (48, 10), (56, 10), (48, 5), (48, 2.5), (48, 1))
def table(o): return "\n".join("%g V %4g A  %3.0f kHz  loss %.2f W  eff %.2f %%  (core at maker's limit %.2f %%)  T cu %.2f core %.2f | L cu %.2f core %.2f | pri FETs %.2f | sec FETs %.2f | other %.2f | zvs left %.1f V, Cr %.0f..%.0f V, ripple %.0f mV" % (w["vin"], w["iout"], w["f_kHz"], w["loss_W"], 100 * w["eff"], 100 * w["eff_core_at_limit"], w["T_copper_W"], w["T_core_W"], w["L_copper_W"], w["L_core_W"], 2 * w["Q_pri_W_each"], 2 * w["Q_sr_W_each"], w["other_W"], w["zvs_leftover_V"], *w["Cr_pk_V"], w["ripple_mVpp"]) for w in o)

def reference():
    sys.path[:0] = [os.path.join(H, "../../planarllc/sim")]
    import importlib.util as iu, winding6 as W
    keep = W.LAYERS; W.LAYERS = ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"); W.XE = 9.5; sp = iu.spec_from_file_location("ref", os.path.join(H, "../../planarllc/sim/operating.py")); r = iu.module_from_spec(sp); sp.loader.exec_module(r)
    P = W.parts(D.CL); R = [W.resistance(P["T"], x, temp=UP) for x in (("1", "2"), ("3", "4"), ("4", "5"))] + [W.resistance(P["L"], ("1", "2"), temp=UP)]; W.LAYERS = keep; t, l = r.windows()
    with ThreadPoolExecutor(4) as p: z = list(p.map(lambda a: windings(admittance(a[0][0], a[0][1], a[1]), a[0][2]).real, [(w, f) for w in (t, l) for f in F]))
    return Z(z[:6], R[:3]), Z(z[6:], R[3:]), dict(lm=7.0e-6, lr=1.93e-6, cr=.4e-6), (D.CL, D.CL, 1.81e-6), {}

if __name__ == "__main__":
    if "reference" in sys.argv: T, L, tank, cs, ctrl = reference(); R = [*np.diag(T(1.)), L(1.)[0, 0]]
    else:
        P = D.parts(); J = [("T", ("1", "2")), ("T", ("3", "4")), ("T", ("4", "5")), ("L", ("1", "2"))]
        with ProcessPoolExecutor(4) as p: z = list(p.map(solve, [(w, f) for w in "TL" for f in F]))
        R = [D.resistance(P[k], x, (CU,) * 8, UP) for k, x in J]
        T, L = Z(z[:6], R[:3]), Z(z[6:], R[3:]); tank, ctrl = TANK, CTRL; cs = (D.CT, D.CL, _d["L1"]["L_uH"][0][0] * 1e-6)
    with ThreadPoolExecutor(4) as p: out = list(p.map(lambda a: point(*a, T, L, tank, cs, ctrl), POINTS))
    print("mohm at 80 C:", np.round(np.array(R) * 1e3, 2), {k: "%.3g" % v for k, v in tank.items()}); print(table(out)); o = dict(R_80C_mohm=dict(zip(("primary", "sec1", "sec2", "inductor"), [r * 1e3 for r in R])), tank=tank, points=out)
    if "reference" in sys.argv: json.dump(o, open(os.path.join(H, "reference.json"), "w"), indent=1, default=float); sys.exit()
    s = {}
    for v in (42, 48, 56): a, b = (sim(loop=1, vin=v, iout=x, i2=y, t=12e-3, t2=8e-3, t3=12e-3, tm=4e-3, **tank, **ctrl) for x, y in ((5, 10), (10, 5))); s[v] = dict(step_5_to_10A_total_mVpp=a["ripple_mV"], step_10_to_5A_total_mVpp=b["ripple_mV"])
    o["load_step"] = s; print(s); json.dump(o, open(os.path.join(H, "operating.json"), "w"), indent=1, default=float)

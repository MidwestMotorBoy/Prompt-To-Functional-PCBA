"""psfb_wave.py: ngspice switching waveforms of the isolated stage (leakage, diode capacitance, clamp, dead time) at the corners.
usage: psfb_wave.py [--rcl ohm] [--llk uH]"""
import subprocess, sys, os, json, argparse
import numpy as np
from sizing import NP, NS, LLK, LM, RP, RS, RDS, RLO, Tor, dcdc, FS, VSPLIT
ap = argparse.ArgumentParser(); ap.add_argument("--rcl", type=float, default=20e3); ap.add_argument("--ccl", type=float, default=22e-9); ap.add_argument("--llk", type=float, default=LLK * 1e6); ap.add_argument("--rsn", type=float, default=0); ap.add_argument("--csn", type=float, default=0); ap.add_argument("--tda", type=float, default=80); ap.add_argument("--own", action="store_true"); ap.add_argument("--save"); a = ap.parse_args()
T = 1 / FS; TD = 150e-9
def run(vbus, vo, io, tag):
    n = NS / NP / (2 if vo < VSPLIT else 1); s = dcdc(max(vo, 1), io, vbus); duty = min(s["d"] + s["d_lost"], .93); vcl = vbus * NS / NP / 2 * 1.4
    for k in range(8):                                   # move the phase until the inductor current holds still
        out, w, slope, end, vcl2 = once(vbus, vo, io, tag, duty, s, vcl)
        err = s["Lo_uH"] * 1e-6 * (out["il_avg"] - io) / (20 * T)
        if abs(out["il_avg"] / io - 1) < .03 and abs(vcl2 - vcl) < 8: break
        duty = min(max(duty - 0.8 * err / (vbus * n), .005), .97); vcl += min(max((vcl2 - vcl) * 2, -60), 60)
    out["duty_cmd"] = round(duty, 3); return out, w
def once(vbus, vo, io, tag, duty, s, vcl):
    lo = s["Lo_uH"] * 1e-6; ph = duty * T / 2; per = 24
    llk = a.llk * 1e-6; lm = LM
    TA = a.tda * 1e-9
    def g(name, node, delay, td):
        return "V%s %s 0 PULSE(0 1 %g 5n 5n %g %g)\n" % (name, node, delay, T / 2 - td, T)
    cir = "* psfb %s\n" % tag
    cir += g("a", "ga", TA, TA) + g("b", "gb", T / 2 + TA, TA)
    # leg CD lags: D on with A for the overlap `ph`
    cir += g("d", "gd", ph + T / 2 + TD, TD) + g("c", "gc", ph + TD, TD)
    cir += ".model sw SW(vt=0.5 vh=0.1 ron=%g roff=5e6)\n.model db D(is=1e-9 n=2 rs=0.05 cjo=1p)\n" % RDS
    cir += ".model dsic D(is=1e-13 n=1.2 rs=0.055 cjo=650p vj=1.2 m=0.5 tt=0)\n.model dcl D(is=1e-9 n=1.8 rs=0.3 cjo=20p)\n"
    cir += "Vbus bus 0 %g\n" % vbus
    for q, hi, lo_, gate in (("a", "bus", "p1", "ga"), ("b", "p1", "0", "gb"), ("c", "bus", "p2", "gc"), ("d", "p2", "0", "gd")):
        cir += "S%s %s %s %s 0 sw\nD%s %s %s db\nC%s %s %s 160p\n" % (q, hi, lo_, gate, q, lo_, hi, q, hi, lo_)
    cir += "Llk p1 x1 %g\nRlk p1 x1 5k\nRp x1 x2 %g\nLm x2 p2 %g\n" % (llk, RP, lm)
    # two half windings (h = turns ratio of each), each with its own bridge, clamp and capacitor; the range switch joins them in series or parallel
    h_ = NS / NP / 2; par = vo < VSPLIT; q = 0
    cir += "Cw p1 s11 60p\nCw0 s10 s20 40p\nCw1 s11 s21 40p\nRb b1 rn 1e6\n"
    for w_, (top, bot) in enumerate((("t1", "rn" if 0 else "b1"), ("t2", "rn"))):
        cir += "Es%d s1%d a%d x2 p2 %g\nVis%d a%d c%d 0\nFp%d x2 p2 Vis%d %g\nRs%d c%d m%d %g\nLs%d m%d s2%d 30n\nRls%d m%d s2%d 200\n" % (w_, w_, w_, h_, w_, w_, w_, w_, w_, -h_, w_, w_, w_, RS / 2, *[w_] * 6)
        for i, (an, k) in enumerate((("s1%d" % w_, top), ("s2%d" % w_, top), (bot, "s1%d" % w_), (bot, "s2%d" % w_))): cir += "Dr%d%d %s %s dsic\n" % (w_, i, an, k)
        cir += "Dcl%d %s cl%d dcl\nCcl%d cl%d %s %g ic=%g\nRcl%d cl%d %s %g\n" % (w_, top, w_, w_, w_, bot, a.ccl, vcl, w_, w_, top if a.own else "o", a.rcl)
    # t1 is the top of the string, b1 the bottom of the upper half, t2 the top of the lower half
    cir += "Rmid t2 b1 %g\nCmid t2 b1 160p\nRlow rn b1 %g\nClow rn b1 160p\nRup t2 t1 %g\nCup t2 t1 160p\n" % ((5e6, RDS, RDS) if par else (RDS, 5e6, 5e6))
    cir += "Lo t1 lx %g ic=%g\nRlo lx o %g\nVo o rn %g\nRgnd rn 0 1e6\n" % (lo, io, RLO, vo)
    if a.csn: cir += "Rsn rp sn %g\nCsn sn rn %g\n" % (a.rsn, a.csn)
    cir += ".options reltol=2e-3 abstol=1e-6 vntol=1e-3 method=gear\n.tran 2n %g %g 4n uic\n" % (per * T, (per - 4) * T)
    f = "/tmp/psfb_%s_%d_%d_%d" % (tag, a.rcl, a.llk * 10, a.tda)
    cir += ".control\nrun\nwrdata %s.dat v(t1,rn) i(llk) i(lo) v(p1) v(p2) v(cl1,rn) v(cl1,o) i(vis1) v(cl0,b1) v(cl0,o) v(t2,rn) v(t1,b1) v(ga) v(gc) i(vo)\n.endc\n.end\n" % f
    open(f + ".cir", "w").write(cir); r = subprocess.run(["ngspice", "-b", f + ".cir"], capture_output=True, text=True, timeout=500)
    d = np.loadtxt(f + ".dat"); t = d[:, 0]; v = d[:, 1::2]; w = lambda x: np.trapezoid(x, t) / (t[-1] - t[0])
    vr, ip, il, p1, p2, vc, vclo, isec, ga, gc = v[:, :7].T if 0 else (*v[:, :8].T, v[:, 12], v[:, 13])
    # node voltage left on a switch when its gate rises
    def at_on(g, node, hi):
        k = np.where((g[1:] > .5) & (g[:-1] <= .5))[0]; return [round(float(vbus - node[i] if hi else node[i])) for i in k][:2]
    out = dict(point=tag, il_avg=round(w(il), 2), vrect_peak=round(vr.max()), vdiode_peak=round(max(v[:, 10].max(), v[:, 11].max())), p_clamp_R0=round(w(v[:, 9] ** 2) / a.rcl, 2), ip_peak=round(abs(ip).max(), 2), ip_rms=round(w(ip ** 2) ** .5, 2), isec_rms=round(w(isec ** 2) ** .5, 2), vclamp=round(w(vc)), p_clamp_R=round(w(vclo ** 2) / a.rcl, 2), v_left_on_A=at_on(ga, p1, 1), v_left_on_C=at_on(gc, p2, 1), dI=round(il.max() - il.min(), 2), Lo_uH=s["Lo_uH"])
    m = len(t) // 2; h = lambda x, i0, i1: np.trapezoid(x[i0:i1], t[i0:i1]) / (t[i1 - 1] - t[i0])
    tm = (t[0] + t[-1]) / 2; k = np.searchsorted(t, tm); slope = (h(il, k, len(t)) - h(il, 0, k)) / ((t[-1] - t[0]) / 2)
    return out, (t, v), slope, il[-1], vc[-1]
if __name__ == "__main__":
    pts = [(390, 400, 2.5, "400V_2A5"), (428, 400, 2.5, "428bus_400V_2A5"), (390, 185, 5.4, "185V_5A4"), (390, 175, 5.7, "175V_5A7"), (390, 100, 10, "100V_10A"), (390, 5, 10, "5V_10A"), (390, 400, 0.6, "400V_0A6")]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as ex: res = list(ex.map(lambda p: run(*p), pts))
    for r, _ in res: print(json.dumps(r))
    if a.save:
        json.dump([r for r, _ in res], open(a.save, "w"), indent=1)
        np.savez_compressed("/tmp/psfb_wave.npz", **{r["point"]: np.column_stack([w[0], w[1]]) for r, w in res})

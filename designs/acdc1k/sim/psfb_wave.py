"""psfb_wave.py: ngspice switching waveforms of the isolated stage (leakage, diode capacitance, clamp, dead time) at the corners.
usage: psfb_wave.py [--rcl ohm] [--llk uH]"""
import subprocess, sys, os, json, argparse
import numpy as np
from sizing import NP, NS, LLK, LM, RP, RS, RDS, RLO, dcdc, FS
ap = argparse.ArgumentParser(); ap.add_argument("--rcl", type=float, default=99e3); ap.add_argument("--ccl", type=float, default=22e-9); ap.add_argument("--llk", type=float, default=LLK * 1e6); ap.add_argument("--rsn", type=float, default=0); ap.add_argument("--csn", type=float, default=0); ap.add_argument("--tda", type=float, default=80); ap.add_argument("--own", action="store_true"); ap.add_argument("--save"); a = ap.parse_args()
T = 1 / FS; TD = 150e-9
def run(vbus, vo, io, tag):
    n = NS / NP; s = dcdc(max(vo, 1), io, vbus); duty = min(s["d"] + s["d_lost"], .93); vcl = vbus * NS / NP / 2 * 1.4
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
    # secondary with its bridge of 1200 V diodes, clamp and capacitor
    cir += "Cw p1 s10 60p\nCw0 s10 s20 40p\nEs0 s10 a0 x2 p2 %g\nVis0 a0 c0 0\nFp0 x2 p2 Vis0 %g\nRs0 c0 m0 %g\nLs0 m0 s20 30n\nRls0 m0 s20 200\n" % (NS / NP, -NS / NP, RS)
    for i, (an, k) in enumerate((("s10", "t1"), ("s20", "t1"), ("rn", "s10"), ("rn", "s20"))): cir += "Dr%d %s %s dsic\n" % (i, an, k)
    cir += "Dcl t1 cl0 dcl\nCcl cl0 rn %g ic=%g\nRcl cl0 %s %g\n" % (a.ccl, vcl, "t1" if a.own else "o", a.rcl)
    cir += "Lo t1 lx %g ic=%g\nRlo lx o %g\nVo o rn %g\nRgnd rn 0 1e6\n" % (lo, io, RLO, vo)
    if a.csn: cir += "Rsn rp sn %g\nCsn sn rn %g\n" % (a.rsn, a.csn)
    cir += ".options reltol=2e-3 abstol=1e-6 vntol=1e-3 method=gear\n.tran 2n %g %g 4n uic\n" % (per * T, (per - 4) * T)
    f = "/tmp/psfb_%s_%d_%d_%d" % (tag, a.rcl, a.llk * 10, a.tda)
    cir += ".control\nrun\nwrdata %s.dat v(t1,rn) i(llk) i(lo) v(p1) v(p2) v(cl0,rn) v(cl0,o) i(vis0) v(ga) v(gc) i(vo)\n.endc\n.end\n" % f
    open(f + ".cir", "w").write(cir); r = subprocess.run(["ngspice", "-b", f + ".cir"], capture_output=True, text=True, timeout=500)
    d = np.loadtxt(f + ".dat"); t = d[:, 0]; v = d[:, 1::2]; w = lambda x: np.trapezoid(x, t) / (t[-1] - t[0])
    vr, ip, il, p1, p2, vc, vclo, isec, ga, gc = v[:, :10].T
    # node voltage left on a switch when its gate rises
    def at_on(g, node, hi):
        k = np.where((g[1:] > .5) & (g[:-1] <= .5))[0]; return [round(float(vbus - node[i] if hi else node[i])) for i in k][:2]
    out = dict(point=tag, il_avg=round(w(il), 2), vrect_peak=round(vr.max()), ip_peak=round(abs(ip).max(), 2), ip_rms=round(w(ip ** 2) ** .5, 2), isec_rms=round(w(isec ** 2) ** .5, 2), vclamp=round(w(vc)), p_clamp_R=round(w(vclo ** 2) / a.rcl, 2), v_left_on_A=at_on(ga, p1, 1), v_left_on_C=at_on(gc, p2, 1), dI=round(il.max() - il.min(), 2), Lo_uH=s["Lo_uH"])
    m = len(t) // 2; h = lambda x, i0, i1: np.trapezoid(x[i0:i1], t[i0:i1]) / (t[i1 - 1] - t[i0])
    tm = (t[0] + t[-1]) / 2; k = np.searchsorted(t, tm); slope = (h(il, k, len(t)) - h(il, 0, k)) / ((t[-1] - t[0]) / 2)
    return out, (t, v), slope, il[-1], vc[-1]
if __name__ == "__main__":
    pts = [(390, 400, 2.5, "400V_2A5"), (428, 400, 2.5, "428bus_400V_2A5"), (390, 200, 5, "200V_5A"), (390, 100, 5, "100V_5A"), (390, 5, 5, "5V_5A"), (390, 400, 0.6, "400V_0A6")]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as ex: res = list(ex.map(lambda p: run(*p), pts))
    for r, _ in res: print(json.dumps(r))
    if a.save:
        json.dump([r for r, _ in res], open(a.save, "w"), indent=1)
        np.savez_compressed("/tmp/psfb_wave.npz", **{r["point"]: np.column_stack([w[0], w[1]]) for r, w in res})

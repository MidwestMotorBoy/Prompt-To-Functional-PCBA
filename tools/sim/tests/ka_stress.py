"""Known answers for the stress benches (models/sw_node.py, models/hotplug.py, checks/stress.py helpers)."""
import math
from simlib import runner
from models import sw_node, hotplug

# an ideal-ish boost cell: the closed forms hold when the FET is off before the node reaches Vout and the diode has
# no capacitance and almost no drop
IDEAL = dict(vin=12, vout=171, L=33e-6, fs=100e3, rs=1e-3, rload=1e6, cout=10e-6, esr_out=1e-4, cin=10e-6,
             rds_on=0.05, vth=3, vplat=4, iplat=10, cgs=50e-12, cgdmax=0.1e-12, cgdmin=0.1e-12, cgd_a=1, rg_int=1e-3,
             rgate=0.1, rdrv=0.1, vdrv=10, tedge=0.5e-9, d_vf=0.3, d_if=1.0, d_n=1.0, d_rs=1e-3, d_cj0=0,
             d_vj=0.7, d_m=0.5, d_tt=0, d_bv=1e4, ncyc=2, dcr=0)


def lc_ring():
    """Turn-off ring of the hot loop: overshoot = I x sqrt(Lloop/Coss), f = 1/(2 pi sqrt(Lloop Coss))."""
    p = dict(IDEAL, lloop=10e-9, coss=100e-12, ipk=2.0)
    o, _ = runner.run(sw_node.deck(p), files=["vds.txt"])
    z0 = math.sqrt(p["lloop"] / p["coss"])
    want = o["ipk"] * z0
    # diode drop at the ring peak current is small (0.3 V at 1 A, n=1): subtract its value at ipk
    vf = 0.025865 * math.log(o["ipk"] / sw_node.diode_is(0.3, 1.0, 1.0, 1e-3))
    got = o["vds_pk"] - p["vout"] - vf
    t_off = (p["ncyc"] - 1) / p["fs"] + o["ton"]
    f, _, _ = sw_node.ring_frequency(o["_files"]["vds.txt"], t_off - 1e-9, p["vout"])
    fh = 1 / (2 * math.pi * math.sqrt(p["lloop"] * p["coss"]))
    ok = abs(got / want - 1) < 0.05 and f is not None and abs(f / fh - 1) < 0.03
    return ok, "overshoot %.2f V (I sqrt(L/C) = %.2f V at %.3f A), ring %.4g Hz (hand %.4g Hz)" % (
        got, want, o["ipk"], f or 0, fh)


def ipk_turnoff():
    """Peak-current turn-off: the bench's on-time reaches the requested Ipk (L/R closed form) within 2 %."""
    p = dict(IDEAL, lloop=1e-9, coss=45e-12, ipk=2.55)
    o, _ = runner.run(sw_node.deck(p), files=["vds.txt"])
    return abs(o["ipk"] / p["ipk"] - 1) < 0.02, "ipk %.4f A for target %.4f A (ton %.4g us)" % (
        o["ipk"], p["ipk"], o["ton"] * 1e6)


def rlc_hotplug():
    """Step into series R-L-C: peak Vc = V(1+exp(-a pi/wd)), peak I, and I2t = C V^2 / (2R) (the energy left in R)."""
    v, r, l, c = 16.0, 0.2, 1e-6, 10e-6
    p = dict(vin=v, tedge=1e-9, t0=1e-6, rsrc=0, rcable=r, lcable=l, rfuse=0, caps=[dict(c=c, esr=0, esl=0)],
             tvs=None, pre=None, rload=0, tstop=400e-6, tmax=10e-9)
    o, _ = runner.run(hotplug.deck(p), files=["hp.txt"])
    vpk, ipk, i2t = hotplug.series_rlc_step(v, r, l, c)
    errs = [abs(o["vnode_pk"] / vpk - 1), abs(o["icab_pk"] / ipk - 1), abs(o["i2t"] / i2t - 1)]
    return max(errs) < 0.02, "Vpk %.3f (hand %.3f) V, Ipk %.3f (hand %.3f) A, I2t %.4g (hand %.4g) A2s" % (
        o["vnode_pk"], vpk, o["icab_pk"], ipk, o["i2t"], i2t)


def tvs_clamp():
    """TVS model: a 30 V supply through 1 ohm into bv 18 V (at ibv 1 mA), rs 0.5 ohm: V = bv + vt ln(I/ibv) + I rs and
    V = 30 - I x 1 ohm, solved by bisection (about 22.2 V, 7.85 A)."""
    p = dict(vin=30.0, tedge=1e-6, t0=1e-6, rsrc=0, rcable=1.0, lcable=1e-9, rfuse=0, caps=[dict(c=1e-9, esr=0)],
             tvs=dict(bv=18.0, rs=0.5, ibv=1e-3), pre=None, rload=0, tstop=20e-6, tmax=20e-9)
    o, _ = runner.run(hotplug.deck(p), files=["hp.txt"])
    rows = o["_files"]["hp.txt"]
    v_end, i_end = rows[-1][1], rows[-1][5]
    lo, hi = 1e-3, 12.0
    for _ in range(60):
        i = (lo + hi) / 2
        if 18.0 + 0.025865 * math.log(i / 1e-3) + 0.5 * i > 30.0 - i: hi = i
        else: lo = i
    vh = 30.0 - i
    ok = abs(v_end - vh) < 0.02 and abs(i_end / i - 1) < 0.01
    return ok, "V %.3f V (hand %.3f), I_tvs %.3f A (hand %.3f)" % (v_end, vh, i_end, i)


def dcm_open_loop():
    """Open-loop DCM boost (research note 05, section 1 item 2): 12 V, 33 uH, 100 kHz, D 0.427, 6.84k. Hand:
    Ipk = Vin D T / L = 1.553 A; lossless Vout = Vin (1 + sqrt(1 + 4 D^2 / K)) / 2 with K = 2L/(R T) = 171 V.
    The note's run gave 164.3 V and Ipk 1.61 A (30 ms from 0 V). Here: start at 164 V, 4 ms, average the last 1 ms."""
    vin, L, fs, D, R = 12.0, 33e-6, 100e3, 0.427, 6840.0
    T = 1 / fs
    p = dict(IDEAL, vin=vin, vout=164.0, L=L, fs=fs, rs=0.047, rds_on=0.38, rload=R, cout=0.47e-6, esr_out=0.005,
             lloop=1e-12, coss=45e-12, d_vf=1.25, d_n=2.0, d_rs=0.15, d_cj0=26e-12, vth=3, vplat=5.3, iplat=3.9,
             cgs=585e-12, rg_int=3, rgate=4.7, rdrv=3, vdrv=7.2, tedge=2e-9, ton=D * T, ncyc=400,
             tstop=4e-3, tsave=3e-3, tmax=20e-9)
    o, _ = runner.run(sw_node.deck(p), files=["vds.txt"])
    ipk_h = vin * D * T / L
    K = 2 * L / (R * T)
    v_ll = vin * (1 + math.sqrt(1 + 4 * D * D / K)) / 2
    ok = abs(o["ipk"] / ipk_h - 1) < 0.05 and 0.92 * v_ll < o["vhv"] < 1.0 * v_ll
    return ok, "Ipk %.3f A (hand %.3f, note 1.61), Vout %.1f V (lossless %.1f, note 164.3)" % (
        o["ipk"], ipk_h, o["vhv"], v_ll)


def junction_fit():
    """Coss curve fit returns the parameters of a curve made from them."""
    cjo, vj, m = 400e-12, 2.0, 0.6
    curve = [[v, cjo / (1 + v / vj) ** m] for v in (0, 5, 25, 100, 200, 400)]
    c2, v2, m2 = sw_node.fit_junction(curve)
    worst = max(abs(c2 / (1 + v / v2) ** m2 / c - 1) for v, c in curve)
    return worst < 0.05, "worst curve error %.2f %% (cjo %.3g vj %.3g m %.3g)" % (100 * worst, c2, v2, m2)


CASES = [("stress: LC ring I*sqrt(L/C)", lc_ring), ("stress: ipk turn-off", ipk_turnoff),
         ("stress: series RLC hot-plug", rlc_hotplug), ("stress: TVS clamp", tvs_clamp),
         ("stress: open-loop DCM boost", dcm_open_loop), ("stress: Coss junction fit", junction_fit)]

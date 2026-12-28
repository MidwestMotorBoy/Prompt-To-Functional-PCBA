"""Low-side switch power stage (boost cell), switching transient over a few cycles: switch-node and diode stress.

Circuit (node names in the deck):
  vin --Lmain(+DCR, parallel Cpar)-- sw ;  FET die drain = sw, die source = src, src --Rs (sense)-- 0
  sw --D (Vf, Cj, tt)-- k ;  k --Lloop (hot-loop inductance, all of it lumped between die and the output cap)-- hv
  hv --Cout (ESR)-- 0 ;  hv --Rload-- 0 ;  input bypass Cin at vin.
  gate: ideal pulse vdrv with edge tedge, driver resistance rdrv, external gate resistor rgate, FET internal rg.
FET: ngspice VDMOS (square law, kp from the Miller plateau, rd sets Rds(on), nonlinear Cgd from cgdmax/cgdmin/a,
body diode). Coss is set by the bench, not by the FET card: either a linear capacitor (coss, e.g. the energy-related
Co(er)) or, if coss_curve [[V, F], ...] is given, the VDMOS junction capacitance cjo/(1+V/vj)^m fitted to the curve.
Start: from the averaged operating point, not a startup: the output capacitor is held at vout during the DC solution
(.ic), the main inductor carries 0 A (DCM idle). Cycle 1 settles the switch node; the last cycle is the measured one.
On-time: ton given, or the time to reach ipk through Lmain with the on-state resistance (peak current mode turn-off).
Writes vds.txt (V(sw)-V(src) and V(k)-V(sw), saved from the start of the last cycle) and prints peaks as RESULT lines.
"""
import math
from simlib.values import spice

NAME = "sw_node"


def fit_junction(curve):
    """[[V, C], ...] -> (cjo, vj, m) for C = cjo / (1 + V/vj)^m, least squares in log C over a vj grid."""
    best = None
    pts = [(float(v), float(c)) for v, c in curve if c > 0 and v >= 0]
    for i in range(60):
        vj = 0.05 * 1.15 ** i
        xs = [math.log(1 + v / vj) for v, _ in pts]
        ys = [math.log(c) for _, c in pts]
        n = len(xs); mx = sum(xs) / n; my = sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs) or 1e-30
        m = -sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
        lc0 = my + m * mx
        err = sum((y - (lc0 - m * x)) ** 2 for x, y in zip(xs, ys))
        if best is None or err < best[0]:
            best = (err, math.exp(lc0), vj, m)
    return best[1], best[2], best[3]


def diode_is(vf, i_f, n, rs):
    """Saturation current that gives Vf at If with emission n and series rs (27 C)."""
    vt = 0.025865
    vj = max(vf - i_f * rs, 0.05)
    return i_f / math.expm1(vj / (n * vt))


def ron_total(p):
    """On-state resistance seen by the inductor: channel + rd + sense + inductor DCR."""
    return p["rds_on"] + p["rs"] + p.get("dcr", 0.0)


def ton_for_ipk(p):
    """On-time to reach ipk, capped so that the stage stays discontinuous (ton + diode time + 0.2 us <= T) and at
    dmax x T. Returns (ton, capped: bool)."""
    r = ron_total(p)
    T = 1.0 / p["fs"]
    x = p["ipk"] * r / p["vin"]
    t = -p["L"] / r * math.log(1 - x) if x < 1 else float("inf")
    t2 = p["L"] * p["ipk"] / max(p["vout"] - p["vin"], 1.0)
    cap = min(p.get("dmax", 0.978) * T, T - t2 - 0.2e-6)
    return (t, False) if t <= cap else (cap, True)


def ring_estimate(p):
    """Hot-loop ring frequency estimate from Lloop and Coss (+ Cj in series path ignored)."""
    c = p["coss"] if not p.get("coss_curve") else min(c for _, c in p["coss_curve"])
    l = max(p["lloop"], 1e-12)
    return 1.0 / (2 * math.pi * math.sqrt(l * c))


def deck(p):
    """p: vin, vout, L, fs, rs, rload, cout, esr_out, cin, lloop, coss | coss_curve, rds_on, vth, vplat, iplat,
    cgs, cgdmax, cgdmin, cgd_a, rg_int, rgate, rdrv, vdrv, tedge, d_vf, d_if, d_n, d_rs, d_cj0, d_vj, d_m, d_tt,
    d_bv, ton | ipk, ncyc, dcr, cpar_l, tmax (optional), tail (s after turn-off, optional), tstop (optional)."""
    T = 1.0 / p["fs"]
    ton = p.get("ton") or ton_for_ipk(p)[0]
    n = int(p.get("ncyc", 2))
    vt = p["vth"]
    kp = 2 * p["iplat"] / max(p["vplat"] - vt, 0.1) ** 2
    rch = 1.0 / (kp * max(p["vdrv"] - vt, 0.1))
    rd = max(p["rds_on"] - rch, 1e-3)
    if p.get("coss_curve"):
        cjo, vj, m = fit_junction(p["coss_curve"])
        coss_line = "* Coss: VDMOS junction cap fitted to coss_curve: cjo %s vj %s m %s\n" % (spice(cjo), spice(vj), spice(m))
        fet_cj = "cjo=%s vj=%s m=%s" % (spice(cjo), spice(vj), spice(m))
    else:
        coss_line = "Coss sw src %s\n" % spice(p["coss"])
        fet_cj = "cjo=1e-15"
    dis = diode_is(p["d_vf"], p["d_if"], p["d_n"], p["d_rs"])
    vout_hand = p["vout"]
    t2 = p["L"] * (p.get("ipk") or p["vin"] * ton / p["L"]) / max(vout_hand - p["vin"], 1.0)
    tail = p.get("tail", t2 + 1.0e-6)
    tstop = p.get("tstop") or ((n - 1) * T + ton + tail)
    tstart = p.get("tsave", (n - 1) * T)
    tmax = p.get("tmax") or min(1.0 / (40 * ring_estimate(p)), 2e-9)
    pulse = "PULSE(0 %s 0 %s %s %s %s)" % (spice(p["vdrv"]), spice(p["tedge"]), spice(p["tedge"]),
                                            spice(max(ton - p["tedge"], 1e-9)), spice(T))
    cpar = ("Cpl vin sw %s\n" % spice(p["cpar_l"])) if p.get("cpar_l") else ""
    return f"""* {NAME}: vin {p['vin']} vout {p['vout']} ton {ton:.4g} s ipk {p.get('ipk')} lloop {p['lloop']:.4g} coss {p.get('coss')}
Vin vin_s 0 {spice(p['vin'])}
Rvin vin_s vin 1m
Cin vin 0 {spice(p['cin'])}
Lm vin lm {spice(p['L'])} ic=0
Vil lm lm2 0
Rdcr lm2 sw {spice(max(p.get('dcr', 0.0), 1e-6))}
{cpar}* FET die
M1 sw gi src MFET
{coss_line}.model MFET VDMOS(vto={spice(vt)} kp={spice(kp)} rd={spice(rd)} rs=1e-4 rg={spice(max(p['rg_int'], 1e-3))}
+ cgs={spice(p['cgs'])} cgdmax={spice(p['cgdmax'])} cgdmin={spice(p['cgdmin'])} a={spice(p['cgd_a'])} {fet_cj} is=1e-12 rb=0.05)
Rsns src 0 {spice(p['rs'])}
* gate drive (ideal pulse, driver resistance, external gate resistor)
Vdrv drv 0 {pulse}
Rdrv drv g1 {spice(p['rdrv'])}
Rgate g1 gi {spice(p['rgate'])}
* diode and hot loop
D1 sw k MDIO
.model MDIO D(is={spice(dis)} n={spice(p['d_n'])} rs={spice(p['d_rs'])} cjo={spice(p['d_cj0'])} vj={spice(p['d_vj'])}
+ m={spice(p['d_m'])} tt={spice(p['d_tt'])} bv={spice(p['d_bv'])} ibv=1e-6)
Lloop k hv {spice(max(p['lloop'], 1e-13))}
Resr hv co {spice(max(p['esr_out'], 1e-6))}
Cout co 0 {spice(p['cout'])}
Rload hv 0 {spice(p['rload'])}
.ic v(hv)={spice(p['vout'])} v(co)={spice(p['vout'])} v(k)={spice(p['vout'])}
.options method=gear maxord=2 reltol=1e-4 abstol=1e-9 vntol=1e-5 itl4=200
.control
tran {spice(tmax)} {spice(tstop)} {spice(tstart)} {spice(tmax)}
let vds = v(sw) - v(src)
let vr = v(k) - v(sw)
meas tran vds_pk max vds
meas tran vr_pk max vr
meas tran ipk max i(vil)
meas tran vhv avg v(hv)
echo "RESULT vds_pk=$&vds_pk"
echo "RESULT vr_pk=$&vr_pk"
echo "RESULT ipk=$&ipk"
echo "RESULT vhv=$&vhv"
echo "RESULT ton={ton:.6e}"
echo "RESULT tstop={tstop:.6e}"
wrdata vds.txt vds vr i(vil)
.endc
.end
"""


def ring_frequency(rows, t_from, v_level):
    """rows from vds.txt ([t, vds, t, vr, t, il]). After t_from, the first time vds rises through v_level starts the
    ring; returns (f_ring Hz or None, first peak V, time of first peak). Frequency from the first two local maxima."""
    t = [r[0] for r in rows]; v = [r[1] for r in rows]
    i0 = next((i for i in range(1, len(t)) if t[i] >= t_from and v[i - 1] < v_level <= v[i]), None)
    if i0 is None:
        return None, None, None
    peaks = []
    for i in range(i0 + 1, len(v) - 1):
        if v[i] >= v[i - 1] and v[i] > v[i + 1]:
            if not peaks or t[i] - peaks[-1][0] > 0:
                peaks.append((t[i], v[i]))
            if len(peaks) >= 3:
                break
    if not peaks:
        return None, None, None
    # ignore tiny wiggles: keep maxima that stand above the level
    big = [pk for pk in peaks if pk[1] > v_level]
    if len(big) < 2:
        return None, peaks[0][1], peaks[0][0]
    return 1.0 / (big[1][0] - big[0][0]), big[0][1], big[0][0]

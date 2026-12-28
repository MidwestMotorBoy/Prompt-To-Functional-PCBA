"""Known answers for the CCM / voltage-mode models: boost_pcm_ccm, buck_pcm_ccm, buck_vmc.

Each model is checked three ways: (a) the operating point against the lossless closed form, (b) the deck's plant and
loop gain against a textbook transfer function at several frequencies, (c) a deliberately bad parameter must show its
expected signature (subharmonic Q at fs/2, DCM, lost phase boost), so a model that ignores a parameter fails here.
Closed forms: Ridley 1991 (current mode, He(s), Qp), Erickson & Maksimovic 2nd ed. ch. 8 (CCM buck Gvd) and ch. 11
(DCM buck Gd0, wp), Sun et al. 2001 for the DCM operating point.
"""
import cmath, math
from simlib import runner, loop as loopfig
from models import boost_pcm_ccm, buck_pcm_ccm, buck_vmc
from models.boost_pcm_ccm import DCR_MIN

TOL_DB, TOL_DEG = 0.1, 0.5          # deck vs the linearised model it implements
TOL_DB_F, TOL_DEG_F = 0.3, 2.0      # deck vs Ridley's factored formula (it drops small terms), above 10x its pole


def db(z): return 20 * math.log10(abs(z))
def deg(z): return math.degrees(cmath.phase(z))


def at(rows, f):
    """(frequency, complex value) of the swept point nearest to f (wrdata rows: f re f im)."""
    r = min(rows, key=lambda r: abs(math.log(r[0] / f)))
    return r[0], complex(r[1], r[3] if len(r) > 3 else r[2])


def compare(rows, ref, freqs, tdb, tdeg):
    """Largest |dB| and |deg| error between the sweep and ref(f) at freqs; ok flag and a message."""
    edb = edeg = 0.0
    for f in freqs:
        ff, z = at(rows, f)
        r = ref(ff)
        edb = max(edb, abs(db(z) - db(r)))
        edeg = max(edeg, abs((deg(z) - deg(r) + 180) % 360 - 180))
    return edb <= tdb and edeg <= tdeg, "max err %.3f dB %.2f deg (tol %g dB %g deg) at %d freqs" % (
        edb, edeg, tdb, tdeg, len(freqs))


def solve3(a, b):
    """Cramer's rule for a 3x3 complex system."""
    def det(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    d = det(a)
    return [det([[b[i] if j == k else a[i][j] for j in range(3)] for i in range(3)]) / d for k in range(3)]


def yout(p, s):
    return 1 / p["rload"] + 1 / (p["esr"] + 1 / (s * p["cout"])) + 1 / (p["rtop"] + p["rbot"])


def r_total(p):
    return 1 / (1 / p["rload"] + 1 / (p["rtop"] + p["rbot"]))


def zc(p, s):
    return 1 / (1 / p["ro"] + 1 / (p["rc"] + 1 / (s * p["cc"])) + s * (p.get("cp") or 0))


def run(m, p, analysis="loop"):
    r, _ = runner.run(m.deck(p, analysis), files=["loop.txt", "plant.txt"] if analysis == "loop" else ())
    return r


# ---------------- current mode (Ridley) ----------------

def ridley_lin(p, op, f, topo):
    """Ridley's model solved exactly: averaged CCM switch + d = Fm*(vcs - Ri*He*iL + kr*vout) (vin is constant).
    Returns V(out)/V(vc) = Gvc/A."""
    s, ts, L, ri = 2j * math.pi * f, 1 / p["fs"], p["L"], p["rs"]
    D, vo, vg = op["d"], op["vout"], p["vin"]
    wn = math.pi * p["fs"]
    he = (1 - s * ts / 2 + s * s / wn ** 2) if p.get("he", 1) else 1
    y, zl = yout(p, s), s * L + max(p.get("dcr", 0), DCR_MIN)
    if topo == "boost":
        dp = 1 - D
        sn, kr, il = ri * vg / L, ri * ts * dp ** 2 / (2 * L), op["il"]
        fm = 1 / ((sn + p["sramp"]) * ts)
        a = [[zl, dp, -vo], [dp, -y, -il], [fm * ri * he, -fm * kr, 1]]     # x = [iL, vout, d]
    else:
        sn, kr = ri * (vg - vo) / L, ri * ts / (2 * L)
        fm = 1 / ((sn + p["sramp"]) * ts)
        a = [[zl, 1, -vg], [1, -y, 0], [fm * ri * he, -fm * kr, 1]]
    return solve3(a, [0, 0, fm])[1] / p["A"]


def ridley_factored(p, op, f, topo, fh=True):
    """Ridley's published control-to-output forms (VC referred). fh=False drops the fs/2 double pole Fh(s)."""
    s, ts, L, C, R = 2j * math.pi * f, 1 / p["fs"], p["L"], p["cout"], r_total(p)
    D = op["d"]; dp = 1 - D
    sn = p["rs"] * (p["vin"] / L if topo == "boost" else (p["vin"] - op["vout"]) / L)
    qd = (1 + p["sramp"] / sn) * dp - 0.5
    wn = math.pi * p["fs"]
    if topo == "boost":
        G = R * dp / (2 * p["rs"]) * (1 + s * C * p["esr"]) * (1 - s * L / (R * dp ** 2)) / (1 + s * R * C / 2)
    else:
        wp = 1 / (R * C) + ts * qd / (L * C)
        G = R / p["rs"] / (1 + R * ts * qd / L) * (1 + s * C * p["esr"]) / (1 + s / wp)
    if fh:
        G /= 1 + s * ts * qd + s * s / wn ** 2            # = 1 + s/(wn*Qp) + s^2/wn^2
    return G / p["A"]


def q_measured(p, op, rows, topo):
    """Peaking at fs/2: |plant(fs/2)| over Ridley's form without Fh (equals |Fh(j*wn)| = |Qp| if the model is right)."""
    ff, z = at(rows, p["fs"] / 2)
    return abs(z) / abs(ridley_factored(p, op, ff, topo, fh=False))


def boost_p(**k):
    p = dict(vin=12, L=10e-6, fs=500e3, rs=0.01, A=10, vc0=0.5, sramp=6000.0, gm=500e-6, ro=5e6, vref=1.2, rc=20e3,
             cc=4.7e-9, cp=10e-12, cout=40e-6, esr=0.005, rload=12, rtop=190e3, rbot=10e3, isrc=50e-6, isnk=50e-6,
             vlim=0.1, ovlo=0.08, css=10e-9, iss=10e-6, vss_full=1.2, vclamp_off=0.05)
    p.update(k)
    return p


def buck_p(**k):
    p = dict(vin=12, L=4.7e-6, fs=500e3, rs=0.02, A=10, vc0=0.5, sramp=18500.0, gm=500e-6, ro=5e6, vref=0.8,
             rc=20e3, cc=2.2e-9, cp=10e-12, cout=47e-6, esr=0.003, rload=1.65, rtop=31.25e3, rbot=10e3, isrc=50e-6,
             isnk=50e-6, vlim=0.1, ovlo=0.08, css=10e-9, iss=10e-6, vss_full=0.8, vclamp_off=0.05)
    p.update(k)
    return p


def pcm_op(m, p, topo):
    op = run(m, p)
    vt = p["vref"] * (1 + p["rtop"] / p["rbot"])
    R = r_total(p)
    D = 1 - p["vin"] / vt if topo == "boost" else vt / p["vin"]
    il = vt * vt / (R * p["vin"]) if topo == "boost" else vt / R
    m1 = p["vin"] / p["L"] if topo == "boost" else (p["vin"] - vt) / p["L"]
    ipk = il + m1 * D / p["fs"] / 2
    errs = {"vout": op["vout"] / vt - 1, "d": op["d"] / D - 1, "il": op["il"] / il - 1, "ipk": op["ipk"] / ipk - 1}
    ok = all(abs(e) < 2e-3 for e in errs.values()) and abs(op["d2"] - (1 - op["d"])) < 1e-6
    return ok, "D %.4f (closed %.4f), " % (op["d"], D) + " ".join("%s %+.2e" % kv for kv in errs.items()) + " (tol 2e-3)"


def pcm_plant(m, p, topo):
    op = run(m, p)
    rows = op["_files"]["plant.txt"]
    ok1, m1 = compare(rows, lambda f: ridley_lin(p, op, f, topo), [100, 1e3, 1e4, 5e4, 1e5, 2e5, 2.5e5], TOL_DB, TOL_DEG)
    ok2, m2 = compare(rows, lambda f: ridley_factored(p, op, f, topo), [1e4, 3e4, 1e5, 2e5, 2.5e5], TOL_DB_F, TOL_DEG_F)
    return ok1 and ok2, "Ridley model: %s; factored formula 10k..fs/2: %s" % (m1, m2)


def pcm_loop(m, p, topo):
    op = run(m, p)
    h = p["rbot"] / (p["rtop"] + p["rbot"])
    ref = lambda f: h * p["gm"] * zc(p, 2j * math.pi * f) * ridley_lin(p, op, f, topo)
    ok, msg = compare(op["_files"]["loop.txt"], ref, [10, 300, 3e3, 3e4, 1e5, 2.5e5], TOL_DB, TOL_DEG)
    fig = loopfig.figures(op["_files"]["loop.txt"])
    v = m.validity(p, op)
    return ok and v["valid"] and fig["pm_deg"] is not None, "T = H*gm*Zc*Gvc/A: %s; pm %.1f deg at %.3g Hz, %s" % (
        msg, fig["pm_deg"] or -999, fig["fc_hz"] or 0, v["why"])


def pcm_subharmonic(m, p, topo, se_good):
    """Slope comp sets Qp: good ramp -> Qp < 1 and valid; ramp for Qp = 2.5 -> measured peaking > 2 and flagged;
    no ramp at D > 0.5 -> mc*D' < 0.5, validity False ('subharmonic')."""
    out, ok = [], True
    for label, se in (("good", se_good), ("q2.5", None), ("zero", 0.0)):
        q = dict(p)
        op0 = run(m, dict(q, sramp=se_good))
        sn = q["rs"] * (q["vin"] / q["L"] if topo == "boost" else (q["vin"] - op0["vout"]) / q["L"])
        if se is None:                          # mc*D' - 0.5 = 1/(2.5*pi)
            se = sn * ((0.5 + 1 / (2.5 * math.pi)) / (1 - op0["d"]) - 1)
        q["sramp"] = se
        op = run(m, q)
        v = m.validity(q, op)
        qm = q_measured(q, op, op["_files"]["plant.txt"], topo)
        qf = abs(1 / (math.pi * ((1 + se / sn) * (1 - op["d"]) - 0.5)))
        out.append("%s: Qp %s meas %.2f (|formula| %.2f) valid %s" % (label, "%.2f" % v["qp"] if v["qp"] else "RHP",
                                                                     qm, qf, v["valid"]))
        ok &= abs(qm / qf - 1) < 0.15
        if label == "good": ok &= v["valid"] and qm < 1.0 and not v["subharmonic_risk"]
        if label == "q2.5": ok &= qm > 2 and v["subharmonic_risk"] and v["valid"]
        if label == "zero": ok &= (not v["valid"]) and v["qp"] is None and "subharmonic" in v["why"]
    return ok, "D %.3f; " % op["d"] + "; ".join(out)


def pcm_dcm(m, p, rl_light):
    v_h = m.validity(p, run(m, p))
    q = dict(p, rload=rl_light)
    v_l = m.validity(q, run(m, q))
    ok = v_h["valid"] and v_h["margin"] > 0 and not v_l["valid"] and v_l["margin"] < 0 and "DCM" in v_l["why"]
    return ok, "rload %g: margin %.2f valid %s; rload %g: margin %.2f valid %s (%s)" % (
        p["rload"], v_h["margin"], v_h["valid"], rl_light, v_l["margin"], v_l["valid"], v_l["why"])


def pcm_startup(m, p, **k):
    q = dict(p, **k)
    r = run(m, q, "startup")
    vt = q["vref"] * (1 + q["rtop"] / q["rbot"])
    ilim = q["vlim"] / q["rs"]
    ok = abs(r["vend"] / vt - 1) < 5e-3 and r["vmax"] < 1.05 * vt and r["ipkmax"] <= 1.01 * ilim + ilim * 0.3
    return ok, "vend %.4g (target %.4g), vmax %.4g, ipk max %.3g A (limit %.3g A + ripple)" % (
        r["vend"], vt, r["vmax"], r["ipkmax"], ilim)


# ---------------- voltage mode ----------------

def vmc_p(**k):
    p = dict(vin=12, L=4.7e-6, fs=500e3, vramp=1.0, vref=0.8, cout=47e-6, esr=0.003, rload=1.65, rtop=10e3,
             rbot=3.2e3, r2=3.6e3, c1=4.4e-9, c2=177e-12, r3=663, c3=1.6e-9, css=10e-9, iss=10e-6, vss_full=0.8)
    p.update(k)
    return p


def opamp_y(p, s):
    """Type III: Y1 (out to inv), Yb (inv to ground), Y2 (inv to EA output), op-amp gain A(s)."""
    y1 = 1 / p["rtop"] + (1 / (p["r3"] + 1 / (s * p["c3"])) if p.get("c3") else 0)
    y2 = 1 / (p["r2"] + 1 / (s * p["c1"])) + s * (p.get("c2") or 0)
    aol, gbw = p.get("aol", 1e5), p.get("gbw", 10e6)
    return y1, 1 / p["rbot"], y2, aol / (1 + s * aol / (2 * math.pi * gbw))


def vmc_gvd(p, f):
    """Erickson ch. 8: CCM buck V(out)/d = Vin*Z/(sL + DCR + Z), Z = Rload || (ESR + 1/sC) || compensator input; /Vramp."""
    s = 2j * math.pi * f
    y1, yb, y2, a = opamp_y(p, s)
    yin = y1 * (1 - y1 / (y1 + yb + y2 * (1 + a)))
    z = 1 / (1 / p["rload"] + 1 / (p["esr"] + 1 / (s * p["cout"])) + yin)
    return p["vin"] * z / (s * p["L"] + max(p.get("dcr", 0), DCR_MIN) + z) / p["vramp"]


def vmc_t(p, f):
    s = 2j * math.pi * f
    y1, yb, y2, a = opamp_y(p, s)
    gc = -a * y1 / (y1 + yb + y2 * (1 + a))            # V(comp)/V(out)
    return -gc * vmc_gvd(p, f)


def vmc_op():
    out, ok = [], True
    p = vmc_p()
    op = run(buck_vmc, p)
    vt = p["vref"] * (1 + p["rtop"] / p["rbot"])
    D = vt / p["vin"]
    e = [op["vout"] / vt - 1, op["d"] / D - 1, op["vcomp"] / (D * p["vramp"]) - 1,
         op["il"] / (vt / p["rload"] + vt / (p["rtop"] + p["rbot"])) - 1]
    ok &= all(abs(x) < 2e-3 for x in e) and buck_vmc.validity(p, op)["mode"] == "CCM"
    out.append("CCM: D %.4f (closed %.4f) errors %s" % (op["d"], D, " ".join("%+.1e" % x for x in e)))
    # DCM: M = 2/(1 + sqrt(1 + 4K/D^2)), K = 2L/(R Ts)  ->  D = sqrt(4K/((2/M - 1)^2 - 1))
    q = vmc_p(rload=50.0)
    op = run(buck_vmc, q)
    R = 1 / (1 / q["rload"] + 1 / (q["rtop"] + q["rbot"]))
    K, M = 2 * q["L"] * q["fs"] / R, vt / q["vin"]
    Dd = math.sqrt(4 * K / ((2 / M - 1) ** 2 - 1))
    v = buck_vmc.validity(q, op)
    ok &= abs(op["d"] / Dd - 1) < 3e-3 and v["mode"] == "DCM" and v["valid"]
    out.append("DCM (K %.3f): D %.4f (closed %.4f) mode %s" % (K, op["d"], Dd, v["mode"]))
    return ok, "; ".join(out)


def vmc_plant_loop():
    """CCM plant and type III loop against the closed forms; a second corner with DCR 50 mohm and a 3 V ramp must
    match its own closed form (the deck reads both)."""
    out, ok = [], True
    fr = [100, 1e3, 5e3, 1e4, 2e4, 5e4, 1e5, 2.5e5]
    for p in (vmc_p(), vmc_p(dcr=0.05, vramp=3.0)):
        op = run(buck_vmc, p)
        ok1, m1 = compare(op["_files"]["plant.txt"], lambda f: vmc_gvd(p, f), fr, TOL_DB, TOL_DEG)
        ok2, m2 = compare(op["_files"]["loop.txt"], lambda f: vmc_t(p, f), fr, TOL_DB, TOL_DEG)
        fig = loopfig.figures(op["_files"]["loop.txt"])
        ok &= ok1 and ok2
        out.append("dcr %g vramp %g: plant vs Erickson Gvd/Vramp %s; T vs type III closed form %s; pm %.1f deg at %.3g Hz"
                   % (p.get("dcr", 0), p["vramp"], m1, m2, fig["pm_deg"], fig["fc_hz"]))
    return ok, " | ".join(out)


def vmc_dcm_plant():
    """DCM: the LC double pole is gone. Erickson ch. 11 (buck): Gd0 = (2V/D)(1-M)/(2-M), wp = (2-M)/((1-M) R C)."""
    p = vmc_p(rload=50.0)
    op = run(buck_vmc, p)
    R = 1 / (1 / p["rload"] + 1 / (p["rtop"] + p["rbot"]))
    M, D, C = op["vout"] / p["vin"], op["d"], p["cout"]
    gd0, wp = 2 * op["vout"] / D * (1 - M) / (2 - M), (2 - M) / ((1 - M) * R * C)
    ok1, m1 = compare(op["_files"]["plant.txt"], lambda f: gd0 / (1 + 2j * math.pi * f / wp) / p["vramp"],
                      [10, 100, 300, 1e3], 0.3, 3.0)
    f0 = 1 / (2 * math.pi * math.sqrt(p["L"] * C))
    ph_dcm = deg(at(op["_files"]["plant.txt"], 3 * f0)[1])
    ph_ccm = deg(at(run(buck_vmc, vmc_p())["_files"]["plant.txt"], 3 * f0)[1])
    ok = ok1 and ph_ccm < -150 and ph_dcm > -110
    return ok, "DCM low-freq vs Gd0/(1+s/wp): %s; plant phase at 3*f0: CCM %.0f deg, DCM %.0f deg" % (m1, ph_ccm, ph_dcm)


def vmc_type3_removed():
    """Removing the type III branch (c3 = 0) must cost the phase boost: pm falls well below the type III value."""
    f3 = loopfig.figures(run(buck_vmc, vmc_p())["_files"]["loop.txt"])
    f2 = loopfig.figures(run(buck_vmc, vmc_p(c3=0))["_files"]["loop.txt"])
    ok = f3["pm_deg"] > 35 and (f2["pm_deg"] is None or f2["pm_deg"] < f3["pm_deg"] - 40)
    return ok, "type III pm %.1f deg; c3=0 (type II) pm %.1f deg" % (f3["pm_deg"], f2["pm_deg"] or -999)


def vmc_gm_ea():
    """gm error amplifier variant: T = H*gm*Zc*Gvd/Vramp (divider loads the output)."""
    p = vmc_p(ea="gm", gm=1e-3, ro=1e6, rc=3e3, cc=10e-9, cp=47e-12, c3=0, rtop=31.25e3, rbot=10e3)
    op = run(buck_vmc, p)
    h = p["rbot"] / (p["rtop"] + p["rbot"])

    def ref(f):
        s = 2j * math.pi * f
        z = 1 / (1 / p["rload"] + 1 / (p["esr"] + 1 / (s * p["cout"])) + 1 / (p["rtop"] + p["rbot"]))
        return h * p["gm"] * zc(p, s) * p["vin"] * z / (s * p["L"] + z) / p["vramp"]
    return compare(op["_files"]["loop.txt"], ref, [10, 1e3, 1e4, 5e4, 2.5e5], TOL_DB, TOL_DEG)


def vmc_startup():
    out, ok = [], True
    p = vmc_p()
    vt = p["vref"] * (1 + p["rtop"] / p["rbot"])
    r = run(buck_vmc, p, "startup")
    ok &= abs(r["vend"] / vt - 1) < 3e-3 and r["vmax"] < 1.03 * vt
    out.append("vend %.4g vmax %.4g ipk %.3g A" % (r["vend"], r["vmax"], r["ipkmax"]))
    q = vmc_p(css=1e-9, ilim=2.7)               # 80 us soft start: the inrush hits the limit
    r0 = run(buck_vmc, dict(q, ilim=None), "startup")
    r1 = run(buck_vmc, q, "startup")
    ok &= r0["ipkmax"] > 2.9 and r1["ipkmax"] <= 1.01 * q["ilim"] and abs(r1["vend"] / vt - 1) < 3e-3
    out.append("fast ss: ipk %.3g A unlimited, %.3g A with ilim %.3g A" % (r0["ipkmax"], r1["ipkmax"], q["ilim"]))
    return ok, "; ".join(out)


CASES = [
    ("boost_ccm op point", lambda: pcm_op(boost_pcm_ccm, boost_p(), "boost")),
    ("boost_ccm plant vs Ridley", lambda: pcm_plant(boost_pcm_ccm, boost_p(vin=8, rload=6), "boost")),
    ("boost_ccm loop gain", lambda: pcm_loop(boost_pcm_ccm, boost_p(), "boost")),
    ("boost_ccm slope comp -> Qp", lambda: pcm_subharmonic(boost_pcm_ccm, boost_p(vin=10), "boost", 12000.0)),
    ("boost_ccm DCM boundary", lambda: pcm_dcm(boost_pcm_ccm, boost_p(), 200.0)),
    ("boost_ccm startup", lambda: pcm_startup(boost_pcm_ccm, boost_p())),
    ("buck_pcm op point", lambda: pcm_op(buck_pcm_ccm, buck_p(), "buck")),
    ("buck_pcm plant vs Ridley", lambda: pcm_plant(buck_pcm_ccm, buck_p(vin=5), "buck")),
    ("buck_pcm loop gain", lambda: pcm_loop(buck_pcm_ccm, buck_p(), "buck")),
    ("buck_pcm slope comp -> Qp", lambda: pcm_subharmonic(buck_pcm_ccm, buck_p(vin=5), "buck", 15000.0)),
    ("buck_pcm DCM boundary", lambda: pcm_dcm(buck_pcm_ccm, buck_p(), 30.0)),
    ("buck_pcm startup (ss on vc, ref)", lambda: (lambda a, b: (a[0] and b[0], a[1] + " | ref: " + b[1]))(
        pcm_startup(buck_pcm_ccm, buck_p()), pcm_startup(buck_pcm_ccm, buck_p(), ss_mode="ref"))),
    ("buck_vmc op point CCM, DCM", vmc_op),
    ("buck_vmc plant, type III loop", vmc_plant_loop),
    ("buck_vmc DCM plant", vmc_dcm_plant),
    ("buck_vmc type III removed", vmc_type3_removed),
    ("buck_vmc gm EA loop", vmc_gm_ea),
    ("buck_vmc startup, ilim", vmc_startup),
]

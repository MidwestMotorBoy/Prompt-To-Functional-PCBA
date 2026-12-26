"""Known answers for the DCM peak-current boost model and the loop figures."""
import cmath, math
from models import boost_pcm_dcm as m
from simlib import runner, loop as lf

P = dict(vin=12, L=33e-6, fs=100e3, rs=0.047, A=5.5, vc0=0.7, sramp=0, gm=230e-6, ro=5e6, vref=1.6, rc=10e3,
         cc=47e-9, cp=0, cout=2.1e-6, esr=1e-6, rload=6840, rtop=1.08e6, rbot=10.2e3, isrc=15e-6, isnk=12e-6,
         vlim=0.11, ovlo=0.08, css=100e-9, iss=10e-6, vss_full=1.25, vclamp_off=0.05)


def closed_T(p, vo, f):
    """T = gm * Zc * Hdiv * Gvc for the lossless DCM boost (linearised by hand)."""
    s = 2j * math.pi * f
    rt = 1 / (1 / p["rload"] + 1 / (p["rtop"] + p["rbot"]))
    io = vo / rt
    vi = p["vin"]
    kden = p["A"] * p["rs"] + p["A"] * p["sramp"] * p["L"] / vi
    ipk = math.sqrt(2 * io * (vo - vi) / (p["L"] * p["fs"]))
    g_c = 2 * io / (ipk * kden)                     # dId/dVc
    g_o = io / (vo - vi)                            # -dId/dVo
    gvc = g_c / (1 / rt + g_o + s * p["cout"])
    zc = 1 / (1 / p["ro"] + 1 / (p["rc"] + 1 / (s * p["cc"])))
    return p["gm"] * zc * p["rbot"] / (p["rtop"] + p["rbot"]) * gvc


def t_op_and_plant():
    r, _ = runner.run(m.deck(P), files=["loop.txt"])
    vt = P["vref"] * (1 + P["rtop"] / P["rbot"])
    rows = r["_files"]["loop.txt"]
    worst = 0
    for f0 in (3, 30, 300, 3000):
        row = min(rows, key=lambda x: abs(math.log(x[0] / f0)))
        t_sim = complex(row[1], row[3] if len(row) >= 4 else row[2])
        t_cf = closed_T(P, r["vout"], row[0])
        err_db = abs(20 * math.log10(abs(t_sim) / abs(t_cf)))
        err_ph = abs(math.degrees(cmath.phase(t_sim / t_cf)))
        worst = max(worst, err_db, err_ph / 10)
    ok = abs(r["vout"] - vt) / vt < 0.002 and worst < 0.05
    return ok, "Vout %.2f (divider %.2f); T vs closed form worst %.3f dB-equivalent at 3 Hz-3 kHz" % (r["vout"], vt, worst)


def t_figures_reproduce_research():
    """Research note 05 ran the placeholder constants (A = 1.3/0.11, gm 230 uS) and got fc 191 Hz, PM 36.5 deg."""
    p = dict(P, A=1.3 / 0.11, rload=1 / (1 / 6840 + 1 / 3.043e6), esr=0.005)
    r, _ = runner.run(m.deck(p), files=["loop.txt"])
    f = lf.figures(r["_files"]["loop.txt"])
    ok = abs(f["fc_hz"] - 191) < 3 and abs(f["pm_deg"] - 36.5) < 0.5
    return ok, "fc %.1f Hz (191), PM %.2f deg (36.5)" % (f["fc_hz"], f["pm_deg"])


def t_parameter_reaches_deck():
    """A parameter change must change the answer (the research run's first ngspice loop silently ignored 'alter')."""
    a = lf.figures(runner.run(m.deck(P), files=["loop.txt"])[0]["_files"]["loop.txt"])
    b = lf.figures(runner.run(m.deck(dict(P, rc=56e3, cc=27e-9)), files=["loop.txt"])[0]["_files"]["loop.txt"])
    ok = b["pm_deg"] - a["pm_deg"] > 20
    return ok, "PM %.1f -> %.1f deg with Rc 10k/47n -> 56k/27n" % (a["pm_deg"], b["pm_deg"])


def t_figures_synthetic():
    """Pure integrator times two poles: closed-form crossover and margins."""
    w0, p1 = 2 * math.pi * 1000, 2 * math.pi * 3000
    rows = []
    for i in range(500):
        f = 10 ** (0 + i * 5 / 499)
        s = 2j * math.pi * f
        t = (w0 / s) / (1 + s / p1) ** 2
        rows.append([f, t.real, t.imag])
    g = lf.figures(rows)
    # |T| = 1: solve numerically
    lo, hi = 1.0, 1e5
    for _ in range(100):
        mid = math.sqrt(lo * hi); s = 2j * math.pi * mid
        (lo, hi) = (mid, hi) if abs((w0 / s) / (1 + s / p1) ** 2) > 1 else (lo, mid)
    fc = lo; pm = 90 - 2 * math.degrees(math.atan(fc / 3000))
    f180 = 3000.0
    gm = -20 * math.log10(abs((w0 / (2j * math.pi * f180)) / (1 + 1j) ** 2))
    ok = abs(g["fc_hz"] / fc - 1) < 0.01 and abs(g["pm_deg"] - pm) < 0.3 and abs(g["gm_db"] - gm) < 0.1
    return ok, "fc %.1f/%.1f Hz, PM %.2f/%.2f, GM %.2f/%.2f dB (tool/closed form)" % (g["fc_hz"], fc, g["pm_deg"], pm, g["gm_db"], gm)


def t_startup_settles():
    r, _ = runner.run(m.deck(dict(P, rc=56e3, cc=27e-9), "startup"))
    vt = P["vref"] * (1 + P["rtop"] / P["rbot"])
    ok = abs(r["vend"] - vt) / vt < 0.01 and r["vmax"] < vt * 1.08 and r["ipkmax"] <= P["vlim"] / P["rs"] * 1.001
    return ok, "end %.1f V (target %.1f), peak %.1f V, Ipk max %.2f A (limit %.2f)" % (r["vend"], vt, r["vmax"], r["ipkmax"], P["vlim"] / P["rs"])


def t_broken_deck_fails():
    try:
        runner.run("* broken\nR1 a 0 1k\n.control\nop\nprint v(nonexistent)\n.endc\n.end\n")
    except runner.SimError:
        return True, "a deck with no RESULT raises SimError"
    return False, "a broken deck did not raise"


CASES = [("op point and T vs closed form", t_op_and_plant), ("reproduces research run", t_figures_reproduce_research),
         ("parameter reaches deck", t_parameter_reaches_deck), ("loop figures synthetic", t_figures_synthetic),
         ("startup settles, current limit holds", t_startup_settles), ("broken deck fails loudly", t_broken_deck_fails)]

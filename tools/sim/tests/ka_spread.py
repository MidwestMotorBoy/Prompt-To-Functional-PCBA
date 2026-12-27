"""Known answers for the spread check (simlib/tolerance.py, checks/spread.py): closed-form worst case, a tolerance
that must change the answer, ngspice agreeing with the Python worst case to 1e-6, the quote and part-number parsers,
seeded Monte Carlo, joint against independent comparison, and spread.run on a small synthetic design."""
import itertools, math, os, tempfile
from simlib import tolerance as T, runner


def _div(tol_r=0.01, vin=10.0):
    rt = T.Leaf("Rt", 10e3, 10e3 * (1 - tol_r), 10e3 * (1 + tol_r), src="part:Rt")
    rb = T.Leaf("Rb", 10e3, 10e3 * (1 - tol_r), 10e3 * (1 + tol_r), src="part:Rb")
    return T.Expr("VIN * Rb / (Rt + Rb)", {"VIN": vin, "Rt": rt, "Rb": rb}, "div")


def closed_form_divider():
    w = T.worst_case(_div())
    hi, lo = 10 * 1.01 / (0.99 + 1.01), 10 * 0.99 / (1.01 + 0.99)          # 5.05, 4.95
    ok = abs(w["max"] - hi) < 1e-12 and abs(w["min"] - lo) < 1e-12 and w["at_max"]["Rb"] > w["at_max"]["Rt"]
    # feedback form with a reference range: VFB (1 + Rt / Rb), max at VFB max, Rt high, Rb low
    vfb = T.Leaf("VFB", 1.6, 1.569, 1.631)
    rt = T.Leaf("Rt", 1.08e6, 1.08e6 * 0.99, 1.08e6 * 1.01, src="part:Rt")
    rb = T.Leaf("Rb", 10.2e3, 10.2e3 * 0.99, 10.2e3 * 1.01, src="part:Rb")
    f = T.worst_case(T.Expr("VFB * (1 + Rt / Rb)", {"VFB": vfb, "Rt": rt, "Rb": rb}))
    fmax = 1.631 * (1 + 1.08e6 * 1.01 / (10.2e3 * 0.99))
    fmin = 1.569 * (1 + 1.08e6 * 0.99 / (10.2e3 * 1.01))
    ok = ok and abs(f["max"] / fmax - 1) < 1e-12 and abs(f["min"] / fmin - 1) < 1e-12
    return ok, "divider %.6f..%.6f (want 4.95..5.05); feedback %.5f..%.5f V (want %.5f..%.5f)" % (
        w["min"], w["max"], f["min"], f["max"], fmin, fmax)


def tolerance_changes_result():
    s = {}
    for t in (0.0, 0.01, 0.05):
        w = T.worst_case(_div(t))
        s[t] = w["max"] - w["min"]
    ok = s[0.0] == 0.0 and s[0.01] > 0 and abs(s[0.05] / s[0.01] - 5) < 0.02
    # through the real part reader too: '1 %' in the MPN against a 5 % policy for the same resistor
    a = T.part_tolerance({"lib": "Device:R", "value": "10k", "fields": {"MPN": "0603 1 % 10k"}}, {"R": "5%"})
    b = T.part_tolerance({"lib": "Device:R", "value": "10k", "fields": {"MPN": "generic"}}, {"R": "5%"})
    ok = ok and a[0] == 0.01 and b[0] == 0.05 and "policy" in b[2] and "MPN text" in a[2]
    return ok, "span 0 / 1 / 5 %%: %.4g / %.4g / %.4g V; MPN '1 %%' -> %g, no text -> policy %g" % (
        s[0.0], s[0.01], s[0.05], a[0], b[0])


FB_DECK = """* feedback divider, exact: FBX held at VFB, the current through Rbot pushed into the top of the string
.param vfb=1.6 r1=360e3 r2=360e3 r3=360e3 rb=10.2e3
Vref fb 0 {vfb}
Rb fb n1 {rb}
Vsense n1 0 0
F1 0 hv Vsense 1
R1 hv a {r1}
R2 a b {r2}
R3 b fb {r3}
.control
set numdgt=15
set appendwrite
op
wrdata corners.txt v(hv)
%s
echo "RESULT n=%d"
.endc
.end
"""


def _fb_leaves():
    L = [T.Leaf("vfb", 1.6, 1.569, 1.631)]
    for n, v in (("r1", 360e3), ("r2", 360e3), ("r3", 360e3), ("rb", 10.2e3)):
        L.append(T.Leaf(n, v, v * 0.99, v * 1.01, src="part:" + n))
    return L


def ngspice_agrees():
    if not runner.have_ngspice():
        return False, "ngspice not installed"
    L = _fb_leaves()
    e = T.Expr("vfb * (1 + (r1 + r2 + r3) / rb)", {l.id: l for l in L}, "hv")
    w = T.worst_case(e)
    verts = list(itertools.product(*[(l.lo, l.hi) for l in L]))
    corners = [w["at_min"], w["at_max"]] + [dict(zip([l.id for l in L], v)) for v in verts]
    # alterparam only takes effect after reset (and `alter` on a device must come after reset, not before): every
    # corner sets every parameter, then resets, then runs op
    body = "\n".join("\n".join("alterparam %s = %.17g" % (k, x[k]) for k in sorted(x)) + "\nreset\nop\nwrdata corners.txt v(hv)"
                     for x in corners)
    res, _ = runner.run(FB_DECK % (body, len(corners)), files=["corners.txt"])
    vals = [r[-1] for r in res["_files"]["corners.txt"]]
    nom, sp = vals[0], vals[1:]
    if len(sp) != len(corners):
        return False, "ngspice wrote %d corner rows, expected %d" % (len(sp), len(corners))
    py = [e.eval(x) for x in corners]
    err = max(abs(a / b - 1) for a, b in zip(sp, py))
    spmax, spmin = max(sp[2:]), min(sp[2:])
    changed = abs(sp[1] / nom - 1) > 1e-3                       # the parameters really were altered
    ok = (err < 1e-6 and abs(spmax / w["max"] - 1) < 1e-6 and abs(spmin / w["min"] - 1) < 1e-6 and changed
          and abs(nom / e.eval({}) - 1) < 1e-6)
    return ok, "ngspice %d corners, worst relative difference to Python %.2g; ngspice max over all 32 vertices %.6f " \
               "V = Python worst case %.6f V; min %.6f = %.6f" % (len(sp), err, spmax, w["max"], spmin, w["min"])


def quote_parser():
    cases = [  # (value, quote, kind, lo, hi)
        (1.6, "fetch summary: FBX regulation voltage (positive) 1.569 1.6 1.631 V", "range", 1.569, 1.631),
        (0.1, "fetch summary: SENSE current limit threshold 100 110 120 mV", "is_min", 0.1, 0.1),
        (0.12, "fetch summary: SENSE current limit threshold 100 110 120 mV", "is_max", 0.12, 0.12),
        (6000, "High-side current limit (max inductor peak current) 4 5 6 A (section 5.5, web viewer)", "is_max", 6000, 6000),
        (8, "fetch summary: FBX overvoltage lockout 6 8 10 % above 1.6 V", "range", 6, 10),
        (20, "section 7.5: shunt amplifier gain 20 V/V typ, 18 to 22 for VSP 50 to 200 mV", "range", 18, 22),
        (1.0, "section 7.5 (document viewer): VDS overcurrent trip 0.8 min 1 typ", "min_only", 0.8, 1.0),
        (30, "UNVERIFIED from memory: hFE 30 to 240 at 50 mA, 10 V", "is_min", 30, 30),
        (140, "fetch summary: table 1, 100 kHz RT = 140k; 200 kHz 63.4k; 300 kHz 41.2k", "typ", 140, 140),
        (3.3, "KiCad library description: 3.3V fixed output", "typ", 3.3, 3.3),
        (2100, "section 7.5 (document viewer): fSW 1785 2100 2415 kHz (Y version)", "range", 1785, 2415),
    ]
    bad = []
    for v, q, kind, lo, hi in cases:
        b = T.fact_bounds(v, q)
        if b["kind"] != kind or abs(b["lo"] - lo) > 1e-9 * max(1, abs(lo)) or abs(b["hi"] - hi) > 1e-9 * max(1, abs(hi)):
            bad.append("%s -> %s %g..%g" % (q[-40:], b["kind"], b["lo"], b["hi"]))
    r = T.range_after("UNVERIFIED from memory of the series table: VRWM 180 V, VBR 201 to 222 V at 1 mA", "VBR")
    if not r or r[:2] != (201.0, 222.0):
        bad.append("VBR range %s" % (r,))
    return not bad, ("%d quotes read as expected" % len(cases)) if not bad else "; ".join(bad)


def part_codes():
    P = {"R": "1%", "C": "10%"}
    cases = [  # (lib, value, MPN, Notes, expected minus tolerance, source word)
        ("Device:R", "47m 1%", "1206 47 mohm 1 % 0.5 W current-sense", "", 0.01, "value"),
        ("Device:R", "360k", "1206 1 % 360k, 200 V working", "", 0.01, "MPN text"),
        ("Device:R", "10k", "0603WAF1002T5E", "", 0.01, "UniRoyal"),
        ("Device:R", "27R", "0402WGF270JTCE", "", 0.01, "UniRoyal"),
        ("Device:R", "10k", "RC0603JR-0710KL", "", 0.05, "Yageo RC"),
        ("Device:C", "100n 50V", "CC0603KRX7R9BB104", "", 0.10, "Yageo CC"),
        ("Device:C", "15p 50V", "0402CG150J500NT", "", 0.05, "Fenghua"),
        ("Device:C", "100n", "GRM3195C1H104JA05", "", 0.05, "Murata"),
        ("Device:C", "1n 50V", "CL10B102KB8NNNC", "", 0.10, "Samsung"),
        ("Device:C", "4.7u 16V", "0805 X7R 4.7 uF 16 V", "", 0.10, "class II"),
        ("Device:C", "10n", "1206 C0G 10 nF", "", 0.05, "C0G"),
        ("Device:C", "1p 50V", "GRM1555C1H1R0BA01D", "", 0.10, "Murata"),      # B = 0.1 pF on 1 pF: 10 %
        ("Device:L", "33u 2.6A", "SWRB1205S-330MT", "", 0.20, "inductance code"),
        ("Device:R", "1k", "", "", 0.01, "policy"),
    ]
    bad = []
    for lib, v, mpn, notes, want, word in cases:
        from simlib import values
        t = T.part_tolerance({"lib": lib, "value": v, "fields": {"MPN": mpn, "Notes": notes}}, P, values.parse(v))
        if t is None or abs(t[0] - want) > 1e-9 or word not in t[2]:
            bad.append("%s %s -> %s" % (v, mpn, t))
    none = T.part_tolerance({"lib": "Device:R", "value": "1k", "fields": {}}, {})
    if none is not None:
        bad.append("no text and no policy should give None, got %s" % (none,))
    return not bad, ("%d parts read as expected" % len(cases)) if not bad else "; ".join(bad)


def monte_carlo_seeded():
    e = _div(0.01)
    a = T.monte_carlo(e, 4000, 7, 3.0, "x")
    b = T.monte_carlo(e, 4000, 7, 3.0, "x")
    c = T.monte_carlo(e, 4000, 8, 3.0, "x")
    w = T.worst_case(e)
    # Vout = 10 Rb / (Rt + Rb): d Vout / Vout = (dRb - dRt) / 2, so sigma = 5 V * sqrt(2) * (0.01 / 3) / 2
    want = 5 * math.sqrt(2) * (0.01 / 3) / 2
    inside = w["min"] <= a["min"] and a["max"] <= w["max"]
    ok = a["samples"] == b["samples"] and a["samples"] != c["samples"] and inside and abs(a["sigma"] / want - 1) < 0.06
    return ok, "same seed same samples, other seed differs; sigma %.4g V (untruncated normal %.4g; truncation at 3 " \
               "sigma lowers it about 1.4 %%); samples inside the worst case: %s" % (a["sigma"], want, inside)


def joint_vs_independent():
    vfb = T.Leaf("VFB", 1.6, 1.569, 1.631)
    rt = T.Leaf("Rt", 1.08e6, 1.08e6 * 0.99, 1.08e6 * 1.01, src="part:Rt")
    rb = T.Leaf("Rb", 10.2e3, 10.2e3 * 0.99, 10.2e3 * 1.01, src="part:Rb")
    reg = T.Expr("VFB * (1 + Rt / Rb)", {"VFB": vfb, "Rt": rt, "Rb": rb}, "reg")
    lock = T.Expr("REG * 1.06", {"REG": reg}, "lock")
    j = T.worst_case(T.Diff(lock, reg))
    ind = T.worst_case(lock)["min"] - T.worst_case(reg)["max"]
    ok = abs(j["min"] - 0.06 * T.worst_case(reg)["min"]) < 1e-9 and ind < 0 < j["min"]
    return ok, "lockout 6 %% above regulation: joint margin %.4g V (= 6 %% of the lowest output), independent %.4g V" % (
        j["min"], ind)


class _FakeDesign:
    def __init__(self, path):
        self.path, self.name = path, "fake"
        self.netlist = {"comps": {
            "R1": {"lib": "Device:R", "value": "30k", "fields": {"MPN": "0603WAF3002T5E"}},
            "R2": {"lib": "Device:R", "value": "10k", "fields": {"MPN": "unknown"}},
            "C1": {"lib": "Device:C", "value": "10u 25V", "fields": {}}}, "nets": {}}
        self.constraints = {"nets": {"OUT": {"max_v": 3.5}}, "expect": {
            "OUT": {"expr": "VREF * (1 + Rtop / Rbot)", "bind": {"VREF": "IC.VREF", "Rtop": "R1", "Rbot": "R2"},
                    "target": 3.2, "tol": 0.03, "unit": "V", "at": None}}}
        self.limits = {"IC": {"part": "IC", "facts": {"VREF": {"value": 0.8, "quote": "VREF 0.792 0.8 0.808 V"},
                                                      "ILIM": {"value": 2.0, "quote": "current limit 2 A"}}}}


def spread_run_synthetic():
    from checks import spread
    with tempfile.TemporaryDirectory() as tmp:
        d = _FakeDesign(tmp)
        entry = {"kind": "spread", "policy": {"R": "2%"}, "mc": {"n": 2000, "seed": 3},
                 "windows": [{"id": "out", "name": "out", "unit": "V", "expr": "V", "bind": {"V": "expect:OUT"},
                              "require": [{"lt": "net_max:OUT"}, {"lt": "rating:C1"}]},
                             {"id": "il", "name": "il", "unit": "A", "expr": "I", "bind": {"I": "IC.ILIM"}}]}
        rows = {r["metric"]: r for r in spread.run(entry, d, None)}
    # OUT = 0.8 (1 + 3) = 3.2; worst case 0.808 * (1 + 3 * 1.01 / 0.98) = 3.3060, 0.792 * (1 + 3 * 0.99 / 1.02) = 3.0981
    hi = 0.808 * (1 + 3 * 1.01 / 0.98)
    lo = 0.792 * (1 + 3 * 0.99 / 1.02)
    mx, mn = rows["OUT wc_max"], rows["OUT wc_min"]
    # 3.2 V +-3 % is 3.104..3.296 V: both worst-case rows must fail, the 3-sigma rows pass
    ok = (abs(mx["value"] - hi) < 1e-6 and abs(mn["value"] - lo) < 1e-6 and mx["pass"] is False and mn["pass"] is False
          and rows["OUT mc_+3s"]["pass"] is True
          and "UniRoyal" in mx["note"] and "policy R 2%" in mx["note"] and "quote min/typ/max" in mx["note"]
          and rows["out < net_max:OUT wc"]["pass"] is True and rows["out < rating:C1 wc"]["limit"] == 25
          and "typ only" in rows["il nominal"]["note"] + "".join(r["note"] for r in rows.values() if r["metric"].startswith("il")))
    return ok, "synthetic board: OUT %.5f..%.5f V (want %.5f..%.5f, outside 3.2 V +-3 %%: fails), sources named" % (
        mn["value"], mx["value"], lo, hi)


CASES = [("worst case, closed-form divider", closed_form_divider),
         ("a tolerance changes the answer", tolerance_changes_result),
         ("ngspice corners = Python, 1e-6", ngspice_agrees),
         ("datasheet quote bounds", quote_parser),
         ("part tolerance from text and codes", part_codes),
         ("seeded Monte Carlo", monte_carlo_seeded),
         ("joint against independent", joint_vs_independent),
         ("spread.run on a synthetic board", spread_run_synthetic)]

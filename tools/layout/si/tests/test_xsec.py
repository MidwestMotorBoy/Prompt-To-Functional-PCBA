"""test_xsec.py: known-answer tests of the 2-D field solver (xsec.py), the stack reader and the width synthesis.
Run: python3 tools/layout/si/tests/test_xsec.py (or pytest). No KiCad. About 35 s on one core.

Known answers and the largest error measured on 2026-12-26 at the default mesh (FINE 20, RATIO 1.10, WALL 50,
Richardson on) - the asserts allow about twice that:
  Hammerstad-Jensen microstrip, zero thickness (own code, closed.py)  Z0 0.18 %, eeff 0.22 %   (assert 0.4 %)
  scikit-rf MLine (Hammerstad-Jensen with its thickness correction)    Z0 0.15 %                (assert 0.5 %)
  Cohn exact stripline, zero thickness (conformal mapping)             Z0 0.13 %                (assert 0.3 %)
  Cohn exact edge-coupled stripline, zero thickness                    Zodd, Zeven 0.16 %       (assert 0.3 %)
  Kirschning-Jansen coupled microstrip, zero thickness (own code)      Zodd, Zeven 0.67 %, eeff 0.56 % (assert 1.2 %)
  scikit-rf CPW with metal backside (conductor-backed CPW)             Z0 1.8 %                 (assert 2.5 %)
KJ claims about 1 % itself; the CBCPW closed form is the approximate one there (the solver does not move with a
finer mesh: 69.37 ohm at FINE 20 and 40 against 70.63)."""
import math, os, sys, json, tempfile, shutil, subprocess
import warnings
HERE = os.path.dirname(os.path.abspath(__file__))
SI = os.path.join(HERE, "..")
sys.path.insert(0, SI)
import xsec, closed, lines

REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))


def rel(a, b): return abs(a / b - 1)


def test_hammerstad_jensen_zero_thickness():
    # widths, heights and er spread wide on purpose: a dielectric height off by one cell shows here
    for w, h, er in [(0.1, 0.2, 4.4), (0.3, 0.2104, 4.4), (1.0, 0.2, 4.4), (3, 1.5, 4.4), (0.5, 0.1, 10), (0.36, 0.2104, 1.0), (4.0, 0.2, 3.0)]:
        a = closed.hammerstad_jensen(w, h, er); r = xsec.microstrip(w, h, 0, er)
        assert rel(r["Z0"], a["Z0"]) < 0.004, (w, h, er, r, a)
        assert rel(r["eeff"], a["eeff"]) < 0.004, (w, h, er, r, a)


def test_scikit_rf_mline_with_thickness():
    warnings.simplefilter("ignore")
    import skrf
    from skrf.media import MLine
    f = skrf.Frequency(1, 1, 1, unit="MHz")
    for w, h, t, er in [(0.30, 0.2104, 0.035, 4.4), (0.36, 0.2104, 0.035, 4.4), (0.15, 0.2104, 0.035, 4.4), (1.0, 1.0, 0.035, 4.4), (0.5, 0.2, 0.07, 3.5)]:
        m = MLine(frequency=f, w=w * 1e-3, h=h * 1e-3, t=t * 1e-3, ep_r=er, model="hammerstadjensen", disp="none", diel="frequencyinvariant", tand=0, rough=0)
        z = float(abs(m.z0_characteristic.ravel()[0]))
        r = xsec.microstrip(w, h, t, er)
        assert rel(r["Z0"], z) < 0.005, (w, h, t, er, r["Z0"], z)


def test_cohn_stripline_exact():
    for w, b, er in [(0.1, 0.5, 4.4), (0.2, 0.5, 4.0), (0.5, 0.5, 4.0), (1.0, 0.4, 3.0), (0.05, 1.0, 4.4)]:
        a = closed.cohn_stripline(w, b, er); r = xsec.stripline(w, b / 2, b / 2, 0, er)
        assert rel(r["Z0"], a["Z0"]) < 0.003, (w, b, er, r, a)
        assert abs(r["eeff"] - er) < 1e-6                       # homogeneous: eeff is er exactly


def test_cohn_coupled_stripline_exact():
    for w, s, b in [(0.1, 0.1, 0.5), (0.2, 0.15, 0.5), (0.3, 0.5, 0.5), (0.1, 0.05, 0.3), (0.15, 0.3, 1.0)]:
        a = closed.cohn_coupled_stripline(w, s, b, 4.0); r = xsec.stripline(w, b / 2, b / 2, 0, 4.0, s=s)
        assert rel(r["Zodd"], a["Zodd"]) < 0.003 and rel(r["Zeven"], a["Zeven"]) < 0.003, (w, s, b, r, a)
        assert abs(r["Zdiff"] - 2 * r["Zodd"]) < 1e-9 and abs(r["Zcomm"] - r["Zeven"] / 2) < 1e-9


def test_kirschning_jansen_coupled_microstrip():
    for u in (0.2, 0.5, 1, 2, 5):
        for g in (0.2, 0.5, 1, 2):
            for er in (2.2, 4.4, 10):
                a = closed.kirschning_jansen(u, g, 1.0, er); r = xsec.microstrip(u, 1.0, 0, er, s=g)
                assert rel(r["Zodd"], a["Zodd"]) < 0.012 and rel(r["Zeven"], a["Zeven"]) < 0.012, (u, g, er, r, a)
                assert rel(r["eeff_odd"], a["eeff_odd"]) < 0.012 and rel(r["eeff_even"], a["eeff_even"]) < 0.012, (u, g, er, r, a)


def test_conductor_backed_cpw():
    warnings.simplefilter("ignore")
    import skrf
    from skrf.media import CPW
    f = skrf.Frequency(1, 1, 1, unit="MHz")
    for w, g, h in [(0.3, 0.15, 0.2104), (0.5, 0.2, 1.0), (1.0, 0.2, 1.5), (0.2, 0.3, 0.2)]:
        c = CPW(frequency=f, w=w * 1e-3, s=g * 1e-3, h=h * 1e-3, ep_r=4.4, t=None, has_metal_backside=True, rho=None, tand=0, diel="frequencyinvariant")
        z = float(abs(c.z0_characteristic.ravel()[0]))
        r = xsec.solve(xsec.outer_section(w, [(h, 4.4)], 0, cpw_gap=g, cpw_w=20 * h))
        assert rel(r["Z0"], z) < 0.025, (w, g, h, r["Z0"], z)


def test_homogeneous_and_symmetry():
    # a microstrip buried in one dielectric everywhere: eeff = er, Z = Z(air) / sqrt(er)
    w, h, er = 0.3, 0.2, 4.0
    air = xsec.solve(xsec.build(w, 0.035, ([(h, 1.0)], True), ([], False)))
    sec = xsec.build(w, 0.035, ([(h, er)], True), ([(50.0, er)], False), around_er=er)
    r = xsec.solve(sec)
    assert abs(r["eeff"] - er) < 1e-3 and rel(r["Z0"], air["Z0"] / math.sqrt(er)) < 2e-3, (r, air)
    # asymmetric stripline: swapping the two heights (zero thickness) gives the same line
    a = xsec.stripline(0.2, 0.2, 0.6, 0, 4.2); b = xsec.stripline(0.2, 0.6, 0.2, 0, 4.2)
    assert rel(a["Z0"], b["Z0"]) < 1e-3
    # moving the track off centre lowers Z (closer to one plane)
    c = xsec.stripline(0.2, 0.4, 0.4, 0, 4.2)
    assert a["Z0"] < c["Z0"]


def test_mask_and_etch_directions():
    bare = xsec.microstrip(0.36, 0.2104, 0.035, 4.4)
    mask = xsec.microstrip(0.36, 0.2104, 0.035, 4.4, mask_t=0.015, mask_er=3.8)
    assert 0.5 < bare["Z0"] - mask["Z0"] < 3.0, (bare, mask)        # a thin mask takes 1 to 2 ohm off a 50 ohm line
    trap = xsec.microstrip(0.36, 0.2104, 0.035, 4.4, w_top=0.32)
    narrow = xsec.microstrip(0.32, 0.2104, 0.035, 4.4)
    assert bare["Z0"] < trap["Z0"] < narrow["Z0"]
    pb = xsec.microstrip(0.25, 0.2104, 0.035, 4.4, s=0.15); pm = xsec.microstrip(0.25, 0.2104, 0.035, 4.4, s=0.15, mask_t=0.01)
    assert pm["Zdiff"] < pb["Zdiff"]


def test_stack_reader_and_sections():
    m = lines.Lines.from_board(os.path.join(REPO, "tools/layout/boards/usbdev/template/board.kicad_pcb"))
    assert m.source == "board" and m.refs == ["In1.Cu", "In2.Cu"]
    a = m.section_args("F.Cu")
    assert a["down"] == ([(0.2104, 4.4)], True) and a["up"] == ([], False) and a["mask"] == (0.01, 3.8) and a["t"] == 0.035
    b = m.section_args("B.Cu")
    assert b["down"] == ([(0.2104, 4.4)], True) and b["mask"] == (0.01, 3.8)     # mirror of F.Cu
    assert m.key("F.Cu") == m.key("B.Cu")
    # the same line from the generic builder: the stack reader adds nothing of its own
    r = m.z_pair("F.Cu", 0.25, 0.15); d = xsec.microstrip(0.25, 0.2104, 0.035, 4.4, s=0.15, mask_t=0.01, mask_er=3.8)
    assert abs(r["Zdiff"] - d["Zdiff"]) < 1e-6
    # a board without a stack-up block gets the default stack and says so
    t = os.path.join(REPO, "tools/layout/grade/tests/boards/pair.kicad_pcb")
    m2 = lines.Lines.from_board(t)
    assert m2.source.startswith("JLC04161H-7628") and m2.refs == ["In1.Cu"]
    assert m2.section_args("B.Cu")["down"][0][0] == (0.2104, 4.4) and m2.section_args("B.Cu")["down"][1]     # B.Cu sees In1 through In2 (signal)
    # explicit references
    m3 = lines.Lines.from_board(t, refs=["In1.Cu", "In2.Cu"])
    assert m3.section_args("B.Cu")["down"] == ([(0.2104, 4.4)], True)


def test_width_synthesis():
    m = lines.Lines.default()
    w = m.width_for("F.Cu", z0=50); assert abs(m.z_single("F.Cu", w)["Z0"] - 50) < 0.05
    w = m.width_for("F.Cu", zdiff=90, gap=0.15); assert abs(m.z_pair("F.Cu", w, 0.15)["Zdiff"] - 90) < 0.05
    assert m.width_for("F.Cu", z0=500) is None


def test_zcalc_write_pro():
    d = tempfile.mkdtemp()
    try:
        src = os.path.join(REPO, "tools/layout/boards/usbdev/template")
        for f in ("board.kicad_pcb", "board.kicad_pro"): shutil.copy(os.path.join(src, f), d)
        out = subprocess.run([sys.executable, os.path.join(SI, "zcalc.py"), os.path.join(d, "board.kicad_pcb"), "--diff", "90", "--layers", "F.Cu",
                              "--write-pro", "--class", "USB"], capture_output=True, text=True, timeout=300).stdout
        assert "ZSTACK board stack-up block" in out and "ZDIFF F.Cu 90 ohm" in out, out
        P = json.load(open(os.path.join(d, "board.kicad_pro")))
        c = next(x for x in P["net_settings"]["classes"] if x["name"] == "USB")
        assert c["diff_pair_gap"] == 0.15 and 0.24 < c["diff_pair_width"] < 0.28 and c["track_width"] == c["diff_pair_width"], c
    finally:
        shutil.rmtree(d)


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f): f(); n += 1; print("ok  ", k)
    print(n, "tests passed")

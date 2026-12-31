"""test_rules.py: checks rules_check.py against the hand-made boards in boards/ (make_boards.py states every distance)
and score.py's budget points against numbers worked by hand. Run: python3 tools/layout/grade/tests/test_rules.py
(or pytest). No KiCad."""
import json, math, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rules_check as RC

def run(board, rules, stage="routed"):
    B = RC.Board(os.path.join(HERE, "boards", board + ".kicad_pcb"))
    return RC.run(B, rules, stage), B

def C(rec, name):
    return next(c for c in rec["checks"] if c["name"] == name)

def near(a, b, tol=0.011):
    return abs(a - b) <= tol

def test_diff_pair_skew_len_gap_plane():
    r = [dict(kind="diff_pair", nets=["D_P", "D_N"], skew_mm_max=1.0, len_mm_max=60, vias_max=0, gap_mm=0.2, hard=True),
         dict(kind="diff_pair", nets=["D_P", "D_N"], skew_mm_max=2.0, id="loose")]
    (a, b), B = run("pair", r)
    assert B.planes == ["In1.Cu"]
    assert a["ok"] is False and b["ok"] is True
    assert near(C(a, "skew")["measured"], 1.5) and C(a, "skew")["ok"] is False and C(b, "skew")["ok"] is True
    assert near(C(a, "len")["measured"], 21.5) and C(a, "len")["ok"] is True
    assert C(a, "vias")["measured"] == 0 and C(a, "layers")["ok"] is True
    assert near(C(a, "gap")["measured"], 20 / 21.5, 0.01) and C(a, "gap")["ok"] is True       # D_N: 20 of its 21.5 mm beside D_P
    assert C(a, "plane")["ok"] is True and C(a, "plane")["measured"] == 0
    assert a["measured"] == 1.5 and a["limit"] == 1.0 and near(a["ratio"], 1.5)             # the failing check is the headline

def test_diff_pair_split_plane():
    (a,), _ = run("pair_split", [dict(kind="diff_pair", nets=["D_P", "D_N"], skew_mm_max=2.0)])
    p = C(a, "plane")
    assert a["ok"] is False and p["ok"] is False and near(p["measured"], 0.4)
    assert near(p["where"]["x"], 20.0, 0.05) and p["where"]["layer"] == "In1.Cu"
    (a,), _ = run("pair_split", [dict(kind="diff_pair", nets=["D_P", "D_N"], skew_mm_max=2.0, plane=False)])
    assert a["ok"] is True

def test_diff_pair_vias_layers_gap():
    (a,), _ = run("pair_vias", [dict(kind="diff_pair", nets=["D_P", "D_N"], skew_mm_max=2.0, vias_max=1, gap_mm=0.2)])
    assert near(C(a, "skew")["measured"], 1.5) and C(a, "skew")["ok"] is True                # 5 + 10 (bottom) + 5 + 1.5 = 21.5
    assert C(a, "vias")["measured"] == 2 and C(a, "vias")["ok"] is False
    assert C(a, "layers")["ok"] is False
    assert near(C(a, "gap")["measured"], 10 / 21.5, 0.01) and C(a, "gap")["ok"] is False     # D_N: 10 of 21.5 mm beside D_P
    assert C(a, "plane")["ok"] is False and near(C(a, "plane")["measured"], 7.4, 0.05)      # the bottom run has no pour over it: 10 mm less 1.3 mm at each via

def test_clearance():
    r = [dict(kind="clearance", nets=["HV", "HV2"], to="*", mm_min=1.5, hard=True),
         dict(kind="clearance", nets=["HV", "HV2"], mm_min=0.6, id="c06"),
         dict(kind="clearance", nets=["HV", "HV2"], mm_min=1.5, layers=["F.Cu"], id="top"),
         dict(kind="clearance", nets=["HV"], to=["GND"], mm_min=1.5, id="gnd"),
         dict(kind="clearance", nets=["HV"], to=["GND"], mm_min=1.5, ignore=["R1"], id="gnd-noR1"),
         dict(kind="clearance", nets=["HV"], mm_min=1.5, id="alone")]
    out, _ = run("hv", r); a, c06, top, gnd, gnd2, alone = out
    c = C(a, "clearance")                      # worst of all layers: the HV via (0.6) to the AUX track on In2.Cu, 1 - 0.3 - 0.1
    assert a["ok"] is False and near(c["measured"], 0.6) and c["where"]["layer"] == "In2.Cu" and near(c["where"]["x"], 30.6, 0.02)
    assert "AUX" in c["text"] and "5 pairs" in c["text"]      # In2: via and track to AUX; F.Cu: SIG track, SIG via, GND pad
    assert c06["ok"] is True
    t = C(top, "clearance")                    # F.Cu only: the SIG via, 1.4 - 0.25 - 0.3
    assert near(t["measured"], 0.85) and near(t["where"]["x"], 20, 0.02) and near(t["where"]["y"], 19.325, 0.02) and t["where"]["layer"] == "F.Cu"
    assert near(C(gnd, "clearance")["measured"], 1.35) and gnd["ok"] is False and "R1.1" in C(gnd, "clearance")["text"]
    assert near(C(gnd2, "clearance")["measured"], 2.7) and gnd2["ok"] is True                # the zone, from the via's edge
    assert near(C(alone, "clearance")["measured"], 0.35)                                     # HV2 counts as another net here

def test_clearance_on_a_layer_the_nets_keep_off():
    (off, both), _ = run("hv", [dict(kind="clearance", nets=["HV2"], mm_min=1.5, layers=["In1.Cu"], hard=True), dict(kind="clearance", nets=["NOPE"], mm_min=1.5, layers=["In1.Cu"])])
    assert off["ok"] is True and "no copper" in C(off, "clearance")["show"]
    assert both["ok"] is not True and both.get("error")        # a net that is not on the board is still an error

def test_clearance_without_copper_on_the_layer():
    L = next(l for l in ("In1.Cu", "In2.Cu", "B.Cu") if run("hv", [dict(kind="clearance", nets=["HV2"], mm_min=1.5, layers=[l])])[0][0]["ok"])
    assert L                                                                                 # nothing there to be near: met, not an error


def test_near_decouple():
    r = [dict(kind="decouple", pin="U1.VDD", cap="C5", mm_max=3), dict(kind="decouple", pin="U1.1", cap="C5", mm_max=1.5, id="tight"),
         dict(kind="decouple", pin="U1.VDD", cap="C6", mm_max=3), dict(kind="decouple", pin="U1.VDD", cap="C7", mm_max=8),
         dict(kind="near", part="Y1", to="U1.XIN", mm_max=6, hard=True), dict(kind="near", part="Y1", to="U1.XIN", mm_max=2, id="n2"),
         dict(kind="near", part="C6", to="U1", mm_max=2, id="refs"), dict(kind="near", part="TP1", to="U1.CLK", mm_max=3, id="pinname")]
    out, _ = run("misc", r); c5, tight, c6, c7, y1, y2, refs, pn = out
    assert c5["ok"] is True and near(C(c5, "distance")["measured"], 2.0) and near(C(c5, "return")["measured"], 0.8)
    assert tight["ok"] is False and C(tight, "return")["ok"] is True
    assert c6["ok"] is False and near(C(c6, "distance")["measured"], 5.0) and C(c6, "return")["ok"] is False and near(C(c6, "return")["measured"], 6.0, 0.01)
    assert c7["ok"] is True and C(c7, "return")["measured"] == 0 and "pour" in C(c7, "return")["text"]
    assert y1["ok"] is True and near(C(y1, "distance")["measured"], 3.0) and y2["ok"] is False      # the crystal is turned 90 degrees
    assert near(C(refs, "distance")["measured"], 5.0)
    assert near(C(pn, "distance")["measured"], 2.83, 0.01)                                   # 'PA8/CLK' pin name; (48,55) to (50,53)
    out, _ = run("misc", r, stage="placed")
    assert out[0]["ok"] is True and C(out[0], "return")["ok"] is None and out[2]["ok"] is False

def test_no_cross_keepout_len():
    r = [dict(kind="no_cross", under=["Y1", "C5"], allow_nets=["XIN", "XOUT", "GND"]),
         dict(kind="no_cross", under=["Y1"], layers=["F.Cu"], id="top"), dict(kind="no_cross", under=["Y1"], allow_nets=["XIN", "XOUT", "SIG"], id="allow"),
         dict(kind="no_cross", under=["Y1"], id="own-nets"),
         dict(kind="keepout", box_mm=[60, 40, 70, 48], layers="*", what=["copper", "parts"], hard=True),
         dict(kind="keepout", box_mm=[46, 49, 49, 51], id="c5"), dict(kind="keepout", box_mm=[46, 49, 49, 51], what=["parts"], allow_parts=["C5"], id="allow-c5"),
         dict(kind="len", nets=["XIN", "CLK"], mm_max=15), dict(kind="len", nets=["CLK"], mm_max=8, id="tight"),
         dict(kind="len", nets=["CLK"], mm_max=5, **{"from": "U1.CLK", "to": "TP1"}, id="fromto"), dict(kind="len", nets=["VDD"], mm_max=5, id="unrouted")]
    out, _ = run("misc", r); nc, top, allow, own, ko, koc5, koal, ln, tight, ft, unr = out
    assert nc["ok"] is False and near(nc["measured"], 2.2) and "1 vias" in nc["unit"]      # 2.0 mm inside + 0.1 each side
    assert top["ok"] is False and "SIG" in C(top, "crossing")["text"]                        # the through via counts on every layer
    assert allow["ok"] is True and own["ok"] is False
    assert ko["ok"] is True and koc5["ok"] is False and C(koc5, "parts")["measured"] == 1 and C(koc5, "copper")["measured"] == 7 and koal["ok"] is True
    assert ln["ok"] is True and near(C(ln, "len XIN")["measured"], 3.0) and near(C(ln, "len CLK")["measured"], 9.0)      # through the T joint
    assert tight["ok"] is False and near(C(ft, "len CLK")["measured"], 4.0) and ft["ok"] is True
    assert unr["ok"] is False and "not routed" in unr["error"]
    out, _ = run("misc", r, stage="placed")
    assert out[0].get("skipped") and out[7].get("skipped") and out[4]["ok"] is True

def test_bad_rules_are_errors():
    out, _ = run("hv", [dict(kind="clearance", nets=["NOPE"], mm_min=1), dict(kind="clearance", nets=["HV"], mm_mim=1.5), dict(kind="wiggle"), dict(kind="near", part="R1")])
    assert all(x["ok"] is False and x["error"] for x in out)
    assert "mm_mim" in out[1]["error"] and "missing" in out[3]["error"]

def test_cli_and_exit_code():
    with tempfile.TemporaryDirectory() as d:
        bj = os.path.join(d, "b.json"); oj = os.path.join(d, "rules.json")
        json.dump(dict(rules=[dict(kind="clearance", nets=["HV"], mm_min=1.5, hard=True), dict(kind="clearance", nets=["HV"], mm_min=0.3)]), open(bj, "w"))
        p = subprocess.run([sys.executable, os.path.join(HERE, "..", "rules_check.py"), os.path.join(HERE, "boards", "hv.kicad_pcb"), bj, "--out", oj], capture_output=True, text=True)
        assert p.returncode == 1 and p.stdout.splitlines()[0].startswith("RULE FAIL  hard clearance:HV:") and "RULES 0 of 1 hard met, 1 of 1 soft met" in p.stdout
        J = json.load(open(oj)); assert [x["ok"] for x in J["rules"]] == [False, True] and J["planes"] == ["In1.Cu"]

# ---------------------------------------------------------------- EMC kinds (rules_emc.py): seeded faults, each fixed
ESD = dict(kind="esd_path", connector_pins=["J1.1"], tvs="D1", protected="U1.1", stub_mm_max=1.0, gnd_vias_min=1, gnd_path_mm_max=2.0, overshoot_v_max=40)

def test_esd_path():
    import rules_emc as EM
    # the estimate's two formulas, worked by hand: 1 mm of 0.2 mm track, and a 0.5217 mm barrel (F.Cu to In1.Cu on the
    # test stack, guessed by stack.py: 4 x 35 um copper, 1.6 mm board) of 0.3 mm drill
    lt = 0.2 * 1.0 * (math.log(2 / 0.235) + 0.5 + 0.2235 * 0.235); lv = 0.2 * 0.52167 * (math.log(4 * 0.52167 / 0.3) + 1)
    assert near(EM.l_strip_nH(1.0, 0.2), lt, 1e-4) and near(EM.l_via_nH(0.52167, 0.3), lv, 1e-4) and near(lt + lv, 0.8454, 1e-3)
    (a,), _ = run("esd_ok", [ESD])                       # flow-through TVS 4 mm from the connector, 1 mm to its GND via
    assert a["ok"] is True and C(a, "order")["measured"] == 0 and C(a, "stub")["measured"] == 0
    ln = C(a, "order")["lines"][0]; assert ln["flow"] is True and near(ln["to_tvs"], 4.0) and ln["order_ok"] is True     # TP1 branches off after the TVS
    assert C(a, "gnd_vias")["measured"] == 1 and near(C(a, "gnd_path")["measured"], 1.0)
    assert near(C(a, "overshoot")["measured"], 37.5 * (lt + lv), 0.05)                          # 31.7 V
    (a,), _ = run("esd_late", [ESD])                     # TVS behind the protected pin
    o = C(a, "order"); assert a["ok"] is False and o["ok"] is False and "protected U1.1" in o["text"]
    assert near(C(a, "stub")["measured"], 3.7) and C(a, "stub")["ok"] is False                 # 4 mm from U1.1 on to D1.1, less half the pad
    (a,), _ = run("esd_stub", [ESD])                     # TVS first, but on a 3 mm stub; its ground via 3 mm away
    assert C(a, "order")["ok"] is True and near(C(a, "stub")["measured"], 2.7) and C(a, "stub")["ok"] is False
    assert C(a, "gnd_vias")["measured"] == 0 and C(a, "gnd_vias")["ok"] is False and near(C(a, "gnd_path")["measured"], 3.0) and C(a, "gnd_path")["ok"] is False
    assert C(a, "overshoot")["ok"] is False and C(a, "overshoot")["measured"] > C(run("esd_ok", [ESD])[0][0], "overshoot")["measured"] * 4
    for b in ("esd_thru", "esd_pour"):                   # a track straight through the TVS pad; a line made of a pour
        (a,), _ = run(b, [ESD]); ln = C(a, "order")["lines"][0]
        assert a["ok"] is True and near(ln["to_tvs"], 4.0) and ln["stub"] < 0.01, b
    (a,), _ = run("esd_ok", [dict(kind="esd_path", connector="J1", tvs="D1")])                 # all signal pins of J1 (GND left out)
    assert a["ok"] is True and len(C(a, "order")["lines"]) == 1
    (a,), _ = run("esd_ok", [dict(kind="esd_path", connector_pins=["J1.1"], tvs="TP1")])       # a "TVS" with no ground pad
    assert C(a, "order")["ok"] is False

def test_return_path():
    r = [dict(kind="return_path", nets=["CLKA"]), dict(kind="return_path", nets=["CLKB"]), dict(kind="return_path", nets=["CLKB"], allow_cap_return=True, id="cap"),
         dict(kind="return_path", nets=["CLKB"], via_return_mm_max=3.0, id="loose")]
    (a, b, cap, loose), _ = run("rp", r)                 # In1 GND / In2 GND: a GND via that joins both
    assert a["ok"] is True and near(C(a, "vias")["measured"], 1.0) and "same net" in C(a, "vias")["text"]
    assert b["ok"] is False and near(C(b, "vias")["measured"], 3.0) and C(b, "plane")["ok"] is True
    assert cap["ok"] is False and loose["ok"] is True
    (a, b, cap, loose), _ = run("rp_diff", r)            # In1 GND / In2 3V3: a via of either net, or a capacitor when allowed
    assert a["ok"] is True and "different nets" in C(a, "vias")["text"]
    assert b["ok"] is False and cap["ok"] is True and near(C(cap, "vias")["measured"], 0.85) and "C1" in C(cap, "vias")["text"]
    (a, b), _ = run("cut", [dict(kind="return_path", nets=["CLK"]), dict(kind="return_path", nets=["CLK2"])])
    assert a["ok"] is False and near(C(a, "plane")["measured"], 0.8, 0.02) and near(C(a, "plane")["where"]["x"], 25, 0.05) and b["ok"] is True
    with tempfile.TemporaryDirectory() as d:             # nets by their constraints kind
        cj = os.path.join(d, "c.json"); json.dump(dict(nets=dict(CLKA=dict(kind="switching"), CLKB=dict(kind="sensitive"), GND={})), open(cj, "w"))
        old = os.environ.get("BOARD_CONSTRAINTS"); os.environ["BOARD_CONSTRAINTS"] = cj
        try: (a, b), _ = run("rp", [dict(kind="return_path", kinds=["switching"]), dict(kind="return_path", kinds=["switching", "sensitive"])])
        finally:
            if old is None: os.environ.pop("BOARD_CONSTRAINTS")
            else: os.environ["BOARD_CONSTRAINTS"] = old
    assert a["ok"] is True and b["ok"] is False and a["id"] == "return_path:kinds=switching"

def test_plane_cut():
    (a, b, rep), _ = run("cut", [dict(kind="plane_cut", nets=["CLK"]), dict(kind="plane_cut", nets=["CLK2"]), dict(kind="plane_cut")])
    cuts = C(rep, "cuts")["cuts"]
    assert len(cuts) == 2 and near(cuts[0]["length"], 8.0, 0.02) and near(cuts[0]["width"], 0.8, 0.02) and "PWR" in cuts[0]["what"]
    assert near(cuts[1]["length"], 6.0, 0.02) and near(cuts[1]["width"], 0.4, 0.02) and near(cuts[1]["x"], 20, 0.05)
    assert rep["ok"] is None                             # a report: no named net, nothing judged
    assert a["ok"] is False and near(C(a, "under_nets")["measured"], 1.2, 0.02) and b["ok"] is True

def test_crystal():
    x = dict(kind="crystal", crystal="Y1", pins=["U1.XIN", "U1.XOUT"], caps=["C1", "C2"], mm_max=7, cap_mm_max=2.5, len_mm_max=15, aggressors=["SW"], aggressor_mm_min=3)
    (a, t), _ = run("xtal_ok", [x, dict(x, len_mm_max=10, mm_max=5, id="tight")])
    assert a["ok"] is True and near(C(a, "near U1.XIN")["measured"], 4.0) and near(C(a, "near U1.XOUT")["measured"], 6.083) and near(C(a, "near C1")["measured"], 2.0)
    assert near(C(a, "len XIN")["measured"], 6.0) and near(C(a, "len XOUT")["measured"], 13.0) and C(a, "ground")["measured"] == 0 and near(C(a, "aggressors")["measured"], 5.9)
    assert t["ok"] is False and C(t, "len XOUT")["ok"] is False and C(t, "near U1.XOUT")["ok"] is False
    (a,), _ = run("xtal_bad", [x])                       # a track through the hull, a hole in the ground under it, SW close
    assert a["ok"] is False and near(C(a, "no_cross")["measured"], 4.6) and "SIG" in C(a, "no_cross")["text"]
    assert near(C(a, "ground")["measured"], 1.6, 0.01) and C(a, "ground")["ok"] is False
    assert near(C(a, "aggressors")["measured"], 1.4) and C(a, "aggressors")["ok"] is False
    (a,), _ = run("xtal_bad", [x], stage="placed")
    assert a["ok"] is True and C(a, "routing")["ok"] is None

def test_antenna_and_poly_keepout():
    mech = os.path.join(HERE, "boards", "ant_mech.json")
    r = [dict(kind="antenna", part="M1", edge_mm_max=1, metal_mm_min=0.5, mech=mech), dict(kind="antenna", part="M1", metal_mm_min=2, mech=mech, id="can"),
         dict(kind="keepout", poly_mm=[[61, 11], [67, 11], [61, 15]], layers="*", what=["copper"]), dict(kind="antenna", poly_mm=[[60, 10], [70, 10], [70, 16], [60, 16]], allow_parts=["M1"], id="poly")]
    (a, can, ko, poly), _ = run("ant_ok", r)
    assert a["ok"] is True and C(a, "copper")["measured"] == 0 and C(a, "parts")["measured"] == 0 and C(a, "edge")["measured"] == 0
    assert can["ok"] is False and near(C(can, "metal")["measured"], 1.0) and "shield can" in C(can, "metal")["text"]
    assert ko["ok"] is True and ko["id"] == "keepout:poly@61,11" and poly["ok"] is True
    (a, can, ko, poly), _ = run("ant_bad", r)            # a pour, a track, a part in the area
    assert a["ok"] is False and C(a, "copper")["measured"] == 4 and C(a, "parts")["measured"] == 1 and "R2" in C(a, "parts")["text"]
    assert ko["ok"] is False and C(ko, "copper")["measured"] == 2 and poly["ok"] is False and C(poly, "copper")["measured"] == 4
    out, _ = run("ant_ok", [dict(kind="antenna", part="R1"), dict(kind="keepout", box_mm=[0, 0, 1, 1], poly_mm=[[0, 0], [1, 0], [0, 1]]), dict(kind="keepout", layers="*")])
    assert all(x["ok"] is False and x["error"] for x in out) and "rule area" in out[0]["error"]
    (k,), _ = run("misc", [dict(kind="keepout", box_mm=[46, 49, 49, 51])])                    # the box form is unchanged
    assert C(k, "copper")["measured"] == 7

def score(metrics, budgets, constraints, extra=None, env=None):
    """run score.py on a made-up outdir; -> (score.json, gate.json)"""
    with tempfile.TemporaryDirectory() as d:
        json.dump(metrics, open(os.path.join(d, "metrics.json"), "w"))
        for k, v in (extra or {}).items(): json.dump(v, open(os.path.join(d, k), "w"))
        e = dict(os.environ); e.pop("HOT_LOOPS", None); e.pop("HOT_LOOPS_N", None); e.pop("RUBRIC", None); e.pop("BOARD", None)
        cj = os.path.join(d, "c.json"); json.dump(constraints, open(cj, "w")); e["BOARD_CONSTRAINTS"] = cj
        if budgets is None: e["BOARD_BUDGETS"] = ""
        else: bj = os.path.join(d, "b.json"); json.dump(budgets, open(bj, "w")); e["BOARD_BUDGETS"] = bj
        e.update(env or {})
        p = subprocess.run([sys.executable, os.path.join(HERE, "..", "score.py"), d], capture_output=True, text=True, env=e)
        assert p.returncode == 0, p.stderr
        return json.load(open(os.path.join(d, "score.json"))), json.load(open(os.path.join(d, "gate.json"))), p.stdout

M = dict(tag="t", drc_errors=0, unconnected=0, drc_errors_refill=0, unconnected_refill=0, warn_types={}, loss_W=0.45, power_open={}, max_rise_K=60.0, mean_rise_K=50.0,
         hot=(2, 2, 5.0), hot_rows=[dict(loop="A", tier1="pass"), dict(loop="B", tier1="pass")], expo=dict(cross_mm=0.0, same_mm=0.0),
         coup_sum=dict(scored=["Analog"], victims={"FB": dict(cat="Analog", worst_mV=5.0, label="FB"), "/x/SNS": dict(cat="Analog", worst_mV=4.0, label="SNS"),
                                                   "LED": dict(cat="Other", worst_mV=90.0, label="LED")}))
HG = [dict(loop="A", loop_total_nH=2.0, limit_total_nH=40.0, tier1="pass"), dict(loop="B", loop_total_nH=3.0, limit_total_nH=4.0, tier1="pass")]
CO = dict(hot_loops={"A": {}, "B": {}}, heat={"Q1": {"w": 1.0}})

def test_budget_points():
    bud = dict(loss=dict(copper_w_max=0.6), rise_k_max=50, loops={"A": {"nH_max": 3.0}}, noise=dict(default_mV=10, victims={"SNS": 5}),
               rules=[dict(kind="near", part="a", to="b", mm_max=1)])
    rj = dict(rules=[dict(id="h1", kind="near", hard=True, ok=True, measured=1, limit=2, ratio=0.5, unit="mm", short="s"),
                     dict(id="s1", kind="len", hard=False, ok=True), dict(id="s2", kind="len", hard=False, ok=False), dict(id="s3", kind="len", hard=False, ok=None)])
    s, g, md = score(M, bud, CO, {"hot_gate.json": HG, "rules.json": rj})
    # ringing: A (3 - 2) / 1.5 = 0.667; B on its tier-1 limit (4 - 3) / 2 = 0.5 -> 20 x 0.5833
    assert abs(s["ringing"] - 20 * (2 / 3 + 0.5) / 2) < 1e-6
    # losses: 15 x (0.9 - 0.45) / 0.6 = 11.25, less 15 x (60 - 50) / 25 = 6
    assert abs(s["losses"] - 5.25) < 1e-6
    # noise: FB 5 of 10 mV -> 1.0; SNS 4 of 5 mV -> 0.4; LED is not scored -> 10 x 0.7
    assert abs(s["noise"] - 7.0) < 1e-6
    assert abs(s["rules"] - 10 / 3) < 1e-6 and s["max_total"] == 110
    assert s["scales"]["source"] == "budgets" and s["scales"]["lines"] == dict(ringing="budgets", losses="budgets", noise="budgets")
    m = s["margins"]
    assert m["loops"]["A"]["ratio"] == round(2 / 3, 4) and m["loops"]["B"]["budget"] == 4.0 and m["loss"]["ratio"] == 0.75 and m["rise"]["ratio"] == 1.2
    assert m["victims"]["/x/SNS"]["budget"] == 5 and m["rules"]["h1"]["ratio"] == 0.5
    assert next(c for c in g["checks"] if c["check"] == "design_rules")["ok"] is True and "Rules /10" in md
    rj["rules"][0]["ok"] = False
    s, g, md = score(M, bud, CO, {"hot_gate.json": HG, "rules.json": rj})
    assert g["gate"] == "FAIL" and "design_rules" in g["failed"] and "h1" in next(c for c in g["checks"] if c["check"] == "design_rules")["detail"]
    s, g, md = score(M, bud, CO, {"hot_gate.json": HG})            # the checker wrote nothing: not run, never a silent pass
    assert next(c for c in g["checks"] if c["check"] == "design_rules")["ok"] is None and "rules" in s["missing"]

def test_no_budgets_file_is_the_old_rubric():
    s, g, md = score(M, None, CO, {"hot_gate.json": HG})
    assert "margins" not in s and "max_total" not in s and "rules" not in s and s["scales"]["source"].startswith("derived")
    assert abs(s["ringing"] - max(0, min(20, 20 - (2.5 - 4.87 / 7) * 39.55))) < 1e-9
    assert abs(s["losses"] - max(0, min(15, 15 - (0.45 - 0.074) * (16.5 / 0.074)))) < 0.01

def test_no_hot_loops():
    m = {k: v for k, v in M.items() if k not in ("hot", "hot_rows")}
    for bud in (None, dict(loss=dict(copper_w_max=0.6))):
        s, g, md = score(m, bud, dict(hot_loops={}, heat={"Q1": {"w": 1.0}}))
        c = next(c for c in g["checks"] if c["check"] == "hot_loops_tier1")
        assert c["ok"] is True and c["detail"] == "no loops declared" and g["gate"] == "pass"
        assert "ringing" not in s and "ringing" not in s["missing"] and "Ringing" not in md and s["max_total"] == 80

# ---- impedance (rules_si.py). Expected numbers from the field solver called directly on the cross-section the
# board should give (the default JLC04161H-7628 stack: 0.2104 mm er 4.4 to In1, 35 um copper, 15 um mask er 3.8),
# so these tests check the board side (widths, layers, gaps, lengths, stack reading); tools/layout/si/tests checks
# the solver against closed forms.
def _xsec():
    sys.path.insert(0, os.path.join(HERE, "..", "..", "si")); import xsec; return xsec

def test_impedance_pair_coupled():
    X = _xsec(); z = X.microstrip(0.25, 0.2104, 0.035, 4.4, s=0.15, mask_t=0.015, mask_er=3.8)["Zdiff"]     # 89.94 ohm
    (a, b), _ = run("imp_pair", [dict(kind="impedance", nets=["D_P", "D_N"], zdiff_ohm=90, tol_pct=15),
                                 dict(kind="impedance", nets=["D_P", "D_N"], zdiff_ohm=100, tol_pct=5, id="tight")])
    assert a["ok"] is True and C(a, "share")["measured"] == 1.0 and "40.0 mm" in C(a, "share")["show"]
    assert abs(C(a, "mean")["measured"] - z) < 0.02 and abs(C(a, "worst")["measured"] - z) < 0.02
    assert "gap 0.150" in C(a, "worst")["text"] and "JLC04161H-7628" in C(a, "share")["text"]
    assert b["ok"] is False and C(b, "share")["measured"] == 0.0 and b["id"] == "tight"

def test_impedance_pair_split_layers():
    X = _xsec()
    # D_N on B.Cu: In2 is a signal layer on these boards, so its plane is In1 through prepreg, In2's copper (er of
    # its neighbours, 4.5) and the core; no partner on B.Cu: Zdiff = 2 Z0
    zb = 2 * X.solve(X.build(0.25, 0.035, ([(0.2104, 4.4), (0.0152, 4.5), (1.065, 4.6)], True), ([], False), mask=(0.015, 3.8)))["Z0"]
    (a,), _ = run("imp_split", [dict(kind="impedance", nets=["D_P", "D_N"], zdiff_ohm=90, tol_pct=15)])
    sh, wo = C(a, "share"), C(a, "worst")
    assert a["ok"] is False and abs(wo["measured"] - zb) < 0.05 and wo["where"]["layer"] == "B.Cu" and "uncoupled" in wo["text"]
    assert "17.6 mm uncoupled" in sh["text"]          # 10 mm of D_N on B.Cu + D_P's 10 mm less 1.2 mm near each end of D_N
    assert 0.5 <= sh["measured"] <= 0.56               # 20 mm coupled at 0.15 + part of the 2.4 mm near the ends, of 40
    (a,), _ = run("imp_split", [dict(kind="impedance", nets=["D_P", "D_N"], zdiff_ohm=90, layers=["F.Cu"])])
    assert "B.Cu" not in C(a, "share")["text"]

def test_impedance_single_ended():
    X = _xsec()
    z36 = X.microstrip(0.36, 0.2104, 0.035, 4.4, mask_t=0.015, mask_er=3.8)["Z0"]; z20 = X.microstrip(0.2, 0.2104, 0.035, 4.4, mask_t=0.015, mask_er=3.8)["Z0"]
    (a, b), _ = run("imp_se", [dict(kind="impedance", nets=["CLK"], z0_ohm=50, tol_pct=10),
                               dict(kind="impedance", nets=["CLK"], z0_ohm=50, tol_pct=10, share_min=0.5, id="half")])
    assert a["ok"] is False and C(a, "share")["measured"] == 0.5 and b["ok"] is True
    assert abs(C(a, "worst")["measured"] - z20) < 0.02 and near(C(a, "worst")["where"]["x"], 25.0)        # 65.5 ohm on the 0.2 mm half
    assert abs(C(a, "mean")["measured"] - (z36 + z20) / 2) < 0.02

def test_impedance_reads_board_stack():
    X = _xsec(); z = X.microstrip(0.25, 0.15, 0.018, 4.0, s=0.15, mask_t=0.02, mask_er=3.5)["Zdiff"]          # 87.16 ohm
    (a,), _ = run("imp_stack", [dict(kind="impedance", nets=["D_P", "D_N"], zdiff_ohm=90, tol_pct=15)])
    assert abs(C(a, "mean")["measured"] - z) < 0.02 and "board stack" in C(a, "share")["text"]

def test_impedance_errors():
    out, _ = run("imp_pair", [dict(kind="impedance", nets=["D_P", "D_N"], zdiff_ohm=90, z0_ohm=50),
                              dict(kind="impedance", nets=["D_P"], zdiff_ohm=90),
                              dict(kind="impedance", nets=["D_P", "NOPE"], zdiff_ohm=90),
                              dict(kind="impedance", nets=["D_P", "D_N"], zdiff_ohm=90, tol=5)])
    assert all(x["error"] and x["ok"] is False for x in out)
    assert "not both" in out[0]["error"] and "[P, N]" in out[1]["error"] and "NOPE" in out[2]["error"] and "unknown key" in out[3]["error"]
    (p,), _ = run("imp_pair", [dict(kind="impedance", nets=["D_P", "D_N"], zdiff_ohm=90)], stage="placed")
    assert p.get("skipped") and p["id"] == "impedance:D_P/D_N"

if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f): f(); n += 1; print("ok  ", k)
    print(n, "tests passed")

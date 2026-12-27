"""Tests of the coupled pair pass (route/pairs.py) on small hand-made boards (no KiCad): run with
python3 -m pytest tools/layout/route/tests/test_pairs.py   (or python3 tools/layout/route/tests/test_pairs.py)"""
import os, sys, json, math, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
os.environ.setdefault("LAYOUT_SOFTNETS", "GND")
import er, pairs
from shapely.geometry import LineString, Polygon


def rect(x, y, w, h):
    return [[x - w / 2, y - h / 2], [x + w / 2, y - h / 2], [x + w / 2, y + h / 2], [x - w / 2, y + h / 2]]


def pad(ref, num, net, x, y, w, h):
    return dict(ref=ref, num=num, net=net, x=x, y=y, drill=[0, 0], npth=False, box=[x - w / 2, y - h / 2, x + w / 2, y + h / 2],
                shapes={"F.Cu": [dict(ring=rect(x, y, w, h), holes=[])]})


def board(tmp, p_left=(4.6, 5.4), p_right=(4.4, 5.6), obstacle=True, cls="USB", names=("USB_DP", "USB_DM"), wall=False):
    """20 x 10 mm, 4 layers. U1 (left) and U2 (right) each have a P and an N pad; a foreign pad in the middle."""
    P, N = names
    pads = [pad("U1", "1", P, 3.0, p_left[0], 1.0, 0.3), pad("U1", "2", N, 3.0, p_left[1], 1.0, 0.3),
            pad("U1", "3", "X", 1.5, 5.0, 0.6, 0.6),
            pad("U2", "1", P, 17.0, p_right[0], 1.0, 0.3), pad("U2", "2", N, 17.0, p_right[1], 1.0, 0.3),
            pad("U2", "3", "Y", 18.5, 5.0, 0.6, 0.6)]
    if obstacle: pads.append(pad("R1", "1", "Z", 10.0, 5.2, 1.2, 1.2)); pads.append(pad("R1", "2", "Z", 10.0, 9.0, 0.6, 0.6))
    if wall: pads.append(pad("R2", "1", "W", 12.0, 5.0, 0.8, 9.9))         # F.Cu only, across the whole board: the run must change layer
    fps = [dict(ref="U1", value="", layer="F.Cu", x=2.0, y=5.0, rot=0, court=[0.8, 3.8, 3.7, 6.2], npads=3),
           dict(ref="U2", value="", layer="F.Cu", x=18.0, y=5.0, rot=0, court=[16.3, 3.8, 19.2, 6.2], npads=3),
           dict(ref="R1", value="", layer="F.Cu", x=10.0, y=7.0, rot=0, court=[9, 4, 11, 10], npads=2)]
    D = dict(layers=["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"], layer_types=["signal", "power", "signal", "signal"],
             outline=[dict(ring=[[0, 0], [20, 0], [20, 10], [0, 10]], holes=[])], pads=pads, keepouts=[], zones=[], tracks=[], vias=[],
             netclass={P: cls, N: cls, "X": "Default", "Y": "Default", "Z": "Default", "W": "Default", "": "Default"}, fps=fps)
    pro = os.path.join(tmp, "t.kicad_pro")
    json.dump(dict(net_settings=dict(classes=[
        dict(name="Default", clearance=0.15, track_width=0.2, diff_pair_width=0.2, diff_pair_gap=0.25, via_diameter=0.45, via_drill=0.3),
        dict(name="USB", clearance=0.15, track_width=0.25, diff_pair_width=0.25, diff_pair_gap=0.15, via_diameter=0.45, via_drill=0.3)])), open(pro, "w"))
    return er.World(D, pro=pro, verbose=False)


OPT = dict(w=0.15, neck=0.15, layers=(0, 2, 3), rips=10, maxrip=2)


def trunk(W, net):
    return [it for r in W.dyn.values() if r["net"] == W.netid[net] and r["meta"].get("trunk") for it in r["items"]]


def test_finds_pairs():
    with tempfile.TemporaryDirectory() as t:
        W = board(t)
        prs = pairs.find_pairs(W, "auto", log=lambda s: None)
        assert [(W.netname[p["p"]], W.netname[p["n"]], p["w"], p["gap"]) for p in prs] == [("USB_DP", "USB_DM", 0.25, 0.15)]
        assert pairs.find_pairs(W, "0") == []
        W2 = board(t, cls="Default")
        assert pairs.find_pairs(W2, "auto") == []                        # a pair name in the Default class: not a pair
        assert len(pairs.find_pairs(W2, "USB_DP:USB_DM")) == 1           # unless named
        W3 = board(t, names=("D+", "D-"))
        assert len(pairs.find_pairs(W3, "auto")) == 1


def test_coupled_at_class_gap():
    with tempfile.TemporaryDirectory() as t:
        W = board(t)
        logs = []
        done, left = pairs.pair_pass(W, OPT, logs.append)
        assert (done, left) == (1, 0), logs
        tp, tn = trunk(W, "USB_DP"), trunk(W, "USB_DM")
        assert tp and tn and all(it[6] == 0.25 for it in tp + tn)
        lp = LineString([it[2:4] for it in tp] + [tp[-1][4:6]]); ln = LineString([it[2:4] for it in tn] + [tn[-1][4:6]])
        # copper gap 0.15 along the whole run: centre lines 0.4 apart at every sampled point of P
        for k in range(1, 50):
            q = lp.interpolate(k / 50, normalized=True)
            assert abs(q.distance(ln) - 0.40) < 0.006, (k, q.distance(ln))
        assert lp.length > 8.0                                            # most of the 14 mm between the parts
        # it went round the foreign pad with the clearance
        obst = Polygon(rect(10.0, 5.2, 1.2, 1.2))
        assert min(lp.distance(obst), ln.distance(obst)) - 0.125 >= 0.15 - 1e-3
        # both nets are whole: trunk plus breakouts
        assert W.pieces(W.netid["USB_DP"])[2] == 1 and W.pieces(W.netid["USB_DM"])[2] == 1
        assert all(r["meta"].get("pin") and r["meta"].get("pair") == "USB_DP/USB_DM" for r in W.dyn.values())
        # a second pass keeps it
        assert pairs.pair_pass(W, OPT, logs.append) == (0, 0)


def test_swapped_order_left_alone():
    with tempfile.TemporaryDirectory() as t:
        W = board(t, p_right=(5.6, 4.4))                                  # P above at U1, below at U2: needs a crossover
        logs = []
        assert pairs.pair_pass(W, OPT, logs.append) == (0, 1)
        assert any("swap sides" in s for s in logs), logs
        assert not W.dyn                                                  # nothing left on the board


def test_layer_change_through_via_pairs():
    os.environ["EROUTE_PAIR_VIAS"] = "1"
    import importlib; importlib.reload(pairs)
    try:
        _layer_change()
    finally:
        del os.environ["EROUTE_PAIR_VIAS"]; importlib.reload(pairs)


def _layer_change():
    with tempfile.TemporaryDirectory() as t:
        W = board(t, obstacle=False, wall=True)
        logs = []
        done, left = pairs.pair_pass(W, OPT, logs.append)
        assert (done, left) == (1, 0), logs
        for net in ("USB_DP", "USB_DM"):
            vias = [it for it in trunk(W, net) if it[0] == "V"]
            assert len(vias) == 2, (net, vias)                            # down to B.Cu before the wall and back up after it
            assert {it[1] for it in trunk(W, net) if it[0] == "T"} == {0, 3}
        vp = sorted(it[2:4] for it in trunk(W, "USB_DP") if it[0] == "V"); vn = sorted(it[2:4] for it in trunk(W, "USB_DM") if it[0] == "V")
        for a, b in zip(vp, vn):                                          # side by side: at least via size + clearance apart
            assert math.hypot(a[0] - b[0], a[1] - b[1]) >= er.VIA_D + er.CLR - 1e-3
        assert W.pieces(W.netid["USB_DP"])[2] == 1 and W.pieces(W.netid["USB_DM"])[2] == 1
        assert any("via pair" in s for s in logs), logs


def test_one_layer_when_no_vias_allowed():
    with tempfile.TemporaryDirectory() as t:
        os.environ["EROUTE_PAIR_VIAS"] = "0"
        try:
            import importlib; importlib.reload(pairs)
            W = board(t, obstacle=False, wall=True)
            assert pairs.pair_pass(W, OPT, lambda s: None)[0] == 0           # the wall cannot be passed on one layer
        finally:
            del os.environ["EROUTE_PAIR_VIAS"]; importlib.reload(pairs)


def test_skew_tuned_with_bumps():
    with tempfile.TemporaryDirectory() as t:
        W = board(t, obstacle=False)
        pr = pairs.find_pairs(W, "auto", log=lambda s: None)[0]
        cl, _ = pairs._clusters(W, pr["p"], pr["n"])
        A, B = pairs._ports(W, cl[0], cl[1]["xy"])[0], pairs._ports(W, cl[1], cl[0]["xy"])[0]
        res = pairs.lay_run(W, pr, A, B, OPT)
        assert res and "rids" in res, res
        before = pairs._length([it for it in trunk(W, "USB_DM")])
        res["lenP"] = res["lenN"] + 1.5                                   # as if P's breakouts were 1.5 mm longer
        logs = []
        left = pairs._tune_skew(W, pr, res, logs.append)
        assert left <= pairs.SKEW_TOL + 1e-6, logs
        after = pairs._length([it for it in trunk(W, "USB_DM")])
        assert abs((after - before) - 1.5) < 0.3, (before, after, logs)  # bumps on the shorter line add what was missing
        assert W.pieces(W.netid["USB_DP"])[2] == 1 and W.pieces(W.netid["USB_DM"])[2] == 1

if __name__ == "__main__":
    for f in (test_finds_pairs, test_coupled_at_class_gap, test_swapped_order_left_alone, test_layer_change_through_via_pairs,
              test_one_layer_when_no_vias_allowed, test_skew_tuned_with_bumps):
        f(); print("ok", f.__name__)


def test_crossover_through_vias():
    """P and N swap sides between the ends: with via pairs on, the run ends on B.Cu beside the far pads and each line
    drops through its own via, one breakout crossing the other line on the other layer"""
    os.environ["EROUTE_PAIR_VIAS"] = "1"
    import importlib; importlib.reload(pairs)
    try:
        with tempfile.TemporaryDirectory() as t:
            W = board(t, p_right=(5.6, 4.4), obstacle=False)
            logs = []
            assert pairs.pair_pass(W, OPT, logs.append) == (1, 0), logs
            for net in ("USB_DP", "USB_DM"):
                its = [it for r in W.dyn.values() if r["net"] == W.netid[net] for it in r["items"]]
                assert 1 <= sum(1 for it in its if it[0] == "V") <= 2, (net, logs)
                assert W.pieces(W.netid[net])[2] == 1
    finally:
        del os.environ["EROUTE_PAIR_VIAS"]; importlib.reload(pairs)

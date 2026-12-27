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


def board(tmp, p_left=(4.6, 5.4), p_right=(4.4, 5.6), obstacle=True, cls="USB", names=("USB_DP", "USB_DM")):
    """20 x 10 mm, 4 layers. U1 (left) and U2 (right) each have a P and an N pad; a foreign pad in the middle."""
    P, N = names
    pads = [pad("U1", "1", P, 3.0, p_left[0], 1.0, 0.3), pad("U1", "2", N, 3.0, p_left[1], 1.0, 0.3),
            pad("U1", "3", "X", 1.5, 5.0, 0.6, 0.6),
            pad("U2", "1", P, 17.0, p_right[0], 1.0, 0.3), pad("U2", "2", N, 17.0, p_right[1], 1.0, 0.3),
            pad("U2", "3", "Y", 18.5, 5.0, 0.6, 0.6)]
    if obstacle: pads.append(pad("R1", "1", "Z", 10.0, 5.2, 1.2, 1.2)); pads.append(pad("R1", "2", "Z", 10.0, 9.0, 0.6, 0.6))
    fps = [dict(ref="U1", value="", layer="F.Cu", x=2.0, y=5.0, rot=0, court=[0.8, 3.8, 3.7, 6.2], npads=3),
           dict(ref="U2", value="", layer="F.Cu", x=18.0, y=5.0, rot=0, court=[16.3, 3.8, 19.2, 6.2], npads=3),
           dict(ref="R1", value="", layer="F.Cu", x=10.0, y=7.0, rot=0, court=[9, 4, 11, 10], npads=2)]
    D = dict(layers=["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"], layer_types=["signal", "power", "signal", "signal"],
             outline=[dict(ring=[[0, 0], [20, 0], [20, 10], [0, 10]], holes=[])], pads=pads, keepouts=[], zones=[], tracks=[], vias=[],
             netclass={P: cls, N: cls, "X": "Default", "Y": "Default", "Z": "Default", "": "Default"}, fps=fps)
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


if __name__ == "__main__":
    for f in (test_finds_pairs, test_coupled_at_class_gap, test_swapped_order_left_alone):
        f(); print("ok", f.__name__)

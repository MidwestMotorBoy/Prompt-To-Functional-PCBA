"""viapad finds holes in small SMD pads; viaout moves planner vias beside them and leaves hand vias alone"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "..", "..", "copper")]
from viapad import scan
from viaout import fix


def pad(ref, num, net, x, y, w, h, drill=0):
    ring = [[x - w / 2, y - h / 2], [x + w / 2, y - h / 2], [x + w / 2, y + h / 2], [x - w / 2, y + h / 2]]
    return dict(ref=ref, num=num, net=net, x=x, y=y, drill=[drill, drill], npth=False, shapes={"F.Cu": [dict(ring=ring, holes=[])]})


def via(x, y, **k): return dict(net="GND", x=x, y=y, size=0.45, drill=0.3, **k)


def board(pads): return dict(layers=["F.Cu", "B.Cu"], keepouts=[], outline=[dict(ring=[[0, 0], [10, 0], [10, 10], [0, 10]], holes=[])], pads=pads)


C = [pad("C1", "1", "3V3", 4.0, 5, 0.6, 0.6), pad("C1", "2", "GND", 5.0, 5, 0.6, 0.6)]


def test_scan_small_large_and_through_hole():
    ps = C + [pad("U1", "9", "GND", 8, 8, 3, 3), pad("J1", "1", "GND", 2, 2, 1.5, 1.5, drill=0.9)]
    small, large = scan(ps, [via(5, 5), via(8, 8), via(2, 2), via(5, 6)])
    assert [(p["ref"], v["x"], v["y"]) for p, _, _, v, _ in small] == [("C1", 5, 5)]
    assert [p["ref"] for p, *_ in large] == ["U1"]


def test_small_exposed_pad_keeps_its_thermal_vias():
    chip = [pad("U2", str(i), "S%d" % i, 1 + 0.5 * i, 5, 0.3, 1.5) for i in range(10)] + [pad("U2", "11", "GND", 3.2, 7, 1.9, 1.7)]
    small, large = scan(chip, [via(3.2, 7)])
    assert not small and [p["num"] for p, *_ in large] == ["11"]


def test_each_net_pair_keeps_its_own_clearance():
    class Rules:
        max = 0.64
        def clr(self, a, b, pad_a, pad_b, layer=None): return 0.64 if "HV" in (a, b) else 0.15
    S = dict(vias=[via(5, 5)], tracks=[dict(net="HV", layer="B.Cu", a=[5.6, 3], b=[5.6, 7], w=0.2)])
    fix(S, board(C), rules=Rules())
    v = S["vias"][0]; assert abs(v["x"] - 5.6) >= 0.225 + 0.1 + 0.64 - 1e-6


def test_via_moves_beside_its_pad_and_stays_joined():
    S = dict(vias=[via(5, 5)], tracks=[dict(net="SIG", layer="B.Cu", a=[5.6, 3], b=[5.6, 7], w=0.2)])
    moved, stuck, hand = fix(S, board(C))
    assert moved == ["C1.2"] and not stuck and not hand and not scan(C, S["vias"])[0]
    t, v = S["tracks"][-1], S["vias"][0]
    assert t["b"] == [v["x"], v["y"]] and abs(t["a"][0] - 5) < 0.3 and abs(t["a"][1] - 5) < 0.3
    assert abs(v["x"] - 5.6) >= 0.225 + 0.1 + 0.15 - 1e-6      # clear of the track on the other layer


def test_no_room_and_hand_vias_stay():
    walls = [dict(net="SIG", layer="B.Cu", a=[3, y], b=[7, y], w=0.4) for y in (3.4, 3.9, 4.4, 4.9, 5.4, 5.9, 6.4)]
    S = dict(vias=[via(5, 5)], tracks=walls)
    assert fix(S, board(C))[1] == ["C1.2"] and S["vias"][0]["x"] == 5
    S = dict(vias=[via(5, 5, locked=True)], tracks=[])
    assert fix(S, board(C))[2] == ["C1.2"] and S["vias"][0]["x"] == 5

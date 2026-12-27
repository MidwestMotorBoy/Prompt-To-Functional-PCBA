"""Keepaway prices of the route plan (eplan.py) on a tiny synthetic board, no KiCad, seconds.
    python3 tools/layout/route/tests/test_keepaway.py      (or pytest)
A 10 x 6 mm two-layer board: an aggressor pad AGG on F.Cu at (3, 3), a planned AGG track on B.Cu, a victim net VIC.
Checks: the plan parses; within MM of AGG copper a VIC track pays PRICE, beyond MM + ramp nothing; the price follows
the layer; price=K scales; the net's own copper is left out; a search window gets the right slice; vias pay 4x."""
import os, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
os.environ.pop("BOARD_TEMPLATE_DIR", None); os.environ.pop("PLANE_LAYERS", None); os.environ.pop("ROUTE_LAYERS", None)
import er, eplan


def sq(x, y, h):
    return [[x - h, y - h], [x + h, y - h], [x + h, y + h], [x - h, y + h]]


def world():
    pad = lambda ref, net, x, y, L="F.Cu": dict(ref=ref, num="1", net=net, x=x, y=y, drill=[0, 0], npth=False,
                                               shapes={L: [dict(ring=sq(x, y, 0.25))]}, box=[x - .25, y - .25, x + .25, y + .25])
    D = dict(layers=["F.Cu", "B.Cu"], layer_types=["signal", "signal"],
             outline=[dict(ring=[[0, 0], [10, 0], [10, 6], [0, 6]], holes=[])],
             pads=[pad("U1", "AGG", 3, 3), pad("U2", "VIC", 8, 3), pad("U3", "VIC", 8, 5)], keepouts=[], zones=[],
             tracks=[dict(net="AGG", layer="B.Cu", a=[6, 1], b=[9, 1], w=0.2)], vias=[],
             netclass={"": "Default", "AGG": "Default", "VIC": "Default"}, fps=[])
    return er.World(D, verbose=False)


def cell(W, x, y):
    cx, cy = W.cell(x, y); return cy, cx


def test_keepaway():
    W = world(); F, B = er.LAYERS.index("F.Cu"), er.LAYERS.index("B.Cu")
    vic, agg = W.netid["VIC"], W.netid["AGG"]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("VIC keepaway=AG*|NOPE:0.5:4   # VIC picks up AGG\n")
        f.write("AGG keepaway=AGG|VIC:1.0 price=2\n")
    P = eplan.load(W, f.name, log=lambda s: None)
    assert P.miss == [(1, "NOPE")], P.miss
    m = P._keep_map(vic); assert m.shape == (er.NL, W.NY, W.NX)
    # pad edge at x 3.25: 0.3 mm out (inside MM) pays 4, 0.95 mm out (past MM + ramp 0.3) pays nothing
    assert abs(m[(F,) + cell(W, 3.55, 3)] - 4.0) < 1e-4
    assert m[(F,) + cell(W, 4.2, 3)] == 0.0
    assert 0 < m[(F,) + cell(W, 3.25 + 0.65, 3)] < 4.0          # on the ramp
    assert m[(B,) + cell(W, 3.55, 3)] == 0.0                     # pad is on F only: B is free there
    assert abs(m[(B,) + cell(W, 7.5, 1.3)] - 4.0) < 1e-4         # beside the planned B track
    assert m[(F,) + cell(W, 7.5, 1.3)] == 0.0
    # AGG's own line: its own copper is left out (only VIC's pads count), price=2 doubles the default 4
    ma = P._keep_map(agg)
    assert ma[(F,) + cell(W, 3.55, 3)] == 0.0
    assert abs(ma[(F,) + cell(W, 8.6, 3)] - 8.0) < 1e-4
    # add() into a window: tracks get the slice, vias 4 x the dearest layer
    x0, y0, x1, y1 = 40, 40, 120, 90
    pen = np.zeros((er.NL, y1 - y0, x1 - x0), np.float32); vpen = np.zeros((y1 - y0, x1 - x0), np.float32)
    P.add(vic, pen, vpen, (x0, y0, x1, y1))
    assert np.allclose(pen, m[:, y0:y1, x0:x1]) and np.allclose(vpen, 4 * m[:, y0:y1, x0:x1].max(axis=0))
    # routed copper of AGG laid before the first call counts too (a fresh plan sees the route)
    W.add_route(agg, [("T", F, 1.0, 5.0, 2.0, 5.0, 0.2)])
    P2 = eplan.load(W, f.name, log=lambda s: None)
    assert abs(P2._keep_map(vic)[(F,) + cell(W, 1.5, 5.4)] - 4.0) < 1e-4
    assert P._keep_map(vic)[(F,) + cell(W, 1.5, 5.4)] == 0.0       # the cached map of the first plan is unchanged
    os.unlink(f.name)


def test_parse_errors():
    for bad in ("VIC keepaway=AGG", "VIC keepaway=AGG:x", "VIC keepaway=:0.5", "VIC price=-1", "VIC keepaway=AGG:9"):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f: f.write(bad + "\n")
        try: eplan.parse(f.name); raise AssertionError("parsed: " + bad)
        except SystemExit as e: assert "line 1" in str(e)
        os.unlink(f.name)


if __name__ == "__main__":
    test_keepaway(); test_parse_errors(); print("test_keepaway: ok")

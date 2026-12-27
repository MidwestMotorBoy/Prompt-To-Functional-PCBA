"""Pad exits (padexit.py) on single pads, no KiCad, under a second.
    python3 tools/layout/route/tests/test_padexit.py      (or pytest)"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import padexit

PIN = dict(net="A", ref="U1", num="1", layers=["F.Cu"], x=0, y=0, w=1.0, h=0.3, rot=0, shape="rect")
SQ = dict(PIN, w=1.0, h=1.0)


def kind(p, a, b, w=0.2):
    j = padexit.judge(p, a, b, w); return j if j is None else j[0]


def test_judge():
    assert kind(PIN, (0, 0), (2, 0)) is None and padexit.judge(PIN, (0, 0), (2, 0), 0.2)      # out of the end: judged, good
    assert kind(PIN, (0, 0), (0, 2)) == "side"
    assert kind(SQ, (0, 0), (0, 2)) is None
    assert kind(SQ, (0, 0), (2, 2)) == "corner"
    assert kind(SQ, (0, 0), (2, 1.0), 0.1) == "slant"
    assert padexit.judge(PIN, (1, 1), (2, 2), 0.2) is None                                    # never touches the pad
    assert padexit.judge(dict(SQ, shape="circle"), (0, 0), (2, 2), 0.2) is None


def test_judge_turned():
    up = dict(PIN, rot=90)                            # the long pin now points up the page
    assert kind(up, (0, 0), (0, 2)) is None and kind(up, (0, 0), (2, 0)) == "side"


def test_exits():
    seg = lambda x, y, net="A": dict(net=net, layer="F.Cu", x1=0, y1=0, x2=x, y2=y, w=0.2)
    n, bad = padexit.exits([PIN], [seg(2, 0), seg(0, 2)]); assert (n, [b["kind"] for b in bad]) == (2, ["side"])
    assert padexit.exits([PIN], [seg(0, 2)], skip={"A"}) == (0, [])                          # inside its own pour
    assert padexit.exits([PIN], [seg(0, 2)], vias=[dict(net="A", x=0, y=0.2, size=0.5)]) == (0, [])   # ends in a via at the pad


def test_price():
    pen, side = padexit.price([(0, -0.5, -0.15, 0.5, 0.15)], 0.1, 0.05, -2, -2, (1, 81, 81), 10)
    at = lambda x, y: (0, round((y + 2) / 0.05), round((x + 2) / 0.05))
    assert pen[at(0.6, 0)] == 0 and pen[at(0, 0.25)] == 10 and pen[at(0.6, 0.25)] == 10 and pen[at(0, 0)] == 0 and pen[at(1.5, 1.5)] == 0
    assert side[(1,) + at(0.6, 0)] == 10 and side[(0,) + at(0.6, 0)] == 0                    # straight on is free, a step sideways is not


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)

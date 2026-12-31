"""python3 tools/review/tests/test_usecheck.py      pure rules, no KiCad needed"""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, f"{H}/.."); import usecheck as u
T = json.load(open(f"{H}/../mating.json"))
h = lambda r, x, side="T", n="HDMI_A_Amphenol_10029449-x01xLF_Horizontal": (r, n, x, 107.0, side)
assert [f[:2] for f in u.pitch_faults([h("J1", 116), h("J2", 134), h("J3", 158)], T)] == [("J1", "J2")]     # 18 mm fails, 24 passes
assert not u.pitch_faults([h("J1", 116), h("J2", 134, "B")], T)                                              # other edge
assert not u.pitch_faults([h("J1", 116, ""), h("J2", 134, "")], T)                                            # not at an edge
assert not u.pitch_faults([h("J1", 116, n="PinHeader_1x04"), h("J2", 118, n="PinHeader_1x04")], T)            # no cable plug known
x, y = u.local((104.2, 128.0), 270, 0, 3.19); assert abs(x - 101.01) < 1e-6 and abs(y - 128) < 1e-6           # USB-C on the left edge of usbhub
assert abs(u.seg_dist((5, 3), (0, 0), (10, 0)) - 3) < 1e-9 and u.head_r(2.2) == 2.25 and u.head_r(3.2) == 3.25
print("usecheck: ok")

#!/usr/bin/env python3
"""Tests for req.py. Run from anywhere: python3 tools/requirements/test_req.py

1. Round trip: each of the five test designs passes the draft gate, and emit reproduces every key of its
   hand-written budgets.json and mech.json that the requirements own (only the new `edges` key is added), with
   every fixed connector on the edge its requirement names.
2. As prompted: HV Boost at the prompt's 50 x 30 mm, and at the 58 x 34 mm tried first, fails the area check;
   the 66 x 40 mm board it became passes.
3. Seeded spec faults: one mutation per defect class applied to HV Boost's file; each must be caught (a FAIL
   for the hard classes, a WARN for the lint classes).
"""
import copy, os, sys, json

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import req  # noqa: E402

DESIGNS = ["hbridge", "hvboost", "pdtap", "sensor", "usbdev"]
bad = 0

def check(name, ok, detail=""):
    global bad
    print("%s  %s%s" % ("ok  " if ok else "FAIL", name, ("  (" + detail + ")") if detail else ""))
    bad += 0 if ok else 1

def run(doc, draft=True):
    rep, nums = req.gate(doc, draft=draft)
    return rep, nums

def lines(rep, tag, prefix=""):
    return [l for l in rep.lines if l[0] == tag and l[1].startswith(prefix)]

# 1. round trip
for d in DESIGNS:
    path = os.path.join(ROOT, "designs", d, "requirements.yaml")
    doc = req.load(path)
    rep, nums = run(doc)
    check("%s draft gate passes" % d, rep.fails == 0, "; ".join("%s %s" % (w, m) for _, w, m in lines(rep, "FAIL")))
    b, m = req.emit(doc, nums)
    for name, new in (("budgets.json", b), ("mech.json", m)):
        old = json.load(open(os.path.join(ROOT, "designs", d, name)))
        diff = [x for x in req.diff(old, new) if not x.startswith("+ edges")]
        check("%s emit reproduces %s" % (d, name), not diff, "; ".join(diff))
        if name == "mech.json":
            merged = dict(old); merged.update(new)
            r2 = req.Report(); req.edge_check(merged, r2)
            check("%s fixed connectors on their edges" % d, r2.fails == 0 and any(l[0] == "PASS" for l in r2.lines),
                  "; ".join(m_ for _, _, m_ in lines(r2, "FAIL")))

# 2. as prompted
base = req.load(os.path.join(ROOT, "designs", "hvboost", "requirements.yaml"))
for size, expect_fail in (([50, 30], True), ([58, 34], True), ([66, 40], False)):
    doc = copy.deepcopy(base); doc["mech"]["outline_mm"] = size
    rep, nums = run(doc)
    failed = bool(lines(rep, "FAIL", "area"))
    check("hvboost at %d x %d mm %s the area check" % (size[0], size[1], "fails" if expect_fail else "passes"),
          failed == expect_fail, "%.0f %% used" % (100 * nums["area"]["util"]) if nums.get("area") else "")

# 3. seeded faults: (name, mutation, expected tag, line prefix)
def r(doc, rid):
    return next(x for x in doc["requirements"] if x["id"] == rid)

def drop_slot(doc, slot):
    doc["requirements"] = [x for x in doc["requirements"] if not str(x["slot"]).startswith(slot)]

def m_input_contradicts(doc):
    doc["budgets"]["power"]["inputs"][0]["v_min"] = 6       # SRC-001 says 9-16 V

SEEDS = [
    ("fault cases removed", lambda d: drop_slot(d, "faults"), "FAIL", "slots.missing", False),
    ("number contradicts its requirement", m_input_contradicts, "FAIL", "power.in", True),
    ("vague word in a requirement", lambda d: r(d, "SRC-001").update(text="The board shall run from a small adapter."), "WARN", "SRC-001", True),
    ("verification method dropped", lambda d: r(d, "LOAD-001").pop("verification"), "FAIL", "LOAD-001", True),
    ("no consumer", lambda d: r(d, "LOAD-001").update(consumers=[]), "FAIL", "LOAD-001", True),
    ("unknown unit", lambda d: r(d, "SRC-001")["value"].update(unit="Volt"), "FAIL", "SRC-001", True),
    ("min above max", lambda d: r(d, "SRC-001")["value"].update(min=20), "FAIL", "SRC-001", True),
    ("assumed answer marked agreed", lambda d: r(d, "SRC-002").update(status="agreed"), "FAIL", "SRC-002", True),
    ("losses over the efficiency", lambda d: d["budgets"]["power"]["losses"].append({"what": "snubber", "w": 0.5}), "FAIL", "power.closure", True),
    ("source too weak", lambda d: d["budgets"]["power"]["inputs"][0].update(i_max=0.4), "FAIL", "power.input", True),
    ("part over its junction limit", lambda d: d["budgets"]["thermal"]["parts"][0].update(w=2.5), "FAIL", "thermal.Q201", True),
    ("board too hot overall", lambda d: d["budgets"]["thermal"].update(board_max_c=50), "FAIL", "thermal.board", True),
    ("board too small", lambda d: d["mech"].update(outline_mm=[50, 30]), "FAIL", "area", True),
    ("part longer than the board", lambda d: d["budgets"]["area"]["parts"].append({"what": "40-pin header", "area_mm2": 120, "length_mm": 101.6}), "FAIL", "area.length", True),
    ("over the cost target", lambda d: d["budgets"]["cost"].update(unit_max_usd=20), "FAIL", "cost", True),
    ("board larger than its limit", lambda d: r(d, "MECH-001")["value"].update(max=[60, 40]), "FAIL", "mech.outline", True),
    ("duplicate id", lambda d: d["requirements"].append(copy.deepcopy(r(d, "SRC-001"))), "FAIL", "trace", True),
    ("waiver without a reason", lambda d: r(d, "FLT-003")["waiver"].pop("reason"), "FAIL", "FLT-003", True),
    ("budget cites a missing id", lambda d: d["budgets"]["power"].update(req="EFF-099"), "FAIL", "power.efficiency", True),
    ("connector on no edge", lambda d: d["mech"]["connectors"][0].update(edge="middle"), "FAIL", "mech.conn", True),
    ("clarification applied to a missing id", lambda d: d.setdefault("clarifications", []).append({"session": "2026-12-26", "qa": [{"q": "x", "a": "y", "applied_to": ["ZZ-001"]}]}), "FAIL", "trace", True),
    ("two requirements in one sentence", lambda d: r(d, "SRC-001").update(text="The board shall run from 9-16 V and the board shall survive 26 V."), "WARN", "SRC-001", True),
    ("part rated under its net's clamp", lambda d: d["budgets"]["voltage"]["clamps"][0]["parts"].append({"what": "25 V capacitor", "rating_v": 25}), "FAIL", "voltage.clamp", True),
    ("regulator without headroom", lambda d: d["budgets"]["voltage"]["headroom"][0].update(v_in_min=3.4), "FAIL", "voltage.headroom", True),
    ("open requirement at sign-off", lambda d: None, "FAIL", "open", False),
]
caught = 0
for name, mut, tag, prefix, draft in SEEDS:
    doc = copy.deepcopy(base)
    mut(doc)
    rep, _ = run(doc, draft=draft)
    hit = bool(lines(rep, tag, prefix))
    caught += hit
    check("seeded fault caught: %s" % name, hit, "" if hit else "expected %s %s*" % (tag, prefix))
print("seeded faults caught: %d of %d" % (caught, len(SEEDS)))
clean, _ = run(copy.deepcopy(base))
check("unmutated hvboost has no draft failure (no false alarm)", clean.fails == 0)

print("\n%s: %d failed" % ("PASS" if not bad else "FAIL", bad))
sys.exit(1 if bad else 0)

"""test_spacing.py: the spacing generator and the per-layer clearance reader on the HV Boost board, in a temp folder.
python3 tools/spacing/test_spacing.py   (exit 0 when every check holds; no KiCad needed)"""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "copper"))
import clearance

D = os.path.join(REPO, "designs", "hvboost"); T = os.path.join(REPO, "tools", "layout", "boards", "hvboost", "template")
bad = []


def ok(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond: bad.append(what)


with tempfile.TemporaryDirectory() as tmp:
    for f in ("board.kicad_pro", "board.kicad_dru"): shutil.copy(os.path.join(T, f), tmp)
    shutil.copy(os.path.join(D, "budgets.json"), tmp)
    run = lambda *a: subprocess.run([sys.executable, os.path.join(HERE, "spacing.py"), os.path.join(D, "spacing.json"),
                                     "--constraints", os.path.join(D, "out", "constraints.json")] + list(a), capture_output=True, text=True)
    r = run("--pro", tmp + "/board.kicad_pro", "--dru", tmp + "/board.kicad_dru", "--budgets", tmp + "/budgets.json")
    ok(r.returncode == 0 and "spacing gate: pass" in r.stdout, "generator passes the gate on hvboost")
    ok("PROVISIONAL" in r.stdout, "output says PROVISIONAL")
    r2 = run("--pro", tmp + "/board.kicad_pro", "--dru", tmp + "/board.kicad_dru", "--budgets", tmp + "/budgets.json")
    dru = open(tmp + "/board.kicad_dru").read()
    ok(dru.count("# >>> spacing.py") == 1 and dru.count("# <<< spacing.py") == 1, "a second run replaces the block, not appends")
    ok(dru == open(os.path.join(T, "board.kicad_dru")).read(), "the pack's template holds the generated rules as they stand")
    nets = list(json.load(open(os.path.join(D, "out", "constraints.json")))["nets"])
    C = clearance.Clearances(tmp + "/board.kicad_pro", tmp + "/board.kicad_dru", nets)
    ok(C.multi and not C.skipped, "clearance reader: more than one clearance, no rule skipped")
    ok(C.clr("HV", "GND", layer="F.Cu") == 1.0 and C.clr("HV", "GND", layer="B.Cu") == 1.0, "HV to GND outer 1.0")
    ok(C.clr("HV", "GND", layer="In1.Cu") == 0.56 and C.clr("HV", "GND", layer="In2.Cu") == 0.56, "HV to GND inner 0.56")
    ok(C.clr("HV", "GND") == 1.0, "layer None: the largest over the layers")
    ok(C.clr("HV", "FB_A", layer="F.Cu") == 1.0, "HV to HVmid: the higher domain wins")
    ok(C.clr("FB_A", "3V3", layer="F.Cu") == 0.4, "HVmid outer 0.4")
    ok(C.clr("3V3", "SDA") == 0.15, "low-voltage nets keep the board clearance")
    ok(C.edge("HV") == 1.0 and C.edge("FB_A") == 0.4 and C.edge("GND") is None, "per-net edge clearance")
    sys.path.insert(0, os.path.join(REPO, "tools", "copper")); import stack
    ok(stack.rules(tmp + "/board.kicad_pro", tmp + "/board.kicad_dru")["edge"] == 0.25, "board edge clearance not raised by a net's own edge rule")
    B = json.load(open(tmp + "/budgets.json"))
    sp = [x for x in B["rules"] if str(x.get("id", "")).startswith("spacing:")]
    ok(len(sp) == 4 and {x["layers"] for x in sp} == {"outer", "inner"}, "four budget spacing rules, outer and inner")
    # the gate: a net over 30 V outside every domain fails
    S = json.load(open(os.path.join(D, "spacing.json"))); S["domains"][1]["nets"].remove("OUT2")
    json.dump(S, open(tmp + "/s.json", "w"))
    r3 = subprocess.run([sys.executable, os.path.join(HERE, "spacing.py"), tmp + "/s.json", "--constraints", os.path.join(D, "out", "constraints.json"), "--check"],
                        capture_output=True, text=True)
    ok(r3.returncode == 1 and "OUT2" in r3.stdout, "gate fails a 225 V net left out of the domains")
    for key, val, word in (("insulation", "reinforced", "reinforced"), ("standard", "IPC-2221B", "IEC 60664-1"), ("pollution_degree", 3, "pollution degree"),
                           ("material_group", "IIIb", "material group"), ("altitude_m", 3000, "altitude"), ("outer", "B2", "unknown policy key")):
        S = json.load(open(os.path.join(D, "spacing.json"))); S["policy"][key] = val; json.dump(S, open(tmp + "/s.json", "w"))
        r4 = subprocess.run([sys.executable, os.path.join(HERE, "spacing.py"), tmp + "/s.json", "--constraints", os.path.join(D, "out", "constraints.json"), "--check"],
                            capture_output=True, text=True)
        ok(r4.returncode == 1 and word in r4.stdout and "Traceback" not in r4.stderr, "policy %s = %s is refused" % (key, val))
sys.path.insert(0, HERE); import spacing
TB = json.load(open(os.path.join(HERE, "tables.json"))); dist = lambda pol={}, **d: spacing.distances(d, pol, TB)
ok(dist(v_peak=251)["creepage"] == 1.6, "a voltage between two rows takes the higher row")
ok(dist(v_peak=250, impulse_v=2500)["outer"] == 1.5, "a declared impulse voltage governs when its clearance is larger")
ok(dist(dict(inner="outer"), v_peak=250)["inner"] == 1.0, "inner = outer keeps one value on every layer")
for k in ("clearance_steady", "clearance_impulse"): ok(len(TB[k]["upper_v"]) == len(TB[k]["mm"]) and TB[k]["mm"] == sorted(TB[k]["mm"]), k + " rows complete and rising")
for c in TB["creepage_pwb"]["columns"].values(): ok(len(c["mm"]) == len(TB["creepage_pwb"]["upper_v"]) and c["mm"] == sorted(c["mm"]), "creepage rows complete and rising")
print("%d failed" % len(bad)); sys.exit(1 if bad else 0)

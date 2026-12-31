"""python3 tools/fab/tests/test_order_notes.py: rule set from the board's stack-up, the board options, and gates that did
not run. Plain python on boards in the repo (the pack templates); no Docker, no gerbonara."""
import os, sys, re, json, shutil, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); FAB = os.path.dirname(HERE); ROOT = os.path.dirname(os.path.dirname(FAB))
sys.path.insert(0, FAB)
import order_notes as O
R = json.load(open(O.RULES)); T = lambda b: os.path.join(ROOT, "tools/layout/boards", b, "template/board.kicad_pcb")
NL = lambda b: os.path.join(ROOT, "designs", b, "out/netlist.json")
tmp = tempfile.mkdtemp()
try:
    assert [O.oz(x) for x in (0.0152, 0.0175, 0.035, 0.07, None)] == [0.5, 0.5, 1, 2, None]
    # rule set from the board
    pick = lambda p: O.choose(O.facts(p), R)
    assert pick(T("hbridge"))[:2] == ("jlc_4l_2oz", "exact"), pick(T("hbridge"))
    assert pick(T("usbhub"))[:2] == ("jlc_4l_1oz", "exact")
    assert pick(os.path.join(ROOT, "designs/pdtap/layout/pdtap.kicad_pcb"))[:2] == ("jlc_4l_1oz", "exact")
    assert pick(os.path.join(ROOT, "designs/planarllc/layout/planarllc.kicad_pcb"))[:2] == ("jlc_6l_2oz", "exact")
    k, kind, why = pick(T("kvm")); assert (k, kind) == ("jlc_4l_1oz", "standin") and "NO RULE SET" in why and "6 copper layers, 1 oz" in why, why
    # no stack-up block: never a silent default
    p = os.path.join(tmp, "bare.kicad_pcb"); t = open(T("usbhub")).read(); open(p, "w").write(t.replace(O.stack._block(t, "(stackup"), ""))
    k, kind, why = pick(p); assert kind == "standin" and "UNKNOWN weight" in why, why
    assert "NOT IN THE BOARD FILE" in "\n".join(O.options(p, NL("usbhub")))
    # options
    h = "\n".join(O.options(T("hbridge"), NL("hbridge")))
    for s in ("Layers: **4**", "76.00 x 46.00 mm", "Outer copper: **2 oz**", "Inner copper: **1 oz**", "not named in the design files", "none declared"): assert s in h, (s, h)
    u = "\n".join(O.options(T("usbhub"), NL("usbhub")))
    for s in ("Outer copper: **1 oz**", "Inner copper: **0.5 oz**", "JLC04161H-7628", "Impedance control: **YES**, 5 controlled pairs", "90 ohm"): assert s in u, (s, u)
    # gates: a check that did not run is NOT RUN, neither a pass nor a fault of the board
    def notes(g1, g2, src, dfm=None, forced=None, board="hbridge"):
        d = tempfile.mkdtemp(dir=tmp)
        open(os.path.join(d, "ORDER-NOTES.md"), "w").write("# x\n\n%s\n\n## Pre-fab gate: %s\n" % (O.PENDING, "FAIL" if g1 else "pass"))
        if dfm: json.dump(dfm, open(os.path.join(d, "x-dfm.json"), "w"))
        O.finish(d, "x", T(board), g1, g2, forced, src); return open(os.path.join(d, "ORDER-NOTES.md")).read()
    ok = {"result": "pass", "findings": [{"severity": "warn"}]}
    n = notes(0, 3, "notrun")
    assert "GERBER DFM CHECK DID NOT RUN" in n and O.DFM_INSTALL in n and "SOURCING GATE DID NOT RUN" in n and "INCOMPLETE" in n and "FAIL" not in n and O.PENDING not in n, n
    assert n.index("DID NOT RUN") < n.index("## Pre-fab gate")
    n = notes(0, 0, "notrun", ok); assert "## Pre-fab gate: pass\n" in n and "jlc_4l_2oz" in n and "UNVERIFIED" in n, n
    n = notes(0, 0, "notrun", ok, board="kvm"); assert "STAND-IN" in n and "DO NOT FIT" in n, n
    n = notes(0, 0, "notrun", ok, forced="jlc_6l_2oz"); assert "it is not this board's" in n, n
    assert "## Pre-fab gate: FAIL" in notes(1, 0, "notrun", ok) and "FAIL (gerber DFM" in notes(0, 1, "notrun", {"result": "FAIL", "findings": [{"severity": "fail"}]})
    # a missing module is exit 3 with the install line
    open(os.path.join(tmp, "gerbonara.py"), "w").write("raise ImportError('No module named gerbonara')\n")
    r = subprocess.run([sys.executable, os.path.join(FAB, "gerber_dfm.py"), "x.zip"], capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=tmp))
    assert r.returncode == 3 and "NOT RUN" in r.stdout and "pip install --ignore-installed blinker gerbonara" in r.stdout, r
finally: shutil.rmtree(tmp)
print("order_notes: all tests pass")

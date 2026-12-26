#!/usr/bin/env python3
"""Does Diode keep reference designators when a part is added? Same rail, two naming styles.
usage: refdes_test.py <scratch dir> <pcbc dir>
Style A: instances named like refdes (C206 ...), as in run_trial.py. Style B: descriptive names (CIN, COUT, CBULK1 ...).
Adds COUT2, then CA_FILTER (sorts first), applying after each step, and prints instance -> reference."""
import os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "tools"))
from sx import parse, find, val
SCR, PCBC = sys.argv[1], os.path.join(sys.argv[2], "pcbc")
NAMES = {"C206": "CIN", "C207": "COUT", "C208": "CBULK1", "C209": "CBULK2", "C210": "CBULK3", "C211": "CBULK4",
         "C212": "CBULK5", "C213": "CBULK6", "U204": "BUCK", "L201": "LBUCK"}
def refs(ws):
    t = parse(open(os.path.join(ws, "eda/rail.kicad_sch")).read()); out = {}
    for s in find(t, "symbol"):
        pr = {val(p[1]): val(p[2]) for p in find(s, "property")}
        if "Path" in pr: out[pr["Path"].split(".")[0]] = pr["Reference"]
    return out
for style in ("refdes_names", "descriptive_names"):
    ws = os.path.join(SCR, "refdes", style); shutil.rmtree(ws, ignore_errors=True); os.makedirs(ws)
    for f in os.listdir(os.path.join(HERE, "zener")):
        if not f.endswith(".zen"): shutil.copy(os.path.join(HERE, "zener", f), ws)
    open(os.path.join(ws, "pcb.toml"), "w").write('[workspace]\npcb-version = "0.4"\n\n[board]\nname = "rail"\npath = "rail.zen"\n')
    src = open(os.path.join(HERE, "zener/rail_base.zen")).read()
    n = lambda k: NAMES[k] if style == "descriptive_names" else k
    if style == "descriptive_names":
        for a, b in NAMES.items(): src = src.replace(f'name = "{a}"', f'name = "{b}"')
    adds = [("COUT2" if style == "descriptive_names" else "C214", "22uF", "0805"),
            ("CA_FILTER" if style == "descriptive_names" else "C199", "100nF", "0402")]
    steps = [src]
    for name, value, pkg in adds:
        src = src.replace("#ADD_HERE", f'Capacitor(name = "{name}", value = "{value}", voltage = "25V", package = "{pkg}", P1 = V3V3, P2 = GND)\n#ADD_HERE')
        steps.append(src)
    prev = None
    for i, s in enumerate(steps):
        open(os.path.join(ws, "rail.zen"), "w").write(s)
        subprocess.run([PCBC, "apply", "schematic", "--no-open", "--offline", "rail.zen"], cwd=ws, capture_output=True)
        r = refs(ws)
        changed = [f"{k}:{prev[k]}->{r[k]}" for k in prev if k in r and prev[k] != r[k]] if prev else []
        print(f"{style} step {i}: {' '.join(f'{k}={v}' for k, v in sorted(r.items()))}")
        if prev is not None: print(f"   existing refs changed: {len(changed)} {changed}")
        prev = r

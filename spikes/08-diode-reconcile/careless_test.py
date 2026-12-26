#!/usr/bin/env python3
"""Careless edit: shift Diode's C207 symbol 20.32 mm by text, leaving its wires and power symbols behind (connections
broken), change no code, run `pcbc build` and `pcbc apply schematic`. Prints build warnings, the coordinate diff and
the KiCad connectivity check. usage: careless_test.py <scratch dir from run_trial.py> <pcbc dir>"""
import os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(HERE, "tools")
SCR, PCBC = sys.argv[1], os.path.join(sys.argv[2], "pcbc")
ws = os.path.join(SCR, "careless"); shutil.rmtree(ws, ignore_errors=True)
shutil.copytree(os.path.join(SCR, "zw/base"), ws, ignore=shutil.ignore_patterns("eda"))
shutil.copytree(os.path.join(SCR, "z/tidy"), ws + "/eda", ignore=shutil.ignore_patterns("*.png", "*.pdf", "*.net", "*.json"))
p = ws + "/eda/rail.kicad_sch"; s = open(p).read()
i = s.index('(property "Path" "C207.C"'); j = s.rfind("\n\t(symbol", 0, i); k = s.index("\n\t)", i) + 3
s = s[:j] + re.sub(r"\(at (-?[\d.]+) ", lambda m: f"(at {round(float(m.group(1)) + 20.32, 2)} ", s[j:k]) + s[k:]
open(p, "w").write(s); shutil.copy(p, ws + "/before.kicad_sch")
b = subprocess.run([PCBC, "build", "--offline"], cwd=ws, capture_output=True, text=True)
print("\n".join(l for l in (b.stdout + b.stderr).splitlines() if "disconnected" in l or "separate" in l))
a = subprocess.run([PCBC, "apply", "schematic", "--no-open", "--offline", "rail.zen"], cwd=ws, capture_output=True, text=True)
print([l for l in (a.stdout + a.stderr).splitlines() if "✓" in l])
subprocess.run(["python3", T + "/sch_diff.py", ws + "/before.kicad_sch", p])
subprocess.run([T + "/kicad_check.sh", ws + "/eda", "rail.kicad_sch", os.path.join(SCR, "code/base/netlist.json"), ws + "/careless.png"],
               env=dict(os.environ, REMAP="1"))

#!/usr/bin/env python3
"""Spike 08 driver: the same block (spike-01 3V3 rail), the same human tidy-up idea, the same code changes, run
through Diode's `pcbc apply schematic` (persistent sheet + reconcile) and through our spike-01 drawer (redraw).

usage: run_trial.py <scratch dir> <pcbc binary dir (pcbc with lib/std beside it)>
Needs: SYMBOL_DIRS (KiCad 10 symbols, for our drawer), docker image kicad/kicad:10.0.9, pdftoppm.
Writes <scratch>/results.json and PNGs. Never signs in, never quotes, runs pcbc with --offline.
"""
import json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tools")
sys.path.insert(0, T)
from sch_diff import diff

SCR, PCBC_DIR = sys.argv[1], sys.argv[2]
PCBC = os.path.join(PCBC_DIR, "pcbc")
DRAW = os.path.join(HERE, "../01-blocks-as-code/design/draw.py")
VARIANTS = ["add", "pullup", "remove", "rename"]
# the human tidy-up, per tool (refs as drawn by each tool; each tool's base sheet looks different)
TIDY = {
    "diode": ["L1=30.48,-76.2", "C207=45.72,-43.18", "label:3V3_SLEEP#0=-5.08,0", "label:SW_3V3#1=0,-2.54"],
    "ours": ["C207=0,5.08", "C206=0,7.62", "label:SW_3V3#0=0,-5.08", "label:3V3_SLEEP#0=-7.62,0",
             "label:PACK_P#1=-7.62,0"],
}

def sh(cmd, **kw):
    r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **kw)
    return r.returncode, r.stdout + r.stderr

def zen_variant(v):
    s = open(os.path.join(HERE, "zener/rail_base.zen")).read()
    if v == "add":
        s = s.replace("#ADD_HERE", 'Capacitor(name = "C214", value = "22uF", voltage = "25V", package = "0805", P1 = V3V3, P2 = GND)')
    if v == "pullup":
        s = s.replace("#ADD_HERE", 'Resistor(name = "R215", value = "10kohms", package = "0402", P1 = SLEEP_N, P2 = V3V3)')
        s = s.replace('Capacitor = Module(', 'Resistor = Module("@stdlib/generics/Resistor.zen")\nCapacitor = Module(')
    if v == "remove":
        s = re.sub(r'Capacitor\(name = "C213".*\n', "", s)
    if v == "rename":
        s = s.replace('Net("SW_3V3")', 'Net("SW_BUCK")')
    return s.replace("#ADD_HERE\n", "")

def kicad_check(d, sch, code_netlist, png, remap):
    env = dict(os.environ, REMAP="1" if remap else "")
    rc, out = sh([os.path.join(T, "kicad_check.sh"), d, sch, code_netlist, png], env=env)
    m = re.search(r"connectivity: .*?(\d+) differences", out)
    erc = re.search(r"ERC: (\d+) violations (.*)", out)
    errs = sum(int(n) for n in re.findall(r"\('error', '[a-z_]+'\): (\d+)", out))
    refmap = re.search(r"refdes \(sheet -> code name\): (.*)", out)
    return dict(conn_diffs=int(m.group(1)) if m else None, erc_total=int(erc.group(1)) if erc else None,
                erc_errors=errs, erc_detail=erc.group(2) if erc else "", sheet_to_code_refs=refmap.group(1) if refmap else "",
                log=out.strip())

def tidy_kept(base, tidy, after):
    rc, out = sh(["python3", os.path.join(T, "tidy_kept.py"), base, tidy, after])
    return out.strip()

def ours_netlist(v, out):
    rc, o = sh(["python3", os.path.join(HERE, "ours/rail_top.py"), out, v]); assert rc == 0, o
    return os.path.join(out, "netlist.json")

def run_ours():
    R = {}
    base = os.path.join(SCR, "ours/base"); ours_netlist("base", base)
    sh(["python3", DRAW, base, base + "/sheets", "rail"])
    bs = base + "/sheets/3v3_rail.kicad_sch"
    tid = os.path.join(SCR, "ours/tidy"); os.makedirs(tid, exist_ok=True)
    shutil.copy(base + "/sheets/rail.kicad_sch", tid)
    rc, o = sh(["python3", os.path.join(T, "tidy.py"), bs, tid + "/3v3_rail.kicad_sch"] + TIDY["ours"]); assert rc == 0, o
    R["base"] = kicad_check(base + "/sheets", "rail.kicad_sch", base + "/netlist.json", base + "/ours_base.png", False)
    R["tidy"] = kicad_check(tid, "rail.kicad_sch", base + "/netlist.json", tid + "/ours_tidy.png", False)
    for v in VARIANTS:
        d = os.path.join(SCR, "ours", v); nl = ours_netlist(v, d)
        rc, o = sh(["python3", DRAW, d, d + "/sheets", "rail"]); assert rc == 0, o
        after = d + "/sheets/3v3_rail.kicad_sch"
        R[v] = dict(from_generated=diff(bs, after), from_tidy=diff(tid + "/3v3_rail.kicad_sch", after),
                    tidy_kept=tidy_kept(bs, tid + "/3v3_rail.kicad_sch", after),
                    kicad=kicad_check(d + "/sheets", "rail.kicad_sch", nl, f"{d}/ours_{v}.png", False))
    return R

def zen_ws(name):
    ws = os.path.join(SCR, "zw", name)
    shutil.rmtree(ws, ignore_errors=True); os.makedirs(ws)
    for f in os.listdir(os.path.join(HERE, "zener")):
        if not f.endswith(".zen"): shutil.copy(os.path.join(HERE, "zener", f), ws)
    open(os.path.join(ws, "pcb.toml"), "w").write(
        '[workspace]\nrepository = "github.com/example/rail"\npcb-version = "0.4"\n\n[board]\nname = "rail"\npath = "rail.zen"\n')
    return ws

def pcbc(ws, *args):
    rc, out = sh([PCBC] + list(args) + ["--offline"], cwd=ws)
    keep = [l for l in out.splitlines() if re.search(r"disconnected|missing|✓|Error|error:|equival|moved|unexpected", l)]
    return rc, keep

def run_diode():
    R = {}
    ws = zen_ws("base"); open(ws + "/rail.zen", "w").write(zen_variant("base"))
    rc, log = pcbc(ws, "apply", "schematic", "--no-open", "rail.zen"); assert rc == 0, log
    base = os.path.join(SCR, "z/base"); shutil.rmtree(base, ignore_errors=True); shutil.copytree(ws + "/eda", base)
    tid = os.path.join(SCR, "z/tidy"); shutil.rmtree(tid, ignore_errors=True); shutil.copytree(base, tid)
    rc, o = sh(["python3", os.path.join(T, "tidy.py"), base + "/rail.kicad_sch", tid + "/rail.kicad_sch"] + TIDY["diode"]); assert rc == 0, o
    code_base = ours_netlist("base", os.path.join(SCR, "code/base"))
    R["base"] = kicad_check(base, "rail.kicad_sch", code_base, base + "/diode_base.png", True)
    R["tidy"] = kicad_check(tid, "rail.kicad_sch", code_base, tid + "/diode_tidy.png", True)
    for v in VARIANTS:
        code = ours_netlist(v, os.path.join(SCR, "code", v))
        res = {}
        for start in ("generated", "tidy"):
            ws = zen_ws(f"{v}_{start}"); open(ws + "/rail.zen", "w").write(zen_variant(v))
            src = base if start == "generated" else tid
            shutil.copytree(src, ws + "/eda", ignore=shutil.ignore_patterns("*.png", "*.pdf", "*.net", "*.json"))
            rcb, blog = pcbc(ws, "build")
            rca, alog = pcbc(ws, "apply", "schematic", "--no-open", "rail.zen")
            out = os.path.join(SCR, "z", f"{v}_{start}"); shutil.rmtree(out, ignore_errors=True); shutil.copytree(ws + "/eda", out)
            res[f"from_{start}"] = diff(src + "/rail.kicad_sch", out + "/rail.kicad_sch")
            res[f"from_{start}"]["build_log"] = blog; res[f"from_{start}"]["apply_log"] = alog; res[f"from_{start}"]["apply_rc"] = rca
            res[f"kicad_{start}"] = kicad_check(out, "rail.kicad_sch", code, f"{out}/diode_{v}_{start}.png", True)
        res["tidy_kept"] = tidy_kept(base + "/rail.kicad_sch", tid + "/rail.kicad_sch", os.path.join(SCR, "z", f"{v}_tidy", "rail.kicad_sch"))
        R[v] = res
    return R

if __name__ == "__main__":
    which = sys.argv[3] if len(sys.argv) > 3 else "both"
    res = {}
    if which in ("both", "ours"): res["ours"] = run_ours()
    if which in ("both", "diode"): res["diode"] = run_diode()
    json.dump(res, open(os.path.join(SCR, f"results_{which}.json"), "w"), indent=1)
    print(json.dumps(res, indent=1)[:200])

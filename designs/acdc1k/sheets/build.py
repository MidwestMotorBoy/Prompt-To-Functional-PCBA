"""build.py [outdir] [--only sheet,...]: writes the hand-placed sheets as a KiCad project and checks each against the netlist and for overlaps."""
import importlib, os, shutil, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
from lib import *
ORDER = ["mains", "pfc_power", "pfc_control", "bridge", "bridge_control", "start_logic", "rectifier", "loops", "protection", "mcu", "usb"]
def main(out, only):
    os.makedirs(out, exist_ok=True); nl = Netlist(os.path.join(HERE, "../out/netlist.json")); root = uid("root", PROJECT); sheets, bad = [], 0
    for name in ORDER:
        if only and name not in only or not os.path.exists(os.path.join(HERE, name + ".py")): continue
        m = importlib.import_module(name); s = Sheet(nl, name, m.TITLE_TEXT); m.draw(s); s.finish()
        page = ORDER.index(name) + 3; sheets.append((s, page, m)); s.write(f"{out}/{name}.kicad_sch", page, root)
        c, l = s.check(), s.lint(); bad += len(c) + len(l)
        print(f"{name}: {len(s.parts)} parts, {len(c)} wiring faults, {len(l)} overlaps")
        for x in c: print("  NET  " + x)
        for x in l: print("  LOOK " + x)
    seen = {}
    for s, *_ in sheets:
        for r in s.parts: seen.setdefault(r, []).append(s.name)
    twice = {r: n for r, n in seen.items() if len(n) > 1}; missing = sorted(set(nl.comps) - set(seen))
    if twice: print("drawn on two sheets:", twice); bad += len(twice)
    if missing and not only: print("not drawn:", " ".join(missing)); bad += len(missing)
    used = {x for s, *_ in sheets for x in s.used_notes}; left = [(k, i) for k, v in nl.notes.items() for i in range(len(v)) if (k, i) not in used]
    if left and not only: print("notes not shown:", left); bad += len(left)
    import overview
    overview.write(f"{out}/{PROJECT}.kicad_sch", root, sheets, nl)
    open(f"{out}/{PROJECT}.kicad_pro", "w").write('{"erc": {"rule_severities": {"power_pin_not_driven": "warning"}}, "meta": {"filename": "acdc1k.kicad_pro", "version": 3}, "schematic": {"page_layout_descr_file": "acdc1k.kicad_wks"}}\n')
    shutil.copy(os.path.join(HERE, "acdc1k.kicad_wks"), out)
    print("faults in all:", bad); return bad
if __name__ == "__main__":
    a = sys.argv[1:]; only = a[a.index("--only") + 1].split(",") if "--only" in a else None
    sys.exit(1 if main(a[0] if a and a[0] != "--only" else os.path.join(HERE, "../out/sheets"), only) else 0)

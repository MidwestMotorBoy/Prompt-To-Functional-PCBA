"""draw.py <design dir> [out dir] [--only page,...]: writes the hand-placed pages of designs/<board>/sheets/ as a KiCad project.

designs/<board>/sheets/pages.py holds
  COMPANY = "ledring: round LED light board"      line in the title block
  PAGES = ["power", "leds"]                       page files beside it, in reading order
  OVERVIEW = dict(...)                            two pages or more: the block diagram that becomes page 1 (see overview.py)
  GROUNDS = {"SGND": "GNDS"}                      optional: more ground nets and their KiCad power symbols
  HIDE_PIN_NAMES = {"board:T1"}                   optional: symbols whose pin names would sit on the drawing
Every page is checked against out/netlist.json (wrong or missing wires by name) and for overlaps. Exit 1 on any fault."""
import importlib, json, os, shutil, sys, traceback
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import board
from board import Netlist, Sheet, uid

def main(design, out, only):
    design = os.path.abspath(design); src = os.path.join(design, "sheets"); name = os.path.basename(design)
    if not os.path.exists(os.path.join(src, "pages.py")):
        print(f"no {os.path.join(src, 'pages.py')}: this board has no hand-placed schematic yet. Write its pages: skills/schematic-drawing/SKILL.md"); return 1
    sys.path.insert(0, src); os.environ["SYMBOL_DIRS"] = os.environ["SYMBOL_DIRS"] + os.pathsep + os.path.join(design, "symbols")
    P = importlib.import_module("pages")
    board.PROJECT, board.COMPANY, board.SINGLE = name, getattr(P, "COMPANY", name), len(P.PAGES) == 1
    board.GROUNDS.update(getattr(P, "GROUNDS", {})); board.HIDE_PIN_NAMES |= set(getattr(P, "HIDE_PIN_NAMES", ()))
    os.makedirs(out, exist_ok=True); nl = Netlist(os.path.join(design, "out/netlist.json")); root = uid("root", name); sheets, bad = [], 0
    for i, pg in enumerate(P.PAGES):
        if only and pg not in only: continue
        m = importlib.import_module(pg); s = Sheet(nl, pg, m.TITLE_TEXT, getattr(m, "SIDE", board.ISO)); 
        try: m.draw(s); s.finish()
        except (KeyError, ValueError, AssertionError) as e:
            ln = [f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename.endswith(pg + '.py')]; print(f"{pg}.py line {ln[-1] if ln else '?'}: {e.args[0] if e.args else e} (a part must be added before a wire names its pin)"); return 1
        page = 1 if board.SINGLE else i + 2; sheets.append((s, page, m)); s.write(f"{out}/{name if board.SINGLE else pg}.kicad_sch", page, root)
        c, l = s.check(), s.lint(); bad += len(c) + len(l)
        print(f"{pg}: {len(s.parts)} parts, {len(c)} wiring faults, {len(l)} overlaps")
        for x in c: print("  NET  " + x)
        for x in l: print("  LOOK " + x)
    seen = {}
    for s, *_ in sheets:
        for r in s.parts: seen.setdefault(r, []).append(s.name)
    twice = {r: n for r, n in seen.items() if len(n) > 1}; missing = sorted(set(nl.comps) - set(seen))
    if twice: print("drawn on two pages:", twice); bad += len(twice)
    if missing and not only: print("not drawn:", " ".join(missing)); bad += len(missing)
    used = {x for s, *_ in sheets for x in s.used_notes}; left = [(k, i) for k, v in nl.notes.items() for i in range(len(v)) if (k, i) not in used]
    if left and not only: print("notes from top.py not shown:", left); bad += len(left)
    if not board.SINGLE and not only:
        import overview
        if not hasattr(P, "OVERVIEW"): print("no OVERVIEW in pages.py: a drawing of several pages starts with a block diagram"); bad += 1
        else: bad += overview.write(f"{out}/{name}.kicad_sch", root, sheets, P.OVERVIEW)
    json.dump({"erc": {"rule_severities": {"power_pin_not_driven": "warning"}}, "meta": {"filename": name + ".kicad_pro", "version": 3}, "schematic": {"page_layout_descr_file": "page.kicad_wks"}}, open(f"{out}/{name}.kicad_pro", "w"))
    shutil.copy(os.path.join(HERE, "page.kicad_wks"), out)
    print("faults in all:", bad); return 1 if bad else 0
if __name__ == "__main__":
    a = sys.argv[1:]; only = None
    if "--only" in a: i = a.index("--only"); only = a[i + 1].split(","); del a[i:i + 2]
    if not a: sys.exit(__doc__)
    sys.exit(main(a[0], a[1] if len(a) > 1 else os.path.join(a[0], "out/sheets"), only))

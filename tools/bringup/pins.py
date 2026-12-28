"""Pin tables (number -> name, type) for every part of a design, read from the symbols embedded in its drawn sheets.

The drawn sheets (out/sheets/*.kicad_sch, written by build.sh) carry a copy of every symbol they use in lib_symbols,
so no KiCad library is needed. If a design has no drawn sheets, SYMBOL_DIRS (as build.sh uses it) is tried.
"""
import glob, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DESIGN_KERNEL = os.path.join(HERE, "..", "..", "spikes", "01-blocks-as-code", "design")
sys.path.insert(0, DESIGN_KERNEL)
from sx import parse, find, first, get, val   # noqa: E402


def _unit_pins(sym):
    out = []
    for u in find(sym, "symbol"):
        try:
            unit, style = (int(v) for v in val(u[1]).rsplit("_", 2)[-2:])
        except ValueError:
            continue
        if style > 1:
            continue
        for p in find(u, "pin"):
            num = get(p, "number")
            nums = [num]
            if num.startswith("[") and num.endswith("]"):
                nums = []
                for tok in num[1:-1].split(","):
                    if "-" in tok and all(t.strip().isdigit() for t in tok.split("-")):
                        a, b = (int(t) for t in tok.split("-")); nums += [str(i) for i in range(a, b + 1)]
                    else:
                        nums.append(tok.strip())
            for n in nums:
                out.append({"num": n, "name": get(p, "name"), "type": p[1]})
    return out


def from_sheets(sheet_dir):
    """{lib_id: [pins]} from every lib_symbols block in the drawn sheets."""
    libs = {}
    for f in sorted(glob.glob(os.path.join(sheet_dir, "*.kicad_sch"))):
        t = parse(open(f, encoding="utf-8").read())
        ls = first(t, "lib_symbols")
        if not ls:
            continue
        syms = {val(s[1]): s for s in find(ls, "symbol")}
        for lid, s in syms.items():
            if lid in libs:
                continue
            ext = get(s, "extends")
            pins = _unit_pins(s)
            if not pins and ext:              # derived symbol stored unflattened: take the base's pins
                base = syms.get(lid.split(":")[0] + ":" + ext) or syms.get(ext)
                pins = _unit_pins(base) if base else []
            libs[lid] = pins
    return libs


def pin_table(design_dir, netlist):
    """{ref: {pad: {"name", "type"}}} for every part in the netlist. Parts whose symbol is not found get {}."""
    libs = from_sheets(os.path.join(design_dir, "out", "sheets"))
    missing = {c["lib"] for c in netlist["comps"].values()} - set(libs)
    if missing and os.environ.get("SYMBOL_DIRS"):
        import symlib
        for lid in missing:
            try:
                libs[lid] = [{"num": p["num"], "name": p["name"], "type": p["type"]} for p in symlib.pins(*lid.split(":", 1))]
            except KeyError:
                pass
    out = {}
    for ref, c in netlist["comps"].items():
        out[ref] = {p["num"]: {"name": p["name"], "type": p["type"]} for p in libs.get(c["lib"], [])}
    return out

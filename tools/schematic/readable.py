"""readable.py <sheet dir> [constraints.json]: is this schematic drawn as a circuit a person can follow, or as scattered pieces?

Reads the .kicad_sch files, whoever drew them, and judges each page. A page FAILS when
  scattered   more than 15 % of its parts are joined to no other part by a wire (only by names)
  cut nets    more than 20 % of its signal nets are cut into pieces joined only by a repeated name
  boxed gnd   ground is written as a net label instead of a ground symbol
  words       there is no sentence that says what the page does
  small       a reference or value is smaller than 1.5 mm
  paper       it is not A4 or A3 (an odd size prints tiny)
  empty       the drawing covers less than 30 % of the page's width x height (pieces lost on a big sheet)
Exit 1 if any page fails. Passing does not make a page good: look at every page as well (skills/schematic-drawing)."""
import glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../spikes/01-blocks-as-code/design"))
from sx import find, first, get, parse, val
LONE, CUT, FILL = .15, .20, .30
SIZES = {"A4": (297, 210), "A3": (420, 297)}
GND = lambda n: n.upper().lstrip("/") in ("GND", "PGND", "AGND", "DGND", "SGND", "UGND", "EARTH", "PE", "VSS")
SOLO = ("TestPoint", "MountingHole", "Fiducial", "Logo", "Jumper", "Conn", "Screw", "USB", "HDMI", "RJ45")      # may stand alone, joined by names

def k(x, y): return (round(float(x) * 100), round(float(y) * 100))
def page(path, supplies):
    t = parse(open(path).read()); syms = find(t, "symbol"); libs = {val(s[1]): s for s in find(first(t, "lib_symbols", ["x"]), "symbol")}
    par = {}
    def f(x):
        par.setdefault(x, x)
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    segs = [tuple(k(*p[1:3]) for p in find(first(w, "pts"), "xy")) for w in find(t, "wire")]
    on = lambda p, a, b: min(a[0], b[0]) - 1 <= p[0] <= max(a[0], b[0]) + 1 and min(a[1], b[1]) - 1 <= p[1] <= max(a[1], b[1]) + 1
    for a, b in segs: par[f(a)] = f(b)
    def tie(p):
        for a, b in segs:
            if on(p, a, b): par[f(p)] = f(a)
    for a, b in segs: tie(a); tie(b)
    for j in find(t, "junction"): tie(k(*first(j, "at")[1:3]))
    parts, power, small, xs, ys = {}, {}, set(), [], []
    for s in syms:
        lib = val(first(s, "lib_id")[1]); at = first(s, "at"); x, y, rot = float(at[1]), float(at[2]), int(float(at[3])) if len(at) > 3 else 0
        mir = first(s, "mirror"); mir = val(mir[1]) if mir else ""; unit = int(get(s, "unit", "1")); props = {val(p[1]): p for p in find(s, "property")}; ref = val(props["Reference"][2])
        pw = ref.startswith("#"); xs.append(x); ys.append(y)
        if not pw:
            for n in ("Reference", "Value"):
                e = first(props[n], "effects"); size = float(first(first(e, "font"), "size")[1]); hid = first(e, "hide") or first(props[n], "hide")
                if size < 1.5 and not hid and "hide" not in [c for c in e if isinstance(c, str)]: small.add(ref)
        pts = []
        lib = val(first(s, "lib_name")[1]) if first(s, "lib_name") else lib
        for u in find(libs.get(lib, ["x"]), "symbol"):
            un, st = (int(v) for v in val(u[1]).rsplit("_", 2)[-2:])
            if un not in (0, unit) or st > 1: continue
            for p in find(u, "pin"):
                a = first(p, "at"); px, py = float(a[1]), float(a[2])
                px, py = {0: (px, py), 90: (-py, px), 180: (-px, -py), 270: (py, -px)}[rot % 360]
                if mir == "y": px = -px
                if mir == "x": py = -py
                q = k(x + px, y - py); tie(q); pts.append((q, val(first(p, "number")[1])))
        if pw: [power.setdefault(q, val(props["Value"][2])) for q, _ in pts]
        else: parts.setdefault(ref, dict(lib=lib, pts=[]))["pts"] += pts
    if not parts: return None                                            # the block diagram
    names = [(val(l[1]), k(*first(l, "at")[1:3]), kind) for kind in ("label", "global_label", "hierarchical_label") for l in find(t, kind)]
    for _, p, _k in names: tie(p)
    root = {}
    for r, d in parts.items():
        for q, _ in d["pts"]: root.setdefault(f(q), set()).add(r)
    nc = {k(*first(n, "at")[1:3]) for n in find(t, "no_connect")}
    joined = {r for g in root.values() if len(g) > 1 for r in g}
    lone = sorted(r for r, d in parts.items() if r not in joined and not any(w in d["lib"] for w in SOLO))
    pwr = {v for v in power.values()} | supplies; pieces = {}
    for n, p, _k in names:
        if f(p) in root: pieces.setdefault(n, set()).add(f(p))
    powered = {f(q) for q in power}
    sig = {n: g for n, g in pieces.items() if n.lstrip("/") not in pwr and not GND(n)}
    cut = sorted(n for n, g in sig.items() if len(g) > 1)
    unnamed = {g for g, rs in root.items() if g not in powered and len(rs) > 1} - {g for v in pieces.values() for g in v}
    nsig = len(sig) + len(unnamed); boxed = sorted({n for n, _, _k in names if GND(n)})
    words = [val(x[1]) for x in find(t, "text")]; say = any(len(w.split()) >= 9 for w in words)
    pp = first(t, "paper"); size = val(pp[1]); W, H = SIZES.get(size, (0, 0)) if size != "User" else (float(pp[2]), float(pp[3]))
    size = next((n for n, wh in SIZES.items() if (W, H) == wh), size)
    for a, b in segs: xs += [a[0] / 100, b[0] / 100]; ys += [a[1] / 100, b[1] / 100]
    fill = (max(xs) - min(xs)) * (max(ys) - min(ys)) / (W * H) if W else 0
    bad = []
    if len(lone) > LONE * len(parts): bad.append(f"scattered: {len(lone)} of {len(parts)} parts have no wire to another part: {' '.join(lone[:12])}")
    if len(cut) > max(1, CUT * nsig): bad.append(f"cut nets: {len(cut)} of {nsig} signal nets are pieces joined by name only: {' '.join(cut[:12])}")
    if boxed: bad.append(f"boxed gnd: {' '.join(boxed)} drawn as a label, use the ground symbol")
    if not say: bad.append("words: no sentence says what this page does")
    if small: bad.append(f"small: {len(small)} parts have text under 1.5 mm")
    if size not in SIZES: bad.append(f"paper: {size} {W:.0f} x {H:.0f} mm, use A4 or A3")
    if fill < FILL: bad.append(f"empty: the drawing covers {fill:.0%} of the page")
    return dict(parts=len(parts), lone=len(lone), cut=len(cut), signals=nsig, fill=round(fill, 2), bad=bad)

def main(d, cons=None):
    supplies = set()
    if cons and os.path.exists(cons): supplies = {n for n, c in json.load(open(cons))["nets"].items() if c.get("kind") == "power"}
    fails = 0; files = sorted(glob.glob(os.path.join(d, "*.kicad_sch")))
    if not files: print("no .kicad_sch in", d); return 1
    for p in files:
        r = page(p, supplies)
        if r is None: print(f"  --   {os.path.basename(p)}: no parts (block diagram)"); continue
        fails += bool(r["bad"]); print(f"  {'FAIL' if r['bad'] else 'ok  '} {os.path.basename(p)}: {r['parts']} parts, {r['lone']} alone, {r['cut']} of {r['signals']} signal nets cut, covers {r['fill']:.0%}")
        for b in r["bad"]: print("         " + b)
    print("READABLE: " + (f"NO, {fails} page(s) fail. Do not hand this drawing to a person" if fails else "passes the numbers. Now look at every page")); return 1 if fails else 0
if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:3]))

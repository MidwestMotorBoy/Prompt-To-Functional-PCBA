"""viapad.py <run dir> <board> [REF ...]      or   viapad.py --dump=<cu_dump.json> --pcb=<board.kicad_pcb> [--out=viapad.json] [REF ...]
(cu_dump.py lists the pads but no vias: --pcb gives them)
Vias whose hole sits in (or within 0.05 mm of) a surface-mount pad. An open hole in a small pad drains the solder
paste into the board: weak or open joints, and small parts that stand up or shift. Pads of BIG_MM2 (4 mm2) and more,
and the exposed pad of a chip at any size, are listed apart: thermal vias belong there (tools/fab/gerber_dfm.py checks their paste). Fine
on boards ordered with filled and capped vias. A report, not a gate: exit 0 (1 with --strict when small pads are hit).
The planner step copper/viaout.py moves such vias beside their pad."""
import json, os, re, sys
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
BIG_MM2 = float(os.environ.get("VIAPAD_BIG", "4")); NEAR = 0.05


def pad_shapes(p):
    """layer -> shapely shape of a pad in a cu_dump.py dump"""
    return {L: unary_union([Polygon(q["ring"], q.get("holes") or []).buffer(0) for q in sh]) for L, sh in p.get("shapes", {}).items() if sh}


def pcb_vias(path):
    """the vias of a .kicad_pcb: net, x, y, size, drill"""
    t = open(path, encoding="utf-8").read(); names = dict(re.findall(r'^\s*\(net (\d+) "([^"]*)"\)', t, re.M)); out = []
    for b in re.split(r"\n\s*\(via\b", t)[1:]:
        g = lambda k: re.search(r"\(%s ([-\d.]+)(?: ([-\d.]+))?\)" % k, b); n = re.search(r'\(net (?:(\d+)|"([^"]*)")', b); at, sz, dr = g("at"), g("size"), g("drill")
        out.append(dict(net=(n.group(2) if n.group(2) is not None else names.get(n.group(1), "")) if n else "", x=float(at.group(1)), y=float(at.group(2)), size=float(sz.group(1)), drill=float(dr.group(1)) if dr else 0.3))
    return out


def is_smd(p):
    d = p.get("drill") or 0
    return not p.get("npth") and not any(d if isinstance(d, (list, tuple)) else [d])


def exposed(pads):
    """ids of the pads that are the exposed (thermal) pad of a chip: 1.5 mm2 and more, and 3 times the chip's middle pad;
    a small one (MSOP, DFN) is under 4 mm2 and still needs its thermal vias"""
    area = {id(p): max([g.area for g in pad_shapes(p).values()] or [0]) for p in pads if is_smd(p)}; by = {}
    for p in pads:
        if id(p) in area: by.setdefault(p["ref"], []).append(area[id(p)])
    return {id(p) for p in pads if id(p) in area and len(by[p["ref"]]) >= 7
            and area[id(p)] >= max(1.5, 3 * sorted(by[p["ref"]])[len(by[p["ref"]]) // 2])}


def scan(pads, vias, big=None):
    """[(pad, layer, shape, via, hole-to-pad gap)] for every via with its hole in an SMD pad under big mm2; the same list for bigger pads"""
    big = BIG_MM2 if big is None else big; small, large = [], []; ep = exposed(pads)
    for p in pads:
        if not is_smd(p): continue
        for L, g in pad_shapes(p).items():
            if not L.endswith(".Cu"): continue
            x0, y0, x1, y1 = g.bounds
            for v in vias:
                r = (v.get("drill") or 0.3) / 2
                if not (x0 - 1 < v["x"] < x1 + 1 and y0 - 1 < v["y"] < y1 + 1): continue
                gap = g.distance(Point(v["x"], v["y"])) - r
                if gap < NEAR - 1e-6: (large if g.area >= big or id(p) in ep else small).append((p, L, g, v, max(gap, 0.0)))
    return small, large


def main():
    a = sys.argv[1:]; opt = dict((x[2:].split("=", 1) + ["1"])[:2] for x in a if x.startswith("--")); pos = [x for x in a if not x.startswith("--")]
    if opt.get("dump"): f, refs = opt["dump"], pos
    elif len(pos) >= 2: f, refs = os.path.join(pos[0], pos[1] + ".e.json"), pos[2:]
    else: sys.exit(__doc__)
    d = json.load(open(f))
    if opt.get("pcb"): d["vias"] = pcb_vias(opt["pcb"])
    if "vias" not in d: sys.exit("viapad: %s lists no vias: add --pcb=<board.kicad_pcb>" % f)
    small, large = scan([p for p in d["pads"] if not refs or p["ref"] in refs], d["vias"])
    small.sort(key=lambda s: s[2].area)
    for p, L, g, v, gap in small:
        print("VIAPAD %s.%s %s (%.2f mm2, %s): via %s at (%.3f, %.3f), hole %s" % (p["ref"], p["num"], p["net"], g.area, L, v["net"], v["x"], v["y"], "in the pad" if gap == 0 else "%.3f mm from it" % gap))
    nb = len({(p["ref"], p["num"]) for p, *_ in large}); ns = len({(p["ref"], p["num"]) for p, *_ in small}); nv = len({(v["x"], v["y"]) for _, _, _, v, _ in small})
    print("VIAPAD total: %d via%s in %d small pad%s%s; %d large pad%s with thermal vias" % (nv, "s" * (nv != 1), ns, "s" * (ns != 1), " (move beside the pad, or order filled and capped vias)" if ns else "", nb, "s" * (nb != 1)))
    if opt.get("out"):
        json.dump(dict(vias=nv, small_pads=ns, large_pads=nb, items=[dict(pad="%s.%s" % (p["ref"], p["num"]), net=p["net"], mm2=round(g.area, 3), via=[v["x"], v["y"]], gap=round(gap, 3)) for p, L, g, v, gap in small]), open(opt["out"], "w"), indent=1)
    if "strict" in opt and ns: sys.exit(1)


if __name__ == "__main__": main()

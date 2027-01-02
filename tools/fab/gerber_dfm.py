"""gerber_dfm.py <gerbers.zip | dir> [--rules jlc_rules.json] [--stackup NAME] [--json out.json] [--md out.md]
Offline DFM gate on the files that are actually uploaded (not the board): the gerber zip and its Excellon drill files.
It never contacts a fab. Checks, each with fail/warn limits from tools/fab/jlc_rules.json:
  layers     layer set, copper count against the job file, file names safe for upload
  outline    Edge.Cuts closes into one board shape
  extents    every layer inside the outline (copper fails; silk past the edge warns: JLC trims it without asking)
  edge       copper to board edge, every copper layer
  clearance  copper to copper of different nets on each layer (uses the gerbers' own net attributes)
  drill      min drill, NPTH min, hole to hole, hole to edge, plated holes with no pad, duplicate holes
  ring       annular ring of every plated hole on both outer layers (vias and component holes separately)
  paste      apertures under the stencil limit, SMD pads with no paste, exposed pads with vias and full paste
  silk       silk line width, silk over mask openings (JLC clips it)
Positions are printed in KiCad board coordinates (y down), so they can be typed into KiCad's cursor.
Without --stackup the default set is used and the report says so; make_fab.sh passes the set that fits the board.
Exit 1 if any check fails, 3 if it could not run because a python module is missing. Needs:
pip install --ignore-installed blinker gerbonara shapely."""
import sys, os, re, json, math, argparse, collections, warnings, tempfile, zipfile
warnings.filterwarnings("ignore")
try:
    from gerbonara import LayerStack
    from gerbonara.utils import MM
    from gerbonara import graphic_primitives as gp
    from shapely.geometry import Point, LineString, Polygon, box
    from shapely.ops import unary_union, polygonize
    from shapely import affinity, STRtree
except ImportError as ex:
    print("gerber DFM NOT RUN: %s. Install: pip install --ignore-installed blinker gerbonara shapely" % ex); sys.exit(3)

HERE = os.path.dirname(os.path.abspath(__file__))
SAFE = re.compile(r"^[A-Za-z0-9._-]+$")

def arc_pts(x1, y1, x2, y2, cx, cy, cw, seg=0.1):
    a1, a2 = math.atan2(y1 - cy, x1 - cx), math.atan2(y2 - cy, x2 - cx); r = math.hypot(x1 - cx, y1 - cy)
    if cw:
        while a2 >= a1: a2 -= 2 * math.pi
    else:
        while a2 <= a1: a2 += 2 * math.pi
    if abs(a2 - a1) < 1e-9: a2 = a1 + (-2 if cw else 2) * math.pi
    n = max(4, int(abs(a2 - a1) * r / seg))
    return [(cx + r * math.cos(a1 + (a2 - a1) * i / n), cy + r * math.sin(a1 + (a2 - a1) * i / n)) for i in range(n + 1)]

def prim_geom(p):
    if isinstance(p, gp.Circle): return Point(p.x, p.y).buffer(p.r, 16)
    if isinstance(p, gp.Rectangle):
        g = box(p.x - p.w / 2, p.y - p.h / 2, p.x + p.w / 2, p.y + p.h / 2)
        return affinity.rotate(g, p.rotation, origin=(p.x, p.y), use_radians=True) if p.rotation else g
    if isinstance(p, gp.Line):
        ls = LineString([(p.x1, p.y1), (p.x2, p.y2)]) if (p.x1, p.y1) != (p.x2, p.y2) else Point(p.x1, p.y1)
        return ls.buffer(max(p.width, 1e-4) / 2, 8)
    if isinstance(p, gp.Arc):
        return LineString(arc_pts(p.x1, p.y1, p.x2, p.y2, p.cx, p.cy, p.clockwise)).buffer(max(p.width, 1e-4) / 2, 8)
    if isinstance(p, gp.ArcPoly):
        pts = list(p.outline)
        if len(pts) < 3: return None
        g = Polygon(pts)
        return g if g.is_valid else g.buffer(0)
    return None

def obj_geom(o):
    """(geometry, dark) for one gerber object; macro apertures can mix polarities, applied in order."""
    g, dark = None, getattr(o, "polarity_dark", True)
    for p in o.to_primitives(MM):
        q = prim_geom(p)
        if q is None or q.is_empty: continue
        if g is None: g = q if p.polarity_dark else None
        elif p.polarity_dark: g = g.union(q)
        else: g = g.difference(q)
    return g, dark

def layer_items(layer):
    """List of (geom, attrs, kind, object) for the dark objects, and the layer's net shape with clears applied."""
    items, run, acc = [], [], None
    for o in layer.objects:
        g, dark = obj_geom(o)
        if g is None or g.is_empty: continue
        if dark:
            at = getattr(o, "attrs", None)
            items.append((g, at if isinstance(at, dict) else {}, type(o).__name__, o)); run.append(g)
        else:
            acc = unary_union(([acc] if acc is not None else []) + run).difference(g); run = []
    shape = unary_union(([acc] if acc is not None else []) + run) if (run or acc is not None) else Polygon()
    return items, shape

def aperfunc(o):
    ap = getattr(o, "aperture", None)
    for k, v in (getattr(ap, "attrs", None) or ()):
        if k == ".AperFunction": return v[0] if isinstance(v, (tuple, list)) else v
    return ""

def label(attrs):
    p, n = attrs.get(".P"), attrs.get(".N")
    s = []
    if p: s.append("%s.%s" % (p[0], p[1]) if len(p) > 1 else p[0])
    elif attrs.get(".C"): s.append(attrs[".C"][0])
    if n and n[0]: s.append("net " + n[0])
    return ", ".join(s)

def board_shape(outline):
    # segment ends are rounded to 1 um: KiCad writes the ends of touching arcs up to 1 nm apart, which would read as an open outline
    segs = []; ends = lambda c: [(round(c[0][0], 3), round(c[0][1], 3))] + list(c[1:-1]) + [(round(c[-1][0], 3), round(c[-1][1], 3))]
    for o in outline.objects:
        for p in o.to_primitives(MM):
            if isinstance(p, gp.Line): segs.append(LineString(ends([(p.x1, p.y1), (p.x2, p.y2)])))
            elif isinstance(p, gp.Arc): segs.append(LineString(ends(list(arc_pts(p.x1, p.y1, p.x2, p.y2, p.cx, p.cy, p.clockwise)))))
            elif isinstance(p, gp.Circle): segs.append(Point(p.x, p.y).buffer(p.r, 64).exterior)
    polys = sorted(polygonize(unary_union(segs)), key=lambda g: -g.area)
    if not polys: return None, 0
    outer = polys[0]; cut = [g for g in polys[1:] if outer.contains(g.representative_point())]
    # nested polygons: a cutout inside a cutout is board again; keep it simple, one level of cutouts
    top = [g for g in cut if not any(h is not g and h.contains(g) for h in cut)]
    return outer.difference(unary_union(top)) if top else outer, len(polys)

class Report:
    def __init__(s): s.f = []; s.seen = collections.OrderedDict()
    def add(s, check, sev, what, xy=None, layer=""):
        s.seen.setdefault(check, None)
        s.f.append({"check": check, "severity": sev, "layer": layer, "what": what,
                    "at": [round(xy[0], 3), round(-xy[1], 3)] if xy else None})
    def touch(s, check): s.seen.setdefault(check, None)
    def status(s, check):
        sv = {x["severity"] for x in s.f if x["check"] == check}
        return "FAIL" if "fail" in sv else "warn" if "warn" in sv else "pass"

TOL = 0.002   # mm: circles are polygons here, so a value exactly at a limit can read a hair under it

def grade(v, lim):
    if v < lim["fail"] - TOL: return "fail"
    if v < lim["warn"] - TOL: return "warn"
    return None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("src"); ap.add_argument("--rules", default=os.path.join(HERE, "jlc_rules.json"))
    ap.add_argument("--stackup"); ap.add_argument("--json"); ap.add_argument("--md"); ap.add_argument("--max", type=int, default=12)
    a = ap.parse_args()
    R = json.load(open(a.rules)); st = a.stackup or R["default"]; L = R["stackups"][st]
    rep = Report()
    # --- layers and names
    if not a.stackup: rep.add("layers", "warn", "no --stackup given: checked with the default set %s, which may not fit this board" % st)
    names = zipfile.ZipFile(a.src).namelist() if a.src.endswith(".zip") else os.listdir(a.src)
    rep.touch("layers")
    for n in names:
        if not SAFE.match(os.path.basename(n)): rep.add("layers", "warn", "file name has characters other than letters, digits, . _ -: %s" % n)
    job = None
    for n in names:
        if n.endswith(".gbrjob"):
            job = json.loads(zipfile.ZipFile(a.src).read(n)) if a.src.endswith(".zip") else json.load(open(os.path.join(a.src, n)))
    S = LayerStack.open(a.src)
    G = S.graphic_layers
    need = [("top", "copper"), ("bottom", "copper"), ("top", "mask"), ("bottom", "mask"), ("mechanical", "outline")]
    for k in need:
        if k not in G: rep.add("layers", "fail", "no %s %s layer found" % k)
    cu = [k for k in G if k[1] == "copper"]
    ncu = len(cu); want = (job or {}).get("GeneralSpecs", {}).get("LayerNumber") or L.get("copper_layers")
    if want and ncu != want: rep.add("layers", "fail", "%d copper layers in the zip, %d expected (%s)" % (ncu, want, "job file" if job else "rules"))
    if not S.drill_layers: rep.add("layers", "fail", "no drill file found")
    if L.get("copper_layers") and ncu != L["copper_layers"]:
        rep.add("layers", "warn", "rules are for %d layers (%s), the zip has %d: pass --stackup" % (L["copper_layers"], st, ncu))
    # --- outline
    rep.touch("outline")
    board, npoly = board_shape(G[("mechanical", "outline")]) if ("mechanical", "outline") in G else (None, 0)
    if board is None or board.is_empty:
        rep.add("outline", "fail", "Edge.Cuts does not close into a board shape"); return finish(a, rep, st, None)
    bnd = board.boundary; bx = board.bounds
    lay = {}
    for k, l in G.items():
        if k[1] == "outline": continue
        lay[k] = layer_items(l)
    # --- extents
    rep.touch("extents")
    inside = board.buffer(1e-3)
    for k, (items, shape) in lay.items():
        out = shape.difference(inside)
        if out.area <= 1e-4: continue
        sev = "warn" if k[1] in ("mask", "paste") else (L["silk_past_edge"] if k[1] == "silk" else "fail")
        for piece in sorted(getattr(out, "geoms", [out]), key=lambda g: -g.area)[:a.max]:
            if piece.area <= 1e-4: continue
            ob = piece.bounds; past = max(bx[0] - ob[0], ob[2] - bx[2], bx[1] - ob[1], ob[3] - bx[3], 0)
            who = sorted({label(at) for g, at, _, _ in items if g.intersects(piece)} - {""})
            rep.add("extents", sev, "%s %s: %.2f mm2 outside the board, %.2f mm past the edge%s" % (
                k[0], k[1], piece.area, past, (" (" + ", ".join(who[:6]) + ")") if who else ""), piece.centroid.coords[0], "%s %s" % k)
    # --- copper to edge
    rep.touch("edge")
    lim = L["copper_to_edge"]
    for k, (items, shape) in lay.items():
        if k[1] != "copper": continue
        bad = []
        for g, at, kind, o in items:
            d = g.distance(bnd)
            if not inside.contains(g.representative_point()): d = 0.0
            sev = grade(d, lim)
            if sev: bad.append((d, sev, g, at))
        for d, sev, g, at in sorted(bad, key=lambda t: t[0])[:a.max]:
            rep.add("edge", sev, "copper %.3f mm from the edge (%s)" % (d, label(at) or "no attributes"), g.representative_point().coords[0], "%s copper" % k[0])
        if len(bad) > a.max: rep.add("edge", "warn", "%d more copper objects under %.2f mm from the edge" % (len(bad) - a.max, lim["warn"]), None, "%s copper" % k[0])
    # --- copper clearance by net
    rep.touch("clearance")
    lim = L["copper_clearance"]
    for k, (items, shape) in lay.items():
        if k[1] != "copper": continue
        geoms = [g for g, *_ in items]; nets = [(at.get(".N") or [None])[0] for _, at, _, _ in items]
        tree = STRtree(geoms); worst = {}
        for i, g in enumerate(geoms):
            if nets[i] in (None, ""): continue
            for j in tree.query(g.buffer(lim["warn"])):
                j = int(j)
                if j <= i or nets[j] in (None, "") or nets[j] == nets[i]: continue
                d = g.distance(geoms[j]); sev = grade(d, lim)
                if sev:
                    key = tuple(sorted((nets[i], nets[j])))
                    if key not in worst or d < worst[key][0]: worst[key] = (d, sev, i, j)
        for key, (d, sev, i, j) in sorted(worst.items(), key=lambda kv: kv[1][0])[:a.max]:
            pt = geoms[i].centroid if d > 0 else geoms[i].intersection(geoms[j]).representative_point()
            rep.add("clearance", sev, "%.3f mm between %s and %s" % (d, label(items[i][1]), label(items[j][1])), pt.coords[0], "%s copper" % k[0])
    # --- drill
    rep.touch("drill"); rep.touch("ring")
    holes = []   # (x, y, dia, plated, geom)
    for d in S.drill_layers:
        plated = not re.search(r"npth|non.?plated", str(getattr(d, "original_path", "") or "").lower())
        for o in d.objects:
            if isinstance(getattr(o, "aperture", None), object) and hasattr(o, "x1"):   # slot (Line)
                dia = o.aperture.diameter if hasattr(o.aperture, "diameter") else o.width
                g = LineString([(o.x1, o.y1), (o.x2, o.y2)]).buffer(dia / 2, 16); x, y = (o.x1 + o.x2) / 2, (o.y1 + o.y2) / 2
            elif hasattr(o, "x"):
                dia = o.aperture.diameter; x, y = o.x, o.y; g = Point(x, y).buffer(dia / 2, 24)
            else: continue
            holes.append((x, y, dia, plated, g))
    if holes:
        for plated, lim, nm in ((True, L["drill_min"], "plated"), (False, L["npth_min"], "non-plated")):
            hs = [h for h in holes if h[3] == plated]
            if not hs: continue
            mn = min(hs, key=lambda h: h[2]); sev = grade(mn[2], lim)
            if sev: rep.add("drill", sev, "smallest %s hole %.3f mm" % (nm, mn[2]), mn[:2])
        tree = STRtree([h[4] for h in holes]); seen = set(); hh = []
        for i, h in enumerate(holes):
            for j in tree.query(h[4].buffer(max(L["hole_to_hole_pad"]["warn"], L["hole_to_hole_via"]["warn"]))):
                j = int(j)
                if j <= i: continue
                o = holes[j]; d = h[4].distance(o[4])
                if math.hypot(h[0] - o[0], h[1] - o[1]) < 1e-3: hh.append(("fail", 0, "duplicate hole (%.2f and %.2f mm at one spot)" % (h[2], o[2]), h[:2])); continue
                lim = L["hole_to_hole_pad"] if max(h[2], o[2]) >= 0.5 else L["hole_to_hole_via"]; sev = grade(d, lim)
                if sev: hh.append((sev, d, ("holes overlap (%.2f and %.2f mm drills, centres %.3f mm apart)" % (h[2], o[2], math.hypot(h[0] - o[0], h[1] - o[1])) if d <= 0 else
                                            "holes %.3f mm apart edge to edge (%.2f and %.2f mm drills)" % (d, h[2], o[2])), h[:2]))
        for sev, d, what, xy in sorted(hh, key=lambda t: t[1])[:a.max]: rep.add("drill", sev, what, xy)
        if len(hh) > a.max: rep.add("drill", "warn", "%d more hole-to-hole findings" % (len(hh) - a.max))
        he = []
        for h in holes:
            d = h[4].distance(bnd) if inside.contains(Point(h[0], h[1])) else 0.0
            sev = grade(d, L["hole_to_edge"])
            if sev: he.append((sev, d, h))
        for sev, d, h in sorted(he, key=lambda t: t[1])[:a.max]: rep.add("drill", sev, "%.2f mm hole %.3f mm from the board edge" % (h[2], d), h[:2])
        # annular ring on both outer layers
        for side in ("top", "bottom"):
            if (side, "copper") not in lay: continue
            items = lay[(side, "copper")][0]
            pads = [(g, at, o) for g, at, kind, o in items if kind == "Flash" or kind == "Region"]
            ptree = STRtree([p[0] for p in pads]); rings = []
            for h in holes:
                if not h[3]: continue
                c = Point(h[0], h[1]); best = None
                for j in ptree.query(c):
                    g, at, o = pads[int(j)]
                    if not g.contains(c): continue
                    r = (g.exterior.distance(c) if hasattr(g, "exterior") else g.boundary.distance(c)) - h[2] / 2
                    if h[4].difference(g).area > 1e-4: r = min(r, 0)
                    if best is None or r > best[0]: best = (r, at)
                if best is None:
                    # a via in a pour has its pad inside a Region; anything else with no copper is a bare plated hole
                    rings.append(("fail", -1, "plated %.2f mm hole with no %s pad" % (h[2], side), h[:2])); continue
                lim = L["pth_ring"] if h[2] >= 0.5 else L["via_ring"]; sev = grade(best[0], lim)
                if sev: rings.append((sev, best[0], "%s ring %.3f mm on a %.2f mm hole (%s)" % (side, best[0], h[2], label(best[1]) or "via"), h[:2]))
            for sev, r, what, xy in sorted(rings, key=lambda t: t[1])[:a.max]: rep.add("ring", sev, what, xy, "%s copper" % side)
            if len(rings) > a.max: rep.add("ring", "warn", "%d more ring findings on %s" % (len(rings) - a.max, side))
    # --- paste
    rep.touch("paste")
    lim = L["paste_min_side"]; cover = []
    for side in ("top", "bottom"):
        if (side, "paste") not in lay or (side, "copper") not in lay: continue
        pitems, pshape = lay[(side, "paste")]
        small = []
        ptree = STRtree([g for g, *_ in pitems])
        for g in getattr(pshape, "geoms", [pshape]):   # one opening = touching strokes and flashes merged (custom pads)
            if g.is_empty: continue
            mr = g.minimum_rotated_rectangle; xs = list(mr.exterior.coords) if hasattr(mr, "exterior") else []
            if len(xs) >= 4:
                s = min(math.dist(xs[0], xs[1]), math.dist(xs[1], xs[2]))
                sev = grade(s, lim)
                if sev:
                    at = next((pitems[int(j)][1] for j in ptree.query(g) if pitems[int(j)][1]), {})
                    small.append((sev, s, g, at))
        grp = collections.OrderedDict()
        for sev, s, g, at in sorted(small, key=lambda t: t[1]): grp.setdefault((label(at), sev), []).append((s, g))
        for (who, sev), lst in list(grp.items())[:a.max]:
            rep.add("paste", sev, "%d paste opening(s) down to %.3f mm across (%s)" % (len(lst), lst[0][0], who or "?"), lst[0][1].centroid.coords[0], "%s paste" % side)
        hole_tree = STRtree([h[4] for h in holes]) if holes else None
        for g, at, kind, o in lay[(side, "copper")][0]:
            if kind != "Flash" or aperfunc(o) != "SMDPad": continue
            area = g.area; pa = g.intersection(pshape).area; frac = pa / area if area else 0
            vias = 0 if hole_tree is None else sum(1 for j in hole_tree.query(g) if g.contains(Point(holes[int(j)][0], holes[int(j)][1])))
            if frac < 1e-3:
                rep.add("paste", "warn", "SMD pad with no paste (%s, %.2f mm2): check it is a test pad or meant to be bare" % (label(at), area), g.centroid.coords[0], "%s paste" % side)
            if area >= L["large_pad_mm2"]:
                cover.append((label(at), area, frac, vias))
                ep = L["ep_paste_coverage"]
                if vias and frac > ep["high"]:
                    fix = "windowpane the paste between the vias" if vias >= 4 else "move the via(s) off the pad, or order filled and capped vias"
                    rep.add("paste", "warn", "%s: %.0f %% paste over a %.1f mm2 pad with %d open via(s), solder wicks down them: %s" % (label(at), 100 * frac, area, vias, fix), g.centroid.coords[0], "%s paste" % side)
                if vias and frac < ep["low"]:
                    rep.add("paste", "warn", "%s: only %.0f %% paste on a %.1f mm2 pad with vias: the part may float" % (label(at), 100 * frac, area), g.centroid.coords[0], "%s paste" % side)
    # --- silk
    rep.touch("silk")
    for side in ("top", "bottom"):
        if (side, "silk") not in lay: continue
        sitems, sshape = lay[(side, "silk")]
        thin = [o for g, at, kind, o in sitems if kind in ("Line", "Arc") and hasattr(o.aperture, "diameter") and grade(o.aperture.diameter, L["silk_line_width"])]
        if thin:
            w = min(o.aperture.diameter for o in thin)
            rep.add("silk", grade(w, L["silk_line_width"]), "%d %s silk strokes thinner than %.3f mm (thinnest %.3f mm)" % (len(thin), side, L["silk_line_width"]["warn"], w), None, "%s silk" % side)
        if (side, "mask") in lay:
            mshape = lay[(side, "mask")][1]
            over = sshape.intersection(mshape)
            if over.area > 1e-3:
                n = sum(1 for g, *_ in sitems if g.intersection(mshape).area > 1e-4)
                rep.add("silk", L["silk_on_pads"], "%d %s silk strokes run onto mask openings (%.2f mm2 in all); JLC clips silk off pads, so check refs and polarity marks are still readable" % (n, side, over.area), over.centroid.coords[0], "%s silk" % side)
    summary = {"board_mm": [round(bx[2] - bx[0], 2), round(bx[3] - bx[1], 2)], "copper_layers": ncu, "holes": len(holes),
               "min_drill": round(min((h[2] for h in holes), default=0), 3), "large_pads": [
                   {"pad": c[0], "mm2": round(c[1], 2), "paste": round(c[2], 2), "vias": c[3]} for c in cover]}
    return finish(a, rep, st, summary)

def finish(a, rep, st, summary):
    status = json.load(open(a.rules))["stackups"][st].get("_status")
    ok = not any(x["severity"] == "fail" for x in rep.f)
    out = {"result": "pass" if ok else "FAIL", "stackup": st, "checks": {c: rep.status(c) for c in rep.seen}, "summary": summary, "findings": rep.f}
    lines = ["## Gerber DFM gate (offline, on the uploaded zip): %s" % out["result"], "",
             "Rules: `tools/fab/jlc_rules.json` stack-up `%s`. Positions are KiCad board coordinates in mm. This is not JLC's own DFM check; their upload page stays the final word." % st, ""] + ([status + ".", ""] if status else []) + [
             "| Check | Result |", "|---|---|"] + ["| %s | %s |" % (c, s) for c, s in out["checks"].items()] + [""]
    if summary:
        lines += ["Board %.2f x %.2f mm, %d copper layers, %d holes, smallest drill %.2f mm." % (summary["board_mm"][0], summary["board_mm"][1], summary["copper_layers"], summary["holes"], summary["min_drill"])]
        if summary["large_pads"]:
            lines += ["Large pads, paste cover: " + "; ".join("%s %.1f mm2 %d %%%s" % (p["pad"] or "?", p["mm2"], round(100 * p["paste"]), (", %d via(s)" % p["vias"]) if p["vias"] else "") for p in summary["large_pads"]) + "."]
        lines += [""]
    for x in rep.f:
        if x["severity"] in ("fail", "warn"):
            lines.append("- %s %s%s: %s%s" % ("**FAIL**" if x["severity"] == "fail" else "warn", x["check"], (" (" + x["layer"] + ")") if x["layer"] else "", x["what"],
                                             (" at (%.2f, %.2f)" % tuple(x["at"])) if x["at"] else ""))
    md = "\n".join(lines) + "\n"
    if a.json: json.dump(out, open(a.json, "w"), indent=1)
    if a.md: open(a.md, "w").write(md)
    print(md)
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())

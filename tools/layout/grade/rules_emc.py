"""rules_emc.py: EMC rule kinds for rules_check.py (tools/layout/docs/budgets.md, sections return_path to antenna).

  return_path  named nets (or constraints net kinds): plane copper under every track of the net on its reference
               layer (plane_gap_mm_max), and at every via where the net changes layer and so changes reference
               plane, a return via (or a stitching capacitor) within via_return_mm_max
  plane_cut    report of every cut in the plane layers (tracks of other nets, slots, voids, other-net islands):
               length, width, place; fails when a named net runs over one on the layer next to it
  esd_path     along the routed tracks from the connector pin: the TVS pad is the first pad met, before any branch
               and before the protected pin; the stub to the TVS pad; the TVS ground pad's vias and path to the
               plane; an inductance estimate and the overshoot it gives at 37.5 A/ns
  crystal      a recipe: near (crystal to the IC pins, load caps to the crystal), len of the crystal nets, no_cross
               over the hull of crystal and caps on its own layer, unbroken ground pour under the hull on the next
               layer, no aggressor copper within aggressor_mm_min
  antenna      keep-out from the module footprint's own rule area (or poly_mm, or a board rule area by name), all
               layers, copper and parts; distance to the board edge and to metal listed in mech.json
  keepout      as in rules_check.py, and also "poly_mm": [[x, y], ...] in place of box_mm

rules_check.py imports this module and calls bind() with itself: the kinds use its Board, route graph, plane_check,
zone union and chk(), and raise its RuleError. Nothing here runs on its own.

Constraints (net kinds, for `kinds` and the crystal's default aggressors) are read from --constraints on the
command line of rules_check.py or $BOARD_CONSTRAINTS, the same file the grade passes."""
import math, os, sys, json, re
from shapely.geometry import Point, Polygon, LineString, box, MultiPolygon
from shapely.ops import unary_union, polygonize
try: from shapely.validation import make_valid
except ImportError: make_valid = lambda g: g.buffer(0)

RC = None                     # the rules_check module (bind)

VIA_RETURN_MM = 1.5           # return_path: a return via this close to the signal via (centre to centre)
CUT_MM_MIN = 3.0              # plane_cut: a void shorter than this (its long side) is an antipad, not a cut
EDGE_MM = 1.0                 # plane_cut: the plane may stop this far inside the board edge (pour edge clearance)
DIDT_A_NS = 37.5              # esd_path: IEC 61000-4-2 8 kV contact, about 30 A first peak in 0.8 ns
GND_NEAR_MM = 2.0             # esd_path: a ground via this far (path) from the TVS ground pad counts, without gnd_path_mm_max
HOLE_METAL_MM = 2.5           # antenna: radius of the metal round a mounting hole (screw head, standoff)
GROUND_RE = re.compile(r"(^|/)(P|A|D|S|CHASSIS_|EARTH_)?(GND|VSS|AGND|DGND|PGND|SGND|GROUND)[A-Z0-9_]*$", re.I)

KEYS = {
    "return_path": {"nets", "kinds", "plane_gap_mm_max", "plane_end_mm", "via_return_mm_max", "allow_cap_return", "layers", "check"},
    "plane_cut": {"layers", "nets", "kinds", "cut_mm_min", "edge_mm", "plane_end_mm"},
    "esd_path": {"connector", "connector_pins", "tvs", "protected", "allow_before", "gnd_net", "stub_mm_max", "gnd_vias_min", "gnd_path_mm_max", "overshoot_v_max", "di_dt_a_per_ns"},
    "crystal": {"crystal", "pins", "caps", "mm_max", "cap_mm_max", "len_mm_max", "aggressors", "aggressor_mm_min", "gnd_net", "gnd_layer", "cross_layers"},
    "antenna": {"part", "poly_mm", "rule_area", "layers", "what", "allow_nets", "allow_parts", "edge_mm_max", "metal_mm_min", "mech", "hole_metal_mm"},
}
NEED = {"return_path": (), "plane_cut": (), "esd_path": ("tvs",), "crystal": ("crystal", "pins"), "antenna": ()}
PLACED_OK = ("crystal", "antenna")      # crystal: only its near checks on a placed board


def bind(mod):
    """called by rules_check.py: -> (KINDS, KEYS, NEED, PLACED_OK) to merge into its tables. Also wraps keepout
    (poly_mm) and rule_id (ids of these kinds)."""
    global RC, _keepout_box
    RC = mod
    _keepout_box = mod.KINDS["keepout"]
    keys = dict(KEYS); keys["keepout"] = set(mod.KEYS["keepout"]) | {"poly_mm"}
    need = dict(NEED); need["keepout"] = ()
    kinds = dict(return_path=k_return_path, plane_cut=k_plane_cut, esd_path=k_esd_path, crystal=k_crystal, antenna=k_antenna, keepout=k_keepout)
    old_id = mod.rule_id
    mod.rule_id = lambda r, i: rule_id(r, i) or old_id(r, i)
    return kinds, keys, need, PLACED_OK


def E(msg): return RC.RuleError(msg)


def rule_id(r, i):
    k = r.get("kind"); j = lambda v: "/".join(v) if isinstance(v, list) else str(v)
    if r.get("id"): return None
    if k == "return_path": return "return_path:" + (j(r["nets"]) if "nets" in r else "kinds=" + j(r.get("kinds", "?")))
    if k == "plane_cut": return "plane_cut:" + (j(r["layers"]) if "layers" in r else "planes") + (">" + j(r["nets"]) if "nets" in r else "")
    if k == "esd_path": return "esd_path:%s>%s" % (r.get("connector") or j(r.get("connector_pins", "?")), j(r.get("tvs", "?")))
    if k == "crystal": return "crystal:%s" % r.get("crystal")
    if k == "antenna": return "antenna:%s" % (r.get("part") or r.get("rule_area") or "poly")
    if k == "keepout" and "poly_mm" in r and "box_mm" not in r:
        p = r["poly_mm"]; return "keepout:poly@%g,%g" % (p[0][0], p[0][1]) if p and isinstance(p[0], list) else "keepout:poly"
    return None


# ------------------------------------------------------------------ inputs beside the board
def constraints(ctx):
    """the constraints json: --constraints of the command line, else $BOARD_CONSTRAINTS; {} without one"""
    if "_emc_constraints" in ctx: return ctx["_emc_constraints"]
    path = None; a = sys.argv
    for i, x in enumerate(a):
        if x == "--constraints" and i + 1 < len(a): path = a[i + 1]
        elif x.startswith("--constraints="): path = x.split("=", 1)[1]
    path = path or os.environ.get("BOARD_CONSTRAINTS")
    c = {}
    if path and os.path.isfile(path):
        try: c = json.load(open(path))
        except ValueError: c = {}
    ctx["_emc_constraints"] = c; ctx["_emc_constraints_path"] = path if c else None
    return c


def kind_nets(B, ctx, kinds):
    """board nets whose constraints kind is one of kinds (names not on the board are left out)"""
    kinds = [kinds] if isinstance(kinds, str) else list(kinds)
    cn = constraints(ctx).get("nets", {})
    if not cn: raise E("kinds %s: no constraints file with nets (pass --constraints or set BOARD_CONSTRAINTS)" % ",".join(kinds))
    out = []
    for name, v in sorted(cn.items()):
        if isinstance(v, dict) and v.get("kind") in kinds:
            try: out.append((name, B.net(name)))
            except RC.RuleError: pass
    return out


def select_nets(B, r, ctx, need=True):
    """[(name, board net)] from `nets` and `kinds`"""
    out = []
    if "nets" in r:
        ns = r["nets"] if isinstance(r["nets"], list) else [r["nets"]]
        out += [(n, B.net(n)) for n in ns]
    if "kinds" in r: out += kind_nets(B, ctx, r["kinds"])
    if need and not out: raise E("no nets: give nets, or kinds that match nets of the constraints")
    seen = set(); res = []
    for n, b in out:
        if b not in seen: seen.add(b); res.append((n, b))
    return res


def is_ground(name): return bool(name) and bool(GROUND_RE.search(name))


def extra(B):
    """what Board does not read: board outline (Edge.Cuts), rule areas (board and footprint keep-out zones),
    unplated holes, via drills, the stack heights"""
    if getattr(B, "_emc", None) is not None: return B._emc
    txt = open(B.path, encoding="utf-8").read(); t = RC.parse(txt); find, get, f = RC.find, RC.get, float
    lines = []
    for g in find(t, "gr_line") + find(t, "gr_rect") + find(t, "gr_arc") + find(t, "gr_circle") + find(t, "gr_poly"):
        ly = get(g, "layer")
        if not ly or ly[1] != "Edge.Cuts": continue
        if g[0] == "gr_poly":
            q = [(f(k[1]), f(k[2])) for k in get(g, "pts")[1:] if k[0] == "xy"]
            if len(q) > 2: lines.append(LineString(q + [q[0]]))
        elif g[0] == "gr_circle":
            c, e = get(g, "center"), get(g, "end"); rr = math.hypot(f(e[1]) - f(c[1]), f(e[2]) - f(c[2]))
            lines.append(Point(f(c[1]), f(c[2])).buffer(rr, 32).exterior)
        elif g[0] == "gr_rect":
            s, e = get(g, "start"), get(g, "end"); lines.append(box(min(f(s[1]), f(e[1])), min(f(s[2]), f(e[2])), max(f(s[1]), f(e[1])), max(f(s[2]), f(e[2]))).exterior)
        elif g[0] == "gr_arc":
            s, m, e = get(g, "start"), get(g, "mid"), get(g, "end")
            if s and m and e: lines.append(LineString([(f(s[1]), f(s[2])), (f(m[1]), f(m[2])), (f(e[1]), f(e[2]))]))
        else:
            s, e = get(g, "start"), get(g, "end"); lines.append(LineString([(f(s[1]), f(s[2])), (f(e[1]), f(e[2]))]))
    outline = None
    if lines:
        polys = sorted(polygonize(unary_union(lines)), key=lambda p: -p.area)
        if polys:
            outline = polys[0]
            for p in polys[1:]:
                if outline.contains(p.representative_point()) and p.area < polys[0].area: outline = outline.difference(p)
    areas = []; holes = []

    def rule_areas(node, ref):
        for z in find(node, "zone"):
            ko = get(z, "keepout")
            if not ko: continue
            ls = get(z, "layers") or get(z, "layer"); ls = list(ls[1:]) if ls else []
            if any(x in ("*.Cu", "F&B.Cu") for x in ls) or not ls: ls = list(B.layers) if ("*.Cu" in ls or not ls) else ["F.Cu", "B.Cu"]
            nm = get(z, "name"); pol = get(z, "polygon")
            if not pol: continue
            q = [(f(k[1]), f(k[2])) for k in get(pol, "pts")[1:] if k[0] == "xy"]
            if len(q) < 3: continue
            g = Polygon(q); g = g if g.is_valid else make_valid(g)
            rules = {k[0]: k[1] for k in ko[1:] if isinstance(k, list) and len(k) > 1}
            areas.append(dict(ref=ref, name=nm[1] if nm and len(nm) > 1 else "", layers=[l for l in ls if l in B.layers], poly=g, rules=rules))
    rule_areas(t, None)
    for fp in find(t, "footprint"):
        props = {p[1]: p[2] for p in find(fp, "property") if len(p) > 2}; ref = props.get("Reference") or ""
        rule_areas(fp, ref)
        at = get(fp, "at"); x, y = f(at[1]), f(at[2]); ang = f(at[3]) if len(at) > 3 else 0.0
        a = math.radians(-ang); c, s = math.cos(a), math.sin(a)
        for p in find(fp, "pad"):
            dr = get(p, "drill")
            if not dr or len(dr) < 2: continue
            try: d = f(dr[1]) if dr[1] != "oval" else f(dr[2])
            except (ValueError, IndexError): continue
            pat = get(p, "at"); px, py = f(pat[1]), f(pat[2])
            holes.append(dict(ref=ref, num=p[1], x=x + px * c - py * s, y=y + px * s + py * c, d=d, plated=p[2] != "np_thru_hole"))
    drills = {}
    for v in find(t, "via"):
        at = get(v, "at"); dr = get(v, "drill")
        if dr: drills[(round(f(at[1]), 3), round(f(at[2]), 3))] = f(dr[1])
    st = RC._stack.stackup(txt)
    B._emc = dict(outline=outline, areas=areas, holes=holes, drills=drills, stack=st)
    return B._emc


def z_of(B, layer):
    st = extra(B)["stack"]
    return st[layer]["z"] if layer in st else None


# ------------------------------------------------------------------ inductance (estimates, stated in budgets.md)
def l_strip_nH(l, w, t=0.035):
    """partial self-inductance of a straight flat strip, nH (l, w, t in mm): 0.2 l (ln(2l/(w+t)) + 0.5 + 0.2235 (w+t)/l),
    the usual thin-bar approximation (Grover; Ruehli). Not below 0."""
    if l <= 0: return 0.0
    u = w + t
    return max(0.0, 0.2 * l * (math.log(2 * l / u) + 0.5 + 0.2235 * u / l))


def l_via_nH(h, d):
    """via barrel, nH (h barrel length, d drill, mm): 0.2 h (ln(4h/d) + 1) (Johnson and Graham's formula in mm)"""
    if h <= 0 or d <= 0: return 0.0
    return 0.2 * h * (math.log(4 * h / d) + 1)


def via_drill(B, v):
    return extra(B)["drills"].get((round(v["x"], 3), round(v["y"], 3)), 0.6 * v["size"])


# ------------------------------------------------------------------ return_path
def plane_net_at(B, layer, x, y, r):
    """the net of the zone copper on `layer` nearest (x, y), when within r; else None"""
    best = None
    for n, g in B.zone_union(layer).items():
        d = g.distance(Point(x, y))
        if d <= r and (best is None or d < best[0]): best = (d, n)
    return best[1] if best else None


def via_layers_used(B, v, net):
    """copper layers where the net's own tracks or pads meet this via"""
    used = set(); P = Point(v["x"], v["y"])
    for s in B.segs:
        if s["net"] != net or s["layer"] not in v["layers"]: continue
        line = LineString([s["a"], s["b"]]) if s["a"] != s["b"] else Point(s["a"])
        if line.distance(P) <= v["size"] / 2 + 1e-6: used.add(s["layer"])
    for p in B.pads:
        if p["net"] == net and p["poly"].distance(P) <= 1e-6: used.update(l for l in p["layers"] if l in v["layers"])
    return sorted(used, key=B.layers.index)


def k_return_path(B, r, ctx):
    nets = select_nets(B, r, ctx)
    check = r.get("check", ["plane", "vias"]); check = [check] if isinstance(check, str) else check
    for c in check:
        if c not in ("plane", "vias"): raise E("check: %s is not 'plane' or 'vias'" % c)
    glim = float(r.get("plane_gap_mm_max", 0.0)); vlim = float(r.get("via_return_mm_max", VIA_RETURN_MM))
    end = float(r.get("plane_end_mm", RC.PLANE_END_MM)); cap_ok = bool(r.get("allow_cap_return", False))
    LS = set(B.layer_list(r["layers"])) if "layers" in r else None
    if not B.planes and not any(B.zones): raise E("no plane layer and no zone copper on this board: nothing to return on")
    cs = []; notes = []; routed = []
    for name, n in nets:
        segs = [s for s in B.segs if s["net"] == n and s["a"] != s["b"] and (LS is None or s["layer"] in LS)]
        if segs: routed.append((name, n, segs))
        else: notes.append("%s: no track" % name)
    if not routed:
        if "nets" in r: raise E("no track of %s on the layers checked" % ", ".join(x[0] for x in nets))
        return [chk("plane", None, glim, None, text="no routed net among %s" % ", ".join(x[0] for x in nets))]
    if "plane" in check:
        worst = None; per = []; ref_notes = []
        for name, n, segs in routed:
            edges = [dict(layer=s["layer"], a=s["a"], b=s["b"], w=s["w"]) for s in segs]
            mm, wh, tx = RC.plane_check(B, edges, end, (n,))
            if tx: ref_notes.append(tx)
            if mm is None: continue
            per.append((mm, name))
            if worst is None or mm > worst[0]: worst = (mm, wh, name)
        if worst is None: cs.append(chk("plane", None, glim, None, text="not checked: " + "; ".join(dict.fromkeys(ref_notes))))
        else:
            bad = [nm for mm, nm in per if mm > glim + 0.05]
            cs.append(chk("plane", worst[0], glim, not bad, unit="mm of track over no plane copper", where=worst[1],
                          show=("unbroken under %d nets" % len(per)) if not bad else "%.2f mm over no plane copper (%s; max %g)" % (worst[0], worst[2], glim),
                          text=("nets with a gap: " + ", ".join(bad[:8]) + "; " if bad else "") + "; ".join(list(dict.fromkeys(ref_notes))[:3])))
    if "vias" in check:
        trans = []; skipped = 0
        for name, n, segs in routed:
            for v in B.vias:
                if v["net"] != n: continue
                used = via_layers_used(B, v, n)
                if len(used) < 2: skipped += 1; continue
                refs = []
                for L in used:
                    rl, how = RC.ref_layer(B, L)
                    if rl is None: continue
                    refs.append((rl, plane_net_at(B, rl, v["x"], v["y"], v["size"] / 2 + end)))
                rls = list(dict.fromkeys(x[0] for x in refs))
                if len(rls) < 2:
                    trans.append(dict(net=name, v=v, need=False, d=0.0, what="one reference layer (%s): no return via needed" % (rls[0] if rls else "none")))
                    continue
                if any(x[1] is None for x in refs):
                    miss = [x[0] for x in refs if x[1] is None]
                    trans.append(dict(net=name, v=v, need=True, d=None, what="no plane copper at the via on %s" % ", ".join(dict.fromkeys(miss)))); continue
                rnets = list(dict.fromkeys(x[1] for x in refs)); best = None
                for u in B.vias:
                    if u is v or u["net"] not in rnets: continue
                    if len(rnets) == 1 and not set(rls) <= set(u["layers"]): continue      # same net: the via must join both reference layers
                    if len(rnets) > 1 and not any(rl in u["layers"] for rl, rn in refs if rn == u["net"]): continue
                    d = math.hypot(u["x"] - v["x"], u["y"] - v["y"])
                    if best is None or d < best[0]: best = (d, "%s via at (%.2f, %.2f)" % (u["net"], u["x"], u["y"]))
                for p in B.pads:
                    if p["thru"] and p["net"] in rnets:
                        d = math.hypot(p["x"] - v["x"], p["y"] - v["y"])
                        if best is None or d < best[0]: best = (d, "%s plated pad %s.%s" % (p["net"], p["ref"], p["num"]))
                if cap_ok and len(rnets) > 1:
                    for ref, part in B.parts.items():
                        pn = {q["net"] for q in part["pads"]}
                        if not set(rnets[:2]) <= pn: continue
                        d = min(q["poly"].distance(Point(v["x"], v["y"])) for q in part["pads"] if q["net"] in rnets)
                        if best is None or d < best[0]: best = (d, "capacitor %s (%s)" % (ref, "/".join(rnets[:2])))
                how = "%s -> %s, %s" % ("+".join(used), " / ".join("%s %s" % x for x in refs), "same net: a via joining both" if len(rnets) == 1 else "different nets: a via of either" + (" or a capacitor between them" if cap_ok else ""))
                trans.append(dict(net=name, v=v, need=True, d=None if best is None else best[0], what=how + ("; nearest " + best[1] if best else "; no return via found")))
        need = [x for x in trans if x["need"]]
        bad = [x for x in need if x["d"] is None or x["d"] > vlim + 1e-9]
        if not need:
            cs.append(chk("vias", 0 if trans else None, vlim, True if trans else None, unit="mm", show="%d layer changes, none changes reference plane" % len(trans) if trans else "no via changes layer",
                          text=trans[0]["what"] if trans else None))
        else:
            w = max(need, key=lambda x: 1e9 if x["d"] is None else x["d"])
            cs.append(chk("vias", w["d"], vlim, not bad, unit="mm", where=RC.W(w["v"]["x"], w["v"]["y"]),
                          show="%d of %d reference changes with a return within %g mm" % (len(need) - len(bad), len(need), vlim) + ("" if not bad else "; worst %s" % ("none" if w["d"] is None else "%.2f mm" % w["d"])),
                          text="%s at (%.2f, %.2f): %s" % (w["net"], w["v"]["x"], w["v"]["y"], w["what"])))
            cs[-1]["vias"] = [dict(net=x["net"], x=round(x["v"]["x"], 2), y=round(x["v"]["y"], 2), mm=None if x["d"] is None else round(x["d"], 3), what=x["what"]) for x in need]
    if notes: cs[-1]["text"] = (cs[-1].get("text") or "") + " (" + "; ".join(notes[:4]) + ")"
    return cs


def chk(*a, **k): return RC.chk(*a, **k)


# ------------------------------------------------------------------ plane_cut
def plane_cuts(B, L, cut_min, edge, holes):
    """[dict(layer, length, width, area, x, y, poly, what)] for the plane layer L"""
    zu = B.zone_union(L)
    others = [s for s in B.segs if s["layer"] == L]
    if not zu: return None, "no zone fill on %s" % L
    pnet = max(zu, key=lambda n: zu[n].area); plane = zu[pnet]
    ol = extra(B)["outline"]
    region = (ol if ol is not None else unary_union(list(zu.values())).convex_hull).buffer(-edge)
    voids = region.difference(plane)
    trk = [LineString([s["a"], s["b"]]).buffer(s["w"] / 2) for s in others if s["net"] != pnet and s["a"] != s["b"]]
    if trk: voids = unary_union([voids] + [g.intersection(region) for g in trk])
    out = []
    for g in getattr(voids, "geoms", [voids]):
        if g.is_empty or g.area < 1e-4 or g.geom_type not in ("Polygon", "MultiPolygon"): continue
        mrr = g.minimum_rotated_rectangle
        xs = list(mrr.exterior.coords) if hasattr(mrr, "exterior") else []
        if len(xs) >= 4:
            s1 = math.hypot(xs[1][0] - xs[0][0], xs[1][1] - xs[0][1]); s2 = math.hypot(xs[2][0] - xs[1][0], xs[2][1] - xs[1][1])
            ln, wd = max(s1, s2), min(s1, s2)
        else: ln, wd = 0.0, 0.0
        if ln < cut_min: continue
        what = []
        tn = sorted({s["net"] or "no-net" for s in others if s["net"] != pnet and s["a"] != s["b"] and LineString([s["a"], s["b"]]).intersects(g)})
        if tn: what.append("track of " + ", ".join(tn[:4]))
        zn = sorted(n or "no-net" for n, zg in zu.items() if n != pnet and zg.intersection(g).area > 0.05)
        if zn: what.append("island of " + ", ".join(zn[:3]))
        nh = sum(1 for h in holes if g.distance(Point(h["x"], h["y"])) < h["d"] / 2)
        if nh: what.append("%d holes" % nh)
        nv = sum(1 for v in B.vias if L in v["layers"] and g.distance(Point(v["x"], v["y"])) < v["size"] / 2)
        if nv: what.append("%d via antipads" % nv)
        if not tn and not zn and wd > 0.5 * ln: continue      # a round void (a hole's clearance, an antipad cluster) does not cut the plane in two
        if ol is not None and g.distance(ol.exterior) < edge + 0.05: what.append("open to the board edge")
        c = g.representative_point()
        out.append(dict(layer=L, plane=pnet, length=ln, width=wd, area=g.area, x=c.x, y=c.y, poly=g, what="; ".join(what) or "void"))
    return out, "%s %s" % (L, pnet or "no-net")


def k_plane_cut(B, r, ctx):
    LS = B.layer_list(r["layers"]) if "layers" in r else list(B.planes)
    if not LS: raise E("no plane layer on this board (inner layers typed power, PLANE_LAYERS, or give layers)")
    named = select_nets(B, r, ctx, need=False)
    cut_min = float(r.get("cut_mm_min", CUT_MM_MIN)); edge = float(r.get("edge_mm", EDGE_MM)); end = float(r.get("plane_end_mm", RC.PLANE_END_MM))
    holes = extra(B)["holes"]; cuts = []; notes = []
    for L in LS:
        c, note = plane_cuts(B, L, cut_min, edge, holes); notes.append(note)
        if c: cuts += c
    over = []
    nset = {n for _, n in named}
    near = {n: unary_union([p["poly"].buffer(end) for p in B.pads if p["net"] == n] + [Point(v["x"], v["y"]).buffer(v["size"] / 2 + end) for v in B.vias if v["net"] == n]) for n in nset}
    for c in cuts:
        c["over"] = {}
        for s in B.segs:
            if s["net"] not in nset or s["a"] == s["b"] or s["layer"] == c["layer"]: continue
            if RC.ref_layer(B, s["layer"])[0] != c["layer"]: continue
            line = LineString([s["a"], s["b"]])
            if not line.intersects(c["poly"]): continue
            piece = line.intersection(c["poly"])
            if not near[s["net"]].is_empty: piece = piece.difference(near[s["net"]])
            if piece.length > 0.02:
                nm = next(a for a, b in named if b == s["net"]); c["over"][nm] = c["over"].get(nm, 0.0) + piece.length
                if "at" not in c:
                    q = piece.interpolate(0.5, normalized=True); c["at"] = (q.x, q.y, s["layer"])
        if c["over"]: over.append(c)
    cuts.sort(key=lambda c: -c["length"])
    def one(c): return "%s %.1f x %.1f mm at (%.1f, %.1f) [%s]%s" % (c["layer"], c["length"], c["width"], c["x"], c["y"], c["what"],
                                                                 (" under " + ", ".join("%s %.1f mm" % kv for kv in c["over"].items())) if c.get("over") else "")
    rep = chk("cuts", len(cuts), None, None, unit="cuts", where=RC.W(cuts[0]["x"], cuts[0]["y"], cuts[0]["layer"]) if cuts else None,
              show="%d cuts of %g mm or longer in %s" % (len(cuts), cut_min, "+".join(LS)),
              text=("; ".join(one(c) for c in cuts[:5]) + (" ..." if len(cuts) > 5 else "")) if cuts else "; ".join(notes))
    rep["cuts"] = [dict(layer=c["layer"], plane=c["plane"], length=round(c["length"], 2), width=round(c["width"], 2), area=round(c["area"], 2), x=round(c["x"], 2), y=round(c["y"], 2),
                        what=c["what"], over={k: round(v, 2) for k, v in c["over"].items()}) for c in cuts]
    cs = [rep]
    if named:
        mm = sum(sum(c["over"].values()) for c in over)
        w = over[0] if over else None
        cs.append(chk("under_nets", round(mm, 3), 0, mm <= 0.05, unit="mm of named nets over plane cuts", where=RC.W(*w["at"]) if w else None,
                      show="%.2f mm of %d named nets over %d cuts (max 0)" % (mm, len(named), len(over)),
                      text="; ".join(one(c) for c in over[:4]) if over else None))
    return cs


# ------------------------------------------------------------------ esd_path
def tree_path(prev, node):
    """nodes from the source to node, and the edges, through the Dijkstra tree"""
    nodes = [node]; edges = []
    while node in prev:
        u, e = prev[node]; nodes.append(u); edges.append(e); node = u
    nodes.reverse(); edges.reverse()
    return nodes, edges


POUR_W = 2.0                  # esd_path: width taken for a stretch through a pour in the inductance estimate, mm


def graph_plus(B, net):
    """Board.graph, plus two joins it does not make: a track that runs straight through a pad without a vertex
    inside it (a flow-through TVS footprint) is cut at the point nearest the pad centre and joined to the pad; and
    everything on one filled zone piece of the net (track nodes, via nodes, pads) is joined pairwise in a straight
    line through the pour (each node to its 8 nearest when a piece holds more than 60)."""
    G, pads, nv = B.graph(net)
    K = lambda x, y, L: (RC.r3(x), RC.r3(y), L)
    pk = lambda p: ("pad", p["ref"], p["num"])
    E = []; seen = set()
    for u, adj in G.items():
        for v, w, e in adj:
            key = (min(repr(u), repr(v)), max(repr(u), repr(v)), id(e) if e is not None else 0)
            if key in seen: continue
            seen.add(key); E.append([u, v, w, e])
    linked = {k for k in G if k[0] == "pad" and G[k]}
    for p in pads:
        if pk(p) in linked: continue
        for i, (u, v, w, e) in enumerate(list(E)):
            if e is None or "via" in e or e.get("inpad") or e.get("pour") or e["layer"] not in p["layers"]: continue
            line = LineString([e["a"], e["b"]])
            if line.length == 0 or not line.intersects(p["poly"]): continue
            m = line.interpolate(line.project(Point(p["x"], p["y"])))
            nm = K(m.x, m.y, e["layer"])
            if nm in (u, v): E.append([pk(p), nm, math.hypot(m.x - p["x"], m.y - p["y"]), None]); break
            ua = (u[0], u[1]) if u[0] != "pad" else None
            # keep the edge's walking geometry: a stays at the end nearer u
            a_, b_ = (e["a"], e["b"]) if ua is None or math.hypot(e["a"][0] - ua[0], e["a"][1] - ua[1]) <= math.hypot(e["b"][0] - ua[0], e["b"][1] - ua[1]) else (e["b"], e["a"])
            E[i] = None
            E.append([u, nm, math.hypot(a_[0] - m.x, a_[1] - m.y), dict(e, a=a_, b=(m.x, m.y))])
            E.append([nm, v, math.hypot(b_[0] - m.x, b_[1] - m.y), dict(e, a=(m.x, m.y), b=b_)])
            E.append([pk(p), nm, math.hypot(m.x - p["x"], m.y - p["y"]), None])
            E = [x for x in E if x is not None]
            break
    nodes = {x for ed in E for x in ed[:2]}
    for z in B.zones:
        if z["net"] != net: continue
        L = z["layer"]
        for piece in getattr(z["poly"], "geoms", [z["poly"]]):
            on = [(k, k[0], k[1]) for k in nodes if k[0] != "pad" and len(k) == 3 and k[2] == L and piece.covers(Point(k[0], k[1]))]
            on += [(pk(p), p["x"], p["y"]) for p in pads if L in p["layers"] and p["poly"].intersects(piece) and p["poly"].intersection(piece).area > 0.01]
            if len(on) < 2: continue
            for i, (ka, xa, ya) in enumerate(on):
                cand = sorted(((math.hypot(xa - xb, ya - yb), kb, xb, yb) for kb, xb, yb in on if kb != ka), key=lambda q: q[0])
                for d, kb, xb, yb in (cand if len(on) <= 60 else cand[:8]):
                    if repr(ka) < repr(kb) or len(on) > 60: E.append([ka, kb, d, dict(layer=L, a=(xa, ya), b=(xb, yb), w=POUR_W, pour=True)])
    H = {}
    for u, v, w, e in E:
        H.setdefault(u, []).append((v, w, e)); H.setdefault(v, []).append((u, w, e))
    for p in pads: H.setdefault(pk(p), [])
    return H, pads, nv


def k_esd_path(B, r, ctx):
    pp = ctx["pin_pads"]
    specs = r["tvs"] if isinstance(r["tvs"], list) else [r["tvs"]]
    tvs = [p for s in specs for p in B.pins(s, pp)]
    tref = {p["ref"] for p in tvs}
    cn = constraints(ctx).get("nets", {})
    gnd = B.net(r["gnd_net"]) if "gnd_net" in r else None
    if gnd is None:
        cand = [p["net"] for ref in tref for p in B.part(ref)["pads"] if is_ground(p["net"])]
        gnd = cand[0] if cand else None
    if "connector_pins" in r:
        src = [p for s in (r["connector_pins"] if isinstance(r["connector_pins"], list) else [r["connector_pins"]]) for p in B.pins(s, pp)]
    elif "connector" in r:
        src = [p for p in B.part(r["connector"])["pads"] if p["net"] and p["net"] != gnd and not is_ground(p["net"])
               and (cn.get(p["net"].split("/")[-1], {}).get("kind") != "power" or any(q["net"] == p["net"] for q in tvs))]
    else: raise E("esd_path needs connector_pins or connector")
    if not src: raise E("no connector pad with a signal net")
    prot = None
    if "protected" in r:
        ps = r["protected"] if isinstance(r["protected"], list) else [r["protected"]]
        prot = [p for s in ps for p in B.pins(s, pp)]
    okb = set(r.get("allow_before", []))      # parts that may branch off before the TVS (a bypass capacitor at the connector)
    lines = {}
    for p in src: lines.setdefault(p["net"], []).append(p)
    didt = float(r.get("di_dt_a_per_ns", DIDT_A_NS))
    pk = lambda p: ("pad", p["ref"], p["num"])
    res = []
    for net, S in sorted(lines.items()):
        x = dict(net=net, src=" ".join("%s.%s" % (p["ref"], p["num"]) for p in S))
        res.append(x)
        T = [p for p in tvs if p["net"] == net]
        if not T: x.update(ok=False, why="no TVS pad on this net"); continue
        G, pads, _ = graph_plus(B, net); sref = {p["ref"] for p in S}
        G[("src",)] = [(pk(p), 0.0, None) for p in S]
        dist, prev = RC.Board.dijkstra(G, ("src",))
        Tr = [t for t in T if pk(t) in dist]
        if not Tr: x.update(ok=False, why="the TVS pad is not reached along tracks from the connector"); continue
        others = [p for p in pads if p["net"] == net and p["ref"] not in sref and p["ref"] not in tref and p["ref"] not in okb]
        Q = [p for p in prot if p["net"] == net] if prot is not None else others
        if prot is not None and not Q: x.update(ok=False, why="protected %s has no pad on this net" % ",".join(r["protected"] if isinstance(r["protected"], list) else [r["protected"]])); continue
        Qr = [q for q in Q if pk(q) in dist]
        if prot is not None and not Qr: x.update(ok=False, why="the protected pin is not reached along tracks from the connector"); continue
        # the trunk: connector to the protected pin (the nearest one); without one, to the farthest other pad
        q0 = (min if prot is not None else max)(Qr, key=lambda q: dist[pk(q)]) if Qr else None
        trunk, _ = tree_path(prev, pk(q0) if q0 else pk(min(Tr, key=lambda t: dist[pk(t)])))
        ton = set(trunk)

        def attach(p):
            nodes, edges = tree_path(prev, pk(p))
            for i in range(len(nodes) - 1, -1, -1):
                if nodes[i] in ton and nodes[i] != pk(p): return nodes[i], nodes[i:], edges[i:]
            return nodes[0], nodes, edges
        def pos(p):            # where along the line a pad joins it; a branch through a pour joins where the pad itself is
            a, nodes, edges = attach(p)
            return dist[pk(p)] if any(e is not None and e.get("pour") for e in edges) else dist[a]
        def first_in(p):       # where the trunk first enters the pad's copper
            for k in trunk:
                if k[0] != "pad" and k[0] != "src" and k[2] in p["layers"] and p["poly"].distance(Point(k[0], k[1])) < 0.005: return dist[k]
            return dist[pk(p)]
        best = None
        for t in Tr:
            a, nodes, edges = attach(t)
            if best is None or pos(t) < best[0]: best = (pos(t), t, a, edges, nodes)
        dt, t, a, sedges, snodes = best
        stub = 0.0; vseen = set(); sw = []; Lsv = 0.0
        for j, e in enumerate(sedges):
            if e is None: continue
            if "via" in e:
                vseen.add((round(e["via"][0], 3), round(e["via"][1], 3))); na, nb = snodes[j], snodes[j + 1]
                h = abs((z_of(B, na[2]) or 0) - (z_of(B, nb[2]) or 0)); Lsv += l_via_nH(h, extra(B)["drills"].get((round(e["via"][0], 3), round(e["via"][1], 3)), 0.3))
                continue
            if e.get("inpad") or e.get("pour"): continue      # a stretch through a pour is part of the line, not a stub
            seg = LineString([e["a"], e["b"]])
            ln = seg.difference(t["poly"]).length if seg.length > 0 else 0.0
            stub += ln; sw.append((ln, e["w"]))
        svias = len(vseen)
        x.update(tvs="%s.%s" % (t["ref"], t["num"]), to_tvs=dist[pk(t)], attach=dt, stub=stub, stub_vias=svias,
                 flow=stub <= 1e-6 and svias == 0, where=RC.W(a[0], a[1], a[2]) if a[0] not in ("pad", "src") else RC.W(t["x"], t["y"], t["layers"][0]))
        wavg = (sum(l * w for l, w in sw) / stub) if stub > 0 else 0.2
        x["L_stub"] = l_strip_nH(stub, wavg) + Lsv
        # order: the protected pin must not come first, and no other pad branches off before the TVS
        early = []
        if q0 is not None and prot is not None:
            dq = first_in(q0)
            if dt >= dq - 0.01: early.append("protected %s.%s at %.1f mm, TVS joins at %.1f mm" % (q0["ref"], q0["num"], dq, dt))
        for p in others:
            if pk(p) not in dist or (q0 is not None and p is q0): continue
            if prot is not None and p in Q: dp = first_in(p) if pk(p) in ton else pos(p)
            else: dp = pos(p)
            if dp < dt - 0.01: early.append("%s.%s branches off at %.1f mm, before the TVS (%.1f mm)" % (p["ref"], p["num"], dp, dt))
        x["order_ok"] = not early; x["early"] = early
    # ground side of each TVS part
    gres = []
    lim_path = r.get("gnd_path_mm_max"); near_mm = float(lim_path) if lim_path is not None else GND_NEAR_MM
    for ref in sorted(tref):
        gp = [p for p in B.part(ref)["pads"] if gnd and p["net"] == gnd]
        if not gp: gres.append(dict(ref=ref, ok=None, why="no pad on a ground net (give gnd_net)")); continue
        cand = {}
        for g in gp:
            if g["thru"]:
                pl = [L for L in B.layers if B.zone_union(L).get(gnd) is not None and B.zone_union(L)[gnd].distance(Point(g["x"], g["y"])) <= 1.0]
                if pl:
                    h = min(abs((z_of(B, L) or 0) - (z_of(B, B.layers[0]) or 0)) for L in pl if L != B.layers[0]) if [L for L in pl if L != B.layers[0]] else 0.0
                    dh = next((hh["d"] for hh in extra(B)["holes"] if hh["ref"] == ref and hh["num"] == g["num"]), 0.8)
                    cand[("hole", g["num"])] = (0.0, "plated pad %s.%s" % (ref, g["num"]), l_via_nH(h, dh))
                continue
            G, _, _ = B.graph(gnd); dist, prev = RC.Board.dijkstra(G, pk(g))
            zl = [(L, B.zone_union(L).get(gnd)) for L in g["layers"]]
            zl = [(L, z) for L, z in zl if z is not None and z.intersects(g["poly"]) and z.intersection(g["poly"].buffer(0.05)).area > 0.02]
            for v in B.vias:
                if v["net"] != gnd: continue
                pl = [L for L in v["layers"] if L != g["layers"][0] and (B.zone_union(L).get(gnd) is not None and B.zone_union(L)[gnd].distance(Point(v["x"], v["y"])) <= v["size"] / 2 + 0.6)]
                if not pl: continue
                Lp = min(pl, key=lambda L: abs(B.layers.index(L) - B.layers.index(g["layers"][0])))
                h = abs((z_of(B, Lp) or 0) - (z_of(B, g["layers"][0]) or 0))
                d = None; how = None
                for L in v["layers"]:
                    k = (RC.r3(v["x"]), RC.r3(v["y"]), L)
                    if k in dist and (d is None or dist[k] < d): d = dist[k]; how = "track"
                for L, z in zl:
                    if z.distance(Point(v["x"], v["y"])) <= 1e-6:
                        piece = next((q for q in getattr(z, "geoms", [z]) if q.intersects(g["poly"]) and q.distance(Point(v["x"], v["y"])) <= 1e-6), None)
                        if piece is not None:
                            dd = math.hypot(v["x"] - g["x"], v["y"] - g["y"])
                            if d is None or dd < d: d = dd; how = "pour"
                if d is None: continue
                w = 0.2 if how == "track" else min(g["poly"].bounds[2] - g["poly"].bounds[0], g["poly"].bounds[3] - g["poly"].bounds[1])
                if how == "track":
                    ws = [s["w"] for s in B.segs if s["net"] == gnd and s["layer"] == g["layers"][0] and g["poly"].distance(Point(s["a"])) < 0.01]
                    w = min(ws) if ws else 0.2
                Lh = l_strip_nH(d, w) + l_via_nH(h, via_drill(B, v))
                key = (RC.r3(v["x"]), RC.r3(v["y"]))
                if key not in cand or d < cand[key][0]: cand[key] = (d, "%s via at (%.2f, %.2f) to %s by %s" % (gnd, v["x"], v["y"], Lp, how), Lh)
        if not cand: gres.append(dict(ref=ref, ok=False, n=0, path=None, L=None, why="no via of %s from the ground pad to a plane" % gnd, where=RC.W(gp[0]["x"], gp[0]["y"], gp[0]["layers"][0]))); continue
        near = [c for c in cand.values() if c[0] <= near_mm + 1e-9]
        b = min(cand.values(), key=lambda c: c[0])
        use = near or [b]
        Lg = 1.0 / sum(1.0 / max(c[2], 1e-6) for c in use)
        gres.append(dict(ref=ref, n=len(near), path=b[0], L=Lg, why=b[1], where=RC.W(gp[0]["x"], gp[0]["y"], gp[0]["layers"][0])))
    gby = {g["ref"]: g for g in gres}
    cs = []
    bad = [x for x in res if x.get("ok") is False or not x.get("order_ok", False)]
    def ln(x):
        if "why" in x and "tvs" not in x: return "%s: %s" % (x["net"], x["why"])
        return "%s: %s from %s at %.1f mm%s" % (x["net"], x["tvs"], x["src"], x["to_tvs"], " (flow-through)" if x["flow"] else ", stub %.2f mm" % x["stub"]) + ("; " + "; ".join(x["early"]) if x["early"] else "")
    w0 = next((x.get("where") for x in bad if x.get("where")), None) or next((x.get("where") for x in res if x.get("where")), None)
    cs.append(chk("order", len(bad), 0, not bad, unit="lines where the TVS is not the first pad", where=w0,
                  show="TVS first on %d of %d lines" % (len(res) - len(bad), len(res)), text="; ".join(ln(x) for x in (bad or res)[:4])))
    cs[-1]["lines"] = [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in x.items() if k not in ("where",)} for x in res]
    good = [x for x in res if "stub" in x]
    if good:
        ws = max(good, key=lambda x: x["stub"]); lim = r.get("stub_mm_max")
        cs.append(chk("stub", ws["stub"], lim, None if lim is None else ws["stub"] <= lim + 1e-9, where=ws["where"], text="%s: %s" % (ws["net"], ws["tvs"]) + (", %d vias in the stub" % ws["stub_vias"] if ws["stub_vias"] else "")))
    gj = [g for g in gres if g.get("n") is not None]
    if "gnd_vias_min" in r:
        if gj:
            wg = min(gj, key=lambda g: g["n"])
            cs.append(chk("gnd_vias", wg["n"], r["gnd_vias_min"], wg["n"] >= r["gnd_vias_min"], unit="vias", lower=False, where=wg["where"],
                          show="%d ground vias within %g mm of %s (min %d)" % (wg["n"], near_mm, wg["ref"], r["gnd_vias_min"]), text=wg["why"]))
        else: cs.append(chk("gnd_vias", None, r["gnd_vias_min"], False if gres else None, unit="vias", text="; ".join("%s: %s" % (g["ref"], g["why"]) for g in gres)))
    gp_ = [g for g in gres if g.get("path") is not None]
    if gp_ or lim_path is not None:
        if gp_:
            wg = max(gp_, key=lambda g: g["path"])
            cs.append(chk("gnd_path", wg["path"], lim_path, None if lim_path is None else wg["path"] <= lim_path + 1e-9, where=wg["where"], text="%s: %s" % (wg["ref"], wg["why"])))
        else: cs.append(chk("gnd_path", None, lim_path, False, text="; ".join("%s: %s" % (g["ref"], g["why"]) for g in gres)))
    # overshoot: stub plus ground path of the TVS that line uses
    ov = []
    for x in good:
        g = gby.get(x["tvs"].split(".")[0])
        if g and g.get("L") is not None: ov.append((x["L_stub"] + g["L"], x, g))
    if ov:
        L, x, g = max(ov, key=lambda q: q[0]); V = L * didt; lim = r.get("overshoot_v_max")
        cs.append(chk("overshoot", V, lim, None if lim is None else V <= lim + 1e-9, unit="V", where=x["where"],
                      show="%.1f V (%.2f nH x %g A/ns)%s" % (V, L, didt, "" if lim is None else " (max %g)" % lim),
                      text="%s: stub %.2f nH + %s ground %.2f nH; estimate" % (x["net"], x["L_stub"], g["ref"], g["L"])))
    elif "overshoot_v_max" in r: cs.append(chk("overshoot", None, r["overshoot_v_max"], False, unit="V", text="no ground path to estimate"))
    return cs


# ------------------------------------------------------------------ crystal
def k_crystal(B, r, ctx):
    pp = ctx["pin_pads"]; X = B.part(r["crystal"]); caps = r.get("caps", []); caps = [caps] if isinstance(caps, str) else caps
    pins = r["pins"] if isinstance(r["pins"], list) else [r["pins"]]
    cs = []; mm = r.get("mm_max"); cmm = r.get("cap_mm_max", mm)
    xsig = [p for p in X["pads"] if p["net"] and not is_ground(p["net"])]
    for spec in pins:
        d, a, b = RC.pair_dist(X["pads"], B.pins(spec, pp))
        if mm is not None: cs.append(chk("near " + spec, d, mm, d <= mm + 1e-9, where=RC.W(a["x"], a["y"], a["layers"][0]), text="%s.%s to %s.%s" % (a["ref"], a["num"], b["ref"], b["num"])))
    for c in caps:
        cp = [p for p in B.part(c)["pads"] if p["net"] and not is_ground(p["net"])]
        d, a, b = RC.pair_dist(cp or B.part(c)["pads"], xsig or X["pads"])
        if cmm is not None: cs.append(chk("near " + c, d, cmm, d <= cmm + 1e-9, where=RC.W(a["x"], a["y"], a["layers"][0]), text="%s.%s to %s.%s" % (a["ref"], a["num"], b["ref"], b["num"])))
    if ctx["stage"] == "placed":
        cs.append(chk("routing", None, None, None, text="len, no_cross, ground and aggressors not judged on a placed board")); return cs
    nets = list(dict.fromkeys([p["net"] for p in xsig] + [p["net"] for s in pins for p in B.pins(s, pp) if p["net"] and not is_ground(p["net"])]))
    if "len_mm_max" in r:
        for n in nets:
            x = B.route(n)
            if x["len"] is None: cs.append(chk("len " + n, None, r["len_mm_max"], False, text="not routed by tracks from pad to pad")); continue
            first = next((e for e in x["edges"] if "via" not in e), None)
            cs.append(chk("len " + n, x["len"], r["len_mm_max"], x["len"] <= r["len_mm_max"] + 1e-9, where=RC.W(*first["a"], first["layer"]) if first else None,
                          text="%s to %s" % x["ends"] + (", all track %.1f mm" % x["total"] if x["total"] > x["len"] + 0.05 else "")))
    side = X["side"]; refs = [r["crystal"]] + caps
    allow = set(nets) | {p["net"] for ref in refs for p in B.part(ref)["pads"] if p["net"]}
    nc = RC.k_no_cross(B, dict(under=refs, hull=True, layers=r.get("cross_layers", [side]), allow_nets=sorted(allow)), ctx)[0]
    nc["name"] = "no_cross"; cs.append(nc)
    hull = unary_union([B.part(x)["body"] for x in refs]).convex_hull
    i = B.layers.index(side); gl = r.get("gnd_layer") or (B.layers[i + 1] if i + 1 < len(B.layers) else B.layers[i - 1])
    gl = B.layer_list(gl)[0]
    gnet = B.net(r["gnd_net"]) if "gnd_net" in r else next((p["net"] for ref in refs for p in B.part(ref)["pads"] if is_ground(p["net"])), None)
    zu = B.zone_union(gl)
    if gnet is None and zu: gnet = max(zu, key=lambda n: zu[n].intersection(hull).area)
    g = zu.get(gnet)
    holes = unary_union([Point(v["x"], v["y"]).buffer(v["size"] / 2 + 0.3) for v in B.vias if v["net"] in allow and gl in v["layers"] and hull.distance(Point(v["x"], v["y"])) < 1])
    miss = hull if g is None else hull.difference(g)
    if not holes.is_empty: miss = miss.difference(holes)
    big = max(getattr(miss, "geoms", [miss]), key=lambda q: q.area) if not miss.is_empty else None
    cs.append(chk("ground", round(miss.area, 3), 0, miss.area <= 0.05, unit="mm2 of the hull with no %s copper on %s" % (gnet or "ground", gl),
                  where=RC.W(big.representative_point().x, big.representative_point().y, gl) if big is not None and miss.area > 0.05 else None,
                  show=("unbroken %s on %s under the hull (%.1f mm2)" % (gnet, gl, hull.area)) if miss.area <= 0.05 else "%.2f of %.1f mm2 under the hull with no %s on %s" % (miss.area, hull.area, gnet or "ground", gl)))
    if "aggressor_mm_min" in r:
        if "aggressors" in r: ag = {B.net(n) for n in r["aggressors"]}
        else: ag = {n for _, n in kind_nets(B, ctx, ["switching"])}
        ag -= allow; lim = float(r["aggressor_mm_min"]); worst = None
        for L in B.layers:
            for geo, net, wh, x, y in B.copper(L):
                if net not in ag: continue
                d = geo.distance(hull)
                if worst is None or d < worst[0]: worst = (d, net, wh, L, geo)
        if worst is None: cs.append(chk("aggressors", None, lim, None, text="no aggressor copper on the board (%s)" % (", ".join(sorted(ag)) or "none named")))
        else:
            from shapely.ops import nearest_points
            q = nearest_points(worst[4], hull)[0]
            cs.append(chk("aggressors", worst[0], lim, worst[0] >= lim - 1e-9, lower=False, where=RC.W(q.x, q.y, worst[3]), text="%s %s on %s" % (worst[1], worst[2], worst[3])))
    return cs


# ------------------------------------------------------------------ keepout (poly) and antenna
def poly_of(spec):
    if not (isinstance(spec, list) and len(spec) >= 3 and all(isinstance(p, list) and len(p) == 2 for p in spec)): raise E("poly_mm must be [[x, y], [x, y], [x, y], ...]")
    g = Polygon([(float(a), float(b)) for a, b in spec])
    return g if g.is_valid else make_valid(g)


def keepout_area(B, r, area, layers, okp=()):
    what = r.get("what", ["copper", "parts"]); what = [what] if isinstance(what, str) else what
    for w_ in what:
        if w_ not in ("copper", "parts"): raise E("what: %s is not 'copper' or 'parts'" % w_)
    allow = {B.net(n) for n in r.get("allow_nets", [])}; okp = set(r.get("allow_parts", [])) | set(okp); cs = []
    if "copper" in what:
        hit = []
        for L in layers:
            for g, net, wh, x, y in B.copper(L):
                if net in allow or (wh.startswith("pad ") and wh[4:].split(".")[0] in okp): continue
                if g.intersects(area) and g.intersection(area).area > 1e-3:
                    c = g.intersection(area).representative_point(); hit.append((net, wh, L, c.x, c.y))
        cs.append(chk("copper", len(hit), 0, not hit, unit="copper objects in the area", where=RC.W(hit[0][3], hit[0][4], hit[0][2]) if hit else None,
                      text=", ".join(dict.fromkeys("%s %s %s" % (h[0] or "no-net", h[1], h[2]) for h in hit[:6])) + (" ..." if len(hit) > 6 else "") if hit else None))
    if "parts" in what:
        sides = {"F.Cu"} if layers == ["F.Cu"] else {"B.Cu"} if layers == ["B.Cu"] else {"F.Cu", "B.Cu"}
        hit = [p for ref, p in sorted(B.parts.items()) if ref not in okp and (p["side"] in sides or any(q["thru"] for q in p["pads"])) and p["body"].intersects(area) and p["body"].intersection(area).area > 1e-3]
        cs.append(chk("parts", len(hit), 0, not hit, unit="parts in the area", where=RC.W(hit[0]["x"], hit[0]["y"], hit[0]["side"]) if hit else None, text=" ".join(p["ref"] for p in hit[:12]) if hit else None))
    return cs


def k_keepout(B, r, ctx):
    if "poly_mm" in r and "box_mm" in r: raise E("keepout takes box_mm or poly_mm, not both")
    if "poly_mm" not in r:
        if "box_mm" not in r: raise E("missing key(s) box_mm (or poly_mm)")
        return _keepout_box(B, r, ctx)
    return keepout_area(B, r, poly_of(r["poly_mm"]), B.layer_list(r.get("layers")))


def mech_file(r, ctx):
    if r.get("mech"): return r["mech"]
    constraints(ctx); cp = ctx.get("_emc_constraints_path")
    if cp:
        m = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(cp))), "mech.json")
        if os.path.isfile(m): return m
    return None


def k_antenna(B, r, ctx):
    ex = extra(B); src = None
    if "poly_mm" in r: area = poly_of(r["poly_mm"]); src = "poly_mm"; als = None
    elif "rule_area" in r:
        a = [x for x in ex["areas"] if x["name"] == r["rule_area"]]
        if not a: raise E("no rule area named %s on the board (names: %s)" % (r["rule_area"], ", ".join(sorted({x["name"] for x in ex["areas"] if x["name"]})) or "none"))
        area = unary_union([x["poly"] for x in a]); src = "rule area %s" % r["rule_area"]; als = sorted({l for x in a for l in x["layers"]}, key=B.layers.index)
    elif "part" in r:
        B.part(r["part"]); a = [x for x in ex["areas"] if x["ref"] == r["part"]]
        if not a: raise E("footprint %s has no rule area (keep-out zone): give poly_mm" % r["part"])
        area = unary_union([x["poly"] for x in a]); src = "%s rule area" % r["part"]; als = sorted({l for x in a for l in x["layers"]}, key=B.layers.index)
    else: raise E("antenna needs part (its footprint rule area), rule_area or poly_mm")
    layers = B.layer_list(r["layers"]) if "layers" in r else list(B.layers)
    okp = [r["part"]] if "part" in r else []
    cs = keepout_area(B, r, area, layers, okp)
    cs[0]["text"] = (cs[0]["text"] + "; " if cs[0].get("text") else "") + src + (" (its layers: %s)" % "+".join(als) if als else "")
    ol = ex["outline"]
    if ol is not None:
        d = area.distance(ol.exterior) if ol.contains(area) else 0.0
        if not ol.contains(area): out = area.difference(ol).area; txt = "reaches the board edge (%.1f mm2 beyond it)" % out
        else: txt = "inside the board, %.2f mm from its edge" % d
        lim = r.get("edge_mm_max")
        cs.append(chk("edge", d, lim, None if lim is None else d <= lim + 1e-9, text=txt))
    elif "edge_mm_max" in r: cs.append(chk("edge", None, r["edge_mm_max"], False, text="no board outline (Edge.Cuts) in the file"))
    if "metal_mm_min" in r:
        mf = mech_file(r, ctx); lim = float(r["metal_mm_min"])
        if not mf or not os.path.isfile(mf): cs.append(chk("metal", None, lim, None, text="no mech.json (give mech, or --constraints beside designs/<x>/out)"))
        else:
            m = json.load(open(mf)); objs = []
            hr = float(r.get("hole_metal_mm", m.get("hole_metal_mm", HOLE_METAL_MM)))
            for k, v in (m.get("holes") or {}).items(): objs.append(("hole " + k, Point(v[0], v[1]).buffer(hr, 24)))
            for i, o in enumerate(m.get("metal") or []):
                nm = o.get("name", "metal %d" % (i + 1))
                if "box_mm" in o: b = o["box_mm"]; objs.append((nm, box(min(b[0], b[2]), min(b[1], b[3]), max(b[0], b[2]), max(b[1], b[3]))))
                elif "poly_mm" in o: objs.append((nm, poly_of(o["poly_mm"])))
                elif "circle_mm" in o: c = o["circle_mm"]; objs.append((nm, Point(c[0], c[1]).buffer(c[2], 32)))
            if not objs: cs.append(chk("metal", None, lim, None, text="%s lists no holes or metal" % mf))
            else:
                d, nm = min((area.distance(g), nm) for nm, g in objs)
                cs.append(chk("metal", d, lim, d >= lim - 1e-9, lower=False, text="%s (%s)" % (nm, os.path.basename(mf))))
    return cs

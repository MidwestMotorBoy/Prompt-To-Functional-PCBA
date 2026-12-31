"""rules_check.py <board.kicad_pcb> <budgets.json> [--out rules.json] [--constraints constraints.json] [--stage routed|placed] [--planes In1.Cu,In4.Cu] [--only kind,kind]
Layout rules that are not switching power, from the `rules` list of the design's budgets.json (tools/layout/docs/budgets.md),
measured on the board file itself. No KiCad: the board is read with the kit's s-expression reader (tools/copper/sx.py,
stack.py), geometry with shapely. One text line per rule on stdout; --out writes every number as json.

  diff_pair  nets [P, N]: routed pad-to-pad length of each (len_mm_max, len_mm_min), their difference (skew_mm_max),
             vias on each (vias_max), both on the same layers, the copper gap between the two tracks near gap_mm for
             most of the run (gap_tol_mm, coupled_share_min), and unbroken plane copper of one net under the pair
  near       part or pin to part or pin: smallest pad-centre to pad-centre distance (mm_max)
  no_cross   no track or via of another net under the named parts (allow_nets; layers; skip_plane_layers)
  clearance  copper of the named nets to copper of every other net on the same layer: pads, tracks, vias, filled
             zones (mm_min); reports the worst pair with its place
  keepout    box_mm [x0, y0, x1, y1] (board file coordinates) free of copper and / or parts
  len        routed pad-to-pad length of each net (mm_max, mm_min)
  decouple   capacitor pad to IC pin pad distance (mm_max), and a via or pour of the return net at the capacitor's
             other pad (return_mm_max)
  impedance  Z of every track of the nets from the 2-D field solver (zdiff_ohm for a pair, z0_ohm), share of the
             length within tol_pct (share_min); rules_si.py
  return_path, plane_cut, esd_path, crystal, antenna: EMC kinds in rules_emc.py (keepout there also takes poly_mm)

A rule with "hard": true is a gate line of the grade (design_rules); the others give the line Rules /10.
--stage placed (a placed board without signal routing): only near, keepout and the distance part of decouple are
judged; the other rules print "n/a". Exit 0, 1 when a hard rule fails or cannot be checked, 2 when the files are unusable.
Every limit key of a rule is checked for spelling: an unknown key is an error of that rule, never ignored."""
import sys, os, json, math, heapq, re

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "copper"))
from sx import parse, find, get
import stack as _stack
from shapely.geometry import Point, Polygon, LineString, box
from shapely.ops import unary_union, nearest_points
from shapely.strtree import STRtree
from shapely import affinity
try: from shapely.validation import make_valid
except ImportError: make_valid = lambda g: g.buffer(0)

COMMON = {"kind", "hard", "why", "id"}
KEYS = {
    "diff_pair": {"nets", "skew_mm_max", "len_mm_max", "len_mm_min", "vias_max", "gap_mm", "gap_tol_mm", "coupled_share_min", "same_layers", "plane", "plane_end_mm", "from", "to"},
    "near": {"part", "to", "mm_max"},
    "no_cross": {"under", "allow_nets", "layers", "skip_plane_layers", "hull"},
    "clearance": {"nets", "to", "mm_min", "layers", "ignore"},
    "keepout": {"box_mm", "layers", "what", "allow_nets", "allow_parts"},
    "len": {"nets", "mm_max", "mm_min", "from", "to"},
    "decouple": {"pin", "cap", "mm_max", "return_net", "return_mm_max"},
}
NEED = {"diff_pair": ("nets",), "near": ("part", "to", "mm_max"), "no_cross": ("under",), "clearance": ("nets", "mm_min"), "keepout": ("box_mm",),
        "len": ("nets",), "decouple": ("pin", "cap", "mm_max")}
PLACED_OK = ("near", "keepout", "decouple")
COUPLED_SHARE_MIN = 0.6      # diff_pair: share of the run whose gap is within the tolerance of gap_mm
PLANE_END_MM = 1.0           # diff_pair: plane copper may be missing this close to the copper of a pad or via of the pair (antipads)
RETURN_MM = 2.0              # decouple: a via of the return net this close to the capacitor's return pad
STEP = 0.1                   # mm, sampling along a track for the gap measurement


class RuleError(Exception):
    pass


def r3(x): return round(float(x), 3)


def fp_at(fp):
    """a footprint's (at x y rot): KiCad 10 writes (at ...), KiCad 11 (transform (translate x y) (rotate r) (scale 1 1))"""
    at = get(fp, 'at')
    if at is not None: return at
    tr = get(fp, 'transform') or []; t = get(tr, 'translate') or ['translate', '0', '0']; r = get(tr, 'rotate')
    return ['at', t[1], t[2]] + ([r[1]] if r is not None and len(r) > 1 else [])
# ------------------------------------------------------------------ board
class Board:
    def __init__(self, path, planes=None):
        txt = open(path, encoding="utf-8").read(); t = parse(txt); self.path = path
        lt = _stack.layers(txt) or [("F.Cu", "signal"), ("B.Cu", "signal")]
        self.layers = [n for n, _ in lt]; self.types = dict(lt)
        self.planes = planes if planes is not None else _stack.planes(self.layers, [ty for _, ty in lt])
        tab = {}
        for n in find(t, "net"):
            if len(n) > 2: tab[n[1]] = n[2]
        def nn(x):
            q = get(x, "net")
            if q is None or len(q) < 2: return ""
            return q[2] if len(q) > 2 else tab.get(q[1], q[1])
        f = float
        def rot(dx, dy, ang):
            a = math.radians(-ang); c, s = math.cos(a), math.sin(a)
            return dx * c - dy * s, dx * s + dy * c
        self.parts = {}; self.pads = []
        for fp in find(t, "footprint"):
            at = fp_at(fp); x, y = f(at[1]), f(at[2]); ang = f(at[3]) if len(at) > 3 else 0.0
            props = {p[1]: p[2] for p in find(fp, "property") if len(p) > 2}
            ref = props.get("Reference") or ""; side = get(fp, "layer")[1]; pads = []; cy = []
            for g in find(fp, "fp_line") + find(fp, "fp_rect") + find(fp, "fp_poly") + find(fp, "fp_circle"):
                ly = get(g, "layer")
                if not ly or not ly[1].endswith(".CrtYd"): continue
                if g[0] == "fp_poly": q = [(f(p[1]), f(p[2])) for p in get(g, "pts")[1:] if p[0] == "xy"]
                elif g[0] == "fp_circle":
                    c0, e0 = get(g, "center"), get(g, "end"); rr = math.hypot(f(e0[1]) - f(c0[1]), f(e0[2]) - f(c0[2]))
                    q = [(f(c0[1]) + rr * math.cos(k * math.pi / 8), f(c0[2]) + rr * math.sin(k * math.pi / 8)) for k in range(16)]
                else:
                    s0, e0 = get(g, "start"), get(g, "end"); q = [(f(s0[1]), f(s0[2])), (f(e0[1]), f(e0[2]))]
                    if g[0] == "fp_rect": q = [q[0], (q[1][0], q[0][1]), q[1], (q[0][0], q[1][1])]
                for dx, dy in q:
                    u, v = rot(dx, dy, ang); cy.append((x + u, y + v))
            for p in find(fp, "pad"):
                pat = get(p, "at"); px, py = f(pat[1]), f(pat[2]); pang = f(pat[3]) if len(pat) > 3 else 0.0
                u, v = rot(px, py, ang); ax, ay = x + u, y + v
                sz = get(p, "size"); w, h = f(sz[1]), f(sz[2]); shape = p[3]; ptype = p[2]
                ls = get(p, "layers")[1:] if get(p, "layers") else []
                cu = list(self.layers) if "*.Cu" in ls else [l for l in ls if l in self.layers]
                if "F&B.Cu" in ls: cu = [l for l in ("F.Cu", "B.Cu") if l in self.layers]
                if not cu or ptype == "np_thru_hole": continue
                if shape == "circle": g0 = Point(0, 0).buffer(w / 2, 16)
                elif shape == "oval":
                    r = min(w, h) / 2; L = (max(w, h) - 2 * r) / 2
                    g0 = (LineString([(-L, 0), (L, 0)]) if w >= h else LineString([(0, -L), (0, L)])).buffer(r, 16) if L > 0 else Point(0, 0).buffer(r, 16)
                elif shape == "roundrect":
                    rr = f((get(p, "roundrect_rratio") or [0, 0.25])[1]) * min(w, h)
                    g0 = box(-w / 2 + rr, -h / 2 + rr, w / 2 - rr, h / 2 - rr).buffer(rr, 8) if 0 < rr < min(w, h) / 2 else (Point(0, 0).buffer(w / 2, 16) if rr > 0 and w == h else box(-w / 2, -h / 2, w / 2, h / 2))
                else:
                    g0 = box(-w / 2, -h / 2, w / 2, h / 2)      # rect, trapezoid (as its box), the anchor of a custom pad
                    if shape == "custom":
                        an = get(get(p, "options") or [], "anchor")
                        if an and an[1] == "circle": g0 = Point(0, 0).buffer(w / 2, 16)
                        extra = []
                        for gp in find(get(p, "primitives") or [], "gr_poly"):
                            q = [(f(k[1]), f(k[2])) for k in get(gp, "pts")[1:] if k[0] == "xy"]
                            if len(q) > 2: extra.append(make_valid(Polygon(q)))
                        if extra: g0 = unary_union([g0] + extra)
                a = math.radians(-pang); c, s = math.cos(a), math.sin(a)
                poly = affinity.affine_transform(g0, [c, -s, s, c, ax, ay])
                pf = get(p, "pinfunction"); dr = get(p, "drill")
                d = dict(ref=ref, num=p[1], net=nn(p), x=ax, y=ay, layers=cu, poly=poly, pin=pf[1] if pf else "", thru=ptype == "thru_hole" or dr is not None)
                pads.append(d); self.pads.append(d)
            hull = None
            if len(cy) >= 3: hull = Polygon(cy).convex_hull if len(set(cy)) >= 3 else None
            if hull is None or hull.area <= 0:
                hull = unary_union([q["poly"] for q in pads]).convex_hull if pads else Point(x, y).buffer(0.5)
            if ref: self.parts[ref] = dict(ref=ref, x=x, y=y, side=side, pads=pads, body=hull, value=props.get("Value", ""))
        self.segs = []
        for s in find(t, "segment"):
            a, b = get(s, "start"), get(s, "end")
            self.segs.append(dict(net=nn(s), layer=get(s, "layer")[1], w=f(get(s, "width")[1]), a=(f(a[1]), f(a[2])), b=(f(b[1]), f(b[2]))))
        for s in find(t, "arc"):          # a track arc: start, mid, end, drawn as two chords
            a, m, b = get(s, "start"), get(s, "mid"), get(s, "end")
            if not (a and m and b and get(s, "width") and get(s, "layer")): continue
            pa, pm, pb = (f(a[1]), f(a[2])), (f(m[1]), f(m[2])), (f(b[1]), f(b[2]))
            for u, v in ((pa, pm), (pm, pb)): self.segs.append(dict(net=nn(s), layer=get(s, "layer")[1], w=f(get(s, "width")[1]), a=u, b=v))
        self.vias = []
        for v in find(t, "via"):
            at = get(v, "at"); ls = [l for l in get(v, "layers")[1:] if l in self.layers]
            i0, i1 = (min(self.layers.index(l) for l in ls), max(self.layers.index(l) for l in ls)) if ls else (0, len(self.layers) - 1)
            self.vias.append(dict(net=nn(v), x=f(at[1]), y=f(at[2]), size=f(get(v, "size")[1]), layers=self.layers[i0:i1 + 1]))
        self.zones = []
        for z in find(t, "zone"):
            if get(z, "keepout"): continue
            net = nn(z)
            for fpn in find(z, "filled_polygon"):
                q = [(f(k[1]), f(k[2])) for k in get(fpn, "pts")[1:] if k[0] == "xy"]
                if len(q) < 3: continue
                g = Polygon(q)
                if not g.is_valid: g = make_valid(g)
                if not g.is_empty: self.zones.append(dict(net=net, layer=get(fpn, "layer")[1], poly=g))
        self.nets = sorted({p["net"] for p in self.pads if p["net"]} | {s["net"] for s in self.segs if s["net"]} | {z["net"] for z in self.zones if z["net"]})
        self._cu = {}; self._zu = {}

    # ---- names
    def net(self, name):
        """board net for a design net name ('USB_DP' -> 'USB_DP', '/USB_DP' or the one net that ends in '/USB_DP')"""
        for c in (name, "/" + name.lstrip("/")):
            if c in self.nets: return c
        m = [x for x in self.nets if x.endswith("/" + name.lstrip("/"))]
        if len(m) == 1: return m[0]
        raise RuleError("net %s is not on the board" % name if not m else "net name %s fits several nets: %s" % (name, ", ".join(m)))

    def part(self, ref):
        if ref not in self.parts: raise RuleError("part %s is not on the board" % ref)
        return self.parts[ref]

    def pins(self, spec, pin_pads=None):
        """pads for 'REF' (all pads with a net) or 'REF.PIN': PIN a pad number, a pin name of the footprint
        (pinfunction), a name in the constraints' pin_pads, or the name of the net on that pad"""
        ref, _, pin = spec.partition("."); fp = self.part(ref)
        if not pin:
            out = [p for p in fp["pads"] if p["net"]] or fp["pads"]
        else:
            out = [p for p in fp["pads"] if p["num"] == pin]
            if not out: out = [p for p in fp["pads"] if p["pin"] and (p["pin"] == pin or pin in re.split(r"[/_]", p["pin"]))]
            if not out and pin_pads and pin_pads.get(spec): out = [p for p in fp["pads"] if p["num"] in pin_pads[spec]]
            if not out: out = [p for p in fp["pads"] if p["net"] and p["net"].split("/")[-1] == pin]
        if not out: raise RuleError("no pad for %s (pad number, pin name or net name on part %s)" % (spec, ref))
        return out

    # ---- copper objects per layer: (geometry, net, what, x, y)
    def copper(self, layer):
        if layer not in self._cu:
            o = []
            for p in self.pads:
                if layer in p["layers"]: o.append((p["poly"], p["net"], "pad %s.%s" % (p["ref"], p["num"]), p["x"], p["y"]))
            for s in self.segs:
                if s["layer"] == layer:
                    g = LineString([s["a"], s["b"]]).buffer(s["w"] / 2, 8) if s["a"] != s["b"] else Point(s["a"]).buffer(s["w"] / 2, 8)
                    o.append((g, s["net"], "track", (s["a"][0] + s["b"][0]) / 2, (s["a"][1] + s["b"][1]) / 2))
            for v in self.vias:
                if layer in v["layers"]: o.append((Point(v["x"], v["y"]).buffer(v["size"] / 2, 16), v["net"], "via", v["x"], v["y"]))
            for z in self.zones:
                if z["layer"] == layer: c = z["poly"].representative_point(); o.append((z["poly"], z["net"], "zone", c.x, c.y))
            self._cu[layer] = o
        return self._cu[layer]

    def zone_union(self, layer):
        """net -> union of the filled zone copper of that net on a layer"""
        if layer not in self._zu:
            d = {}
            for z in self.zones:
                if z["layer"] == layer: d.setdefault(z["net"], []).append(z["poly"])
            self._zu[layer] = {n: unary_union(g) for n, g in d.items()}
        return self._zu[layer]

    def layer_list(self, spec, skip_planes=False):
        if spec in (None, "*", ["*"]): ls = list(self.layers)
        else:
            ls = [spec] if isinstance(spec, str) else list(spec)
            # "outer" / "inner": the board's outer or inner copper layers, as in a KiCad rule's (layer ...) clause
            ls = [x for l in ls for x in ([self.layers[0], self.layers[-1]] if l == "outer" else self.layers[1:-1] if l == "inner" else [l])]
            ls = [l if l.endswith(".Cu") else l + ".Cu" for l in ls]
            for l in ls:
                if l not in self.layers: raise RuleError("layer %s is not a copper layer of this board (%s)" % (l, ", ".join(self.layers)))
        return [l for l in ls if not (skip_planes and l in self.planes)]

    # ---- the track graph of one net: pads, track ends, vias
    def graph(self, net):
        segs = [s for s in self.segs if s["net"] == net]; vias = [v for v in self.vias if v["net"] == net]; pads = [p for p in self.pads if p["net"] == net]
        G = {}
        def link(a, b, w, e=None):
            G.setdefault(a, []).append((b, w, e)); G.setdefault(b, []).append((a, w, e))
        K = lambda x, y, L: (r3(x), r3(y), L)
        pts = {}      # layer -> points where something of the net lands (track ends, vias): a track is cut there
        for s in segs:
            for q in (s["a"], s["b"]): pts.setdefault(s["layer"], set()).add((r3(q[0]), r3(q[1])))
        for v in vias:
            for L in v["layers"]: pts.setdefault(L, set()).add((r3(v["x"]), r3(v["y"])))
        for s in segs:
            (x1, y1), (x2, y2) = s["a"], s["b"]; L = math.hypot(x2 - x1, y2 - y1)
            if L == 0: continue
            cut = [0.0, 1.0]; tol = s["w"] / 2      # a track end or via within half this track's width of its centre line joins it
            for (px, py) in pts.get(s["layer"], ()):
                tt = ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / (L * L)
                if 0 < tt < 1 and math.hypot(x1 + tt * (x2 - x1) - px, y1 + tt * (y2 - y1) - py) <= tol and tol < tt * L < L - tol: cut.append(tt)
            cut = sorted(set(cut)); P = lambda tt: (x1 + tt * (x2 - x1), y1 + tt * (y2 - y1))
            for t0, t1 in zip(cut, cut[1:]):
                a, b = P(t0), P(t1)
                # a cut point is the other thing's own coordinate (a via, a track end), so the nodes meet exactly
                na = K(*a, s["layer"]) if t0 in (0.0, 1.0) else min((K(px, py, s["layer"]) for px, py in pts[s["layer"]]), key=lambda k: math.hypot(k[0] - a[0], k[1] - a[1]))
                nb = K(*b, s["layer"]) if t1 in (0.0, 1.0) else min((K(px, py, s["layer"]) for px, py in pts[s["layer"]]), key=lambda k: math.hypot(k[0] - b[0], k[1] - b[1]))
                link(na, nb, (t1 - t0) * L, dict(layer=s["layer"], a=a, b=b, w=s["w"]))
        for v in vias:
            ks = [K(v["x"], v["y"], L) for L in v["layers"]]
            for a, b in zip(ks, ks[1:]): link(a, b, 0.0, dict(via=(v["x"], v["y"])))
        # copper that touches without sharing a point: a track end inside a via's pad, two track ends closer than half
        # the narrowest track of the net on that layer
        byL = {}
        for k in list(G): byL.setdefault(k[2], []).append(k)
        for v in vias:
            for L in v["layers"]:
                kv = K(v["x"], v["y"], L)
                for k in byL.get(L, ()):
                    d = math.hypot(k[0] - kv[0], k[1] - kv[1])
                    if 0 < d <= v["size"] / 2: link(kv, k, d, dict(layer=L, a=(kv[0], kv[1]), b=(k[0], k[1]), w=0.0, inpad=True))
        # two track ends whose round caps overlap: one end lies within the half width of the wider track ending
        # there (a breakout that stops inside the run's end, as KiCad's connectivity sees it)
        endw = {}
        for s in segs:
            for q in (s["a"], s["b"]):
                k = K(q[0], q[1], s["layer"]); endw[k] = max(endw.get(k, 0.0), s["w"])
        for L, ks in byL.items():
            wmin = min([s["w"] for s in segs if s["layer"] == L] or [0.1]) / 2
            for i, a in enumerate(ks):
                for b in ks[i + 1:]:
                    d = math.hypot(a[0] - b[0], a[1] - b[1])
                    if 0 < d <= max(wmin, max(endw.get(a, 0.0), endw.get(b, 0.0)) / 2 - 1e-6): link(a, b, d, dict(layer=L, a=(a[0], a[1]), b=(b[0], b[1]), w=0.0, inpad=True))
        nodes = list(G)
        for p in pads:
            pk = ("pad", p["ref"], p["num"]); G.setdefault(pk, []); inside = []
            for k in nodes:
                if k[0] == "pad" or k[2] not in p["layers"]: continue
                if abs(k[0] - p["x"]) > 12 or abs(k[1] - p["y"]) > 12: continue
                if p["poly"].covers(Point(k[0], k[1])) or p["poly"].distance(Point(k[0], k[1])) < 0.005:
                    link(pk, k, math.hypot(k[0] - p["x"], k[1] - p["y"]), None); inside.append(k)
            # a run that passes through a pad (a connector pin, a protection diode) crosses its copper straight from
            # the track that arrives to the track that leaves, on any layer of a plated pad
            for i, a in enumerate(inside):
                for b in inside[i + 1:]:
                    if a[2] == b[2] or p["thru"]: link(a, b, math.hypot(a[0] - b[0], a[1] - b[1]), dict(layer=a[2], a=(a[0], a[1]), b=(b[0], b[1]), w=0.0, inpad=True))
        return G, pads, len(vias)

    @staticmethod
    def dijkstra(G, src):
        dist = {src: 0.0}; prev = {}; h = [(0.0, 0, src)]; n = 0
        while h:
            d, _, u = heapq.heappop(h)
            if d > dist.get(u, 1e18): continue
            for v, w, e in G.get(u, ()):
                nd = d + w
                if nd < dist.get(v, 1e18) - 1e-12:
                    dist[v] = nd; prev[v] = (u, e); n += 1; heapq.heappush(h, (nd, n, v))
        return dist, prev

    def route(self, net, frm=None, to=None, pin_pads=None):
        """routed pad-to-pad run of a net: dict(len, edges (in order), ends, total, vias, pads, loose). Without
        from / to: the two pads that are farthest apart along the tracks."""
        G, pads, nv = self.graph(net)
        total = sum(math.hypot(s["b"][0] - s["a"][0], s["b"][1] - s["a"][1]) for s in self.segs if s["net"] == net)
        pk = lambda p: ("pad", p["ref"], p["num"])
        res = dict(total=total, vias=nv, pads=len(pads), len=None, edges=[], ends=None, loose=[])
        if len(pads) < 2: return res
        def pick(spec):
            ps = [p for p in self.pins(spec, pin_pads) if p["net"] == net]
            if not ps: raise RuleError("%s has no pad on net %s" % (spec, net))
            return ps
        A = pick(frm) if frm else pads; best = None
        for p in A:
            dist, prev = self.dijkstra(G, pk(p))
            for q in (pick(to) if to else pads):
                if q is p or (q["ref"], q["num"]) == (p["ref"], p["num"]): continue
                d = dist.get(pk(q))
                if d is not None and (best is None or d > best[0] + 1e-9): best = (d, p, q, prev)
        d0, _ = self.dijkstra(G, pk(pads[0]))
        res["loose"] = ["%s.%s" % (p["ref"], p["num"]) for p in pads if pk(p) not in d0]
        if best is None: return res
        d, p, q, prev = best; edges = []; u = pk(q)
        while u in prev:
            u2, e = prev[u]
            if e is not None and "via" not in e:      # a and b in walking order (u2 is where the walk comes from)
                a_, b_ = e["a"], e["b"]
                if math.hypot(a_[0] - u2[0], a_[1] - u2[1]) < math.hypot(b_[0] - u2[0], b_[1] - u2[1]): a_, b_ = b_, a_
                e = dict(e, a=a_, b=b_)      # stored reversed here: the list is turned round below
            if e is not None: edges.append(e)
            u = u2
        edges.reverse(); edges = [e if "via" in e else dict(e, a=e["b"], b=e["a"]) for e in edges]
        res.update(len=d, edges=edges, ends=("%s.%s" % (p["ref"], p["num"]), "%s.%s" % (q["ref"], q["num"])), vias_on_path=sum(1 for e in edges if "via" in e))
        return res


# ------------------------------------------------------------------ rule kinds
def chk(name, measured, limit, ok, unit="mm", where=None, lower=True, text=None, show=None):
    q = None
    if measured is not None and limit not in (None, 0) and isinstance(measured, (int, float)) and isinstance(limit, (int, float)):
        q = measured / limit if lower else (limit / measured if measured > 0 else None)
    elif isinstance(measured, (int, float)) and limit == 0 and lower and ok: q = 0.0      # a limit of 0: no ratio when it is not met (read ok and measured)
    return dict(name=name, measured=None if measured is None else round(measured, 3) if isinstance(measured, float) else measured, limit=limit, ok=ok, unit=unit,
                ratio=None if q is None else round(q, 4), where=where, text=text, lower=lower, show=show)


def W(x, y, layer=None):
    return dict(x=round(x, 2), y=round(y, 2), layer=layer)


def samples(edges):
    """points every STEP mm along the run: (s along the run, x, y, layer, track width)"""
    out = []; s0 = 0.0
    for e in edges:
        if "via" in e or e.get("inpad"): continue
        (x1, y1), (x2, y2) = e["a"], e["b"]; L = math.hypot(x2 - x1, y2 - y1); n = max(1, int(round(L / STEP)))
        for k in range(n):
            tt = (k + 0.5) / n; out.append((s0 + tt * L, x1 + tt * (x2 - x1), y1 + tt * (y2 - y1), e["layer"], e["w"], L / n))
        s0 += L
    return out


def seg_gap(px, py, segs):
    """smallest copper gap from a point (a track centre) to the tracks in segs: distance to the centre line less half the width"""
    best = None
    for s in segs:
        (x1, y1), (x2, y2) = s["a"], s["b"]; dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
        tt = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
        d = math.hypot(px - x1 - tt * dx, py - y1 - tt * dy) - s["w"] / 2
        if best is None or d < best: best = d
    return best


def layer_runs(edges):
    """the run (edges in walking order) cut where it changes layer: [(layer, [points])]"""
    runs = []
    for e in edges:
        if "via" in e: continue
        if runs and runs[-1][0] == e["layer"] and math.hypot(runs[-1][1][-1][0] - e["a"][0], runs[-1][1][-1][1] - e["a"][1]) < 0.01: runs[-1][1].append(e["b"])
        else: runs.append((e["layer"], [e["a"], e["b"]]))
    return runs


def ref_layer(B, layer):
    """the layer that carries the return current of a track on `layer`: the neighbour that is a plane layer, else
    (no plane next to it) the neighbour with the most zone copper. None on a board without plane layers."""
    if not B.planes: return None, "no plane layer on this board"
    i = B.layers.index(layer); nb = [B.layers[j] for j in (i - 1, i + 1) if 0 <= j < len(B.layers)]
    pl = [l for l in nb if l in B.planes]
    if pl: return pl[0], "plane"
    if layer in B.planes: return None, "the pair runs on plane layer %s" % layer
    best = max(nb, key=lambda l: sum(z["poly"].area for z in B.zones if z["layer"] == l), default=None)
    return best, "no plane layer next to %s: pours on %s" % (layer, best)


def plane_check(B, edges, end_mm, nets):
    """longest stretch of the run with no plane copper under it, not counting what lies within end_mm of a pad or
    via of the pair (their antipads in the plane). -> (mm, where, text); mm None when there is nothing to check against"""
    worst = (0.0, None); notes = []; any_ref = False
    near = unary_union([p["poly"].buffer(end_mm) for p in B.pads if p["net"] in nets] + [Point(v["x"], v["y"]).buffer(v["size"] / 2 + end_mm) for v in B.vias if v["net"] in nets])
    for layer, pts in layer_runs(edges):
        line = LineString(pts)
        if line.length == 0: continue
        rl, how = ref_layer(B, layer)
        if rl is None: notes.append(how); continue
        any_ref = True
        if how != "plane": notes.append(how)
        zu = B.zone_union(rl)
        if not zu: gone = line.difference(near); notes.append("no pour on %s under the pair" % rl)
        else:
            net, cov = max(((n, line.intersection(g).length) for n, g in zu.items()), key=lambda kv: kv[1])
            gone = line.difference(zu[net]).difference(near); notes.append("%s %s" % (rl, net or "no-net"))
        for piece in getattr(gone, "geoms", [gone]):
            if piece.is_empty or piece.geom_type != "LineString" or piece.length < 0.02: continue
            if piece.length > worst[0]: worst = (piece.length, W(*piece.interpolate(0.5, normalized=True).coords[0], rl))
    if not any_ref: return None, None, "; ".join(dict.fromkeys(notes))
    return worst[0], worst[1], ", ".join(dict.fromkeys(notes))


def k_diff_pair(B, r, ctx):
    nets = r["nets"]
    if not isinstance(nets, list) or len(nets) != 2: raise RuleError("diff_pair needs nets [P, N]")
    np_, nn_ = B.net(nets[0]), B.net(nets[1]); cs = []
    R = [B.route(n, r.get("from"), r.get("to"), ctx["pin_pads"]) for n in (np_, nn_)]
    for n, x in zip(nets, R):
        if x["len"] is None: raise RuleError("net %s is not routed by tracks from pad to pad (%d pads, %.1f mm of track)" % (n, x["pads"], x["total"]))
    lp, ln = R[0]["len"], R[1]["len"]; longer = max(lp, ln)
    e0 = R[0]["edges"]; first = next((e for e in e0 if "via" not in e), None)
    at = W(*first["a"], first["layer"]) if first else None
    cs.append(chk("skew", abs(lp - ln), r.get("skew_mm_max"), None if r.get("skew_mm_max") is None else abs(lp - ln) <= r["skew_mm_max"] + 1e-9, where=at,
                  text="%s %.2f mm, %s %.2f mm" % (nets[0], lp, nets[1], ln)))
    if "len_mm_max" in r: cs.append(chk("len", longer, r["len_mm_max"], longer <= r["len_mm_max"] + 1e-9, where=at))
    if "len_mm_min" in r: cs.append(chk("len_min", min(lp, ln), r["len_mm_min"], min(lp, ln) >= r["len_mm_min"] - 1e-9, where=at, lower=False))
    nv = max(R[0]["vias"], R[1]["vias"])
    vat = next((W(v["x"], v["y"]) for v in B.vias if v["net"] in (np_, nn_)), None)
    cs.append(chk("vias", nv, r.get("vias_max"), None if r.get("vias_max") is None else nv <= r["vias_max"], unit="vias", where=vat if nv else None,
                  show="%d and %d" % (R[0]["vias"], R[1]["vias"]) + ("" if r.get("vias_max") is None else " (max %d)" % r["vias_max"])))
    if r.get("same_layers", True):
        la = [sorted({e["layer"] for e in x["edges"] if "via" not in e}) for x in R]
        cs.append(chk("layers", 0 if la[0] == la[1] else 1, 0, la[0] == la[1], unit="differences", where=at,
                      show=("same (%s)" % "+".join(la[0])) if la[0] == la[1] else "differ (%s / %s)" % ("+".join(la[0]) or "-", "+".join(la[1]) or "-")))
    if r.get("gap_mm") is not None:
        gap = float(r["gap_mm"]); tol = float(r.get("gap_tol_mm", max(0.05, 0.25 * gap))); need = float(r.get("coupled_share_min", COUPLED_SHARE_MIN)); shares = []; far = None
        for me, other in ((0, 1), (1, 0)):
            osegs = {}
            for s in B.segs:
                if s["net"] == (np_, nn_)[other]: osegs.setdefault(s["layer"], []).append(s)
            sm = samples(R[me]["edges"]); good = 0.0; tot = 0.0; run = 0.0; runs = []
            for (s_, x, y, L, w, dl) in sm:
                g = seg_gap(x, y, osegs.get(L, []))
                g = None if g is None else g - w / 2; tot += dl
                if g is not None and abs(g - gap) <= tol: good += dl; run = 0.0
                else:
                    run += dl; runs.append((run, x, y, L))
            shares.append(good / tot if tot else 0.0)
            if runs:
                m = max(runs, key=lambda q: q[0])
                if far is None or m[0] > far[0]: far = m
        sh = min(shares)
        cs.append(chk("gap", round(sh, 3), need, sh >= need - 1e-9, unit="share of the run within %.2f mm of the %.2f mm gap" % (tol, gap), lower=False,
                      show="%.2f +-%.2f mm for %.0f %% of the run (min %.0f %%)" % (gap, tol, 100 * sh, 100 * need),
                      where=W(far[1], far[2], far[3]) if far else at, text="longest stretch off the gap %.1f mm" % far[0] if far else None))
    if r.get("plane", True):
        end = float(r.get("plane_end_mm", PLANE_END_MM)); worst = (None, None); texts = []
        for x in R:
            mm, wh, tx = plane_check(B, x["edges"], end, (np_, nn_))
            if tx: texts.append(tx)
            if mm is not None and (worst[0] is None or mm > worst[0]): worst = (mm, wh)
        if worst[0] is None: cs.append(chk("plane", None, 0, None, where=None, text="not checked: " + "; ".join(dict.fromkeys(texts))))
        else: cs.append(chk("plane", worst[0], 0, worst[0] <= 0.05, unit="mm of the run with no plane copper under it", where=worst[1], text="; ".join(dict.fromkeys(texts)),
                            show="unbroken" if worst[0] <= 0.05 else "%.2f mm of the run over no plane copper" % worst[0]))
    return cs


def pair_dist(A, Bp):
    same = [(a, b) for a in A for b in Bp if a["net"] and a["net"] == b["net"] and a is not b]
    cand = same or [(a, b) for a in A for b in Bp if a is not b]
    if not cand: raise RuleError("no two different pads to measure between")
    a, b = min(cand, key=lambda ab: math.hypot(ab[0]["x"] - ab[1]["x"], ab[0]["y"] - ab[1]["y"]))
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"]), a, b


def k_near(B, r, ctx):
    d, a, b = pair_dist(B.pins(r["part"], ctx["pin_pads"]), B.pins(r["to"], ctx["pin_pads"]))
    return [chk("distance", d, r["mm_max"], d <= r["mm_max"] + 1e-9, where=W(a["x"], a["y"], a["layers"][0]),
                text="%s.%s to %s.%s, pad centres" % (a["ref"], a["num"], b["ref"], b["num"]))]


def k_no_cross(B, r, ctx):
    refs = r["under"] if isinstance(r["under"], list) else [r["under"]]
    bodies = [B.part(x)["body"] for x in refs]
    area = unary_union(bodies).convex_hull if r.get("hull") else unary_union(bodies)
    allow = {B.net(n) for n in r["allow_nets"]} if "allow_nets" in r else {p["net"] for x in refs for p in B.part(x)["pads"] if p["net"]}
    mm = 0.0; nv = 0; where = None; who = {}
    LS = B.layer_list(r.get("layers"), r.get("skip_plane_layers", False))
    for v in B.vias:
        if v["net"] not in allow and set(v["layers"]) & set(LS) and Point(v["x"], v["y"]).distance(area) <= v["size"] / 2:
            nv += 1; who[v["net"]] = who.get(v["net"], 0)
            if where is None: where = W(v["x"], v["y"], v["layers"][0])
    for L in LS:
        for s in B.segs:
            if s["layer"] != L or s["net"] in allow or s["a"] == s["b"]: continue
            line = LineString([s["a"], s["b"]])
            if line.distance(area) > s["w"] / 2: continue
            inside = line.intersection(area.buffer(s["w"] / 2)).length; mm += inside; who[s["net"]] = who.get(s["net"], 0) + inside
            if where is None: c = line.interpolate(0.5, normalized=True); where = W(c.x, c.y, L)
    txt = ("nets " + ", ".join(sorted(n or "no-net" for n in who))) if who else "nothing under " + "+".join(refs)
    return [chk("crossing", round(mm, 2) if mm > 1e-6 or not nv else float(nv), 0, mm <= 1e-6 and nv == 0, unit="mm of other nets' track (and %d vias)" % nv, where=where, text=txt,
                show="%.2f mm of track and %d vias of other nets (max 0)" % (mm, nv))]


def k_clearance(B, r, ctx):
    grp = {B.net(n) for n in r["nets"]}; to = r.get("to", "*"); lim = float(r["mm_min"])
    tos = None if to in ("*", ["*"]) else {B.net(n) for n in ([to] if isinstance(to, str) else to)}
    ign = set(r.get("ignore", []))
    worst = None; nbad = 0; pairs = []
    for L in B.layer_list(r.get("layers")):
        cu = B.copper(L)
        def skip(o): return o[2].startswith("pad ") and (o[2][4:] in ign or o[2][4:].split(".")[0] in ign)
        A = [o for o in cu if o[1] in grp]; O = [o for o in cu if o[1] not in grp and (tos is None or o[1] in tos) and not skip(o)]
        if not A or not O: continue
        tree = STRtree([o[0] for o in O])
        for a in A:
            seen = set()
            for j in tree.query(a[0].buffer(lim + 0.01)):
                j = int(j)
                if j in seen: continue
                seen.add(j); d = a[0].distance(O[j][0])
                if d < lim - 1e-9: nbad += 1; pairs.append((d, a, O[j], L))
            j = int(tree.nearest(a[0])); d = a[0].distance(O[j][0])
            if worst is None or d < worst[0]: worst = (d, a, O[j], L)
    if worst is None and r.get("layers"):        # nets that keep off these layers altogether, with copper elsewhere, cannot be too close there
        on = {L: {o[1] for o in B.copper(L)} for L in B.layer_list(None)}; asked = set(B.layer_list(r["layers"]))
        if not any(grp & on[L] for L in asked) and all(any(n in on[L] for L in on) for n in grp):
            return [chk("clearance", None, lim, True, lower=False, text="none of these nets has copper on " + ", ".join(sorted(asked)), show="no copper on the layers checked (min %g mm)" % lim)]
    if worst is None: raise RuleError("nothing to measure: no copper of %s beside other copper on the layers checked" % ", ".join(r["nets"]))
    d, a, o, L = worst; pa, pb = nearest_points(a[0], o[0])
    pairs.sort(key=lambda q: q[0]); seen = []; top = []
    for q in pairs:
        key = (q[1][1], q[1][2], q[2][1], q[2][2], q[3])
        if key not in seen and len(top) < 5: seen.append(key); top.append(q)
    txt = "%s %s to %s %s" % (a[1], a[2], o[1] or "no-net", o[2]) + ("; %d pairs under the limit" % nbad if nbad else "")
    c = chk("clearance", d, lim, d >= lim - 1e-9, where=W((pa.x + pb.x) / 2, (pa.y + pb.y) / 2, L), lower=False, text=txt)
    c["worst"] = [dict(mm=round(q[0], 3), a="%s %s" % (q[1][1], q[1][2]), b="%s %s" % (q[2][1] or "no-net", q[2][2]), layer=q[3],
                       x=round((nearest_points(q[1][0], q[2][0])[0].x + nearest_points(q[1][0], q[2][0])[1].x) / 2, 2),
                       y=round((nearest_points(q[1][0], q[2][0])[0].y + nearest_points(q[1][0], q[2][0])[1].y) / 2, 2)) for q in top]
    return [c]


def k_keepout(B, r, ctx):
    bx = r["box_mm"]
    if not (isinstance(bx, list) and len(bx) == 4): raise RuleError("box_mm must be [x0, y0, x1, y1]")
    area = box(min(bx[0], bx[2]), min(bx[1], bx[3]), max(bx[0], bx[2]), max(bx[1], bx[3]))
    what = r.get("what", ["copper", "parts"]); what = [what] if isinstance(what, str) else what
    for w_ in what:
        if w_ not in ("copper", "parts"): raise RuleError("what: %s is not 'copper' or 'parts'" % w_)
    layers = B.layer_list(r.get("layers")); allow = {B.net(n) for n in r.get("allow_nets", [])}; okp = set(r.get("allow_parts", []))
    cs = []
    if "copper" in what:
        hit = []
        for L in layers:
            for g, net, wh, x, y in B.copper(L):
                if net in allow or (wh.startswith("pad ") and wh[4:].split(".")[0] in okp): continue
                if g.intersects(area) and g.intersection(area).area > 1e-3:     # copper that only touches the box edge (a fill that stops on a keep-out drawn on the same line) is outside
                    c = g.intersection(area).representative_point(); hit.append((net, wh, L, c.x, c.y))
        cs.append(chk("copper", len(hit), 0, not hit, unit="copper objects in the box", where=W(hit[0][3], hit[0][4], hit[0][2]) if hit else None,
                      text=", ".join(dict.fromkeys("%s %s %s" % (h[0] or "no-net", h[1], h[2]) for h in hit[:6])) + (" ..." if len(hit) > 6 else "") if hit else None))
    if "parts" in what:
        sides = {"F.Cu"} if layers == ["F.Cu"] else {"B.Cu"} if layers == ["B.Cu"] else {"F.Cu", "B.Cu"}
        hit = [p for ref, p in sorted(B.parts.items()) if ref not in okp and (p["side"] in sides or any(q["thru"] for q in p["pads"])) and p["body"].intersects(area)]
        cs.append(chk("parts", len(hit), 0, not hit, unit="parts in the box", where=W(hit[0]["x"], hit[0]["y"], hit[0]["side"]) if hit else None, text=" ".join(p["ref"] for p in hit[:12]) if hit else None))
    return cs


def k_len(B, r, ctx):
    nets = r["nets"] if isinstance(r["nets"], list) else [r["nets"]]; cs = []
    if "mm_max" not in r and "mm_min" not in r: raise RuleError("len needs mm_max or mm_min")
    for n in nets:
        x = B.route(B.net(n), r.get("from"), r.get("to"), ctx["pin_pads"])
        if x["len"] is None: raise RuleError("net %s is not routed by tracks from pad to pad (%d pads, %.1f mm of track)" % (n, x["pads"], x["total"]))
        first = next((e for e in x["edges"] if "via" not in e), None); at = W(*first["a"], first["layer"]) if first else None
        tx = "%s %s to %s" % (n, x["ends"][0], x["ends"][1]) + (", all track of the net %.1f mm" % x["total"] if x["total"] > x["len"] + 0.05 else "") + \
             ("; pads not reached by tracks: " + " ".join(x["loose"][:4]) if x["loose"] else "")
        if "mm_max" in r: cs.append(chk("len " + n, x["len"], r["mm_max"], x["len"] <= r["mm_max"] + 1e-9, where=at, text=tx))
        if "mm_min" in r: cs.append(chk("len_min " + n, x["len"], r["mm_min"], x["len"] >= r["mm_min"] - 1e-9, where=at, lower=False, text=tx))
    return cs


def k_decouple(B, r, ctx):
    pins = B.pins(r["pin"], ctx["pin_pads"]); cap = B.part(r["cap"]); pnets = {p["net"] for p in pins if p["net"]}
    mine = [p for p in cap["pads"] if p["net"] in pnets]
    if not mine: raise RuleError("%s has no pad on the net of %s (%s)" % (r["cap"], r["pin"], ", ".join(sorted(pnets)) or "no net"))
    d, a, b = pair_dist(mine, pins)
    cs = [chk("distance", d, r["mm_max"], d <= r["mm_max"] + 1e-9, where=W(a["x"], a["y"], a["layers"][0]), text="%s.%s to %s.%s, pad centres" % (a["ref"], a["num"], b["ref"], b["num"]))]
    others = [p for p in cap["pads"] if p["net"] and p["net"] not in pnets]
    if "return_net" in r: rn = B.net(r["return_net"]); others = [p for p in others if p["net"] == rn]
    if not others: raise RuleError("%s has no other pad with a net (return side)" % r["cap"])
    if ctx["stage"] == "placed": cs.append(chk("return", None, None, None, text="return path not checked on a placed board")); return cs
    lim = float(r.get("return_mm_max", RETURN_MM)); best = None
    for p in others:
        if p["thru"]: best = (0.0, p, "plated hole of the pad"); break
        for L in p["layers"]:
            g = B.zone_union(L).get(p["net"])
            if g is not None and g.intersects(p["poly"]) and g.intersection(p["poly"].buffer(0.05)).area > 0.02: best = (0.0, p, "pour of %s on %s at the pad" % (p["net"], L)); break
        if best and best[0] == 0.0: break
        for v in B.vias:
            if v["net"] != p["net"]: continue
            dv = math.hypot(v["x"] - p["x"], v["y"] - p["y"])
            if best is None or dv < best[0]: best = (dv, p, "via at (%.2f, %.2f)" % (v["x"], v["y"]))
    if best is None: cs.append(chk("return", None, lim, False, where=W(others[0]["x"], others[0]["y"], others[0]["layers"][0]), text="no via or pour of %s at %s.%s" % (others[0]["net"], others[0]["ref"], others[0]["num"])))
    else: cs.append(chk("return", best[0], lim, best[0] <= lim + 1e-9, where=W(best[1]["x"], best[1]["y"], best[1]["layers"][0]), text="%s.%s (%s): %s" % (best[1]["ref"], best[1]["num"], best[1]["net"], best[2])))
    return cs


KINDS = dict(diff_pair=k_diff_pair, near=k_near, no_cross=k_no_cross, clearance=k_clearance, keepout=k_keepout, len=k_len, decouple=k_decouple)
import rules_si as _si                       # impedance: tools/layout/grade/rules_si.py (field solver in tools/layout/si)
def _rule_error(msg): raise RuleError(msg)
KINDS["impedance"] = lambda B, r, ctx: _si.k_impedance(B, r, ctx, chk, W, _rule_error)
KEYS["impedance"] = _si.KEYS; NEED["impedance"] = _si.NEED


def rule_id(r, i):
    if r.get("id"): return str(r["id"])
    k = r.get("kind", "?")
    j = lambda v: "/".join(v) if isinstance(v, list) else str(v)
    if k in ("diff_pair", "clearance", "len") and "nets" in r: return "%s:%s" % (k, j(r["nets"]))
    if k == "impedance" and "nets" in r: return "impedance:%s" % j(r["nets"])
    if k == "near": return "near:%s>%s" % (r.get("part"), r.get("to"))
    if k == "no_cross": return "no_cross:%s" % j(r.get("under", "?"))
    if k == "keepout": return "keepout:%s" % ",".join("%g" % v for v in r.get("box_mm", []) if isinstance(v, (int, float)))
    if k == "decouple": return "decouple:%s>%s" % (r.get("cap"), r.get("pin"))
    return "%s:%d" % (k, i + 1)


# ---- EMC kinds from rules_emc.py: return_path, plane_cut, esd_path, crystal, antenna; keepout also takes poly_mm
if HERE not in sys.path: sys.path.insert(0, HERE)
import rules_emc as _emc
_k, _ke, _ne, _po = _emc.bind(sys.modules[__name__])
KINDS.update(_k); KEYS.update(_ke); NEED.update(_ne); PLACED_OK = tuple(PLACED_OK) + tuple(_po)


def run(board, rules, stage="routed", pin_pads=None, only=None):
    ctx = dict(stage=stage, pin_pads=pin_pads or {}); out = []; ids = {}
    for i, r in enumerate(rules):
        kind = r.get("kind"); rid = rule_id(r, i); ids[rid] = ids.get(rid, 0) + 1
        if ids[rid] > 1: rid = "%s#%d" % (rid, ids[rid])
        rec = dict(id=rid, kind=kind, hard=bool(r.get("hard")), why=r.get("why"), ok=None, checks=[], measured=None, limit=None, unit=None, ratio=None, where=None, short="", error=None)
        out.append(rec)
        if only and kind not in only: rec["short"] = "not run (--only)"; rec["skipped"] = True; continue
        try:
            if kind not in KINDS: raise RuleError("unknown kind %r (kinds: %s)" % (kind, ", ".join(KINDS)))
            bad = sorted(set(r) - COMMON - KEYS[kind])
            if bad: raise RuleError("unknown key(s) %s for kind %s (keys: %s)" % (", ".join(bad), kind, ", ".join(sorted(KEYS[kind]))))
            miss = [k for k in NEED[kind] if k not in r]
            if miss: raise RuleError("missing key(s) %s" % ", ".join(miss))
            if stage == "placed" and kind not in PLACED_OK: rec["short"] = "n/a on a placed board (needs the routed board)"; rec["skipped"] = True; continue
            cs = KINDS[kind](board, r, ctx)
        except RuleError as e:
            rec.update(ok=False, error=str(e), short="cannot be checked: %s" % e); continue
        rec["checks"] = cs
        judged = [c for c in cs if c["ok"] is not None]
        rec["ok"] = all(c["ok"] for c in judged) if judged else None
        # the rule's headline number: its failing check with the largest share of its limit used, else the tightest one
        pool = [c for c in judged if c["ok"] is False] or judged or cs
        head = max(pool, key=lambda c: c["ratio"] if c.get("ratio") is not None else (1e9 if c["ok"] is False else -1)) if pool else None
        if head: rec.update(measured=head["measured"], limit=head["limit"], unit=head["unit"], ratio=head["ratio"], where=head["where"] or next((c["where"] for c in cs if c["where"]), None))
        def one(c):
            if c.get("show"): body = c["show"]
            else:
                u = c["unit"] if c["unit"] in ("mm", "vias") else ""
                body = ("-" if c["measured"] is None else "%g" % c["measured"] + (" " + u if u else "")) + ("" if c["limit"] is None else " (%s %g)" % ("max" if c["lower"] else "min", c["limit"]))
            return "%s %s%s%s" % (c["name"], body, "" if c["ok"] is None else " ok" if c["ok"] else " FAIL", " [" + c["text"] + "]" if c.get("text") else "")
        rec["short"] = "; ".join(one(c) for c in cs)
    return out


def lines(recs):
    out = []
    for x in recs:
        st = "ERROR" if x.get("error") else "n/a" if x.get("skipped") or x["ok"] is None else "ok" if x["ok"] else "FAIL"
        w = x.get("where"); at = " | at (%g, %g)%s" % (w["x"], w["y"], " " + w["layer"] if w.get("layer") else "") if w else ""
        out.append("RULE %-5s %s %s: %s%s%s" % (st, "hard" if x["hard"] else "soft", x["id"], x["short"], at, "   (" + (x["why"] if len(x["why"]) <= 90 else x["why"][:87] + "...") + ")" if x.get("why") else ""))
    hard = [x for x in recs if x["hard"] and not x.get("skipped")]; soft = [x for x in recs if not x["hard"] and not x.get("skipped")]
    out.append("RULES %d of %d hard met, %d of %d soft met%s" % (sum(1 for x in hard if x["ok"] is True), len(hard), sum(1 for x in soft if x["ok"] is True), len(soft),
                                                              ", %d not judged at this stage" % sum(1 for x in recs if x.get("skipped")) if any(x.get("skipped") for x in recs) else ""))
    return out


def main(argv):
    pos = []; opt = {}; it = iter(argv)
    for a in it:
        if a.startswith("--"):
            k, _, v = a[2:].partition("=")
            opt[k] = v if _ else next(it, "")
        else: pos.append(a)
    if len(pos) < 2: print(__doc__); return 2
    try:
        bud = json.load(open(pos[1])); rules = bud.get("rules") or [] if isinstance(bud, dict) else bud
    except (OSError, ValueError) as e: print("rules_check: cannot read %s: %s" % (pos[1], e)); return 2
    if not rules: print("RULES none: %s has no `rules`" % pos[1]); return 0
    planes = [x if x.endswith(".Cu") else x + ".Cu" for x in opt["planes"].split(",") if x] if opt.get("planes") else None
    try: B = Board(pos[0], planes)
    except (OSError, ValueError, IndexError, TypeError) as e: print("rules_check: cannot read board %s: %s" % (pos[0], e)); return 2
    pp = {}
    cf = opt.get("constraints") or os.environ.get("BOARD_CONSTRAINTS")
    if cf and os.path.isfile(cf): pp = json.load(open(cf)).get("pin_pads", {})
    stage = opt.get("stage", "routed")
    if stage not in ("routed", "placed"): print("rules_check: --stage routed or placed"); return 2
    recs = run(B, rules, stage, pp, set(opt["only"].split(",")) if opt.get("only") else None)
    for l in lines(recs): print(l)
    if opt.get("out"):
        json.dump(dict(board=os.path.abspath(pos[0]), budgets=os.path.abspath(pos[1]), stage=stage, layers=B.layers, planes=B.planes, rules=recs), open(opt["out"], "w"), indent=1)
    return 1 if any(x["hard"] and x["ok"] is False for x in recs) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

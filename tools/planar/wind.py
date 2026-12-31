"""wind.py: any set of windings in the copper of a 2 to 12 layer board, round a planar E core with a plate, from one JSON spec.

python3 wind.py check  spec.json                      shorted turns, vias, spacing between windings, narrowest copper, board fit
python3 wind.py footprint spec.json out.kicad_mod     KiCad net-tie footprint with the core's cut-outs
python3 wind.py picture spec.json out.png             one drawing per layer. Look at it.
python3 wind.py solve  spec.json [out.json]           DC ohms, inductance matrix, leakage, AC/DC ratio, capacitance
python3 wind.py loss   spec.json op.json [out.json]   copper and core watts, peak flux, for given current waveforms
python3 wind.py heat   spec.json op.json [--board=60x50] [--h=13.7] [--ta=25]    first temperature, on a bare board of that size
python3 wind.py coretest <core key>                   the 3-D model against the maker's AL for his gapped versions of this core
   heat uses the maker's core loss limit; --core=typ for typical. Add --quick to solve, loss or heat for coarse grids while comparing candidates
python3 wind.py job    spec.json job.json --part=T1   job for drawn.sh, which works out the same part from the finished board's copper
python3 wind.py selftest                              rebuilds the planarllc transformer and compares it with its own numbers

Spec (mm; layer names F.Cu In1.Cu ... B.Cu, top to bottom):
{"name": "T_X", "what": "one line", "core": key in cores.json, "spacer": film under all three legs, "leg_gap": gap ground in the centre leg,
 "cu": [copper per layer], "dielectric": [between layers], "temp": 80,
 "windings": {"P": {"end": "+y", "sections": [{"layers": ["F.Cu"], "turns": 2}, {"layers": ["B.Cu"], "turns": 2}], "pins": ["1", null, "2"]}, ...},
 "insulation": [{"between": ["P", "S"], "copper_mm": 0.25, "layer_mm": 0.1}],
 "rules": {"gap": .25, "edge": .25, "end": width of the end turns, "tab": tab length, "inner_cols": 3}}
A winding is a chain of sections in series. A section is one spiral of "turns" turns, drawn alike on every layer it lists (those are in
parallel). "pins" names the joints of the chain, one more than there are sections; null is a joint with no pin; a named joint in the
middle is a tap. Two or more turns on a layer end inside, next to the centre leg, so the next section has to come back out: spirals
go in pairs. A single turn starts and ends outside; "to": "in" makes it end inside (gives odd counts: 2 in, 1 out = 3 turns).
Each layer holds one section. Exception, for a bias winding of little current: "B": {"with": "P", "width": .25, "pins": ["6", "7"]} is laid in the
widened slit of winding P (which must be one spiral pair, n1 in and n2 out) and once round the leg inside it: n1 + n2 - 1 turns, same dot, same end. The first pin of every winding is its dot. Windings that must be kept apart go on different ends.

Operating point, the short way: the converter in one line per point, waveforms are made from the solved inductance.
{"points": [{"name": "18 V", "topology": "flyback", "f": 250e3, "vin": 18, "vout": 5.05, "iout": 5, "bias": ["BIAS", 0.05], "ilim": 5.3}, ...]}
  vout includes rectifier and wiring drops. "pri", "sec" name the windings if they are not the first and the next. "ripple": output choke's peak to
  peak share of iout, 0.25. topology: buck, boost (one winding), flyback, forward (active clamp), bridge (hard switched: full, half with vin = half the
  bus, push-pull; "sec" two names for a centre tap), llc (at resonance; give no vin). "bias": flyback (flat, off-time) and forward (on-time through a choke).
  Worst flux: "ilim", the highest primary current the controller ever allows (buck, boost, flyback); "dmax", the largest duty (total for a bridge), one full
  pulse from zero flux; or "vs_max", the controller's volt-second limit in V s.
The long way: {"f": Hz, "currents": {"P": [[t/T, A], ...], "S.3-4": [...]}, "volts": {"P": [[t/T, V], ...]}}, joined by straight lines over one period,
currents positive INTO the first pin. A secondary that delivers power has the opposite sign to the primary, except in a flyback, where both
are positive. "Vs_pp": {"P": volt-seconds peak to peak} may stand in for volts. A winding with taps is named "S.3-4" from pin to pin; "check" prints the names."""
import hashlib, json, os, sys, tempfile
for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"): os.environ.setdefault(v, "1")      # several small solves side by side; more threads each only fight
import numpy as np, logging
logging.getLogger("skfem").setLevel(logging.ERROR)
from shapely.geometry import box, Polygon, Point, LineString
from shapely.ops import unary_union
from shapely import contains_xy, affinity
from inductor import core, slots
VP, DR, PITCH = .6, .3, .85                            # via pad, drill, pitch


DRU = """(version 1)
(rule "inside joints sit in their own turn" (severity ignore) (constraint hole_clearance (min 0mm)) (condition "A.memberOfFootprint('T1') && B.memberOfFootprint('T1') && (A.Pad_Number == 'J*' || B.Pad_Number == 'J*')"))"""


class Bad(SystemExit): pass
def names(n): return ["F.Cu"] + ["In%d.Cu" % i for i in range(1, n - 1)] + ["B.Cu"]
def flip(g, on): return affinity.scale(g, -1, -1, origin=(0, 0)) if on else g


class Wind:
    quick = False                                       # coarse grids, for comparing candidates
    def __init__(s, spec):
        s.spec = spec = json.load(open(spec)) if isinstance(spec, str) else spec; s.c = c = dict(core(spec["core"])); s.cu = spec["cu"]; s.LAYERS = names(len(s.cu)); s.temp = spec.get("temp", 80.)
        if len(spec["dielectric"]) != len(s.cu) - 1: raise Bad("dielectric needs one entry fewer than cu")
        s.spacer, s.leg_gap = spec.get("spacer", 0.), spec.get("leg_gap", 0.); r = spec.get("rules", {}); s.g, s.edge = r.get("gap", .25), r.get("edge", .25); k = c["cutout"]
        s.total = sum(s.cu) + sum(spec["dielectric"]); s.xi, s.yi, s.xw = k["centre"][0] / 2 + .1 + s.edge, k["centre"][1] / 2 + .1 + s.edge, k["inner_max"] / 2 - .05 - s.edge
        s.yo = s.yi + r.get("end", s.xw - s.xi); s.xe = r.get("xe", min(c["outer"] / 2 - .4, s.xw + .4 * (s.xw - s.xi))); s.cols = r.get("inner_cols", 3); s.iso = {}
        for i in spec.get("insulation", []): s.iso[frozenset(i["between"])] = i
        s.off = max([.9] + [i.get("copper_mm", 0) for i in s.iso.values()]); s.tip = s.yo + max(r.get("tab", 4.5), s.off + 3.0); s.slots = slots(c); s.keep = unary_union(s.slots).buffer(s.edge + .005, 8)
        room = c["window_h"] + s.spacer - .03 - s.total
        if room < 0: raise Bad("the board is %.2f mm thick, the core's window leaves %.2f" % (s.total, c["window_h"] + s.spacer - .03))
        s.room = room; s.build()

    def apart(s, a, b): return max(s.g, s.iso.get(frozenset((a, b)), {}).get("copper_mm", 0)) if a != b else s.g

    def build(s):
        s.nodes, s.pads, s.copper, s.sec, used = {}, {}, {}, [], {}
        for w, d in s.spec["windings"].items():             # walk each chain: outside or inside after every section
            if "with" in d: continue
            if d["end"] not in ("+y", "-y"): raise Bad("%s: end is +y or -y" % w)
            if len(d["pins"]) != len(d["sections"]) + 1 or not d["pins"][0] or not d["pins"][-1]: raise Bad("%s: pins needs %d entries and a name first and last" % (w, len(d["sections"]) + 1))
            at, slot = "out", 0; d = dict(d); nn = [("out", 0)]
            for i, q in enumerate(d["sections"]):
                for l in q["layers"]:
                    if l not in s.LAYERS: raise Bad("%s: no layer %s" % (w, l))
                    if l in used: raise Bad("layer %s is used twice" % l)
                    used[l] = w
                was = at
                if at == "in": at = "out"; slot += 1
                elif q["turns"] > 1 or q.get("to") == "in": at = "in"
                else: slot += 1
                nn.append((at, slot)); s.sec.append(dict(w=w, i=i, n=q["turns"], layers=q["layers"], end=d["end"], way={("out", "in"): "in", ("in", "out"): "out", ("out", "out"): "one"}[was, at]))
            if at == "in": raise Bad("%s ends inside, next to the centre leg: spirals of two or more turns go in pairs" % w)
            for i, (a, _) in enumerate(nn):
                if a == "in" and d["pins"][i]: raise Bad("%s: joint %d is inside the core, it cannot have a pin" % (w, i))
            for q in s.sec:
                if q["w"] == w: q["a"], q["b"] = nn[q["i"]], nn[q["i"] + 1]
        for w in s.spec["windings"]:
            if sum(q["w"] == w and q["way"] == "in" for q in s.sec) > 1: raise Bad("%s has two spiral pairs in series. Only one fits: its inside joint must sit beside the centre leg. Use one pair with more turns a layer, put layers in parallel, or give the second pair to a winding of its own on the other end and join them on the board" % w)
        s.inner = []                                        # inside joints: end, x (own frame), vias
        s.host = {d["with"]: w for w, d in s.spec["windings"].items() if "with" in d}; s.co, s.cocu = [], {}
        for w in s.host:
            if [q["way"] for q in s.sec if q["w"] == w] != ["in", "out"]: raise Bad("a winding laid with %s needs it to be one spiral pair" % w)
        for end in ("-y", "+y"): s.tabs(end)
        for q in s.sec:
            p = s.section(q)
            for l in q["layers"]: s.copper[l] = p
        s.names()

    def bw(s, w): return s.spec["windings"][s.host[w]].get("width", .25)
    def slit(s, w): return s.bw(w) + 2 * s.apart(w, s.host[w]) if w in s.host else s.g
    def lane(s, w): return s.bw(w) + s.apart(w, s.host[w]) if w in s.host else 0.      # room for the turn next to the leg
    def past(s, w): return s.apart(w, s.host[w]) + VP / 2 if w in s.host else s.g / 2    # inside joint's copper to the middle of the slit, or of the thin winding's via

    def tabs(s, end):
        """share the end's width between the tabs of every chain that comes out there; own frame, terminals towards -y"""
        ws = [w for w, d in s.spec["windings"].items() if d.get("end") == end]; seq, gaps = [], []; vh = (s.cols - 1) / 2 * PITCH + VP / 2 + .05
        for w in ws:
            d = s.spec["windings"][w]; js = sorted({q[k][1] for q in s.sec if q["w"] == w for k in "ab" if q[k][0] == "out"})
            if seq: gaps.append((s.apart(seq[-1][0], w), None))
            for j in js:
                if j:
                    i = [q for q in s.sec if q["w"] == w and q["way"] == "in" and q["a"][1] == j - 1]; o = [q for q in s.sec if q["w"] == w and q["way"] == "out" and q["b"][1] == j]
                    if i: a, b = (vh + s.slit(w) / 2 + s.past(w) + (q[0]["n"] - 1) * (s.yo - s.yi) / q[0]["n"] for q in (i, o)); gaps.append((a + b, a))
                    else: gaps.append((s.g, None))
                seq.append((w, j))
        if not seq: return
        wide = [s.spec["windings"][w].get("tab_share", 1.) for w, _ in seq]; free = 2 * s.xe - sum(g for g, _ in gaps); x = -s.xe
        for n, (w, j) in enumerate(seq):
            t = free * wide[n] / sum(wide); lo, hi = x, x + t; x = hi
            if t < 1.1: raise Bad("tabs on end %s are only %.2f mm wide: use fewer joints there, parallel layers, or the other end" % (end, t))
            k = int((t - VP - .1) / PITCH) + 1; ys = [s.yo + s.off + VP / 2 + .1 + PITCH * r for r in range(int((s.tip - s.yo - s.off - VP - .2) / PITCH) + 1)]; vs = [((lo + hi) / 2 + (i - (k - 1) / 2) * PITCH, -y) for i in range(k) for y in ys]
            i = [q["i"] for q in s.sec if q["w"] == w and q["a"] == ("out", j)] or [len(s.spec["windings"][w]["sections"])]; node = "%s%d" % (w, i[0]); sg = -1 if end == "+y" else 1
            joined = [l for q in s.sec if q["w"] == w and ("out", j) in (q["a"], q["b"]) for l in q["layers"]]; s.nodes[node] = dict(w=w, layers=joined, vias=[(sg * a, sg * b) for a, b in vs], tab=(lo, hi), end=end, inside=False); pin = s.spec["windings"][w]["pins"][i[0]]
            if pin:
                r = box(lo, -s.tip, hi, -s.yo - s.off); s.pads[str(pin)] = dict(node=node, rect=flip(r, sg < 0).bounds, layers=["F.Cu", "B.Cu"])
            if n < len(gaps):
                gw, a = gaps[n]
                if a is not None:                           # an inside joint between this tab and the next
                    xc = hi + a; m = [q for q in s.sec if q["w"] == w and (q["a"] == ("in", j) or q["b"] == ("in", j))]; wn = min((s.yo - s.yi) / q["n"] for q in m); ln = s.lane(w); rows = max(1, int((wn - ln - s.slit(w) / 2 - VP - .1) / PITCH) + 1)
                    v = [(xc + (i - (s.cols - 1) / 2) * PITCH, -(s.yi + ln + .05 + VP / 2 + PITCH * r)) for i in range(s.cols) for r in range(rows)]; node = "%s%d" % (w, m[0]["i"] + 1)
                    s.nodes[node] = dict(w=w, layers=[l for q in m for l in q["layers"]], vias=[(sg * a, sg * b) for a, b in v], x=xc, vh=vh, end=end, inside=True); s.inner.append(node)
                    if w in s.host:                         # the thin winding: a tab beside each tab of its host, one via beside the inside joint
                        c = s.host[w]; la, lb = (q["layers"] for q in m); gp = s.apart(w, c); wb = VP + .2; y0 = -s.yo - s.off; m2 = -(s.yi + VP / 2 + .02)
                        s.nodes[c + "1"] = dict(w=c, layers=la + lb, vias=[(sg * (xc - vh - gp - VP / 2), sg * m2)], end=end, inside=True); s.inner.append(c + "1")
                        for z, (x0, ll) in enumerate(((hi + gp, la), (hi + gw - gp - wb, lb))):
                            v = [(sg * (x0 + wb / 2), -sg * y) for y in ys]; s.nodes[c + "02"[z]] = dict(w=c, layers=ll, vias=v, tab=(x0, x0 + wb), end=end, inside=False)
                            s.pads[str(s.spec["windings"][c]["pins"][z])] = dict(node=c + "02"[z], rect=flip(box(x0, -s.tip, x0 + wb, y0), sg < 0).bounds, layers=["F.Cu", "B.Cu"])
                x += gw

    def rects(s, q):
        """outer and inner half sizes of the ring in the section's own frame: (x, y at the terminals, y at the far end)"""
        ln = s.lane(q["w"]) if q["way"] == "out" else 0.
        def yin(end):
            if q["n"] == 1: return s.yi + ln
            m = [abs(y) + VP / 2 + s.apart(q["w"], s.nodes[n]["w"]) for n in s.inner for _, y in s.nodes[n]["vias"] if s.nodes[n]["end"] == end and not set(q["layers"]) & set(s.nodes[n]["layers"])]; return max([s.yi + ln] + m)
        far = "-y" if q["end"] == "+y" else "+y"; return (s.xw, s.yo, s.yo), (s.xi + ln, yin(q["end"]), yin(far))

    def level(s, q, k):
        a, b = s.rects(q); return tuple(p + (r - p) * k / q["n"] for p, r in zip(a, b))

    def section(s, q):
        n, up = q["n"], q["end"] == "+y"; tab = lambda j: next(v["tab"] for k, v in s.nodes.items() if v["w"] == q["w"] and not v["inside"] and s.slot(k) == j); xe, yo, ch = s.xe, s.yo, 1.2; mir = q["way"] == "out"; clip = s.xi - .45
        far = s.level(q, n)[2]; yi = s.yi; xw = s.xw
        body = Polygon([(-xe + ch, -yo), (xe - ch, -yo), (xe, -yo + ch), (xe, -yi), (xw, -yi), (xw, yi), (xe, yi), (xe, yo - ch), (xe - ch, yo), (-xe + ch, yo), (-xe, yo - ch), (-xe, yi), (-xw, yi), (-xw, -yi), (-xe, -yi), (-xe, -yo + ch)])
        if q["way"] == "one": ts = [tab(q["a"][1]), tab(q["b"][1])]; sl = (ts[0][1] + ts[1][0]) / 2; xf = sl
        else:
            j = q["a"][1] if q["way"] == "in" else q["b"][1]; ts = [tab(j)]; nd = next(v for k, v in s.nodes.items() if v["inside"] and "x" in v and v["w"] == q["w"] and set(q["layers"]) <= set(v["layers"])); xc = nd["x"]
            if mir: ts = [(-ts[0][1], -ts[0][0])]; xc = -xc     # a way out is the mirror image of a way in
            sl = ts[0][1] + s.slit(q["w"]) / 2; xf = xc - nd["vh"] - s.past(q["w"])
        L = [s.level(q, k) for k in range(n + 1)]; jog = (s.yo - s.level(q, n)[1]) / n; pts = [(sl, -s.tip - 1)]
        for k in range(1, n):
            x, y0, y1 = L[k]; pts += [(sl + (k - 1) * jog, -y0), (-x, -y0), (-x, y1), (x, y1), (x, -y0)]
            if k < n - 1: pts.append((sl + k * jog, -y0))
        if n > 1: pts.append((max(xf, sl + (n - 1) * jog), -L[n - 1][1])); 
        else: pts.append((sl, -yo + .3))
        pts.append((min(max(xf, -clip), clip), -L[n][1] + .01)); pts.append((pts[-1][0], -yi + .4)); cut = LineString(pts).buffer(s.slit(q["w"]) / 2, cap_style="flat", join_style="mitre")
        p = unary_union([body] + [box(a, -s.tip, b, -yo + ch) for a, b in ts]); hole = [cut]
        if L[n][1] > yi: hole.append(box(-s.xi, -L[n][1], s.xi, 0))
        if far > yi: hole.append(box(-s.xi, 0, s.xi, far))
        if q["w"] in s.host and q["way"] != "one":          # the thin winding runs in the slit
            c = s.host[q["w"]]; gp, b = s.apart(q["w"], c), s.bw(q["w"]); t = s.pads[str(s.spec["windings"][c]["pins"][1 if mir else 0])]["rect"]; t = flip(box(*t), up); t = affinity.scale(t, -1, 1, origin=(0, 0)) if mir else t; vy = -(yi + VP / 2 + .02); bx, by = s.xi + b / 2, yi + b / 2
            z = [(sl, -s.tip + .3)] + pts[1:-2]; hub = Point(xf, vy); rg = [(a, a + b, c1, c1 + b) for a, c1 in ((s.level(q, k)[0] - b / 2, (s.level(q, k)[1] + s.level(q, k)[2]) / 2 - b / 2) for k in range(1, n))]
            if mir: hub = Point(xc + nd["vh"] + s.past(q["w"]), vy); z += [(xf, -by), (-bx, -by), (-bx, by), (bx, by), (bx, -by), (hub.x, -by), (hub.x, vy)]; rg.append((s.xi, s.xi + b, yi, yi + b))
            else: z += [(xf, vy)]
            u = unary_union([LineString(z).buffer(b / 2, cap_style="flat", join_style="mitre"), t, hub.buffer(VP / 2 + .02)]); hole += [u.buffer(gp, join_style="mitre")]
            u = affinity.scale(u, -1, 1, origin=(0, 0)) if mir else u; u = flip(u, up)
            if u.geom_type != "Polygon" or u.interiors: raise Bad("%s touches itself on %s" % (c, "/".join(q["layers"])))
            s.co.append(dict(w=c, i=int(mir), n=len(rg), layers=q["layers"], rings=rg)); s.cocu.update({l: u for l in q["layers"]})
        p = p.difference(unary_union(hole)); p = affinity.scale(p, -1, 1, origin=(0, 0)) if mir else p; p = flip(p, up).difference(s.keep)
        for k in s.inner:                                   # room for inside joints of other sections
            v = s.nodes[k]
            if not set(v["layers"]) & set(q["layers"]):
                b = unary_union([Point(z).buffer(VP / 2 + s.apart(q["w"], v["w"])) for z in v["vias"]]).bounds; p = p.difference(box(b[0], min(b[1], 0), b[2], max(b[3], 0)))
        p = p.buffer(-.05).buffer(.05); t = "%s section %d on %s" % (q["w"], q["i"] + 1, "/".join(q["layers"]))
        if p.geom_type != "Polygon": raise Bad("%s falls into pieces: too many turns or an inside joint cuts it" % t)
        if p.interiors: raise Bad("%s holds a closed ring: a shorted turn" % t)
        return p

    def slot(s, node):
        w = s.nodes[node]["w"]; i = int(node[len(w):]); q = [q for q in s.sec if q["w"] == w]; return (q[i]["a"] if i < len(q) else q[-1]["b"])[1]

    def names(s):
        """electrical windings: pin to pin"""
        s.el = {}
        for w, d in s.spec["windings"].items():
            if "with" in d: s.el[w] = dict(w=w, sec=[q for q in s.co if q["w"] == w], pins=tuple(map(str, d["pins"]))); continue
            at = [i for i, p in enumerate(d["pins"]) if p]
            for a, b in zip(at, at[1:]): s.el[w if len(at) == 2 else "%s.%s-%s" % (w, d["pins"][a], d["pins"][b])] = dict(w=w, sec=[q for q in s.sec if q["w"] == w and a <= q["i"] < b], pins=(str(d["pins"][a]), str(d["pins"][b])))
        s.turns = {k: sum(q["n"] for q in v["sec"]) for k, v in s.el.items()}

    def check(s):
        bad = []; info = []; own = {l: q["w"] for q in s.sec for l in q["layers"]}
        for l in s.LAYERS:
            it = [("winding %s" % own[l], own[l], s.copper[l], None)] if l in own else []
            if l in s.cocu: it.append(("winding %s" % s.host[own[l]], s.host[own[l]], s.cocu[l], None))
            for n, v in s.nodes.items():
                for x, y in v["vias"]:
                    d = Point(x, y).buffer(VP / 2)
                    if l in v["layers"]:
                        if not (s.cocu if v["w"] in s.host.values() else s.copper)[l].buffer(1e-6).contains(d): bad.append("via of joint %s at %.2f,%.2f is not inside its turn on %s" % (n, x, y, l))
                    else: it.append(("via of joint %s" % n, v["w"], d, n))
            for k, v in s.pads.items():
                if l in v["layers"] and l not in s.nodes[v["node"]]["layers"]: it.append(("pad %s" % k, s.nodes[v["node"]]["w"], box(*v["rect"]), v["node"]))
            for i, a in enumerate(it):
                for b in it[i + 1:]:
                    if a[3] and a[3] == b[3]: continue
                    need = s.apart(a[1], b[1]); d = a[2].distance(b[2]); h = [x for x in (a, b) if x[1] in s.host.values()]
                    if d < need - .002: bad.append("%s: %s is %.3f mm from %s, needs %.2f" % (l, a[0], d, b[0], need) + (". The bias turn runs next to the leg: every winding but its host must have one turn per layer" if h and any(x[3] and s.nodes[x[3]]["inside"] and x[1] != h[0][1] and x[1] not in s.host for x in (a, b)) else ""))
            for a in it:
                d = min(a[2].distance(z) for z in s.slots)
                if d < s.edge - .002: bad.append("%s: %s is %.3f mm from a cut-out" % (l, a[0], d))
        used = [l for l in s.LAYERS if l in own]; core = {}      # way through the ferrite: a conductor that may touch any wall of its cut-outs, and lies on the outer layers' mask
        for w in s.spec["windings"]:
            g = [(l, c[l]) for c in (s.copper, s.cocu) for l in c if (own[l] if c is s.copper else s.host.get(own[l])) == w]; core[w] = min([min(p.distance(z) for z in s.slots) for _, p in g] + [min(Point(v).distance(z) for z in s.slots) - VP / 2 for n in s.nodes.values() if n["w"] == w for v in n["vias"]] + ([.03] if any(l in ("F.Cu", "B.Cu") for l, _ in g) else []))
        for k, i in s.iso.items():
            a, b = k
            if core[a] + core[b] < i.get("core_mm", 0): bad.append("%s to core to %s is %.2f mm, needs %.2f" % (a, b, core[a] + core[b], i["core_mm"]))
        for a, b in zip(used, used[1:]):
            i, j = s.LAYERS.index(a), s.LAYERS.index(b); t = sum(s.spec["dielectric"][i:j]); need = s.iso.get(frozenset((own[a], own[b])), {}).get("layer_mm", 0) if own[a] != own[b] else 0
            if t < need - 1e-6: bad.append("%s to %s: %.3f mm of laminate between %s and %s, needs %.2f" % (a, b, t, own[a], own[b], need))
        nk = {}
        for q in s.sec:
            p = s.copper[q["layers"][0]]; ends = [Point(np.mean(s.nodes[n]["vias"], 0)) for n in s.nodes if s.nodes[n]["w"] == q["w"] and q["layers"][0] in s.nodes[n]["layers"]]; lo, hi = 0., 6.
            for _ in range(9):
                m = (lo + hi) / 2; e = p.buffer(-m / 2); g = [z for z in getattr(e, "geoms", [e]) if not z.is_empty]; ok = any(all(z.distance(t) < 1.2 + m / 2 for t in ends) for z in g); lo, hi = (m, hi) if ok else (lo, m)
            nk["%s section %d" % (q["w"], q["i"] + 1)] = round(lo, 2)
            if lo < .3: bad.append("%s section %d narrows to %.2f mm" % (q["w"], q["i"] + 1, lo))
        return bad, dict(turns=s.turns, to_core_mm={k: round(v, 2) for k, v in core.items()}, narrowest_mm=nk, vias={n: len(v["vias"]) for n, v in s.nodes.items()}, room_in_window_mm=round(s.room, 2), size_mm=[round(b - a, 1) for a, b in zip(s.outline()[:2], s.outline()[2:])])

    def outline(s): return unary_union(list(s.copper.values()) + list(s.cocu.values()) + [box(*v["rect"]) for v in s.pads.values()] + [Polygon(z.exterior) for z in s.slots]).buffer(.3).bounds

    # ---- numbers
    def resistance(s, pins, temp=None, h=.1, plate=.018, power=False):
        """DC ohms between two pins: one resistive sheet per layer joined by plated barrels. power=True: also where the heat arises."""
        import scipy.sparse as sp, scipy.sparse.linalg as sl
        rho = 1.724e-5 * (1 + .00393 * ((s.temp if temp is None else temp) - 20)); nl = len(s.LAYERS); b = s.outline(); xs = np.arange(b[0], b[2], h) + h / 2; ys = np.arange(b[1], b[3], h) + h / 2; X, Y = np.meshgrid(xs, ys); n = X.size
        M = [contains_xy(s.copper[l], X, Y) if l in s.copper else np.zeros(X.shape, bool) for l in s.LAYERS]
        for l, g in s.cocu.items(): M[s.LAYERS.index(l)] |= contains_xy(g, X, Y)
        for v in s.pads.values():
            for l in v["layers"]: M[s.LAYERS.index(l)] |= contains_xy(box(*v["rect"]), X, Y)
        idx = np.arange(nl * n).reshape(nl, *X.shape); R, C, G = [], [], []
        for k in range(nl):
            for a, d, e in ((idx[k][:, :-1], idx[k][:, 1:], M[k][:, :-1] & M[k][:, 1:]), (idx[k][:-1], idx[k][1:], M[k][:-1] & M[k][1:])): R.append(a[e]); C.append(d[e]); G.append(np.full(e.sum(), s.cu[k] / rho))
        for v in s.nodes.values():
            for x, y in v["vias"]:
                i, j = np.abs(ys - y).argmin(), np.abs(xs - x).argmin(); ring = [(p, q) for p in range(max(i - 2, 0), i + 3) for q in range(max(j - 2, 0), j + 3) if p < len(ys) and q < len(xs) and np.hypot(xs[q] - x, ys[p] - y) <= DR / 2 + h / 2]
                for k in range(nl):
                    for p, q in ring:
                        if k < nl - 1: R.append([idx[k][p, q]]); C.append([idx[k + 1][p, q]]); G.append([np.pi * (DR + plate) * plate / (rho * (s.spec["dielectric"][k] + (s.cu[k] + s.cu[k + 1]) / 2)) / len(ring)])
                    for (p, q), (p2, q2) in zip(ring, ring[1:]): R.append([idx[k][p, q]]); C.append([idx[k][p2, q2]]); G.append([s.cu[k] / rho])
        R, C, G = map(np.concatenate, (R, C, G)); N = nl * n; A = sp.coo_matrix((np.r_[G, G, -G, -G], (np.r_[R, C, R, C], np.r_[R, C, C, R])), (N, N)).tocsr()
        def end(num): r = s.pads[num]["rect"]; r = (r[0], r[1], r[2], r[1] + .4) if r[1] < 0 else (r[0], r[3] - .4, r[2], r[3]); return idx[0][contains_xy(box(*r), X, Y)]
        src, dst = end(pins[0]), end(pins[1]); lab = sp.csgraph.connected_components(A)[1]
        if lab[src[0]] != lab[dst[0]]: raise Bad("pins %s and %s are not joined" % tuple(pins))
        live = np.where(lab == lab[src[0]])[0]; v = np.zeros(N); v[src] = 1; fx = np.zeros(N, bool); fx[src] = fx[dst] = True; f = live[~fx[live]]
        v[f] = sl.spsolve(A[f][:, f].tocsc(), -(A[f] @ v)); r = 1 / float((A @ v)[src].sum())
        if not power: return r
        w = G * (v[R] - v[C]) ** 2; q = (np.bincount(R, w, N) + np.bincount(C, w, N)) / 2; return r, xs, ys, q.reshape(nl, *X.shape) / q.sum()

    def z(s):
        """bottom of each copper layer over the plate; the board is held up against the E half"""
        a, o = s.c["window_h"] + s.spacer - .03, []
        for i, t in enumerate(s.cu): o.append(a - t); a -= t + (s.spec["dielectric"][i] if i < len(s.cu) - 1 else 0)
        return dict(zip(s.LAYERS, o))

    def tracks(s, q):
        """(x in, x out, y in, y out) of every turn of a section, outermost first; the end turns take the mean of the two ends"""
        if "rings" in q: return q["rings"]
        o = []
        for k in range(q["n"]): a, b = s.level(q, k), s.level(q, k + 1); t = lambda u, d: d * (0 if u else s.slit(q["w"]) / 2); o.append((b[0] + t(k == q["n"] - 1, 1), a[0] - t(k == 0, 1), (b[1] + b[2]) / 2 + t(k == q["n"] - 1, 1), (a[1] + a[2]) / 2 - t(k == 0, 1)))
        return o

    def mur(s):
        """permeability that gives the maker's AL of the closed set; it holds the joints' own air gap"""
        c = s.c; return c["AL_ungapped"] * c["le"] / (.4 * np.pi * c["Ae"]) if "AL_ungapped" in c else 2000.

    def inductance(s, h=None):
        """uH matrix between the electrical windings, from the 3-D field model; parallel layers share the current equally (see window for the real split)"""
        h = h or (.9 if s.quick else .45); key = os.path.join(tempfile.gettempdir(), "wind-%s.npy" % hashlib.sha1(json.dumps([{k: v for k, v in s.spec.items() if k not in ("name", "what")}, s.c, h, "mur2"], sort_keys=True).encode()).hexdigest()[:16])
        if os.path.exists(key): return np.load(key)        # solved before with the same spec, core and grid
        from box3d import inductance
        z = s.z(); ls = [(q, l) for q in s.sec + s.co for l in q["layers"]]; M, _ = inductance(s.c, [(z[l], s.cu[s.LAYERS.index(l)], s.tracks(q)) for q, l in ls], spacer=s.spacer, leg_gap=s.leg_gap, h=h, mur=s.mur())
        W = np.array([[1 / len(q["layers"]) if any(q is t for t in e["sec"]) else 0 for q, l in ls] for e in s.el.values()]); L = W @ M @ W.T * 1e6; np.save(key, L); return L

    def window(s, hc=None):
        hc = hc or (.045 if s.quick else .025)
        from window import mesh
        z = s.z(); lay, st = [], []; al = s.sec + s.co
        for q in al:
            for l in q["layers"]:
                st.append((q, l, list(range(len(lay), len(lay) + q["n"])))); lay += [(z[l], s.cu[s.LAYERS.index(l)], a, b) for a, b, _, _ in s.tracks(q)]
        c = dict(s.c, spacer=s.spacer, gap=s.leg_gap); m, r = mesh(c, lay, 0, 0, hc)
        S = np.zeros((len(st), len(lay))); P = np.zeros((len(st), len(al))); W = np.zeros((len(al), len(s.el)))
        for i, (q, l, k) in enumerate(st): S[i, k] = 1; P[i, [q is x for x in al].index(True)] = 1
        for j, e in enumerate(s.el.values()):
            for i, q in enumerate(al): W[i, j] = any(q is t for t in e["sec"])
        return m, r, S, P, W, st

    def zac(s, w, f):
        """impedance per metre of half window between the electrical windings at f, and how parallel layers split the current of each"""
        from window import admittance
        m, r, S, P, W, st = w; Yc = np.linalg.inv(S @ np.linalg.inv(admittance(m, r, f)) @ S.T); Zs = np.linalg.inv(P.T @ Yc @ P); return W.T @ Zs @ W, Yc @ P @ Zs @ W

    def capacitance(s, er=4.4):
        own = {l: q["w"] for q in s.sec for l in q["layers"]}; u = [l for l in s.LAYERS if l in own]; o = {}
        for a, b in zip(u, u[1:]):
            if own[a] != own[b]: k = "-".join(sorted((own[a], own[b]))); i, j = s.LAYERS.index(a), s.LAYERS.index(b); o[k] = o.get(k, 0) + 8.854e-3 * er * s.copper[a].intersection(s.copper[b]).area / sum(s.spec["dielectric"][i:j])
        return o

    def solve(s, h=None):
        from concurrent.futures import ThreadPoolExecutor
        n = list(s.el); w = s.window(); pool = ThreadPoolExecutor(3); Lj = pool.submit(s.inductance, h); T = np.array([s.turns[k] for k in n], float); Z0, _ = s.zac(w, 1.); fs = [5e4, 1e5, 2e5, 5e5, 1e6, 2e6]; zs = dict(zip(fs, pool.map(lambda f: s.zac(w, f), fs))); L = Lj.result(); R = {k: s.resistance(e["pins"]) * 1e3 for k, e in s.el.items()}
        o = dict(turns=s.turns, Rdc_mohm={k: round(v, 3) for k, v in R.items()}, temp_C=s.temp, L_uH={k: round(L[i, i], 4) for i, k in enumerate(n)}, L_matrix_uH=np.round(L, 5).tolist(), AL_nH=round(float(np.mean(np.diag(L) / T ** 2)) * 1e3, 1))
        o["leakage_rings_only_nH"] = {"seen from %s, %s shorted" % (n[i], n[j]): round((L[i, i] - L[i, j] ** 2 / L[j, j]) * 1e3, 2) for i in range(len(n)) for j in range(len(n)) if i != j}
        o["Rac_over_Rdc_alone"] = {k: {"%g kHz" % (f / 1e3): round(zs[f][0][i, i].real / Z0[i, i].real, 2) for f in fs} for i, k in enumerate(n)}
        if len(n) > 1: o["Rac_over_Rdc_as_transformer"] = {"%s feeding %s" % (n[i], n[j]): {"%g kHz" % (f / 1e3): round(float((zs[f][0][i, i] * T[j] ** 2 - 2 * zs[f][0][i, j] * T[i] * T[j] + zs[f][0][j, j] * T[i] ** 2).real / (Z0[i, i] * T[j] ** 2 + Z0[j, j] * T[i] ** 2).real), 2) for f in fs} for i in range(len(n)) for j in range(len(n)) if i < j}
        st = w[5]; o["share_of_parallel_layers_200kHz"] = {}; Yp = zs[2e5][1]
        for i, k in enumerate(n):                           # balanced ampere-turns between two windings; a part with one winding: that one alone
            for j in ([j for j in range(len(n)) if j != i] if len(n) > 1 else [i]):
                c = np.zeros(len(n)); c[i] = 1
                if j != i: c[j] = -T[i] / T[j]
                x = {l: round(float(abs(Yp[m] @ c)), 2) for m, (q, l, _) in enumerate(st) if len(q["layers"]) > 1 and any(q is t for t in s.el[k]["sec"])}
                if x: o["share_of_parallel_layers_200kHz"][k if i == j else "%s against %s" % (k, n[j])] = x
        o["capacitance_pF"] = {k: round(v, 1) for k, v in s.capacitance().items()}; return o

    def wave(s, p, L):
        """currents and volts of a converter at one point, from its few numbers and the solved inductance"""
        n = list(s.el); k = p["topology"]; f = p["f"]; T = 1 / f; e = .002; t = s.turns; P = p.get("pri", next((x for x in n if s.el[x]["w"] not in s.host.values()))); i = n.index(P); Lm = L[i, i] * 1e-6; N = t[P]; Io = p["iout"]; Vo = p["vout"]; r = p.get("ripple", .25) * Io / 2; info = {}
        S = p.get("sec") or [x for x in n if x != P and s.el[x]["w"] == s.el[next(y for y in n if y != P and s.el[y]["w"] not in s.host.values())]["w"]] if len(n) > 1 and k not in ("buck", "boost") else []; S = [S] if isinstance(S, str) else S
        for x in [P] + S:
            if x not in n: raise Bad("no winding %s; there are %s" % (x, ", ".join(n)))
        if k in ("buck", "boost"):
            D = Vo / p["vin"] if k == "buck" else 1 - p["vin"] / Vo; a, b = (p["vin"] - Vo, -Vo) if k == "buck" else (p["vin"], p["vin"] - Vo); I = Io if k == "buck" else Io / (1 - D); d = a * D * T / Lm / 2; info = dict(D=D, ripple_App=2 * d, I_pk=I + d); c = {P: [[0, I - d], [D, I + d]]}; v = [[0, a], [D - 1e-6, a], [D, b], [1 - 1e-6, b]]
        elif k == "flyback":
            q = N / t[S[0]]; D = q * Vo / (p["vin"] + q * Vo); d = p["vin"] * D * T / Lm / 2; B, ib = p.get("bias", [None, 0]); ib /= 1 - D; tb = t[B] if B else 0; m = (Io * t[S[0]] / (1 - D) + ib * tb) / N; g = lambda x: (x * N - ib * tb) / t[S[0]]; info = dict(D=D, I_valley=m - d, I_pk=m + d)
            c = {P: [[0, m - d], [D - e, m + d], [D, 0], [1 - e, 0]], S[0]: [[0, 0], [D - e, 0], [D, g(m + d)], [1 - e, g(m - d)]]}; v = [[0, p["vin"]], [D - 1e-6, p["vin"]], [D, -q * Vo], [1 - 1e-6, -q * Vo]]
            if B: c[B] = [[0, 0], [D - e, 0], [D, ib], [1 - e, ib]]
        elif k == "forward":
            q = N / t[S[0]]; D = q * Vo / p["vin"]; d = p["vin"] * D * T / Lm / 2; info = dict(D=D, I_mag_pk=d, I_pk=(Io + r) / q + d); b = -p["vin"] * D / (1 - D)
            c = {P: [[0, (Io - r) / q - d], [D - e, (Io + r) / q + d], [D, d], [1 - e, -d]], S[0]: [[0, -(Io - r)], [D - e, -(Io + r)], [D, 0], [1 - e, 0]]}; v = [[0, p["vin"]], [D - 1e-6, p["vin"]], [D, b], [1 - 1e-6, b]]
            if "bias" in p: B, ib = p["bias"]; x = ib * t[B] / N; c[B] = [[0, -ib], [D - e, -ib], [D, 0], [1 - e, 0]]; c[P][0][1] += x; c[P][1][1] += x      # rectified on-time through a choke
        elif k == "bridge":
            q = N / t[S[0]]; D = q * Vo / p["vin"]; h = D / 2; d = p["vin"] * h * T / Lm / 2; lo, hi = Io - r, Io + r; w = q * d; info = dict(D_total=D, I_mag_pk=d, I_pk=hi / q + d)
            c = {P: [[0, lo / q - d], [h, hi / q + d], [h + e, 0], [.5 - e, 0], [.5, d - lo / q], [.5 + h, -hi / q - d], [.5 + h + e, 0], [1 - e, 0]]}; v = [[0, p["vin"]], [h, p["vin"]], [h + 1e-6, 0], [.5 - 1e-6, 0], [.5, -p["vin"]], [.5 + h, -p["vin"]], [.5 + h + 1e-6, 0], [1 - 1e-6, 0]]
            if len(S) == 2:                                 # both halves share the choke's current, and carry the magnetising current, while the bridge rests
                c[S[0]] = [[0, -lo], [h, -hi], [h + e, (w - hi) / 2], [.5 - e, (w - lo) / 2], [.5, 0], [.5 + h, 0], [.5 + h + e, (-w - hi) / 2], [1 - e, (-w - lo) / 2]]
                c[S[1]] = [[0, 0], [h, 0], [h + e, (hi + w) / 2], [.5 - e, (lo + w) / 2], [.5, lo], [.5 + h, hi], [.5 + h + e, (hi - w) / 2], [1 - e, (lo - w) / 2]]
            else: c[S[0]] = [[0, -lo], [h, -hi], [h + e, w], [.5 - e, w], [.5, lo], [.5 + h, hi], [.5 + h + e, -w], [1 - e, -w]]
        elif k == "llc":
            q = N / t[S[0]]; d = q * Vo * T / 4 / Lm; x = np.arange(200) / 200; y = np.sin(2 * np.pi * x) * np.pi / 2 * Io; m = d * np.where(x < .5, 4 * x - 1, 3 - 4 * x); info = dict(I_mag_pk=d, D_total=1.); z = lambda a: [[float(u), float(b)] for u, b in zip(x, a)]
            c = {P: z(y / q + m)}; c.update({S[0]: z(-np.maximum(y, 0)), S[1]: z(np.maximum(-y, 0))} if len(S) == 2 else {S[0]: z(-y)}); v = [[0, q * Vo], [.5 - 1e-6, q * Vo], [.5, -q * Vo], [1 - 1e-6, -q * Vo]]
        else: raise Bad("topology is buck, boost, flyback, forward, bridge or llc")
        if "bias" in p and k not in ("flyback", "forward"): raise Bad("bias is known for flyback and forward only; give its current by hand")
        lim = {}
        if k in ("buck", "boost", "flyback"): lim = {"ilim_Vs": Lm * p["ilim"]} if "ilim" in p else {}
        elif "ilim" in p: raise Bad("ilim says nothing about flux in a %s, the current is mostly load. Give dmax (largest duty) or vs_max (volt-second limit) instead" % k)
        if "vs_max" in p: lim = {"vs_max": p["vs_max"]}
        elif "dmax" in p: lim = {"one full pulse of dmax": p["vin"] * p["dmax"] * T / (2 if k == "bridge" else 1)}
        info = {a: round(float(b), 3) for a, b in info.items()}
        if not 0 < info.get("D", info.get("D_total", .5)) <= 1: raise Bad("%s: duty comes out as %s: turns ratio cannot make this voltage" % (p.get("name", k), info))
        return dict(name=p.get("name", k), f=f, currents=c, volts={P: v}, info=info, limit={P: lim} if lim else {})

    def crowded(s, I):
        """vias of inside joints that carry too much; I: rms amps per electrical winding"""
        o = []
        for n, v in s.nodes.items():
            i = max([I[k] for k, e in s.el.items() if e["w"] == v["w"]] + [0])
            if v["inside"] and i / len(v["vias"]) > 1.5: o.append("inside joint %s: %.1f A rms through %d vias; raise rules.inner_cols" % (n, i, len(v["vias"])))
        return o

    def loss(s, op, L=None, nh=15, w=None):
        from concurrent.futures import ThreadPoolExecutor
        L = s.inductance() if L is None else L; w = w or s.window()
        if "points" in op: return [s.loss(p, L, nh, w) for p in op["points"]]
        if "topology" in op: op = s.wave(op, L)
        n = list(s.el); f = op["f"]; N = 4096; t = np.arange(N) / N; c = s.c; q = c["loss_fit"]; warn = []
        for k in list(op["currents"]) + list(op.get("volts", {})) + list(op.get("Vs_pp", {})):
            if k not in n: raise Bad("no winding %s; there are %s" % (k, ", ".join(n)))
        I = np.array([np.interp(t, *zip(*op["currents"][k]), period=1.) if k in op["currents"] else 0 * t for k in n]); H = np.fft.rfft(I) / N; H[:, 1:] *= 2
        R = np.array([s.resistance(e["pins"]) for e in s.el.values()]); Z0 = s.zac(w, 1.)[0].real; sc = np.sqrt(R / np.diag(Z0)); pdc = float(np.sum(H[:, 0].real ** 2 * R)); fs = f * np.array([1, 2, 3, 5, 8, nh]); per = np.zeros(len(n))
        with ThreadPoolExecutor(3) as p: Zs = np.array(list(p.map(lambda x: s.zac(w, x)[0].real, fs)))
        for k in range(1, nh + 1):
            Z = np.array([[np.interp((k * f) ** .5, fs ** .5, Zs[:, i, j]) for j in range(len(n))] for i in range(len(n))]) * np.outer(sc, sc); per += .5 * np.real(np.conj(H[:, k]) * (Z @ H[:, k]))
        T = np.array([s.turns[k] for k in n], float); i = int(T.argmax()); B = (L[i] @ I) * 1e-6 / (T[i] * c["Ae"] * 1e-6); dBi = float(np.ptp(B)); Bw = B
        if op.get("volts"):                                 # flux from the volts: right shape and swing
            k, v = next(iter(op["volts"].items())); v = np.interp(t, *zip(*v), period=1.)
            if abs(v.mean()) > .03 * abs(v).max(): warn.append("the volts on %s do not average to zero (%.2f V): duty or voltages are wrong" % (k, v.mean()))
            Bw = np.cumsum(v - v.mean()) / N / f / (s.turns[k] * c["Ae"] * 1e-6); dB = float(np.ptp(Bw))
        elif op.get("Vs_pp"): k, v = next(iter(op["Vs_pp"].items())); dB = v / (s.turns[k] * c["Ae"] * 1e-6); Bw = B * dB / dBi if dBi else B
        else: dB = dBi
        if dB and abs(dBi / dB - 1) > .2: warn.append("flux swing from the currents (%.0f mT) and from the volts (%.0f mT) disagree: check signs, magnetising current and turns" % (dBi * 1e3, dB * 1e3))
        # improved Steinmetz: loss follows dB/dt, so flux that moves in a part of the period costs more than a sine of the same swing
        th = np.arange(N) * 2 * np.pi / N; a, b = q["a"], q["b"]; ki = 1 / ((2 * np.pi) ** a * 2 ** (b - a) * np.mean(abs(np.cos(th)) ** a)); sine = q["kW_m3"] * (f / q["f"]) ** a * (dB / 2 / q["B"]) ** b * c["Ve"] * 1e-6
        slope = abs(np.diff(Bw, append=Bw[:1])) * N if dB else th * 0; shape = float(ki * np.mean(slope ** a) * dB ** (b - a) / (dB / 2) ** b) if dB else 1.; core_w = sine * shape
        Bp = float(abs(B).max()) * c["Ae"] / c["Amin"]; pc = pdc + float(per.sum())
        o = dict(name=op.get("name", ""), f_kHz=f / 1e3, **op.get("info", {}), Irms={k: round(float(np.sqrt(np.mean(I[j] ** 2))), 3) for j, k in enumerate(n)}, copper_W=round(pc, 3), copper_if_all_dc_W=round(float(np.sum(np.mean(I ** 2, 1) * R)), 3), copper_W_by_winding={k: round(float(H[j, 0].real ** 2 * R[j] + per[j]), 3) for j, k in enumerate(n)}, core_W_typ=round(core_w, 3), core_W_limit=round(core_w * q["max_over_typ"], 3), core_shape_factor=round(shape, 2), dB_mTpp=round(dB * 1e3, 1), dB_from_currents_mTpp=round(dBi * 1e3, 1), B_peak_mT=round(Bp * 1e3, 1), B_max_mT_100C=c["Bmax_T"] * 1e3)
        for k, d in op.get("limit", {}).items():
            for m, vs in d.items():
                Bl = vs / (s.turns[k] * c["Amin"] * 1e-6); o["B_at_limit_mT"] = round(float(Bl) * 1e3, 1)
                if Bl > .8 * c["Bmax_T"]: warn.append("%s takes the flux to %.0f mT, over 80 %% of what the ferrite holds at 100 C" % ({"ilim_Vs": "the current limit", "vs_max": "the volt-second limit"}.get(m, m + " from zero flux"), Bl * 1e3))
        warn += s.crowded(o["Irms"])
        o["total_W_typ"], o["total_W_limit"] = round(pc + core_w, 3), round(pc + core_w * q["max_over_typ"], 3); o["warnings"] = warn
        if Bp > .8 * c["Bmax_T"]: warn.append("peak flux is over 80 % of what the ferrite holds at 100 C")
        if o.get("I_valley", 0) < 0: warn.append("primary current goes negative: true only with a synchronous rectifier that stays on")
        return o

    def job(s, part):
        """job file of drawn.py for this part on a finished board, with what it was designed for"""
        L = s.inductance(); return [dict(part=part, core=s.spec["core"], spacer=s.spacer, leg_gap=s.leg_gap, lift=.03, cu=s.cu, dielectric=s.spec["dielectric"], ports={k: list(e["pins"]) for k, e in s.el.items()}, expect={k: dict(turns=s.turns[k], L_uH=round(float(L[i, i]), 4), R_mohm=round(s.resistance(e["pins"]) * 1e3, 3)) for i, (k, e) in enumerate(s.el.items())})]

    def picture(s, png):
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        ws = list(s.spec["windings"]); col = dict(zip(ws, ("#c8702a", "#2f78b4", "#3d9970", "#8a6bb0", "#b0506a"))); nc = min(6, len(s.LAYERS)); nr = -(-len(s.LAYERS) // nc); fig, ax = plt.subplots(nr, nc, figsize=(3.1 * nc, 4.9 * nr), constrained_layout=True, squeeze=False); b = s.outline()
        for a in ax.flat: a.axis("off")
        for a, l in zip(ax.flat, s.LAYERS):
            q = next((q for q in s.sec if l in q["layers"]), None)
            if q: a.fill(*s.copper[l].exterior.xy, color=col[q["w"]])
            if l in s.cocu: a.fill(*s.cocu[l].exterior.xy, color=col[s.host[q["w"]]])
            for z in s.slots: a.fill(*z.exterior.xy, color="#4a4a4a")
            for v in s.nodes.values(): a.plot(*zip(*v["vias"]), "o", ms=2.4, color="w" if l in v["layers"] else "#999", mec="k", mew=.4)
            for k, v in s.pads.items(): r = v["rect"]; a.text((r[0] + r[2]) / 2, r[1] - .6 if r[1] < 0 else r[3] + .6, k, ha="center", va="top" if r[1] < 0 else "bottom", fontsize=9)
            a.set_aspect("equal"); a.set_xlim(b[0], b[2]); a.set_ylim(b[1] - 2.5, b[3] + 2.5); a.set_title("%s: %s" % (l, "%s section %d, %d turn%s" % (q["w"], q["i"] + 1, q["n"], "s"[:q["n"] > 1]) if q else "empty"), fontsize=9)
        fig.savefig(png, dpi=130); plt.close(fig)

    def footprint(s, name):
        q = lambda v: "%.4f" % v; pts = lambda p: " ".join("(xy %s %s)" % (q(x), q(y)) for x, y in list(p.exterior.coords)[:-1]); c = s.c; b = s.outline(); num = {v["node"]: k for k, v in s.pads.items()}; m = 0
        for n in s.nodes:
            if n not in num: m += 1; num[n] = "J%d" % m
        ties = ['"%s"' % ", ".join(num[n] for n in s.nodes if s.nodes[n]["w"] == w) for w in s.spec["windings"]]
        o = ['(footprint "%s" (version 20241229) (generator "tools/planar/wind.py") (layer "F.Cu")' % name, '\t(descr "%s; board copper around %s")' % (s.spec.get("what", ""), ", ".join(p["mpn"] for p in c["parts"])), '\t(tags "planar magnetics PCB winding")',
             '\t(property "Reference" "REF**" (at 0 %s 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))' % q(b[1] - .9), '\t(property "Value" "%s" (at 0 0 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))' % name, '\t(attr exclude_from_pos_files)', "\t(net_tie_pad_groups %s)" % " ".join(ties)]
        for l, p in list(s.copper.items()) + list(s.cocu.items()): o.append('\t(fp_poly (pts %s) (stroke (width 0) (type solid)) (fill solid) (layer "%s"))' % (pts(p.simplify(.002)), l))
        for z in s.slots: o.append('\t(fp_poly (pts %s) (stroke (width 0.05) (type solid)) (fill no) (layer "Edge.Cuts"))' % pts(z.simplify(.003)))
        a, d = c["outer"] / 2, c["depth"] / 2
        for l in ("F.Fab", "B.Fab"): o.append('\t(fp_rect (start %s %s) (end %s %s) (stroke (width 0.1) (type solid)) (fill no) (layer "%s"))' % (q(-a), q(-d), q(a), q(d), l))
        cl = c["cutout"]["clamp_min"]; body = unary_union([box(-s.xe - .3, b[1], s.xe + .3, b[3]), box(-cl[0] / 2 - .5, -d - .9, cl[0] / 2 + .5, d + .9)])
        for x in (-1, 1):
            for y in (-1, 1):
                for l in ("F.SilkS", "B.SilkS"): o.append('\t(fp_line (start %s %s) (end %s %s) (stroke (width 0.15) (type solid)) (layer "%s"))' % (q(x * (a + .5)), q(y * (d + .85)), q(x * (a - .9)), q(y * (d + .85)), l))
        for l in ("F.CrtYd", "B.CrtYd"): o.append('\t(fp_poly (pts %s) (stroke (width 0.05) (type solid)) (fill no) (layer "%s"))' % (pts(body), l))
        for k, v in s.pads.items():
            r = v["rect"]
            for l in v["layers"]: o.append('\t(pad "%s" smd rect (at %s %s) (size %s %s) (layers "%s") (zone_connect 2))' % (k, q((r[0] + r[2]) / 2), q((r[1] + r[3]) / 2), q(r[2] - r[0]), q(r[3] - r[1]), l))
        for n, v in s.nodes.items():
            for x, y in v["vias"]: o.append('\t(pad "%s" thru_hole circle (at %s %s) (size %s %s) (drill %s) (layers "*.Cu") (zone_connect 2))' % (num[n], q(x), q(y), VP, VP, DR))
        for n, v in s.nodes.items():                        # one bar over the vias of an inside joint, so that the rule check sees them joined
            l = next((l for l in ("F.Cu", "B.Cu") if l in v["layers"]), None)
            if v["inside"] and l and len(v["vias"]) > 1: r = unary_union([Point(z).buffer(.1) for z in v["vias"]]).bounds; o.append('\t(pad "%s" smd rect (at %s %s) (size %s %s) (layers "%s") (zone_connect 2))' % (num[n], q((r[0] + r[2]) / 2), q((r[1] + r[3]) / 2), q(r[2] - r[0]), q(r[3] - r[1]), l))
        keep = body.buffer(-.15).difference(unary_union([box(r[0] - .1, r[1] - 2, r[2] + .1, r[3]) if r[1] < 0 else box(r[0] - .1, r[1], r[2] + .1, r[3] + 2) for r in (v["rect"] for v in s.pads.values())])); keep = max(getattr(keep, "geoms", [keep]), key=lambda g: g.area)
        o.append('\t(zone (net 0) (net_name "") (layers "*.Cu") (name "winding") (hatch edge 0.5) (connect_pads (clearance 0)) (min_thickness 0.25)\n\t\t(keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) (footprints not_allowed)) (fill (thermal_gap 0.5) (thermal_bridge_width 0.5))\n\t\t(polygon (pts %s)))' % pts(keep))
        o.append('\t(embedded_fonts no)\n)'); return "\n".join(o) + "\n"

    def heat(s, op, board=(60., 50.), h=13.7, ta=25., core="limit"):
        """temperature with nothing on the board but the windings: no pours to spread the heat, no other parts to add any"""
        from heat3d import run
        l = s.loss(op); l = max(l, key=lambda x: x["total_W_" + core]) if isinstance(l, list) else l; b = s.outline(); X, Y = max(board[0], b[2] - b[0] + 2) / 2, max(board[1], b[3] - b[1] + 2) / 2; ring = lambda p: [list(map(list, p.exterior.coords))]; cy = (b[1] + b[3]) / 2; o = [[[-X, cy - Y], [X, cy - Y], [X, cy + Y], [-X, cy + Y]]] + [list(map(list, z.exterior.coords)) for z in s.slots]
        cu = dict(layers=s.LAYERS, copper={n: ([ring(g[n]) for g in (s.copper, s.cocu) if n in g]) + [ring(box(*v["rect"])) for v in s.pads.values() if n in v["layers"]] for n in s.LAYERS}, holes=[[x, y, DR] for v in s.nodes.values() for x, y in v["vias"]], outline=[o], parts={})
        r, _ = run(cu, dict(core=s.spec["core"], spacer=s.spacer, cu=s.cu, dielectric=s.spec["dielectric"], lift=.03, spots={}, cores=[dict(ref="T1", x=0., y=0., angle=0, spec=s.spec, core_W=l["core_W_" + core], turns=[[*s.el[k]["pins"], v] for k, v in l["copper_W_by_winding"].items() if v > 0])]), h=h, ta=ta); return l, r


LLC = {"name": "T_LLC", "core": "E22/PLT22-3C95", "spacer": .127, "cu": [.07] * 6, "dielectric": [.104, .434, .104, .434, .104], "windings": {
    "P": {"end": "+y", "sections": [{"layers": ["F.Cu"], "turns": 2}, {"layers": ["B.Cu"], "turns": 2}], "pins": ["1", None, "2"]},
    "S": {"end": "-y", "sections": [{"layers": [l], "turns": 1} for l in ("In1.Cu", "In3.Cu", "In2.Cu", "In4.Cu")], "pins": ["3", None, "4", None, "5"]}}}

if __name__ == "__main__":
    A = [a for a in sys.argv[1:] if not a.startswith("--")]; K = dict(a[2:].split("=") for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    if not A or A[0] in ("help", "-h"): print(__doc__); sys.exit()
    Wind.quick = "--quick" in sys.argv
    if A[0] == "coretest":
        c = core(A[1]); W0 = lambda g: Wind(dict(core=A[1], leg_gap=g, cu=[.07, .07], dielectric=[c["window_h"] - .5], windings=dict(P=dict(end="-y", sections=[dict(layers=["F.Cu", "B.Cu"], turns=1)], pins=["1", "2"])))); bad = 0
        for g, al, tol in c["maker_gapped"]: x = W0(g).inductance()[0, 0] * 1e3; bad += abs(x / al - 1) > .1; print("gap %.2f mm: model AL %.0f nH, maker %d +-%d %% (%+.1f %%)" % (g, x, al, tol, 100 * (x / al - 1)), flush=True)
        print("core test:", "FAIL: over 10 % off, look for a misread dimension" if bad else "pass"); sys.exit(bool(bad))
    W = Wind(LLC if A[0] == "selftest" else A[1]); bad, info = W.check()
    if A[0] == "selftest":
        o = W.solve(); r = o["Rdc_mohm"]; print(json.dumps(o, indent=1)); t = [("primary ohms", r["P"], 31.4, .15), ("secondary ohms", r["S.3-4"], 8.8, .15), ("Lp", o["L_uH"]["P"], 7.25, .05), ("leakage", o["leakage_rings_only_nH"]["seen from P, S.3-4 shorted"], 46, .25)]
        for n, a, b, tol in t: ok = abs(a / b - 1) < tol; bad += [] if ok else [n]; print("%-16s %.2f, planarllc's own model %.2f: %s" % (n, a, b, "ok" if ok else "OFF"))
        print("selftest:", "FAIL %s" % bad if bad else "pass"); sys.exit(bool(bad))
    for b in bad[:20]: print("WINDING CHECK:", b)
    if A[0] == "check": print(json.dumps(info, indent=1)); print("electrical windings (first pin is the dot):", ", ".join(W.el)); print("winding check:", "FAIL" if bad else "pass"); sys.exit(bool(bad))
    if A[0] == "picture": W.picture(A[2]); print(A[2]); sys.exit()
    if bad: raise Bad("fix the winding first")
    op = json.load(open(A[2])) if A[0] in ("loss", "heat") else None; out = None
    if A[0] == "footprint": n = os.path.basename(A[2]).replace(".kicad_mod", ""); os.makedirs(os.path.dirname(os.path.abspath(A[2])), exist_ok=True); open(A[2], "w").write(W.footprint(n)); print(A[2], "\nPut this in the board's .kicad_dru, or every inside joint gives false hole clearance errors (T1: this part's reference):\n" + DRU)
    elif A[0] == "job": json.dump(W.job(K.get("part", "T1")), open(A[2], "w"), indent=1); print(A[2])
    elif A[0] == "solve": out = W.solve(); dst = A[2:3]
    elif A[0] == "loss": out = W.loss(op); dst = A[3:4]
    elif A[0] == "heat": l, r = W.heat(op, tuple(float(x) for x in K.get("board", "60x50").split("x")), float(K.get("h", 13.7)), float(K.get("ta", 25)), K.get("core", "limit")); out = dict(loss=l, temperature_C=r); dst = A[3:4]
    else: raise Bad("unknown command " + A[0])
    if out: print(json.dumps(out, indent=1)); [json.dump(out, open(d, "w"), indent=1) for d in dst]

"""nets.py <base dump.json> <placement.json> <outdir> [REF | x0 y0 x1 y1] [--all] [--nopng]
The connections of a placement, before any copper (seconds, no KiCad). Text first, then pictures.

Text (also <outdir>/nets.txt; every connection, uncut: nets_all.txt):
  WORST FIRST   the connections to look at first, over all classes, numbered as in the pictures
  CONNECTIONS   per class, worst first: net(s), from pin > to pin, straight mm between pad centres. A path through
                series resistors, ferrites or filter capacitors is one line with its parts in between and the sum.
                "max" stands only where the design's budgets or the pack's rules give a number
  OVER LIMIT    distance rules (budgets near / decouple / len, pack near / serve_mm) this placement breaks
  CROSSINGS     straight lines of different nets that cross, per schematic block, and per chip edge the order the pins
                leave in against the order their partners sit in along that edge
  FAR PARTS     parts far from every part they share a signal or supply net with
Classes come from the constraints (hot_loops, kelvin, draw, nets.kind), the budgets (diff_pair rules, noise victims),
QUIET_AGG / QUIET_NETS of the pack, and last from the net's name.
The order over classes (WEIGHT below) is a judgement, not a budget: mm x weight, x mm/max when a max is broken,
x 0.35 when a max is met, x 0.6 per end that is a fixed part (a connector does not move).
Pictures: nets.png (whole board), nets_<REF>.png per main chip or power stage; REF or a window: that one only."""
import sys, os, json, re, math, collections, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plib

CLASSES = ["gate drive", "switch node", "hot loop", "sense/Kelvin", "feedback", "analog/quiet", "clock/pair", "data", "supply"]
WEIGHT = dict(zip(CLASSES, [3.0, 2.5, 3.0, 2.5, 3.0, 1.5, 1.2, 0.6, 0.6]))
COLOR = dict(zip(CLASSES, ["#e03131", "#f76707", "#b08900", "#9c36b5", "#d6336c", "#1971c2", "#0c8599", "#5c677d", "#2f9e44"]))
ROWS = dict(zip(CLASSES, [5, 4, 3, 5, 3, 5, 4, 6, 7]))        # lines per class in the short text
QUIET_MV = 50.0        # a noise budget at or under this makes a net quiet (looser ones are logic inputs)
RE_SENSE = r"^I?_?(SNS|SENSE|ISENSE|CS|CSP|CSN|SHUNT)(_?[PNM+-]|_POS|_NEG)?\d?$"
RE_FB = r"^(V?FB[XR]?\d?|COMP|VC)(_|$)"
RE_ANALOG = r"^(A?IN[PN]|AIN|ADC_?(IN|CH|A?VDD|REF|\d)|ADC$|REF|VREF|V?REF[PN]|ISENSE|IMON|NTC|TS\d?|TEMP|SO$|INA)|_?(SNS|MON|SENSE)(_|$)"
RE_CLOCK = r"(^|_)(CLK|S?CLK|SCK|MCLK|XIN|XOUT|XTAL|XI|XO|OSC)(_|\d|$)|^(USB_?)?D[PM+-](_|$)|USB_D|QSPI|SPI_|CAN_?[HL]$"
RE_SUPPLY = r"^[+]?\d+V\d*($|_)|^V(IN|BUS|CC|DD|BAT|SYS|CP|M|OUT)\d?($|_)|^[ADP]VDD|VDD$|VCC$"
SERIES = r"^(R|FB|F|NT|RN)\d"


def dist(p, q): return math.hypot(p["x"] - q["x"], p["y"] - q["y"])
def pn(p): return "%s.%s" % (p["ref"], p["num"])
def last(n): return plib.short_net(n) if "/" in n else n
def uf(v):
    """capacitance in uF from a value text, None when it has none"""
    m = re.match(r"\s*([\d.]+)\s*([pnu\u00b5m])", v or ""); return float(m.group(1)) * {"p": 1e-6, "n": 1e-3, "u": 1.0, "\u00b5": 1.0, "m": 1e3}[m.group(2)] if m else None


def tree(pads):
    """shortest tree over a net's pads; pads of one part are one node"""
    grp = collections.OrderedDict()
    for p in sorted(pads, key=lambda p: (p["ref"], p["num"])): grp.setdefault(p["ref"], []).append(p)
    refs = list(grp); out = []
    if len(refs) < 2: return out
    seen = {refs[0]}; best = {}
    def near(a, b): return min(((dist(p, q), p, q) for p in grp[a] for q in grp[b]), key=lambda t: t[0])
    for r in refs[1:]: best[r] = near(refs[0], r)
    while best:
        r = min(best, key=lambda k: best[k][0]); d, p, q = best.pop(r); out.append((p, q, d)); seen.add(r)
        for k in best:
            c = near(r, k)
            if c[0] < best[k][0]: best[k] = c
    return out


def seg_cross(a, b, c, d):
    def o(p, q, r): return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if max(a[0], b[0]) < min(c[0], d[0]) or max(c[0], d[0]) < min(a[0], b[0]) or max(a[1], b[1]) < min(c[1], d[1]) or max(c[1], d[1]) < min(a[1], b[1]): return False
    return o(a, b, c) * o(a, b, d) < -1e-9 and o(c, d, a) * o(c, d, b) < -1e-9


class Nets:
    def __init__(self, B, budgets):
        self.B = B; con = B.con; R = B.rules; self.con = con; self.bud = budgets
        U = set(B.unplaced()); self.unplaced = U
        self.nets = {n: [p for p in ps if p["ref"] not in U] for n, ps in B.nets().items() if not n.startswith("unconnected-")}
        self.info = {plib.norm_net(k): v for k, v in con.get("nets", {}).items()}
        self.plane = set(R.get("plane_nets", [])) | {n for n in os.environ.get("LAYOUT_SOFTNETS", "GND").split(",") if n}
        self.pads_of = collections.defaultdict(list)
        for ps in self.nets.values():
            for p in ps: self.pads_of[p["ref"]].append(p)
        self.rules = [r for r in budgets.get("rules", []) if isinstance(r, dict)]
        self.classify(); self.trees = {n: tree(ps) for n, ps in self.nets.items() if n not in self.plane}
        self.limits(); self.rows = []
        self.loop_rows(); self.path_rows(); self.kelvin_rows(); self.supply_rows()
        for r in self.rows: r["score"] = self.score(r)
        self.rows.sort(key=lambda r: -r["score"])

    # ---- helpers
    def pins(self, spec):
        """'Q201.G' -> pads (constraints pin_pads, a pad number, else a part's every pad)"""
        if "." not in spec: return self.pads_of.get(spec, [])
        ref, _ = spec.split(".", 1); nums = self.B.pin_pads(spec)
        return [p for p in self.pads_of.get(ref, []) if p["num"] in nums]
    def series(self, ref):
        """the two nets of a two-net series part, neither a plane; None otherwise"""
        if not re.match(SERIES, ref): return None
        ns = sorted({p["net"] for p in self.pads_of.get(ref, [])})
        return ns if len(ns) == 2 and not set(ns) & self.plane else None

    # ---- classes
    def classify(self):
        con, B = self.con, self.B; C = {}; self.hotfets = set(); loops = con.get("hot_loops", {})
        put = lambda n, c: C.setdefault(plib.norm_net(n), c) if n else None
        self.supply = {n for n, v in self.info.items() if v.get("kind") == "power"}
        for h in loops.values():
            for s in h["switch_pins"]:
                r = s.split(".")[0]
                if r[0] == "Q": self.hotfets.add(r)
        for r in sorted(self.hotfets):                    # a gate = a pin of the loop's FET that the loop does not name
            named = {p["num"] for h in loops.values() for s in h["switch_pins"] if s.split(".")[0] == r for p in self.pins(s)}
            loopnets = {p["net"] for p in self.pads_of.get(r, []) if p["num"] in named} | {n for n, v in self.info.items() if v.get("kind") == "switching"}
            for p in self.pads_of.get(r, []):
                if p["num"] not in named and p["net"] not in loopnets and p["net"] not in self.plane and p["net"] not in self.supply: put(p["net"], "gate drive")
        for h in loops.values():                          # nets between two of a loop's parts
            for p in [p for s in h["switch_pins"] for p in self.pins(s)]:
                n = p["net"]
                if n in self.plane or n == plib.norm_net(h["supply"]): continue
                put(n, "switch node" if self.info.get(n, {}).get("kind") == "switching" else "hot loop")
        for k, d in con.get("draw", {}).items():
            for p in self.pads_of.get(d.get("boot") or "", []):
                if p["net"] not in self.plane and p["net"] not in self.supply: put(p["net"], "switch node")
            for p in self.pins("%s.%s" % (k, d["fb"])) if d.get("fb") else []: put(p["net"], "feedback")
        for k in (con.get("kelvin") or {}).values():
            for f in ("pos", "neg"):
                if plib.norm_net(k.get(f)) not in self.plane: put(k.get(f), "sense/Kelvin")
        for r in self.rules:
            if r.get("kind") == "diff_pair":
                for n in r["nets"]:
                    if self.info.get(plib.norm_net(n), {}).get("kind") != "sensitive": put(n, "clock/pair")
        vic = {}
        for n, v in (self.bud.get("noise", {}).get("victims") or {}).items():
            v = v.get("mV") if isinstance(v, dict) else v
            if isinstance(v, (int, float)): vic[plib.norm_net(n)] = v
        agg, quiet = os.environ.get("QUIET_AGG") or "", os.environ.get("QUIET_NETS") or ""
        for n, ps in self.nets.items():
            if n in C or n in self.plane: continue
            b = n.split("/")[-1].upper(); i = self.info.get(n, {})
            if i.get("kind") == "switching": C[n] = "switch node" if i.get("current_a") else "clock/pair"
            elif n in self.supply: C[n] = "supply"
            elif re.search(RE_CLOCK, b): C[n] = "clock/pair"
            elif re.search(RE_FB, b): C[n] = "feedback"
            elif re.search(RE_SENSE, b): C[n] = "sense/Kelvin"
            elif i.get("kind") == "sensitive" or vic.get(n, 1e9) <= QUIET_MV: C[n] = "analog/quiet"
            elif re.search(RE_ANALOG, b): C[n] = "analog/quiet"
            elif re.search(RE_SUPPLY, b): C[n] = "supply"
            elif agg and re.search(agg, n): C[n] = "switch node"
            elif any(p["ref"][0] == "C" and (uf(B.value(p["ref"])) or 0) >= 0.47 and {q["net"] for q in self.pads_of[p["ref"]]} & self.plane for p in ps): C[n] = "supply"      # a regulator's own rail
            else: C[n] = "data"
        # a net behind a series resistor belongs to the path: gate, sense and feedback spread over data / quiet nets
        self.cls = dict(C)
        for want, over in (("gate drive", CLASSES[3:8]), ("feedback", ["data"]), ("sense/Kelvin", ["data"]), ("clock/pair", ["data"]), ("analog/quiet", ["data"])):
            todo = [n for n in C if C[n] == want]
            while todo:
                n = todo.pop()
                for p in self.nets.get(n, []):
                    s = self.series(p["ref"])
                    if not s: continue
                    m = s[0] if s[1] == n else s[1]
                    if self.cls.get(m) in over: self.cls[m] = want; todo.append(m)
        self.quiet = {n for n in self.nets if quiet and re.search(quiet, n)}

    # ---- limits
    def limits(self):
        B = self.B; self.lenmax = {}; self.over = []; self.pairmax = {}
        length = lambda n: sum(d for _, _, d in self.trees.get(n, []))
        for r in self.rules:
            k = r.get("kind")
            lim = r.get("mm_max") if k == "len" else r.get("len_mm_max") if k == "diff_pair" else None
            if lim:
                for n in map(plib.norm_net, r["nets"]):
                    if lim < self.lenmax.get(n, 1e9): self.lenmax[n] = lim
            if k in ("near", "decouple"):
                a = self.pins(r["part"] if k == "near" else r["cap"]); b = self.pins(r["to"] if k == "near" else r["pin"])
                if k == "decouple": a = [p for p in a if p["net"] in {q["net"] for q in b}]
                if not a or not b: continue
                d, p, q = min(((dist(p, q), p, q) for p in a for q in b), key=lambda t: t[0])
                self.pairmax[(p["ref"], q["ref"])] = r["mm_max"]
                if d > r["mm_max"]: self.over.append((d / r["mm_max"], "%s to %s" % (pn(p), pn(q)), d, r["mm_max"], "budget %s%s, pad centres" % (k, ", hard" if r.get("hard") else ""), {p["ref"], q["ref"]}))
        for n, lim in self.lenmax.items():
            d = length(n)
            if d > lim: self.over.append((d / lim, "%s, whole net" % n, d, lim, "budget len", {p["ref"] for p in self.nets[n]}))
        for n in B.rules.get("near", []):
            if n["a"] not in B.fp or n["a"] in self.unplaced: continue
            g = min(((plib.box_gap(B.court(n["a"]), B.court(b)), b) for b in n["b"] if b in B.fp and b not in self.unplaced), default=None)
            if g and g[0] > n["max"]: self.over.append((g[0] / n["max"], "%s to %s" % (n["a"], g[1]), g[0], n["max"], "pack near, body gap", {n["a"], g[1]}))
        sm = B.rules.get("serve_mm", [[1.0, 2.0], [10.0, 4.0], [1e9, 10.0]]); so = B.rules.get("serve_other_mm", 3.0); waive = B.rules.get("waive_serves", {}); near = self.con.get("near_mm", {})
        self.serve = []
        for c, pin in self.con.get("serves", {}).items():
            b = self.pins(pin); nn = {q["net"] for q in b}; a = [p for p in self.pads_of.get(c, []) if p["net"] in nn]
            if not a or not b: continue
            d, p, q = min(((plib.box_gap(p["box"], q["box"]), p, q) for p in a for q in b), key=lambda t: t[0])
            lim = near.get(c)
            if lim is None and c[0] == "C":
                lim = next(v for u, v in sm if (uf(B.value(c)) or 0.1) <= u)
            elif lim is None: lim = so
            if c in waive: lim = None
            self.serve.append((c, p, q, d, lim))
            if lim and d > lim and not any({c, q["ref"]} <= o[5] and "budget" in o[4] for o in self.over):
                self.over.append((d / lim, "%s to %s (%s)" % (pn(p), pn(q), last(p["net"])), d, lim, "pack serve, pad edges", {c, q["ref"]}))
        self.over.sort(key=lambda t: -t[0])

    # ---- rows: dict(cls, nets, chain=[pad, pad, ...] in order, hops=[(p, q, mm)], mm, max)
    def add(self, cls, nets, hops, note="", lim=None, limof=None):
        self.rows.append(dict(cls=cls, nets=nets, hops=hops, mm=sum(h[2] for h in hops), max=lim, of=limof, note=note))
    def loop_rows(self):
        for name, h in self.con.get("hot_loops", {}).items():
            ps = collections.OrderedDict()
            for s in h["switch_pins"]:
                for p in self.pins(s): ps.setdefault(p["ref"], []).append(p)
            sup, ret = plib.norm_net(h["supply"]), plib.norm_net(h["ret"]); best = None
            for c in h["caps"]:
                cp = [p for p in self.pads_of.get(c, []) if p["net"] in (sup, ret)]
                if not cp: continue
                hops, prev, pr = [], cp, None; ok = True
                for r, q in list(ps.items()) + [(c, cp)]:
                    q2 = self.pads_of.get(r, []) if r != c else cp
                    cand = [(dist(a, b), a, b) for a in prev for b in q2 if a["net"] == b["net"] and a["ref"] != b["ref"] and (a["net"] != ret or r == c)
                            and (r == c or a["ref"] != c or a["net"] == sup)]
                    if not cand: ok = False; break
                    d, a, b = min(cand, key=lambda t: t[0]); hops.append((a, b, d)); prev = q2
                if ok and (best is None or sum(x[2] for x in hops) < sum(x[2] for x in best)): best = hops
            if best: self.add("hot loop", [plib.short_net(name)], best, "loop, nearest capacitor")
    def path_rows(self):
        """signal nets joined by series parts; one row per pair of end parts next to each other on the tree"""
        sig = {n for n in self.trees if self.cls[n] != "supply" and len(self.trees[n]) > 0}
        adj = collections.defaultdict(list)
        key = lambda p: (p["ref"], p["num"])
        kel = {plib.norm_net(k.get(f)): {p["net"] for p in self.pads_of.get(k.get("resistor"), [])} for k in (self.con.get("kelvin") or {}).values() for f in ("pos", "neg")}
        def tap(p):      # the far pad of a Kelvin tap's series part: kelvin_rows measures it from the sense resistor itself
            return re.match(SERIES, p["ref"]) and any(p["net"] in rn and p["net"] != n and n in {q["net"] for q in self.pads_of[p["ref"]]} for n, rn in kel.items())
        self.trees_sig = {n: [e for e in self.trees[n] if not (tap(e[0]) or tap(e[1]))] for n in sig}
        for n in sorted(sig):
            for p, q, d in self.trees_sig[n]: adj[key(p)].append((key(q), d, p, q)); adj[key(q)].append((key(p), d, q, p))
        for r in self.pads_of:                             # inside a part: same net 0 mm; a series part's two pads 0 mm
            ps = [p for p in self.pads_of[r] if p["net"] in sig]; s = self.series(r)
            for p, q in itertools.combinations(ps, 2):
                if p["net"] == q["net"] or (s and set(s) <= sig): adj[key(p)].append((key(q), 0.0, None, None)); adj[key(q)].append((key(p), 0.0, None, None))
        big = lambda r: len({p["net"] for p in self.pads_of[r]}) >= 3 or not re.match(r"^(R|C|FB|F|NT|D|L|TP|TH)\d", r)
        used = set(); done = set()
        for k0 in sorted(adj):
            if not big(k0[0]): continue
            stack = [(k0, [], {k0})]; left = 20000           # many parts side by side: enough paths, the rest show as branches
            while stack and left:
                left -= 1
                k, hops, seen = stack.pop()
                if k != k0 and big(k[0]) and hops:
                    if k[0] != k0[0]:
                        sigk = tuple(sorted(tuple(sorted((key(a), key(b)))) for a, b, _ in hops))
                        if sigk not in done: done.add(sigk); used |= set(sigk); self.signal_row(hops)
                    continue
                for k2, d, p, q in adj[k]:
                    if k2 not in seen: stack.append((k2, hops + ([(p, q, d)] if p else []), seen | {k2}))
        for n in sorted(sig):                              # what is left: a part hanging off the path
            for p, q, d in self.trees_sig[n]:
                if tuple(sorted((key(p), key(q)))) not in used: self.signal_row([(p, q, d)], "branch")
    def signal_row(self, hops, note=""):
        nets = list(dict.fromkeys(a["net"] for a, _, _ in hops)); cs = [self.cls[n] for n in nets]
        cls = min(cs, key=CLASSES.index) if any(self.series(a["ref"]) for a, _, _ in hops[1:]) else cs[0]
        if cls in CLASSES[5:7] and any(re.match(r"(SW|S|K|BTN)\d", p["ref"]) for p in (hops[0][0], hops[-1][1])): cls = "data"      # to a push button
        lim = of = None
        for n in nets:                                     # a len budget is per net: shown when it is the tighter one
            if n in self.lenmax and (lim is None or self.lenmax[n] < lim): lim, of = self.lenmax[n], n
        pr = (hops[0][0]["ref"], hops[-1][1]["ref"]); pm = self.pairmax.get(pr) or self.pairmax.get(pr[::-1])
        if len(hops) == 1 and pm: lim, of = pm, None
        self.add(cls, nets, hops, note, lim, of)
    def kelvin_rows(self):
        """from the sense resistor's own pads: the first part of each sense net's path that sits on the resistor's net"""
        for k in (self.con.get("kelvin") or {}).values():
            res = k.get("resistor")
            for f in ("pos", "neg"):
                n = plib.norm_net(k.get(f))
                if n in self.plane or n not in self.trees or any(p["net"] == n for p in self.pads_of.get(res, [])): continue
                for p in self.nets[n]:
                    ns = {q["net"] for q in self.pads_of[p["ref"]]}
                    if not re.match(SERIES, p["ref"]) or len(ns) != 2: continue
                    o = [q for q in self.pads_of[p["ref"]] if q["net"] != n]; src = [q for q in self.pads_of.get(res, []) if q["net"] == o[0]["net"]]
                    if not src: continue
                    d, a, b = min(((dist(a, b), a, b) for a in src for b in o), key=lambda t: t[0])
                    ends = [q for q in self.nets[n] if q["ref"] != p["ref"] and len({x["net"] for x in self.pads_of[q["ref"]]}) > 2]
                    hops = [(a, b, d)]
                    if ends: d2, q = min(((dist(p, q), q) for q in ends), key=lambda t: t[0]); hops.append((p, q, d2))
                    self.add("sense/Kelvin", [n], hops, "from the sense resistor")
    def supply_rows(self):
        sv = {c for c, *_ in self.serve}
        for c, p, q, d, lim in self.serve:
            if self.cls.get(p["net"]) == "supply" and c[0] == "C":
                self.add("supply", [p["net"]], [(p, q, dist(p, q))], "decoupling, pad gap %.1f" % d, None); self.rows[-1].update(gap=d, glim=lim)
        for n in self.trees:
            if self.cls[n] != "supply": continue
            for p, q, d in self.trees[n]:
                if p["ref"] in sv and p["ref"][0] == "C" or q["ref"] in sv and q["ref"][0] == "C": continue
                a = self.info.get(n, {}).get("current_a"); self.add("supply", [n], [(p, q, d)], "%g A net" % a if a else "")
    def score(self, r):
        s = r["mm"] * WEIGHT[r["cls"]]
        if r["note"].startswith("loop"): s = WEIGHT[r["cls"]] * sum(plib.box_gap(a["box"], b["box"]) for a, b, _ in r["hops"])   # a closed loop has no length zero: the gaps only
        m, lim = r["mm"], r["max"]
        if r.get("of"): m = sum(d for _, _, d in self.trees[r["of"]])
        if "gap" in r: m, lim = r["gap"], r["glim"]; s *= 2.0
        if lim: s *= max(1.0, m / lim) if m > lim else 0.35
        if r["note"] == "branch": s *= 0.5                 # a pull-up, test point or divider leg off the path
        for p in (r["hops"][0][0], r["hops"][-1][1]):
            if self.B.fixed(p["ref"]): s *= 0.6
        return s

    # ---- crossings
    def crossings(self):
        S = []
        for n, t in self.trees.items():
            if self.cls[n] == "supply": continue
            for p, q, d in t: S.append((n, p, q))
        comps = self.B.net.get("comps", {}); blk = lambda r: comps.get(r, {}).get("block", "?")
        out = collections.defaultdict(list)
        for (n1, a, b), (n2, c, d) in itertools.combinations(S, 2):
            if n1 == n2 or not seg_cross((a["x"], a["y"]), (b["x"], b["y"]), (c["x"], c["y"]), (d["x"], d["y"])): continue
            bs = {blk(x["ref"]) for x in (a, b, c, d)}
            out[bs.pop() if len(bs) == 1 else "between blocks"].append((n1, n2))
        return out
    def edges(self):
        """per chip side: pins in order, the coordinate of each pin's partner, the pairs out of order, partners behind"""
        # the kind of trouble: swapped pairs need a crossing or a via, a partner behind the chip a way round it
        out = []; link = collections.defaultdict(list)
        for n, t in self.trees.items():
            if self.cls[n] == "supply": continue
            for p, q, d in t: link[(p["ref"], p["num"])].append((d, q)); link[(q["ref"], q["num"])].append((d, p))
        for r in sorted(self.pads_of):
            if len({p["net"] for p in self.pads_of[r]}) < 5: continue
            ps = [p for p in self.pads_of[r] if (r, p["num"]) in link]; c = self.B.court(r)
            by = collections.defaultdict(list)
            for p, s in zip(ps, plib.pad_side(self.B, r, ps)):
                if s != "C": by[s].append((p, min(link[(r, p["num"])], key=lambda t: t[0])[1]))
            for s, L in by.items():
                ax = "x" if s in "NS" else "y"; L.sort(key=lambda t: t[0][ax]); bad = []
                beh = [p["net"] for p, q in L if {"N": q["y"] > c[3], "S": q["y"] < c[1], "W": q["x"] > c[2], "E": q["x"] < c[0]}[s]]
                front = [(p, q) for p, q in L if p["net"] not in beh]
                for (p, q), (p2, q2) in itertools.combinations(front, 2):
                    if p["net"] != p2["net"] and p2[ax] - p[ax] > 0.05 and q[ax] - q2[ax] > 0.3: bad.append((p["net"], p2["net"]))
                if len(L) > 1: out.append(dict(ref=r, side=s, pins=[p["net"] for p, _ in L], partners=[p["net"] for p, q in sorted(front, key=lambda t: t[1][ax])], bad=bad, behind=beh))
        return sorted(out, key=lambda e: -(len(e["bad"]) + len(e["behind"])))
    def far(self):
        out = []
        for r in self.pads_of:
            if self.B.fixed(r): continue
            best = None
            for p in self.pads_of[r]:
                if p["net"] in self.plane: continue
                for q in self.nets[p["net"]]:
                    if q["ref"] != r:
                        d = plib.box_gap(p["box"], q["box"])
                        if best is None or d < best[0]: best = (d, q, p["net"])
            if best: out.append((best[0], r, best[1], best[2]))
        return sorted(out, key=lambda t: -t[0])


def chain(r):
    """pins in order: U201.17 > R212 > Q203.4 (a part passed through is named without its pads)"""
    h = r["hops"]; s = [pn(h[0][0])]
    for i, (a, b, d) in enumerate(h): s.append(b["ref"] if i + 1 < len(h) else pn(b))
    return " > ".join(s)
def names(r): return "+".join(last(n) for n in r["nets"])
def lim_txt(N, r):
    if "gap" in r and r["glim"]: return "gap %.1f, max %g%s" % (r["gap"], r["glim"], " OVER" if r["gap"] > r["glim"] else "")
    if not r["max"]: return ""
    if r["of"]:
        L = sum(d for _, _, d in N.trees[r["of"]]); t = " OVER" if L > r["max"] else ""
        return "max %g%s%s" % (r["max"], "" if r["nets"] == [r["of"]] and abs(L - r["mm"]) < 0.05 else " (net %s %.1f)" % (last(r["of"]), L), t)
    return "max %g%s" % (r["max"], " OVER" if r["mm"] > r["max"] else "")
def line(N, r):
    parts = [("%.1f" % d) for _, _, d in r["hops"]]; note = "" if r["note"].startswith("decoupling") else r["note"]
    fx = [p["ref"] for p in (r["hops"][0][0], r["hops"][-1][1]) if N.B.fixed(p["ref"])]
    t = "; ".join(x for x in ["=" + "+".join(parts) if len(parts) > 1 else "", lim_txt(N, r), note, ("%s fixed" % ",".join(dict.fromkeys(fx))) if fx else ""] if x)
    return "%5.1f  %-22s %-34s %s" % (r["mm"], names(r)[:40], chain(r), t)


def edge_txt(e, cut):
    o = ["%s %s: pins %s" % (e["ref"], e["side"], cut(e["pins"]))]
    if e["bad"]: o.append("partners %s | %d swaps" % (cut(e["partners"]), len(e["bad"])))
    if e["behind"]: o.append("on the wrong side of the chip: " + (cut(e["behind"]) if len(e["behind"]) < len(e["pins"]) else "every partner"))
    return " | ".join(o)


def shortlist(N, k):
    """top rows, at most two of one kind of trouble (same end parts)"""
    out = []; seen = collections.Counter()
    for r in N.rows:
        e = tuple(sorted((r["hops"][0][0]["ref"], r["hops"][-1][1]["ref"])))
        if seen[e] >= 2: continue
        seen[e] += 1; out.append(r)
        if len(out) == k: break
    return out


def text(N, top, full=False):
    B = N.B; o = []; w = o.append
    w("# nets: straight mm between pad centres, before copper. plane nets (%s) left out. %d connections" % (", ".join(sorted(N.plane)), len(N.rows)))
    if N.unplaced: w("# %d parts are not placed yet and left out" % len(N.unplaced))
    w("WORST FIRST over all classes (order = mm x class weight, a judgement; numbers as in the pictures)")
    for i, r in enumerate(top): w("%2d %-12s %s" % (i + 1, r["cls"], line(N, r).rstrip()))
    w("CONNECTIONS by class: mm, net, from > to")
    for c in CLASSES:
        L = [r for r in N.rows if r["cls"] == c]
        if not L: continue
        rest = [r for r in L if not any(r is t for t in top)]; k = len(rest) if full else ROWS[c]
        if not full: rest = [r for r in rest if r["mm"] >= 3.0 or r["cls"] == "hot loop" or "OVER" in lim_txt(N, r)]
        w("[%s] %d, longest %.1f mm%s" % (c, len(L), max(r["mm"] for r in L), "" if full or len(L) <= k else "; the first %d not listed above" % min(k, len(rest))))
        for r in rest[:k]: w(" " + line(N, r).rstrip())
    if N.over:
        k = len(N.over) if full else 8
        w("OVER LIMIT: %d distances over the design's or pack's own number%s" % (len(N.over), "" if len(N.over) <= k else ", worst %d" % k))
        for ra, what, d, lim, why, _ in N.over[:k]: w("  x%.1f  %-34s %.1f mm, max %g (%s)" % (ra, what, d, lim, why))
    cr = N.crossings(); w("CROSSINGS of straight lines (signal nets): %d" % sum(map(len, cr.values())))
    for b, L in sorted(cr.items(), key=lambda kv: -len(kv[1])):
        cnt = collections.Counter(n for p in L for n in p); pairs = list(dict.fromkeys("%sx%s" % (last(a), last(c)) for a, c in L))
        w("  %-22s %2d  most: %s | %s%s" % (b[:22], len(L), ", ".join("%s %d" % (last(n), k) for n, k in cnt.most_common(3)), " ".join(pairs[:None if full else 5]), "" if full or len(pairs) <= 5 else " ..."))
    E = [e for e in N.edges() if e["bad"] or e["behind"]]; k = len(E) if full else 6
    w("CHIP EDGES out of order: %d (pins and partners read W to E on N/S sides, N to S on E/W sides)%s" % (len(E), "" if len(E) <= k else ", worst %d" % k))
    for e in E[:k]:
        cut = lambda L: " ".join(map(last, L[:14])) + (" ..." if len(L) > 14 else "")
        w("  " + edge_txt(e, cut))
    F = [f for f in N.far() if f[0] > 4.0]; k = len(F) if full else 6
    w("FAR PARTS: %d parts more than 4 mm (pad gap) from every part they connect to%s" % (len(F), "" if len(F) <= k else ", worst %d" % k))
    for d, r, q, n in F[:k]: w("  %-6s %-14s %.1f mm from its nearest partner %s (%s)" % (r, B.value(r)[:14], d, pn(q), last(n)))
    return "\n".join(o) + "\n"


# ---- pictures (PIL: a picture of 1500 px in a fraction of a second)
W_PX = 1500; SS = 2
def font(px, bold=False):
    from PIL import ImageFont
    import matplotlib
    return ImageFont.truetype(os.path.join(matplotlib.get_data_path(), "fonts/ttf/DejaVuSans%s.ttf" % ("-Bold" if bold else "")), int(px * SS))


def draw(N, out, win, top, title):
    from PIL import Image, ImageDraw
    B = N.B; X0, Y0, X1, Y1 = win; HEAD = 92
    k = min(W_PX / (X1 - X0), 1400.0 / (Y1 - Y0)); w, h = max(int((X1 - X0) * k), 900), int((Y1 - Y0) * k) + HEAD
    im = Image.new("RGB", (w * SS, h * SS), "white"); D = ImageDraw.Draw(im)
    X = lambda x: (x - X0) * k * SS; Y = lambda y: ((y - Y0) * k + HEAD) * SS
    inwin = lambda b: plib.box_gap(b, win) == 0
    step = 5 if X1 - X0 > 25 else 1; f_ax = font(12)
    for v in range(math.ceil(X0 / step) * step, int(X1) + 1, step):
        D.line([X(v), Y(Y0), X(v), Y(Y1)], fill="#eef0f2", width=SS)
        if (v // step) % 2 == 0: D.text((X(v) + 3, Y(Y1) - 15 * SS), str(v), font=f_ax, fill="#868e96")
    for v in range(math.ceil(Y0 / step) * step, int(Y1) + 1, step):
        D.line([X(X0), Y(v), X(X1), Y(v)], fill="#eef0f2", width=SS)
        if (v // step) % 2 == 0: D.text((3, Y(v) + 2), str(v), font=f_ax, fill="#868e96")
    for ring in B.outline: D.line([(X(x), Y(y)) for x, y in ring + [ring[0]]], fill="black", width=2 * SS)
    refs = [r for r in B.fp if r not in N.unplaced and inwin(B.court(r))]
    light = lambda c, t: tuple(int(int(c[i:i + 2], 16) * t + 255 * (1 - t)) for i in (1, 3, 5))
    hotrefs = {p["ref"] for r in top for a, b, _ in r["hops"] for p in (a, b)}
    for r in refs:
        c = B.court(r); D.rectangle([X(c[0]), Y(c[1]), X(c[2]), Y(c[3])], fill="#f8f9fa", outline="#495057" if r in hotrefs else "#adb5bd", width=(2 if r in hotrefs else 1) * SS)
        for p in B.pads(r):
            b = p["box"]; n = p["net"]; col = "#dee2e6" if not n else "#ced4da" if n in N.plane else light(COLOR[N.cls.get(n, "data")], 0.55)
            D.rectangle([X(b[0]), Y(b[1]), X(b[2]), Y(b[3])], fill=col)
            if n in N.plane: x, y, q = X(p["x"]), Y(p["y"]), 2.2 * SS; D.ellipse([x - q, y - q, x + q, y + q], fill="#343a40")
        if len(B.fp[r]["pads"]) >= 3 or r[0] in "DQL":       # pin 1: a triangle outside the pad's nearest courtyard corner
            p1 = next((p for p in B.pads(r) if p["num"] in ("1", "A1")), None)
            if p1:
                x, y, q = X(p1["box"][0]), Y(p1["box"][1]), 5 * SS; D.polygon([(x - q, y - q), (x + q, y - q), (x - q, y + q)], fill="black")
    topk = {id(r): i + 1 for i, r in enumerate(top)}
    for r in sorted(N.rows, key=lambda r: r["score"]):
        if id(r) in topk: continue
        for a, b, d in r["hops"]:
            if d > 0.3: D.line([X(a["x"]), Y(a["y"]), X(b["x"]), Y(b["y"])], fill=light(COLOR[r["cls"]], 0.75), width=int(1.3 * SS))
    for r in reversed(top):
        for a, b, d in r["hops"]:
            L = [X(a["x"]), Y(a["y"]), X(b["x"]), Y(b["y"])]; D.line(L, fill="white", width=7 * SS); D.line(L, fill=COLOR[r["cls"]], width=4 * SS)
            for x, y in (L[:2], L[2:]): D.ellipse([x - 4 * SS, y - 4 * SS, x + 4 * SS, y + 4 * SS], fill=COLOR[r["cls"]])
    boxes = []
    def label(x, y, s, f, fill, bg=None, tries=((0, 0),), force=True, edge=None):
        tb = D.textbbox((0, 0), s, font=f); tw, th = tb[2] - tb[0], tb[3] - tb[1]; pad = 2 * SS
        for dx, dy in tries:
            cx, cy = x + dx * SS, y + dy * SS; bb = [cx - tw / 2 - pad, cy - th / 2 - pad, cx + tw / 2 + pad, cy + th / 2 + pad]
            if bb[0] < 0 or bb[1] < Y(Y0) or bb[2] > w * SS or bb[3] > h * SS: continue
            if not any(plib.box_gap(bb, q) == 0 for q in boxes): break
        else:
            if not force: return False
            cx, cy = min(max(x, tw / 2 + pad), w * SS - tw / 2 - pad), min(max(y, Y(Y0) + th), h * SS - th); bb = [cx - tw / 2 - pad, cy - th / 2 - pad, cx + tw / 2 + pad, cy + th / 2 + pad]
        if bg: D.rectangle(bb, fill=bg, outline=edge, width=SS)
        D.text((cx - tw / 2 - tb[0], cy - th / 2 - tb[1]), s, font=f, fill=fill, **({} if bg else dict(stroke_width=2 * SS, stroke_fill="white"))); boxes.append(bb); return True
    near = [(0, 0)] + [(dx * m, dy * m) for m in (1, 2, 3, 4) for dx, dy in ((0, -18), (0, 18), (34, 0), (-34, 0), (34, -18), (-34, 18), (34, 18), (-34, -18))]
    shown = 0
    for i, r in enumerate(top):                               # number, net, mm on the longest visible hop of the line
        vis = [v for v in (clip((a["x"], a["y"]), (b["x"], b["y"]), win) for a, b, d in r["hops"]) if v and math.dist(*v) > 0.02 * (X1 - X0)]
        if not vis: continue
        p, q = max(vis, key=lambda v: math.dist(*v)); x, y = X((p[0] + q[0]) / 2), Y((p[1] + q[1]) / 2)
        on = [((X(p[0] + (q[0] - p[0]) * t) - x) / SS, (Y(p[1] + (q[1] - p[1]) * t) - y) / SS) for t in (0.5, 0.35, 0.65, 0.22, 0.78, 0.42, 0.58, 0.1, 0.9)]
        label(x, y, "%d  %s  %.1f mm" % (i + 1, names(r)[:26], r["mm"]), font(16, True), "white", COLOR[r["cls"]], on + near, edge="white")
    for r in sorted(refs, key=lambda r: (r not in hotrefs, r[0] not in "UQJLY", r)):
        c = B.court(r); imp = r in hotrefs or r[0] in "UQJLY"
        c = [max(c[0], X0), max(c[1], Y0), min(c[2], X1), min(c[3], Y1)]      # the part's visible piece
        if (c[2] - c[0]) * k < 25 or (c[3] - c[1]) * k < 14: continue
        label(X((c[0] + c[2]) / 2), Y((c[1] + c[3]) / 2), r, font(17 if imp else 13, imp), "black", None, near[:9], force=imp)
    if k > 25:                                                # zoom: net names at the pads of chips and FETs
        for r in refs:
            if len(N.pads_of.get(r, [])) < 4: continue
            c = B.court(r); cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2; done = set()
            for p, s in zip(N.pads_of[r], plib.pad_side(B, r, N.pads_of[r])):
                if p["net"] in N.plane or (p["net"], s) in done: continue
                done.add((p["net"], s)); m = plib.NORM.get(s, (0, 0)); t = last(p["net"])
                off = (len(t) * 4 + 6 + (p["box"][2] - p["box"][0]) / 2 * k) if m[0] else (10 + (p["box"][3] - p["box"][1]) / 2 * k)
                label(X(p["x"]) - m[0] * off * SS, Y(p["y"]) - m[1] * off * SS, t, font(12), COLOR[N.cls.get(p["net"], "data")], None, ((0, 0), (m[0] * 2 * off, m[1] * 2 * off)), force=False)
    D.rectangle([0, 0, w * SS, HEAD * SS], fill="white"); D.text((8 * SS, 6 * SS), title, font=font(19, True), fill="black")
    D.text((8 * SS, 32 * SS), "straight lines pad to pad, before copper; thick + numbered = worst first; black dot = plane net (%s); triangle = pin 1; grid %d mm" % (", ".join(sorted(N.plane)), step), font=font(13), fill="#495057")
    x = 8 * SS; f = font(15, True)
    for c in CLASSES:
        if not any(r["cls"] == c for r in N.rows): continue
        D.rectangle([x, 60 * SS, x + 20 * SS, 78 * SS], fill=COLOR[c]); D.text((x + 25 * SS, 59 * SS), c, font=f, fill="black"); x += D.textlength(c, font=f) + 42 * SS
    im.resize((w, h), Image.LANCZOS).save(out); return out


def clip(p, q, b):
    """the piece of a segment inside a box, or None"""
    t0, t1 = 0.0, 1.0; dx, dy = q[0] - p[0], q[1] - p[1]
    for d, lo, hi in ((dx, b[0] - p[0], b[2] - p[0]), (dy, b[1] - p[1], b[3] - p[1])):
        if abs(d) < 1e-9:
            if lo > 0 or hi < 0: return None
            continue
        u, v = sorted((lo / d, hi / d)); t0, t1 = max(t0, u), min(t1, v)
    return ((p[0] + dx * t0, p[1] + dy * t0), (p[0] + dx * t1, p[1] + dy * t1)) if t0 < t1 else None


def windows(N, top):
    """main chips (8+ non-plane pins, not a connector) and power stages (a hot loop's parts), most top rows first"""
    B = N.B; cand = []
    for name, h in N.con.get("hot_loops", {}).items():
        rs = {s.split(".")[0] for s in h["switch_pins"]} | set(h["caps"][:1]) | {d["inductor"] for k, d in N.con.get("draw", {}).items() if d.get("inductor") and any(s.startswith(k + ".") or s.startswith(str(d.get("switch")) + ".") for s in h["switch_pins"])}
        cand.append((plib.short_net(name).replace(":", "_"), [r for r in rs if r in N.pads_of]))
    for r in N.pads_of:
        if B.fixed(r) or r[0] in "RCLJ" or len({p["net"] for p in N.pads_of[r]} - N.plane) < 8: continue
        cand.append((r, [r]))
    out = []
    for nm, rs in cand:
        if not rs: continue
        cs = [B.court(r) for r in rs]; b = [min(c[0] for c in cs), min(c[1] for c in cs), max(c[2] for c in cs), max(c[3] for c in cs)]
        out.append((nm, zoom(B, b, 6.0 if len(rs) == 1 else 3.0)))
    keep = []
    for nm, b in out:                                       # two windows that mostly show the same become one
        A = lambda q: (q[2] - q[0]) * (q[3] - q[1])
        for i, (n2, c) in enumerate(keep):
            ox, oy = plib.box_overlap(b, c)
            if ox > 0 and oy > 0 and ox * oy > 0.6 * min(A(b), A(c)):
                u = [min(b[0], c[0]), min(b[1], c[1]), max(b[2], c[2]), max(b[3], c[3])]
                keep[i] = (n2 + "+" + nm, u); break
        else: keep.append((nm, b))
    ends = [p for r in top for h in r["hops"] for p in h[:2]]; hits = lambda b: sum(b[0] <= p["x"] <= b[2] and b[1] <= p["y"] <= b[3] for p in ends)
    return sorted(keep, key=lambda t: -hits(t[1]))[:5]
def zoom(B, b, m):
    s = max(b[2] - b[0], b[3] - b[1], 10.0) / 2 + m; cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; s2 = max((b[3] - b[1]) / 2 + m, 0.7 * s)
    return [max(cx - s, B.box[0] - 1), max(cy - s2, B.box[1] - 1), min(cx + s, B.box[2] + 1), min(cy + s2, B.box[3] + 1)]


def main():
    a = [x for x in sys.argv[1:] if not re.match(r"--[a-z]", x)]; opt = {x for x in sys.argv[1:] if re.match(r"--[a-z]", x)}
    if len(a) < 3: sys.exit(__doc__)
    B = plib.Board(a[0], constraints=os.environ.get("BOARD_CONSTRAINTS"), netlist=os.environ.get("BOARD_NETLIST")); B.set(json.load(open(a[1])))
    bf = os.environ.get("BOARD_BUDGETS"); bud = json.load(open(bf)) if bf and os.path.exists(bf) else {}
    N = Nets(B, bud); outd, sel = a[2], a[3:]; tag = os.path.basename(os.path.abspath(outd)); png = "--nopng" not in opt
    top = shortlist(N, 8)
    if len(sel) == 1:                                       # one part: its connections, its edges, its picture
        r = sel[0]
        if r not in N.pads_of: sys.exit("no placed part %s" % r)
        for x in N.rows:
            if any(r in (p["ref"], q["ref"]) for p, q, _ in x["hops"]): print("%-12s %s" % (x["cls"], line(N, x).rstrip()))
        for e in N.edges():
            if e["ref"] == r: print("edge " + edge_txt(e, lambda L: " ".join(map(last, L))))
        for d, q, p, n in N.far():
            if q == r: print("nearest partner %s, %.1f mm pad gap" % (pn(p), d))
        if png: print("picture:", draw(N, "%s/nets_%s.png" % (outd, r), zoom(B, B.court(r), 6.0), top, "%s: %s" % (tag, r)))
        return
    if len(sel) == 4:
        v = [float(x) for x in sel]; win = [min(v[0], v[2]), min(v[1], v[3]), max(v[0], v[2]), max(v[1], v[3])]
        ins = lambda p: win[0] <= p["x"] <= win[2] and win[1] <= p["y"] <= win[3]
        for x in N.rows:
            if any(ins(p) or ins(q) for p, q, _ in x["hops"]): print("%-12s %s" % (x["cls"], line(N, x).rstrip()))
        if png: print("picture:", draw(N, "%s/nets_%s.png" % (outd, "_".join("%g" % x for x in v)), win, top, "%s: window" % tag))
        return
    if sel: sys.exit("give one part, or a window x0 y0 x1 y1")
    t = text(N, top); full = text(N, top, True)
    if png:
        t += "PICTURES (look at them): %s" % draw(N, outd + "/nets.png", [B.box[0] - 1, B.box[1] - 1, B.box[2] + 1, B.box[3] + 1], top, "%s: connections of the whole board" % tag)
        for nm, b in windows(N, top): t += " " + os.path.basename(draw(N, "%s/nets_%s.png" % (outd, nm), b, top, "%s: %s" % (tag, nm)))
        t += "\n"
    open(outd + "/nets.txt", "w").write(t); open(outd + "/nets_all.txt", "w").write(full)
    print(full if "--all" in opt else t, end=""); print("every connection: %s/nets_all.txt" % outd)

if __name__ == "__main__":
    main()

"""plib.py - placement geometry without KiCad: a base dump of the template board + a placement -> courtyards, pads,
nets, checks. Used by eplace.py, pinmap.py, pcheck.py, render.py, yard.py.

Base dump: place/fpdump.py output (or route/edump.py output, or the older floorplan board_dump.json).
Placement: {ref: [x, y, turn] or [x, y, turn, side]} for the moved parts only. x, y = footprint origin (mm); turn
0/90/180/270 RELATIVE to the template orientation; one quarter turn maps a local offset (lx, ly) -> (-ly, lx)
(screen coordinates, y down: 90 = clockwise as drawn). side "F"/"B": a side other than the template's flips the part
(local x mirrored first, then turned), as place/apply.py does in KiCad.
North = smaller y (up in pictures), S = larger y, W = smaller x, E = larger x."""
import json, os, re, math, fnmatch, collections

HERE = os.path.dirname(os.path.abspath(__file__))

def rotq(lx, ly, q):
    for _ in range(q % 4): lx, ly = -ly, lx
    return lx, ly

def box_gap(a, b):
    """edge-to-edge distance of two boxes (0 when they touch or overlap)"""
    dx = max(a[0] - b[2], b[0] - a[2], 0.0); dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return math.hypot(dx, dy)

def box_overlap(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])

def norm_net(n):
    return (n or "").lstrip("/")

def block_short(block):
    """short label of a schematic block for pictures and pin lists: a block of a repeated circuit ending in a number
    gives the initial of the word before it and the number ("USB Port 1" -> "P1", "Channel 2" -> "C2"), any other
    block its first word, at most 8 characters ("Cells and Gauge" -> "Cells", "Power Input" -> "Power")"""
    import re as _re
    w = (block or "").split()
    if not w: return ""
    if len(w) >= 2 and _re.fullmatch(r"\d+", w[-1]): return w[-2][0].upper() + w[-1]
    return w[0][:8]

def short_net(n):
    """'/USB Port 1/VBUS' -> 'P1:VBUS' (block_short of the hierarchy), a flat net unchanged; '' -> 'nc'"""
    n = norm_net(n)
    if not n: return "nc"
    if "/" in n:
        b, rest = n.split("/", 1); return block_short(b) + ":" + rest
    return n

PALETTE = ["#4dabf7", "#69db7c", "#ffd43b", "#f783ac", "#748ffc", "#ff922b", "#38d9a9", "#da77f2", "#a9e34b", "#ffa8a8"]

def load_rules(path=None):
    path = path or os.environ.get("PLACE_RULES")      # the board pack's rules file (env.sh); none: no rules
    return json.load(open(path)) if path and os.path.exists(path) else {}

class Board:
    def __init__(self, dump, rules=None, constraints=None, netlist=None):
        d = json.load(open(dump)) if isinstance(dump, str) else dump
        self.rules = rules if rules is not None else load_rules()
        self.fp = {}
        for f in d["fps"]:
            side = (f.get("layer") or f.get("side") or "F.Cu")[0]
            c = f["court"]
            self.fp[f["ref"]] = dict(x0=f["x"], y0=f["y"], side0=side, value=f.get("value", ""),
                                     court=[c[0] - f["x"], c[1] - f["y"], c[2] - f["x"], c[3] - f["y"]], pads=[])
        for p in d["pads"]:
            f = self.fp.get(p["ref"])
            if f is None: continue
            if "layers" in p: ls = p["layers"]
            elif "shapes" in p: ls = list(p["shapes"].keys())
            else: ls = [f["side0"] + ".Cu"]
            if not ls: continue                       # paste-only aperture
            b = p["box"]
            f["pads"].append(dict(num=str(p["num"]), net=norm_net(p["net"]), lx=p["x"] - f["x0"], ly=p["y"] - f["y0"],
                                  box=[b[0] - f["x0"], b[1] - f["y0"], b[2] - f["x0"], b[3] - f["y0"]],
                                  layers=ls, th=len(ls) > 2, raw=p["net"] or "",
                                  rings={l: [[(q[0] - f["x0"], q[1] - f["y0"]) for q in rec["ring"]] for rec in recs] for l, recs in p["shapes"].items()} if "shapes" in p else {}))
        if d.get("outline"):
            self.outline = [o["ring"] for o in d["outline"]]
        else:
            bx = d["box"]; self.outline = [[(bx[0], bx[1]), (bx[2], bx[1]), (bx[2], bx[3]), (bx[0], bx[3])]]
        xs = [p[0] for r in self.outline for p in r]; ys = [p[1] for r in self.outline for p in r]
        self.box = [min(xs), min(ys), max(xs), max(ys)]
        self.keepouts = []
        for k in d.get("keepouts", []):
            if "box" not in k and k.get("no_footprints") and k.get("poly"):      # router dump: outline rings, no box
                pts = [p for g in k["poly"] for p in g["ring"]]
                k = dict(k, box=[min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)])
            if k.get("no_footprints", True) and "box" in k: self.keepouts.append(k)
        self.P = {r: [f["x0"], f["y0"], 0, f["side0"]] for r, f in self.fp.items()}
        self.moved = set()
        self.con = json.load(open(constraints)) if constraints and os.path.exists(constraints) else {}
        self.net = json.load(open(netlist)) if netlist and os.path.exists(netlist) else {}
        self._poly = None

    # ---- placement in / out
    def set(self, P):
        for r, v in P.items():
            if r.startswith("_") or r not in self.fp: continue
            side = str(v[3])[:1] if len(v) > 3 and v[3] else self.fp[r]["side0"]
            self.P[r] = [float(v[0]), float(v[1]), int(round(float(v[2]))) % 360, side]
            self.moved.add(r)
    def changed(self):
        """placement dict of the parts that differ from the template; 4th element only when the side changed"""
        out = {}
        for r, (x, y, a, s) in self.P.items():
            f = self.fp[r]
            if abs(x - f["x0"]) < 1e-9 and abs(y - f["y0"]) < 1e-9 and a % 360 == 0 and s == f["side0"]: continue
            out[r] = [round(x, 6), round(y, 6), a % 360] + ([s] if s != f["side0"] else [])
        return out
    def side(self, r): return self.P[r][3]
    def layer(self, r): return self.P[r][3] + ".Cu"

    # ---- geometry
    def _xf(self, r, lx, ly):
        x, y, a, s = self.P[r]
        if s != self.fp[r]["side0"]: lx = -lx
        lx, ly = rotq(lx, ly, a // 90)
        return x + lx, y + ly
    def _xbox(self, r, b):
        pts = [self._xf(r, b[i], b[j]) for i in (0, 2) for j in (1, 3)]
        return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
    def court(self, r): return self._xbox(r, self.fp[r]["court"])
    def centre(self, r):
        c = self.court(r); return ((c[0] + c[2]) / 2, (c[1] + c[3]) / 2)
    def pads(self, r):
        flip = self.P[r][3] != self.fp[r]["side0"]; out = []
        for p in self.fp[r]["pads"]:
            x, y = self._xf(r, p["lx"], p["ly"])
            ls = p["layers"]
            if flip and not p["th"]: ls = [("B.Cu" if l == "F.Cu" else "F.Cu" if l == "B.Cu" else l) for l in ls]
            out.append(dict(ref=r, num=p["num"], net=p["net"], x=x, y=y, box=self._xbox(r, p["box"]), layers=ls, th=p["th"], raw=p["raw"]))
        return out
    def pad_polys(self, r):
        """the pads' copper in the order of pads(r): [{layer: shapely shape}], {} for a dump without pad shapes"""
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        flip = self.P[r][3] != self.fp[r]["side0"]; swap = {"F.Cu": "B.Cu", "B.Cu": "F.Cu"}
        return [{(swap.get(l, l) if flip and not p["th"] else l): unary_union([Polygon([self._xf(r, *q) for q in g]).buffer(0) for g in gs])
                 for l, gs in p["rings"].items() if gs} for p in self.fp[r]["pads"]]
    def pad(self, r, num):
        ps = [p for p in self.pads(r) if p["num"] == str(num)]
        if not ps: raise SystemExit("no pad %s.%s" % (r, num))
        return (sum(p["x"] for p in ps) / len(ps), sum(p["y"] for p in ps) / len(ps))
    def nets(self):
        n = collections.defaultdict(list)
        for r in self.fp:
            for p in self.pads(r):
                if p["net"]: n[p["net"]].append(p)
        return n
    def refs(self, spec):
        """'C401,C402' or globs 'C4*' -> list of refs"""
        out = []
        for s in spec.split(","):
            s = s.strip()
            if not s: continue
            if any(c in s for c in "*?["):
                m = sorted(r for r in self.fp if fnmatch.fnmatchcase(r, s))
                if not m: raise SystemExit("no part matches %s" % s)
                out += m
            elif s in self.fp: out.append(s)
            else: raise SystemExit("no part %s" % s)
        return out

    # ---- board knowledge
    def fixed(self, r):
        R = self.rules
        if r in R.get("fixed", []): return True
        m = re.match(r"[A-Z]+", r)
        return bool(m) and m.group() in R.get("fixed_prefix", []) and r[len(m.group()):][:1].isdigit()
    def value(self, r): return self.fp[r]["value"]
    def block(self, r):
        c = self.net.get("comps", {}).get(r)
        return (c["block"] + " / " + c["section"]) if c else "mech"
    def pin_pads(self, pin):
        """'U404.VIN' -> pad numbers (constraints pin_pads, else the name itself as a pad number)"""
        pp = self.con.get("pin_pads", {})
        if pin in pp: return [str(x) for x in pp[pin]]
        return [pin.split(".", 1)[1]]
    def outline_poly(self):
        if self._poly is None:
            try:
                from shapely.geometry import Polygon
                from shapely.ops import unary_union
                self._poly = unary_union([Polygon(r) for r in self.outline])
            except ImportError:
                self._poly = False
        return self._poly
    def off_board(self, r):
        c = self.court(r); P = self.outline_poly()
        if P:
            from shapely.geometry import box
            return not P.buffer(0.01).contains(box(*c))
        b = self.box
        return c[0] < b[0] - 0.01 or c[1] < b[1] - 0.01 or c[2] > b[2] + 0.01 or c[3] > b[3] + 0.01

    def unplaced(self):
        """movable parts whose courtyard is wholly outside the board outline: still parked beside the board"""
        P = self.outline_poly(); out = []
        from shapely.geometry import box
        for r in self.fp:
            if not self.fixed(r) and P and not P.intersects(box(*self.court(r))): out.append(r)
        return sorted(out)

    # ---- checks shared by eplace and pcheck
    def overlaps(self, only_moved=True, tol=0.06):
        """[(a, b, ox, oy)] courtyard boxes on one side overlapping by more than tol both ways (the boxes include the
        0.05 mm courtyard line)"""
        C = {r: self.court(r) for r in self.fp}; rs = sorted(self.fp); out = []
        for i, a in enumerate(rs):
            for b in rs[i + 1:]:
                if only_moved and a not in self.moved and b not in self.moved: continue
                if self.P[a][3] != self.P[b][3]: continue
                ox, oy = box_overlap(C[a], C[b])
                if ox > tol and oy > tol: out.append((a, b, ox, oy))
        return out
    def keepout_hits(self, r):
        c = self.court(r); out = []
        for k in self.keepouts:
            if self.layer(r) not in k.get("layers", []): continue
            ox, oy = box_overlap(c, k["box"])
            if ox > 0.01 and oy > 0.01: out.append(k.get("name", "keep-out"))
        return out

    # ---- room helpers (team D's room.py, as moves)
    def beside(self, r, target, side, gap=0.15, rot=None, pad=None, shift=0.0):
        """Put r on side N/E/S/W of target, courtyards `gap` apart.
        target 'U401.38' (a pad): r's pad on the same net (or pad=<number>) lines up with that pad;
        target 'R441' (a part): r is centred on that part's courtyard on that side.
        rot None tries the four turns and keeps the one whose connecting pad lands nearest the target pad.
        shift slides r along the edge (mm, +x or +y). r keeps its side (F/B)."""
        tr, tn = (target.split(".", 1) + [None])[:2]; T = self.court(tr)
        if tn is not None:
            tx, ty = self.pad(tr, tn); tnet = [p["net"] for p in self.pads(tr) if p["num"] == tn][0]
        else:
            tx, ty = (T[0] + T[2]) / 2, (T[1] + T[3]) / 2; tnet = None
        s = self.P[r][3]; best = None
        for q in ([rot] if rot is not None else [0, 90, 180, 270]):
            self.P[r] = [0.0, 0.0, q % 360, s]; c = self.court(r)
            if tn is not None:
                mine = [p for p in self.pads(r) if (p["num"] == str(pad) if pad is not None else (p["net"] == tnet and tnet))]
                if not mine: raise SystemExit("%s has no pad on net %s; give pad=" % (r, tnet))
                px, py = sum(p["x"] for p in mine) / len(mine), sum(p["y"] for p in mine) / len(mine)
            else:
                px, py = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
            if side == "N": x, y = tx - px + shift, T[1] - gap - c[3]
            elif side == "S": x, y = tx - px + shift, T[3] + gap - c[1]
            elif side == "W": x, y = T[0] - gap - c[2], ty - py + shift
            elif side == "E": x, y = T[2] + gap - c[0], ty - py + shift
            else: raise SystemExit("side must be N, E, S or W, not %s" % side)
            dd = abs(x + px - tx) + abs(y + py - ty)
            if best is None or dd < best[0] - 1e-6: best = (dd, x, y, q)
        self.P[r] = [round(best[1], 4), round(best[2], 4), best[3] % 360, s]; self.moved.add(r)
    def row(self, refs, start, side, gap=0.1, rot=None):
        prev = start
        for r in refs:
            self.beside(r, prev, side, gap=gap, rot=rot if rot is not None else self.P[r][2]); prev = r


NORM = {"N": (0, -1), "S": (0, 1), "W": (-1, 0), "E": (1, 0)}


def corner_tie(p, dx, dy):
    """side of a pad as far along one axis as along the other (within 15 %, dx and dy as shares of the half courtyard: the
    corner pins of a SOT-23-6), from its long axis, which points out of the package; None when there is no tie or no long axis"""
    b = p["box"]; w, h = b[2] - b[0], b[3] - b[1]
    if abs(abs(dx) - abs(dy)) > 0.15 * max(abs(dx), abs(dy)) or max(w, h) < 1.3 * min(w, h): return None
    return ("E" if dx > 0 else "W") if w > h else ("S" if dy > 0 else "N")


def pad_side(B, r, pads):
    """N/E/S/W per pad from its position in the courtyard; C for a centre pad"""
    c = B.court(r); cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2; out = []
    for p in pads:
        dx, dy = p["x"] - cx, p["y"] - cy; hw, hh = (c[2] - c[0]) / 2, (c[3] - c[1]) / 2
        if abs(dx) < 0.35 * hw and abs(dy) < 0.35 * hh: out.append("C"); continue
        t = corner_tie(p, dx / max(hw, 1e-6), dy / max(hh, 1e-6))
        if t: out.append(t); continue
        out.append(("E" if dx > 0 else "W") if abs(dx) / max(hw, 1e-6) > abs(dy) / max(hh, 1e-6) else ("S" if dy > 0 else "N"))
    return out

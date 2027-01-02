"""board.py: a drawing board for KiCad sheets with hand-set coordinates (first used for the 1000 W supply acdc1k).

One unit is 2.54 mm (halves allowed), origin top left, y down; an A3 page is 165 x 117 units. The netlist (out/netlist.json) stays the
truth: value, footprint, order numbers and the kind of each label come from it, and check() compares what the wires join
with it, so a wrong wire is reported by name before KiCad is asked. lint() reports text, parts and wires that overlap.

A page file (designs/<board>/sheets/<page>.py) has TITLE_TEXT and draw(s), and uses:
  s.add(ref, x, y, rot, mirror=, unit=, text=)   symbol origin at x, y; text: where reference and value go (r l t b tb, or (x, y, "l"))
  s.v(ref, x, y1, y2, flip=, c=)                 two-pin part standing between y1 and y2, pin 1 on top (flip: pin 2); wires fill the rest
  s.h(ref, y, x1, x2, flip=, c=)                 the same lying, pin 1 left
  s.w(p, "h", p2, ...)                           wire; a point is (x, y) or "U1.PIN"; between two points "h" / "v" = first leg horizontal / vertical
  s.lab(net, p, side)  s.pwr(net, p)  s.gnd(net, p)  s.txt() s.title() s.note() s.box() s.barrier()
  s.head(tag, "Block|Section" or None, purpose=)   page title, side tag, one or two plain sentences on what the page does
Junctions and no-connect marks are set by the program. How to lay a page out: skills/schematic-drawing/SKILL.md."""
import json, math, os, sys, uuid
sys.path.insert(1, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../spikes/01-blocks-as-code/design"))
import symlib
from sx import find, first, get, val

HERE = os.path.dirname(os.path.abspath(__file__))
U = 2.54
VERSION = "20260306"
FW = json.load(open(os.path.join(HERE, "font_widths.json")))
NS = uuid.UUID("6f1c2b1e-58a5-4c6e-9a59-0d5a1f2b7c11")
LIVE, ISO, USB, GREY = (160, 32, 24), (11, 87, 164), (20, 115, 60), (70, 70, 70)     # one wire colour per isolated side; a board with one ground uses ISO
FIELD, LABEL, GLABEL, NOTE, TITLE = 1.7, 1.6, 1.4, 2.0, 2.8     # text sizes, mm
GROUNDS = {"PGND": "GNDPWR", "GND": "GND", "AGND": "GNDA", "UGND": "GNDD", "PE": "Earth"}      # net: KiCad power symbol; pages.py may add more
PROJECT, COMPANY, HIDE_PIN_NAMES, SINGLE = "board", "", set(), False     # set by draw.py from pages.py

def uid(*k): return str(uuid.uuid5(NS, "|".join(str(x) for x in k)))
def q(s): return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
def dump(n): return q(n[1]) if isinstance(n, tuple) else n if isinstance(n, str) else "(" + " ".join(dump(c) for c in n) + ")"
def tw(s, size): return max(sum(FW.get(c, .9) for c in l) for l in s.split("\n")) * size * 1.04
def mm(v): return round(v * U, 3)
def key(p): return (round(p[0] * 2), round(p[1] * 2))
def col(c): return f"(color {c[0]} {c[1]} {c[2]} 1)" if c else ""

def turn(x, y, rot, mirror):
    """symbol coordinates (y up) to screen offset (y down)"""
    x, y = {0: (x, y), 90: (-y, x), 180: (-x, -y), 270: (y, -x)}[rot % 360]
    return (-x if mirror else x), -y

class Netlist:
    def __init__(self, path):
        d = json.load(open(path)); self.comps, self.nets = d["comps"], d["nets"]
        self.pin = {(r, p): n for n, l in self.nets.items() for r, p in l}
        self.nc = {(r, p) for r, p in d["nc"]}
        self.notes = json.load(open(os.path.join(os.path.dirname(path), "constraints.json"))).get("notes", {})

class Sheet:
    def __init__(self, nl, name, title, side=ISO):
        self.nl, self.name, self.title_text, self.side = nl, name, title, side
        self.uuid, self.libs = uid("sheet", name), {}
        self.syms, self.wires, self.labels, self.graph, self.texts, self.power = {}, [], [], [], [], []
        self.used_notes, self.pins, self.paper, self.bold = [], {}, (420, 297, "A3"), False

    # ---------------------------------------------------------------- parts
    def _lib(self, libid):
        if libid not in self.libs:
            s = symlib.flat(*libid.split(":")); s[1] = ("s", libid)
            if libid in HIDE_PIN_NAMES:              # winding names would sit on the coils
                pn = first(s, "pin_names")
                if pn: s.remove(pn)
                s.insert(2, ["pin_names", ["hide", "yes"]])
            boxes = {}
            def grow(b, x, y): b[0], b[1], b[2], b[3] = min(b[0], x), min(b[1], y), max(b[2], x), max(b[3], y)
            big = len({p["num"] for p in symlib.pins(*libid.split(":")) if not p["hidden"]}) > 6      # room for larger pin names
            for u in find(s, "symbol"):
                unit, style = (int(v) for v in val(u[1]).rsplit("_", 2)[-2:])
                if style > 1: continue
                b = boxes.setdefault(unit, [9e9, 9e9, -9e9, -9e9])
                for g in u[2:]:
                    if not isinstance(g, list): continue
                    if g[0] == "pin":                                   # pin names a little larger than the library's 1.27 mm, on the bigger chips
                        for f in ("name",):
                            e = first(first(first(g, f), "effects"), "font") if first(g, f) and first(first(g, f), "effects") else None
                            sz = first(e, "size") if e else None
                            if big and sz and float(sz[1]) == 1.27: sz[1] = sz[2] = "1.5"
                    for t in ("start", "mid", "end"):
                        p = first(g, t)
                        if p and g[0] in ("rectangle", "arc"): grow(b, float(p[1]), float(p[2]))
                    if g[0] == "polyline": [grow(b, float(p[1]), float(p[2])) for p in find(first(g, "pts"), "xy")]
                    if g[0] == "circle":
                        c, r = first(g, "center"), float(get(g, "radius")); grow(b, float(c[1]) - r, float(c[2]) - r); grow(b, float(c[1]) + r, float(c[2]) + r)
            self.libs[libid] = (dump(s), boxes, symlib.pins(*libid.split(":")))
        return self.libs[libid]

    def add(self, ref, x, y, rot=0, mirror=False, unit=None, text="auto", hide_value=False):
        c = self.nl.comps[ref]; _, boxes, pins = self._lib(c["lib"])
        if unit is None: unit = 1
        assert (ref, unit) not in self.syms, f"{ref} unit {unit} drawn twice on {self.name}"
        b = [boxes[u] for u in (0, unit) if u in boxes and boxes[u][0] < 9e8]
        b = (min(i[0] for i in b), min(i[1] for i in b), max(i[2] for i in b), max(i[3] for i in b)) if b else (0, 0, 0, 0)
        p, r = turn(b[0] / U, b[1] / U, rot, mirror), turn(b[2] / U, b[3] / U, rot, mirror)
        box = (x + min(p[0], r[0]), y + min(p[1], r[1]), x + max(p[0], r[0]), y + max(p[1], r[1]))
        ps = []
        for p in pins:
            if p["unit"] not in (0, unit): continue
            dx, dy = turn(p["x"] / U, p["y"] / U, rot, mirror); at = (x + dx, y + dy)
            self.pins[(ref, p["num"])] = at; self.pins.setdefault((ref, p["name"]), at)
            ex, ey = turn((p["x"] + p["length"] * math.cos(math.radians(p["angle"]))) / U, (p["y"] + p["length"] * math.sin(math.radians(p["angle"]))) / U, rot, mirror)
            ps.append(dict(num=p["num"], drawn=p["drawn"], at=at, end=(x + ex, y + ey), hidden=p["hidden"], type=p["type"]))
        self.syms[(ref, unit)] = dict(ref=ref, unit=unit, x=x, y=y, rot=rot % 360, mirror=mirror, box=box, pins=ps, text=text, hv=hide_value or c["lib"].endswith("TestPoint"), lib=c["lib"],
                                      two=len({p["num"] for p in ps}) == 2 and len(ps) == 2)
        return self

    def _two(self, ref, a, b, flip, text, c, hv, bold=None):
        """a, b: end points on one line; the part sits in the middle (or its centre at c along the line)"""
        vert = a[0] == b[0]; pins = self._lib(self.nl.comps[ref]["lib"])[2]; first_, second = ("2", "1") if flip else ("1", "2")
        pp = {p["num"]: p for p in pins}
        for rot in (0, 90, 180, 270):
            p, r = turn(pp[first_]["x"], pp[first_]["y"], rot, False), turn(pp[second]["x"], pp[second]["y"], rot, False)
            if (abs(p[0]) < .01 and abs(r[0]) < .01 and p[1] < r[1]) if vert else (abs(p[1]) < .01 and abs(r[1]) < .01 and p[0] < r[0]): break
        else: raise ValueError(ref)
        i = 1 if vert else 0; m = c if c is not None else round(a[i] + b[i]) / 2
        if c is None and (a[i] + b[i]) % 1: m = round(a[i] + b[i] + .01) / 2
        x, y = (a[0], m) if vert else (m, a[1])
        self.add(ref, x, y, rot, text=text, hide_value=hv)
        p, r = self.at(f"{ref}.{first_}"), self.at(f"{ref}.{second}")
        if key(p) != key(a): self.w(a, p, bold=bold)
        if key(r) != key(b): self.w(r, b, bold=bold)
        return self
    def v(self, ref, x, y1, y2, flip=False, text="auto", c=None, hide_value=False, bold=None): return self._two(ref, (x, y1), (x, y2), flip, text, c, hide_value, bold)
    def h(self, ref, y, x1, x2, flip=False, text="auto", c=None, hide_value=False, bold=None): return self._two(ref, (x1, y), (x2, y), flip, text, c, hide_value, bold)
    def chain(self, refs, x, y1, y2, flip=(), text="auto"):
        """parts one under the other from y1 to y2, evenly; returns the joints between them"""
        n = len(refs); ys = [round((y1 + (y2 - y1) * i / n) * 2) / 2 for i in range(n + 1)]
        for r, a, b in zip(refs, ys, ys[1:]): self.v(r, x, a, b, flip=r in flip, text=text)
        return [(x, y) for y in ys[1:-1]]

    def at(self, p):
        if not isinstance(p, str): return p
        ref, pin = p.split(".", 1)
        if (ref, pin) not in self.pins: raise KeyError(f"{self.name}: no pin {p}; it has {sorted(k[1] for k in self.pins if k[0] == ref)}")
        return self.pins[(ref, pin)]

    # ---------------------------------------------------------------- wires, labels, power
    def w(self, *path, bold=None, side=None):
        pts, turn_ = [], None
        for p in path:
            if p in ("h", "v"): turn_ = p; continue
            p = self.at(p)
            if pts:
                a = pts[-1]
                if a[0] != p[0] and a[1] != p[1]:
                    if not turn_: raise ValueError(f"{self.name}: wire {path} is neither horizontal nor vertical from {a} to {p}")
                    pts.append((p[0], a[1]) if turn_ == "h" else (a[0], p[1]))
            pts.append(p); turn_ = None
        for a, b in zip(pts, pts[1:]):
            if key(a) != key(b): self.wires.append((a, b, self.bold if bold is None else bold, side or self.side))
        return self
    def lab(self, net, p, side="r", local=None):
        """side: the way the label's text runs from the point. l r u d"""
        self.labels.append(dict(net=net, at=self.at(p), side=side, col=self.side, local=local)); return self
    def pwr(self, net, p, rot=0, up=0):
        p = self.at(p)
        if up: self.w(p, (p[0], p[1] - up)); p = (p[0], p[1] - up)
        self.power.append(dict(net=net, at=p, lib="power:VCC", rot=rot, col=self.side)); return self
    def gnd(self, net, p, down=0, rot=0):
        p = self.at(p)
        if down: self.w(p, (p[0], p[1] + down)); p = (p[0], p[1] + down)
        self.power.append(dict(net=net, at=p, lib="power:" + GROUNDS[net], rot=rot, col=self.side)); return self
    def decouple(self, refs, x, y, top, bottom, pitch=7, h=5):
        """capacitors in a row from a supply to a ground, joined by one rail each"""
        for i, r in enumerate(refs): self.v(r, x + i * pitch, y, y + h, text="r")
        if len(refs) > 1:
            for yy in (y, y + h): self.w((x, yy), (x + (len(refs) - 1) * pitch, yy))
        if top: self.pwr(top, (x, y))
        if bottom: self.gnd(bottom, (x, y + h))
        return self

    # ---------------------------------------------------------------- words and frames
    def txt(self, s, x, y, size=NOTE, color=GREY, just="l", bold=False, italic=False):
        self.texts.append(dict(s=s, x=x, y=y, size=size, color=color, just=just, bold=bold, italic=italic)); return self
    def title(self, s, x, y, color=None): return self.txt(s, x, y, TITLE, color or self.side, bold=True)
    def value(self, s, x, y, just="l"): return self.txt(s, x, y, 1.8, color=(120, 60, 0), just=just, italic=True)
    def note(self, k, x, y, width, lines=None, size=NOTE, swap=None):
        """the notes written in top.py for "Block|Section" (all, or the numbered ones), wrapped to a width; swap: words to change where the drawing differs"""
        n = self.nl.notes[k]; idx = range(len(n)) if lines is None else lines
        out = []
        for i in idx:
            self.used_notes.append((k, i)); cur = ""
            line = n[i]
            for j, k_ in enumerate(swap or {}): line = line.replace(k_, f"\0{j}\0")
            for j, v_ in enumerate((swap or {}).values()): line = line.replace(f"\0{j}\0", v_)
            for wd in line.split():
                if tw(cur + " " + wd, size) > width * U and cur: out.append(cur); cur = wd
                else: cur = (cur + " " + wd).strip()
            out.append(cur)
        self.txt("\n".join(out), x, y, size); return y + len(out) * size * 1.62 / U
    def box(self, x1, y1, x2, y2, color=(150, 150, 150), dash="dash", width=.2, fill=None): self.graph.append(("rect", x1, y1, x2, y2, color, dash, width, fill)); return self
    def line(self, pts, color=GREY, width=.3, dash="solid"): self.graph.append(("poly", pts, color, dash, width)); return self
    def tint(self, x1, y1, x2, y2, color=(238, 244, 253)):
        """a pale field behind the output side (or another side) of a page"""
        self.graph.insert(0, ("rect", x1, y1, x2, y2, color, "solid", -1, color)); return self
    def barrier(self, x, y1, y2, label="", at="t"):
        for d in (-.15, .15): self.line([(x + d, y1), (x + d, y2)], (200, 0, 0), .4, "dash")
        if label: self.txt(label, x + 1 if at == "r" else x, y1 if at == "r" else y1 - 1.6 if at == "t" else y2 + .3, 1.9, (200, 0, 0), "l" if at == "r" else "c", True)
        return self
    def head(self, tag="", k=None, lines=None, swap=None, purpose=None):
        """page heading: title, side tag, and the block's own notes"""
        self.txt(self.title_text, 6, 5.4, 4, (0, 0, 0), bold=True)
        w = tw(self.title_text, 4) / U * 1.06 + 9
        self.txt(tag, w, 5.9, 2.4, self.side, bold=True)
        if purpose: self.para(purpose, 6, 8.4, min(150, self.paper[0] / U - 15))
        elif k: self.note(k, 6, 8.4, 150, lines, 2.0, swap)
        return self
    def para(self, s, x, y, width, size=NOTE):
        """free text wrapped to a width; returns the y below it"""
        out, cur = [], ""
        for wd in s.split():
            if cur and tw(cur + " " + wd, size) > width * U: out.append(cur); cur = wd
            else: cur = (cur + " " + wd).strip()
        self.txt("\n".join(out + [cur]), x, y, size); return y + (len(out) + 1) * size * 1.62 / U

    # ---------------------------------------------------------------- working out
    def _text_box(self, x, y, s, size, just, base="t", bold=False):
        w = tw(s, size) / U * (1.05 if bold else 1); h = ((s.count("\n")) * 1.62 + 1.25) * size / U
        x0 = x if just == "l" else x - w if just == "r" else x - w / 2
        y0 = y if base == "t" else y - h if base == "b" else y - h / 2
        return (x0, y0, x0 + w, y0 + h)

    def _solve_text(self):
        """places for reference and value: the first candidate that touches nothing"""
        lh = FIELD * 1.5 / U
        def cands(s):
            b = s["box"]; mx, my = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; g = .3
            one = s["hv"]; R, V = s["ref"], self.nl.comps[s["ref"]]["value"]
            def pair(x, y, j): return [(R, x, y - lh / 2, j), (V, x, y + lh / 2, j)] if not one else [(R, x, y, j)]
            C = {"r": pair(b[2] + g, my, "l"), "l": pair(b[0] - g, my, "r"),
                 "t": pair(mx, b[1] - g - (lh if not one else lh / 2), "c"), "b": pair(mx, b[3] + g + (lh if not one else lh / 2), "c"),
                 "tl": pair(b[0], b[1] - g - lh, "l"), "tr": pair(b[2], b[1] - g - lh, "r"), "bl": pair(b[0], b[3] + g + lh, "l"), "br": pair(b[2], b[3] + g + lh, "r"),
                 "tb": [(R, mx, b[1] - g - lh / 2, "c")] + ([] if one else [(V, mx, b[3] + g + lh / 2, "c")])}
            vert = s["two"] and abs(s["pins"][0]["at"][0] - s["pins"][1]["at"][0]) < .1
            order = ["r", "l"] if vert else ["tb", "t", "b"] if s["two"] else ["r", "l", "tl", "tr", "t", "b", "bl", "br"] if len(s["pins"]) <= 3 else ["tl", "tr", "bl", "br", "t", "b"]
            t = s["text"]
            if isinstance(t, tuple): return [("own", pair(t[0], t[1], t[2] if len(t) > 2 else "l"))]
            if t != "auto": return [(t, C[t])]
            out = [(o, C[o]) for o in order]
            if vert:
                for d in (-1, 1, -.5, .5, 1.5, -1.5):
                    out += [("r", [(a, x, y + d, j) for a, x, y, j in C["r"]]), ("l", [(a, x, y + d, j) for a, x, y, j in C["l"]])]
            elif s["two"]: out += [("t", [(a, x + d, y, j) for a, x, y, j in C["t"]]) for d in (1, -1, 2, -2)]
            return out
        obst = [(w[0], "wire") for w in [((min(a[0], b[0]) - .1, min(a[1], b[1]) - .1, max(a[0], b[0]) + .1, max(a[1], b[1]) + .1),) for a, b, _, _ in self.wires]]
        obst += [(o, n) for o, n in self._boxes(fields=False)]
        def cost(boxes, own):
            t = 0
            for b in boxes:
                for o, n in obst + placed:
                    if n == own + ":body": continue
                    dx, dy = min(b[2], o[2]) - max(b[0], o[0]), min(b[3], o[3]) - max(b[1], o[1])
                    if dx > 0 and dy > 0: t += 1 + dx * dy
            return t
        placed = []
        for s in sorted(self.syms.values(), key=lambda s: (s["text"] == "auto", not s["two"])):
            best = None
            for name, c in cands(s):
                bx = [self._text_box(x, y, t, FIELD, j, "m") for t, x, y, j in c]; k = cost(bx, f"{s['ref']}.{s['unit']}")
                if best is None or k < best[0] - .01: best = (k, name, c, bx)
                if k == 0: break
            s["fields"] = best[2]; placed += [(b, f"{s['ref']}.{s['unit']}:text") for b in best[3]]
        self._placed = placed

    def _boxes(self, fields=True):
        """everything with an extent, for the overlap test"""
        out = []
        for s in self.syms.values():
            n = f"{s['ref']}.{s['unit']}"; out.append((s["box"], n + ":body"))
            for p in s["pins"]:
                if p["hidden"]: continue
                (a, b), (c, d) = p["at"], p["end"]; up = 0 if s["two"] else .55
                out.append(((min(a, c) - (up if a == c else 0), min(b, d) - (up if b == d else 0), max(a, c), max(b, d)), n + ":body"))
        for l in self.labels: out.append((self._label_box(l), f"label {l['net']}"))
        for p in self.power: out += [(b, f"power {p['net']}") for b in self._power_boxes(p)]
        for t in self.texts: out.append((self._text_box(t["x"], t["y"], t["s"], t["size"], t["just"], bold=t["bold"]), "text '" + t["s"][:25].replace("\n", " ") + "'"))
        return out + (self._placed if fields else [])

    def _is_global(self, l):
        if l["local"]: return False
        return any(r not in self.parts for r, _ in self.nl.nets[l["net"]]) or l["net"] in {p["net"] for p in self.power}
    def _label_size(self, l, g):
        """a little smaller where labels or wires run one grid step apart"""
        x, y = l["at"]
        if l["side"] in "lr":
            if g and any(m is not l and m["side"] == l["side"] and abs(m["at"][0] - x) < 4 and 0 < abs(m["at"][1] - y) < 1.2 for m in self.labels): return 1.25
            x0, x1 = (x, x + 4) if l["side"] == "r" else (x - 4, x)
            if not g and any(a[1] == b[1] == y - 1 and min(a[0], b[0]) < x1 and max(a[0], b[0]) > x0 for a, b, *_ in self.wires): return 1.3
        return GLABEL if g else LABEL
    def _label_box(self, l):
        x, y = l["at"]; g = self._is_global(l); z = self._label_size(l, g); w = tw(l["net"], z) / U + (.6 if g else .2); h = z * (2.02 if g else 1.45) / U; up, dn = (h / 2, h / 2) if g else (h, -.05)
        return {"r": (x, y - up, x + w, y + dn), "l": (x - w, y - up, x, y + dn), "u": (x - up, y - w, x + dn, y), "d": (x - up, y, x + dn, y + w)}[l["side"]]
    def _power_boxes(self, p):
        x, y = p["at"]; w = tw(p["net"], 1.5) / U; g = p["lib"] != "power:VCC"
        if g: return [(x - .5, y, x + .5, y + 1.1), (x - w / 2, y + 1.15, x + w / 2, y + 1.85)]
        return [(x - .35, y - 1, x + .35, y), (x - w / 2, y - 1.75, x + w / 2, y - 1.05)]

    def finish(self, parts_elsewhere=()):
        self.parts = {s["ref"] for s in self.syms.values()}
        self._solve_text(); self._junctions(); return self

    def _junctions(self):
        ends, segs = {}, []
        for a, b, *_ in self.wires: segs.append((key(a), key(b)))
        ends = {}
        dirs = lambda a, b: ((b[0] > a[0]) - (b[0] < a[0]), (b[1] > a[1]) - (b[1] < a[1]))
        for a, b in segs: ends.setdefault(a, set()).add(dirs(a, b)); ends.setdefault(b, set()).add(dirs(b, a))
        pins = {}
        for s in self.syms.values():
            for p in s["pins"]: pins.setdefault(key(p["at"]), set()).add((s["ref"], dirs(key(p["at"]), key(p["end"]))))
        for p in self.power: pins.setdefault(key(p["at"]), set()).add((p["net"], (0, -1 if p["lib"] == "power:VCC" else 1)))
        inside = lambda p, a, b: (a[0] == b[0] == p[0] and min(a[1], b[1]) < p[1] < max(a[1], b[1])) or (a[1] == b[1] == p[1] and min(a[0], b[0]) < p[0] < max(a[0], b[0]))
        self.junc = set()
        for p in set(ends) | set(pins):
            thru = [s for s in segs if inside(p, *s)]; n = len(ends.get(p, ())) + len(pins.get(p, ())) + 2 * len({s[0][0] == s[1][0] for s in thru})
            if n >= 3 or (thru and n > 2 * len(thru)): self.junc.add(p)
        self._segs, self._inside = segs, inside

    def check(self):
        """what the drawing joins against the netlist; returns a list of faults in words"""
        par = {}
        def f(x):
            par.setdefault(x, x)
            while par[x] != x: par[x] = par[par[x]]; x = par[x]
            return x
        def j(a, b): par[f(a)] = f(b)
        for a, b in self._segs: j(("p", a), ("p", b))
        for p in self.junc:
            for s in self._segs:
                if self._inside(p, *s): j(("p", p), ("p", s[0]))
        pts, bad = {}, []
        for s in self.syms.values():
            for p in s["pins"]:
                if (s["ref"], p["num"]) in self.nl.nc and (p["type"] == "no_connect" or p["hidden"]): continue
                pts.setdefault(f(("p", key(p["at"]))), dict(pins=[], names=[]))["pins"].append((s["ref"], p["num"]))
        tag = [(l["net"], l["at"], self._is_global(l)) for l in self.labels] + [(p["net"], p["at"], True) for p in self.power]
        for net, at, g in tag:
            k = key(at); on = [s for s in self._segs if self._inside(k, *s)]; root = f(("p", on[0][0] if on else k))
            pts.setdefault(root, dict(pins=[], names=[]))["names"].append((net, g))
        # joining again: labels may have made new roots
        groups = {}
        for r, d in pts.items(): e = groups.setdefault(f(r), dict(pins=[], names=[])); e["pins"] += d["pins"]; e["names"] += d["names"]
        bynet = {}
        for g in groups.values():
            nets = {self.nl.pin.get(p, "NC") for p in g["pins"]} | {n for n, _ in g["names"]}
            desc = " ".join(f"{r}.{p}" for r, p in sorted(set(g["pins"]))[:10])
            if len(nets) > 1: bad.append(f"JOINS {sorted(nets)}: {desc}"); continue
            if not g["pins"]: bad.append(f"label {nets} touches nothing"); continue
            n = nets.pop()
            if n != "NC": bynet.setdefault(n, []).append((g, desc))
            elif len(set(g["pins"])) > 1: bad.append(f"joined but unused: {desc}")
        for n, gs in bynet.items():
            away = any(r not in self.parts for r, _ in self.nl.nets[n])
            for g, desc in gs:
                if away and not any(x for _, x in g["names"]): bad.append(f"net {n} leaves the sheet, no global label on: {desc}")
                elif len(gs) > 1 and not g["names"]: bad.append(f"net {n} is in {len(gs)} pieces, no label on: {desc}")
        for r in self.parts:
            want = {p["unit"] for p in self.libs[self.nl.comps[r]["lib"]][2]} - {0}; have = {u for (x, u) in self.syms if x == r}
            if want - have: bad.append(f"{r}: units {sorted(want - have)} not drawn")
        return bad

    def lint(self):
        """overlaps: text on text, text on parts, parts on parts, wires through parts or text"""
        bx, bad = self._boxes(), []; W, H = self.paper[0] / U, self.paper[1] / U
        for i, (a, n) in enumerate(bx):
            if a[0] < 4.2 or a[1] < 4.2 or a[2] > W - 4.8 or a[3] > H - 4.2: bad.append(f"off the page: {n} at {a[0]:.1f},{a[1]:.1f}")
            if a[2] > W - 48 and a[3] > H - 17: bad.append(f"in the title block: {n}")
            for b, m in bx[i + 1:]:
                if n.split(":")[0] == m.split(":")[0]: continue
                dx, dy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
                if dx > .04 and dy > .04: bad.append(f"overlap: {n} / {m} at {max(a[0], b[0]):.1f},{max(a[1], b[1]):.1f}")
        for a, b, *_ in self.wires:
            x0, y0, x1, y1 = min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])
            for o, n in bx:
                if n.startswith("label") or n.startswith("power"):
                    if n.startswith("label") and self._touch(o, a, b, n): continue
                if n.endswith(":body") and self._own_pin(n[:-5], a, b): continue
                if min(x1, o[2] - .15) - max(x0, o[0] + .15) > (0 if x0 != x1 else -1e-9) - (1e-9) and min(y1, o[3] - .15) - max(y0, o[1] + .15) > -1e-9: bad.append(f"wire {a}-{b} runs through {n}")
        return bad
    def _own_pin(self, n, a, b):
        """a wire that starts on a pin of this part and runs away from it"""
        r, u = n.rsplit(".", 1); s = self.syms[(r, int(u))]; near = lambda p, c, d: abs(p[0] - c) + abs(p[1] - d)
        for p in s["pins"]:
            for m, o in ((a, b), (b, a)):
                if key(p["at"]) == key(m) and near(o, *p["end"]) > near(m, *p["end"]): return True
        return False
    def _touch(self, o, a, b, n):
        for l in self.labels:
            if n == f"label {l['net']}" and self._label_box(l) == o:
                k = key(l["at"]); return k in (key(a), key(b)) or self._inside(k, key(a), key(b))
        return False

    # ---------------------------------------------------------------- KiCad file
    def write(self, path, page, root_uuid):
        o = []; e = lambda size, just, extra="", color=None, bold=False, italic=False: f'(effects (font (size {size} {size}){" (bold yes)" if bold else ""}{" (italic yes)" if italic else ""} {col(color)}) {just}{extra})'
        inst = lambda ref, unit: f'(instances (project {q(PROJECT)} (path {q("/" + self.uuid if SINGLE else "/" + root_uuid + "/" + self.uuid)} (reference {q(ref)}) (unit {unit}))))'
        J = {"l": "(justify left)", "r": "(justify right)", "c": ""}
        for g in self.graph:
            k = uid(self.name, "g", g)
            if g[0] == "rect":
                _, a, b, c, d, cl, dash, wd, fill = g
                o.append(f'(rectangle (start {mm(a)} {mm(b)}) (end {mm(c)} {mm(d)}) (stroke (width {wd}) (type {dash}) {col(cl)}) (fill {"(type color) " + col(fill) if fill else "(type none)"}) (uuid {q(k)}))')
            else:
                _, pts, cl, dash, wd = g
                o.append(f'(polyline (pts {" ".join(f"(xy {mm(x)} {mm(y)})" for x, y in pts)}) (stroke (width {wd}) (type {dash}) {col(cl)}) (fill (type none)) (uuid {q(k)}))')
        for s in self.syms.values():
            c = self.nl.comps[s["ref"]]; fa = 90 if s["rot"] in (90, 270) else 0; flip = (s["rot"] in (90, 180)) != s["mirror"]; pr = []
            pl = {t: (x, y, j) for t, x, y, j in s["fields"][::-1]} if len(s["fields"]) == 1 or s["fields"][0][0] != s["fields"][1][0] else {}
            for name, text, hid in (("Reference", s["ref"], False), ("Value", c["value"], s["hv"])):
                x, y, j = pl.get(text, (s["x"], s["y"], "c")) if not hid else (s["x"], s["y"], "c")
                j = {"l": "r", "r": "l", "c": "c"}[j] if flip else j
                pr.append(f'(property {q(name)} {q(text)} (at {mm(x)} {mm(y)} {fa}) {e(FIELD, J[j], " (hide yes)" if hid else "")})')
            for name, text in [("Footprint", c["footprint"])] + list(c["fields"].items()): pr.append(f'(property {q(name)} {q(text)} (at {mm(s["x"])} {mm(s["y"])} 0) {e(1.27, "", " (hide yes)")})')
            pins = " ".join(f'(pin {q(d)} (uuid {q(uid(self.name, s["ref"], s["unit"], "pin", d))}))' for d in sorted({p["drawn"] for p in s["pins"]}))
            o.append(f'(symbol (lib_id {q(s["lib"])}) (at {mm(s["x"])} {mm(s["y"])} {s["rot"]}){" (mirror y)" if s["mirror"] else ""} (unit {s["unit"]}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
                     f'(uuid {q(uid(self.name, "sym", s["ref"], s["unit"]))}) {" ".join(pr)} {pins} {inst(s["ref"], s["unit"])})')
            for p in s["pins"]:
                if (s["ref"], p["num"]) in self.nl.nc and not p["hidden"] and p["type"] != "no_connect": o.append(f'(no_connect (at {mm(p["at"][0])} {mm(p["at"][1])}) (uuid {q(uid(self.name, "nc", s["ref"], p["num"]))}))')
        for i, p in enumerate(self.power):
            self._lib(p["lib"]); ref = f"#PWR{page:02d}{i + 1:03d}"; x, y = p["at"]; g = p["lib"] != "power:VCC"; ty = y + 1.5 if g else y - 1.4
            o.append(f'(symbol (lib_id {q(p["lib"])}) (at {mm(x)} {mm(y)} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid {q(uid(self.name, "pwr", i))}) '
                     f'(property "Reference" {q(ref)} (at {mm(x)} {mm(y)} 0) {e(1.27, "", " (hide yes)")}) (property "Value" {q(p["net"])} (at {mm(x)} {mm(ty)} 0) {e(1.5, "", "", p["col"])}) '
                     f'(property "Footprint" "" (at {mm(x)} {mm(y)} 0) {e(1.27, "", " (hide yes)")}) (pin "1" (uuid {q(uid(self.name, "pwrpin", i))})) {inst(ref, 1)})')
        for i, (a, b, bold, cl) in enumerate(self.wires):
            o.append(f'(wire (pts (xy {mm(a[0])} {mm(a[1])}) (xy {mm(b[0])} {mm(b[1])})) (stroke (width {.5 if bold else .2}) (type solid) {col(cl)}) (uuid {q(uid(self.name, "w", i))}))')
        for p in sorted(self.junc):
            c = next((c for a, b, _, c in self.wires if p in (key(a), key(b)) or self._inside(p, key(a), key(b))), self.side)
            o.append(f'(junction (at {mm(p[0] / 2)} {mm(p[1] / 2)}) (diameter 1.1) (color {" ".join(map(str, c))} 1) (uuid {q(uid(self.name, "j", p))}))')
        for i, l in enumerate(self.labels):
            a = {"r": 0, "l": 180, "u": 90, "d": 270}[l["side"]]; g = self._is_global(l); x, y = mm(l["at"][0]), mm(l["at"][1]); jh = "left" if a in (0, 90) else "right"
            if g: o.append(f'(global_label {q(l["net"])} (shape passive) (at {x} {y} {a}) {e(self._label_size(l, g), f"(justify {jh})", "", l["col"])} (uuid {q(uid(self.name, "gl", i))}) (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {x} {y} 0) {e(1.27, "", " (hide yes)")}))')
            else: o.append(f'(label {q(l["net"])} (at {x} {y} {a}) {e(self._label_size(l, g), f"(justify {jh} bottom)", "", l["col"])} (uuid {q(uid(self.name, "l", i))}))')
        for i, t in enumerate(self.texts):
            j = {"l": "left ", "r": "right ", "c": ""}[t["just"]]
            o.append(f'(text {q(t["s"])} (exclude_from_sim no) (at {mm(t["x"])} {mm(t["y"])} 0) {e(t["size"], f"(justify {j}top)", "", t["color"], t["bold"], t["italic"])} (uuid {q(uid(self.name, "t", i))}))')
        w, h, name = self.paper
        with open(path, "w") as fh:
            fh.write(f'(kicad_sch (version {VERSION}) (generator "sheets_by_hand") (generator_version "10.0") (uuid {q(self.uuid)}) (paper {q(name)}) (title_block (title {q(self.title_text)}) (company {q(COMPANY)})'
                     f' (comment 1 "Drawn by sheets/{self.name}.py; the circuit itself is in top.py")) (lib_symbols ' + "\n".join(v[0] for v in self.libs.values()) + ")\n" + "\n".join(o) + ("\n(sheet_instances (path \"/\" (page \"1\")))" if SINGLE else "") + "\n(embedded_fonts no))\n")

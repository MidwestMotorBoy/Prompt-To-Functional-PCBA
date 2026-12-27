"""Keep a person's tidy-up of a generated sheet across rebuilds: reconcile the previous sheet with a fresh drawing.

draw.py draws every block from netlist.json as before (the "fresh" sheet). When a previous version of the sheet
exists (DRAW_KEEP, see draw.py), merge() starts from the previous sheet instead and changes only what the code
change needs:

1. Parts are matched by symbol uuid (our uuids are made from sheet, reference and unit), then by reference and
   unit, and must have the same lib_id. A matched part keeps its position, rotation, mirror and field positions;
   field values the code owns (value, footprint, MPN...) are refreshed.
2. Parts that left the code are deleted, and so is the wiring that only served them: wires left with a dead end,
   labels, power symbols and no-connect flags left touching nothing, junctions left with fewer than three branches.
3. The previous wiring is cut into islands (wires, labels, power symbols and junctions joined the way KiCad joins
   them). An island is kept when all its pins are on one net of the code and all its names belong to that net.
   An island whose only problem is a name the code no longer uses (a renamed net) is kept and its labels renamed.
   Any other island (it would short two nets, or puts a pin on the wrong net) is deleted.
4. New parts come from the fresh drawing: each new part, with the wiring that touches only new parts, is moved as
   one group by the offset of the kept part it connects to that sat nearest to it in the fresh drawing, then shifted
   to the nearest free spot. Pins of a group that connect to existing nets get a label (or a ground symbol).
5. Repair: every net whose pins on the sheet are still in more than one piece, or that leaves the sheet without its
   global name, gets a label on its loose pins (or on one pin of each piece). A wire end left on the middle of
   another wire of the same net gets a junction.
6. Verify with our own reduction of the sheet (KiCad 10's rules, measured: wire ends, pins, labels, power pins and
   junctions join where they coincide; labels and junctions also join a wire anywhere along it; a wire end or a pin
   on the middle of a wire does NOT join it). If the result is not the code's connectivity, merge() returns None
   and draw.py falls back to the fresh drawing, saying so loudly.
"""
import math, re
from sx import parse, find, first, get, val

HEAD = {"version", "generator", "generator_version", "uuid", "paper", "title_block", "lib_symbols", "sheet_instances",
        "embedded_fonts"}


def K(v):
    return int(round(float(v) * 100))


def fmt(v):
    v = round(v, 4)
    return str(int(v)) if v == int(v) else str(v)


def top_spans(text, whole=False):
    """[(head, chunk)] for each top-level child of (kicad_sch ...). whole: the text must be one complete form."""
    out, depth, i, start, inq, n = [], 0, 0, None, False, len(text)
    while i < n:
        c = text[i]
        if inq:
            if c == "\\": i += 1
            elif c == '"': inq = False
        elif c == '"': inq = True
        elif c == "(":
            depth += 1
            if depth == 2: start = i
        elif c == ")":
            if depth == 2:
                m = re.match(r"\((\w+)", text[start:start + 40]); out.append((m.group(1), text[start:i + 1]))
            depth -= 1
        i += 1
    if whole and (depth != 0 or inq or not text.lstrip().startswith("(kicad_sch")):
        raise ValueError("the previous sheet is not a complete .kicad_sch file")
    return out


def screen(x, y, a, mirror, px, py):
    """A symbol-space point (y up) of a symbol at (x, y, a) with mirror, on the sheet (y down). Mirror first, then turn."""
    if mirror == "y": px = -px
    if mirror == "x": py = -py
    a = int(a) % 360
    if a == 0: xr, yr = px, py
    elif a == 90: xr, yr = -py, px
    elif a == 180: xr, yr = -px, -py
    else: xr, yr = py, -px
    return x + xr, y - yr


def expand(num):
    if num.startswith("[") and num.endswith("]"):
        out = []
        for tok in num[1:-1].split(","):
            if "-" in tok and all(t.strip().isdigit() for t in tok.split("-")):
                a, b = (int(t) for t in tok.split("-")); out += [str(i) for i in range(a, b + 1)]
            else:
                out.append(tok.strip())
        return out
    return [num]


def lib_info(libnode):
    """name -> {pins: [(unit, [pads], x, y, angle)], geom: [(unit, x, y)]} from a lib_symbols node."""
    out = {}
    for s in find(libnode, "symbol"):
        pins, geom = [], []
        for u in find(s, "symbol"):
            try:
                unit, style = (int(v) for v in val(u[1]).rsplit("_", 2)[-2:])
            except ValueError:
                continue
            if style > 1: continue
            for p in find(u, "pin"):
                at = first(p, "at"); x, y = float(at[1]), float(at[2]); a = int(float(at[3])) if len(at) > 3 else 0
                ln = float(get(p, "length", 0))
                pins.append((unit, expand(get(p, "number")), x, y, a))
                geom.append((unit, x, y)); geom.append((unit, x + ln * math.cos(math.radians(a)), y + ln * math.sin(math.radians(a))))
            for g in u[2:]:
                if not isinstance(g, list): continue
                if g[0] == "rectangle":
                    for k in ("start", "end"):
                        q = first(g, k); geom.append((unit, float(q[1]), float(q[2])))
                elif g[0] in ("polyline", "bezier"):
                    for q in find(first(g, "pts") or [], "xy"): geom.append((unit, float(q[1]), float(q[2])))
                elif g[0] == "arc":
                    for k in ("start", "mid", "end"):
                        q = first(g, k)
                        if q: geom.append((unit, float(q[1]), float(q[2])))
                elif g[0] == "circle":
                    c, r = first(g, "center"), float(get(g, "radius", 0))
                    geom += [(unit, float(c[1]) - r, float(c[2]) - r), (unit, float(c[1]) + r, float(c[2]) + r)]
        out[val(s[1])] = dict(pins=pins, geom=geom)
    return out


class It:
    """One top-level item of a sheet."""
    __slots__ = ("kind", "head", "node", "text", "pins", "pts", "name", "ref", "unit", "lib", "at", "mirror", "uuid", "a", "b", "bbox")

    def __init__(self, head, text, node, libs):
        self.head, self.text, self.node = head, text, node
        self.pins, self.pts, self.name, self.ref, self.bbox = [], [], None, None, None
        self.uuid = get(node, "uuid")
        if head == "symbol":
            self.lib = get(node, "lib_id")
            at = first(node, "at"); self.at = (float(at[1]), float(at[2]), int(float(at[3])) if len(at) > 3 else 0)
            self.mirror = get(node, "mirror")
            self.unit = int(get(node, "unit", 1))
            ref = None
            for p in find(node, "property"):
                if val(p[1]) == "Reference": ref = val(p[2])
            inst = first(node, "instances")
            if inst:
                for pr in find(inst, "project"):
                    for pa in find(pr, "path"):
                        if get(pa, "reference"): ref = get(pa, "reference")
            self.ref = ref
            li = libs.get(self.lib, dict(pins=[], geom=[]))
            x, y, a = self.at
            for (u, pads, px, py, pa) in li["pins"]:
                if u not in (0, self.unit): continue
                sx, sy = screen(x, y, a, self.mirror, px, py)
                ox, oy = screen(0, 0, a, self.mirror, math.cos(math.radians(pa + 180)), math.sin(math.radians(pa + 180)))
                self.pins.append(((K(sx), K(sy)), tuple(pads), (round(ox), round(oy))))
            pts = [screen(x, y, a, self.mirror, gx, gy) for (u, gx, gy) in li["geom"] if u in (0, self.unit)] or [(x, y)]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            self.bbox = [min(xs), min(ys), max(xs), max(ys)]
            for p in find(node, "property"):
                if hidden(p): continue
                fat = first(p, "at")
                if fat: self._grow_text(float(fat[1]), float(fat[2]), len(val(p[2])), int(float(fat[3])) if len(fat) > 3 else 0, p)
            if ref and ref.startswith("#"):
                self.kind = "pwr"
                self.name = ("G", next((val(p[2]) for p in find(node, "property") if val(p[1]) == "Value"), ""))
            else:
                self.kind = "sym"
        elif head == "wire":
            xy = find(first(node, "pts"), "xy")
            self.a, self.b = (K(xy[0][1]), K(xy[0][2])), (K(xy[1][1]), K(xy[1][2]))
            self.pts = [self.a, self.b]
            self.kind = "wire"
            self.bbox = [min(self.a[0], self.b[0]) / 100, min(self.a[1], self.b[1]) / 100, max(self.a[0], self.b[0]) / 100, max(self.a[1], self.b[1]) / 100]
        elif head in ("label", "global_label", "hierarchical_label"):
            at = first(node, "at"); p = (K(at[1]), K(at[2])); ang = int(float(at[3])) if len(at) > 3 else 0
            self.pts = [p]; self.kind = "label"
            self.name = ({"label": "L", "global_label": "G", "hierarchical_label": "H"}[head], val(node[1]))
            L = len(val(node[1])) * 1.0 + (3.0 if head != "label" else 0.6)
            dx, dy = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}.get(ang % 360, (1, 0))
            x, y = p[0] / 100, p[1] / 100
            ex, ey = x + dx * L, y + dy * L
            w = 0.7 if head != "label" else 0.0
            if dx: self.bbox = [min(x, ex), y - 1.4, max(x, ex), y + w + 0.2]
            else: self.bbox = [x - 1.4, min(y, ey), x + w + 0.2, max(y, ey)]
        elif head in ("junction", "no_connect"):
            at = first(node, "at"); p = (K(at[1]), K(at[2])); self.pts = [p]
            self.kind = "junction" if head == "junction" else "nc"
            self.bbox = [p[0] / 100 - 0.6, p[1] / 100 - 0.6, p[0] / 100 + 0.6, p[1] / 100 + 0.6]
        elif head == "text":
            self.kind = "text"
            at = first(node, "at")
            if at:
                sz = 1.27
                ef = first(node, "effects")
                if ef and first(ef, "font") and first(first(ef, "font"), "size"): sz = float(first(first(ef, "font"), "size")[1])
                x, y = float(at[1]), float(at[2]); L = len(val(node[1])) * sz * 0.8
                self.bbox = [x, y - sz * 1.2, x + L, y + 0.2]
        else:
            self.kind = "other"

    def _grow_text(self, x, y, n, ang, p):
        L = n * 1.0
        just = ""
        ef = next((e for e in p[3:] if isinstance(e, list) and e[0] == "effects"), None)
        if ef and first(ef, "justify"): just = " ".join(str(v) for v in first(ef, "justify")[1:])
        vertical = ang in (90, 270)
        if "right" in just: x0, x1 = -L, 0
        elif "left" in just: x0, x1 = 0, L
        else: x0, x1 = -L / 2, L / 2
        if vertical: box = [x - 0.8, y - x1, x + 0.8, y - x0]
        else: box = [x + x0, y - 0.8, x + x1, y + 0.8]
        b = self.bbox
        self.bbox = [min(b[0], box[0]), min(b[1], box[1]), max(b[2], box[2]), max(b[3], box[3])]

    def out(self, D):
        return self.text if self.text is not None else D.dump(self.node)


def hidden(p):
    """A property hidden the way we write it (inside effects) or the way KiCad 10 saves it (a child of the property)."""
    for e in [p] + find(p, "effects"):
        h = first(e, "hide")
        if h is not None and (len(h) < 2 or h[1] != "no"): return True
        if "hide" in e[1:]: return True
    return False


def load(text):
    """(header chunks {head: chunk}, lib_symbols node, items) of a sheet file."""
    spans = top_spans(text, whole=True)
    header, libnode = {}, ["lib_symbols"]
    for h, c in spans:
        if h == "lib_symbols": libnode = parse(c)
        elif h in HEAD: header[h] = c
    libs = lib_info(libnode)
    items = [It(h, c, parse(c), libs) for h, c in spans if h not in HEAD]
    return header, libnode, libs, items


def on_seg(p, a, b):
    """p strictly inside segment a-b."""
    if p == a or p == b: return False
    if (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) != 0: return False
    return min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])


class Net:
    """Connectivity of a set of items by KiCad's rules. Nodes: each item, and each pin of a part symbol."""

    def __init__(self, items):
        self.items = items
        self.parent = {}
        at = {}
        def node(n):
            self.parent.setdefault(n, n); return n
        for i, it in enumerate(items):
            if it.kind == "sym":
                for k, (p, pads, _) in enumerate(it.pins): at.setdefault(p, []).append(node((i, k)))
            elif it.kind == "pwr":
                for k, (p, pads, _) in enumerate(it.pins): at.setdefault(p, []).append(node((i, -1)))
                node((i, -1))
            elif it.kind in ("wire", "label", "junction", "nc"):
                for p in it.pts: at.setdefault(p, []).append(node((i, -1)))
        self.at = at
        for p, ns in at.items():
            for n in ns[1:]: self.union(ns[0], n)
        # labels and junctions join a wire anywhere along it
        wires = [(i, it) for i, it in enumerate(items) if it.kind == "wire"]
        self.wires = wires
        pts_lj = {}
        for i, it in enumerate(items):
            if it.kind in ("label", "junction"): pts_lj.setdefault(it.pts[0], []).append(i)
        for i, w in wires:
            for p, js in self._inside(w, pts_lj):
                for j in js: self.union((i, -1), (j, -1))

    def _inside(self, w, pts):
        a, b = w.a, w.b
        if a[0] == b[0] or a[1] == b[1]:
            lo0, hi0, lo1, hi1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
            return [(p, js) for p, js in pts.items() if lo0 <= p[0] <= hi0 and lo1 <= p[1] <= hi1 and p != a and p != b]
        return [(p, js) for p, js in pts.items() if on_seg(p, a, b)]

    def find(self, n):
        while self.parent[n] != n:
            self.parent[n] = self.parent[self.parent[n]]; n = self.parent[n]
        return n

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb: self.parent[max(ra, rb)] = min(ra, rb)

    def islands(self):
        """root -> dict(items=set of item indices (wiring only), pads=set, names=set, pinpts=[(p, pads, dir, item)], nc=bool)"""
        isl = {}
        for n in self.parent:
            r = self.find(n)
            d = isl.setdefault(r, dict(items=set(), pads=set(), names=set(), pinpts=[], nc=False, nodes=[]))
            d["nodes"].append(n)
            i, k = n; it = self.items[i]
            if it.kind == "sym":
                p, pads, dr = it.pins[k]
                for pd in pads: d["pads"].add((it.ref, pd))
                d["pinpts"].append((p, pads, dr, i))
            else:
                d["items"].add(i)
                if it.name: d["names"].add(it.name)
                if it.kind == "nc": d["nc"] = True
        return isl


def merged(isl):
    """Islands joined by shared names (local labels within the sheet, global names everywhere)."""
    roots = list(isl)
    par = {r: r for r in roots}
    def f(r):
        while par[r] != r: par[r] = par[par[r]]; r = par[r]
        return r
    byname = {}
    for r in roots:
        for nm in isl[r]["names"]: byname.setdefault(nm, []).append(r)
    for rs in byname.values():
        for r in rs[1:]:
            a, b = f(rs[0]), f(r)
            if a != b: par[max(a, b)] = min(a, b)
    comps = {}
    for r in roots:
        c = comps.setdefault(f(r), dict(pads=set(), names=set(), islands=[]))
        c["pads"] |= isl[r]["pads"]; c["names"] |= isl[r]["names"]; c["islands"].append(r)
    return comps


def attached(netw, i, p):
    """Is point p of item i electrically joined to anything else?"""
    others = [n for n in netw.at.get(p, []) if n[0] != i]
    if others: return True
    it = netw.items[i]
    if it.kind == "label":
        return any(on_seg(p, w.a, w.b) for _, w in netw.wires)
    if it.kind == "junction":
        return sum(1 for _, w in netw.wires if on_seg(p, w.a, w.b)) > 0
    return False


def junction_arity(netw, i):
    p = netw.items[i].pts[0]
    n = sum(1 for m in netw.at.get(p, []) if m[0] != i and netw.items[m[0]].kind in ("wire", "sym", "pwr"))
    n += 2 * sum(1 for _, w in netw.wires if on_seg(p, w.a, w.b))
    return n


def dead(items):
    """Indices of wiring items with an end joined to nothing (wires, labels, power symbols, flags), and of junctions
    with fewer than three branches."""
    netw = Net(items)
    out = set()
    for i, it in enumerate(items):
        if it.kind == "wire":
            if not all(attached(netw, i, p) for p in it.pts): out.add(i)
        elif it.kind in ("label", "nc"):
            if not attached(netw, i, it.pts[0]): out.add(i)
        elif it.kind == "pwr":
            if not any(attached(netw, i, p) for p, _, _ in it.pins): out.add(i)
        elif it.kind == "junction":
            if junction_arity(netw, i) < 3: out.add(i)
    return out


def prune(items):
    """Delete wiring that joins nothing (repeat until nothing changes): wire ends, labels, power symbols and flags
    touching nothing, junctions with fewer than three branches. None of them changes connectivity."""
    while True:
        d = list(dead(items))
        if not d: return items
        ds = set(d)
        items = [it for i, it in enumerate(items) if i not in ds]


def shift_node(node, dx, dy):
    for c in node:
        if isinstance(c, list):
            if c and c[0] in ("at", "xy") and len(c) >= 3:
                c[1] = fmt(float(c[1]) + dx); c[2] = fmt(float(c[2]) + dy)
            else:
                shift_node(c, dx, dy)


def set_uuid(node, u):
    for c in node:
        if isinstance(c, list) and c and c[0] == "uuid":
            c[1] = ("s", u); return


def set_prop(node, name, value):
    for p in find(node, "property"):
        if val(p[1]) == name:
            p[2] = ("s", value); return True
    return False


def set_ref(node, ref):
    set_prop(node, "Reference", ref)
    inst = first(node, "instances")
    if inst:
        for pr in find(inst, "project"):
            for pa in find(pr, "path"):
                r = first(pa, "reference")
                if r: r[1] = ("s", ref)


def merge(old_text, fresh, comps, nets, nc, D, log=print):
    """Reconcile the previous sheet (text) with the fresh drawing (a draw.Sheet). Returns the new sheet text, or None
    when the result could not be made to match the code (the caller then writes the fresh drawing)."""
    name = fresh.name
    pinnet = {(r, str(p)): n for n, nodes in nets.items() for r, p in nodes}
    ncset = {(r, str(p)) for r, p in nc}
    oh, olibnode, olibs, old = load(old_text)
    flibnode = parse("(lib_symbols " + "\n".join(fresh.libs.values()) + ")")
    flibs = lib_info(flibnode)
    fresh_items = [It(h, c, parse(c), flibs) for c0 in fresh.items for h, c in top_spans("(x " + c0 + ")")]
    sheet_refs = {it.ref for it in fresh_items if it.kind == "sym"}
    st = dict(kept=0, new=0, removed=0, islands_dropped=0, wired=0, labels_renamed=0, labels_added=0, junctions_added=0, nc_added=0)

    # ---- names the code uses on this sheet, from the fresh drawing ----
    fisl = Net(fresh_items).islands()
    fcomp = merged(fisl)
    namemap, netnames = {}, {}
    for c in fcomp.values():
        ns = {pinnet.get(p) for p in c["pads"]} - {None}
        if len(ns) != 1: continue
        n = ns.pop()
        for nm in c["names"]: namemap[nm] = n
        netnames.setdefault(n, set()).update(c["names"])
    glob_need = {n: {nm for nm in s if nm[0] == "G"} for n, s in netnames.items()}

    # ---- match parts ----
    fsym = {(it.ref, it.unit): it for it in fresh_items if it.kind == "sym"}
    fby_uuid = {it.uuid: it for it in fsym.values()}
    kept, removed = {}, []
    for i, it in enumerate(old):
        if it.kind != "sym": continue
        f = fby_uuid.get(it.uuid) or fsym.get((it.ref, it.unit))
        if f is None or f.lib != it.lib or (f.ref, f.unit) in kept or f.ref != it.ref:
            removed.append(i); continue
        kept[(f.ref, f.unit)] = it
        # refresh fields the code owns
        changed = False
        for p in find(f.node, "property"):
            k, v = val(p[1]), val(p[2])
            if k == "Reference": continue
            cur = next((val(q[2]) for q in find(it.node, "property") if val(q[1]) == k), None)
            if cur is None:
                q = [x if not (isinstance(x, list) and x[0] == "at") else ["at", fmt(it.at[0]), fmt(it.at[1]), "0"] for x in p]
                it.node.insert(_prop_insert_at(it.node), q); changed = True
            elif cur != v:
                set_prop(it.node, k, v); changed = True
        if changed: it.text = None
    new_parts = [k for k in fsym if k not in kept]
    st["kept"], st["new"], st["removed"] = len(kept), len(new_parts), len(removed)

    # ---- delete removed parts and the wiring only they used ----
    items = [it for i, it in enumerate(old) if i not in set(removed)]
    items = prune(items)

    # ---- keep the islands that agree with the code ----
    netw = Net(items)
    isl = netw.islands()
    def pad_net(p):
        return pinnet.get(p) if p not in ncset else None
    verdict, unmapped, relabel = {}, {}, {}
    for r, d in isl.items():
        if not d["items"]: continue                       # a bare pin: nothing to keep or drop
        real = {pad_net(p) for p in d["pads"]}
        nets_ = real - {None}
        nm_nets = {namemap.get(nm, "?") for nm in d["names"]}
        if len(nets_) > 1: verdict[r] = "drop"; continue
        if not nets_:
            if d["pads"]:
                verdict[r] = "keep" if len(d["pads"]) <= 1 and not d["names"] and len(d["pinpts"]) <= 1 and \
                    all(items[i].kind in ("nc", "wire", "junction") for i in d["items"]) else "drop"
            else:
                ok = nm_nets - {"?"}
                verdict[r] = "keep" if len(ok) <= 1 and "?" not in nm_nets else ("unmapped" if "?" in nm_nets and len(ok) <= 1 else "drop")
                if verdict[r] == "unmapped":
                    for nm in d["names"]:
                        if namemap.get(nm) is None: unmapped.setdefault(nm, set()).update(ok)
            continue
        n = next(iter(nets_))
        if None in real or d["nc"]: verdict[r] = "drop"; continue
        if nm_nets - {"?", n}:
            # labels here name another net, but every pin here is on net n (a pin moved to another net): rename
            # these labels to n where they stand, or drop the island when one of them cannot be renamed
            tgt = {}
            for i in d["items"]:
                it = items[i]
                if it.name and namemap.get(it.name) != n:
                    t = relabel_target(n, it, netnames, glob_need)
                    if not t: tgt = None; break
                    tgt[i] = t
            if tgt: relabel.update(tgt); verdict[r] = "keep"
            else: verdict[r] = "drop"
            continue
        if "?" in nm_nets:
            verdict[r] = "unmapped"
            for nm in d["names"]:
                if nm not in namemap: unmapped.setdefault(nm, set()).add(n)
            continue
        verdict[r] = "keep"
    # a name the code no longer uses, on pins of one net only: the net was renamed; rename the labels
    rename = {}
    for nm, ns in unmapped.items():
        if len(ns) != 1 or nm[0] not in ("L", "G"): continue
        n = next(iter(ns))
        cand = sorted(x for x in netnames.get(n, ()) if x[0] == nm[0])
        if nm[0] == "L" and not cand and not glob_need.get(n): cand = [("L", local_name(n))]
        if cand: rename[nm] = cand[0]
    drop = set()
    for r, v in verdict.items():
        if v == "unmapped":
            if all(nm in namemap or nm in rename for nm in isl[r]["names"]): v = "keep"
            else: v = "drop"
        if v == "drop":
            drop |= isl[r]["items"]; st["islands_dropped"] += 1
    for i, it in enumerate(items):
        if i in drop or it.kind != "label" or it.name not in rename: continue
        new = rename[it.name]
        if new[1] != it.name[1]:
            it.node[1] = ("s", new[1]); it.text = None; st["labels_renamed"] += 1
        it.name = new
    for i, new in relabel.items():
        if i in drop: continue
        it = items[i]
        it.node[1] = ("s", new[1]); it.text = None; it.name = new; st["labels_renamed"] += 1
    for nm, new in rename.items():
        namemap.setdefault(new, next(iter(unmapped[nm])))
    items = [it for i, it in enumerate(items) if i not in drop]
    # what the drop left dead (a stub that hung off a dropped wire)
    items = prune(items)

    # ---- new parts: groups from the fresh drawing, moved next to what they connect to ----
    scratch = D.Sheet(name, fresh.project, fresh.root_uuid, fresh.title)
    pwr_n = [max([9000] + [int(it.ref[4:]) for it in items if it.kind == "pwr" and re.fullmatch(r"#PWR9\d{3}", it.ref or "")])]
    def pwr_ref():
        pwr_n[0] += 1
        return f"#PWR{pwr_n[0]}"
    newset = {k[0] for k in new_parts}
    fnet = Net(fresh_items)
    fi = fnet.islands()
    private = {r for r, d in fi.items() if d["pads"] and all(p[0] in newset for p in d["pads"])}
    # group new parts joined by private islands
    gpar = {k: k for k in new_parts}
    def gf(k):
        while gpar[k] != k: gpar[k] = gpar[gpar[k]]; k = gpar[k]
        return k
    sym_index = {(it.ref, it.unit): i for i, it in enumerate(fresh_items) if it.kind == "sym"}
    for r in private:
        ks = sorted({(fresh_items[i].ref, fresh_items[i].unit) for (_, _, _, i) in fi[r]["pinpts"]})
        for k in ks[1:]:
            a, b = gf(ks[0]), gf(k)
            if a != b: gpar[max(a, b)] = min(a, b)
    groups = {}
    for k in new_parts: groups.setdefault(gf(k), []).append(k)
    occ = Occupancy()
    for it in items: occ.add(it.bbox, 1.27)
    fpos = {(it.ref, it.unit): it.at for it in fresh_items if it.kind == "sym"}
    opos = {k: it.at for k, it in kept.items()}
    for g in sorted(groups.values()):
        gsyms = [sym_index[k] for k in g]
        gitems = set(gsyms)
        shared = []                                       # (point, pads, direction) of pins on nets shared with kept parts
        for i in gsyms:
            for k, (p, pads, dr) in enumerate(fresh_items[i].pins):
                r = fnet.find((i, k))
                if r in private: gitems |= fi[r]["items"]
                else: shared.append((p, pads, dr))
        gitems = {i for i in gitems if fresh_items[i].kind != "text"}
        made = {}                                         # pin end -> (net, direction, label items in fresh coordinates)
        for (p, pads, dr) in shared:
            if p in made: continue
            n = next((pad_net((ref_at(fresh_items, gsyms, p), pd)) for pd in pads), None)
            made[p] = (n, dr, pin_driver(scratch, p, dr, n, netnames, glob_need, pwr_ref, D, flibs))
        # where: by the offset of the nearest kept neighbour in the fresh drawing
        gb = union_box([fresh_items[i].bbox for i in gitems] + [m.bbox for (_, _, ms) in made.values() for m in ms])
        cx, cy = (gb[0] + gb[2]) / 2, (gb[1] + gb[3]) / 2
        gnets = {pad_net((fresh_items[i].ref, pd)) for i in gsyms for (_, pads, _) in fresh_items[i].pins for pd in pads} - {None}
        def nb_of(want):
            best = None
            for k, at in fpos.items():
                if k not in opos: continue
                if want is not None:
                    knets = {pad_net((k[0], pd)) for (_, pads, _) in fsym[k].pins for pd in pads}
                    if not (knets & want): continue
                dd = (at[0] - cx) ** 2 + (at[1] - cy) ** 2
                if best is None or dd < best[0]: best = (dd, k)
            return best and best[1]
        nb = nb_of({n for n in gnets if n != "GND" and not (glob_need.get(n) and ("G", "GND") in glob_need[n])}) or nb_of(gnets) or nb_of(None)
        if nb: ox, oy = opos[nb][0] - fpos[nb][0], opos[nb][1] - fpos[nb][1]
        else: ox, oy = 0.0, 0.0
        dx, dy = occ.place(gb, ox, oy)
        gb2 = [gb[0] + dx, gb[1] + dy, gb[2] + dx, gb[3] + dy]
        occ.add(gb2, 1.27)
        for i in sorted(gitems):
            it = fresh_items[i]
            node = parse(it.text)
            shift_node(node, dx, dy)
            if it.kind == "pwr":
                set_uuid(node, D.uid(name, "recon", it.uuid, fmt(dx), fmt(dy))); set_ref(node, pwr_ref())
            elif it.kind != "sym":
                set_uuid(node, D.uid(name, "recon", it.uuid, fmt(dx), fmt(dy)))
            items.append(It(it.head, D.dump(node), node, flibs))
        for p, (n, dr, ms) in sorted(made.items()):
            # a straight wire to the net when it runs right in front of the pin, else the label made above
            w = ray_wire(items, (p[0] + K(dx), p[1] + K(dy)), dr, n, scratch, D, flibs, pad_net, namemap, netnames, glob_need)
            if w:
                items.extend(w); st["wired"] += 1; continue
            for m in ms:
                node = parse(m.text); shift_node(node, dx, dy)
                set_uuid(node, D.uid(name, "recon", m.uuid, fmt(dx), fmt(dy)))
                items.append(It(m.head, D.dump(node), node, flibs))
        log(f"  {name}: placed {', '.join(sorted(set(k[0] for k in g)))} by {nb[0] if nb else 'nothing'} (moved {dx:+.2f}, {dy:+.2f} from its spot next to it)")

    # ---- repair: loose pins and split nets get labels ----
    libs_all = dict(olibs); libs_all.update(flibs)
    for _ in range(3):
        netw = Net(items)
        isl = netw.islands()
        comp = merged(isl)
        bynet = {}
        for cr, c in comp.items():
            ns = {pad_net(p) for p in c["pads"]} - {None}
            for n in ns: bynet.setdefault(n, []).append(cr)
        # pins with nothing on them
        loose = []
        for r, d in isl.items():
            if d["items"] or not d["pinpts"]: continue
            p, pads, dr, i = d["pinpts"][0]
            if any(q != p or j != i for (q, _, _, j) in d["pinpts"]): continue
            if items[i].kind != "sym": continue
            nets_ = {pad_net((items[i].ref, pd)) for pd in pads}
            if nets_ == {None}:
                if any((items[i].ref, pd) in ncset or (items[i].ref, pd) not in pinnet for pd in pads):
                    node = parse(nc_text(scratch, p)); items.append(It("no_connect", D.dump(node), node, flibs)); st["nc_added"] += 1
                continue
            loose.append((r, p, dr, i, (nets_ - {None})))
        changed = False
        for (r, p, dr, i, ns) in loose:
            n = next(iter(ns))
            w = ray_wire(items, p, dr, n, scratch, D, flibs, pad_net, namemap, netnames, glob_need)
            if w:
                items.extend(w); st["wired"] += 1; changed = True; break   # connectivity changed: look again
            for m in pin_driver(scratch, p, dr, n, netnames, glob_need, pwr_ref, D, flibs):
                items.append(m); st["labels_added"] += 1; changed = True
        if changed: continue
        # pieces of one net that no name joins
        for n, crs in sorted(bynet.items()):
            need = glob_need.get(n)
            bad = len(crs) > 1 or (need and not (comp[crs[0]]["names"] & need))
            if not bad: continue
            pn = pref_name(n, netnames, glob_need)
            for cr in crs:
                c = comp[cr]
                if pn in c["names"]: continue
                pp = next(((p, pads, dr, i) for rr in c["islands"] for (p, pads, dr, i) in isl[rr]["pinpts"]), None)
                if not pp: continue
                p, pads, dr, i = pp
                for m in pin_driver(scratch, p, dr, n, netnames, glob_need, pwr_ref, D, flibs):
                    items.append(m); st["labels_added"] += 1; changed = True
        if not changed: break

    # ---- a wire end on the middle of a wire of the same net gets its junction ----
    netw = Net(items)
    jpts = {it.pts[0] for it in items if it.kind == "junction"}
    for i, it in enumerate(items):
        if it.kind != "wire": continue
        for p in it.pts:
            if p in jpts: continue
            for j, w in netw.wires:
                if j != i and on_seg(p, w.a, w.b):
                    if netw.find((i, -1)) == netw.find((j, -1)) or same_net(netw, i, j, pad_net, namemap):
                        node = parse(junction_text(scratch, p)); items.append(It("junction", D.dump(node), node, flibs))
                        jpts.add(p); st["junctions_added"] += 1
                    else:
                        log(f"  {name}: WARNING wire end at {p[0]/100},{p[1]/100} lies on a wire of another net (not joined)")
                    break

    # ---- verify ----
    probs = verify(items, pinnet, ncset, nets, sheet_refs, fsym, glob_need, namemap)
    if probs:
        log(f"  {name}: reconcile could not match the code: " + "; ".join(probs[:6]))
        return None, st
    # ---- write ----
    if [it.out(D) for it in items] == [it.text for it in old]:
        return old_text, st                               # nothing to change: the file stays byte for byte
    libs = {}
    for s in find(olibnode, "symbol"): libs[val(s[1])] = D.dump(s)
    for k, v in fresh.libs.items(): libs[k] = v
    for k, v in scratch.libs.items(): libs.setdefault(k, v)
    used = {it.lib for it in items if it.kind in ("sym", "pwr")}
    libs = {k: v for k, v in libs.items() if k in used}
    box = union_box([it.bbox for it in items if it.bbox])
    pw, ph = paper(oh.get("paper"))
    w = max(pw, fresh_paper(fresh)[0], math.ceil((box[2] + 25) / 10) * 10)
    h = max(ph, fresh_paper(fresh)[1], math.ceil((box[3] + 25) / 10) * 10)
    tb = oh.get("title_block") or (f'(title_block (title {D.q(fresh.title)}) (comment 1 "Generated from code. Edits to placement '
                                    f'and wiring are kept by DRAW_KEEP rebuilds; connectivity comes from the code."))')
    out = [f'(kicad_sch (version {D.VERSION}) (generator "p2p_draw") (generator_version "10.0") (uuid {D.q(fresh.uuid)}) '
           f'(paper "User" {w} {h}) {tb}',
           "(lib_symbols " + "\n".join(libs[k] for k in sorted(libs)) + ")"]
    out += [it.out(D) for it in items]
    out.append("(embedded_fonts no))")
    return "\n".join(out) + "\n", st


def _prop_insert_at(node):
    """Index after the last property of a symbol node."""
    idx = 0
    for k, c in enumerate(node):
        if isinstance(c, list) and c and c[0] == "property": idx = k + 1
    return idx or len(node)


def local_name(n):
    return n.split("/")[-1]


def ref_at(fresh_items, gsyms, p):
    for i in gsyms:
        for (q, pads, dr) in fresh_items[i].pins:
            if q == p: return fresh_items[i].ref
    return None


def same_net(netw, i, j, pad_net, namemap):
    def net_of(k):
        r = netw.find((k, -1))
        ns = set()
        for n, rr in ((n, netw.find(n)) for n in netw.parent):
            if rr != r: continue
            it = netw.items[n[0]]
            if it.kind == "sym":
                ns |= {pad_net((it.ref, pd)) for pd in it.pins[n[1]][1]}
            elif it.name and it.name in namemap:
                ns.add(namemap[it.name])
        return ns - {None}
    a, b = net_of(i), net_of(j)
    return len(a) == 1 and a == b


def relabel_target(n, it, netnames, glob_need):
    """The name a kept label gets when its pins moved to net n: a local label takes n's local name, a global label
    n's global name (never GND: that is a power symbol's name). Power symbols are not renamed."""
    if it.kind != "label": return None
    if it.name[0] == "L":
        l = sorted(nm for nm in netnames.get(n, ()) if nm[0] == "L")
        return l[0] if l else ("L", local_name(n))
    if it.name[0] == "G":
        g = sorted(nm for nm in glob_need.get(n, ()) if nm != ("G", "GND"))
        return g[0] if g else None
    return None


def ray_hit(p, dr, w):
    """Distance (in 0.01 mm) and point where a ray from p in direction dr first meets wire w, or None.
    0 when p already lies on w."""
    ax = 1 if dr[0] == 0 else 0                            # the axis the ray runs along: 1 = y for a vertical ray
    s = dr[ax]
    a, b = w.a, w.b
    o = 1 - ax                                             # the other axis
    if a[o] == b[o] == p[o]:                               # collinear
        t1, t2 = (a[ax] - p[ax]) * s, (b[ax] - p[ax]) * s
        if max(t1, t2) < 0: return None
        if min(t1, t2) <= 0: return 0, p
        return (t1, a) if t1 < t2 else (t2, b)
    if a[ax] == b[ax] and min(a[o], b[o]) <= p[o] <= max(a[o], b[o]):   # across the ray
        t = (a[ax] - p[ax]) * s
        if t < 0: return None
        q = [0, 0]; q[ax] = a[ax]; q[o] = p[o]
        return t, tuple(q)
    return None


def ray_wire(items, p, dr, n, scratch, D, flibs, pad_net, namemap, netnames, glob_need, maxlen=2540):
    """Wire items joining pin end p (outward direction dr) straight to a wire of net n in front of it, with a junction
    when it lands mid-wire; None when the first wire in front is another net, too far, or something is in the way."""
    if n is None or dr not in ((1, 0), (-1, 0), (0, 1), (0, -1)) or pref_name(n, netnames, glob_need) == ("G", "GND"):
        return None
    netw = Net(items)
    best = None
    for j, w in netw.wires:
        h = ray_hit(p, dr, w)
        if h and (best is None or h[0] < best[0]): best = (h[0], h[1], j)
    if not best or best[0] <= 0 or best[0] > maxlen: return None
    t, q, j = best
    isl = netw.islands()
    d = isl[netw.find((j, -1))]
    nets_ = {pad_net(x) for x in d["pads"]} | {namemap.get(nm) for nm in d["names"]}
    nets_.discard(None)
    if nets_ != {n}: return None
    own = {i for i, it in enumerate(items) if it.kind in ("sym", "pwr") and any(pp == p for pp, _, _ in it.pins)}
    lo = [min(p[0], q[0]) / 100, min(p[1], q[1]) / 100, max(p[0], q[0]) / 100, max(p[1], q[1]) / 100]
    k = 0 if dr[0] else 1                                   # shrink the path at both ends so the target is not "in the way"
    lo[k] += 0.7; lo[k + 2] -= 0.7
    if lo[k] >= lo[k + 2]: return None
    for i, it in enumerate(items):
        if i in own or i == j or it.kind == "wire" or not it.bbox: continue
        b = it.bbox
        if lo[0] <= b[2] and b[0] <= lo[2] and lo[1] <= b[3] and b[1] <= lo[3]: return None
    before = len(scratch.items)
    scratch.wire(p[0] / 100, p[1] / 100, q[0] / 100, q[1] / 100)
    w = items[j]
    meets = [m for m in netw.at.get(q, []) if items[m[0]].kind in ("wire", "sym", "pwr")]
    if (q != w.a and q != w.b) or (len(meets) >= 2 and not any(items[m[0]].kind == "junction" for m in netw.at.get(q, []))):
        scratch.junction(q[0] / 100, q[1] / 100)          # mid-wire, or a corner that becomes a three-way joint
    return [It(h, c, parse(c), flibs) for t_ in scratch.items[before:] for h, c in top_spans("(x " + t_ + ")")]


def pref_name(n, netnames, glob_need):
    """The name a new label of net n gets: its global name if it leaves the sheet, else its local name."""
    g = sorted(glob_need.get(n, ()))
    if g: return ("G", "GND") if ("G", "GND") in g else g[0]
    l = sorted(nm for nm in netnames.get(n, ()) if nm[0] == "L")
    return l[0] if l else ("L", local_name(n))


def pin_driver(scratch, p, dr, n, netnames, glob_need, pwr_ref, D, flibs):
    """Items that name net n at a pin end p whose outward direction is dr: a ground symbol, a global or a local label."""
    x, y = p[0] / 100, p[1] / 100
    side = {(1, 0): "R", (-1, 0): "L", (0, -1): "U", (0, 1): "D"}.get(dr, "R")
    before = len(scratch.items)
    if n is None:
        scratch.nc(x, y)
    elif pref_name(n, netnames, glob_need) == ("G", "GND"):
        scratch.symbol("power", "GND", pwr_ref(), "GND", x, y, {"L": 270, "R": 90, "U": 180, "D": 0}[side], hide_ref=True,
                       hide_val=True, val_at=(D.snap(x) - 1.9, D.snap(y) + 5.0), key=f"recon-pwr-{p[0]}-{p[1]}")
    else:
        pn = pref_name(n, netnames, glob_need)
        netnames.setdefault(n, set()).add(pn)
        scratch.label(pn[1], x, y, {"L": 180, "R": 0, "U": 90, "D": 270}[side], pn[0] == "G")
    out = []
    for t in scratch.items[before:]:
        for h, c in top_spans("(x " + t + ")"):
            out.append(It(h, c, parse(c), {**flibs, **lib_info(parse("(lib_symbols " + "\n".join(scratch.libs.values()) + ")"))}))
    return out


def nc_text(scratch, p):
    scratch.nc(p[0] / 100, p[1] / 100); return scratch.items[-1]


def junction_text(scratch, p):
    scratch.junction(p[0] / 100, p[1] / 100); return scratch.items[-1]


def verify(items, pinnet, ncset, nets, sheet_refs, fsym, glob_need, namemap):
    probs = []
    have = {(it.ref, it.unit) for it in items if it.kind == "sym"}
    for k in fsym:
        if k not in have: probs.append(f"part {k[0]} unit {k[1]} missing")
    for k in have - set(fsym): probs.append(f"part {k[0]} not in the code")
    isl = Net(items).islands()
    comp = merged(isl)
    where = {}
    for cr, c in comp.items():
        pn = {p: (pinnet.get(p) if p not in ncset else None) for p in c["pads"]}
        ns = set(pn.values()) - {None}
        if len(ns) > 1: probs.append("short between " + ", ".join(sorted(ns)))
        if ns and None in pn.values(): probs.append("unused pin joined to " + ", ".join(sorted(ns)))
        for n in ns:
            where.setdefault(n, []).append(cr)
            need = glob_need.get(n)
            if need and not (c["names"] & need): probs.append(f"{n} leaves the sheet without its name")
        for nm in c["names"]:
            m = namemap.get(nm)
            if nm[0] == "G" and m is not None and ns and m not in ns: probs.append(f"name {nm[1]} on net {sorted(ns)}")
    for n, crs in where.items():
        if len(crs) > 1: probs.append(f"{n} in {len(crs)} pieces")
    for n, nodes in nets.items():
        here = [tuple(map(str, x)) for x in nodes if x[0] in sheet_refs]
        if len(here) > 0 and n not in where and len(nodes) > 1:
            probs.append(f"{n} not on the sheet")
    return probs


def union_box(boxes):
    boxes = [b for b in boxes if b]
    if not boxes: return [0, 0, 0, 0]
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def paper(chunk):
    if not chunk: return 0, 0
    m = re.search(r'\(paper "User" ([\d.]+) ([\d.]+)', chunk)
    if m: return float(m.group(1)), float(m.group(2))
    sizes = {"A4": (297, 210), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594), "A0": (1189, 841)}
    m = re.search(r'\(paper "(\w+)"( portrait)?', chunk)
    if m and m.group(1) in sizes:
        w, h = sizes[m.group(1)]
        return (h, w) if m.group(2) else (w, h)
    return 0, 0


def fresh_paper(s):
    return max(297, math.ceil((s.maxx + 25) / 10) * 10), max(210, math.ceil((s.maxy + 25) / 10) * 10)


class Occupancy:
    """Cells of 1.27 mm taken by items, for finding a free spot for a new group."""
    G = 1.27

    def __init__(self):
        self.cells = set()

    def _cells(self, b, m):
        g = self.G
        x0, y0, x1, y1 = math.floor((b[0] - m) / g), math.floor((b[1] - m) / g), math.ceil((b[2] + m) / g), math.ceil((b[3] + m) / g)
        return [(i, j) for i in range(x0, x1 + 1) for j in range(y0, y1 + 1)]

    def add(self, b, m=0):
        if b: self.cells.update(self._cells(b, m))

    def free(self, b):
        return not any(c in self.cells for c in self._cells(b, 0))

    def place(self, b, ox, oy):
        """Offset (on the 2.54 grid, nearest to (ox, oy)) that puts box b on free cells."""
        g = 2.54
        ox, oy = round(ox / g) * g, round(oy / g) * g
        best = None
        for k in range(0, 120):
            ring = [(i, j) for i in range(-k, k + 1) for j in range(-k, k + 1) if max(abs(i), abs(j)) == k]
            for (i, j) in ring:
                dx, dy = ox + i * g, oy + j * g
                bb = [b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy]
                if bb[0] < 5 or bb[1] < 25: continue
                if best is not None and math.hypot(i, j) >= best[0]: continue
                if self.free(bb): best = (math.hypot(i, j), dx, dy)
            if best is not None and best[0] <= k + 1: break
        if best is None: return ox, oy
        return round(best[1], 4), round(best[2], 4)


def write(prev_path, out_path, fresh, comps, nets, nc, D, page):
    """draw.py's entry: reconcile the sheet at prev_path with the fresh drawing and write out_path. Falls back to the
    fresh drawing, loudly, when the result does not match the code."""
    try:
        text, st = merge(open(prev_path).read(), fresh, comps, nets, nc, D)
    except Exception:                                 # a sheet this code cannot read: never lose the build over it
        import traceback; traceback.print_exc()
        text, st = None, {}
    if text is None:
        print(f"!!! DRAW_KEEP: {fresh.name}: could not keep the previous sheet; FULL REDRAW, edits on this sheet are lost !!!")
        fresh.write(out_path, page)
        return False
    open(out_path, "w").write(text)
    print(f"kept {fresh.name}: {st['kept']} parts kept, {st['new']} new, {st['removed']} removed, "
          f"{st['islands_dropped']} wire islands dropped, {st['wired']} pins wired, {st['labels_renamed']} labels renamed, {st['labels_added']} labels added, "
          f"{st['junctions_added']} junctions added")
    return True


def keep_root(old_text, root):
    """The root sheet: a sheet box a person moved or resized keeps its old text (matched by sheet uuid)."""
    olds = {}
    for h, c in top_spans(old_text):
        if h == "sheet": olds[get(parse(c), "uuid")] = c
    out = []
    for line in root:
        if line.startswith("(sheet (at"):
            u = get(parse(line), "uuid")
            if u in olds: line = olds[u]
        out.append(line)
    return out

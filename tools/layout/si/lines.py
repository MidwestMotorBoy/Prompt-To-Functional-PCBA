"""lines.py - transmission lines of one board: cross-sections per copper layer from the board's own stack, solved with
xsec.py, cached, and inverted (width for a target impedance).

  m = Lines.from_board("board.kicad_pcb")      # stack from (setup (stackup ...)), else the default (m.source says)
  m.z_single("F.Cu", 0.30)                    -> {"Z0", "eeff"}
  m.z_pair("F.Cu", 0.25, 0.15)                -> {"Zodd", "Zeven", "Zdiff", "Zcomm", "eeff_odd", "eeff_even"}
  m.width_for("F.Cu", z0=50) / m.width_for("F.Cu", zdiff=90, gap=0.15)   width by bisection (mm), None if out of range
  m.describe("F.Cu")                           text: the cross-section the layer gets (heights, er, references)

Reference planes of a layer: the nearest copper layer on each side that is a reference. References are, in this
order: the `refs` given, $PLANE_LAYERS, the inner layers typed power or mixed in the board's layer table, else every
other copper layer. Copper layers between a track and its reference that are not references count as dielectric
(the er of the dielectric next to them). The band beside a track on an inner layer takes the er of the prepreg next to
it (resin fills between the tracks). An outer layer gets the board's solder mask as a conformal coat. Trapezoid etch:
`etch` mm taken off each side of the track's top face (0 = rectangle, the default)."""
import math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "copper"))
import xsec
import stack as _stack


class Lines:
    def __init__(self, items, source, layer_types=None, refs=None, etch=0.0, mask=True, cache=None):
        self.items = items; self.source = source; self.etch = etch; self.mask = mask
        self.cu = [x[1] for x in items if x[0] == "copper"]
        types = layer_types or {}
        if refs:
            self.refs = [r if r.endswith(".Cu") else r + ".Cu" for r in refs]; self.refs_from = "given"
        elif os.environ.get("PLANE_LAYERS"):
            self.refs = [r if r.endswith(".Cu") else r + ".Cu" for r in os.environ["PLANE_LAYERS"].split(",") if r]; self.refs_from = "$PLANE_LAYERS"
        else:
            self.refs = [n for n in self.cu if types.get(n) in ("power", "mixed") and n not in ("F.Cu", "B.Cu")]
            self.refs_from = "layer table (inner layers typed power or mixed)"
            if not self.refs: self.refs = list(self.cu); self.refs_from = "every other copper layer (no plane layer marked)"
        self.cache = cache if cache is not None else xsec.Cache(os.environ.get("XSEC_CACHE") or None)

    @classmethod
    def from_board(cls, path, **kw):
        txt = open(path, encoding="utf-8").read()
        items, src = _stack.dielectric_stack(txt)
        return cls(items, src, dict(_stack.layers(txt)), **kw)

    @classmethod
    def default(cls, n=4, **kw):
        name, it = _stack.DEFAULT_STACKS[n]
        types = {"In1.Cu": "power", "In2.Cu": "mixed"} if n == 4 else {}
        return cls([x + (False,) for x in it], name, types, **kw)

    # ---------------------------------------------------------- cross-section
    def _side(self, i, step):
        """walk from copper item i in direction step: [(d, er)], plane reached, mask (t, er) when the surface is next"""
        out = []; j = i + step; it = self.items; mask = None
        while 0 <= j < len(it):
            kind, nm, t, er = it[j][:4]
            if kind == "copper":
                if nm in self.refs: return out, True, None, nm
                # a copper layer that is not a reference: dielectric, the er of its neighbours
                nb = [it[k][3] for k in (j - 1, j + 1) if 0 <= k < len(it) and it[k][0] in ("core", "prepreg")]
                out.append((t, sum(nb) / len(nb) if nb else _stack.DIEL_ER))
            elif kind == "mask":
                if not out: mask = (t, er)
                else: out.append((t, er))
            else: out.append((t, er))
            j += step
        return out, False, mask, None

    def section_args(self, layer):
        if layer not in self.cu: raise ValueError("no copper layer %s in the stack (%s)" % (layer, ", ".join(self.cu)))
        i = next(k for k, x in enumerate(self.items) if x[0] == "copper" and x[1] == layer)
        t = self.items[i][2]
        upw = self._side(i, -1); dnw = self._side(i, +1)          # toward F (up the list) and toward B
        # orientation: y = 0 is the face on the laminate; an outer layer's open side is +y
        if layer == self.cu[-1] and len(self.cu) > 1 or (not dnw[1] and upw[1]):
            base, top = upw, dnw
        else:
            base, top = dnw, upw
        if not base[1] and not top[1]: raise ValueError("layer %s has no reference plane (references: %s)" % (layer, ", ".join(self.refs) or "none"))
        nb = [self.items[k] for k in (i - 1, i + 1) if 0 <= k < len(self.items) and self.items[k][0] in ("core", "prepreg")]
        pp = [x[3] for x in nb if x[0] == "prepreg"] or [x[3] for x in nb]
        around = pp[0] if (top[0] and base[0]) and pp else 1.0
        mask = top[2] if (self.mask and not top[0]) else None
        return dict(t=t, down=(base[0], base[1]), up=(top[0], top[1]), around_er=around, mask=mask, refs=(base[3], top[3]))

    def key(self, layer):
        a = self.section_args(layer)
        # the cross-section, not the layer name: F.Cu and B.Cu of a symmetric stack share their solves
        return "t%.4f|d%s|u%s|a%.3f|m%s|e%.4f" % (a["t"], a["down"], a["up"], a["around_er"], a["mask"], self.etch)

    def _solve(self, layer, w, s=None):
        a = self.section_args(layer)
        wt = w - 2 * self.etch if self.etch > 0 else None
        sec = xsec.build(w, a["t"], a["down"], a["up"], s=s, around_er=a["around_er"], mask=a["mask"], w_top=wt)
        r = xsec.solve(sec); r.pop("nodes", None)
        return {k: float(v) for k, v in r.items()}

    def z_single(self, layer, w):
        return self.cache.get(self.key(layer), round(w, 4), None, lambda: self._solve(layer, w))

    def z_pair(self, layer, w, s):
        return self.cache.get(self.key(layer), round(w, 4), round(s, 4), lambda: self._solve(layer, w, s))

    def describe(self, layer):
        a = self.section_args(layer)
        def side(d, nm):
            items, plane = d
            body = " + ".join("%.4g mm er %.3g" % (t, er) for t, er in items) or "nothing"
            return "%s, then %s" % (body, ("plane " + nm) if plane else "air")
        m = a["mask"]
        return "%s: copper %.4g mm; laminate side: %s; other side: %s%s%s" % (
            layer, a["t"], side(a["down"], a["refs"][0]), side(a["up"], a["refs"][1]),
            "" if a["around_er"] == 1.0 else "; er %.3g beside the track" % a["around_er"],
            "; conformal mask %.3g mm er %.3g" % m if m else "")

    # ---------------------------------------------------------- synthesis
    def width_for(self, layer, z0=None, zdiff=None, gap=None, lo=0.02, hi=3.0, ztol=0.02):
        """width (mm, to 0.1 um) that gives z0 (single) or zdiff at the given gap; None when outside [lo, hi].
        Secant on log(width), where Z is close to linear: 3 to 5 solves."""
        g = (lambda w: self.z_single(layer, w)["Z0"] - z0) if z0 is not None else (lambda w: self.z_pair(layer, w, gap)["Zdiff"] - zdiff)
        x0, x1 = math.log(0.15), math.log(0.35); f0, f1 = g(math.exp(x0)), g(math.exp(x1))
        for _ in range(30):
            if abs(f1) < ztol: break
            if f1 == f0: return None
            x2 = x1 - f1 * (x1 - x0) / (f1 - f0)
            x2 = min(max(x2, math.log(lo)), math.log(hi))
            if x2 == x1: return None                   # pinned at a range end: the target is out of range
            x0, f0, x1 = x1, f1, x2; f1 = g(math.exp(x1))
        else:
            return None
        return round(math.exp(x1), 4)

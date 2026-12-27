"""Tolerances of parts and datasheet facts, and worst-case / Monte Carlo evaluation of expressions over them.

A Leaf is one uncertain input: typ, lo, hi and where those numbers came from (src). An expression is a dict
{"expr": "VFB * (1 + Rtop / Rbot)", "bind": {name: Leaf | expression}}, the same form as kernel.expect(); a bound name
may itself be an expression (another expect, a window), and leaves with the same id are the same variable everywhere
in one evaluation, so a comparison of two expressions that share a part sees that part at one value (joint).

Worst case (extreme value analysis): every vertex of the box lo..hi of the leaves that vary (exact for an expression
monotonic in each leaf; above MAX_VERTEX_LEAVES leaves, the corner picked by the sign of each partial derivative at
typ). Monte Carlo: each leaf drawn from a split normal around typ with (typ - lo) / k and (hi - typ) / k as its two
sigmas (k = 3 by default: the tolerance is a 3-sigma limit), redrawn when outside lo..hi (parts are screened to
their tolerance), seeded with random.Random(str), so a run is the same on every machine and in every order.
"""
import itertools, math, random, re

MAX_VERTEX_LEAVES = 14
SAFE = {"sqrt": math.sqrt, "log": math.log, "log10": math.log10, "exp": math.exp, "min": min, "max": max,
        "abs": abs, "pi": math.pi}

# ---------------------------------------------------------------------------------------------- tolerance letters
LETTER = {"A": 0.0005, "B": 0.001, "C": 0.0025, "D": 0.005, "F": 0.01, "G": 0.02, "J": 0.05, "K": 0.10, "M": 0.20}
LETTER_PF = {"B": 0.1, "C": 0.25, "D": 0.5}                 # capacitors under 10 pF: B, C, D are absolute, in pF

# (regex on the MPN, group holding the tolerance letter, maker family) -- conservative: only full matches count
MPN_CODES = [
    (re.compile(r"^\d{4}W[A-Z]([A-Z])\d{3}[0-9JKL]T"), "UniRoyal thick film"),
    (re.compile(r"^R[CTL]\d{4}([A-Z])R-"), "Yageo RC/RT"),
    (re.compile(r"^CC\d{4}([A-Z])R(?:NPO|X7R|X5R|X7S|Y5V)"), "Yageo CC"),
    (re.compile(r"^CL\d{2}[A-Z]\d{3}([A-Z])[A-Z]"), "Samsung CL"),
    (re.compile(r"^GR[MJT]\d{2}[0-9A-Z][0-9A-Z]{2}[0-9A-Z]{2}[0-9R]{3}([A-Z])"), "Murata GRM"),
    (re.compile(r"^\d{4}(?:CG|NP0|C0G|X7R|X5R|B)[0-9R]{3}([A-Z])\d{3}N"), "Fenghua"),
    (re.compile(r"^LR\d{4}([A-Z])-"), "Yageo LR current sense"),
]
IND_CODE = re.compile(r"\d{3}([KMN])T?$")                    # inductors: ...-330MT, FNR4030S100MT (M = 20 %)
PCT = re.compile(r"(?:\+-|\+/-|±)?\s*(\d+(?:\.\d+)?)\s*%")
DIELECTRIC = [(re.compile(r"\b(C0G|NP0|NPO|CG)\b|C0G/NP0"), 0.05, "C0G/NP0 dielectric: 5 % assumed (J)"),
              (re.compile(r"\b(X7R|X5R|X7S|X6S|X8R)\b"), 0.10, "class II dielectric: 10 % assumed (K); temperature "
                                                              "and DC-bias change NOT included"),
              (re.compile(r"\bY5V\b"), (-0.20, 0.80), "Y5V: -20 / +80 % assumed (Z)")]


def part_class(lib):
    lib = lib or ""
    if lib.startswith("Device:R") or lib.startswith("Device:Thermistor"):
        return "R"
    if lib.startswith("Device:C"):
        return "C"
    if lib.startswith("Device:L"):
        return "L"
    return None


def _as_pair(t):
    return (-t[0], t[1]) if isinstance(t, (tuple, list)) else (t, t)


def parse_tol(x):
    """'1%', '1 %', 0.01, [-0.2, 0.8] -> (minus, plus) as positive fractions."""
    if isinstance(x, (list, tuple)):
        return tuple(abs(float(_parse_one(v))) for v in x)
    t = _parse_one(x)
    return (t, t)


def _parse_one(x):
    if isinstance(x, (int, float)):
        return float(x)
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*%\s*$", str(x))
    if not m:
        raise ValueError("cannot read a tolerance from %r (write 0.01 or '1%%')" % x)
    return float(m.group(1)) / 100.0


def part_tolerance(comp, policy, value=None):
    """(minus, plus, source text) of a part from its value, MPN or Notes text, else the policy.
    comp: netlist comps entry. policy: {"R": "1%", "C": "10%", "L": "20%"} (sim.json). Returns None if no source."""
    val = comp.get("value", "")
    f = comp.get("fields", {}) or {}
    mpn, notes = f.get("MPN", "") or "", f.get("Notes", "") or ""
    cls = part_class(comp.get("lib"))
    m = PCT.search(val.split(None, 1)[1] if len(val.split()) > 1 else "")
    if m:
        t = float(m.group(1)) / 100
        return t, t, "value text '%s'" % val
    m = PCT.search(mpn)
    if m:
        t = float(m.group(1)) / 100
        return t, t, "MPN text '%s'" % mpn
    for rx, fam in MPN_CODES:
        mm = rx.match(mpn)
        if mm and mm.group(1) in LETTER:
            letter = mm.group(1)
            if cls == "C" and value is not None and value < 10e-12 and letter in LETTER_PF:
                t = LETTER_PF[letter] * 1e-12 / value
            else:
                t = LETTER[letter]
            return t, t, "MPN code %s, letter %s (%s)" % (mpn, letter, fam)
    if cls == "L":
        mm = IND_CODE.search(mpn)
        if mm:
            t = LETTER[mm.group(1)] if mm.group(1) in LETTER else 0.30
            return t, t, "MPN inductance code %s, letter %s" % (mpn, mm.group(1))
    m = re.search(r"(?:tolerance|tol\.?)\s*(?:\+-|±)?\s*(\d+(?:\.\d+)?)\s*%|(?:\+-|±)\s*(\d+(?:\.\d+)?)\s*%", notes)
    if m:
        t = float(m.group(1) or m.group(2)) / 100
        return t, t, "Notes text '%s'" % notes
    if cls == "C":
        for rx, t, why in DIELECTRIC:
            if rx.search(mpn) or rx.search(notes) or rx.search(val):
                lo, hi = _as_pair(t)
                return abs(lo), hi, why
    if cls and policy and cls in policy:
        lo, hi = parse_tol(policy[cls])
        return lo, hi, "sim.json policy %s %s (no tolerance in value, MPN or Notes)" % (cls, policy[cls])
    return None


# ---------------------------------------------------------------------------------------------- fact bounds
_NUM = r"[-+]?\d+(?:\.\d+)?"
SCALES = (1.0, 1e3, 1e-3, 1e6, 1e-6, 1e9, 1e-9)


def _close(a, b):
    return abs(a - b) <= 1e-9 * max(abs(a), abs(b), 1e-30)


def fact_bounds(value, quote):
    """Datasheet bounds of a fact read conservatively from its quote. Returns dict(lo, typ, hi, kind, why):
    kind 'range' (min typ max around the value), 'is_min' / 'is_max' (the value itself is the datasheet min or max:
    a guaranteed bound, held there), 'min_only' / 'max_only' (one side given, the other held at typ), 'typ' (no
    bounds found: held at typ). Only numbers written next to each other count ('0.747 0.765 0.782 V', '18 to 22',
    'X min Y typ Z max'), in the same unit as the value or 10^3k off it ('100 110 120 mV' for 0.1 V)."""
    q = quote or ""
    v = float(value)
    toks = [(m.start(), m.end(), float(m.group())) for m in re.finditer(_NUM, q)]

    def gap(a, b):
        return q[a[1]:b[0]]
    for sc in SCALES:
        # three numbers in a row, ascending, separated only by blanks (or commas): min typ max
        for i in range(len(toks) - 2):
            a, b, c = toks[i:i + 3]
            if not (re.fullmatch(r"\s+", gap(a, b)) and re.fullmatch(r"\s+", gap(b, c))):
                continue
            lo, ty, hi = a[2] * sc, b[2] * sc, c[2] * sc
            if not (lo <= ty <= hi) or lo == hi:
                continue
            if _close(ty, v):
                return dict(lo=lo, typ=ty, hi=hi, kind="range", why="quote min/typ/max '%s'" % q[a[0]:c[1]])
            if _close(lo, v):
                return dict(lo=v, typ=v, hi=v, kind="is_min", why="value is the datasheet minimum of '%s' (a bound: "
                            "held there)" % q[a[0]:c[1]])
            if _close(hi, v):
                return dict(lo=v, typ=v, hi=v, kind="is_max", why="value is the datasheet maximum of '%s' (a bound: "
                            "held there)" % q[a[0]:c[1]])
        # 'a to b' with the value inside or at an end
        for i in range(len(toks) - 1):
            a, b = toks[i:i + 2]
            if not re.fullmatch(r"\s*(?:to|\.\.)\s*", gap(a, b)):
                continue
            lo, hi = a[2] * sc, b[2] * sc
            if not lo < hi:
                continue
            if _close(lo, v) and not _close(hi, v):
                return dict(lo=v, typ=v, hi=v, kind="is_min", why="value is the low end of '%s' (held there)" % q[a[0]:b[1]])
            if _close(hi, v):
                return dict(lo=v, typ=v, hi=v, kind="is_max", why="value is the high end of '%s' (held there)" % q[a[0]:b[1]])
            if lo < v < hi:
                return dict(lo=lo, typ=v, hi=hi, kind="range", why="quote range '%s' around the value" % q[a[0]:b[1]])
        # labelled: '0.8 min 1 typ', '1 typ 1.2 max'
        lab = {}
        for m in re.finditer(r"(%s)\s*(min|typ|max)\b" % _NUM, q):
            lab.setdefault(m.group(2), float(m.group(1)) * sc)
        if "typ" in lab and _close(lab["typ"], v) and ("min" in lab or "max" in lab):
            lo, hi = lab.get("min"), lab.get("max")
            if lo is not None and hi is not None and lo <= v <= hi:
                return dict(lo=lo, typ=v, hi=hi, kind="range", why="quote labelled min/typ/max")
            if lo is not None and lo <= v:
                return dict(lo=lo, typ=v, hi=v, kind="min_only", why="quote gives min %g and typ only: high side "
                            "held at typ (no max)" % lo)
            if hi is not None and hi >= v:
                return dict(lo=v, typ=v, hi=hi, kind="max_only", why="quote gives typ and max %g only: low side "
                            "held at typ (no min)" % hi)
    return dict(lo=v, typ=v, hi=v, kind="typ", why="typ only: no min/max in the quote, held at %g" % v)


def range_after(quote, label):
    """'... VBR 201 to 222 V at 1 mA ...', label 'VBR' -> (201, 222, matched text) or None."""
    m = re.search(re.escape(label) + r"\s*(?:=|:)?\s*(%s)\s*(?:to|-|\.\.)\s*(%s)" % (_NUM, _NUM), quote or "")
    if not m:
        m2 = re.search(re.escape(label) + r"\s*(?:=|:)?\s*(%s)\s+(%s)\s+(%s)" % (_NUM, _NUM, _NUM), quote or "")
        if not m2:
            return None
        a, b, c = (float(m2.group(i)) for i in (1, 2, 3))
        return (a, c, m2.group(0)) if a <= b <= c else None
    a, b = float(m.group(1)), float(m.group(2))
    return (a, b, m.group(0)) if a <= b else None


# ---------------------------------------------------------------------------------------------- leaves, expressions
class Leaf:
    __slots__ = ("id", "typ", "lo", "hi", "src", "label")

    def __init__(self, id, typ, lo=None, hi=None, src="", label=None):
        self.id, self.typ = id, float(typ)
        self.lo = float(typ if lo is None else lo)
        self.hi = float(typ if hi is None else hi)
        if not self.lo <= self.typ <= self.hi:
            raise ValueError("%s: typ %g outside %g..%g" % (id, self.typ, self.lo, self.hi))
        self.src, self.label = src, label or id

    @property
    def varies(self):
        return self.hi > self.lo

    def describe(self, x):
        if not self.varies or _close(x, self.typ):
            return None
        if self.src.startswith("part:") and self.typ:
            return "%s %+.3g%%" % (self.label, 100 * (x / self.typ - 1))
        end = "min" if _close(x, self.lo) else ("max" if _close(x, self.hi) else "")
        return "%s=%.6g%s" % (self.label, x, (" (%s)" % end) if end else "")

    @property
    def name(self):
        return self.label

    def eval(self, x):
        return x.get(self.id, self.typ)

    def leaves(self, out=None):
        out = {} if out is None else out
        out.setdefault(self.id, self)
        return out

    def __repr__(self):
        return "Leaf(%s %g [%g..%g])" % (self.id, self.typ, self.lo, self.hi)


class Expr:
    """expr string + bind {name: Leaf | Expr | float}."""

    def __init__(self, expr, bind, name=""):
        self.expr, self.bind, self.name = expr, bind, name
        self.code = compile(expr, "<%s>" % (name or expr), "eval")

    def leaves(self, out=None):
        """The inputs this expression uses (a bound name the expression never reads is left out)."""
        out = {} if out is None else out
        used = set(self.code.co_names)
        for k, v in self.bind.items():
            if k not in used:
                continue
            if isinstance(v, Leaf):
                if v.id in out and out[v.id] is not v and (out[v.id].lo, out[v.id].hi) != (v.lo, v.hi):
                    raise ValueError("leaf %s bound twice with different bounds" % v.id)
                out.setdefault(v.id, v)
            elif hasattr(v, "leaves"):
                v.leaves(out)
        return out

    def eval(self, x):
        """x: leaf id -> value (missing ids at typ)."""
        env = {}
        for k, v in self.bind.items():
            if isinstance(v, Leaf):
                env[k] = x.get(v.id, v.typ)
            elif hasattr(v, "eval"):
                env[k] = v.eval(x)
            else:
                env[k] = float(v)
        try:
            return float(eval(self.code, {"__builtins__": {}, **SAFE}, env))
        except ZeroDivisionError:
            return float("inf")


class Diff:
    """a - b as one evaluable thing (for joint comparisons)."""

    def __init__(self, a, b):
        self.a, self.b = a, b
        self.name = "%s - %s" % (getattr(a, "name", "a"), getattr(b, "name", "b"))

    def leaves(self, out=None):
        out = {} if out is None else out
        for e in (self.a, self.b):
            if hasattr(e, "leaves"):
                e.leaves(out)
        return out

    def eval(self, x):
        return _ev(self.a, x) - _ev(self.b, x)


class Const:
    def __init__(self, v, name=""):
        self.v, self.name = float(v), name

    def leaves(self, out=None):
        return {} if out is None else out

    def eval(self, x):
        return self.v


def _ev(e, x):
    return e.eval(x) if hasattr(e, "eval") else float(e)


def nominal(e):
    return _ev(e, {})


def worst_case(e):
    """Extreme value analysis. Returns dict(min, max, at_min, at_max (leaf id -> value), method, n_eval)."""
    leaves = [l for l in e.leaves().values() if l.varies]
    best_lo, best_hi = (nominal(e), {}), (nominal(e), {})
    n = 0
    if len(leaves) <= MAX_VERTEX_LEAVES:
        method = "all %d vertices of %d varying inputs" % (2 ** len(leaves), len(leaves))
        for combo in itertools.product(*[(l.lo, l.hi) for l in leaves]):
            x = {l.id: v for l, v in zip(leaves, combo)}
            y = e.eval(x)
            n += 1
            if y < best_lo[0]:
                best_lo = (y, x)
            if y > best_hi[0]:
                best_hi = (y, x)
    else:
        method = "sensitivity-sign corners (%d varying inputs, more than %d)" % (len(leaves), MAX_VERTEX_LEAVES)
        y0 = nominal(e)
        xl, xh = {}, {}
        for l in leaves:
            h = (l.hi - l.lo) * 1e-3
            d = e.eval({l.id: min(l.typ + h, l.hi)}) - e.eval({l.id: max(l.typ - h, l.lo)})
            xl[l.id], xh[l.id] = (l.lo, l.hi) if d >= 0 else (l.hi, l.lo)
        for x in (xl, xh):
            y = e.eval(x)
            n += 1
            if y < best_lo[0]:
                best_lo = (y, x)
            if y > best_hi[0]:
                best_hi = (y, x)
        del y0
    return dict(min=best_lo[0], max=best_hi[0], at_min=best_lo[1], at_max=best_hi[1], method=method, n_eval=n,
                leaves=leaves)


def _draw(rng, l, k):
    if not l.varies:
        return l.typ
    for _ in range(1000):
        z = rng.gauss(0.0, 1.0)
        x = l.typ + z * ((l.typ - l.lo) if z < 0 else (l.hi - l.typ)) / k
        if l.lo <= x <= l.hi:
            return x
    return min(max(x, l.lo), l.hi)


def monte_carlo(e, n=4000, seed=1, k=3.0, key="", split=None):
    """Seeded Monte Carlo. split: (a, b) evaluate a - b with a and b drawn independently (no shared variable).
    Returns dict(n, mean, sigma, lo3, hi3, min, max, samples)."""
    rng = random.Random("%s:%s" % (seed, key))
    ys = []
    if split:
        a, b = split
        la = [l for l in a.leaves().values()]
        lb = [l for l in b.leaves().values()]
        for _ in range(n):
            xa = {l.id: _draw(rng, l, k) for l in la}
            xb = {l.id: _draw(rng, l, k) for l in lb}
            ys.append(_ev(a, xa) - _ev(b, xb))
    else:
        ls = list(e.leaves().values())
        for _ in range(n):
            ys.append(e.eval({l.id: _draw(rng, l, k) for l in ls}))
    mean = sum(ys) / n
    sd = math.sqrt(sum((y - mean) ** 2 for y in ys) / (n - 1)) if n > 1 else 0.0
    return dict(n=n, mean=mean, sigma=sd, lo3=mean - 3 * sd, hi3=mean + 3 * sd, min=min(ys), max=max(ys),
                samples=ys, k=k, seed=seed)


def corner_text(leaves, x):
    parts = []
    for l in leaves:
        if l.id in x:
            d = l.describe(x[l.id])
            if d:
                parts.append(d)
    return ", ".join(parts) or "all at typ"

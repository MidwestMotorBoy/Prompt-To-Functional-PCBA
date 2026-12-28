"""Tolerance spread of every expect() and declared threshold window: worst case (extreme values) and Monte Carlo.

sim.json entry (all keys but kind optional; see checks/README_spread.md):
 {"kind": "spread", "name": "spread",
  "policy": {"R": "1%", "C": "10%", "L": "20%"},      tolerance of a part whose value, MPN and Notes state none
  "mc": {"n": 4000, "seed": 1, "k": 3},                k: a tolerance is k sigma (3)
  "gate": "wc",                                        which rows are hard: "wc" (MC rows warn), "mc", "both", "none"
  "params": {"V3": {"typ": 3.3, "min": 3.2, "max": 3.4, "source": "..."},
             "VBR": {"quote": "TVS/standoff/SMAJ180A", "label": "VBR", "source": "..."},
             "OVLO": {"card": "LT3757/ovlo_frac"}},
  "facts": {"LT3757.VFB": {"min": 1.569, "max": 1.631, "source": "..."}},       override a fact's bounds
  "expects": {"Boost/HV": {"window": [164, 178], "why": "README error budget"},  extra window for one expect
              "Some/expect": {"skip": "why"}},
  "windows": [{"id": "ovp", "name": "OVP clamp level", "unit": "V",
               "expr": "VBR + VFB * (1 + Rs / Rbot)",
               "bind": {"VBR": "param:VBR", "VFB": "LT3757.VFB", "Rs": "R218", "Rbot": "R212"},
               "range": [190, 240],
               "require": [{"gt": "expect:Boost/HV", "mode": "independent", "why": "..."},
                           {"lt": "rating:C208", "why": "..."}]}]}
A binding is a part reference (value and tolerance), PART.FACT (limits fact, bounds from its quote), param:NAME,
card:CARD/path (controller card min/typ/max), expect:NAME or window:ID (that expression, evaluated on the same
inputs), rating:REF / rating_a:REF (voltage / current rating in a part's value text, exact), absmax:PART/PIN,
net_max:NET, limit:PART/path/to/number (any number in a limits file), or a number. A require
value may also be an expression over the window's own bind names ("V3 + 0.3").
mode "joint" (default): both sides on the same inputs (a part shared by both is at one value); "independent": the
worst case of one side against the worst case of the other.
"""
import json, os, re
from simlib import values
from simlib.design import card as load_card
from simlib import tolerance as T

PREFIX = re.compile(r"^(expect|window|param|card|rating|rating_a|absmax|net_max|limit):(.+)$")
UNIT_PREFIX = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "k": 1e3, "M": 1e6}


def _unit_scale(cls, unit):
    """Parts bound in an expect whose unit is pF, nF, uH, kohm...: their value in that unit (as kernel.expect does)."""
    u = (unit or "").strip()
    base = {"C": ("F",), "L": ("H",), "R": ("ohm", "Ω", "R")}.get(cls, ())
    for b in base:
        if u.endswith(b) and len(u) > len(b) and u[:-len(b)] in UNIT_PREFIX:
            return 1.0 / UNIT_PREFIX[u[:-len(b)]], u
    return 1.0, ""


class Ctx:
    def __init__(self, entry, d):
        self.entry, self.d = entry, d
        self.policy = entry.get("policy", {"R": "1%", "C": "10%", "L": "20%"})
        self.leaves = {}
        self.windows = {w.get("id", w["name"]): w for w in entry.get("windows", [])}
        self.built = {}
        self.limits = dict(d.limits)
        ld = os.path.join(d.path, "limits")
        if os.path.isdir(ld):                      # also by file stem: limits/TVS.json is part "TVS diodes"
            for f in os.listdir(ld):
                if f.endswith(".json"):
                    self.limits.setdefault(f[:-5], json.load(open(os.path.join(ld, f))))
        self.held = {}                             # leaf id -> why it is held (typ only, bound)

    def leaf(self, l):
        if l.id in self.leaves:
            return self.leaves[l.id]
        self.leaves[l.id] = l
        return l

    # ------------------------------------------------------------------ bindings
    def part(self, ref, unit):
        c = self.d.netlist["comps"][ref]
        cls = T.part_class(c["lib"])
        v = values.parse(c["value"])
        sc, u = _unit_scale(cls, unit)
        lid = ref + ("[%s]" % u if u else "")
        if lid in self.leaves:
            return self.leaves[lid]
        t = T.part_tolerance(c, self.policy, v)
        if t is None:
            self.held[lid] = "%s: no tolerance found and no policy for its class: held at nominal" % ref
            return self.leaf(T.Leaf(lid, v * sc, src="part:none", label=ref))
        lo, hi, src = t
        return self.leaf(T.Leaf(lid, v * sc, v * sc * (1 - lo), v * sc * (1 + hi),
                                src="part: %s -%g/+%g %% from %s" % (ref, lo * 100, hi * 100, src), label=ref))

    def fact(self, spec):
        part, name = spec.split(".", 1)
        if spec in self.leaves:
            return self.leaves[spec]
        L = self.limits.get(part)
        if not L or name not in L.get("facts", {}):
            raise KeyError("no fact %s in limits/" % spec)
        f = L["facts"][name]
        ov = self.entry.get("facts", {}).get(spec)
        if ov:
            lo, hi, ty = ov.get("min", f["value"]), ov.get("max", f["value"]), ov.get("typ", f["value"])
            src = "fact %s: sim.json bounds %g..%g (%s)" % (spec, lo, hi, ov.get("source", "no source given"))
            kind = "override"
        else:
            b = T.fact_bounds(f["value"], f.get("quote", ""))
            lo, ty, hi, kind = b["lo"], b["typ"], b["hi"], b["kind"]
            src = "fact %s: %s" % (spec, b["why"])
        if "UNVERIFIED" in (f.get("quote") or ""):
            src += " [quote marked UNVERIFIED]"
        if kind in ("typ", "is_min", "is_max", "min_only", "max_only"):
            self.held[spec] = src
        return self.leaf(T.Leaf(spec, ty, lo, hi, src=src, label=spec))

    def param(self, name):
        lid = "param:" + name
        if lid in self.leaves:
            return self.leaves[lid]
        p = self.entry.get("params", {}).get(name)
        if p is None:
            raise KeyError("no param %s in the spread entry" % name)
        lo = ty = hi = None
        why = p.get("source", "")
        if "quote" in p:
            obj = self._path(self.limits, p["quote"])
            r = T.range_after(obj.get("quote", ""), p["label"])
            if r is None:
                raise ValueError("param %s: no '%s a to b' range in the quote of %s" % (name, p["label"], p["quote"]))
            lo, hi = r[0], r[1]
            ty = (lo + hi) / 2
            why = "limits %s quote '%s'%s%s" % (p["quote"], r[2], " [UNVERIFIED]" if "UNVERIFIED" in obj.get("quote", "") else "",
                                                ("; " + why) if why else "")
        elif "card" in p:
            cname, path = p["card"].split("/", 1)
            obj = self._path(load_card(cname), path)
            ty = obj.get("typ", obj.get("assumed"))
            lo, hi = obj.get("min", ty), obj.get("max", ty)
            why = "card %s %s min/typ/max %s/%s/%s (p.%s)%s" % (cname, path, obj.get("min", "-"), ty, obj.get("max", "-"),
                                                                obj.get("page", "?"), ("; " + why) if why else "")
            if "min" not in obj or "max" not in obj:
                self.held[lid] = "card %s %s: one side not given, held at typ" % (cname, path)
        lo = p.get("min", lo)
        hi = p.get("max", hi)
        ty = p.get("typ", ty if ty is not None else ((lo + hi) / 2 if lo is not None and hi is not None else None))
        if ty is None:
            raise ValueError("param %s needs typ (or min and max)" % name)
        lo = ty if lo is None else lo
        hi = ty if hi is None else hi
        if lo == hi:
            self.held[lid] = "param %s: fixed at %g (%s)" % (name, ty, why or "no source")
        return self.leaf(T.Leaf(lid, ty, lo, hi, src="param %s: %s" % (name, why or "sim.json, no source"), label=name))

    @staticmethod
    def _path(root, path):
        keys = path.split("/")
        obj = root
        for k in keys:
            if isinstance(obj, list) and k.isdigit() and int(k) < len(obj):
                obj = obj[int(k)]
            elif isinstance(obj, dict) and k in obj:
                obj = obj[k]
            else:
                raise KeyError("no %s in %s" % (k, path))
        return obj

    def const(self, kind, arg):
        if kind == "rating":
            v = self.d.netlist["comps"][arg]["value"]
            m = re.search(r"(\d+(?:\.\d+)?)\s*V\b", v)
            if not m:
                raise ValueError("%s value %r has no voltage rating" % (arg, v))
            return T.Const(float(m.group(1)), "%s rating %s V" % (arg, m.group(1)))
        if kind == "rating_a":
            v = self.d.netlist["comps"][arg]["value"]
            m = re.search(r"(\d+(?:\.\d+)?)\s*A\b", v)
            if not m:
                raise ValueError("%s value %r has no current rating" % (arg, v))
            return T.Const(float(m.group(1)), "%s current rating %s A (value text)" % (arg, m.group(1)))
        if kind == "limit":
            obj = self._path(self.limits, arg)
            if not isinstance(obj, (int, float)):
                raise ValueError("limit:%s is not a number" % arg)
            return T.Const(obj, "limits %s = %g" % (arg, obj))
        if kind == "absmax":
            part, pin = arg.split("/", 1)
            for a in self.limits[part].get("abs_max", []):
                if pin in a["pins"] and not a.get("follows") and not a.get("ref"):
                    return T.Const(a["max_v"], "%s %s abs max %g V" % (part, pin, a["max_v"]))
                if pin in a["pins"] and a.get("ref"):
                    return T.Const(a["max_v"], "%s %s-%s abs max %g V" % (part, pin, a["ref"], a["max_v"]))
            raise KeyError("no abs_max row for %s" % arg)
        if kind == "net_max":
            n = self.d.constraints.get("nets", {}).get(arg, {})
            if "max_v" not in n:
                raise KeyError("net %s has no declared max_v" % arg)
            return T.Const(n["max_v"], "net %s declared max_v %g V" % (arg, n["max_v"]))
        raise KeyError(kind)

    def bind(self, spec, unit, local=None, stack=()):
        if isinstance(spec, (int, float)):
            return T.Const(spec, "%g" % spec)
        s = str(spec).strip()
        if local and s in local:
            return local[s]
        m = PREFIX.match(s)
        if m:
            kind, arg = m.groups()
            if kind == "expect":
                return self.expect_expr(arg, stack)
            if kind == "window":
                return self.window_expr(arg, stack)
            if kind == "param":
                return self.param(arg)
            if kind == "card":
                cname, path = arg.split("/", 1)
                pname = "card:" + arg
                self.entry.setdefault("params", {}).setdefault(pname, {"card": arg})
                return self.param(pname)
            return self.const(kind, arg)
        if s in self.d.netlist["comps"]:
            return self.part(s, unit)
        if "." in s and s.split(".")[0] in self.limits:
            return self.fact(s)
        if s in self.entry.get("params", {}):
            return self.param(s)
        try:
            return T.Const(values.parse(s), s)
        except ValueError:
            pass
        if local is not None:                      # an expression over the local bind names
            return T.Expr(s, dict(local), name=s)
        raise KeyError("cannot bind %r" % spec)

    def expr(self, expr, bind, unit, name, stack=()):
        if name in stack:
            raise ValueError("circular reference: %s" % " -> ".join(stack + (name,)))
        b = {k: self.bind(v, unit, stack=stack + (name,)) for k, v in bind.items()}
        return T.Expr(expr, b, name=name)

    def expect_expr(self, name, stack=()):
        key = "expect:" + name
        if key not in self.built:
            e = self.d.constraints.get("expect", {}).get(name)
            if e is None:
                raise KeyError("no expect %s in constraints.json" % name)
            self.built[key] = self.expr(e["expr"], e["bind"], e.get("unit", ""), key, stack)
        return self.built[key]

    def window_expr(self, wid, stack=()):
        key = "window:" + wid
        if key not in self.built:
            w = self.windows.get(wid)
            if w is None:
                raise KeyError("no window %s in the spread entry" % wid)
            self.built[key] = self.expr(w["expr"], w.get("bind", {}), w.get("unit", ""), key, stack)
        return self.built[key]


# ---------------------------------------------------------------------------------------------- rows
def _fmt(v, unit=""):
    return ("%.5g %s" % (v, unit)).strip()


def _sources(ctx, e):
    ls = sorted(e.leaves().values(), key=lambda l: l.id)
    var = [l.src for l in ls if l.varies]
    held = [ctx.held[l.id] for l in ls if l.id in ctx.held]
    s = "inputs: " + ("; ".join(var) if var else "none varies")
    if held:
        s += " | held: " + "; ".join(held)
    return s


def _range_rows(ctx, label, metric, e, lo, hi, unit, why, hard_wc, hard_mc, mc, key):
    wc = T.worst_case(e)
    m = T.monte_carlo(e, mc["n"], mc["seed"], mc["k"], key)
    leaves = wc["leaves"]
    beyond = m["min"] < wc["min"] - 1e-12 * abs(wc["min"]) or m["max"] > wc["max"] + 1e-12 * abs(wc["max"])
    wmin, wmax = min(wc["min"], m["min"]), max(wc["max"], m["max"])
    note_wc = "%s; %s" % (wc["method"], _sources(ctx, e))
    if beyond:
        note_wc = "NOT MONOTONIC: Monte Carlo found values beyond the vertices, worst case widened to them; " + note_wc
    lt = "%s .. %s%s" % (_fmt(lo), _fmt(hi, unit), (" (%s)" % why) if why else "")
    inside = sum(lo <= y <= hi for y in m["samples"]) / m["n"]
    clamp = ""
    if m["lo3"] < wmin or m["hi3"] > wmax:        # a skewed input: mean +- 3 sigma beyond what any corner can give
        clamp = "; mean +- 3 sigma (%.6g .. %.6g) reaches past the worst case and is clamped to it" % (m["lo3"], m["hi3"])
        m["lo3"], m["hi3"] = max(m["lo3"], wmin), min(m["hi3"], wmax)
    note_mc = "N=%d seed=%s split-normal, tolerance = %g sigma, truncated; mean %.6g, sigma %.4g, sample min %.6g max " \
              "%.6g; %.2f %% of samples inside%s" % (m["n"], m["seed"], m["k"], m["mean"], m["sigma"], m["min"],
                                                     m["max"], 100 * inside, clamp)
    base = {"check": label, "unit": unit}
    return [
        dict(base, metric=metric + " wc_min", corner=T.corner_text(leaves, wc["at_min"]), value=wmin, limit=lo,
             limit_text=">= " + lt, margin=wmin - lo, **{"pass": wmin >= lo}, hard=hard_wc, note=note_wc),
        dict(base, metric=metric + " wc_max", corner=T.corner_text(leaves, wc["at_max"]), value=wmax, limit=hi,
             limit_text="<= " + lt, margin=hi - wmax, **{"pass": wmax <= hi}, hard=hard_wc, note=note_wc),
        dict(base, metric=metric + " mc_-3s", corner="monte carlo", value=m["lo3"], limit=lo, limit_text=">= " + lt,
             margin=m["lo3"] - lo, **{"pass": m["lo3"] >= lo}, hard=hard_mc, note=note_mc),
        dict(base, metric=metric + " mc_+3s", corner="monte carlo", value=m["hi3"], limit=hi, limit_text="<= " + lt,
             margin=hi - m["hi3"], **{"pass": m["hi3"] <= hi}, hard=hard_mc, note=note_mc),
    ]


def _require_rows(ctx, label, wid, a, req, unit, hard_wc, hard_mc, mc):
    rel = "gt" if "gt" in req else "lt"
    other = req[rel]
    b = ctx.bind(other, unit, local=req.get("_local"))
    mode = req.get("mode", "joint")
    bname = getattr(b, "name", str(other))
    sym = ">" if rel == "gt" else "<"
    metric = "%s %s %s" % (wid, sym, req.get("label", other if isinstance(other, str) else _fmt(other)))
    hw = req.get("hard", hard_wc)
    hm = req.get("hard", True) and hard_mc
    why = req.get("why", "")
    f = T.Diff(a, b) if rel == "gt" else T.Diff(b, a)        # must stay > 0
    base = {"check": label, "unit": unit}
    rows = []
    if mode == "joint":
        wc = T.worst_case(f)
        x = wc["at_min"]
        av, bv = a.eval(x), (b.eval(x) if hasattr(b, "eval") else float(b))
        m = T.monte_carlo(f, mc["n"], mc["seed"], mc["k"], "%s:%s" % (wid, metric))
        beyond = m["min"] < wc["min"]
        marg = min(wc["min"], m["min"])
        rows.append(dict(base, metric=metric + " wc", corner=T.corner_text(wc["leaves"], x), value=av, limit=bv,
                         limit_text="%s %s at the same corner (joint: shared inputs at one value)%s" % (
                             sym, _fmt(bv, unit), ("; " + why) if why else ""),
                         margin=marg, **{"pass": marg > 0}, hard=hw,
                         note=("NOT MONOTONIC (MC beyond vertices); " if beyond else "") + "%s; %s; %s" % (
                             wc["method"], "other side: " + bname, _sources(ctx, f))))
    else:
        wa, wb = T.worst_case(a), T.worst_case(b) if hasattr(b, "leaves") else None
        if rel == "gt":
            av, ax = wa["min"], wa["at_min"]
            bv, bx = (wb["max"], wb["at_max"]) if wb else (float(b), {})
            marg = av - bv
        else:
            av, ax = wa["max"], wa["at_max"]
            bv, bx = (wb["min"], wb["at_min"]) if wb else (float(b), {})
            marg = bv - av
        m = T.monte_carlo(f, mc["n"], mc["seed"], mc["k"], "%s:%s" % (wid, metric),
                          split=(a, b) if rel == "gt" else (b, a))
        rows.append(dict(base, metric=metric + " wc", corner="this: %s | other: %s" % (
            T.corner_text(wa["leaves"], ax), T.corner_text(wb["leaves"], bx) if wb else "fixed"),
            value=av, limit=bv, limit_text="%s %s (independent: worst of each side)%s" % (
                sym, _fmt(bv, unit), ("; " + why) if why else ""),
            margin=marg, **{"pass": marg > 0}, hard=hw,
            note="other side: %s; %s" % (bname, _sources(ctx, T.Diff(a, b)))))
    rows.append(dict(base, metric=metric + " mc_-3s", corner="monte carlo", value=m["lo3"], limit=0.0,
                     limit_text="(this - other) mean - 3 sigma > 0 (%s)" % mode, margin=m["lo3"],
                     **{"pass": m["lo3"] > 0}, hard=hm,
                     note="N=%d seed=%s; difference mean %.5g sigma %.4g, sample min %.5g; %.2f %% of samples fail" % (
                         m["n"], m["seed"], m["mean"], m["sigma"], m["min"],
                         100 * sum(y <= 0 for y in m["samples"]) / m["n"])))
    return rows


def run(entry, d, deck_dir=None):
    label = entry.get("name", "spread")
    ctx = Ctx(entry, d)
    mc = dict(n=4000, seed=1, k=3.0)
    mc.update(entry.get("mc", {}))
    gate = entry.get("gate", "wc")
    hard_wc, hard_mc = gate in ("wc", "both"), gate in ("mc", "both")
    rows = []
    over = entry.get("expects", {})
    for name, e in sorted(d.constraints.get("expect", {}).items()):
        o = over.get(name, {})
        unit = e.get("unit", "")
        if o.get("skip"):
            rows.append(dict(check=label, metric=name + " skipped", corner="", value=None, limit=None,
                             limit_text="skipped", margin=None, hard=False, note=o["skip"], **{"pass": None}))
            continue
        ex = ctx.expect_expr(name)
        nom = T.nominal(ex)
        tgt, tol = e["target"], e["tol"]
        lo, hi = tgt * (1 - tol), tgt * (1 + tol)
        if lo > hi:
            lo, hi = hi, lo
        hw = o.get("hard", hard_wc)
        rows.append(dict(check=label, metric=name + " nominal", corner="all at typ", value=nom, limit=tgt,
                         limit_text="%s +-%g %% (expect)" % (_fmt(tgt, unit), tol * 100), unit=unit,
                         margin=tol * abs(tgt) - abs(nom - tgt), **{"pass": abs(nom - tgt) <= tol * abs(tgt)},
                         hard=True, note="expr %s" % e["expr"]))
        rows += _range_rows(ctx, label, name, ex, lo, hi, unit, "expect %g +-%g %%" % (tgt, tol * 100), hw,
                            o.get("hard", True) and hard_mc, mc, name)
        if "window" in o:
            wl, wh = o["window"]
            rows += _range_rows(ctx, label, name + " [sim.json]", ex, wl, wh, unit, o.get("why", "sim.json window"),
                                hw, o.get("hard", True) and hard_mc, mc, name + "[w]")
    for wid, w in ctx.windows.items():
        unit = w.get("unit", "")
        ex = ctx.window_expr(wid)
        hw = w.get("hard", hard_wc)
        hm = w.get("hard", True) and hard_mc
        rows.append(dict(check=label, metric=wid + " nominal", corner="all at typ", value=T.nominal(ex), limit=None,
                         limit_text="(window: %s)" % w["name"], unit=unit, margin=None, hard=False,
                         note="expr %s; %s%s" % (w["expr"], (w["why"] + "; ") if w.get("why") else "", _sources(ctx, ex)),
                         **{"pass": None}))
        if "range" in w:
            rows += _range_rows(ctx, label, wid, ex, w["range"][0], w["range"][1], unit, w.get("range_why", ""),
                                hw, hm, mc, wid)
        local = {k: v for k, v in ex.bind.items()}
        for req in w.get("require", []):
            req = dict(req, _local=local)
            rows += _require_rows(ctx, label, wid, ex, req, unit, hw, hm, mc)
    for r in rows:
        r.setdefault("note", "")
        for k in ("value", "limit", "margin"):
            if isinstance(r.get(k), float):
                r[k] = float("%.9g" % r[k])
    return rows

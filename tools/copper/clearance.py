"""clearance.py - the clearance KiCad's DRC asks between two nets, from the board's own files (no pcbnew needed).

  C = Clearances(pro, dru, nets, netclass=None)
      nets: the board's net names. netclass: {net: "HV,HighCurrent"} as KiCad reports it (edump.py), else the patterns
      and assignments of the .kicad_pro are matched here
  C.clr(a, b, pad_a=False, pad_b=False)   mm between copper of net a and copper of net b (a pad, or a track / via)
  C.multi          True when some pair of nets needs more than the one clearance (plus the HighCurrent-to-signal rule)
                   the planner, router and cleanup already know: only then do they use this file, so a board with one
                   clearance gives the same result with or without it. EROUTE_CLASS_CLR=0 switches it off.
  C.max            the largest clearance between any two nets

As KiCad does it: the last .kicad_dru clearance rule that matches the pair (tried both ways round) decides; with no
matching rule the larger of the two nets' class clearances; never under the board minimum. A net in several classes
takes the clearance of the class with the highest priority (lowest number) that sets one.
Conditions understood: hasNetclass, hasExactNetclass, NetClass, NetName, Net, Type with == != && || ! and brackets. A rule
with anything else in its condition (areas, footprints, layers) is not applied unless the parts understood already
decide it; one that asks for more than the board clearance is named in C.skipped, and the tools print it.
A rule limited to some layers is held on all of them."""
import fnmatch, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stack

BIG_CLASSES = ("HighCurrent", "Power", "GND", "GateDrive", "Kelvin")     # not "small signals" (the router's own rule)
_TOK = re.compile(r"\s*(?:(&&|\|\||==|!=|<=|>=|[!()<>,])|'([^']*)'|([A-Za-z_][\w.]*)|([0-9.]+\s*(?:mm|mil|deg)?))")


def _tokens(s):
    out = []; i = 0; s = s.rstrip()
    while i < len(s):
        m = _TOK.match(s, i)
        if not m: return None
        op, st, idn, num = m.groups(); i = m.end()
        out.append(("op", op) if op else ("str", st) if st is not None else ("id", idn) if idn else ("num", num))
    return out


class _Eval:
    """three-valued evaluation (True, False, None = cannot tell) of one rule condition for one pair of items"""
    def __init__(self, toks, items): self.t = toks; self.i = 0; self.it = items
    def peek(self, op): return self.i < len(self.t) and self.t[self.i] == ("op", op)
    def eat(self, op):
        if self.peek(op): self.i += 1; return True
        return False
    def run(self):
        v = self.or_()
        return v if self.i == len(self.t) else None
    def or_(self):
        v = self.and_()
        while self.eat("||"):
            w = self.and_(); v = True if (v is True or w is True) else None if (v is None or w is None) else False
        return v
    def and_(self):
        v = self.cmp_()
        while self.eat("&&"):
            w = self.cmp_(); v = False if (v is False or w is False) else None if (v is None or w is None) else True
        return v
    def cmp_(self):
        a = self.val()
        for op in ("==", "!=", "<=", ">=", "<", ">"):
            if self.eat(op):
                b = self.val()
                if op not in ("==", "!=") or a is None or b is None: return None
                r = self.same(a, b)
                return r if op == "==" or r is None else not r
        return a if isinstance(a, bool) else None
    def same(self, a, b):
        if isinstance(a, bool) or isinstance(b, bool): return a == b if type(a) is type(b) else None
        if "type" in (a[0], b[0]):                     # zones are not told apart here: such a rule is named, not guessed
            t = b if a[0] == "type" else a; return a[1] == b[1] if t[1] in ("Pad", "Track", "Via") else None
        if a[0] == "cls" and b[0] == "cls": return a[1] == b[1]
        for x, y in ((a, b), (b, a)):
            if x[0] == "cls": return any(fnmatch.fnmatchcase(c, y[1]) for c in x[1]) or fnmatch.fnmatchcase(",".join(x[1]), y[1])
        if a[0] == "str" and b[0] == "str": return a[1] == b[1]
        s, v = (a, b) if a[0] == "str" else (b, a)
        return fnmatch.fnmatchcase(v[1], s[1]) if s[0] == "str" else a[1] == b[1]
    def val(self):
        if self.eat("!"):
            v = self.val(); return (not v) if isinstance(v, bool) else None
        if self.eat("("):
            v = self.or_(); return v if self.eat(")") else None
        if self.i >= len(self.t): return None
        k, s = self.t[self.i]; self.i += 1
        if k == "str": return ("str", s)
        if k != "id": return None
        args = None
        if self.eat("("):
            args = []
            while self.i < len(self.t) and not self.eat(")"):
                if self.t[self.i][0] == "str": args.append(self.t[self.i][1])
                self.i += 1
        who, _, prop = s.partition("."); it = self.it.get(who)
        if it is None: return None
        if args is not None:
            if prop == "hasNetclass" and len(args) == 1: return any(fnmatch.fnmatchcase(c, args[0]) for c in it["cls"])
            if prop == "hasExactNetclass" and len(args) == 1: return ",".join(it["cls"]) == args[0]
            return None
        if prop == "Type": return ("type", it["type"])
        if prop in ("Net", "NetName"): return ("val", it["net"])
        if prop in ("NetClass", "Net_Class"): return ("cls", it["cls"])
        return None


class Clearances:
    def __init__(self, pro, dru, nets, netclass=None, base=None):
        P = json.load(open(pro, encoding="utf-8")) if pro and os.path.exists(pro) else {}
        NS = P.get("net_settings") or {}
        self.min = float(P.get("board", {}).get("design_settings", {}).get("rules", {}).get("min_clearance", 0) or 0)
        self.C = {c.get("name"): c for c in NS.get("classes") or []}
        self._pats = [(p["pattern"], p["netclass"]) for p in NS.get("netclass_patterns") or []]
        self._asg = NS.get("netclass_assignments") or {}
        R = stack.rules(pro, dru); self.base = R["clr"] if base is None else base; self._hc = R["hc_clr"]
        self.nets = sorted({n for n in nets if n}); self._cls = {}; self._memo = {}
        for n in [""] + self.nets:
            s = (netclass or {}).get(n)
            cs = [c for c in s.split(",") if c] if s else self._match(n)
            self._cls[n] = tuple(sorted([c for c in cs if c != "Default"] or ["Default"], key=lambda c: self.C.get(c, {}).get("priority", 1 << 30)))
        self.rules = []; self.skipped = []; self._byname = False
        if dru and os.path.exists(dru):
            txt = "\n".join(l for l in open(dru, encoding="utf-8").read().splitlines() if not l.strip().startswith("#"))
            for m in re.finditer(r"\(rule\s", txt):
                body = stack._block(txt[m.start():], "(rule"); c = re.search(r'\(condition\s+"(.*?)"\s*\)', body, re.S)
                v = re.search(r"\(constraint\s+clearance\b[^()]*(?:\([^()]*\)[^()]*)*?\(min\s+([0-9.]+\s*(?:mm|mil)?)\)", body)
                v = stack._num(v.group(1)) if v else None
                if v is None or re.search(r"\(severity\s+ignore\)", body): continue
                nm = re.match(r'\(rule\s+(?:"([^"]*)"|(\S+))', body); nm = nm.group(1) or nm.group(2)
                toks = _tokens(c.group(1)) if c else []
                if toks is None: self._skip(nm, v); continue
                if any(k == "id" and s.endswith((".NetName", ".Net")) for k, s in toks): self._byname = True
                self.rules.append((nm, v, toks))
        self.sigs = sorted({self.sig(n) for n in [""] + self.nets})
        self._rep = {}
        for n in [""] + self.nets: self._rep.setdefault(self.sig(n), []).append(n)
        self.max = max([self.base] + [self.sclr(a, b, pa, pb) for a in self.sigs for b in self.sigs for pa in (0, 1) for pb in (0, 1)])
        self.multi = os.environ.get("EROUTE_CLASS_CLR", "") != "0" and any(
            self.sclr(a, b, pa, pb) > self._known(a, b, pa or pb) + 1e-6 for a in self.sigs for b in self.sigs for pa in (0, 1) for pb in (0, 1))

    def _skip(self, nm, v):
        if v > max(self.base, self.min) + 1e-6 and nm not in self.skipped: self.skipped.append(nm)

    def _match(self, n):
        a = self._asg.get(n); out = [a] if isinstance(a, str) else list(a or [])
        for pat, c in self._pats:
            hit = fnmatch.fnmatchcase(n, pat)
            if not hit:
                try: hit = re.fullmatch(pat, n) is not None
                except re.error: pass
            if hit and c not in out: out.append(c)
        return out

    def sig(self, n):
        """nets with the same signature have the same clearances: the net's classes (and its name when a rule asks for names)"""
        cs = self._cls.get(n)
        if cs is None: cs = self._cls[n] = self._cls[""]        # a net this board does not have: Default
        return (cs, n if self._byname else "")

    def _known(self, a, b, pad):
        """what the tools held before this file: the board clearance, and hc_clr between HighCurrent and small-signal copper that is no pad"""
        if pad: return self.base
        hc = lambda s: any("HighCurrent" in c for c in s[0]); small = lambda s: not any(k in c for c in s[0] for k in BIG_CLASSES)
        return max(self.base, self._hc) if (hc(a) and small(b)) or (hc(b) and small(a)) else self.base

    def _own(self, s):
        for c in s[0]:
            v = self.C.get(c, {}).get("clearance")
            if v is not None: return float(v)
        return float(self.C.get("Default", {}).get("clearance") or 0)

    def sclr(self, sa, sb, pad_a=False, pad_b=False):
        key = (sa, sb, bool(pad_a), bool(pad_b))
        if key in self._memo: return self._memo[key]
        def one(ta, tb):
            na = sa[1] or "\0a"; nb = sb[1] or "\0b"       # two different nets
            A = dict(net=na, cls=sa[0], type=ta); B = dict(net=nb, cls=sb[0], type=tb)
            for nm, v, toks in reversed(self.rules):
                r = [True] if not toks else [_Eval(toks, i).run() for i in (dict(A=A, B=B), dict(A=B, B=A))]
                if True in r: return max(v, self.min)
                if None in r: self._skip(nm, v)
            return max(self._own(sa), self._own(sb), self.min)
        v = max(one(ta, tb) for ta in (("Pad",) if pad_a else ("Track", "Via")) for tb in (("Pad",) if pad_b else ("Track", "Via")))
        self._memo[key] = v; return v

    def clr(self, a, b, pad_a=False, pad_b=False): return self.sclr(self.sig(a), self.sig(b), pad_a, pad_b)

    def text(self):
        by = {}
        for s in self.sigs:
            low = min(self.sclr(s, t, 0, 0) for t in self.sigs)
            if low > self.base + 1e-6: by.setdefault(low, []).extend(n for n in self._rep[s] if n)
        t = "; ".join("%g mm round %s" % (v, " ".join(ns)) for v, ns in sorted(by.items(), reverse=True))
        return "clearances by net class: base %g mm%s%s" % (self.base, "; " + t if t else ", up to %g mm between some nets" % self.max,
                                                             "; rules not understood, not held: " + ", ".join(self.skipped) if self.skipped else "")


def of_board(base, nets, netclass=None, clr=None):
    """Clearances from <base>.kicad_pro / .kicad_dru, else the board pack's template ($BOARD_TEMPLATE_DIR); None when neither is there"""
    tpl = os.environ.get("BOARD_TEMPLATE_DIR")
    def pick(ext):
        for b in ([base] if base else []) + ([os.path.join(tpl, "board")] if tpl else []):
            if os.path.exists(b + ext): return b + ext
    pro = pick(".kicad_pro")
    return Clearances(pro, pick(".kicad_dru"), nets, netclass, clr) if pro else None


if __name__ == "__main__":      # clearance.py <board without extension> <dump.json>: the clearances, as the tools read them
    D = json.load(open(sys.argv[2])); C = of_board(sys.argv[1], [p["net"] for p in D["pads"]], D.get("netclass"))
    print("more than one clearance: %s" % C.multi); print(C.text())

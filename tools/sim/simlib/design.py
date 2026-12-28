"""What a check can read about a design: netlist part values, constraints, limits facts, controller cards, sim.json."""
import json, os
from simlib import values

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Design:
    def __init__(self, path, out="out", overrides=None):
        self.overrides = dict(overrides or {})          # part ref -> value string: try a change before editing top.py
        self.path = os.path.abspath(path)
        self.name = os.path.basename(self.path.rstrip("/"))
        self.out = os.path.join(self.path, out)
        self.netlist = json.load(open(os.path.join(self.out, "netlist.json")))
        for ref, v in self.overrides.items():          # the whole value string is replaced: '56k', '1u 250V'
            if ref not in self.netlist["comps"]:
                raise KeyError("--set %s: no such part in %s" % (ref, self.name))
            self.netlist["comps"][ref] = dict(self.netlist["comps"][ref], value=v)
        cp = os.path.join(self.out, "constraints.json")
        self.constraints = json.load(open(cp)) if os.path.exists(cp) else {}
        sp = os.path.join(self.path, "sim.json")
        self.spec = json.load(open(sp)) if os.path.exists(sp) else None
        self.limits = {}
        ld = os.path.join(self.path, "limits")
        if os.path.isdir(ld):
            for f in sorted(os.listdir(ld)):
                if f.endswith(".json"):
                    d = json.load(open(os.path.join(ld, f)))
                    self.limits[d.get("part", f[:-5])] = d

    def value(self, ref):
        """Part value in base units from the netlist (R in ohm, C in F, L in H)."""
        c = self.netlist["comps"].get(ref)
        if c is None:
            raise KeyError("no part %s in %s netlist" % (ref, self.name))
        return values.parse(c["value"])

    def resolve(self, x):
        """A number, a part reference ('R212'), a series sum ('R209+R210+R211'), a parallel 'R1||R2', or a limits fact
        ('LT3757.VFB'). Returns a float."""
        if isinstance(x, (int, float)):
            return float(x)
        s = str(x).strip()
        if "||" in s:
            return 1.0 / sum(1.0 / self.resolve(t) for t in s.split("||"))
        if "+" in s:
            return sum(self.resolve(t) for t in s.split("+"))
        if "." in s and s.split(".")[0] in self.limits:
            part, fact = s.split(".", 1)
            return float(self.limits[part]["facts"][fact]["value"])
        if s in self.netlist["comps"]:
            return self.value(s)
        return values.parse(s)


def card(name):
    p = os.path.join(HERE, "cards", name + ".json")
    if not os.path.exists(p):
        raise KeyError("no controller card %s (tools/sim/cards/%s.json)" % (name, name))
    return json.load(open(p))

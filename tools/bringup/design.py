"""Load a design-as-code build (netlist.json, constraints.json, limits/, pin tables) and work out what bring-up needs:
which nets are rails and grounds, what each part does to DC (conductor, diode, FET, regulator, load), the resistor
network for predicting divider and pull-up voltages and resistance to ground, and the safe supply ceiling of a net.

Everything here is computed from the design files. Facts a netlist cannot tell (what a blank PD controller asks for,
whether an enable pin has an internal pull-up) come from the design's bringup/hints.json, read by plan.py.
"""
import glob, json, math, os, re

import numpy as np

from pins import pin_table

# ---------------------------------------------------------------- value parsing

_MULT = {"": 1, "R": 1, "m": 1e-3, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6}


def ohms(v):
    """'10k' -> 1e4, '4k7' -> 4700, '0R' -> 0, '3m' -> 0.003, '200R 1%' -> 200. None if not a resistance."""
    if v is None:
        return None
    m = re.match(r"^\s*(\d+)([RkKM])(\d+)\b", v)            # 4k7, 2R2
    if m:
        return float(f"{m.group(1)}.{m.group(3)}") * _MULT[m.group(2)]
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*([mRkKMG]?)(?:\s*(?:ohm|Ω))?(?![\w.])", v)
    return float(m.group(1)) * _MULT[m.group(2)] if m else None


def farads(v):
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*([pnuµm]?)F?\b", v or "")
    return float(m.group(1)) * {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "": 1}[m.group(2)] if m else None


def volt_rating(v):
    m = re.search(r"(\d+(?:\.\d+)?)\s*V\b", v or "")
    return float(m.group(1)) if m else None


def volts_from_name(net):
    """'3V3' -> 3.3, '5V0' -> 5.0, '5V' -> 5, 'V12' -> 12, '1V8' -> 1.8. None if the name carries no voltage."""
    m = re.match(r"^\+?(\d+)V(\d*)(?:_|$)", net)
    if m:
        return float(m.group(1) + ("." + m.group(2) if m.group(2) else ""))
    m = re.match(r"^\+?V(\d+)(?:_|$)", net)
    return float(m.group(1)) if m else None


def clean(name):
    return re.sub(r"[~{}]", "", name or "")


def fmt_si(x, unit):
    if x is None:
        return "?"
    if x == math.inf:
        return "open"
    if x == 0:
        return f"0 {unit}"
    a = abs(x)
    for f, p in ((1e9, "G"), (1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p")):
        if a >= f * 0.9995 or f == 1e-12:
            v = x / f
            return f"{v:.3g} {p}{unit}"
    return f"{x:g} {unit}"


# ---------------------------------------------------------------- part classification

LED_VF = {"red": 1.9, "green": 2.1, "yellow": 2.0, "orange": 2.0, "blue": 2.9, "white": 2.9}
GND_NAMES = {"GND", "PGND", "AGND", "DGND", "VSS", "GNDA", "GNDD", "EP", "PAD"}
EN_PIN = re.compile(r"^(EN|ENABLE|EN/UVLO|SHDN|SHDN/UVLO|UVLO|CE|ON|INH|RUN|EN_\w+|PG_EN)$", re.I)


def classify(ref, comp, pins):
    """DC role of a part: conductor, resistor, cap, diode, tvs, led, fet_n, fet_p, bjt, fuse, switch, open, connector, ic."""
    lib, val = comp["lib"], comp.get("value", "")
    name = lib.split(":", 1)[1] if ":" in lib else lib
    if re.search(r"Polyfuse|Fuse", name):
        return "fuse"
    if re.search(r"FerriteBead|^L$|^L_|Inductor", name):
        return "conductor"
    if re.search(r"SolderJumper_2_Open|Jumper.*Open", name):
        return "open"
    if re.search(r"SolderJumper_2_Bridged|Jumper.*Closed|NetTie", name):
        return "conductor"
    if name.startswith("R_Feed") or re.match(r"^R(_|$)", name) or name in ("R_Small", "R_US"):
        r = ohms(val)
        return "conductor" if r is not None and r < 1 else "resistor"
    if name.startswith("Thermistor"):
        return "resistor"
    if re.match(r"^C(_|$)|^CP(_|$)|C_Polarized|C_Small", name):
        return "cap"
    if re.search(r"TVS|Zener|ESD|SM712|PESD|BAV199|USBLC", name + " " + val) and not re.search(r"Schottky_Feed", name):
        return "tvs"
    if name.startswith("LED") and len(pins) <= 2:
        return "led"
    if re.match(r"^D(_|$)|Schottky|^ES1|Diode", name) or lib.startswith("Diode:") or re.match(r"^D\d", ref) and len(pins) == 2:
        return "diode"
    pn = {clean(p["name"]) for p in pins.values()}
    if lib.startswith("Transistor_FET") or {"G", "D", "S"} <= pn:
        txt = (name + " " + val + " " + comp.get("fields", {}).get("MPN", "")).upper()
        if re.search(r"SQJ409|SQJ401|CSD25|P-?CH|PMOS|AO3401|AO3407|HL3407|SI2319|AO4407|AO3415|SI2301|SI2305|SI2333|AONR21|SIS443|DMP\d|BSS84|IRLML6401|NTR1P", txt):
            return "fet_p"
        return "fet_n"
    if {"B", "C", "E"} <= pn:
        return "bjt"
    if lib.startswith("Switch:"):
        return "switch"
    if lib.startswith("Connector") or re.match(r"^J\d", ref) or "USB_C_Receptacle" in name or "Conn_" in name:
        return "connector"
    return "ic"


def diode_drop(ref, comp):
    txt = (comp["lib"] + " " + comp.get("value", "")).upper()
    return 0.4 if re.search(r"SCHOTTKY|B58|SS\d|BAT|SBR|PMEG|STPS|MBR", txt) else 0.7


def led_vf(comp):
    v = (comp.get("value", "") + " " + " ".join(comp.get("fields", {}).values())).lower()
    for k, f in LED_VF.items():
        if k in v:
            return f
    return 2.0


# ---------------------------------------------------------------- the design

class Design:
    def __init__(self, ddir):
        self.dir = os.path.abspath(ddir)
        self.name = os.path.basename(self.dir.rstrip("/"))
        self.nl = json.load(open(os.path.join(self.dir, "out", "netlist.json")))
        self.cons = json.load(open(os.path.join(self.dir, "out", "constraints.json")))
        bp = os.path.join(self.dir, "budgets.json")
        self.budgets = json.load(open(bp)) if os.path.exists(bp) else {}
        self.limits = {os.path.basename(f)[:-5]: json.load(open(f)) for f in glob.glob(os.path.join(self.dir, "limits", "*.json"))}
        km = os.path.join(self.dir, "limitsmap.json")
        self.kbmap = json.load(open(km)) if os.path.exists(km) else {}
        hp = os.path.join(self.dir, "bringup", "hints.json")
        self.hints = json.load(open(hp)) if os.path.exists(hp) else {}
        self.comps = self.nl["comps"]
        self.pins = pin_table(self.dir, self.nl)
        self.net_of = {}                                  # ref -> {pad: net}
        for n, nodes in self.nl["nets"].items():
            for r, p in nodes:
                self.net_of.setdefault(r, {})[p] = n
        self.netcons = self.cons.get("nets", {})
        self.role = {r: classify(r, c, self.pins.get(r, {})) for r, c in self.comps.items()}
        self.grounds = {n for n, v in self.netcons.items() if v.get("max_v") == 0 and not v.get("current_a")}
        self.grounds |= {n for n in self.nl["nets"] if re.match(r"^(GND|AGND|PGND|DGND|GNDA|GNDD|VSS)$", n)}
        # a 0 V net that carries current (a low-side shunt node, a switch source) is not the reference ground
        # nets tied to a ground through a conductor (a shunt, a 0R, a ferrite) sit at ground for DC propagation
        self.grounded = set()
        self.gnd = "GND" if "GND" in self.grounds else (sorted(self.grounds)[0] if self.grounds else None)
        self.rails = [n for n, v in self.netcons.items() if v.get("kind") == "power" and n not in self.grounds and (v.get("max_v") or 0) > 1.0]
        # power nets declared at 1 V or less (a low-side shunt node, a switch source) are sense nodes, not rails
        self.sense_nodes = [n for n, v in self.netcons.items() if v.get("kind") == "power" and n not in self.grounds and n not in self.rails]

    # -------------------------------------------------- basic lookups
    def limits_of(self, ref):
        return self.limits.get(self.kbmap.get(self.comps[ref]["lib"]))

    def fact(self, ref, name):
        L = self.limits_of(ref)
        f = (L or {}).get("facts", {}).get(name)
        return f["value"] if f else None

    def pins_on(self, ref, net):
        """pin names of ref on net."""
        return [clean(self.pins[ref].get(p, {}).get("name", p)) for p, n in self.net_of.get(ref, {}).items() if n == net]

    def pad_of_name(self, ref, name):
        return [p for p, pin in self.pins.get(ref, {}).items() if clean(pin["name"]) == name]

    def net_at(self, ref, name):
        """net on pin `name` (or pad number) of ref."""
        nets = {self.net_of.get(ref, {}).get(p) for p in self.pad_of_name(ref, name)} - {None}
        if not nets and name in self.net_of.get(ref, {}):
            nets = {self.net_of[ref][name]}
        return sorted(nets)[0] if nets else None

    def parts_on(self, net):
        return sorted({r for r, p in self.nl["nets"].get(net, [])})

    def two_nets(self, ref):
        ns = sorted(set(self.net_of.get(ref, {}).values()))
        return ns if len(ns) == 2 else None

    def is_ground(self, net):
        return net in self.grounds

    def near_ground(self, net):
        """a ground, or a net joined to one by conductors only (a low-side shunt node)."""
        if not hasattr(self, "_near_gnd"):
            seen, todo = set(self.grounds), list(self.grounds)
            edges = [(a, b) for _, role, a, b, _ in self.dc_edges() if role in ("conductor",)]
            while todo:
                x = todo.pop()
                for a, b in edges:
                    for p, q in ((a, b), (b, a)):
                        if p == x and q not in seen and q not in self.rails:
                            seen.add(q); todo.append(q)
            self._near_gnd = seen
        return net in self._near_gnd

    # -------------------------------------------------- what limits a net
    def net_limits(self, net):
        """Every rating that bounds the voltage on net: [{"v", "kind": abs_max|rec_max|cap|standoff|tested_max, "who", "page"}]."""
        out = []
        for ref in self.parts_on(net):
            c = self.comps[ref]
            role = self.role[ref]
            if role == "cap":
                rv = volt_rating(c.get("value"))
                other = [n for n in set(self.net_of[ref].values()) if n != net]
                if rv and other and any(self.is_ground(o) for o in other):
                    out.append({"v": rv, "kind": "cap", "who": f"{ref} ({c['value']})"})
            if role == "tvs":                 # clamp working voltage, matched on the part value in any limits file
                txt = c.get("value", "") + " " + c.get("fields", {}).get("MPN", "")
                for k, (sv, pg, src) in self.standoffs().items():
                    if k and k in txt:
                        out.append({"v": sv, "kind": "standoff", "who": f"{ref} ({k} working voltage)", "page": pg,
                                    "unverified": "UNVERIFIED" in src})
                        break
                else:
                    m = re.search(r"\b(SM[ABCDF]J|SMF|P4SMA|P6SMB|1SMA)(\d+(?:\.\d+)?)C?A\b", txt)
                    if m and m.group(1) not in ("P4SMA", "P6SMB"):      # SMxJ / SMF / 1SMA: the number is the working voltage
                        out.append({"v": float(m.group(2)), "kind": "standoff", "who": f"{ref} ({m.group(0)} working voltage)",
                                    "unverified": True, "from_name": True})
            L = self.limits_of(ref)
            if not L:
                continue
            names = set(self.pins_on(ref, net))
            for kind in ("abs_max", "rec_max", "tested_max"):
                for row in L.get(kind, []):
                    if row.get("ref") or row.get("follows"):
                        continue
                    hit = names & set(row["pins"])
                    if hit:
                        out.append({"v": row["max_v"], "kind": kind, "who": f"{ref}.{sorted(hit)[0]}", "page": row.get("page"),
                                    "unverified": "UNVERIFIED" in row.get("quote", "")})
        return out

    def standoffs(self):
        """{part number prefix: (working volts, page, quote)} from every limits file: standoff rows and *_VRWM facts."""
        if not hasattr(self, "_standoffs"):
            out = {}
            for L in self.limits.values():
                for k, s in L.get("standoff", {}).items():
                    out[k] = (s["max_v"], s.get("page"), s.get("quote", ""))
                for k, f in L.get("facts", {}).items():
                    if k.endswith("_VRWM"):
                        out[k[:-5]] = (f["value"], f.get("page"), f.get("quote", ""))
            self._standoffs = dict(sorted(out.items(), key=lambda kv: -len(kv[0])))
        return self._standoffs

    # -------------------------------------------------- DC network
    def dc_edges(self):
        """(ref, role, net_a, net_b, value) for two-terminal DC elements: resistors (ohms) and conductors (~0)."""
        out = []
        for r, role in self.role.items():
            ns = self.two_nets(r)
            if not ns:
                continue
            if role == "resistor":
                v = ohms(self.comps[r].get("value"))
                if v:
                    out.append((r, role, ns[0], ns[1], v))
            elif role in ("conductor", "fuse"):
                v = ohms(self.comps[r].get("value"))
                out.append((r, role, ns[0], ns[1], v if v and v < 1 else 1e-3))
        return out

    def solve(self, fixed, extra_g=None, inject=None):
        """Node voltages through resistors and conductors only, with `fixed` = {net: volts}. Nets with no path to a
        fixed net come back as None. extra_g: [(net_a, net_b, siemens)]. inject: {net: amps} (into the node)."""
        edges = [(a, b, 1.0 / v) for _, _, a, b, v in self.dc_edges()] + list(extra_g or [])
        nets = sorted({x for a, b, _ in edges for x in (a, b)} | set(fixed) | set(inject or {}))
        # connected components that touch a fixed net
        adj = {n: set() for n in nets}
        for a, b, _ in edges:
            adj[a].add(b); adj[b].add(a)
        reach, todo = set(fixed), list(fixed)
        while todo:
            for m in adj[todo.pop()]:
                if m not in reach:
                    reach.add(m); todo.append(m)
        free = [n for n in nets if n in reach and n not in fixed]
        idx = {n: i for i, n in enumerate(free)}
        res = {n: None for n in nets}
        res.update(fixed)
        if not free:
            return res
        G = np.zeros((len(free), len(free)))
        I = np.zeros(len(free))
        for a, b, g in edges:
            for x, y in ((a, b), (b, a)):
                if x in idx:
                    G[idx[x], idx[x]] += g
                    if y in idx:
                        G[idx[x], idx[y]] -= g
                    elif y in fixed:
                        I[idx[x]] += g * fixed[y]
        for n, a in (inject or {}).items():
            if n in idx:
                I[idx[n]] += a
        try:
            v = np.linalg.solve(G, I)
        except np.linalg.LinAlgError:
            v = np.linalg.lstsq(G, I, rcond=None)[0]
        for n, i in idx.items():
            res[n] = float(v[i])
        return res

    def r_to(self, net, ref_net):
        """Resistance between net and ref_net through resistors and conductors only (inf if no path)."""
        if net == ref_net:
            return 0.0
        v = self.solve({ref_net: 0.0}, inject={net: 1.0})
        x = v.get(net)
        return math.inf if x is None else x

    def cap_on(self, net):
        """Total nominal capacitance from net to any ground net, farads, and the parts."""
        tot, who = 0.0, []
        for ref in self.parts_on(net):
            if self.role[ref] != "cap":
                continue
            ns = set(self.net_of[ref].values())
            if any(self.is_ground(n) for n in ns - {net}):
                f = farads(self.comps[ref].get("value"))
                if f:
                    tot += f; who.append(ref)
        return tot, who

    def mcus(self):
        out = []
        for r, c in self.comps.items():
            names = {clean(p["name"]) for p in self.pins.get(r, {}).values()}
            if c["lib"].startswith("MCU_") or {"SWDIO", "SWCLK"} & names or "SWDIO" in " ".join(names) or r in self.hints.get("program", {}):
                out.append(r)
        return sorted(out)

    def pin_kind(self, ref, pad):
        return self.pins.get(ref, {}).get(pad, {}).get("type", "passive")

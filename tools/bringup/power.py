"""Power-up propagation: given which sources are applied (net -> volts), work out which nets come up and to what
voltage with blank firmware, through conductors, diodes, FET body diodes and channels, and regulators whose enable
pins are high. Every result says how it got there, so the plan can show its reasoning and a reviewer can check it.
"""
import math, re

from design import clean, diode_drop, led_vf, volts_from_name

DEF_EN_TH = 1.2          # assumed enable threshold when the limits file gives none (typical 1.0-1.4 V)
DEF_VTH = 2.0            # assumed FET gate threshold when the limits file gives none
SW_PIN = re.compile(r"^(SW|LX|SW\d|LX\d)$")


def rail_target(d, net):
    """(volts, basis, tol) a regulated or declared net is meant to sit at."""
    h = d.hints.get("rails", {}).get(net, {})
    if "expect_v" in h:
        return h["expect_v"], f"hints: {h.get('why', 'declared in hints.json')}", h.get("tol", 0.05)
    for name, e in d.cons.get("expect", {}).items():
        if "/" in name and name.split("/", 1)[1] == net and e.get("unit") == "V":
            return e["target"], f"expectation '{name}' ({e['expr']})", e["tol"] + 0.02
    nc = d.netcons.get(net, {})
    if "normal_v" in nc:
        return nc["normal_v"], "constraints normal_v", 0.05
    v = volts_from_name(net)
    if v is not None:
        return v, "net name", 0.05
    return None, None, None


def en_threshold(d, ref, pin):
    L = d.limits_of(ref) or {}
    for k, f in L.get("facts", {}).items():
        if re.match(r"^(EN|SHDN|UVLO|CE|ON)(_|$)", k) and f.get("unit", "V") == "V" and 0.3 < f["value"] < 5:
            return f["value"], f"{L.get('part', ref)} {k}"
    return DEF_EN_TH, "assumed 1.2 V (no threshold in the limits file)"


def regulators(d):
    """{ref: {"in": [nets], "out": net, "sw": net|None, "en": [(pin, net, active_low)], "target": v, "basis"}}."""
    out = {}
    for ref, role in d.role.items():
        if role != "ic":
            continue
        pins = d.pins.get(ref, {})
        nets = d.net_of.get(ref, {})
        ins = sorted({nets[p] for p, pin in pins.items() if pin["type"] == "power_in" and p in nets and not d.is_ground(nets[p])
                      and nets[p] in d.rails})
        sw = sorted({nets[p] for p, pin in pins.items() if SW_PIN.match(clean(pin["name"])) and p in nets})
        outs = sorted({nets[p] for p, pin in pins.items() if pin["type"] == "power_out" and p in nets and not d.is_ground(nets[p])} - set(sw))      # some symbols call the switch pin a power output
        exp_rail = None
        for name, e in d.cons.get("expect", {}).items():
            if (e.get("at") or "").split(".")[0] == ref and "/" in name and name.split("/", 1)[1] in d.nl["nets"]:
                exp_rail = name.split("/", 1)[1]
        out_net = exp_rail
        if not out_net and outs:
            out_net = outs[0]
        if not out_net and sw:                                   # buck: SW -> inductor -> rail
            for r2, a, b in [(e[0], e[2], e[3]) for e in d.dc_edges() if e[1] == "conductor"]:
                if sw[0] in (a, b):
                    o = b if a == sw[0] else a
                    if o in d.rails:
                        out_net = o
        hint = d.hints.get("regulators", {}).get(ref, {})
        out_net = hint.get("out", out_net)
        if not out_net or (not ins and "in" not in hint):
            continue
        ins = [n for n in ins if n != out_net]
        if not ins and "in" not in hint:
            continue
        en = []
        for p, pin in pins.items():
            nm = pin["name"]
            if EN_RE.match(clean(nm)) and p in nets:
                en.append((clean(nm), nets[p], nm.startswith("~") or nm.endswith("_N")))
        tv = basis = tol = None
        h_r = d.hints.get("rails", {}).get(out_net, {})
        if "expect_v" in h_r:
            tv, basis, tol = h_r["expect_v"], f"hints: {h_r.get('why', 'hints.json')}", h_r.get("tol", 0.05)
        for name, e in d.cons.get("expect", {}).items():
            if tv is None and "/" in name and name.split("/", 1)[1] == out_net and e.get("unit") == "V":
                tv, basis, tol = e["target"], f"expectation '{name}' ({e['expr']})", e["tol"] + 0.02
        for f in (out_net, "VOUT", "VREG_VOUT"):
            if tv is None and d.fact(ref, f) is not None:
                tv, basis, tol = d.fact(ref, f), f"limits fact {f}", 0.03
        if tv is None:                                           # fixed-output part: AP2112K-3.3, LP5907MFX-3.3, HT75xx
            c = d.comps[ref]
            m = re.search(r"-(\d\.\d{1,2})\b|(\d)V(\d)", c["lib"].split(":")[-1] + " " + c.get("value", ""))
            if m:
                tv = float(m.group(1)) if m.group(1) else float(f"{m.group(2)}.{m.group(3)}")
                basis, tol = f"fixed-output part {c['lib'].split(':')[-1]}", 0.03
        if tv is None:
            tv, basis, tol = rail_target(d, out_net)
        names = {clean(p["name"]).upper() for p in pins.values()}
        in_v = max((d.netcons.get(n, {}).get("normal_v") or d.netcons.get(n, {}).get("max_v") or 0 for n in ins), default=0)
        inductors = [(a, b) for r2, role, a, b, _ in d.dc_edges() if role == "conductor" and re.match(r"^L\d", r2)]
        topo = None
        for a, b in inductors:
            ends = {a, b}
            if sw and sw[0] in ends and out_net in ends:
                topo = "buck"
            elif ends & set(ins) and (sw and sw[0] in ends or any(d.netcons.get(x, {}).get("kind") == "switching" for x in ends)):
                topo = "boost"
        if hint.get("kind"):
            kind = hint["kind"]
        elif d.fact(ref, "LOAD_SWITCH"):                         # passes its input through, regulates nothing
            kind = "switch"
        elif sw or names & {"GATE", "TG", "BG", "DRVH", "DRVL", "LG", "HG"}:
            kind = topo or ("boost" if tv and in_v and tv > in_v else "buck")
        else:
            kind = "linear"
        out[ref] = {"in": hint.get("in", ins), "out": out_net, "sw": sw[0] if sw else None, "en": en, "target": tv,
                    "basis": basis, "tol": tol, "kind": kind}
    return out


EN_RE = re.compile(r"^(EN|ENABLE|EN/UVLO|SHDN|SHDN/UVLO|UVLO|CE|ON|INH|EN\d)$", re.I)


def _enable_ok(d, ref, R, V, parent):
    """(on, [reasons]) for a regulator's enable pins with the nets known in V."""
    ok, why = True, []
    known = {n: v for n, v in V.items() if v is not None and parent.get(n, (None, ""))[1] != "switching"}
    for pin, net, bar in R["en"]:
        disable = bool(re.match(r"^(SHDN|INH|OFF|DIS)", pin, re.I)) and not pin.upper().startswith("SHDN/UVLO")
        high_on = (not disable) != bar          # EN: high = on; ~EN: low = on; SHDN: high = off; ~SHDN: high = on
        if pin.upper().startswith("SHDN/UVLO"):
            high_on = True                      # LT-style SHDN/UVLO: above the threshold runs
        if d.is_ground(net):
            ok &= not high_on; why.append(f"{pin} tied to {net}"); continue
        ven = known.get(net)
        if ven is None:
            ven = d.solve({n: v for n, v in known.items() if n != net}).get(net)
        th, tb = en_threshold(d, ref, pin)
        if ven is None:
            ok = False; why.append(f"{pin} ({net}) floats with blank firmware: nothing pulls it to a live rail")
            continue
        hi = ven > th
        ok &= hi if high_on else not hi
        why.append(f"{pin} at {ven:.2f} V against {th:g} V ({tb})")
    return ok, why


def _fet_on(d, ref, role, V, parent, on_fets=()):
    g, s, dd = d.net_at(ref, "G"), d.net_at(ref, "S"), d.net_at(ref, "D")
    live_g = parent.get(g, (None, ""))[1] in ("source", "regulated")
    known = {n: v for n, v in V.items() if v is not None and parent.get(n, (None, ""))[1] != "switching" and (n != g or live_g)}
    for n in list(known):
        if d.near_ground(n):
            known[n] = 0.0
    vg = 0.0 if d.near_ground(g) else known.get(g)
    if vg is None:
        extra = []
        for f in on_fets:                       # a switch that is on joins its drain and source for the gate solve
            fs, fd = d.net_at(f, "S"), d.net_at(f, "D")
            if fs and fd:
                extra.append((fs, fd, 1.0))
        vg = d.solve(known, extra_g=extra).get(g)
    vs = 0.0 if d.near_ground(s) else V.get(s)
    if vg is None or vs is None:
        return None, f"gate {g} not driven with blank firmware" if vg is None else f"source {s} not live"
    vth = d.fact(ref, "VGS_TH_MAX") or DEF_VTH
    on = (vg - vs > vth) if role == "fet_n" else (vs - vg > vth)
    return on, f"VGS {vg - vs:+.2f} V against {'+' if role == 'fet_n' else '-'}{vth:g} V"


def _passive(d, sources, decided, regs, edges):
    """One settling of voltages for fixed regulator and FET decisions."""
    V, how, parent = {}, {}, {}
    for n, v in sources.items():
        V[n], how[n], parent[n] = v, "applied source", (None, "source")
    for ref, R in regs.items():
        st = decided.get(ref)
        if st and st[0] == "on" and st[1] is not None and R["out"] not in sources:
            V[R["out"]], how[R["out"]], parent[R["out"]] = st[1], f"regulated by {ref} ({R['basis']})", (ref, "regulated")
            if R["sw"]:
                V[R["sw"]], how[R["sw"]], parent[R["sw"]] = None, f"switching ({ref})", (ref, "switching")

    def setv(net, v, why, par):
        if d.near_ground(net) or net in sources or v <= 0.05:
            return False
        if parent.get(net, (None, ""))[1] in ("regulated", "switching"):
            return False
        if V.get(net) is None or v > V[net] + 1e-6:
            V[net], how[net], parent[net] = v, why, par
            return True
        return False

    for _ in range(200):
        ch = False
        for ref, role, a, b, r in edges:
            if role in ("conductor", "fuse"):
                for x, y in ((a, b), (b, a)):
                    if V.get(x) is not None and parent.get(x, (None,))[0] != ref:
                        ch |= setv(y, V[x], f"from {x} through {ref}", (ref, "conductor"))
        for ref, R in regs.items():              # hint back_diode: a synchronous buck fed from its output leaks backwards through its upper switch
            if d.hints.get("regulators", {}).get(ref, {}).get("back_diode") and (R["out"] in sources or (parent.get(R["out"]) or ("", ""))[1] == "diode"):
                for n in R["in"]:
                    ch |= setv(n, V[R["out"]] - 0.7, f"from {R['out']} backwards through {ref} (-0.7 V, its upper switch's body diode)", (ref, "body diode"))
        for ref, role in d.role.items():
            if role == "diode":
                a, k = d.net_at(ref, "A"), d.net_at(ref, "K")
                if a and k and V.get(a) is not None:
                    dr = diode_drop(ref, d.comps[ref])
                    ch |= setv(k, V[a] - dr, f"from {a} through diode {ref} (-{dr} V)", (ref, "diode"))
            elif role in ("fet_n", "fet_p"):
                s, dd = d.net_at(ref, "S"), d.net_at(ref, "D")
                if not (s and dd):
                    continue
                if decided.get(ref, (None,))[0] == "on":
                    for x, y in ((s, dd), (dd, s)):
                        if V.get(x) is not None:
                            ch |= setv(y, V[x], f"from {x} through {ref} (channel on)", (ref, "fet"))
                else:
                    an, ca = (s, dd) if role == "fet_n" else (dd, s)
                    if V.get(an) is not None:
                        ch |= setv(ca, V[an] - 0.7, f"from {an} through the body diode of {ref} (-0.7 V, channel off)", (ref, "body diode"))
        if not ch:
            break
    return V, how, parent


def propagate(d, sources, regs=None, assume=None):
    """sources {net: volts}. assume {ref: True/False} forces a regulator or FET channel on/off (hints or a state).
    Returns {"v": {net: volts}, "how": {net: text}, "parent": {net: (ref, kind)}, "regs": {ref: text},
    "fets": {ref: text}, "notes": [..]}. Decisions start all-off and are re-evaluated until nothing changes."""
    regs = regs if regs is not None else regulators(d)
    assume = dict(assume or {})
    edges = d.dc_edges()
    decided, notes = {}, []
    fets = [r for r, role in d.role.items() if role in ("fet_n", "fet_p")]
    for it in range(40):
        V, how, parent = _passive(d, sources, decided, regs, edges)
        for g in d.grounds:
            V[g] = 0.0
        new, text = {}, {}
        for ref in fets:
            if ref in assume:
                on, why = assume[ref], "set by hints.json"
            else:
                on, why = _fet_on(d, ref, d.role[ref], V, parent,
                                  [r for r, x in decided.items() if x[0] == "on" and r in fets])
            new[ref] = ("on" if on else "off", None)
            text[ref] = f"{'on' if on else 'off'} ({why})"
        for ref, R in regs.items():
            vin = max((V.get(n) or 0 for n in R["in"]), default=0)
            if vin <= 0.05:
                new[ref], text[ref] = ("off", None), "off: no input"
                continue
            if ref in assume:
                ok, why = bool(assume[ref]), ["set by hints.json"]
            else:
                ok, why = _enable_ok(d, ref, R, V, parent)
            if not ok:
                new[ref], text[ref] = ("off", None), "off: " + "; ".join(why)
                continue
            tv = R["target"]
            if R["kind"] == "switch":
                new[ref], text[ref] = ("on", round(vin, 3)), f"on, passes {vin:.2f} V" + (f" ({'; '.join(why)})" if why else "")
                continue
            if tv is None:
                new[ref], text[ref] = ("on", None), "on, output voltage unknown (no target in constraints, expect, facts or part name)"
                continue
            kind = R["kind"]
            if kind == "linear" and vin < tv + 0.3:
                vout, st = round(max(vin - 0.3, 0), 3), f"in dropout with {vin:.2f} V in"
            elif kind == "buck" and vin < tv * 1.05:
                vout, st = round(vin * 0.95, 3), f"below regulation with {vin:.2f} V in"
            else:
                vout, st = tv, "regulating"
            new[ref] = ("on", vout)
            text[ref] = f"on, {st}" + (f" ({'; '.join(why)})" if why else "")
        if new == decided:
            break
        decided = new
    else:
        notes.append("power-up decisions did not settle in 40 passes")
    return {"v": V, "how": how, "parent": parent, "regs": {r: text[r] for r in regs}, "fets": {r: text[r] for r in fets},
            "notes": notes, "decided": decided}


def led_currents(d, V):
    """[(ref, rail, amps, why)] for LEDs fed from a live net through one resistor; GPIO-driven LEDs are off."""
    out = []
    for ref, role in d.role.items():
        if role != "led":
            continue
        a, k = d.net_at(ref, "A"), d.net_at(ref, "K")
        if not a or not k:
            continue
        vf = led_vf(d.comps[ref])
        for side, other in ((a, k), (k, a)):
            if V.get(side) is None and not d.is_ground(side):        # the resistor side
                rs = [e for e in d.dc_edges() if e[1] == "resistor" and side in (e[2], e[3])]
                if len(rs) == 1:
                    r = rs[0]; far = r[3] if r[2] == side else r[2]
                    vfar = 0.0 if d.is_ground(far) else V.get(far)
                    vo = 0.0 if d.is_ground(other) else V.get(other)
                    if vfar is None or vo is None:
                        out.append((ref, None, 0.0, f"off: {far if vfar is None else other} not driven (GPIO with blank firmware?)"))
                    else:
                        drive = (vfar - vo - vf) if side == a else (vo - vfar - vf)
                        rail = far if side == a else other
                        out.append((ref, rail, max(drive, 0) / r[4], f"({abs(vfar - vo):.2f} V - {vf} V Vf) / {r[0]} {d.comps[r[0]]['value']}"))
                break
    return out


def on_channels(d, P):
    """conductances for the FET channels a propagation left on: [(source net, drain net, 1 S)]."""
    out = []
    for r, x in (P.get("decided") or {}).items():
        if x[0] == "on" and d.role.get(r) in ("fet_n", "fet_p"):
            s, dd = d.net_at(r, "S"), d.net_at(r, "D")
            if s and dd:
                out.append((s, dd, 1.0))
    return out


def resistor_currents(d, V, extra_g=None):
    """{rail: amps} drawn from each live rail by the resistor network alone (dividers, pull-downs, bleeders)."""
    fixed = {n: v for n, v in V.items() if v is not None}
    for g in d.grounds:
        fixed[g] = 0.0
    sol = d.solve(fixed, extra_g=extra_g)
    draw = {}
    for ref, role, a, b, r in d.dc_edges():
        if role != "resistor":
            continue
        va, vb = sol.get(a), sol.get(b)
        if va is None or vb is None:
            continue
        i = (va - vb) / r
        for n, s in ((a, 1), (b, -1)):
            if n in fixed and not d.is_ground(n) and s * i > 0:
                draw[n] = draw.get(n, 0) + s * i
    return draw, sol

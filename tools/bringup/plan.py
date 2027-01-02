"""Generate a bring-up plan for one design: power sources and their safe limits, a power-state table, staged checks
with expected values and tolerances, hazards, and the design decision each check feeds.

    python3 tools/bringup/bringup.py plan designs/usbdev [--grade <layout grade dir>]

Writes <design>/bringup/plan.json (the machine-readable plan every other command reads), plan.md (for the person at
the bench) and log.csv (a sheet to fill in by hand and import with `bringup.py import`).

Facts the netlist cannot tell come from <design>/bringup/hints.json (see tools/bringup/README.md for the format):
what a blank PD controller or a factory-default chip does, enable pins with internal pulls, which supply goes in
first, extra states and functional checks. Without hints the plan is still made, from the netlist alone, and says
what it had to assume.
"""
import datetime, glob, hashlib, json, math, os, re

from design import Design, clean, diode_drop, farads, fmt_si, ohms
from power import led_currents, on_channels, propagate, regulators, resistor_currents, rail_target

SELV_V = 60.0            # DC voltage above which a net is treated as hazardous to touch (SELV limit)
FIRST_I_A = 0.05         # first-power current limit, the bring-up skill's default
HERE = os.path.dirname(os.path.abspath(__file__))


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:12] if os.path.exists(path) else None


def limits_sha(ddir):
    h = hashlib.sha256()
    for f in sorted(glob.glob(os.path.join(ddir, "limits", "*.json"))) + [os.path.join(ddir, "limitsmap.json")]:
        if os.path.exists(f):
            h.update(os.path.basename(f).encode()); h.update(open(f, "rb").read())
    return h.hexdigest()[:12]


def r3(x):
    return None if x is None else float(f"{x:.4g}")


class Plan:
    def __init__(self, d, grade=None):
        self.d, self.grade = d, grade
        self.checks, self.stages, self.hazards, self.findings, self.states = [], [], [], [], []
        self.regs = regulators(d)
        self.ids = set()

    # ------------------------------------------------ helpers
    def add(self, stage, kind, cid, what, measure, expect=None, basis="", feeds="", model=None, **kw):
        cid = f"{stage}.{re.sub(r'[^A-Za-z0-9_.+-]', '_', cid)}"
        n = 2
        base = cid
        while cid in self.ids:
            cid = f"{base}.{n}"; n += 1
        self.ids.add(cid)
        c = {"id": cid, "stage": stage, "kind": kind, "what": what, "measure": measure, "expect": expect or {},
             "basis": basis, "feeds": feeds}
        if model:
            c["model"] = model
        c.update(kw)
        self.checks.append(c)
        return cid

    def checks_by_id(self, cid):
        return next((c for c in self.checks if c["id"] == cid), {})

    def finding(self, level, text):
        if not any(f["text"] == text for f in self.findings):
            self.findings.append({"level": level, "text": text})

    # ------------------------------------------------ sources and their ceilings
    def sources(self):
        d = self.d
        hs = d.hints.get("sources")
        if hs:
            return [dict(s) for s in hs]
        cands = []
        for n in d.rails:
            conns = [r for r in d.parts_on(n) if d.role[r] == "connector"]
            if not conns:
                continue
            v, basis, _ = rail_target(d, n)
            kind = "usb" if any("USB" in d.comps[c]["lib"].upper() for c in conns) else "bench"
            if kind == "usb":
                v, basis = 5.0, "USB default 5 V"
            cands.append({"id": n.lower(), "net": n, "kind": kind, "v": v or d.netcons[n].get("normal_v") or d.netcons[n]["max_v"],
                          "connector": conns[0], "auto": True})
        # an input is a connector rail that does not come up when another candidate is applied
        # with every regulator and switch on (worst case), and never a regulator output
        all_on = {**{r: True for r in self.regs}, **{r: True for r, x in d.role.items() if x in ("fet_n", "fet_p")}}
        reg_out = {R["out"] for R in self.regs.values()}
        prim = []
        for c in cands:
            others = [o for o in cands if o is not c]
            fed = c["net"] in reg_out or any(propagate(d, {o["net"]: o["v"]}, self.regs, all_on)["v"].get(c["net"]) for o in others)
            if not fed:
                prim.append(c)
        if not prim and cands:
            prim = [max(cands, key=lambda c: c["v"] or 0)]
        for c in cands:
            if c not in prim:
                c["role"] = "output or header (comes up from an input)"
        return prim + [c for c in cands if c not in prim]

    def reached(self, net, v):
        """Nets a supply on `net` can reach with no regulator running but every FET channel and load switch on (the worst case: a switch
        that turns on passes the full voltage), and the nets behind resistors from them (a high-impedance pin behind a
        series resistor sees the full voltage, a divider tap a fraction). Returns {net: fraction of the source voltage}.
        No diode drop is credited: at small currents a Schottky drops far less than its typical value."""
        d = self.d
        P = propagate(d, {net: v}, self.regs, assume={**{r: R["kind"] == "switch" for r, R in self.regs.items()},
                                                     **{r: True for r, x in d.role.items() if x in ("fet_n", "fet_p")}})
        direct = {n for n, x in P["v"].items() if x and not d.near_ground(n)}
        frac = {n: 1.0 for n in direct}
        fixed = {n: 1.0 for n in direct}
        fixed.update({g: 0.0 for g in d.grounds})
        for n, x in d.solve(fixed).items():
            if x is not None and n not in frac and x > 1e-3 and not d.near_ground(n):
                frac[n] = min(x, 1.0)
        self._direct = direct
        return frac

    def ceiling(self, net, v):
        d = self.d
        frac = self.reached(net, v)
        waive = dict(d.hints.get("ceiling_waive", {}))
        for k, why in d.cons.get("waive", {}).items():       # the design's own kernel.waive("absmax: U101.VBUS", ...)
            m = re.match(r"^(absmax|recmax): (\S+?)\.?$", k.strip())
            if m:
                waive.setdefault(m.group(2), f"design waiver: {why}")
        rows, waived = [], []
        for n, f in frac.items():
            for row in d.net_limits(n):
                r = {**row, "net": n, "v_at_source": row["v"] / f, "frac": f}
                key = row["who"].split(" ")[0]
                if key in waive or row["who"] in waive:
                    waived.append(f"{row['who']} ({waive.get(key) or waive.get(row['who'])})")
                    continue
                rows.append(r)
            mv = d.netcons.get(n, {}).get("max_v")
            if mv and n in self._direct and n != net:
                who = f"constraints max_v of {n}"
                if who in waive:                             # such as a net behind a diode, which drops the rest
                    waived.append(f"{who} ({waive[who]})")
                else:
                    rows.append({"v": mv, "kind": "declared", "who": who, "net": n, "v_at_source": mv, "frac": 1.0})
        mv = d.netcons.get(net, {}).get("max_v")
        if mv:
            rows.append({"v": mv, "kind": "declared", "who": f"constraints max_v of {net}", "net": net, "v_at_source": mv, "frac": 1.0})
        # clamps on a reached net with no limits row: a TVS conducts above its working voltage
        for n in sorted(self._direct):
            for ref in d.parts_on(n):
                others = set(d.net_of[ref].values()) - {n}
                if d.role[ref] == "tvs" and others and all(d.near_ground(o) for o in others) and not any(
                        x.startswith(ref + " ") or x.startswith(ref + ".") for x in [r["who"] for r in rows] + waived):
                    self.finding("warn", f"{ref} ({d.comps[ref].get('value')}) clamps {n} but has no standoff row in limits/: the supply "
                                         "ceiling does not include its working voltage; add one")
        hard = [r for r in rows if r["kind"] in ("rec_max", "tested_max", "standoff", "declared")]
        never = [r for r in rows if r["kind"] in ("abs_max", "cap")]
        never_v = min((r["v_at_source"] for r in never), default=None)
        cands = [(r["v_at_source"], r) for r in hard] + [(0.95 * r["v_at_source"], {**r, "derated": 0.95}) for r in never]
        ceil_v, by = min(cands, key=lambda x: x[0], default=(None, None))
        unver = sorted({r["who"] for r in rows if r.get("unverified") and ceil_v is not None and r["v_at_source"] <= ceil_v / 0.95 + 1e-9})
        lim = None
        if by:
            lim = f"{by['who']} on {by['net']} ({by['kind']} {by['v']:g} V" + (", x0.95" if by.get("derated") else "")
            lim += (f", the net sees {by['frac']:.3g} of the supply" if by["frac"] < 1 else "") + ")"
        return {"ceiling_v": r3(ceil_v), "never_v": r3(never_v), "limited_by": lim, "unverified_limits": unver,
                "nets_touched": sorted(frac), "waived": waived}

    # ------------------------------------------------ the plan
    def build(self):
        d = self.d
        self.src = self.sources()
        prim = [s for s in self.src if not s.get("role")]
        for s in self.src:
            if s.get("role"):
                continue
            c = self.ceiling(s["net"], s["v"])
            hc = s.get("ceiling_v")
            s.update(c)
            if hc is not None and (c["ceiling_v"] is None or hc < c["ceiling_v"]):
                s["ceiling_v"], s["limited_by"] = hc, s.get("ceiling_why", "set in hints.json")
                c = {**c, "ceiling_v": hc, "limited_by": s["limited_by"]}
            i_decl = d.netcons.get(s["net"], {}).get("current_a")
            s.setdefault("i_first_a", FIRST_I_A if (i_decl or 0) <= 1 else 0.1)
            s.setdefault("i_full_a", r3(1.2 * i_decl) if i_decl else None)
            if c["ceiling_v"] is not None:
                s.setdefault("ovp_v", math.floor(min(c["ceiling_v"], max(s["v"] * 1.1, s["v"] + 0.5)) * 10) / 10)
                if s["v"] > c["ceiling_v"]:
                    self.finding("warn" if s.get("kind") == "usb" else "error", f"source {s['id']}: the nominal {s['v']:g} V is above the safe ceiling {c['ceiling_v']:g} V "
                                          f"set by {c['limited_by']}")
                elif s["v"] > 0.95 * c["ceiling_v"]:
                    self.finding("warn", f"source {s['id']}: {s['v']:g} V leaves under 5 % to the ceiling {c['ceiling_v']:g} V "
                                         f"({c['limited_by']}); set OVP by hand at the front panel")
            else:
                self.finding("error", f"source {s['id']} on {s['net']}: no part rating found on the nets it touches, so no ceiling; "
                                      "add limits rows or set ceiling_v in the source's hints")
            for w in c["waived"]:
                self.finding("info", f"source {s['id']}: ceiling row waived in hints: {w}")
            if c["unverified_limits"]:
                self.finding("warn", f"source {s['id']}: the ceiling rests on limits marked UNVERIFIED: {', '.join(c['unverified_limits'])}")
            if (d.netcons.get(s["net"], {}).get("max_v") or 0) > SELV_V or any(
                    (d.netcons.get(n, {}).get("max_v") or 0) > SELV_V for n in c["nets_touched"]):
                s["hazardous"] = True
        self.power_states(prim)
        self.stage_inspect()
        self.stage_unpowered()
        for s in prim:
            self.stage_first_power(s)
        self.stage_program()
        self.stage_hint_states()
        self.stage_load_and_switching(prim)
        self.stage_functional()
        self.hazard_rules(prim)
        return self.to_json()

    # ------------------------------------------------ power states
    def state(self, sid, name, sources, assume=None, firmware="blank", note=""):
        d = self.d
        P = propagate(d, sources, self.regs, assume)
        leds = led_currents(d, P["v"])
        rdraw, sol = resistor_currents(d, P["v"], on_channels(d, P))
        rails = {}
        for n in d.rails + [x for x in d.cons.get("nets", {}) if d.netcons[x].get("kind") == "switching"]:
            v = P["v"].get(n)
            if n in d.rails or P["parent"].get(n, (None, ""))[1] == "switching":
                rails[n] = {"v": r3(v), "how": P["how"].get(n, "not powered")}
        st = {"id": sid, "name": name, "firmware": firmware, "sources": sources, "rails": rails, "regulators": P["regs"],
              "fets": P["fets"], "leds": [{"ref": r, "rail": rl, "a": r3(a), "why": w} for r, rl, a, w in leds],
              "resistor_draw_a": {k: r3(v) for k, v in rdraw.items()}, "note": note, "assume": assume or {}}
        st["_P"], st["_sol"] = P, sol
        self.states.append(st)
        for ref, t in P["regs"].items():
            if "floats" in t:
                self.finding("warn", f"state '{name}': {ref} {t}. Its output can't be predicted; if the pin has an internal pull, "
                                     f"say so in hints.json (regulators.{ref}.assume)")
        return st

    def power_states(self, prim):
        d = self.d
        self.state("off", "Unpowered", {})
        for s in prim:
            st = self.state(f"{s['id']}_blank", f"{s.get('name', s['id'])} at {s['v']:g} V, blank firmware", {s["net"]: s["v"]},
                            assume={**self.assume_from_hints("blank"), **s.get("assume", {})})        # a switch held by a transistor the analysis does not follow
            for n, r in st["rails"].items():
                hz = d.netcons.get(n, {}).get("max_v", 0) > SELV_V
                if r["v"] and r["v"] > SELV_V or (hz and r["v"]):
                    self.finding("warn" if r["v"] <= SELV_V else "error",
                                 f"with blank firmware {n} is live at {r['v']:g} V ({r['how']}); it is a hazardous-voltage net")
        if len(prim) > 1:
            self.state("all_blank", "All inputs, blank firmware", {s["net"]: s["v"] for s in prim}, assume=self.assume_from_hints("blank"))

    def assume_from_hints(self, firmware):
        out = {}
        for ref, h in self.d.hints.get("regulators", {}).items():
            a = h.get("assume", {})
            if isinstance(a, dict) and firmware in a:
                out[ref] = a[firmware]
            elif isinstance(a, bool):
                out[ref] = a
        for ref, h in self.d.hints.get("fets", {}).items():
            a = h.get("assume", {})
            if isinstance(a, dict) and firmware in a:
                out[ref] = a[firmware]
        return out

    # ------------------------------------------------ stage 0: inspect
    def stage_inspect(self):
        d = self.d
        pol = {"diode": [], "led": [], "cap_pol": [], "ic": [], "tvs": [], "fet": []}
        for r, role in sorted(d.role.items()):
            if role in ("diode", "led", "tvs"):
                pol[role].append(r)
            elif role == "cap" and "Polarized" in d.comps[r]["lib"]:
                pol["cap_pol"].append(r)
            elif role in ("ic", "fet_n", "fet_p", "bjt"):
                pol["ic" if role == "ic" else "fet"].append(r)
        txt = {"diode": "diode cathode band", "led": "LED cathode mark", "cap_pol": "polarised capacitor stripe", "tvs": "TVS / ESD part orientation",
               "ic": "pin 1 mark of each IC", "fet": "transistor orientation"}
        steps = []
        for k, refs in pol.items():
            if refs:
                steps.append(self.add("S0", "visual", k, f"{txt[k]}: {', '.join(refs)}", "magnifier or microscope against the assembly drawing",
                                      {"ok": "matches the drawing"}, "netlist part list", "assembly rework before any power"))
        steps.append(self.add("S0", "visual", "bridges", "solder bridges on fine-pitch pins and no missing parts",
                              "microscope; compare the BOM count with the board", {"ok": "none"}, "", "assembly rework"))
        self.stages.append({"id": "S0", "title": "Inspect, no power", "setup": "Nothing connected.", "checks": steps})

    # ------------------------------------------------ stage 1: unpowered resistance
    def stage_unpowered(self):
        d = self.d
        steps = []
        nets = d.rails + [n for n, v in d.netcons.items() if v.get("kind") == "switching" and v.get("current_a")]
        for n in nets:
            r = d.r_to(n, d.gnd)
            c, cw = d.cap_on(n)
            exp = {"min": 10.0, "warn_below": 100.0, "unit": "ohm"}
            if math.isfinite(r) and r < 10e6:
                exp["max"] = r3(r * 1.1)
                exp["model"] = r3(r)
                basis = (f"resistors alone give {fmt_si(r, 'ohm')} to {d.gnd}; IC inputs only lower it. A reading well above "
                         "means a resistor of the network is open or missing")
            else:
                basis = f"no resistor path to {d.gnd}: expect a high reading" + (f" that climbs as {fmt_si(c, 'F')} charges" if c else "")
            if 0 < c and c > 10e-6:
                basis += f"; {fmt_si(c, 'F')} on the net, wait for the reading to settle"
            hz = (d.netcons.get(n, {}).get("max_v") or 0) > SELV_V
            steps.append(self.add("S1", "r", f"R.{n}", f"{n} to {d.gnd}", f"DMM ohms, black lead on {d.gnd}" +
                                  (" (only after the HV discharge check reads under 60 V; a charged cap can kill the meter)" if hz else ""),
                                  exp, basis, "a short below 10 ohm stops bring-up; record the value so later boards can be compared (within 20 %)",
                                  model="netlist", net=n, hazardous=hz))
        # each rail against the rail that feeds it
        st = next((s for s in self.states if s["id"].endswith("_blank")), None)
        pairs = set()
        if st:
            P = st["_P"]
            for n in d.rails:
                par = P["parent"].get(n)
                if not par or not par[0]:
                    continue
                ref = par[0]
                srcs = self.regs.get(ref, {}).get("in", []) if par[1] == "regulated" else [x for x in set(d.net_of[ref].values()) if x != n and not d.is_ground(x)]
                for m in srcs:
                    if m in d.rails and (m, n) not in pairs and (n, m) not in pairs and par[1] in ("regulated",):
                        pairs.add((m, n))
        for m, n in sorted(pairs):
            r = d.r_to(n, m)
            steps.append(self.add("S1", "r", f"R.{m}-{n}", f"{m} to {n} (input to output of the part between them)", "DMM ohms",
                                  {"min": 1000.0, "unit": "ohm", **({"model": r3(r)} if math.isfinite(r) else {})},
                                  "a regulator or switch that is shorted input to output reads low here",
                                  "a low reading means a failed or misplaced regulator: fix before power", model="netlist"))
        for ref, R in self.regs.items():
            if R.get("sw"):
                for m in R["in"]:
                    steps.append(self.add("S1", "r", f"R.{R['sw']}-{m}", f"{R['sw']} (switch node of {ref}) to {m}", "DMM ohms",
                                          {"min": 100.0, "unit": "ohm"}, "a shorted high-side switch reads low", "replace the regulator"))
        for r, role in sorted(d.role.items()):
            if role != "diode":
                continue
            a, k = d.net_at(r, "A"), d.net_at(r, "K")
            if not (a and k) or d.is_ground(a) and d.is_ground(k):
                continue
            vf = diode_drop(r, d.comps[r])
            lo, hi = (0.1, 0.45) if vf < 0.5 else (0.4, 0.8)
            steps.append(self.add("S1", "diode", f"D.{r}", f"{r} forward drop, {a} to {k}", "DMM diode mode, red on the anode",
                                  {"min": lo, "max": hi, "unit": "V"}, f"{'Schottky' if vf < 0.5 else 'silicon'} junction; parallel parts can pull it lower",
                                  "orientation and part check"))
        self.stages.append({"id": "S1", "title": "Unpowered resistance", "setup": "Board unpowered, all caps discharged, nothing connected.",
                            "checks": steps})

    # ------------------------------------------------ stage 2: first power from each input
    def stage_first_power(self, s):
        d = self.d
        sid = f"S2{s['id'].upper()}"
        st = next(x for x in self.states if x["id"] == f"{s['id']}_blank")
        P, sol = st["_P"], st["_sol"]
        steps = []
        low_v = r3(min(s["v"], max(s["v"] * 0.5, 1.0)))
        if s.get("kind") != "usb" and low_v < s["v"]:
            steps.append(self.add(sid, "i", "I.low", f"input current at {low_v:g} V, {s['i_first_a'] * 1000:g} mA limit",
                                  "bench supply readout, ramp from 0 V", {"max": r3(s["i_first_a"] * 0.8), "unit": "A"},
                                  "the supply must not reach its current limit at half voltage (no short)", "stop and find the short if it does",
                                  supply={"net": s["net"], "v": low_v, "i_limit_a": s["i_first_a"]}))
        # idle input current, lower bound from LEDs and resistors
        i_low = self.input_current(st, s)
        iw = s.get("i_idle_a")
        steps.append(self.add(sid, "i", "I.idle", f"input current at {s['v']:g} V, blank firmware", "bench supply readout or USB meter",
                              {"min": r3(iw[0] if iw else i_low), "max": r3(iw[1] if iw else s["i_first_a"] * 0.8), "unit": "A"},
                              f"{fmt_si(i_low, 'A')} is what the LEDs and resistor networks alone draw (ICs add their quiescent "
                              f"current, not modelled); the limit is {s['i_first_a'] * 1000:g} mA", "firmware power states; quiescent budget",
                              model="netlist", supply={"net": s["net"], "v": s["v"], "i_limit_a": s["i_first_a"]}))
        order = sorted(st["rails"].items(), key=lambda kv: self.depth(P, kv[0]))
        for n, r in order:
            if n == s["net"]:
                continue
            hz = (d.netcons.get(n, {}).get("max_v") or 0) > SELV_V
            if r["v"] is None:
                if n in d.rails:
                    steps.append(self.add(sid, "v", f"V.{n}", f"{n} stays off", "DMM DC volts to " + d.gnd, {"max": 0.3, "abs": True, "unit": "V"},
                                          "not powered in this state: " + self.why_off(P, n), "power sequencing / default-off design intent",
                                          hazardous=hz, net=n))
                continue
            tv, basis, tol = rail_target(d, n)
            par = P["parent"].get(n, (None, ""))
            if par[1] == "regulated":
                R = self.regs[par[0]]
                tol = R["tol"] or 0.05
                basis = P["how"][n]
                if "below regulation" in P["regs"][par[0]] or "dropout" in P["regs"][par[0]]:
                    tol = 0.1
                    basis += "; " + P["regs"][par[0]]
            else:
                tol, basis = 0.05, P["how"][n] + " (diode drops are typical values)"
                if par[1] in ("diode", "body diode"):
                    tol = 0.08
            v = r["v"]
            steps.append(self.add(sid, "v", f"V.{n}", f"{n}", f"DMM DC volts to {d.gnd}" + (" (measure only, one hand, HV probe)" if hz else ""),
                                  {"value": v, "min": r3(v * (1 - tol)), "max": r3(v * (1 + tol)), "unit": "V"}, basis,
                                  "regulator feedback resistors / part choice" if par[1] == "regulated" else "diode or switch drop as designed",
                                  model="netlist", hazardous=hz, net=n))
        for ref, t in P["regs"].items():
            R = self.regs[ref]
            for pin, net, bar in R["en"]:
                if d.is_ground(net) or net in d.rails:
                    continue
                v = sol.get(net)
                if v is not None:
                    steps.append(self.add(sid, "v", f"V.{ref}.{pin}", f"{ref} {pin} ({net})", "DMM DC volts",
                                          {"value": r3(v), "min": r3(v * 0.95 - 0.02), "max": r3(v * 1.05 + 0.02), "unit": "V"},
                                          f"resistor network with blank firmware; {t}", "enable divider / default state", net=net,
                                          hazardous=(d.netcons.get(net, {}).get("max_v") or 0) > SELV_V))
        steps += self.network_checks(sid, st)
        for led in st["leds"]:
            if led["a"]:
                steps.append(self.add(sid, "visual", f"LED.{led['ref']}", f"{led['ref']} lit", "look", {"ok": "lit", "i_a": led["a"]},
                                      led["why"], "status LED resistor value"))
            else:
                steps.append(self.add(sid, "visual", f"LED.{led['ref']}", f"{led['ref']} dark", "look", {"ok": "dark"}, led["why"],
                                      "default state of the LED's driver"))
        self.stages.append({"id": sid, "title": f"First power: {s.get('name', s['id'])}",
                            "setup": self.supply_text(s), "source": s["id"], "state": st["id"], "checks": steps,
                            "stop_if": ["the supply reaches its current limit", "any part gets hot to the touch (or above 20 K rise on a thermal camera)",
                                        "any rail is outside its window", "smell or smoke"]})

    def depth(self, P, n):
        k, seen = 0, set()
        while n in P["parent"] and P["parent"][n][0] and n not in seen:
            seen.add(n)
            ref = P["parent"][n][0]
            ins = self.regs.get(ref, {}).get("in") or [x for x in set(self.d.net_of[ref].values()) if x != n]
            n = next((x for x in ins if x in P["v"] and P["v"][x]), None)
            k += 1
            if n is None:
                break
        return k

    def why_off(self, P, n):
        d = self.d
        for ref, R in self.regs.items():
            if R["out"] == n:
                return f"{ref} {P['regs'][ref]}"
        for ref, t in P["fets"].items():
            if n in d.net_of[ref].values():
                return f"{ref} {t}"
        return "no path from the applied source"

    def input_current(self, st, s):
        """Lower bound of input current: LED and resistor draw on each rail, carried back to the source."""
        d = self.d
        P = st["_P"]
        draw = dict(st["resistor_draw_a"])
        for led in st["leds"]:
            if led["rail"] and led["a"]:
                draw[led["rail"]] = draw.get(led["rail"], 0) + led["a"]
        total = 0.0
        for n, i in draw.items():
            v = P["v"].get(n) or 0
            m, guard = n, 0
            while m != s["net"] and guard < 20:
                guard += 1
                par = P["parent"].get(m)
                if not par or not par[0]:
                    break
                ref, kind = par
                if kind == "regulated" and self.regs[ref]["kind"] != "linear":
                    up = max(self.regs[ref]["in"], key=lambda x: P["v"].get(x) or 0)
                    i = i * v / max(P["v"].get(up) or 1, 0.1)          # 100 % efficiency: this is a lower bound
                    m, v = up, P["v"].get(up) or 0
                else:
                    ins = self.regs.get(ref, {}).get("in") if kind == "regulated" else [x for x in set(d.net_of[ref].values()) if x != m]
                    up = next((x for x in ins if P["v"].get(x)), None)
                    if up is None:
                        break
                    m, v = up, P["v"].get(up)
            total += i
        return total

    def network_checks(self, sid, st):
        """Divider and pull-up voltages the resistor network sets with blank firmware: feedback pins, monitors, pull-ups."""
        d = self.d
        sol = st["_sol"]
        out = []
        fb = {}
        for ref, R in self.regs.items():
            for p, pin in d.pins[ref].items():
                if clean(pin["name"]) in ("FB", "FBX", "ADJ", "VFB", "FB1"):
                    fb[d.net_of[ref].get(p)] = (ref, clean(pin["name"]))
        for n in sorted(sol):
            v = sol[n]
            if v is None or n in d.rails or d.is_ground(n) or n in st["rails"]:
                continue
            ok, drivers = True, []
            for r, p in d.nl["nets"].get(n, []):
                role = d.role[r]
                t = d.pin_kind(r, p)
                if role in ("resistor", "cap", "connector", "switch", "conductor", "fuse", "open"):
                    continue
                if role in ("ic",) and t in ("input", "bidirectional", "tri_state", "no_connect", "open_collector", "open_emitter"):
                    if t != "input":
                        drivers.append(f"{r}.{clean(d.pins[r][p]['name'])}")
                    continue
                if role in ("fet_n", "fet_p", "bjt") and clean(d.pins[r].get(p, {}).get("name")) in ("G",):
                    continue
                ok = False
            if not ok:
                continue
            if abs(v) < 0.02:
                continue
            fixed = {k: x for k, x in st["_P"]["v"].items() if x is not None and st["_P"]["parent"].get(k, (None, ""))[1] != "switching"}
            vm = d.solve({**fixed, **{g: 0.0 for g in d.grounds}}, extra_g=[(n, d.gnd, 1e-7)] + on_channels(d, st["_P"])).get(n)
            what = f"{n}"
            feeds = "pull-up / divider values"
            basis = "resistor network with the live rails fixed"
            if n in fb:
                ref, pname = fb[n]
                vfb = d.fact(ref, "VFB")
                what = f"{n} ({ref} {pname})"
                feeds = "feedback divider: the regulator is regulating to the right point"
                if vfb:
                    basis += f"; should equal {ref} VFB {vfb:g} V when the rail is right"
            if drivers:
                basis += f"; {', '.join(drivers[:3])} must be high-impedance (blank firmware)"
            how = "DMM DC volts"
            if vm is not None and abs(vm - v) > 0.01 * abs(v):
                basis += f"; {v:.4g} V unloaded, {vm:.4g} V as a 10 Mohm meter reads it (the expected value)"
                how = "DMM DC volts, 10 Mohm input (it loads this node)"
                v = vm
            out.append(self.add(sid, "v", f"V.{n}", what, how,
                                {"value": r3(v), "min": r3(v * 0.95 - 0.01), "max": r3(v * 1.05 + 0.01), "unit": "V"}, basis, feeds, net=n,
                                model="netlist", hazardous=(d.netcons.get(n, {}).get("max_v") or 0) > SELV_V))
        return out

    def supply_text(self, s):
        if s.get("kind") == "usb":
            t = (f"{s.get('name', 'USB')} into {s.get('connector', s['net'])} through a USB power meter. Start with a 5 V-only port "
                 f"(a computer port or a plain 5 V charger) before any PD charger.")
        else:
            t = (f"Bench supply on {s['net']} ({s.get('connector', 'its input')}): set {s['v']:g} V, current limit "
                 f"{s['i_first_a'] * 1000:g} mA, output off while connecting.")
        if s.get("kind") == "usb":
            if s.get("ceiling_v"):
                t += f" A USB port has no OVP to set: the meter must read at most {s['ceiling_v']:g} V ({s['limited_by']})."
        elif s.get("ovp_v"):
            t += f" Set the supply's OVP to {s['ovp_v']:g} V by hand (ceiling {s['ceiling_v']:g} V: {s['limited_by']})."
        return t

    # ------------------------------------------------ stage 3: program
    def stage_program(self):
        d = self.d
        steps = []
        for m in d.mcus():
            names = {clean(p["name"]) for p in d.pins[m].values()}
            h = d.hints.get("program", {}).get(m, {})
            how = h.get("how") or ("SWD: probe set to sense the target's supply (do not let it drive 3.3 V into the board)"
                                   if {"SWDIO", "SWCLK"} & names or any("SWD" in x for x in names) else "see the part's datasheet")
            steps.append(self.add("S3", "action", f"FLASH.{m}", f"program {m} ({d.comps[m]['lib'].split(':')[-1]}) with the bring-up firmware",
                                  how, {"ok": h.get("ok", "the probe reads the part's ID and the flash verifies")}, "",
                                  "firmware toolchain and pin map"))
            steps.append(self.add("S3", "i", f"I.after.{m}", "input current after programming, firmware idle", "supply readout",
                                  {"unit": "A", **({"max": h["idle_max_a"]} if "idle_max_a" in h else {})},
                                  "record: the first measured idle current", "firmware power states"))
        if steps:
            self.stages.append({"id": "S3", "title": "Program", "setup": "Powered as at the end of stage 2. Connect the debug probe only "
                                "while the board is powered.", "checks": steps})

    # ------------------------------------------------ hint states (programmed, other inputs)
    def stage_hint_states(self):
        """States from hints.json. Keys: id, name, sources {net: V} (supplies), rails {net: {expect_v, tol, why}} (what a
        regulator is set to in this state, propagated like a source but not a supply), assume, firmware, after (S0, S1,
        S2, S3 or S5: where the stage goes; default after S3), setup, note, stop_if, human_only, checks."""
        d = self.d
        srcs = {s["net"]: s for s in self.src if not s.get("role")}
        for i, h in enumerate(d.hints.get("states", [])):
            sid = f"S4{chr(65 + i)}"
            fw = h.get("firmware", "programmed")
            assume = {**self.assume_from_hints(fw), **(h.get("assume") or {})}
            set_rails = {n: r["expect_v"] for n, r in (h.get("rails") or {}).items()}
            st = self.state(h["id"], h["name"], {**h["sources"], **set_rails}, assume=assume, firmware=fw, note=h.get("note", ""))
            st["supplies"] = h["sources"]
            for n, v in h["sources"].items():                     # U5: every supply of a state within its ceiling
                s = srcs.get(n)
                c = s.get("ceiling_v") if s else self.ceiling(n, abs(v) or 1.0)["ceiling_v"]
                if c is not None and abs(v) > c + 1e-9:
                    self.finding("error", f"state '{h['name']}' puts {abs(v):g} V on {n}, above its ceiling {c:g} V")
            for n, v in set_rails.items():                       # a set-point is held by the board: check it against the net's ratings
                c = self.ceiling(n, abs(v) or 1.0)["ceiling_v"]
                if c is not None and abs(v) > c + 1e-9:
                    if h.get("over_ceiling_ok"):
                        self.finding("info", f"state '{h['name']}' sets {n} to {abs(v):g} V, above its ceiling {c:g} V, on purpose: {h['over_ceiling_ok']}")
                    else:
                        self.finding("error", f"state '{h['name']}' sets {n} to {abs(v):g} V, above its ceiling {c:g} V "
                                              "(give over_ceiling_ok with a reason if that is the test)")
            live_hv = any((r["v"] or 0) > SELV_V for r in st["rails"].values()) or any(v > SELV_V for v in set_rails.values())
            if live_hv and not h.get("human_only"):
                self.finding("error", f"state '{h['name']}' has a net above {SELV_V:g} V and is not marked human_only in hints.json")
            steps = []
            for n, r in st["rails"].items():
                if n in h["sources"] or n not in d.rails and not r["v"]:
                    continue
                hz = (d.netcons.get(n, {}).get("max_v") or 0) > SELV_V or (r["v"] or 0) > SELV_V
                if r["v"] is None:
                    steps.append(self.add(sid, "v", f"V.{n}", f"{n} stays off", "DMM DC volts", {"max": 0.3, "abs": True, "unit": "V"},
                                          self.why_off(st["_P"], n), "sequencing", net=n, hazardous=hz))
                else:
                    hr = (h.get("rails") or {}).get(n, {})
                    tol = hr.get("tol") or rail_target(d, n)[2] or 0.05
                    steps.append(self.add(sid, "v", f"V.{n}", n, "DMM DC volts" + (" (measure only, HV probe)" if hz else ""),
                                          {"value": r["v"], "min": r3(r["v"] * (1 - tol)), "max": r3(r["v"] * (1 + tol)), "unit": "V"},
                                          (f"set for this state: {hr.get('why', '')}" if hr else r["how"]), "rail as designed",
                                          model="netlist", net=n, hazardous=hz))
            if h.get("network"):
                steps += self.network_checks(sid, st)
            for c in h.get("checks", []):
                net = c.get("net")
                hz = c.get("hazardous")
                if hz is None:
                    hz = live_hv if not net else ((d.netcons.get(net, {}).get("max_v") or 0) > SELV_V or
                                                  ((st["rails"].get(net) or {}).get("v") or 0) > SELV_V or live_hv and net not in st["rails"])
                steps.append(self.add(sid, c.get("kind", "text"), c["id"], c["what"], c.get("measure", ""), c.get("expect", {}),
                                      c.get("basis", "hints.json"), c.get("feeds", ""), model=c.get("model"), net=net, hazardous=bool(hz)))
            stg = {"id": sid, "title": h["name"], "setup": h.get("setup", ""), "state": h["id"], "checks": steps,
                   "stop_if": h.get("stop_if", []), "after": h.get("after", "S3"), "note": h.get("note", "")}
            if h.get("human_only") or live_hv:
                stg["human_only"] = True
            self.stages.append(stg)

    # ------------------------------------------------ stage 5: load, switching, heat, model calibration
    def stage_load_and_switching(self, prim):
        d = self.d
        steps = []
        g = self.grade or {}
        hot = g.get("hot", {})
        dc = g.get("dc", {})
        th = g.get("thermal", {})
        for ref, R in self.regs.items():
            if R["kind"] in ("buck", "boost") and R.get("sw") or R["kind"] in ("buck", "boost"):
                f = d.fact(ref, "FSW")
                fu = ((d.limits_of(ref) or {}).get("facts", {}).get("FSW") or {}).get("unit", "Hz")
                if f:
                    f = f * {"Hz": 1, "kHz": 1e3, "MHz": 1e6}.get(fu, 1)
                hf = d.hints.get("regulators", {}).get(ref, {}).get("fsw_hz")
                if hf:
                    f = hf
                ftol = d.hints.get("regulators", {}).get(ref, {}).get("fsw_tol", 0.15)
                sw = R.get("sw") or next((n for n, v in d.netcons.items() if v.get("kind") == "switching" and ref in d.parts_on(n)), None)
                if not sw:
                    for hl in d.cons.get("hot_loops", {}).values():
                        if any(p.split(".")[0] == ref for p in hl["switch_pins"]) or hl.get("controller") == ref:
                            sw = next((n for n, v in d.netcons.items() if v.get("kind") == "switching" and
                                       any(p.split(".")[0] in d.parts_on(n) for p in hl["switch_pins"])), None)
                    if not sw and len(self.regs) and d.hints.get("regulators", {}).get(ref, {}).get("sw_net"):
                        sw = d.hints["regulators"][ref]["sw_net"]
                if sw:
                    steps.append(self.add("S5", "f", f"F.{sw}", f"{sw} switching frequency ({ref})", "scope on the switch node, spring-tip ground",
                                          {"value": f, "min": r3(f * (1 - ftol)), "max": r3(f * (1 + ftol)), "unit": "Hz"} if f else {"unit": "Hz"},
                                          (f"{ref} switching frequency from hints.json" if hf else f"{ref} FSW from its limits file") + "; measure at a light, steady load" if f else "no FSW fact: record it", "inductor and loss estimates", net=sw,
                                          hazardous=(d.netcons.get(sw, {}).get("max_v") or 0) > SELV_V))
        for name, h in d.cons.get("hot_loops", {}).items():
            L = (hot.get(name) or {}).get("all_parallel_with_esl_nH")
            sw = next((n for n, v in d.netcons.items() if v.get("kind") == "switching" and any(p.split(".")[0] in d.parts_on(n) for p in h["switch_pins"])), None)
            exp = {"unit": "nH"}
            if L:
                exp.update({"model": L})
            steps.append(self.add("S5", "ring", f"RING.{name}", f"hot loop {name}: ringing frequency on {sw or 'the switch node'}, then again "
                                  f"with a known capacitor C_add across the low-side switch (about 1 to 2 x the switch's output capacitance, C0G, "
                                  f"rated at least 2 x the switch-node swing; fit it with the board off and discharged)",
                                  ("HV: probe and C_add fitted with the board off, a 100x or differential probe rated for the swing, hands off "
                                   "while live" if (d.netcons.get(sw, {}).get("max_v") or 0) > SELV_V else
                                   "scope, 20 MHz bandwidth limit off, spring-tip ground at the switch node")
                                  + "; record f1, f2 and C_add (`bringup.py record ... --ring f1,f2,cadd_pF`), which gives the loop inductance. "
                                  "C_add dissipates C x V^2 x f_sw: keep the run short",
                                  exp, ("PEEC solver " + f"{L:g} nH from the layout grade" if L else "no layout grade given: the measured value is "
                                        "kept for when one is"), "gate resistors and snubbers; calibrates the hot-loop solver", model="peec_loop",
                                  loop=name, net=sw, hazardous=(d.netcons.get(sw, {}).get("max_v") or 0) > SELV_V))
        mcus = set(d.mcus())
        outs = {R["out"]: ref for ref, R in self.regs.items() if ref not in mcus}
        stb = next((x for x in self.states if x["id"].endswith("_blank")), None)
        for n in d.rails:
            ia = d.netcons[n].get("current_a")
            if not ia or n in [s["net"] for s in prim]:
                continue
            if n in outs:
                R = self.regs[outs[n]]
                tv, tol = R["target"], R["tol"]
            elif True:
                continue                        # a rail fed through a diode or fuse: its load test is the regulator's or the source's
            else:
                par = stb and stb["_P"]["parent"].get(n, (None, ""))
                if not par or par[1] not in ("conductor", "diode", "fet") or not (stb["rails"].get(n) or {}).get("v"):
                    continue
                tv, tol = stb["rails"][n]["v"], 0.08
                if not any(d.role[r] == "connector" for r in d.parts_on(n)):
                    continue                      # an internal net on the way to a regulator: loaded through it, not here
            if tv is None:
                continue
            exp = {"value": tv, "min": r3(tv * (1 - (tol or 0.05))), "max": r3(tv * (1 + (tol or 0.05))), "unit": "V"}
            steps.append(self.add("S5", "v", f"VLOAD.{n}", f"{n} at its declared load {ia:g} A", "electronic load or power resistor at the "
                                  "far end of the rail, DMM at the load", exp, "constraints current_a",
                                  "output capacitance and copper width", net=n,
                                  hazardous=(d.netcons.get(n, {}).get("max_v") or 0) > SELV_V))
            for t in (dc.get(n) or {}).get("terminals", []):
                steps.append(self.add("S5", "drop", f"DROP.{n}.{t['ref']}", f"copper drop on {n} from its source to {t['ref']} at {t['current_a']:g} A",
                                      "4-wire: DMM mV between the source pad and the load pad at a known current",
                                      {"model": t["drop_mV"], "max": r3(t["drop_mV"] * 1.5), "unit": "mV"},
                                      f"DC copper solver {t['drop_mV']} mV ({t['R_mohm']} mohm)", "copper width and vias; calibrates the DC solver",
                                      model="dc_copper", current_a=t["current_a"]))
        for ref, h in d.cons.get("heat", {}).items():
            tj = d.fact(ref, "THETA_JA")
            pred = (th.get("parts") or {}).get(ref)
            basis = f"{h['w']} W ({h.get('why', '')})"
            exp = {"unit": "K"}
            model = None
            if pred is not None:
                exp.update({"model": pred, "max": r3(pred * 1.3)}); basis += f"; board thermal model {pred} K"; model = "thermal"
            elif tj:
                exp.update({"model": r3(h["w"] * tj), "max": r3(h["w"] * tj * 1.3)}); basis += f"; x {tj} K/W theta-JA = {h['w'] * tj:.3g} K"
                model = "theta_ja"
            hzp = any((d.netcons.get(n, {}).get("max_v") or 0) > SELV_V for n in set(d.net_of[ref].values()))
            steps.append(self.add("S5", "temp", f"TEMP.{ref}", f"{ref} temperature rise at full load after 30 min",
                                  ("thermal camera only (the part sits on a hazardous-voltage net), tape spot for emissivity" if hzp else
                                   "thermocouple on the part or a thermal camera with a tape spot for emissivity") + "; subtract ambient", exp, basis,
                                  "thermal derating and copper area; calibrates the thermal model", model=model, w=h["w"], hazardous=hzp))
        if steps:
            hv5 = any(self.checks_by_id(x).get("hazardous") for x in steps)
            self.stages.append({"id": "S5", "title": "Load, switching and heat (feeds the models)", **({"human_only": True} if hv5 else {}),
                                "setup": "Programmed board with outputs enabled as the stage-4 state allows. Raise load in steps of a quarter "
                                         "of the declared current; watch the input current and part temperatures.", "checks": steps})

    def stage_functional(self):
        hs = self.d.hints.get("functional", [])
        if not hs:
            return
        hvnets = {n for n, v in self.d.netcons.items() if (v.get("max_v") or 0) > SELV_V}
        # functional_groups: {"before": {"title": "Before any order", "setup": "..."}, ...} splits the stage by who needs the check, in that order
        groups = self.d.hints.get("functional_groups") or {None: {"title": "Functional checks", "setup": "Programmed board."}}
        for c in hs:
            if c.get("group") not in groups:
                self.finding("warn", f"functional check {c['id']}: group {c.get('group')!r} is not in functional_groups; listed in the last group")
        last = list(groups)[-1]
        for g, t in groups.items():
            steps = [self.add("S6", c.get("kind", "text"), c["id"], c["what"], c.get("measure", ""), c.get("expect", {}), c.get("basis", ""),
                              c.get("feeds", ""), model=c.get("model"), net=c.get("net"), **({"group": g} if g else {}),
                              hazardous=bool(c.get("hazardous", bool(hvnets) and (c.get("net") in hvnets or not c.get("net")))))
                     for c in hs if c.get("group") == g or g == last and c.get("group") not in groups]
            if steps:
                self.stages.append({"id": "S6", "title": t["title"], "setup": t.get("setup", "Programmed board."), "checks": steps,
                                    **({"human_only": True} if hvnets else {})})

    # ------------------------------------------------ hazards
    def hazard_rules(self, prim):
        d = self.d
        H = self.hazards
        for s in prim:
            if s.get("kind") != "usb":
                H.append({"rule": f"{s['net']}: never above {s.get('never_v')} V; keep the supply at or under {s.get('ceiling_v')} V "
                                  f"(OVP {s.get('ovp_v')} V, set by hand)", "why": s.get("limited_by") or "no rating found"})
            prot = [r for r in d.parts_on(s["net"]) if d.role[r] in ("fuse", "tvs")]
            if not prot:
                H.append({"rule": f"{s['net']} has no fuse or TVS on it: the supply's current limit is the only protection",
                          "why": "first power at a low current limit"})
        hv = [n for n, v in d.netcons.items() if (v.get("max_v") or 0) > SELV_V]
        if hv:
            H.append({"rule": f"hazardous voltage on {', '.join(hv)} (above {SELV_V:g} V DC): measure only, one hand, probes clipped on before "
                              "power, never adjust or touch while live; an agent never enables this output", "why": "SELV limit"})
            for n in hv:
                v = d.netcons[n]
                c, _ = d.cap_on(n)
                r = d.r_to(n, d.gnd)
                v0 = v.get("max_v") or v.get("normal_v")
                if c < 10e-9 or v.get("kind") == "switching":
                    continue
                if math.isfinite(r):
                    tau = r * c
                    t = tau * math.log(max(v0, SELV_V + 1) / SELV_V)
                    self.add("S5", "t", f"DISCHARGE.{n}", f"{n} falls below {SELV_V:g} V after power off", "DMM on the net, time from supply off",
                             {"model": r3(t), "max": r3(t * 2 + 1), "unit": "s"},
                             f"{fmt_si(c, 'F')} through {fmt_si(r, 'ohm')} (bleeder and divider): tau {tau:.3g} s", "bleeder value; safe-to-touch time",
                             model="netlist", hazardous=True, net=n)
                    H.append({"rule": f"after power off wait {t * 2 + 1:.0f} s and check {n} < {SELV_V:g} V before touching",
                              "why": f"tau {tau:.3g} s from {fmt_si(c, 'F')} and {fmt_si(r, 'ohm')}"})
                    for stg in self.stages:
                        if stg["id"] == "S5":
                            stg["checks"].append(self.checks[-1]["id"])
                else:
                    H.append({"rule": f"{n} has no bleeder path to ground: discharge it by hand through a resistor before touching",
                              "why": "no resistor from the net to ground"})
        if d.mcus():
            H.append({"rule": "connect the debug probe only while the board is powered, with the probe set to sense (not supply) the target voltage",
                      "why": "a probe's pull-ups back-power an unpowered MCU through its pins"})
        for n, v in d.netcons.items():
            if v.get("kind") == "switching" and (v.get("swing_v") or 0) > 20:
                H.append({"rule": f"{n}: scope with a spring-tip ground only; a ground lead adds ringing and can short the node",
                          "why": f"{v.get('swing_v')} V swing, {v.get('edge_ns')} ns edges"})
        for h in d.hints.get("hazards", []):
            H.append(h)

    # ------------------------------------------------ output
    def to_json(self):
        d = self.d
        files = {k: sha(os.path.join(d.dir, p)) for k, p in (("netlist", "out/netlist.json"), ("constraints", "out/constraints.json"),
                                                            ("hints", "bringup/hints.json"))}
        files["limits"] = limits_sha(d.dir)
        states = [{k: v for k, v in s.items() if not k.startswith("_")} for s in self.states]
        # stage order: generated stages in their place, hint stages after the stage they name
        order = ["S0", "S1", "S2", "S3", "S5", "S6"]
        pos = {id(st): i for i, st in enumerate(self.stages)}
        def key(st):
            base = st["id"][:2]
            if base == "S4":
                a = st.get("after", "S3")
                exact = [x for x in self.stages if x["id"] == a]
                if exact and a[:2] == "S2":                    # right after that one input's stage
                    return (order.index("S2"), 0, pos[id(exact[0])] + 0.5)
                a = a[:2]
                return (order.index(a) if a in order else 3, 1, pos[id(st)])
            return (order.index(base) if base in order else 3, 0, pos[id(st)])
        self.stages.sort(key=key)
        skip = self.d.hints.get("skip_checks", {})
        if skip:
            gone = [c for c in self.checks if c["id"] in skip]
            if gone:
                self.finding("info", f"{len(gone)} generated checks left out by hints.json skip_checks (reasons in the hints file): "
                                     + ", ".join(c["id"] for c in gone))
            self.checks = [c for c in self.checks if c["id"] not in skip]
            for st in self.stages:
                st["checks"] = [x for x in st["checks"] if x not in skip]
        return {"board": d.name, "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "status": "paper plan: worked out from the design files, not yet tried on hardware",
                "inputs": files, "grade": self.grade.get("_dir") if self.grade else None,
                "sources": self.src, "regulators": {r: {k: v for k, v in R.items()} for r, R in self.regs.items()},
                "states": states, "stages": self.stages, "checks": self.checks, "hazards": self.hazards, "findings": self.findings,
                "decisions": sorted({c["feeds"] for c in self.checks if c["feeds"]}),
                "hints_why": {k: {r: (v.get("why") if isinstance(v, dict) else None) for r, v in h.items()}
                              for k, h in self.d.hints.items() if k in ("regulators", "fets", "rails", "program") and isinstance(h, dict)}}


def load_grade(gdir):
    if not gdir:
        return None
    out = {"_dir": gdir}
    for k in ("hot", "dc", "thermal"):
        p = os.path.join(gdir, f"{k}.json")
        if os.path.exists(p):
            out[k] = json.load(open(p))
    return out


# ---------------------------------------------------------------- markdown and csv

def fmt_expect(e):
    u = e.get("unit", "")
    if "ok" in e:
        return e["ok"]
    parts = []
    if "value" in e and e["value"] is not None:
        parts.append(f"{fmt_si(e['value'], u)}")
    if "min" in e and "max" in e:
        parts.append(f"[{fmt_si(e['min'], u)} .. {fmt_si(e['max'], u)}]")
    elif "min" in e:
        parts.append(f">= {fmt_si(e['min'], u)}")
    elif "max" in e:
        parts.append(f"<= {fmt_si(e['max'], u)}")
    if "model" in e and e.get("model") is not None and "value" not in e:
        parts.append(f"model {fmt_si(e['model'], u)}")
    return " ".join(parts) or f"record ({u})"


def to_md(p):
    L = [f"# Bring-up plan: {p['board']}", "",
         f"Generated {p['generated']} by `tools/bringup/bringup.py plan` from the design files "
         f"(netlist {p['inputs']['netlist']}, constraints {p['inputs']['constraints']}, hints {p['inputs']['hints'] or 'none'}"
         + (f", layout grade {p['grade']}" if p.get("grade") else "") + "). "
         f"**Status: {p['status']}.** Edit `bringup/hints.json` or the design, then regenerate; do not edit this file.", ""]
    if p["findings"]:
        L += ["## Findings from the analysis", ""]
        L += [f"- **{f['level']}**: {f['text']}" for f in p["findings"]] + [""]
    L += ["## Sources and safe limits", "", "| Source | Net | Kind | Nominal | First-power limit | Ceiling | Never above | Limited by |",
          "|---|---|---|---|---|---|---|---|"]
    for s in p["sources"]:
        if s.get("role"):
            continue
        L.append(f"| {s.get('name', s['id'])} | {s['net']} | {s.get('kind', 'bench')} | {s['v']:g} V | {s.get('i_first_a', 0) * 1000:g} mA | "
                 f"{s.get('ceiling_v')} V (OVP {s.get('ovp_v')} V) | {s.get('never_v')} V | {s.get('limited_by')} |")
    outs = [s for s in p["sources"] if s.get("role")]
    if outs:
        L += ["", "Other rails on connectors (outputs or headers, not inputs): " + ", ".join(f"{s['net']} ({s.get('connector')})" for s in outs)
              + ". Do not feed them from a supply."]
    L += ["", "## Power states", "", "What each rail does in each state, worked out from the netlist (diode drops and enable thresholds are "
          "typical unless the limits file gives them).", ""]
    rails = list(p["states"][0]["rails"].keys())
    L += ["States: " + "; ".join(f"`{s['id']}` {s['name']}" for s in p["states"]) + ".", ""]
    hdr = "| Rail | " + " | ".join(f"`{s['id']}`" for s in p["states"]) + " |"
    L += [hdr, "|---|" + "---|" * len(p["states"])]
    for n in rails:
        row = []
        for s in p["states"]:
            r = s["rails"].get(n, {})
            row.append("switching" if r.get("how", "").startswith("switching") else (f"{r['v']:g} V" if r.get("v") is not None else "off"))
        L.append(f"| {n} | " + " | ".join(row) + " |")
    L += ["", "Regulators and switches:", ""]
    for s in p["states"][1:]:
        L.append(f"- *{s['name']}*: " + "; ".join(f"{r} {t}" for r, t in {**s["regulators"], **s["fets"]}.items()))
    hw = [(k, r, w) for k, h in p.get("hints_why", {}).items() for r, w in h.items() if w]
    if hw:
        L += ["", "Facts taken from `hints.json`:", ""] + [f"- {k} {r}: {w}" for k, r, w in hw]
    srcw = [s for s in p["sources"] if s.get("why")]
    if srcw:
        L += [""] + [f"- source {s['id']}: {s['why']}" for s in srcw]
    L += ["", "## Hazards and rules", ""] + [f"- {h['rule']} ({h['why']})" for h in p["hazards"]] + [""]
    byid = {c["id"]: c for c in p["checks"]}
    for st in p["stages"]:
        L += [f"## {st['id']}: {st['title']}", ""]
        if st.get("human_only"):
            L += ["**Hazardous voltage: a person does this stage by hand. No agent or script enables this state.**", ""]
        L += [st.get("setup", ""), ""]
        if st.get("note"):
            L += [st["note"], ""]
        if st.get("stop_if"):
            L += ["Stop if: " + "; ".join(st["stop_if"]) + ".", ""]
        L += ["| Check | What | How | Expect | Why | Feeds |", "|---|---|---|---|---|---|"]
        for cid in st["checks"]:
            c = byid[cid]
            hz = " **HV**" if c.get("hazardous") else ""
            L.append(f"| `{c['id']}`{hz} | {c['what']} | {c['measure']} | {fmt_expect(c['expect'])} | {c['basis']} | {c['feeds']} |")
        L.append("")
    L += ["## Decisions the measurements feed", ""] + [f"- {x}" for x in p["decisions"]] + ["",
          "## Recording", "", "Record each reading with `python3 tools/bringup/bringup.py record designs/<board> --board <serial> <check id> <value>`, "
          "or fill in `log.csv` and import it with `bringup.py import`. `bringup.py compare` shows measured against predicted; "
          "`bringup.py calib` pools the model checks of every board.", ""]
    return "\n".join(L)


def to_csv(p):
    import csv, io
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(["check", "stage", "what", "min", "typ", "max", "unit", "measured", "pass", "instrument", "note"])
    for c in p["checks"]:
        e = c["expect"]
        w.writerow([c["id"], c["stage"], c["what"], e.get("min", ""), e.get("value", e.get("model", "")), e.get("max", ""), e.get("unit", ""),
                    "", "", "", ""])
    return f.getvalue()


def main(ddir, grade=None, out=None):
    d = Design(ddir)
    p = Plan(d, load_grade(grade)).build()
    out = out or os.path.join(d.dir, "bringup")
    os.makedirs(out, exist_ok=True)
    json.dump(p, open(os.path.join(out, "plan.json"), "w"), indent=1)
    open(os.path.join(out, "plan.md"), "w").write(to_md(p))
    open(os.path.join(out, "log.csv"), "w").write(to_csv(p))
    return p, out

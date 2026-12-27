"""Voltage propagation and supply domains (review note 06, R2): work out how high each net can go from the circuit
itself, then compare that with what the design declares.

Two propagations over the netlist, both lower bounds ("this net reaches at least X V in some state"):
  V  every declared max_v is a seed, plus the sources below; a net whose declared max_v is well under what its
     neighbours push into it is a finding (a lowered declaration, a pull-up moved to a higher rail ...)
  P  sources only, no declared max_v (except cell nets): what the rails really run at in normal use
Sources: a connector whose value names a voltage ("12-24V IN") on its one non-ground net, USB VBUS (5 V), a
regulator output (expect() target bound at a FB pin, a fixed regulator's voltage in its part number, an IC
power_out pin on a net named for a voltage), the literal top voltage of a divider expect ("39 * Rbot / (Rtop +
Rbot)"), cell/battery nets as declared, and bootstrap nets (their switch node + 2.5 V, or + the feed diode).
Paths: resistors up to 100 ohm, inductors, ferrites and fuses pass the voltage on (never out of a switch node,
never into a net tied to ground through a sense resistor); a FET or BJT channel passes it both ways (closed in some
state; a switch node passes its P value); a diode passes it forward less 0.4/0.7 V; a resistor network sets a node
with no driver by conductance-weighted average (divider taps, pull-ups; with two or more independent drivers, one
at a time from its real source, the rest at 0 V); a logic IC (all supplies declared up to 5.5 V) drives its output,
I/O and reset nets to its supply unless the net is a divider tap; a converter's SW pin reaches its input. Clamps cap
a node: a diode into a sourced rail (+0.7 V), a TVS or zener to ground (about its breakdown), an LED (1.8 V) or a
base-emitter junction (1 V) to ground. Thermistors are left out (they can go nearly open). An IC's power_in pin
passes nothing on, and a net with an IC passive pin is not averaged (the pin may sink current).
Findings (prefix: what):
  vprop:     a net's declared max_v is below what the circuit pushes into it
  vcap:/vabs: a capacitor rating or a limits-file row is exceeded by the propagated voltage (only where it is above
             the declared max_v, so the intent gate's own findings are not repeated)
  vreg:      a regulator's target (or fixed part voltage) disagrees with its output net's name, its declared max_v,
             its loads' limits, or another source that holds the net higher
  vclamp:    a TVS whose stand-off is below the rail's normal voltage, or far above it
  polarity:  a diode/TVS/zener/LED forward-biased into ground or against its rail, a polarised capacitor reversed,
             a bootstrap diode reversed, a diode pointing from a load net into a regulator output
  vsupply:   a supply pin that no source reaches (a series diode turned round, a supply pin on a signal net)
  domain:    an IC input or I/O pin on a net driven above the IC's own supply (no limits row allows it)
  strap:     a regulator enable / shutdown / sleep pin tied straight to ground
"""
import re

GNDN = re.compile(r"^(GND|PGND|AGND|DGND|SGND|VSS|AVSS|DVSS|0V)$|GND$")
SWPIN = re.compile(r"^(SW|LX|PH_SW)\d*$")
BOOTPIN = re.compile(r"^(BST|BOOT|CB|BTST|BS|HB|VB)\d*$")
RSTPIN = re.compile(r"^N?(RST|RESET|RSTN|MCLR)$")
FBPIN = re.compile(r"^(FB|FBX|VFB|ADJ|FB\d)$")
TVSV = re.compile(r"^(SMBJ|SMAJ|SMCJ|SMDJ|P6KE|P4KE|1\.5KE|SMF|SMLJ)(\d+(?:\.\d+)?)(C?A)$")
CHAN = {"D", "S", "C", "E", "SW", "D1", "D2", "S1", "S2"}
LOW_OHM, MARGIN = 100.0, 0.9


def ohms(v):
    m = re.match(r"^(\d+(?:\.\d+)?)\s*([mRkM]?)", v)
    return float(m.group(1)) * {"": 1, "R": 1, "m": 1e-3, "k": 1e3, "M": 1e6}[m.group(2)] if m else None


def name_volts(net):
    """3V3 -> 3.3, 5V0 / 5V / PP5V -> 5, 12V -> 12, V12 -> 12 (one unambiguous token of the net name), else None."""
    vs = set()
    for t in re.split(r"[_/\-\s+]+", net.upper()):
        m = re.match(r"^(?:PP|P|VCC|VDD|V)?(\d{1,2})V(\d{0,2})$", t) or re.match(r"^V(\d{1,2})()$", t)
        if m: vs.add(float(m.group(1) + ("." + m.group(2) if m.group(2) else "")))
        m = re.match(r"^(\d{1,2}\.\d{1,2})V$", t)
        if m: vs.add(float(m.group(1)))
    return vs.pop() if len(vs) == 1 else None


def fixed_volts(value):
    """AP2112K-3.3 / LP5907MFX-3.3 -> 3.3, HT7533 -> 3.3; None when the part number carries no voltage."""
    m = re.search(r"[-_](\d{1,2}\.\d{1,2})(?![\d])", value) or re.search(r"(\d)V(\d)", value)
    if m: return float(m.group(1)) if m.lastindex == 1 else float(f"{m.group(1)}.{m.group(2)}")
    m = re.match(r"^HT7[3-5](\d)(\d)", value)
    return float(f"{m.group(1)}.{m.group(2)}") if m else None


def clamp_volts(value):
    """Roughly where a TVS or zener starts to conduct: 1.25 x a TVS stand-off, a zener's nominal voltage."""
    m = TVSV.match(value)
    if m: return 1.25 * float(m.group(2))
    m = re.search(r"(\d{1,3})V(\d)?", value) or re.match(r"^(?:BZT52|BZX\d*)[A-Z]*?C(\d+)(?:V(\d))?", value)
    return 1.05 * float(m.group(1) + ("." + m.group(2) if m.group(2) else "")) if m else None


def pn(p): return re.sub(r"[~{}]", "", p["name"])


def check(d, cons, ctx):
    symlib, limits, kbmap = ctx["symlib"], ctx["limits"], ctx["kbmap"]
    comps, nets = d["comps"], d["nets"]
    decl = {n: v["max_v"] for n, v in cons.get("nets", {}).items() if "max_v" in v}
    normal = {n: v["normal_v"] for n, v in cons.get("nets", {}).items() if "normal_v" in v}
    kind = {n: v.get("kind") for n, v in cons.get("nets", {}).items()}
    on = {}                                                     # ref -> {pin num: net}
    for n, nodes in nets.items():
        for r, p in nodes: on.setdefault(r, {})[p] = n
    pins = {}
    for r, c in comps.items():
        try: pins[r] = symlib.pins(*c["lib"].split(":"))
        except Exception: pins[r] = []
    def pnet(r, p): return on.get(r, {}).get(p["num"])
    gnd = {n for n in nets if decl.get(n) == 0 or GNDN.search(n.split("/")[-1].upper())}
    lib = {r: c["lib"] for r, c in comps.items()}
    def is_ic(r):
        return (not lib[r].startswith(("Device:", "Connector", "Jumper:", "Switch:")) and not r[:1] in "QDJ" and len(pins[r]) >= 3
                and not re.match(r"(R|C|L|FB|F|TH|RN)\d", r))
    ics = [r for r in comps if is_ic(r)]
    out = set()

    # ---- parts as edges ------------------------------------------------------------------------------------------
    same, fwd, res, chan, clamps, leds, pcaps, caps = [], [], [], [], [], [], [], []   # same: (a, b, inductive)
    def two(r):
        ns = [pnet(r, p) for p in pins[r]] if pins[r] else [on[r].get(k) for k in sorted(on.get(r, {}))]
        return ns if len(ns) == 2 and all(ns) else None
    for r, c in comps.items():
        L, v = c["lib"], c["value"]
        if L.startswith("Device:R") or (re.match(r"R\d", r) and len(on.get(r, {})) == 2):
            ns, o = two(r), ohms(v)
            if not ns or o is None or ns[0] == ns[1]: continue
            if o <= LOW_OHM: same.append((ns[0], ns[1], False))
            res.append((ns[0], ns[1], max(o, 1e-3)))
        elif re.match(r"Device:(L|L_\w+|FerriteBead\w*|Fuse\w*|Polyfuse\w*)$", L) or (r.startswith("F") and len(on.get(r, {})) >= 2):
            ns = [on[r].get("1"), on[r].get("2")]
            if all(ns) and ns[0] != ns[1]: same.append((ns[0], ns[1], bool(re.match(r"Device:L(_|$)", L))))
        elif L.startswith("Device:C"):
            ns = two(r)
            if ns: caps.append((r, ns)); (pcaps.append((r, ns)) if "Polarized" in L or L.startswith("Device:CP") else None)
        elif r.startswith("Q"):
            cn = sorted({pnet(r, p) for p in pins[r] if re.sub(r"\d", "", pn(p)) in {"D", "S", "C", "E"} or pn(p) in CHAN} - {None})
            if len(cn) >= 2: chan.append((r, cn))
        elif L.startswith("Device:LED") or L.startswith("Device:D") or r.startswith("D"):
            by = {pn(p): pnet(r, p) for p in pins[r]}
            if len(pins[r]) != 2 or "Dual" in L: continue
            k, a = (by.get("K"), by.get("A")) if "K" in by else (pnet(r, pins[r][0]), pnet(r, pins[r][1]))
            if not (k and a) or k == a: continue
            if L.startswith("Device:LED"): leds.append((r, a, k))
            elif re.search(r"TVS|Zener|ZENER", L) or TVSV.match(v):
                clamps.append((r, a, k, bool(re.search(r"CA$", v))))
            else:
                drop = 0.4 if ("Schottky" in L or re.match(r"(SS|SK|BAT|MBR|LRB|B5|RB|PMEG)", v)) else 0.7
                fwd.append((r, a, k, drop))
    kinds = {}                                                  # net -> set of IC pin types on it
    for r in comps:
        if not is_ic(r): continue
        for p in pins[r]:
            n = pnet(r, p)
            if n: kinds.setdefault(n, set()).add(p["type"])
    sw = {n for n in nets if n not in gnd and (any(SWPIN.match(pn(p)) for r in ics for p in pins[r] if pnet(r, p) == n)
          or (kind.get(n) == "switching" and any(n in (a, b) for a, b, i in same if i) | any(n in cn for _, cn in chan)))}
    pinned = set(gnd)                                           # nets held at ground through a sense resistor
    for a, b, o in res:
        if o < 1:
            if a in gnd: pinned.add(b)
            if b in gnd: pinned.add(a)
    rnbr = {}
    for a, b, o in res:
        rnbr.setdefault(a, []).append((b, o)); rnbr.setdefault(b, []).append((a, o))
    def divider_tap(n):
        ends = [m for m, o in rnbr.get(n, []) if o > LOW_OHM]
        return any(m in gnd for m in ends) and any(m not in gnd for m in ends)

    # ---- sources ---------------------------------------------------------------------------------------------------
    src, why = {}, {}
    def add(n, v, w):
        if n and n not in gnd and v > src.get(n, -1): src[n], why[n] = v, w
    for r, c in comps.items():
        if not lib[r].startswith("Connector"): continue
        ng = sorted({n for n in on.get(r, {}).values() if n not in gnd})
        vs = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*V\b", c["value"])]
        if vs and len(ng) == 1: add(ng[0], max(vs), f"{r} ({c['value']})")
        for p in pins[r]:
            if pn(p) == "VBUS": add(pnet(r, p), 5.0, f"{r} USB VBUS")
    for n, v in decl.items():
        if re.search(r"(^|[_/])(V?BAT|CELL)", n.upper()) and v > 0: add(n, v, "cell")
    regs = []                                                   # (who, out net, volts, ic)
    for name, e in cons.get("expect", {}).items():
        b, top = e.get("bind", {}), None
        rs = {k: x for k, x in b.items() if x in comps and lib[x].startswith("Device:R")}
        for k in ("Rtop", "R1"):
            if k in rs: top = rs[k]
        if not top: continue
        others = {n for k, x in rs.items() if x != top for n in on.get(x, {}).values()}
        at = e.get("at")
        if at and e.get("unit") == "V":
            ic, pin = at.split(".", 1)
            fbn = {pnet(ic, p) for p in pins.get(ic, []) if pin in (p["name"], pn(p))}
            if not FBPIN.match(pin): continue
            far = [n for n in on.get(top, {}).values() if n not in fbn and n not in others]
            if len(far) == 1: regs.append((f"expect {name}", far[0], e["target"], ic)); add(far[0], e["target"], f"expect {name}")
        elif not at:
            m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*\*", e["expr"])
            far = [n for n in on.get(top, {}).values() if n not in others]
            if m and len(far) == 1: add(far[0], float(m.group(1)), f"expect {name}")
    for r in ics:
        fv = fixed_volts(comps[r]["value"])
        if fv is None or not re.search(r"Regulator|LDO", lib[r] + comps[r]["value"]) and not lib[r].startswith("Regulator"): continue
        o = [pnet(r, p) for p in pins[r] if p["type"] == "power_out" or pn(p) in ("VOUT", "OUT")]
        o = [x for x in o if x]
        if o: regs.append((f"{r} ({comps[r]['value']})", o[0], fv, r)); add(o[0], fv, f"{r} {comps[r]['value']}")
    for r in ics:                                               # an IC's own regulator on a net named for its voltage
        for p in pins[r]:
            n = pnet(r, p)
            if n and p["type"] == "power_out" and not SWPIN.match(pn(p)) and name_volts(n): add(n, name_volts(n), f"{r}.{p['name']}")
    boot = {}                                                   # bootstrap net -> its switch node
    for r in ics:
        for p in pins[r]:
            n = pnet(r, p)
            if n and BOOTPIN.match(pn(p)):
                for _, ns in caps:
                    if n in ns and (set(ns) - {n}) & sw: boot[n] = (set(ns) - {n}).pop()
    supply = {}                                                 # IC -> its positive supply nets
    for r in ics:
        supply[r] = {pnet(r, p) for p in pins[r] if p["type"] == "power_in" and pnet(r, p) and pnet(r, p) not in gnd}
    drivers = {}                                                # net -> logic ICs driving it
    for r in ics:
        for p in pins[r]:
            n = pnet(r, p)
            if n and n not in gnd and n not in supply[r] and (p["type"] in ("output", "bidirectional", "tri_state") or RSTPIN.match(pn(p))):
                drivers.setdefault(n, set()).add(r)                 # a reset pin: the part's own pull-up
    swin = [(pnet(r, p), r) for r in ics for p in pins[r] if SWPIN.match(pn(p)) and pnet(r, p) in sw and supply[r]
            and p["type"] in ("output", "power_out") and len({pnet(r, q) for q in pins[r] if SWPIN.match(pn(q))}) == 1]

    logic = {r for r in ics if supply[r] and max(decl.get(x, src.get(x, 99)) for x in supply[r]) <= 5.5}
    rails = {n for n in nets if n not in gnd and (n in src or "power_out" in kinds.get(n, ()))}
    driven = {n for n in nets if n not in gnd and (n in src or kinds.get(n, set()) - {"input", "power_in", "no_connect"}
                                                   or any(lib[x].startswith("Connector") for x, _ in nets[n]))}
    base_clamp = [(a, 1.8) for r, a, k in leds if k in gnd]
    for r, a, k, bi in clamps:                                  # a TVS or zener to ground holds its net at about Vbr
        cv = clamp_volts(comps[r]["value"])
        if cv and a in gnd: base_clamp.append((k, cv))
        if cv and bi and k in gnd: base_clamp.append((a, cv))
    for r, cn in chan:
        by = {pn(p): pnet(r, p) for p in pins[r]}
        if by.get("B") and by.get("E") in gnd: base_clamp.append((by["B"], 1.0))

    # ---- propagation -----------------------------------------------------------------------------------------------
    def propagate(seed, Pref=None):
        V = {n: 0.0 for n in nets}
        for n, v in seed.items(): V[n] = max(V.get(n, 0), v)
        for n in gnd: V[n] = 0.0
        D = {}
        for _ in range(40):
            D = {n: src.get(n, 0.0) for n in nets}
            def up(n, v):
                if n not in pinned and v > D.get(n, 0): D[n] = v
            for a, b, ind in same:
                if a not in sw: up(b, V[a])
                if b not in sw and not (ind and a in sw): up(a, V[b])
            for r, cn in chan:                                  # a switch node passes on what its supply really runs at
                for n in cn: up(n, max([V[m] if m not in sw else (Pref or {}).get(m, 0) for m in cn if m != n] + [0]))
            for r, a, k, drop in fwd:
                if a not in sw: up(k, V[a] - drop)
            for n, r in swin: up(n, max(V[x] for x in supply[r]))   # a switch node reaches its converter's input
            for n, s in boot.items():
                feed = max([V[a] - drop for r, a, k, drop in fwd if k == n] + [2.5])   # a gate drive needs some
                up(n, V[s] + feed)
            for n, rs in rnbr.items():
                if n in gnd or kinds.get(n, set()) & {"power_in", "power_out", "output", "tri_state", "passive"} or n in sw: continue
                fed = {m for m, o in rs if m in driven}
                if len(fed) < 2 or Pref is None:
                    g = sum(1 / o for m, o in rs); up(n, sum((0 if m in gnd else V[m]) / o for m, o in rs) / g)
                else:                                           # independent drivers: their maxima need not coincide,
                    g = sum(1 / o for m, o in rs)               # so one at a time from its real source, the rest at 0 V
                    for f in fed: up(n, Pref.get(f, 0) * sum(1 / o for m, o in rs if m == f) / g)
            for n, rr in drivers.items():
                if divider_tap(n): continue
                for r in rr:
                    if r in logic: up(n, max(V[x] for x in supply[r]))
            for r, a, k, drop in fwd:                           # clamp: a node can't rise past a diode into a rail
                if k in rails: D[a] = min(D[a], V[k] + 0.7)
            for a, lim in base_clamp: D[a] = min(D[a], lim)    # an LED or a base-emitter junction to ground
            new = {n: max(seed.get(n, 0), D.get(n, 0)) if n not in gnd else 0.0 for n in nets}
            if all(abs(new[n] - V[n]) < 1e-6 for n in nets): break
            V = new
        return V, D
    P, _ = propagate({n: v for n, v in decl.items() if n in src and why[n] == "cell"})
    V, D = propagate(decl, P)

    # ---- declared max_v against propagation ------------------------------------------------------------------------
    hot = {n for n in nets if n in decl and n not in gnd and D.get(n, 0) * MARGIN - 0.05 > decl[n]}
    for n in sorted(hot):
        out.add(f"vprop: {n} is declared {decl[n]:g} V, the circuit takes it to {D[n]:.3g} V")
    for r, ns in caps:
        m = re.search(r"(\d+(?:\.\d+)?)\s*V\b", comps[r]["value"])
        for n in ns:
            if m and n in hot and r not in cons.get("across", {}) and float(m.group(1)) < D[n]:
                out.add(f"vcap: {r} is rated {m.group(1)} V, {n} is taken to {D[n]:.3g} V")
    def rows(r, key):
        L = limits.get(kbmap.get(lib[r]), {})
        return {p: a for a in L.get(key, []) for p in a["pins"]}
    for r in comps:
        am = rows(r, "abs_max")
        for p in pins[r]:
            n, a = pnet(r, p), am.get(pn(p))
            if not (n and a and n in hot) or a.get("ref"): continue
            lim = a["max_v"]
            if a.get("follows"):
                fn = [pnet(r, q) for q in pins[r] if pn(q) == a["follows"]]
                if not (fn and fn[0]): continue
                lim += V[fn[0]]
            if D[n] > lim: out.add(f"vabs: {r}.{p['name']} is limited to {lim:g} V, {n} is taken to {D[n]:.3g} V")

    # ---- regulators ----------------------------------------------------------------------------------------------
    for who, o, t, ic in regs:
        nv = name_volts(o)
        if nv and abs(t - nv) > 0.12 * nv: out.add(f"vreg: {who} sets {o} to {t:g} V, the net is named for {nv:g} V")
        if o in decl and decl[o] > 0 and (t > decl[o] * 1.02 or t < 0.5 * decl[o]):
            out.add(f"vreg: {who} sets {o} to {t:g} V, the net is declared {decl[o]:g} V")
        for r in comps:
            if r == ic: continue
            lim = {**rows(r, "rec_max"), **{k: a for k, a in rows(r, "abs_max").items() if not a.get("ref") and not a.get("follows")}}
            for p in pins[r]:
                a = lim.get(pn(p))
                if a and pnet(r, p) == o and t > a["max_v"]:
                    out.add(f"vreg: {who} sets {o} to {t:g} V, {r}.{p['name']} on it is limited to {a['max_v']:g} V")
        other = 0.0                                             # another source holding the output higher
        for a, b, ind in same:
            for x, y in ((a, b), (b, a)):
                if x == o and y not in sw and not ind and y not in pinned: other = max(other, P[y])
        for r, cn in chan:
            if o in cn: other = max([other] + [P[m] for m in cn if m != o and m not in sw])
        if other > t * 1.15 + 0.2: out.add(f"vreg: {who} sets {o} to {t:g} V, a source joined to it reaches {other:.3g} V")

    # ---- clamps --------------------------------------------------------------------------------------------------
    for r, a, k, bi in clamps:
        m = TVSV.match(comps[r]["value"])
        for n in ([k] if a in gnd or not bi else [k, a]):
            run = min(P.get(n, 0), normal.get(n, 1e9))       # what the rail runs at: sources, capped by normal_v
            if not bi and a not in gnd: run -= P.get(a, 0)   # a clamp between two nets sees their difference
            if m and n not in gnd and run > 1:
                s = float(m.group(2))
                if s < MARGIN * run: out.add(f"vclamp: {r} ({comps[r]['value']}) stands off {s:g} V, {n} runs at {run:.3g} V")
                if s > 1.6 * max(run, decl.get(n, 0)) + 1: out.add(f"vclamp: {r} ({comps[r]['value']}) stands off {s:g} V, far above {n} at {run:.3g} V")

    # ---- polarity ------------------------------------------------------------------------------------------------
    reach, todo = set(), [n for n in nets if n not in gnd and (n in src or kinds.get(n, set()) - {"input", "power_in", "no_connect"}
                          or any(lib[x].startswith("Connector") or "Battery" in lib[x] or x.startswith("BT") for x, _ in nets[n]))]
    adj = {}
    for a, b, _ in same: adj.setdefault(a, set()).add(b); adj.setdefault(b, set()).add(a)
    for a, b, _ in res: adj.setdefault(a, set()).add(b); adj.setdefault(b, set()).add(a)
    for _, cn in chan:
        for x in cn: adj.setdefault(x, set()).update(cn)
    for _, a, k, _ in fwd: adj.setdefault(a, set()).add(k)
    while todo:
        n = todo.pop()
        if n in reach or n in gnd: continue
        reach.add(n); todo.extend(adj.get(n, ()))
    for r in ics:
        for p in pins[r]:
            n = pnet(r, p)
            if p["type"] == "power_in" and n and n not in gnd and decl.get(n, 1) > 0 and n not in reach and \
                    not GNDN.search(pn(p).upper()) and pn(p).upper() not in ("EP", "PAD", "TAB"):
                out.add(f"vsupply: {r}.{p['name']} on {n}: no source reaches this supply")
    for r, a, k, bi in clamps:
        if bi: continue
        if k in gnd and V[a] > 0.8: out.add(f"polarity: {r} conducts from {a} to ground (anode on the rail)")
        elif k not in gnd and a not in gnd:
            if V[a] > V[k] + 1 or (abs(V[a] - V[k]) <= 1 and P[a] > P[k] + 1):
                out.add(f"polarity: {r} is forward-biased from {a} into {k}")
    for r, a, k, _ in fwd:
        if k in gnd and a not in sw and V[a] > 0.8 and a not in pinned: out.add(f"polarity: {r} conducts from {a} to ground")
        if a in sw and k in gnd: out.add(f"polarity: {r} conducts from switch node {a} to ground")
        if a in boot and k not in sw: out.add(f"polarity: bootstrap diode {r} points out of {a}")
        if k in {o for _, o, _, _ in regs} and a not in src and "power_in" in kinds.get(a, ()) and "power_out" not in kinds.get(a, ()):
            out.add(f"polarity: {r} points from the loads on {a} into regulator output {k}")
    for r, a, k in leds:
        if a in gnd and V[k] > 0.8: out.add(f"polarity: LED {r} has its anode on ground")
    for r, ns in pcaps:
        hi, lo = ns[0], ns[1]
        if (hi in gnd and lo not in gnd and V[lo] > 0.5) or (hi not in gnd and lo not in gnd and V[lo] > V[hi] + 0.5):
            out.add(f"polarity: {r} has its + pin on {hi}, below {lo}")

    # ---- domains and straps ----------------------------------------------------------------------------------------
    for r in ics:
        dom = max([V[x] for x in supply[r]] or [0])
        if dom <= 0: continue
        lim = {k for key in ("abs_max", "rec_max", "no_limit", "tested_max") for k in rows(r, key)}
        for p in pins[r]:
            n = pnet(r, p)
            if not n or n in gnd or p["type"] not in ("input", "bidirectional", "tri_state") or pn(p) in lim: continue
            if V[n] > dom * 1.1 + 0.5 and not BOOTPIN.match(pn(p)):
                out.add(f"domain: {r}.{p['name']} sits on {n} at {V[n]:.3g} V, above its supply ({dom:.3g} V)")
        reg = any(ic == r for _, _, _, ic in regs) or lib[r].startswith("Regulator") or any(p["type"] == "power_out" for p in pins[r])
        for p in pins[r]:
            nm, low = pn(p).upper(), p["name"].startswith("~") or pn(p).upper()[:1] == "N"
            base = nm[1:] if nm[:1] == "N" and nm[1:] in ("SLEEP", "SHDN", "PD", "EN") else nm
            off = (base in ("EN", "EN/UVLO", "ON", "RUN") and not low and reg) or base in ("SHDN", "SHDN/UVLO") or \
                  (base in ("SLEEP", "PD") and low)
            if pnet(r, p) in gnd and off and p["type"] == "input":
                out.add(f"strap: {r}.{p['name']} is tied to ground, which holds the part off")
    return out

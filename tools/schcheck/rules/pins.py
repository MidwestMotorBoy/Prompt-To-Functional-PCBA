"""Typed pin-function rules (R3) and passive-role behaviour checks (R4) for the seeded-fault bench.

check(d, cons, ctx) -> set of finding strings. Every IC pin gets a function class from its KiCad pin type and
name (and, for MCU pins, the alternate functions the KiCad symbol lists); pins that fit no pattern are "unknown"
and no rule looks at them. Optional per-part overrides live in tools/schcheck/pinfunc/<limits name>.json
({"pins": {"<pin name>": {"class": ..., "source": "...", "page": n, "quote": "..."}}}).
Prefixes (waivable): decouple: supply pins and their capacitors; strap: enable/reset/strap/feedback/timing
levels; pinfn: a pin's function against its net; bus: I2C/UART/CC/USB lines; behav: passive values by role;
derate: ceramic voltage derating. Rules are generic: by pin class, part class and topology, never by ref or net.
See pins_notes.md for what each rule catches on the bench and its limits.
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
PINFUNC = os.path.join(HERE, "..", "pinfunc")
DERATE = 1.25          # ceramic rated voltage >= DERATE x the net's working voltage (normal_v, else max_v)


def ohms(v):
    m = re.match(r"^(\d+(?:\.\d+)?)\s*([mRkM]?)", v or "")
    return float(m.group(1)) * {"": 1, "R": 1, "m": 1e-3, "k": 1e3, "M": 1e6}[m.group(2)] if m else None


def rating(v):
    m = re.search(r"(\d+(?:\.\d+)?)\s*V\b", v or "")
    return float(m.group(1)) if m else None


def clean(n): return re.sub(r"[{}]", "", n)          # "~{SHDN}" -> "~SHDN"


# ---- pin function classes -------------------------------------------------------------------------------
GROUND = r"(GND|PGND|AGND|DGND|SGND|VSS|AVSS|DVSS|VEE)\d*"
GPIO = r"(P[A-Z]\d+|GPIO\d+|DIO\d+|IO\d+|P\d+\.\d+|P\d_\d+)(_\w+)?"
CLASSES = [   # (class, regex on the cleaned name, or on one "/"-token of it)
    ("ground", GROUND), ("fbg", r"FBG|AGND_FB"), ("pad", r"EP|PAD|EPAD|TAB"),
    ("switch", r"SW\d*|LX\d*|PHASE\d*"), ("bootstrap", r"BST\d*|BOOT\d*|BTST\d*|CB|BS|HB|VB"),
    ("gatedrv", r"GH\d*|GL\d*|HIDRV\d*|LODRV\d*|GATE|HO|LO|DRVH|DRVL|HG\d*|LG\d*"),
    ("en_hi", r"EN|ON|RUN|DE|UVLO|~SHDN|~SLEEP|~SHUTDOWN|~SD|CE"), ("en_lo", r"~EN|~CE|~OE|~RE|SHDN|SHUTDN|SLEEP|SHUTDOWN"),
    ("reset", r"~?N?RST|~RESET|RSTN|NRESET|~MR"),
    ("feedback", r"FB\d*|FBX|VFB|ADJ"),
    ("sense", r"SENSE|ISENSE|ISEN\w*|SRP|SRN|SP|SN|ACP|ACN|CSP|CSN|\+|-|IN\+|IN-|SNS\w*"),
    ("timing", r"RT|FSW\w*|ICHG|ILIM\w*|ISET|RSET|IREF|PROG|IPRG|RILIM"),
    ("clock", r"CLK|CLKIN|EXTCLK|XIN|SYNC|FSYNC"), ("softstart", r"SS|SS/TR|TR"),
    ("strap", r"CFG\d*|MODE\d*|SEL\d*|ADDR\d*|ADR\d*|A[0-2]|WP|IDRIVE|VDS|Rs|RS"),
    ("i2c_sda", r"(\w+_)?SDA|SMBD"), ("i2c_scl", r"(\w+_)?SCL|SMBC"),
    ("cc", r"C?_?CC\d"), ("usb", r"D\+|D-|DP|DM|USB_D[PM]|USBDP|USBDM"), ("can", r"CANH|CANL"),
    ("spi", r"SCLK|SCK|MOSI|MISO|DIN|DOUT|SDI|SDO|~CS|DOUT/~DRDY"), ("uart", r"TXD?|RXD?|RO|DI"),
    ("cpump", r"VCP|CPH|CPL"), ("analog", r"AIN\d+(/\w+)?|ADCIN\d+|REF[PN]\d*|VREF"),
    ("gpio", GPIO), ("gate", r"G\d?"),
]
ENABLE = ("en_hi", "en_lo")
QUIET = ("sense", "analog", "bootstrap", "softstart", "cpump")     # inputs that may legitimately see only a capacitor
_ALT = {}


def pin_class(pin, part, over):
    n = clean(pin["name"]); t = pin["type"]
    if n in over: return over[n]["class"]
    if t == "no_connect" or n in ("NC", "N.C.", "DNC"): return "nc"
    for cls, rx in CLASSES:
        if re.fullmatch(rx, n): break
    else:
        cls = None
        for tok in n.split("/"):                       # "~SHDN/UVLO", "PA9/UCPD1_DBCC1"
            for c2, rx in CLASSES:
                if re.fullmatch(rx, tok): cls = cls or c2
    if cls == "gate" and not part["fet"]: cls = None
    if cls is None and part["fet"] and re.fullmatch(r"[SD]\d?", n): cls = "sd"
    if t == "open_collector" and cls in (None, "sense"): return "od"
    if t == "power_in" and cls not in ("ground", "fbg", "pad"): return "supply_in" if cls in (None, "supply_in") else cls
    if t == "power_out" and cls != "switch": return "supply_out"
    if n in ("INTVCC", "REGN", "VREG", "DRVCC") or re.fullmatch(r"LDO_?\w*", n): return "supply_out"
    return cls or "unknown"


def alternates(symlib, lib):
    """{pin number: [alternate function names]} from the KiCad symbol (MCU pin multiplexing)."""
    if lib in _ALT: return _ALT[lib]
    try:
        from sx import find, val
        s = symlib.flat(*lib.split(":"))
    except Exception:
        return {}
    out = _ALT[lib] = {}
    for u in find(s, "symbol"):
        for p in find(u, "pin"):
            num = next((val(x[1]) for x in find(p, "number")), None)
            out.setdefault(num, []).extend(val(a[1]) for a in find(p, "alternate"))
    return out


def check(d, cons, ctx):
    symlib, limits, kbmap = ctx["symlib"], ctx.get("limits", {}), ctx.get("kbmap", {})
    comps, out = d["comps"], set()
    vmax = {n: v.get("max_v") for n, v in cons.get("nets", {}).items()}
    vwork = {n: v.get("normal_v", v.get("max_v")) for n, v in cons.get("nets", {}).items()}
    nets_of = {}
    for n, nodes in d["nets"].items():
        for r, p in nodes: nets_of.setdefault(r, {})[p] = n
    kind = {}
    for r, c in comps.items():
        lib = c["lib"]
        two = len(nets_of.get(r, {})) == 2
        kind[r] = ("R" if re.match(r"Device:R($|_)", lib) or (two and re.match(r"R\d", r)) else
                   "C" if re.match(r"Device:C($|_)", lib) or (two and re.match(r"C\d", r)) else
                   "FB" if "Ferrite" in lib else "L" if re.match(r"Device:L($|_)", lib) else
                   "TH" if "Thermistor" in lib else "J" if re.match(r"(J|TP|P)\d", r) or lib.startswith("Connector") else
                   "Q" if r.startswith("Q") or lib.startswith("Transistor") else
                   "D" if r.startswith("D") or "Diode" in lib or lib.startswith("Power_Protection")
                   else "X" if lib.startswith("Device:") or lib.startswith("Jumper") or lib.startswith("Switch") else "U")
    gnd = lambda n: n is not None and vmax.get(n) == 0
    pins_cache, P = {}, {}               # P[(ref, num)] = (pin dict, class)
    for r, c in comps.items():
        if kind[r] not in ("U", "Q", "J"): continue
        try: sp = symlib.pins(*c["lib"].split(":"))
        except Exception: continue
        lname = kbmap.get(c["lib"]); over = {}
        f = os.path.join(PINFUNC, f"{lname}.json") if lname else None
        if f and os.path.exists(f): over = json.load(open(f)).get("pins", {})
        part = {"fet": kind[r] == "Q"}
        pins_cache[r] = sp
        for p in sp: P[(r, p["num"])] = (p, pin_class(p, part, over) if kind[r] != "J" else "conn")
    cls_of = lambda r, num: P.get((r, num), (None, None))[1]
    def members(n): return d["nets"].get(n, [])
    def other_end(r, n):
        ns = list(nets_of.get(r, {}).values())
        return ns[1 - ns.index(n)] if len(ns) == 2 and n in ns else None
    def ic_pins(n, excl=None):
        return [(r, p) for r, p in members(n) if (r, p) in P and kind[r] == "U" and (r, p) != excl]
    supply_on = {}                        # net -> refs with a supply pin on it
    for (r, num), (p, cl) in P.items():
        n = nets_of.get(r, {}).get(num)
        if n and cl in ("supply_in", "supply_out") and kind[r] == "U": supply_on.setdefault(n, set()).add(r)
    rail = lambda n: n is not None and bool(supply_on.get(n)) and not gnd(n)
    low = lambda n: gnd(n) or any(cls_of(r, p) in ("ground", "fbg") for r, p in members(n))
    join = {}                             # node = nets joined by resistors under 1 ohm or ferrite beads
    for r in comps:
        ns = sorted(set(nets_of.get(r, {}).values()))
        if len(ns) == 2 and (kind[r] == "FB" or (kind[r] == "R" and (ohms(comps[r]["value"]) or 9) < 1)):
            for a, b in (ns, ns[::-1]): join.setdefault(a, set()).add(b)
    def node(n):
        seen, todo = {n}, [n]
        while todo:
            for m in join.get(todo.pop(), ()):
                if m not in seen and not gnd(m): seen.add(m); todo.append(m)
        return seen
    def caps_to_gnd(nodeset):
        return [x for n in nodeset for x, _ in members(n) if kind[x] == "C" and gnd(other_end(x, n))]
    serves = cons.get("serves", {})
    hot = {}
    for h in cons.get("hot_loops", {}).values():
        for t in h.get("switch_pins", []):
            for cap in h.get("caps", []): hot.setdefault(t.split(".")[0], set()).add(cap)
    def serves_ref(cap, ref): return serves.get(cap, "").split(".")[0] == ref or cap in hot.get(ref, ())
    def private_cap_pin(r):              # a pin of r whose net holds only that pin and capacitors to ground
        for num, n in nets_of.get(r, {}).items():
            ms = [m for m in members(n) if m != [r, num] and tuple(m) != (r, num)]
            if ms and all(kind[x] == "C" and gnd(other_end(x, n)) for x, _ in ms): return True
        return False

    # ---- decouple: every supply pin of an IC has its own capacitor -----------------------------------------
    done = set()
    for (r, num), (p, cl) in sorted(P.items()):
        n = nets_of.get(r, {}).get(num)
        if kind[r] != "U" or cl not in ("supply_in", "supply_out") or not n or not (vmax.get(n) or 0) > 0: continue
        if (r, n) in done: continue
        done.add((r, n)); nd = node(n); caps = caps_to_gnd(nd)
        if any(serves_ref(x, r) for x in caps): continue
        others = sorted({x for m in nd for x in supply_on.get(m, ())} - {r})
        if caps and not others: continue                       # private node: its capacitor can only be local
        if not caps and all(kind[x] == "R" or (x, q) == (r, num) or x == r for m in nd for x, q in members(m)) \
                and private_cap_pin(r):
            continue                     # resistor-fed sense/supply input; the IC's reservoir cap sits on another pin
        what = "supply" if cl == "supply_in" else "output"
        out.add(f"decouple: {r}.{p['name']} ({what} on {n}) has no capacitor of its own"
                + (f": the node is shared with {', '.join(others[:4])} and no capacitor there serves {r}" if others else ""))

    i2c_net = lambda n: re.search(r"(^|[/_])(SDA|SCL)$", n) or any(cls_of(x, q) in ("i2c_sda", "i2c_scl") for x, q in members(n))
    # ---- per pin: function against net -----------------------------------------------------------------------
    def level(r, num, n):
        """'low', 'high', 'driven', 'divider' or 'float': the static level of an input with nothing else driving it."""
        if gnd(n): return "low"
        if rail(n): return "high"
        far = []
        for x, q in members(n):
            if (x, q) == (r, num): continue
            k = kind[x]
            if k in ("J", "Q", "D", "X", "L", "FB"): return "driven"
            if k == "U" and (x, q) in P and P[(x, q)][0]["type"] in ("output", "bidirectional", "open_collector",
                                                                     "tri_state", "power_out", "passive", "unspecified"):
                return "driven"
            if k in ("R", "TH"): far.append(other_end(x, n))
        if not far: return "float"
        if any(not low(f) and not rail(f) for f in far): return "driven"       # a series resistor from a signal
        lo = [f for f in far if low(f)]
        return "low" if len(lo) == len(far) else "high" if not lo else "divider"
    mcu = {r for r in pins_cache if kind[r] == "U" and sum(cls_of(r, p["num"]) == "gpio" for p in pins_cache[r]) >= 6
           and (comps[r]["lib"].startswith(("MCU", "RF_Module")) or not any(p["type"] == "power_out" for p in pins_cache[r]))}
    def mcu_only(n, excl):              # every other active member is an MCU GPIO (tri-state while the MCU is in reset)
        ms = [(x, q) for x, q in members(n) if (x, q) != excl and kind[x] not in ("C",)]
        return ms and all(x in mcu and cls_of(x, q) == "gpio" for x, q in ms)
    def outputs_of(r):                  # nets r supplies: its supply-out pins, and the far side of its switch-node inductor
        outs = {nets_of[r].get(q["num"]) for q in pins_cache[r] if cls_of(r, q["num"]) == "supply_out"}
        for q in pins_cache[r]:
            sw = nets_of[r].get(q["num"]) if cls_of(r, q["num"]) == "switch" else None
            outs |= {other_end(x, sw) for x, _ in members(sw) if kind[x] == "L"} if sw else set()
        return outs - {None}
    def powers_mcu(r, n):
        outs = outputs_of(r)
        return any(nets_of[x].get(q) in outs for x, _ in members(n) if x in mcu for q in nets_of[x]
                   if cls_of(x, q) == "supply_in")
    regulator = {r for r in pins_cache if kind[r] == "U" and any(cls_of(r, p["num"]) in ("feedback", "switch") or
                 (p["type"] == "power_out" and re.fullmatch(r"V?OUT\d*", clean(p["name"]))) for p in pins_cache[r])}
    for (r, num), (p, cl) in sorted(P.items()):
        n = nets_of.get(r, {}).get(num)
        if not n or kind[r] == "J": continue
        who = f"{r}.{p['name']}"
        if kind[r] == "U" and p["type"] == "input" and cl not in QUIET and level(r, num, n) == "float":
            out.add(f"strap: {who} on {n} has no defined level: nothing but capacitors or other inputs on its node")
        if cl == "sense" and level(r, num, n) == "float":
            out.add(f"strap: sense input {who} on {n} reaches only capacitors and other inputs")
        if cl in ENABLE + ("reset",) and kind[r] == "U":
            lv = level(r, num, n)
            off = (cl == "en_hi" and lv == "low") or (cl == "en_lo" and lv == "high") or (cl == "reset" and lv == "low")
            if off: out.add(f"strap: {who} is held {'low' if lv == 'low' else 'high'} on {n} with nothing to drive it: "
                            f"the part {'stays in reset' if cl == 'reset' else 'can never be enabled'}")
            if cl == "en_hi" and r in regulator and n in outputs_of(r):
                out.add(f"strap: {who} is tied to {n}, the part's own output: it can never start")
            if cl in ENABLE and r in regulator and mcu_only(n, (r, num)):
                out.add(f"strap: regulator enable {who} on {n} is driven only by MCU pins and floats while the MCU is in reset")
            if cl in ENABLE and kind[r] == "U" and lv == "driven" and any(x in mcu for x, _ in members(n)) \
                    and clean(p["name"]) not in ("~RE", "RE"):          # a receiver left on is harmless; outputs and rails are not
                rs = [other_end(x, n) for x, _ in members(n) if kind[x] == "R"]
                pull = "high" if rs and all(rail(f) for f in rs) else "low" if rs and all(low(f) for f in rs) else None
                if pull and (pull == "high") == (cl == "en_hi") and not powers_mcu(r, n):
                    out.add(f"strap: {who} on {n} is pulled {pull}, so the part is on while the MCU driving it is in reset")
        if cl == "spi" and clean(p["name"]) == "~CS" and mcu_only(n, (r, num)):
            out.add(f"strap: chip select {who} on {n} has no pull-up and floats while the MCU is in reset")
        if cl == "od" and not gnd(n):
            ups = [x for x, _ in members(n) if kind[x] == "R" and not low(other_end(x, n))]
            if not ups: out.add(f"pinfn: open-drain output {who} on {n} has no pull-up resistor")
        if cl == "feedback" and kind[r] == "U":
            rs = [x for x, _ in members(n) if kind[x] == "R"]
            if rs and not any(low(other_end(x, n)) for x in rs):
                out.add(f"strap: feedback node {n} at {who} has no resistor to ground")
            if rs and all(low(other_end(x, n)) for x in rs) and not rail(n):
                out.add(f"strap: feedback node {n} at {who} has no resistor from the output")
            extra = sorted({x for x, q in ic_pins(n, (r, num)) if x != r})
            if extra and not rail(n) and not gnd(n): out.add(f"pinfn: feedback node {n} at {who} also carries {', '.join(extra)}")
        if cl == "timing" and kind[r] == "U":
            rs = [x for x, _ in members(n) if kind[x] == "R"]
            if rs and not any(low(other_end(x, n)) for x in rs):
                out.add(f"strap: programming pin {who} on {n} has resistors but none to ground")
        if cl == "clock" and p["type"] == "input" and rail(n):
            out.add(f"strap: clock input {who} is tied to the rail {n}")
        if cl == "bootstrap":
            sw = {nets_of[r].get(q["num"]) for q in pins_cache[r] if cls_of(r, q["num"]) == "switch"} - {None}
            cs = [x for x, _ in members(n) if kind[x] == "C" and (other_end(x, n) in sw if sw else not gnd(other_end(x, n)))]
            if not cs: out.add(f"decouple: bootstrap pin {who} on {n} has no capacitor to its switch node")
        if cl == "switch" and kind[r] == "U":
            if gnd(n) or rail(n): out.add(f"pinfn: switch pin {who} sits on {'ground' if gnd(n) else 'the rail'} {n}")
            elif not any(kind[x] in ("L", "Q") for x, _ in members(n)): out.add(f"pinfn: switch pin {who} on {n} reaches no inductor or FET")
        if cl in ("i2c_sda", "i2c_scl", "cc", "usb", "can", "switch", "bootstrap", "gatedrv") and kind[r] == "U" and (gnd(n) or rail(n)):
            out.add(f"pinfn: {cl} pin {who} sits on {'ground' if gnd(n) else 'the supply'} {n}")
        if cl == "gate" and not any(kind[x] == "R" or (kind[x] in ("U", "Q") and (x, q) != (r, num) and (x, q) in P and
                                    P[(x, q)][0]["type"] != "input") or kind[x] == "J" for x, q in members(n)):
            out.add(f"pinfn: gate {who} on {n} has no resistor or driver: nothing sets its voltage")
        if kind[r] == "U" and p["type"] in ("input", "passive") and cl not in ("ground", "fbg", "pad", "nc") and not gnd(n):
            rs = [x for x, _ in members(n) if kind[x] == "R"]
            if len(rs) >= 2 and all(low(other_end(x, n)) for x in rs) and level(r, num, n) == "low":
                out.add(f"strap: {who} on {n} has {len(rs)} resistors and all of them go to ground: a divider with no top")
        if cl == "gate":
            mine = {nets_of[r].get(q["num"]) for q in pins_cache[r] if cls_of(r, q["num"]) == "sd"}
            if n in mine: out.add(f"pinfn: gate {who} is on {n} with its own source or drain")
            src = {nets_of[r].get(q["num"]) for q in pins_cache[r] if re.fullmatch(r"S\d?", q["name"])} - {None}
            fr = [other_end(x, n) for x, _ in members(n) if kind[x] == "R"]
            if src and fr and any(x in mcu for x, _ in members(n)) and not (set(fr) & src) and (
                    (all(low(s_) for s_ in src) and all(rail(f) for f in fr)) or (all(rail(s_) for s_ in src) and all(low(f) for f in fr))):
                out.add(f"strap: gate {who} on {n} is pulled on, so the switch conducts while the MCU driving it is in reset")
            bad = sorted({f"{x}.{P[(x, q)][0]['name']}" for x, q in ic_pins(n) if cls_of(x, q) in ("switch", "supply_in", "supply_out")})
            if bad: out.add(f"pinfn: gate {who} on {n} sits on a supply or switch pin ({', '.join(bad)})")
        if p["type"] == "input" and kind[r] == "U" and cl not in ("switch", "bootstrap", "sense", "gate"):
            if any(cls_of(x, q) == "switch" for x, q in ic_pins(n)):
                out.add(f"pinfn: input {who} sits on the switch node {n}")
        if cl == "sense" and kind[r] == "U" and gnd(n):
            pair = [q for q in pins_cache[r] if cls_of(r, q["num"]) == "sense" and q["num"] != num]
            if not pair: out.add(f"pinfn: single-ended current-sense pin {who} sits directly on ground {n}")
        if cl in ("i2c_sda", "i2c_scl", "cc", "usb", "can") and kind[r] == "U" and not gnd(n) and not rail(n):
            kinds = {cls_of(x, q) for x, q in members(n) if (x, q) != (r, num) and (x, q) in P}
            vias = [x for x, _ in members(n) if kind[x] == "R" and (ohms(comps[x]["value"]) or 1e9) <= 100]
            if not (kinds & {cl, "conn", "gpio", "unknown"}) and not vias:
                out.add(f"bus: {cl} pin {who} on {n} meets no other {cl} pin, connector or MCU pin")
    for (r, num), (p, cl) in P.items():                  # foreign function pins on an I2C line; a shield on a rail
        n = nets_of.get(r, {}).get(num)
        if n and kind[r] == "U" and i2c_net(n) and cl not in ("i2c_sda", "i2c_scl", "gpio", "unknown"):
            out.add(f"bus: {r}.{p['name']} ({cl}) sits on I2C line {n}")
        if n and kind[r] == "J" and re.fullmatch(r"SH|SHIELD|S\d?", p["name"]) and not low(n) \
                and (rail(n) or any(kind[x] == "U" for x, _ in members(n))):
            out.add(f"pinfn: connector shield {r}.{p['name']} sits on {n}, which is neither ground nor a shield net")
        if n and kind[r] == "U" and cl == "gatedrv":
            fp = sorted(f"{x}.{P[(x, q)][0]['name']}" for x, q in members(n) if cls_of(x, q) == "sd")
            if fp: out.add(f"pinfn: gate-driver output {r}.{p['name']} on {n} meets FET power pins {', '.join(fp)}")
    # same-named pins of one part on different nets (FET S/D, connector GND/VBUS, IC GND, VIN pairs)
    for r, sp in pins_cache.items():
        by = {}
        for p in sp:
            n = nets_of.get(r, {}).get(p["num"])
            if n and P[(r, p["num"])][1] not in ("nc",) and not re.fullmatch(r"Pin_\d+|\d+|NC|N\.C\.", p["name"]):
                by.setdefault(p["name"], set()).add(n)
        for name, ns in sorted(by.items()):
            if len(ns) > 1: out.add(f"pinfn: {r} pins named {name} sit on different nets: {', '.join(sorted(ns))}")
    # output against output
    for n in d["nets"]:
        drv = sorted({f"{r}.{P[(r, q)][0]['name']}" for r, q in ic_pins(n) if P[(r, q)][0]["type"] in ("output", "power_out")
                      and cls_of(r, q) != "switch"})
        if len(drv) > 1 and len({x.split(".")[0] for x in drv}) > 1: out.add(f"pinfn: {n} joins outputs {', '.join(drv)}")
        if gnd(n):
            po = sorted(f"{r}.{P[(r, q)][0]['name']}" for r, q in ic_pins(n) if P[(r, q)][0]["type"] == "power_out")
            if po: out.add(f"pinfn: power output {', '.join(po)} sits on ground {n}")

    # differential sense pairs must straddle one shunt (directly or through filter resistors)
    PAIRS = [("+", "-"), ("IN+", "IN-"), ("SP", "SN"), ("SRP", "SRN"), ("ACP", "ACN"), ("CSP", "CSN"), ("ISNSP", "ISNSN")]
    def reach(n): return {n} | {other_end(x, n) for x, _ in members(n) if kind[x] == "R" and (ohms(comps[x]["value"]) or 0) >= 1}
    shunts = [r for r in comps if kind[r] == "R" and (ohms(comps[r]["value"]) is not None) and ohms(comps[r]["value"]) < 1
              and len(set(nets_of.get(r, {}).values())) == 2]
    for r, sp in pins_cache.items():
        nm = {clean(p["name"]): nets_of.get(r, {}).get(p["num"]) for p in sp}
        for a, b in PAIRS:
            pa, pb = nm.get(a), nm.get(b)
            if not (pa and pb) or not shunts: continue
            ra, rb = reach(pa), reach(pb)
            if not any((x in ra and y in rb) or (y in ra and x in rb) for s_ in shunts for x, y in [sorted(set(nets_of[s_].values()))]):
                out.add(f"pinfn: sense pair {r}.{a}/{b} ({pa}, {pb}) does not straddle a shunt resistor")
    # ---- MCU pins: a function named by the net must be one the pin can do (KiCad symbol alternates) --------------
    FUN = [(r"SWDIO", r"SWDIO"), (r"SWCLK|SWDCLK", r"SWCLK|SWDCK"), (r"(^|[/_])SDA$", r"I2C\d*_SDA"),
           (r"(^|[/_])SCL$", r"I2C\d*_SCL"), (r"SPI\w*_?(SCLK|SCK)$", r"SPI\d*_SCK"), (r"MOSI$", r"SPI\d*_MOSI"),
           (r"MISO$", r"SPI\d*_MISO"), (r"(UART|USART|RS485)\w*_?TX$", r"US?ART\d*_TX"), (r"(UART|USART|RS485)\w*_?RX$", r"US?ART\d*_RX"),
           (r"CAN\w*_TX$", r"CAN\d*_TX"), (r"CAN\w*_RX$", r"CAN\d*_RX")]
    for r in sorted(mcu):
        alt = alternates(symlib, comps[r]["lib"])
        if not any(alt.values()): continue
        for p in pins_cache[r]:
            n = nets_of.get(r, {}).get(p["num"])
            if not n or cls_of(r, p["num"]) != "gpio": continue
            can = " ".join(alt.get(p["num"], []) + [p["name"]])
            for net_rx, alt_rx in FUN:
                if re.search(net_rx, n.split("/")[-1]) and not re.search(alt_rx, can):
                    out.add(f"pinfn: {r}.{p['name']} on {n} cannot do that function (the symbol lists no {alt_rx} for it)")
            ms = [(x, q) for x, q in members(n) if x != r]
            rs = [x for x, _ in ms if kind[x] == "R"]
            if len(rs) >= 2 and all(kind[x] in ("R", "C", "TH") for x, _ in ms) and any(low(other_end(x, n)) for x in rs) \
                    and any(not low(other_end(x, n)) for x in rs):
                if not re.search(r"ADC", can): out.add(f"pinfn: divider tap {n} reaches {r}.{p['name']}, which has no ADC input")
                if not any(kind[x] == "C" for x, _ in ms): out.add(f"behav: divider tap {n} into {r}.{p['name']} has no filter capacitor")

    # ---- behaviour of passives by role -----------------------------------------------------------------------
    uart_net = lambda n: re.search(r"(^|[/_])(UART\w*_|RS485_|USART\w*_)?(TXD?|RXD?)$", n.split("/")[-1])
    for r, c in sorted(comps.items()):
        if kind[r] != "R" or len(set(nets_of.get(r, {}).values())) != 2: continue
        a, b = sorted(set(nets_of[r].values())); v = ohms(c["value"])
        for n, far in ((a, b), (b, a)):
            if i2c_net(n) and not i2c_net(far):
                if low(far): out.add(f"behav: {r} pulls I2C line {n} to ground; I2C needs pull-ups")
                elif v and (v < 1e3 or v > 10e3): out.add(f"behav: I2C pull-up {r} on {n} is {c['value']}, outside 1k to 10k")
            if uart_net(n) and low(far) and not any(kind[x] == "R" and not low(other_end(x, n)) for x, _ in members(n)):
                out.add(f"behav: {r} pulls UART line {n} to ground; a UART line idles high")
            if v and any(cls_of(x, q) == "cc" or (kind[x] == "J" and re.fullmatch(r"CC\d", P.get((x, q), ({"name": ""},))[0]["name"]))
                         for x, q in members(n)):
                if low(far) and not 4.59e3 <= v <= 5.61e3: out.add(f"behav: CC pull-down {r} on {n} is {c['value']}, Rd is 5.1k")
                if not low(far) and rail(far) and not any(lo <= v <= hi for lo, hi in ((50e3, 62e3), (19.8e3, 24.2e3), (9e3, 11e3), (32e3, 40e3), (10.8e3, 13.2e3), (4.2e3, 5.2e3))):
                    out.add(f"behav: CC pull-up {r} on {n} is {c['value']}, not a USB-C Rp value")
        ends = [{cls_of(x, q) for x, q in members(n) if (x, q) in P} for n in (a, b)]
        if v is not None and "gatedrv" in ends[0] | ends[1] and "gate" in ends[0] | ends[1] and v > 22:
            out.add(f"behav: gate resistor {r} is {c['value']}, above 22 ohm between a gate driver and a gate")
        if v is not None and ({"usb"} & ends[0]) and ({"usb"} & ends[1]) and v > 100:
            out.add(f"behav: series resistor {r} on a USB data line is {c['value']}, above 100 ohm")
    pairs = {}                           # I2C lines of one bus: if one has a pull-up the other must too
    for n in d["nets"]:
        m = re.search(r"(SDA|SCL)$", n)
        if m and i2c_net(n):
            up = any(kind[x] == "R" and not low(other_end(x, n)) and not i2c_net(other_end(x, n)) for x, _ in members(n))
            pairs.setdefault(n[:m.start()], {})[m.group(1)] = up
    for k, pr in sorted(pairs.items()):
        if len(pr) == 2 and pr["SDA"] != pr["SCL"]:
            out.add(f"behav: I2C bus {k or '(unnamed)'}: {'SDA' if pr['SCL'] else 'SCL'} has no pull-up but {'SCL' if pr['SCL'] else 'SDA'} has one")
    for t, c in sorted(comps.items()):
        if kind[t] != "TH": continue
        r25 = ohms(c["value"])
        for n in set(nets_of.get(t, {}).values()):
            if sum(kind[x] in ("R", "TH") for x, _ in members(n)) != 2: continue      # a plain divider, not a TS network
            for x, _ in members(n):
                if kind[x] == "R" and rail(other_end(x, n)) and r25 and ohms(comps[x]["value"]):
                    k = ohms(comps[x]["value"]) / r25
                    if not 1 / 3 <= k <= 3: out.add(f"behav: thermistor {t} ({c['value']}) is biased by {x} {comps[x]['value']}, "
                                                    f"more than 3x off its nominal")
    # ---- derating: ceramic capacitors ---------------------------------------------------------------------------
    across = cons.get("across", {})
    for r, c in sorted(comps.items()):
        if not re.match(r"Device:C$", c["lib"]) or rating(c["value"]) is None: continue
        ns = list(nets_of.get(r, {}).values())
        if len(ns) != 2: continue
        if r in across: v = across[r]
        elif any(gnd(x) for x in ns) and all(vwork.get(x) is not None for x in ns): v = max(vwork[x] for x in ns)
        else: continue
        if v and rating(c["value"]) < DERATE * v:
            out.add(f"derate: {r} ({c['value']}) works at {v:g} V, below {DERATE:g}x derating for a ceramic")
    return out

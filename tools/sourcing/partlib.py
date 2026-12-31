"""partlib.py: shared helpers for the sourcing gate. Reads parts.db (build_db.py), parses passive values from the
design and from JLC's attributes, checks that an LCSC code is the part the design asks for, and finds in-stock
replacements for resistors, capacitors and indicator LEDs. Nothing here talks to the network."""
import os, re, json, sqlite3, difflib

DEFAULT_DB = os.path.join(os.environ.get("SOURCING_DATA", os.path.expanduser("~/.cache/pcb-sourcing")), "parts.db")
TYPE_NAME = {"b": "basic", "p": "preferred", "e": "extended"}
RANK = {"b": 0, "p": 1, "e": 2}
SI = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "": 1.0, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}
DIELECTRIC = {"C0G": 4, "NP0": 4, "X7R": 3, "X7S": 2.5, "X6S": 2.2, "X5R": 2, "X7T": 1.5, "Y5V": 0, "Z5U": 0}
PAD_ONLY = re.compile(r"SolderJumper|TestPoint|SolderWire|Tag-Connect|MountingHole|Fiducial|NetTie", re.I)  # copper only, nothing to fit
PAD_UNLESS_MPN = re.compile(r"TestPoint_Pad", re.I)  # a bare pad unless the design names a part for it
THT = re.compile(r"THT|PinHeader|PinSocket|TerminalBlock|_DIP-|TO-220|TO-247|_Vertical|_Horizontal|Radial|Axial", re.I)


def open_db(path=None):
    p = path or DEFAULT_DB
    if not os.path.exists(p):
        raise SystemExit("no parts database at %s: run tools/sourcing/fetch_data.sh first" % p)
    db = sqlite3.connect("file:%s?mode=ro" % p, uri=True); db.row_factory = sqlite3.Row
    return db


def meta(db):
    return {r["key"]: r["value"] for r in db.execute("select * from meta")}


def num(s, unit_letters="RΩFHW"):
    """'4.7u' -> 4.7e-6, '10k' -> 1e4, '4.7R' -> 4.7, '3m' -> 0.003, '4k7' -> 4700, '100nF' -> 1e-7."""
    s = s.strip().replace("Ω", "R").replace("µ", "u")
    m = re.fullmatch(r"(\d+)([pnumkKMGR])(\d+)[RFH]?", s)  # 4k7, 4R7
    if m:
        a, p, b = m.groups(); return float(a + "." + b) * (1.0 if p == "R" else SI[p])
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([pnumkKMG]?)[RFHW]?", s)
    if m: return float(m.group(1)) * SI[m.group(2)]
    return None


def size_of(footprint):
    m = re.search(r"_(\d{4})_\d{4}Metric", footprint or "")
    return m.group(1) if m else None


def kind_of(comp):
    lib = comp.get("lib", ""); fp = comp.get("footprint", "").split(":")[-1]
    if fp.startswith("CP_") or "Polarized" in lib or lib.endswith(":CP"): return None
    if re.search(r":R(_Small|_US)?$", lib) or (fp.startswith("R_") and not lib): return "R"
    if re.search(r":C(_Small)?$", lib) or (fp.startswith("C_") and not lib): return "C"
    if re.search(r":LED(_Small)?$", lib) and fp.startswith("LED_") and size_of(fp): return "LED"
    return None


COLORS = ("red", "green", "blue", "yellow", "orange", "white", "amber", "emerald")


def design_spec(comp):
    """What the design asks for, from its value field: {'kind','value','volts','diel','tol','size','color'}."""
    k = kind_of(comp)
    if not k: return None
    v = comp.get("value", ""); toks = v.replace(",", " ").split()
    mpn = comp.get("fields", {}).get("MPN", "") or ""
    extra = mpn.replace(",", " ").split() if " " in mpn.strip() else []  # a descriptive MPN ("0805 X7R 4.7 uF 16 V") adds spec
    sp = {"kind": k, "size": size_of(comp.get("footprint", ""))}
    if k == "LED":
        c = [t.lower() for t in toks if t.lower() in COLORS]; sp["color"] = c[0] if c else None; return sp
    if not toks or v.upper().startswith("DNP"): return None
    val = num(toks[0])
    if val is None: return None
    sp["value"] = val
    m = re.search(r"(\d+)\s*V working", comp.get("fields", {}).get("MPN", "") + " " + v)
    if m and k == "R": sp["volts"] = float(m.group(1))
    ex = " ".join(extra)
    for t, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(V)\b", ex):
        if k == "C": sp["volts"] = max(sp.get("volts", 0), float(t))
    for t in toks[1:] + [x for x in extra if x.upper() in DIELECTRIC]:
        if re.fullmatch(r"\d+(\.\d+)?k?V", t): sp["volts"] = num(t.rstrip("V"))
        elif t.upper() in DIELECTRIC: sp["diel"] = t.upper()
        elif re.fullmatch(r"\d+(\.\d+)?%", t): sp["tol"] = float(t[:-1])
        elif re.fullmatch(r"\d+(\.\d+)?m?W", t): sp["watts"] = num(t[:-1])
    return sp


def attrs(row):
    try: return {a: b for a, b in json.loads(row["attrs"] or "[]")}
    except (ValueError, TypeError): return {}


def part_spec(row):
    a = attrs(row); sp = {"size": row["pkg"]}
    if "Resistance" in a: sp["value"] = num(a["Resistance"].replace("Ω", ""))
    if "Capacitance" in a: sp["value"] = num(a["Capacitance"].replace("F", ""))
    vr = a.get("Voltage Rating") or a.get("Rated Voltage") or a.get("Voltage-Supply(Max)")
    if vr:
        m = re.search(r"(\d+(?:\.\d+)?)\s*([kK]?)V", vr)
        if m: sp["volts"] = float(m.group(1)) * (1e3 if m.group(2) else 1)
    tc = a.get("Temperature Coefficient", "").upper()
    for d in DIELECTRIC:
        if d in tc: sp["diel"] = d
    m = re.search(r"±\s*(\d+(?:\.\d+)?)%", a.get("Tolerance", ""))
    if m: sp["tol"] = float(m.group(1))
    m = re.search(r"(\d+(?:\.\d+)?)\s*(m?)W", a.get("Power(Watts)", ""))
    if m: sp["watts"] = float(m.group(1)) * (1e-3 if m.group(2) else 1)
    m = re.search(r"(\d+)/(\d+)W", a.get("Power(Watts)", ""))
    if m: sp["watts"] = float(m.group(1)) / float(m.group(2))
    col = (a.get("Illumination Color") or a.get("Emitted Color") or "").lower()
    if col: sp["color"] = col
    m = re.search(r"±\s*(\d+)\s*ppm", a.get("Temperature Coefficient", ""))
    if m: sp["ppm"] = int(m.group(1))
    return sp


def fmt(v, unit):
    if v is None: return "?"
    for p, f in (("G", 1e9), ("M", 1e6), ("k", 1e3), ("", 1), ("m", 1e-3), ("u", 1e-6), ("n", 1e-9), ("p", 1e-12)):
        if abs(v) >= f * 0.999: return ("%g%s%s" % (round(v / f, 3), p, unit))
    return "%g%s" % (v, unit)


def mismatch(want, got):
    """Reasons the catalogue part does not meet the design's spec (empty list = it does)."""
    why = []
    if want.get("size") and got.get("size") and want["size"] != got["size"]:
        why.append("package %s, design %s" % (got["size"], want["size"]))
    if want["kind"] == "LED":
        if want.get("color") and got.get("color") and want["color"] not in got["color"]:
            why.append("colour %s, design %s" % (got["color"], want["color"]))
        return why
    u = "R" if want["kind"] == "R" else "F"
    if got.get("value") is None: why.append("no %s in the catalogue entry" % ("resistance" if u == "R" else "capacitance"))
    elif abs(got["value"] - want["value"]) > 0.005 * want["value"]:
        why.append("value %s, design %s" % (fmt(got["value"], u), fmt(want["value"], u)))
    if want.get("volts") and (got.get("volts") or 0) < want["volts"]:
        why.append("rated %sV, design needs %gV" % ("%g" % got["volts"] if got.get("volts") else "?", want["volts"]))
    if want.get("diel") and DIELECTRIC[got.get("diel") or "Y5V"] < DIELECTRIC[want["diel"]]:
        why.append("dielectric %s, design %s" % (got.get("diel") or "not given", want["diel"]))
    if want.get("tol") and got.get("tol") and got["tol"] > want["tol"]:
        why.append("tolerance %g%%, design %g%%" % (got["tol"], want["tol"]))
    if want.get("watts") and got.get("watts") and got["watts"] < want["watts"]:
        why.append("rated %gW, design %gW" % (got["watts"], want["watts"]))
    return why


def mpn_differs(design_mpn, cat_mpn):
    """True when the design names a part number and the code's catalogue MPN looks like another part."""
    a = re.sub(r"[^A-Z0-9]", "", (design_mpn or "").upper()); b = re.sub(r"[^A-Z0-9]", "", (cat_mpn or "").upper())
    if not a or not b or " " in (design_mpn or "").strip() or a in b or b in a: return False
    n = min(len(a), len(b), 8)
    return a[:n] != b[:n] and difflib.SequenceMatcher(None, a, b).ratio() < 0.75


def mpn_other(design_mpn, cat_mpn):
    """True when both are real part numbers and neither contains the other: CL10A475KQ8NNNC against CL10A475KO8NNNC, where
    one letter is the voltage. Stricter than mpn_differs, which lets near names through. Packing suffixes do not count."""
    if " " in (design_mpn or "").strip() or not re.search(r"\d", design_mpn or ""): return False
    a = re.sub(r"[^A-Z0-9]", "", design_mpn.upper()); b = re.sub(r"[^A-Z0-9]", "", (cat_mpn or "").upper())
    return len(a) >= 5 and bool(b) and a not in b and b not in a


def freq(s):
    """first frequency in a text, in Hz: '24MHz 12pF' -> 24e6, '32.768kHz' -> 32768; None when there is none"""
    m = re.search(r"(\d+(?:\.\d+)?)\s*([kKMG]?)Hz", s or "")
    return float(m.group(1)) * SI[m.group(2)] if m else None


def clock_freq(comp):
    """the frequency a crystal, resonator or oscillator line asks for (from its value), else None"""
    if re.search(r"crystal|resonator|oscillator", comp.get("lib", "") + " " + comp.get("footprint", ""), re.I): return freq(comp.get("value", ""))
    return None


def code_faults(comp, code, cat_mpn, pkg, row, desc=""):
    """(fail, warn) reasons why the order code is not the part this BOM line names. The assembler fits the code, so a wrong
    value or frequency fails; a passive that meets the written spec under another MPN only warns (one of the two is wrong)."""
    fail, warn = [], []; want = design_spec(comp); mpn = comp.get("fields", {}).get("MPN", "")
    why = mismatch(want, part_spec(row)) if row is not None and want else []
    if why: fail.append("code %s is %s %s: %s" % (code, cat_mpn, pkg, "; ".join(why)))
    f = clock_freq(comp)
    if f:
        g = freq(attrs(row).get("Frequency")) if row is not None else None
        g = g or freq(desc)
        if not g: warn.append("frequency of code %s is not in the catalogue: check it by hand" % code)
        elif abs(g - f) > 1e-4 * f: fail.append("code %s is %s, %s, design %s" % (code, cat_mpn, fmt(g, "Hz"), fmt(f, "Hz")))
    if not fail and mpn_other(mpn, cat_mpn):
        if not (row is not None and want) and mpn_differs(mpn, cat_mpn): fail.append("code %s is %s, design MPN is %s" % (code, cat_mpn, mpn))
        else: warn.append("code %s is %s, design MPN is %s: two different parts, and the assembler fits the code" % (code, cat_mpn, mpn))
    return fail, warn


SUBCATS = {"R": ("Chip Resistor - Surface Mount", "Current Sense Resistors / Shunt Resistors"),
           "C": ("Multilayer Ceramic Capacitors MLCC - SMD/SMT",),
           "LED": ("LED Indication - Discrete",)}


def candidates(db, want, need, n=3, exclude=()):
    """In-stock parts that meet the spec: basic first, then preferred, then extended; more stock, then price."""
    if not want or not want.get("size"): return []
    q = "select * from parts where subcat in (%s) and pkg=? and stock>=?" % ",".join("?" * len(SUBCATS[want["kind"]]))
    out = []
    for row in db.execute(q, SUBCATS[want["kind"]] + (want["size"], max(need * 10, 100))):
        if row["lcsc"] in exclude: continue
        got = part_spec(row)
        if want["kind"] == "LED":
            if not want.get("color") or not got.get("color") or want["color"] not in got["color"]: continue
        elif mismatch(want, got) or got.get("value") is None: continue
        # a resistor with no tolerance in the design: 1 % or better; sense resistors (< 1 ohm) also keep TCR low
        if want["kind"] == "R" and not want.get("tol") and (got.get("tol") or 99) > 1: continue
        if want["kind"] == "R" and want["value"] < 1 and (got.get("ppm") or 999) > 200: continue
        if want["kind"] == "C" and not want.get("diel") and got.get("diel") in ("Y5V", "Z5U"): continue
        out.append(row)
    out.sort(key=lambda r: (RANK.get(r["type"], 3), -(r["stock"] or 0) // 10000, r["price"] or 9))
    return out[:n]


def history(db, lcsc, since):
    ev = db.execute("select date, event, stock, before from events where lcsc=? order by date", (lcsc,)).fetchall()
    gone = [e["date"] for e in ev if e["event"] == "gone"]
    seen = [e["stock"] for e in ev if e["stock"] is not None]
    return {"gone_dates": gone, "gone_recent": [d for d in gone if d >= since], "min_stock_seen": min(seen) if seen else None,
            "events": len(ev)}

#!/usr/bin/env python3
"""Second source for datasheet limits: distributor and vendor data that is machine-readable, so a limits row that
agrees with it can be promoted from draft.

usage: second_source.py lookup  <mpn | LCSC code> [--lcsc C123] [--maker TEXT] [--json]
       second_source.py compare <limits.json> <mpn> [--lcsc C123] [--maker TEXT] [--json]
       second_source.py bom     <top.py> ...      every LCSC= code must name the part its MPN= says
  common options: --pcbparts DIR (env SS_PCBPARTS)  a clone of github.com/Averyy/pcbparts-mcp (data/catalog/parts)
                  --stpins DIR   (env SS_STPINS)    a clone of github.com/STMicroelectronics/STM32_open_pin_data
Nothing is downloaded: both are local folders. A folder may hold a file SOURCE ("name@commit") instead of .git.

Sources and what they mean
  pcbparts-mcp  JLC/LCSC parametric attributes, one JSON line per part: {"l": LCSC code, "m": MPN, "f": maker,
                "a": [[attribute, text], ...]}. Several makers often list the same MPN (clones). lookup picks one
                record: the --lcsc code, else an exact MPN, else the shortest MPN starting with the query; a known
                original maker wins over others, --maker overrides. The other candidates are listed in "others".
  STM32_open_pin_data  mcu/<RefName>.xml: <Voltage Min Max> (operating supply range), <Temperature>, <Pin Name>.
lookup rows: {"what", "value" (volts, °C, ohms, farads, coulombs), "raw", "attr", "source"}. what is one of
  vds_max vgs_max vgs_min vceo_max vcbo_max vebo_max vr_max vrwm vclamp vbr vin_max vin_min vcc_max vcc_min vcm_max
  vdiff_max vrating vout vout_min tj_max tj_min top_max top_min rdson ciss coss qg vgs_th
compare verdicts (value equal after normalisation, or within 1 %):
  agree      the limits row says the same number
  disagree   it says another number (for a supply maximum: the distributor's operating range goes above the hand-read
             absolute maximum, or differs from the hand-read recommended maximum)
  consistent a distributor supply maximum below the absolute maximum, with no rec_max row to compare: expected for an
             operating range, so it confirms nothing
  no_match   no limits row or fact to compare with
Mapping: vds -> abs_max on a D pin; vgs -> abs_max on a G pin; vceo -> C; vebo -> B; vr -> K or the part's only
  rating; vrwm/vclamp -> "standoff" entries (key = MPN prefix) or facts <PREFIX>_VRWM / <PREFIX>_VC; distributor
  "Voltage - Supply" (an operating range) -> rec_max on a supply pin first, else abs_max (see "consistent");
  tj_max -> fact TJ_MAX; vout_min of an adjustable regulator -> fact VREF/VFB; vout -> fact VOUT; rdson, ciss, coss,
  qg -> facts RDS*, CISS*, COSS* (not COSS_ER), QG*. Distributor RDS(on), Ciss and Qg are often typical values, so a
  disagreement there is a hint to read the table again, not proof of an error.
"""
import glob, json, os, re, subprocess, sys

TOL = 0.01
ORIGINAL_MAKERS = ("texas instruments", "infineon", "vishay", "stmicro", "onsemi", "alpha & omega", "diodes inc",
                   "nexperia", "analog devices", "microchip", "winbond", "sensirion", "raspberry pi", "holtek",
                   "worldsemi", "wch", "nanjing qinheng", "littelfuse", "semtech", "maxlinear", "bourns", "toshiba",
                   "rohm", "nxp", "renesas", "maxim", "tlc electronic", "torex", "richtek", "silergy", "mps",
                   "monolithic power")
PREFIX = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "": 1.0, "k": 1e3, "K": 1e3, "M": 1e6}
SUPPLY_PINS = ("VIN", "IN", "VI", "VM", "VBUS_IN", "VBUS", "VCC", "VDD", "VDDS", "IOVDD", "VDDA", "AVDD", "DVDD", "V+",
               "VS", "VPWR", "BAT", "VAC", "PP5V")      # in order of preference: the first one a limits file has is the
                                                         # pin a distributor's "supply voltage" is taken to be about

# ---------------------------------------------------------------- units

def quantities(text, unit):
    """All numbers in text carrying unit (V, A, Ω, F, C, ℃), in base units. '±12V' -> [12, -12];
    '800mV~22V' -> [0.8, 22]; '7V、12V' -> [7, 12]; '+20V,-16V' -> [20, -16]; '0.7mΩ@10V' (unit Ω) -> [0.0007]."""
    out = []
    unit_re = {"℃": r"(?:℃|°C|C\b)", "Ω": r"(?:Ω|ohm|R\b)"}.get(unit, re.escape(unit))
    for m in re.finditer(r"(±|\+|-|–)?\s*(\d+(?:\.\d+)?)\s*([pnuµμmkKM]?)" + unit_re, text):
        sign, num, pre = m.groups()
        if unit == "℃" and pre:            # 'm℃' does not exist; a prefix there means the number belongs to another unit
            continue
        v = float(num) * PREFIX[pre]
        if sign in ("-", "–"):
            out.append(-v)
        elif sign == "±":
            out += [v, -v]
        else:
            out.append(v)
    return out

def close(a, b):
    return abs(a - b) <= max(TOL * max(abs(a), abs(b)), 1e-12)

# ---------------------------------------------------------------- attribute -> rows

def _first(text, unit):
    """The part of text before an '@' condition."""
    return quantities(text.split("@")[0], unit)

def attr_rows(attr, text, category=""):
    """Rows for one distributor attribute; [] for attributes this tool does not use."""
    if not text or text.strip() in ("-", ""):
        return []
    a = attr.lower()
    rows = []
    def add(what, value):
        rows.append({"what": what, "value": round(value, 12), "raw": text, "attr": attr})
    def vmax(what):
        q = _first(text, "V")
        if q:
            add(what, max(abs(x) for x in q))
    if a.startswith("drain to source voltage") or "drain source voltage" in a or a.startswith("vdss"):
        vmax("vds_max")
    elif a == "vgs" or a.startswith("gate source voltage") or a.startswith("gate-source voltage") \
            or "gate-source breakdown voltage" in a:
        q = _first(text, "V")
        if q:
            add("vgs_max", max(q) if max(q) > 0 else abs(min(q)))
            if min(q) < 0:
                add("vgs_min", min(q))
    elif "collector - emitter voltage" in a or "collector-emitter voltage" in a or "vceo" in a:
        vmax("vceo_max")
    elif "collector-base voltage" in a or "vcbo" in a:
        vmax("vcbo_max")
    elif "emitter-base voltage" in a or "vebo" in a:
        vmax("vebo_max")
    elif a.startswith("voltage - dc reverse") or a in ("reverse voltage", "reverse voltage (vr)") \
            or "repetitive peak reverse" in a or a.startswith("voltage - peak reverse"):
        vmax("vr_max")
    elif "stand-off voltage" in a or "standoff voltage" in a or "vrwm" in a:
        for v in _first(text, "V"):
            add("vrwm", abs(v))
    elif a.startswith("clamping voltage"):
        for v in _first(text, "V"):
            add("vclamp", abs(v))
    elif a.startswith("voltage - breakdown"):
        for v in _first(text, "V"):
            add("vbr", abs(v))
    elif a in ("voltage - supply", "voltage-supply(max)", "single supply", "input voltage", "voltage - input(max)",
               "voltage rating", "supply voltage"):
        if a == "voltage rating" and "pmic" not in category and "interface" not in category:
            return []                        # passives: a capacitor's rating, not a supply range
        q = [v for v in _first(text, "V") if v >= 0]
        if not q:
            return []
        reg = "power-management" in category
        hi, lo = ("vin_max", "vin_min") if reg else ("vcc_max", "vcc_min")
        add(hi, max(q))
        if len(q) > 1 and "~" in text:
            add(lo, min(q))
    elif a.startswith("vcm - common mode voltage"):
        vmax("vcm_max")
    elif a == "differential voltage":
        vmax("vdiff_max")
    elif a in ("voltage rating (dc)", "voltage rating - dc", "rated voltage (max)", "voltage rating (max)"):
        vmax("vrating")
    elif a in ("output voltage",) and "power-management" in category:
        q = [v for v in _first(text.split("、")[0], "V") if v > 0]
        if len(q) >= 2 and "~" in text:
            add("vout_min", min(q))
        elif len(q) == 1:
            add("vout", q[0])
    elif "temperature" in a and ("operating" in a or "junction" in a) and "coefficient" not in a:
        q = quantities(text.split("@")[0], "℃")
        if q:
            tj = "junction" in a or "(tj)" in text.lower() or any(k in category for k in
                                                                 ("transistor", "diode", "circuit-protection"))
            pre = "tj" if tj else "top"
            add(pre + "_max", max(q))
            if len(q) > 1:
                add(pre + "_min", min(q))
    elif a.startswith("rds(on)"):
        for part in text.split("、"):
            q = _first(part, "Ω")
            if q:
                cond = part.split("@")[1] if "@" in part else ""
                rows.append({"what": "rdson", "value": round(q[0], 12), "raw": text, "attr": attr,
                             "at_vgs": (quantities(cond, "V") or [None])[0]})
    elif a.startswith("input capacitance") or a.startswith("ciss"):
        q = _first(text.split("、")[0], "F")
        if q: add("ciss", q[0])
    elif a.startswith("output capacitance"):
        q = [x for p in text.split("、") for x in _first(p, "F")]
        for v in q: add("coss", v)
    elif a.startswith("gate charge"):
        for part in text.split("、"):
            q = _first(part, "C")
            if q:
                cond = part.split("@")[1] if "@" in part else ""
                rows.append({"what": "qg", "value": round(q[0], 15), "raw": text, "attr": attr,
                             "at_vgs": (quantities(cond, "V") or [None])[0]})
    elif a.startswith("gate threshold voltage"):
        q = _first(text, "V")
        if q: add("vgs_th", q[0])
    return rows

# ---------------------------------------------------------------- sources

def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()

def read_lines(path):
    with open(path, encoding="utf-8") as f:
        return f.readlines()

def source_id(folder, name):
    p = os.path.join(folder, "SOURCE")
    if os.path.exists(p):
        return read_text(p).strip()
    try:
        h = subprocess.run(["git", "-C", folder, "rev-parse", "HEAD"], capture_output=True, text=True,
                           timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        h = ""
    return f"{name}@{h or 'unknown'}"

def norm_mpn(s):
    s = re.sub(r"\s*\(.*?\)\s*$", "", s.strip())   # 'AO3400A (AOS)' -> 'AO3400A'
    return s.upper()

def is_original(maker):
    m = (maker or "").lower()
    return any(k in m for k in ORIGINAL_MAKERS)

def scan_pcbparts(folder, query):
    """Records whose LCSC code equals query, or whose MPN starts with query (or is a prefix of it)."""
    files = sorted(glob.glob(os.path.join(folder, "data", "catalog", "parts", "*", "*.jsonl")))
    q = norm_mpn(query)
    is_code = re.fullmatch(r"C\d+", q) is not None
    needle = (f'"l":"{q}"' if is_code else q.lower()).encode()
    found = []
    for f in files:
        cat = os.path.basename(os.path.dirname(f))
        with open(f, "rb") as fh:
            for line in fh:
                if needle not in (line if is_code else line.lower()):
                    continue
                d = json.loads(line)
                m = (d.get("m") or "").upper()
                if (is_code and d.get("l") == q) or (not is_code and (m.startswith(q) or (q.startswith(m) and m))):
                    d["_cat"] = cat
                    found.append(d)
    sold = []
    if not found:                            # sold-out listings keep no attributes, only the description
        for f in sorted(glob.glob(os.path.join(folder, "data", "catalog", "sold_out", "*.jsonl"))):
            for line in read_lines(f):
                r = json.loads(line)
                if (is_code and r[0] == q) or (not is_code and str(r[6]).upper().startswith(q)):
                    sold.append({"lcsc": r[0], "mpn": r[6], "maker": r[7], "description": r[9]})
    return found, sold

def pick(records, query, lcsc=None, maker=None):
    q = norm_mpn(query)
    def key(d):
        m = (d.get("m") or "").upper()
        return (0 if lcsc and d.get("l") == lcsc else 1,
                0 if maker and maker.lower() in (d.get("f") or "").lower() else 1,
                0 if m == q else 1,
                0 if is_original(d.get("f")) else 1,
                len(m),
                -len([a for a in d.get("a") or [] if a[1] not in ("-", "")]),
                int(d["l"][1:]) if d.get("l", "C0")[1:].isdigit() else 0)
    return sorted(records, key=key)

STM_FILE_CACHE = {}

def st_files(folder):
    if folder not in STM_FILE_CACHE:
        out = []
        for f in glob.glob(os.path.join(folder, "mcu", "STM32*.xml")):
            ref = os.path.basename(f)[:-4]
            pat = re.sub(r"\(([A-Z0-9](?:-[A-Z0-9])*)\)", lambda m: "[" + m.group(1).replace("-", "") + "]", ref)
            pat = pat.replace("x", ".")
            out.append((ref, pat, f))
        STM_FILE_CACHE[folder] = out
    return STM_FILE_CACHE[folder]

def lookup_st(folder, mpn):
    q = norm_mpn(mpn)
    best = None
    for ref, pat, f in st_files(folder):
        if re.match(pat, q):
            n = len(re.sub(r"\[[^]]*\]", "X", pat))
            if best is None or n > best[0]:
                best = (n, ref, f)
    if not best:
        return None
    _, ref, f = best
    txt = read_text(f)
    src = source_id(folder, "STM32_open_pin_data")
    rows = []
    v = re.search(r'<Voltage Max="([\d.]+)" Min="([\d.]+)"', txt)
    if v:
        raw = v.group(0)
        rows += [{"what": "vcc_max", "value": float(v.group(1)), "raw": raw, "attr": "Voltage", "source": src},
                 {"what": "vcc_min", "value": float(v.group(2)), "raw": raw, "attr": "Voltage", "source": src}]
    t = re.search(r'<Temperature Max="(-?[\d.]+)" Min="(-?[\d.]+)"', txt)
    if t:
        rows += [{"what": "top_max", "value": float(t.group(1)), "raw": t.group(0), "attr": "Temperature", "source": src},
                 {"what": "top_min", "value": float(t.group(2)), "raw": t.group(0), "attr": "Temperature", "source": src}]
    pins = [(m.group(1), m.group(2), m.group(3)) for m in
            re.finditer(r'<Pin Name="([^"]+)" Position="([^"]+)" Type="([^"]+)"', txt)]
    return {"source": src, "ref": ref, "file": os.path.relpath(f, folder), "rows": rows,
            "pins": [{"name": n, "position": p, "type": ty} for n, p, ty in pins]}

def lookup(query, lcsc=None, maker=None, pcbparts=None, stpins=None):
    """Second-source rows for an MPN or LCSC code. pcbparts / stpins are local folders (default: env SS_PCBPARTS,
    SS_STPINS). Returns {"source", "query", "record", "others", "rows", "warnings", "pins"?}."""
    pcbparts = pcbparts or os.environ.get("SS_PCBPARTS")
    stpins = stpins or os.environ.get("SS_STPINS")
    out = {"source": "", "query": query, "record": None, "others": [], "rows": [], "warnings": []}
    sources = []
    if pcbparts:
        src = source_id(pcbparts, "pcbparts-mcp")
        recs, sold = scan_pcbparts(pcbparts, query)
        if lcsc and not any(r.get("l") == lcsc for r in recs):
            extra, _ = scan_pcbparts(pcbparts, lcsc)
            recs += extra
        if recs:
            sources.append(src)
            ranked = pick(recs, query, lcsc, maker)
            d = ranked[0]
            if lcsc and d.get("l") != lcsc:
                out["warnings"].append(f"LCSC {lcsc} is not in the snapshot; using {d['l']} {d.get('m')} instead")
            out["record"] = {"lcsc": d["l"], "mpn": d.get("m"), "maker": d.get("f"), "category": d["_cat"],
                             "original_maker": is_original(d.get("f"))}
            out["others"] = [{"lcsc": r["l"], "mpn": r.get("m"), "maker": r.get("f")} for r in ranked[1:]]
            for a, text in d.get("a") or []:
                for r in attr_rows(a, text, d["_cat"]):
                    r["source"] = src
                    out["rows"].append(r)
            q = norm_mpn(query)
            m = (d.get("m") or "").upper()
            if not re.fullmatch(r"C\d+", q) and not (m.startswith(q) or q.startswith(m)):
                out["warnings"].append(f"LCSC {d['l']} is {d.get('m')} ({d.get('f')}), not {query}")
            if not is_original(d.get("f")):
                origs = [r for r in ranked[1:] if is_original(r.get("f"))]
                out["warnings"].append(f"record {d['l']} is from {d.get('f')}, not a known original maker" +
                                       (f"; original-maker listings: {', '.join(r['l'] for r in origs[:3])}"
                                        if origs else ""))
        elif sold:
            sources.append(src)
            out["warnings"].append("only sold-out listings, which keep no attributes: " +
                                   "; ".join(f"{s['lcsc']} {s['mpn']} ({s['maker']}): {s['description']}" for s in sold[:3]))
    if stpins and norm_mpn(query).startswith("STM32"):
        st = lookup_st(stpins, query)
        if st:
            sources.append(st["source"])
            out["rows"] += st["rows"]
            out["pins"] = st["pins"]
            out["st_ref"] = st["ref"]
    out["source"] = "; ".join(sources)
    return out

# ---------------------------------------------------------------- compare

def _pins(row):
    return [p for p in row.get("pins", [])]

def _rows(limits, kind):
    return [(kind, i, r) for i, r in enumerate(limits.get(kind) or [])]

def _label(kind, i, r):
    return {"table": kind, "index": i, "pins": r.get("pins"), "max_v": r.get("max_v"), "ref": r.get("ref"),
            "quote": r.get("quote"), "page": r.get("page")}

def _pin_is(p, *names):
    p = p.upper().lstrip("~")
    return any(re.fullmatch(n, p) for n in names)

def _fact(limits, pred):
    return [(k, f) for k, f in (limits.get("facts") or {}).items() if pred(k.upper(), f)]

def fact_value(name, f):
    """A fact's value in base units, from its unit text or its name (…_MOHM, …_PF, …_NC)."""
    v = f.get("value")
    if not isinstance(v, (int, float)):
        return None
    u = (f.get("unit") or "").strip().lower()
    n = name.upper()
    scale = 1.0
    if u.startswith("mohm") or u.startswith("mω") or n.endswith("_MOHM"): scale = 1e-3
    elif u.startswith("kohm"): scale = 1e3
    elif u.startswith("pf") or n.endswith("_PF"): scale = 1e-12
    elif u.startswith("nf"): scale = 1e-9
    elif u.startswith("uf"): scale = 1e-6
    elif u.startswith("nc") or n.endswith("_NC"): scale = 1e-9
    elif u.startswith("mv"): scale = 1e-3
    elif u.startswith("ma"): scale = 1e-3
    return v * scale

def compare(limits, second, mpn=None):
    """limits: a limits dict (or path); second: lookup() output. One result per second-source row:
    {"row": limits row label or fact or None, "second": row, "verdict", "note"}."""
    if isinstance(limits, str):
        limits = json.loads(read_text(limits))
    mpn = norm_mpn(mpn or second.get("query") or "")
    abs_rows = _rows(limits, "abs_max")
    rec_rows = _rows(limits, "rec_max")
    out = []
    def res(row, s, verdict, note=""):
        out.append({"row": row, "second": s, "verdict": verdict, "note": note})
    def vs(kind_rows, s, pinpred, note="", noref=False):
        hits = [(k, i, r) for k, i, r in kind_rows if any(pinpred(p) for p in _pins(r)) and isinstance(r.get("max_v"), (int, float))
                and not r.get("follows") and not (noref and r.get("ref"))]
        for k, i, r in hits:
            res(_label(k, i, r), s, "agree" if close(r["max_v"], s["value"]) else "disagree", note)
        return bool(hits)
    standoff = limits.get("standoff") or {}
    st_key = max([k for k in standoff if mpn.startswith(k.upper())], key=len, default=None)
    for s in second["rows"]:
        w = s["what"]
        if w == "vds_max":
            ok = vs(abs_rows, s, lambda p: _pin_is(p, r"D\d*", "DRAIN"))
            if not ok and len(abs_rows) and any(_pin_is(p, "SW") for _, _, r in abs_rows for p in _pins(r)):
                ok = vs(abs_rows, s, lambda p: _pin_is(p, "SW"))
            if not ok: res(None, s, "no_match")
        elif w == "vgs_max":
            if not vs(abs_rows, s, lambda p: _pin_is(p, r"G\d*", "GATE")): res(None, s, "no_match")
        elif w == "vceo_max":
            if not vs(abs_rows, s, lambda p: _pin_is(p, "C", "COLLECTOR")): res(None, s, "no_match")
        elif w == "vebo_max":
            if not vs(abs_rows, s, lambda p: _pin_is(p, "B", "BASE")): res(None, s, "no_match")
        elif w == "vrating":
            if len(abs_rows) == 1:
                vs(abs_rows, s, lambda p: True, "the part's only abs_max row")
            else:
                res(None, s, "no_match")
        elif w == "vr_max":
            ok = vs(abs_rows, s, lambda p: _pin_is(p, r"K\d*", r"K\d*A\d*", "CATHODE"))
            if not ok and len(abs_rows) == 1:
                ok = vs(abs_rows, s, lambda p: True, "the part's only abs_max row")
            if not ok: res(None, s, "no_match")
        elif w in ("vrwm", "vclamp"):
            field = "max_v" if w == "vrwm" else "clamp_v"
            done = False
            if st_key and isinstance(standoff[st_key].get(field), (int, float)):
                e = standoff[st_key]
                res({"table": "standoff", "key": st_key, field: e[field], "quote": e.get("quote"), "page": e.get("page")},
                    s, "agree" if close(e[field], s["value"]) else "disagree")
                done = True
            suffix = "_VRWM" if w == "vrwm" else "_VC"
            for k, f in _fact(limits, lambda n, f: n.endswith(suffix) and mpn.startswith(n[:-len(suffix)])):
                res({"table": "facts", "key": k, "value": f["value"], "quote": f.get("quote"), "page": f.get("page")},
                    s, "agree" if close(f["value"], s["value"]) else "disagree")
                done = True
            if not done: res(None, s, "no_match")
        elif w in ("vin_max", "vcc_max"):
            have = {p.upper() for _, _, r in rec_rows + abs_rows for p in _pins(r)}
            first = next((n for n in SUPPLY_PINS if n in have), None)
            sup = lambda p: p.upper() == first
            if vs(rec_rows, s, sup, "distributor supply range against rec_max", noref=True):
                continue
            hits = [(k, i, r) for k, i, r in abs_rows if any(sup(p) for p in _pins(r)) and not r.get("follows")
                    and not r.get("ref") and isinstance(r.get("max_v"), (int, float))]
            for k, i, r in hits:
                if close(r["max_v"], s["value"]):
                    res(_label(k, i, r), s, "agree", "no rec_max row: the distributor's maximum equals abs_max")
                elif s["value"] < r["max_v"]:
                    res(_label(k, i, r), s, "consistent",
                        "no rec_max row: the distributor's operating maximum is below abs_max, as expected")
                else:
                    res(_label(k, i, r), s, "disagree", "distributor operating maximum above the hand-read abs_max")
            if not hits: res(None, s, "no_match")
        elif w == "tj_max":
            fs = _fact(limits, lambda n, f: n in ("TJ_MAX", "TJMAX", "T_J_MAX"))
            for k, f in fs:
                res({"table": "facts", "key": k, "value": f["value"], "quote": f.get("quote"), "page": f.get("page")},
                    s, "agree" if close(f["value"], s["value"]) else "disagree")
            if not fs: res(None, s, "no_match")
        elif w in ("vout_min", "vout"):
            names = ("VREF", "VFB", "VFB_NOM") if w == "vout_min" else ("VOUT",)
            fs = _fact(limits, lambda n, f: n in names)
            for k, f in fs:
                res({"table": "facts", "key": k, "value": f["value"], "quote": f.get("quote"), "page": f.get("page")},
                    s, "agree" if close(fact_value(k, f), s["value"]) else "disagree",
                    "lowest adjustable output taken as the reference voltage" if w == "vout_min" else "")
            if not fs: res(None, s, "no_match")
        elif w in ("rdson", "ciss", "coss", "qg"):
            pre = {"rdson": ("RDS",), "ciss": ("CISS",), "coss": ("COSS",), "qg": ("QG",)}[w]
            fs = _fact(limits, lambda n, f: n.startswith(pre) and "COSS_ER" not in n and "CRSS" not in n)
            if s.get("at_vgs"):                # prefer facts at the same gate drive (…_10V…, '… VGS 10 V')
                g = f"{s['at_vgs']:g}V"
                same = [(k, f) for k, f in fs if g.upper() in k.upper().replace("_", "") or
                        re.search(rf"VGS\s*{s['at_vgs']:g}\s*V", f.get("unit") or "")]
                if same: fs = same
            matched = False
            for k, f in fs:
                fv = fact_value(k, f)
                if fv is None: continue
                matched = True
                res({"table": "facts", "key": k, "value": f["value"], "unit": f.get("unit"), "quote": f.get("quote"),
                     "page": f.get("page")}, s, "agree" if close(fv, s["value"]) else "disagree",
                    "distributor figure may be typical, not maximum")
            if not matched: res(None, s, "no_match")
        else:
            res(None, s, "no_match")
    # a multi-value attribute ('170pF、230pF': two channels; '7V、12V': two lines) agrees when one of its values does
    for x in out:
        if x["verdict"] != "disagree" or "、" not in str(x["second"].get("raw")):
            continue
        if any(y is not x and y["verdict"] == "agree" and y["row"] == x["row"] and
               y["second"].get("attr") == x["second"].get("attr") for y in out):
            x["verdict"], x["note"] = "no_match", "another value of this multi-value attribute agreed"
    if second.get("pins"):
        names = set()
        for pn in second["pins"]:
            names.update(re.findall(r"[A-Z0-9_+]+", pn["name"].upper()))
        gp = r"(?<![A-Z0-9])P[A-F]\d+(?![A-Z0-9])"
        gpio = {n for n in names if re.fullmatch(r"P[A-F]\d+", n)}
        listed, unknown = set(), set()
        for k, i, r in abs_rows + rec_rows:
            for p in _pins(r):
                for t in re.findall(gp, p.upper()):
                    listed.add(t)
                    if t not in names:
                        unknown.add(p)
        missing = sorted(gpio - listed)
        note = ("limits pins absent from the package pin list: " + ", ".join(sorted(unknown))) if unknown else \
            "every Pxn pin in the limits file is on the package"
        if missing:
            note += "; package pins with no limits row: " + ", ".join(missing)
        out.append({"row": None, "second": {"what": "pins", "value": len(second["pins"]), "raw": second.get("st_ref"),
                                            "attr": "Pin", "source": second["source"]},
                    "verdict": "disagree" if unknown else "agree", "note": note})
    return out

# ---------------------------------------------------------------- bom check

def scan_codes(folder, codes):
    """{LCSC code: record} for many codes in one pass over the snapshot."""
    want, found = set(codes), {}
    for f in sorted(glob.glob(os.path.join(folder, "data", "catalog", "parts", "*", "*.jsonl"))):
        cat = os.path.basename(os.path.dirname(f))
        with open(f, "rb") as fh:
            for line in fh:
                m = re.match(rb'\{"l":"(C\d+)"', line)
                if m and m.group(1).decode() in want:
                    d = json.loads(line); d["_cat"] = cat
                    found[d["l"]] = d
    return found

def bom_check(paths, pcbparts=None, **_):
    """(file, line, lcsc, mpn, catalog mpn, catalog maker, verdict) for each LCSC="C…", MPN="…" pair. A mismatch
    means the code orders another part than the MPN names: check the value and rating by hand."""
    pcbparts = pcbparts or os.environ.get("SS_PCBPARTS")
    pairs = []
    for path in paths:
        for n, line in enumerate(read_lines(path), 1):
            for m in re.finditer(r'LCSC="(C\d+)",\s*MPN=f?"([^"]+)"', line):
                if "{" not in m.group(2):
                    pairs.append((path, n) + m.groups())
    recs = scan_codes(pcbparts, {p[2] for p in pairs})
    out = []
    for path, n, code, mpn in pairs:
        rec = recs.get(code)
        if not rec:
            out.append((path, n, code, mpn, None, None, "not in snapshot"))
            continue
        a, b = norm_mpn(mpn).replace(" ", ""), (rec.get("m") or "").upper().replace(" ", "")
        ok = a.startswith(b) or b.startswith(a)
        out.append((path, n, code, mpn, rec.get("m"), rec.get("f"), "ok" if ok else "MISMATCH",
                    rec.get("d", "")[:90]))
    return out

# ---------------------------------------------------------------- CLI

def _fmt(v):
    return f"{v:g}" if isinstance(v, (int, float)) else str(v)

def main(argv):
    args, opts, i = [], {}, 0
    while i < len(argv):
        a = argv[i]
        if a in ("--lcsc", "--maker", "--pcbparts", "--stpins"):
            opts[a[2:]] = argv[i + 1]; i += 2
        elif a == "--json":
            opts["json"] = True; i += 1
        else:
            args.append(a); i += 1
    if not args or args[0] not in ("lookup", "compare", "bom"):
        print(__doc__); return 2
    kw = {"pcbparts": opts.get("pcbparts"), "stpins": opts.get("stpins")}
    if not (kw["pcbparts"] or os.environ.get("SS_PCBPARTS") or kw["stpins"] or os.environ.get("SS_STPINS")):
        print("no data folder: give --pcbparts/--stpins or set SS_PCBPARTS/SS_STPINS", file=sys.stderr); return 2
    if args[0] == "bom":
        rows = bom_check(args[1:], **kw)
        for path, n, code, mpn, cm, mk, v, *desc in rows:
            if v != "ok":
                print(f"{v:15} {path}:{n} {code} MPN={mpn!r} catalog={cm!r} ({mk})" + (f": {desc[0]}" if desc else ""))
        print(f"{len(rows)} LCSC codes, {sum(r[6] == 'MISMATCH' for r in rows)} mismatched, "
              f"{sum(r[6] == 'not in snapshot' for r in rows)} not in the snapshot")
        return 0
    if args[0] == "lookup":
        r = lookup(args[1], opts.get("lcsc"), opts.get("maker"), **kw)
        if opts.get("json"):
            print(json.dumps(r, indent=1, ensure_ascii=False)); return 0
        print(f"source: {r['source'] or 'none'}")
        if r["record"]:
            rc = r["record"]
            print(f"record: {rc['lcsc']} {rc['mpn']} ({rc['maker']}, {rc['category']}); {len(r['others'])} other listings")
        for w in r["warnings"]:
            print("warning:", w)
        for s in r["rows"]:
            print(f"  {s['what']:10} {_fmt(s['value']):>10}   {s['attr']}: {s['raw']}")
        return 0 if r["rows"] else 1
    limits_path, mpn = args[1], args[2]
    sec = lookup(mpn, opts.get("lcsc"), opts.get("maker"), **kw)
    res = compare(limits_path, sec, mpn)
    if opts.get("json"):
        print(json.dumps({"second": sec, "compare": res}, indent=1, ensure_ascii=False)); return 0
    print(f"source: {sec['source'] or 'none'}")
    if sec["record"]:
        rc = sec["record"]
        print(f"record: {rc['lcsc']} {rc['mpn']} ({rc['maker']})")
    for w in sec["warnings"]:
        print("warning:", w)
    print(f"{'verdict':10} {'second':10} {'value':>9}  limits row")
    for x in res:
        s, row = x["second"], x["row"]
        if row is None:
            where = "-"
        elif row.get("table") in ("abs_max", "rec_max"):
            where = f"{row['table']} {','.join(row['pins'])}" + (f" ref {row['ref']}" if row.get("ref") else "") + \
                    f" = {_fmt(row['max_v'])}"
        else:
            where = f"{row['table']} {row['key']} = " + _fmt(row.get("max_v", row.get("clamp_v", row.get("value"))))
        print(f"{x['verdict']:10} {s['what']:10} {_fmt(s['value']):>9}  {where}" + (f"  ({x['note']})" if x["note"] else ""))
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

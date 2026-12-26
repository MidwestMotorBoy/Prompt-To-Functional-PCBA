#!/usr/bin/env python3
"""Draft limits rows from a datasheet's rating tables, with the page and a verbatim quote for every number.

usage: ds_limits.py draft   <pdf> --part NAME [--pins A,B,C | --symbol lib.kicad_sym:Name] [--out file.json]
       ds_limits.py check   <limits.json> <pdf>      row-level check of every quote (hand-read or drafted)
       ds_limits.py compare <draft.json> <hand.json>  score a draft against a hand-read limits file
       ds_limits.py tables  <pdf>                    print the rating tables as the reader sees them (debugging)

What `draft` does, with no LLM:
  1. Finds the "Absolute Maximum Ratings" and "Recommended Operating Conditions" tables by their heading. Table of
     contents lines, revision history and running text that only mention the words are skipped: a table needs a
     header line with MIN/MAX (or Max, Maximum, Value, Rating, Limit) within a few lines of the heading.
  2. Reads the page with word boxes (`pdftotext -bbox`, the same engine `intent_check.py verify` reads quotes with),
     groups the words into lines, and assigns every number to the header column it sits under, so a row with only
     a MAX value is not read as a MIN. A table that runs off the bottom of the page is followed onto the next page.
  3. Keeps voltage rows (the label says voltage, or the symbol starts with V, and the unit is V, mV or kV) and turns
     each into the intent_check schema: abs_max / rec_max rows {pins, max_v, page, quote} with "ref" for a limit
     between two pins (BST-SW, VGS) and "follows" for a limit relative to another pin (VIN + 0.3).
     Junction temperature and transient-only rows go to "facts".
  4. Pins come from the row's label. With --pins or --symbol only names on the symbol are kept, and a label token
     that matches no pin is reported. Without them, tokens that look like pin names are kept and every row says so.
  5. Writes the rows with "status": "draft" and a "_draft" block listing every line it could not use and why:
     a number line it could not parse, a unit it does not know, a pin token that matched nothing, a row whose
     symbol pin has no row at all. Nothing is dropped quietly.
The quote of each row is that table line, verbatim from the page text, so `intent_check.py verify` finds it.

`check` is the stricter verify the research asked for: the quote must be on the named page, all of its words must
sit on one table line (same y band, in reading order), and the limit's number must sit under a MAX-type column of
that table when the table has one. It runs on any limits file, hand-read or drafted.
"""
import argparse, html, json, os, re, subprocess, sys

DASH = "\u2013\u2014\u2212\u2010\u2011"
NUM = r"[+\-%s±]?\s?\d+(?:\.\d+)?" % DASH

# ---------------------------------------------------------------- page text and words

_cache = {}

def page_texts(pdf):
    """Pages of `pdftotext -layout`, whitespace-normalised: exactly what intent_check.py verify searches."""
    k = ("t", pdf)
    if k not in _cache:
        out = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout
        _cache[k] = [" ".join(p.split()) for p in out.split("\f")]
    return _cache[k]

def page_words(pdf, page):
    """Words of one page with boxes: list of dicts x0, y0, x1, y1, t."""
    k = ("w", pdf, page)
    if k not in _cache:
        out = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), pdf, "-"],
                             capture_output=True, text=True).stdout
        ws = []
        for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', out):
            x0, y0, x1, y1, t = float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)), html.unescape(m.group(5))
            # some PDFs (Infineon) set spaces as control characters inside one box: split it, sharing the width out
            parts = [q for q in re.split(r"[\x00-\x1f]+", t) if q]
            n = max(1, len(t))
            pos = 0
            for q in parts:
                i = t.index(q, pos); pos = i + len(q)
                ws.append({"x0": x0 + (x1 - x0) * i / n, "y0": y0, "x1": x0 + (x1 - x0) * pos / n, "y1": y1, "t": q})
        _cache[k] = ws
    return _cache[k]

def lines_of(words):
    """Group words into visual lines by vertical overlap; each line sorted left to right."""
    lines = []
    for w in sorted(words, key=lambda w: ((w["y0"] + w["y1"]) / 2, w["x0"])):
        yc, h = (w["y0"] + w["y1"]) / 2, w["y1"] - w["y0"]
        for L in lines[-4:]:
            ov = min(w["y1"], L["y1"]) - max(w["y0"], L["y0"])
            if abs(L["yc"] - yc) < 0.45 * max(h, L["h"]) or (h < 0.85 * L["h"] and ov > 0.4 * h):
                L["w"].append(w); L["y0"] = min(L["y0"], w["y0"]); L["y1"] = max(L["y1"], w["y1"]); L["h"] = max(L["h"], h); break
        else:
            lines.append({"yc": yc, "h": h, "w": [w], "y0": w["y0"], "y1": w["y1"]})
    for L in lines:
        L["w"].sort(key=lambda w: w["x0"])
        L["text"] = " ".join(w["t"] for w in L["w"])
    lines.sort(key=lambda L: L["yc"])
    return lines

def norm(s): return " ".join(s.split())

def quote_for(pdf, page, words):
    """The table line as it stands in the page text (pdftotext -layout), so intent_check.py verify finds it.
    Word boxes split subscripts ('V' 'IN') that the layout text joins ('VIN'): allow an optional space between boxes."""
    toks = [re.escape(w["t"]) for w in words]
    if not toks: return None
    text = page_texts(pdf)[page - 1]
    for k in range(0, max(1, len(toks) - 1)):          # drop leading words until the rest is found as written
        pat = toks[k] + "".join(r"\s?" + t for t in toks[k + 1:])
        m = re.search(pat, text)
        if m: return m.group(0)
    return None

def num(s):
    s = s.replace("±", "").replace(" ", "")
    for d in DASH: s = s.replace(d, "-")
    try: return float(s)
    except ValueError: return None

# ---------------------------------------------------------------- finding the tables

SECTIONS = {"abs_max": r"absolute\s*maximum\s*ratings?|^\W*(\d\s*|table\s*\d+\.?\s*)?maximum\s*ratings?\b|^\W*table\s*\d+\.?\s*voltage characteristics",
            "rec_max": r"recommended\s*operating\s*conditions?|operating\s+conditions|^\W*(\d+(\.\d+)*\s*)?operating\s+ranges?\b"}
HEAD_MAX = {"MAX", "MAX.", "MAXIMUM", "VALUE", "VALUES", "RATING", "RATINGS", "LIMIT", "LIMITS", "MAXIMUM RATINGS", "RANGE"}
HEAD_MIN = {"MIN", "MIN.", "MINIMUM"}
HEAD_NOM = {"NOM", "NOM.", "TYP", "TYP.", "TYPICAL"}
HEAD_UNIT = {"UNIT", "UNITS", "UNIT.", "UNITS."}
END = re.compile(r"^(\(?\d\)\s+[A-Za-z][\w-]*(\s+[A-Za-z,.-]+){4,}|\d+\.\s+[A-Z][a-z]|\d+(\.\d+)+\s|Table\s+\d|Stresses|Note|NOTES?:|\*)|"
                 r"(ESD Ratings|Electrostatic|Thermal (Information|Characteristics|Resistance|Data)|Electrical Characteristics|"
                 r"Handling Ratings|Recommended Operating|Absolute Maximum|Typical Characteristics|Pin Configuration|"
                 r"Submit Document Feedback|Copyright ©|Typical values stated|Dissipation Ratings|THERMAL RESISTANCE|ELECTRICAL CHARACTERISTICS|Specifications\b|Ordering)", re.I)

def header_cols(lines, i):
    """Value columns from the header at lines[i], which may run over three lines (Infineon: 'Values' / 'Parameter
    Symbol Unit' / 'Min. Typ. Max.'). [] if lines[i] does not read as a table header."""
    cols, used = [], []
    for L in lines[i:i + 3]:
        here = []
        for w in L["w"]:
            t = w["t"].upper().strip("()[]:")
            kind = ("max" if t in HEAD_MAX else "min" if t in HEAD_MIN else "nom" if t in HEAD_NOM
                    else "unit" if t in HEAD_UNIT else "max" if re.match(r"^CHANNEL-?\d$|^CH-?\d$", t) else None)
            if kind: here.append({"kind": kind, "x0": w["x0"], "x1": w["x1"], "xc": (w["x0"] + w["x1"]) / 2, "y": L["yc"], "t": t})
        named = re.search(r"\b(PARAMETER|SYMBOL|SYMBOLS|CHARACTERISTICS?|CONDITIONS?|DESCRIPTION|PIN|RATINGS)\b", L["text"], re.I)
        if L is not lines[i] and re.search(r"(^|\s)[+\-\u2013]?\d", L["text"]): break     # a data row, not more header
        if not here and not named: break
        if here and not named and len(here) * 2 < len(L["w"]): break
        cols += here; used.append(L)
        if L is lines[i] and not here and not named: return []
    if not cols or not used or used[0] is not lines[i]: return []
    if any(c["kind"] in ("min", "nom") for c in cols):        # 'Values' over Min/Typ/Max is a group title, not a column
        cols = [c for c in cols if c["t"] not in ("VALUE", "VALUES") or c["kind"] != "max"]
    cols.sort(key=lambda c: c["xc"])
    out = []
    for c in cols:                                            # 'Maximum Ratings' written as two words: one column
        if out and c["kind"] == out[-1]["kind"] == "max" and c["x0"] - out[-1]["x1"] < 8:
            out[-1]["x1"] = c["x1"]; out[-1]["xc"] = (out[-1]["x0"] + c["x1"]) / 2
        else: out.append(c)
    out[0]["nlines"] = len(used)
    return out

def find_tables(pdf):
    """[(section, page, header line index, cols, row lines)] for every rating table found."""
    texts = page_texts(pdf); found = []
    for kind, pat in SECTIONS.items():
        for p in range(1, len(texts) + 1):
            if not re.search(pat.replace("^\\W*", "").replace("^", ""), re.sub(r"[\x00-\x1f]", " ", texts[p - 1]), re.I): continue
            lines = lines_of(page_words(pdf, p))
            for i, L in enumerate(lines):
                if not re.search(pat, L["text"], re.I): continue
                if re.search(r"\.{5,}|…", L["text"]) or len(L["w"]) > 14: continue        # contents line or prose
                if kind == "rec_max" and re.search(r"absolute", L["text"], re.I): continue
                if re.match(r"^[•\-\u2022\u2013]", L["text"]) or re.search(r"\b(updated|added|modified|changed|deleted|see)\b", L["text"], re.I): continue
                if re.match(r"^[a-z]", L["text"]) or re.search(r"[a-z]{2}\.\s+[A-Z][a-z]*\s+\S+\s+\S+", L["text"]): continue   # mid-sentence, or a sentence after it
                if re.search(r"\b(may|exposure|stresses|beyond|implied|extended periods)\b|[\u2015\u2016\u201c\u201d\"]", L["text"], re.I): continue   # a sentence quoting the heading
                cols = []
                for j in range(i + 1, min(i + 6, len(lines))):
                    if re.search(pat, lines[j]["text"], re.I): cols = []; break      # another heading: this one has no table
                    cols = header_cols(lines, j)
                    if any(c["kind"] in ("max", "min") for c in cols): break
                if not any(c["kind"] in ("max", "min") for c in cols): continue
                k = j + cols[0].get("nlines", 1)
                rows, pg = [], p
                while True:
                    while k < len(lines):
                        if END.search(lines[k]["text"]) and not re.search(r"\(continued\)", lines[k]["text"], re.I): break
                        rows.append((pg, lines[k])); k += 1
                    if k < len(lines) or pg >= len(texts): break
                    # ran off the page: follow a "(continued)" table, or a table that simply goes on
                    nxt = lines_of(page_words(pdf, pg + 1)); hdr = None
                    for jj, LL in enumerate(nxt[:25]):
                        if any(c["kind"] == "max" for c in header_cols(nxt, jj)): hdr = jj; break
                    same = hdr is not None and hdr <= 3 and (lambda hc: [c["kind"] for c in hc] == [c["kind"] for c in cols] and
                            all(abs(a["xc"] - b["xc"]) < 12 for a, b in zip(hc, cols)))(header_cols(nxt, hdr))   # repeated header
                    if hdr is None or not (same or re.search(r"continued|" + pat, " ".join(x["text"] for x in nxt[:hdr + 1]), re.I)): break
                    pg += 1; lines = nxt; k = hdr + 1 + (hdr + 1 < len(nxt) and bool(header_cols(nxt, hdr + 1)) and
                                                        all(re.match(r"(?i)^(min|max|typ|nom)\.?$", w["t"]) for w in nxt[hdr + 1]["w"]))
                if any(f["page"] == p and f["section"] == kind and f.get("hdr") == j for f in found): continue
                if not rows: continue
                found.append({"section": kind, "page": p, "cols": cols, "rows": rows, "heading": L["text"], "hdr": j})
    return found

# ---------------------------------------------------------------- reading rows

VOLT_UNITS = {"V": 1, "MV": 1e-3, "KV": 1e3, "VDC": 1, "V(DC)": 1}

def split_line(line, cols):
    """Label words, and value words per column (by nearest column centre), for one table line."""
    vcols = [c for c in cols if c["kind"] in ("min", "nom", "max", "unit")]
    first = min(c["x0"] for c in vcols)
    left = first - 22
    label, vals = [], {id(c): [] for c in vcols}
    ws = line["w"]
    unitc = [c for c in vcols if c["kind"] == "unit"]
    right = max(c["x1"] for c in vcols) + (12 if unitc and unitc[-1] is vcols[-1] else 40)
    # a long label runs into the first value column ('External voltage on VBAT pin  -0.3'): words before the line's
    # first number stay in the label
    firstnum = next((k for k, w in enumerate(ws) if re.match(r"^[+\-%s±]?\d" % DASH, w["t"]) or w["t"] in ("-", "–", "—")
                     or re.match(r"^[+\-%s]$" % DASH, ws[k + 1]["t"] if k + 1 < len(ws) else "")), len(ws))
    sym = set()                                          # 'Collector-Emitter Voltage  V CEO  300': a symbol column
    for k in range(min(firstnum, len(ws))):              # the header did not name, read as part of the label
        t = ws[k]["t"]; t2 = t + ws[k + 1]["t"] if k + 1 < firstnum else ""
        if t2.upper() in FET and t == "V": sym |= {k, k + 1}
        elif t.upper() in FET: sym.add(k)
    for k, w in enumerate(ws):
        xc = (w["x0"] + w["x1"]) / 2
        if k in sym: label.append(w); continue
        if w["x0"] > right: continue                          # a test-condition column right of UNIT
        if w["t"] in ("-", "–", "—") and xc >= first - 5: continue      # empty-cell dash
        nxt = ws[k + 1]["t"] if k + 1 < len(ws) else ""
        if w["x1"] >= left and re.match(r"^[A-Z][A-Za-z0-9_]*$", w["t"]) and re.match(r"^[+%s-]$|^[+%s-]\d" % (DASH, DASH), nxt):
            c = min(vcols, key=lambda c: abs(c["xc"] - ws[min(k + 2, len(ws) - 1)]["x0"]))
            vals[id(c)].append(w); continue
        if k < firstnum < len(ws) and label and label[-1] is ws[k - 1] and w["x0"] - ws[k - 1]["x1"] < 6:
            label.append(w); continue                     # same run of text as the label word before it
        numeric = re.match(r"^[+\-%s±]?\d|^to$|^[+\-%s]$|^[,;]$|^[A-Za-z]{1,6}\d?$" % (DASH, DASH), w["t"])
        if w["x1"] < left or (xc < first and not re.match(r"^[+\-%s±]?\d" % DASH, w["t"])):
            label.append(w); continue
        c = min(vcols, key=lambda c: abs(c["xc"] - xc) if not (c["x0"] - 2 <= xc <= c["x1"] + 2) else -1)
        vals[id(c)].append(w)
    return label, [(c, vals[id(c)]) for c in vcols]

def parse_value(ws):
    """Words in one value cell -> (lo, hi, follows) . 'VIN + 0.3' -> (None, 0.3, 'VIN'); '±12' -> (-12, 12, None)."""
    s = " ".join(w["t"] for w in ws)
    s = re.sub(r"\((\d|[a-z])\)|(?<=\d)\s?[a-e](?:,\s?[a-e])*$|\b[a-e](,\s?[a-e])*$", "", s).strip()   # footnote marks
    for d in DASH: s = s.replace(d, "-")
    s = re.sub(r",?\s*or$", "", s).strip()
    s = re.sub(r"^([A-Za-z]+)\s+([A-Za-z0-9_]+)\s*\+", r"\1\2 +", s)         # 'V IN + 0.3': subscript as its own box
    if not s: return None
    m = re.search(r"\bmax\.?\s*(\d+(?:\.\d+)?)$", s)
    if m and re.match(r"^[A-Za-z]", s): return (None, float(m.group(1)), None)
    m = re.match(r"^([A-Za-z][A-Za-z0-9_]*)\s*\+\s*(\d+(?:\.\d+)?)$", s)
    if m: return (None, float(m.group(2)), m.group(1))
    m = re.match(r"^([+-]?\s?\d+(?:\.\d+)?)\s?V?\s+to\s+([A-Za-z][A-Za-z0-9_]*)\s*\+\s*(\d+(?:\.\d+)?)\s?V?$", s)   # Winbond '-0.6 to VCC+0.4'
    if m: return (num(m.group(1)), float(m.group(3)), m.group(2))
    m = re.match(r"^([A-Z][A-Z0-9_]{1,7})$", s)
    if m and not re.match(r"^(MIN|MAX|TYP|NOM|UNIT|V|MV|KV|A|MA|W|NA|SEE|N/?A)$", s): return (None, 0.0, m.group(1))   # DRV8701 CPL: 'VM'
    m = re.match(r"^±\s?(\d+(?:\.\d+)?)$", s)
    if m: return (-float(m.group(1)), float(m.group(1)), None)
    m = re.match(r"^([+-]?\s?\d+(?:\.\d+)?)\s*(?:to|~|\.\.)\s*([+-]?\s?\d+(?:\.\d+)?)$", s)
    if m: return (num(m.group(1)), num(m.group(2)), None)
    m = re.match(r"^([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)$", s)            # Vishay "+20, -16"
    if m: a, b = num(m.group(1)), num(m.group(2)); return (min(a, b), max(a, b), None)
    m = re.match(r"^([+-]?\s?\d+(?:\.\d+)?)$", s)
    if m: return (num(m.group(1)), num(m.group(1)), None)
    return ("?", s, None)

def merge_subscripts(ws):
    """'V' + 'IN' set as a subscript are two boxes with no gap: one token for parsing (the quote comes from the page text)."""
    out = []
    for w in ws:
        p = out[-1] if out else None
        if p and 0 <= w["x0"] - p["x1"] < 0.9 and abs((w["y1"] - w["y0"]) - (p["y1"] - p["y0"])) > 0.5 \
                and not re.match(r"^[\d.,]+$", p["t"] + w["t"]):
            out[-1] = dict(p, x1=w["x1"], t=p["t"] + w["t"])
        else: out.append(dict(w))
    return out

def read_table(t):
    """Rows of a table: dicts with page, line, label (the row's own words), group (the parameter name), vals, unit."""
    out, lab_lines, unit_lines, cont = [], [], [], []
    cols = t["cols"]
    if not cols: return out
    parsed = []
    for pg, L in t["rows"]:
        L = dict(L, w=merge_subscripts(L["w"]))
        label, cells = split_line(L, cols)
        unit = next((" ".join(w["t"] for w in ws) for c, ws in cells if c["kind"] == "unit" and ws), None)
        vals = {}
        for c, ws in cells:
            if c["kind"] == "unit" or not ws: continue
            v = parse_value(ws)
            if v: vals.setdefault(c["kind"], []).append(v)
        parsed.append((pg, L, label, vals, unit))
        if unit and not re.match(r"(?i)^units?$", unit): unit_lines.append((pg, L["yc"], unit, bool(vals)))
    # label sub-columns: the table's left edge holds the parameter name ("Input voltage"), often centred on its
    # group of rows; the pin or symbol column starts further right. Its x is the most common start of a label word
    # that is not at the left edge.
    xs = [w["x0"] for _, _, lab, _, _ in parsed for w in lab]
    left = min(xs, default=0)
    starts = sorted(round(w["x0"]) for _, _, lab, v, _ in parsed if v for w in lab if w["x0"] > left + 15)
    pincol = None
    if starts:
        from collections import Counter
        c = Counter(s // 4 for s in starts).most_common()
        top = [k for k, n in c if n >= max(2, c[0][1] // 2)]
        pincol = min(top) * 4 - 2 if top else None
    for pg, L, label, vals, unit in parsed:
        g = [w for w in label if pincol is None or w["x0"] < pincol]
        o = [w for w in label if pincol is not None and w["x0"] >= pincol]
        if pincol is None: g, o = [], label
        if g: lab_lines.append((pg, L["yc"], " ".join(w["t"] for w in g)))
        if not vals:
            if o and re.search(r"[A-Z]{2}", " ".join(w["t"] for w in o)): cont.append((pg, L, " ".join(w["t"] for w in o)))
            continue
        out.append({"page": pg, "yc": L["yc"], "line": L["text"], "label": " ".join(w["t"] for w in o),
                    "own_group": " ".join(w["t"] for w in g), "vals": vals, "unit": unit, "words": L["w"]})
    def nearest(lst, r):
        same = [u for u in lst if u[0] == r["page"]]
        return min(same, key=lambda u: (abs(u[1] - r["yc"]), u[1] > r["yc"]))[2] if same else None
    # a pin list that wraps onto lines above or below its value row (TI centres the values on the cell):
    # a label-only line goes to the nearest value row whose own label is empty or ends in a comma
    for pg, L, text in cont:
        near = [r for r in out if r["page"] == pg and abs(r["yc"] - L["yc"]) < 2.2 * L["h"]]
        if not near: continue
        r = min(near, key=lambda r: abs(r["yc"] - L["yc"]))
        if r["label"] == "" or r["label"].rstrip().endswith(",") or r.get("more"):
            r.setdefault("more", []).append((L["yc"], text))
    for r in out:
        if r.get("more"):
            parts = sorted(r["more"] + [(r["yc"], r["label"])])
            r["label"] = " ".join(t for _, t in parts if t)
            r["label_lines"] = [t for _, t in parts if t]
    # a value that wraps (BQ40Z50 'VC3 + 8.5, or' / 'VSS + 30'): a value-only line joins the labelled row just above
    lone = [r for r in out if not r["label"] and not r["own_group"]]
    keep = [r for r in out if r not in lone]
    for r in lone:
        near = [k for k in keep if k["page"] == r["page"] and abs(k["yc"] - r["yc"]) < 25
                and not (r["unit"] and k["unit"] and r["unit"] != k["unit"])]    # '-40 125 °C' is not a wrapped volt value
        if not near: keep.append(r); continue
        k = min(near, key=lambda k: abs(k["yc"] - r["yc"]))
        for kk, v in r["vals"].items(): k["vals"].setdefault(kk, []).extend(v)
        k["wrapped"] = True
    out = sorted(keep, key=lambda r: (r["page"], r["yc"]))
    for r in out:
        r["group"] = r["own_group"] or nearest(lab_lines, r) or ""
        if not r["label"]: r["label"], r["group"] = r["group"], ""
        if not r["unit"]:                                # a unit alone on its line (centred on a group) lends first;
            lone_u = [u for u in unit_lines if u[0] == r["page"] and not u[3]]   # a row's own unit only if none
            r["unit_guess"] = nearest(lone_u or unit_lines, r)
    return out

# ---------------------------------------------------------------- rows -> limits schema

GROUNDS = {"GND", "VSS", "AVSS", "DVSS", "VSSA", "GNDA", "GNDD", "AGND", "PGND", "DGND", "GROUND", "SGND", "EP", "PAD", "PowerPAD", "THERMAL PAD"}
FET = {"VDS": ("D", None), "VDSS": ("D", None), "VGS": ("G", "S"), "VGSS": ("G", "S"), "VCE": ("C", None),
       "VCEO": ("C", None), "VCBO": ("C", None), "VCB": ("C", None), "VCES": ("C", None), "VEBO": ("B", "E"), "VEB": ("B", "E"), "VR": ("K", None),
       "VRRM": ("K", None), "VRWM": ("K", None), "VDGR": ("D", None)}

def clean(t):
    t = re.sub(r"\(\d\)|\(\w\)$", "", t)
    return t.strip(" ,;:.")

STOP = re.compile(r"^(input|output|supply|voltage|voltages|range|all|other|any|on|at|pin|pins|with|respect|to|of|and|or|the|"
                  r"for|from|max|min|dc|ac|ns|us|transient|pulse|continuous|differential|common|mode|signal|"
                  r"operating|recommended|absolute|maximum|power|level|digital|analog|i/o|io)$", re.I)

def label_pins(label, group, pins):
    """Pins named in a row label -> [(pin, ref, cond)], plus tokens that look like pins but are not on the symbol.
    'BTST1, HIDRV1 with respect to SW1' -> BTST1 ref SW1, HIDRV1 ref SW1; 'IN pin to GND pin' -> IN;
    'Drain-Source Voltage VDS' -> D; 'VDD-VSS' -> VDD. pins: the symbol's pin names, or None."""
    known = {p.upper(): p for p in pins} if pins else None
    if known is not None:
        for p in pins:                                   # 'PRES/SHUTDN' on the symbol: 'PRES' or 'SHUTDN' in the table
            for part in p.split("/"):
                known.setdefault(part.upper(), p)
    def expand(t):
        """'GPIOx' -> GPIO0..GPIO11 of the symbol; 'V4V3' -> ('V4', 'V3')."""
        if known is None: return None
        m = re.match(r"^([A-Za-z_]+\d*?)[xn]$", t)
        if m and t[-1] in "xn" and not t.upper() in known:
            pre = m.group(1).upper()
            hit = sorted({v for k, v in known.items() if re.match(re.escape(pre) + r"\d+$", k)})
            if hit: return [(h, None) for h in hit]
        for i in range(1, len(t)):
            a, b = t[:i].upper(), t[i:].upper()
            if a in known and b in known: return [(known[a], known[b])]
        return None
    def is_pin(t):
        if known is not None: return t.upper() in known
        return bool(re.match(r"^[A-Z][A-Z0-9_]{0,11}$", t)) and not STOP.match(t)
    def canon(t): return known[t.upper()] if known is not None else t
    got, unknown = [], []
    for text in ([label, group] if label else [group]):
        if not text: continue
        def vjoin(m):                                    # 'V IN' (subscript box) -> 'VIN' when that is a FET symbol or a pin
            j = ("V" + m.group(1)).upper().strip("(")
            if j in FET or (known is not None and j in known and m.group(1).upper().strip("(") not in known): return "V" + m.group(1)
            return m.group(0)
        text = re.sub(r"\bV\s+([A-Z]{1,4}[A-Z(]*)", vjoin, text)
        for d in DASH: text = text.replace(d, "-")
        text = re.sub(r"\(\d\)|\(\w\)(?=\s|$)", " ", text)
        cond = None
        m = re.search(r"\s+((?:less than|shorter than|<)\s*\d+\s*[nuµ]s\s+transients?.*)$", text, re.I)
        if m: cond = m.group(1); text = text[:m.start()]
        m = re.search(r"(?:,\s*|\()\s*(DC|transient[^)]*|\d+\s*ns transient|pulse[^)]*|<[^)]*)\)?$", text, re.I)
        if m: cond = (cond + "; " if cond else "") + m.group(1); text = text[:m.start()]
        ref = None
        m = re.search(r"\s(?:with respect to|relative to|referred to|to)\s+(\S+?)(?:\s+pins?)?\s*$", text, re.I)
        if m and not re.match(r"^\d", m.group(1)): ref = m.group(1).strip(",."); text = text[:m.start()]
        for part in re.split(r",|;|\bor\b|\band\b", text):
            for tok in part.split():
                tok = tok.strip(",.:()")
                if not tok: continue
                a, r2 = tok, ref
                mm = re.match(r"^([A-Za-z][\w/]*)-([A-Za-z][\w]*)$", tok)
                if mm and not is_pin(tok):
                    a, r2 = mm.group(1), mm.group(2)
                    if "SOURCE" in tok.upper() or "DRAIN" in tok.upper() or "GATE" in tok.upper(): continue
                fet = FET.get(a.upper().replace("(", "").replace(")", ""))
                if fet and (known is None or not is_pin(a)):
                    a, r2 = fet[0], r2 or fet[1]
                    if known is not None and a.upper() not in known: unknown.append(f"{tok} (as {a})"); continue
                if r2 and r2.upper() in GROUNDS: r2 = None
                cands = [a] if is_pin(a) else [x for x in a.split("/") if is_pin(x)]
                if not cands and known is not None:
                    alias = {"VIN": "VI", "VOUT": "VO", "VI": "VIN", "VO": "VOUT"}.get(a.upper())
                    if alias and is_pin(alias): cands = [alias]          # Diodes Inc. symbols name the pins VI and VO
                    elif len(a) > 2 and a[0] in "n~/" and is_pin(a[1:]): cands = [a[1:]]   # 'nSLEEP' on a symbol pin SLEEP
                if not cands and known is not None and len(a) > 2 and a[:1] in "Vv" and is_pin(a[1:]) \
                        and text.split() and text.split()[0].strip(",.:()") == tok:
                    cands = [a[1:]]                      # 'VEN Enable input voltage' on a symbol whose pin is EN
                ex = None if cands else expand(a)
                if ex:
                    for pn, rf in ex:
                        rr = rf or r2
                        got.append((pn, None if (rr and rr.upper() in GROUNDS) else rr, cond))
                    continue
                if not cands:
                    if known is not None and re.match(r"^[A-Z][A-Z0-9_]{1,11}$", a) and not STOP.match(a) \
                            and not re.match(r"^V[A-Z]", a): unknown.append(a)
                    continue
                for c in cands: got.append((canon(c), canon(r2) if r2 and is_pin(r2) else r2, cond))
        if got: break
    seen, out = set(), []
    for g in got:
        if g not in seen: seen.add(g); out.append(g)
    return out, sorted(set(unknown))

def is_voltage(r):
    """(is a voltage row, scale to volts, unsure). Evidence in order: the row's own unit; its own label; its own
    parameter-name cell; then the unit and parameter name borrowed from neighbouring rows (written once per group,
    often centred on it). When the borrowed ones disagree, a small negative MIN (-0.3 V style) decides, flagged unsure."""
    own = (r["unit"] or "").upper().replace(" ", "")
    guess = (r.get("unit_guess") or "").upper().replace(" ", "")
    V = r"voltage|\bpin to \w+ pin|with respect to|power[- ]supply|\bsupply\b"
    O = r"current|temperature|power(?![- ]supply)|energy|dissipation|frequency|capacitance|resistance|esd|electrostatic|time\b|slew|charge|soldering|sink|source"
    if own: return ((True, VOLT_UNITS[own], False) if own in VOLT_UNITS else (False, None, False))
    lab, og, bg = r["label"].lower(), r.get("own_group", "").lower(), r["group"].lower()
    if re.search(V, lab) or re.match(r"^V[A-Z]", r["label"]): return True, VOLT_UNITS.get(guess, 1.0), False
    if re.search(O, lab): return False, None, False
    if og:
        if re.search(V, og) or re.match(r"^v[a-z]", og): return True, VOLT_UNITS.get(guess, 1.0), False
        if re.search(O, og): return False, None, False
    gv, go = bool(re.search(V, bg)), bool(re.search(O, bg))
    uv, uo = guess in VOLT_UNITS, bool(guess) and guess not in VOLT_UNITS
    if (gv or uv) and not (go or uo): return True, VOLT_UNITS.get(guess, 1.0), False
    mins_ = [v[0] for v in r["vals"].get("min", []) if isinstance(v[0], float)]
    if (go or uo) and not (gv or uv) and not (mins_ and -2.5 <= min(mins_) < 0): return False, None, False
    mins = [v[0] for v in r["vals"].get("min", []) if isinstance(v[0], float)]
    pinlike = bool(re.match(r"^[A-Z][A-Z0-9_/]*((,\s*| to )[A-Z][A-Z0-9_/]*)*$", r["label"].strip()))
    if (gv or uv or pinlike) and mins and -2.5 <= min(mins) < 0: return True, VOLT_UNITS.get(guess, 1.0), True
    return False, None, False

def draft(pdf, part, pins=None):
    tables = find_tables(pdf)
    L = {"part": part, "pdf": os.path.basename(pdf), "status": "draft"}
    notes, rows_by, classrows = [], {"abs_max": {}, "rec_max": {}}, []
    facts = {}
    for t in tables:
        sec = t["section"]
        if not any(c["kind"] == "max" for c in t["cols"]) and sec == "abs_max":
            notes.append(f"p.{t['page']} {sec}: header has no MAX column ({t['heading']!r}); MIN-only tables are not read")
        for r in read_table(t):
            quote = quote_for(pdf, r["page"], r["words"]) or norm(r["line"])
            lab = (r["group"] + " " + r["label"]).lower()
            hi = [v for k in ("max",) for v in r["vals"].get(k, [])]
            if not hi:
                if sec == "abs_max" and r["vals"].get("min"): notes.append(f"p.{r['page']} {sec}: only a MIN value: {quote!r}")
                continue
            bad = [v for v in hi if v[0] == "?"]
            if bad:
                notes.append(f"p.{r['page']} {sec}: value not parsed ({bad[0][1]!r}): {quote!r}"); continue
            if re.search(r"junction temperature|operating temperature|\bTJ\b", lab, re.I) and sec == "abs_max":
                tj = min(v[1] for v in hi)
                if any(n is not None and abs(abs(n) - tj) < 1e-6 for n in (num(x) for x in re.findall(NUM, quote))):
                    facts.setdefault("TJ_MAX", {"value": tj, "unit": "C", "page": r["page"], "quote": quote})
                else: notes.append(f"p.{r['page']} {sec}: junction temperature {tj:g} C is not on its quoted line, not kept: {quote!r}")
                continue
            ok, scale, unsure = is_voltage(r)
            if not ok:
                continue
            if re.search(r"\bV\s?(IL|IH|OL|OH|IT[+-]?|HYS|ID|IC|CM|OD)\b|low-level|high-level|threshold|hysteresis|"
                         r"differential|common-mode|^figure\b", lab, re.I):
                notes.append(f"p.{r['page']} {sec}: a logic level, threshold or differential row, not a pin limit; not kept: {quote!r}")
                continue
            if r.get("wrapped"): notes.append(f"p.{r['page']} {sec}: the value wraps onto another line, so the quote cannot hold it; "
                                              f"read by hand: {quote!r}")
            if unsure: notes.append(f"p.{r['page']} {sec}: read as a voltage row on weak evidence (its unit and parameter name "
                                    f"are written on other rows and disagree): {quote!r}")
            if not r["unit"] and not r.get("unit_guess"):
                notes.append(f"p.{r['page']} {sec}: no unit on the row or its group, read as V: {quote!r}")
            CLASS = r"any (other |digital |i/o |input |logic )?pins?|all other pins|other pins|input or output|i/o pins?|\bVIO\b|voltage at (any )?(io|i/o)\b|\bV ?PIN\b"
            prs, unknown = label_pins(r["label"], r["group"], pins)
            if pins is not None and re.search(CLASS, r["label"], re.I) and not label_pins(r["label"], "", pins)[0]:
                classrows.append((sec, r, quote, hi)); continue
            for u in unknown: notes.append(f"p.{r['page']} {sec}: label token {u!r} is not a pin of the symbol: {quote!r}")
            if not prs and pins is not None and re.search(CLASS, r["group"] + " " + r["label"], re.I):
                classrows.append((sec, r, quote, hi)); continue
            if not prs and pins is not None and not re.search(r"\bT[A-Z]?\s?=|°C", r["label"]):
                notes.append(f"p.{r['page']} {sec}: no pin in the label: {quote!r}")
            if not prs: continue
            for v in hi:
                for pin, ref, cond in prs:
                    val = round(v[1] * scale, 6)
                    row = {"pins": [pin], "max_v": val, "page": r["page"], "quote": quote, "status": "draft", "_np": len(prs)}
                    fol = v[2]
                    if fol and pins is not None and fol not in pins and fol[:1] == "V" and fol[1:] in pins: fol = fol[1:]   # 'VVSS' = voltage on VSS
                    if fol and fol[:1] == "V" and fol[1:].upper() in GROUNDS: fol = fol[1:]
                    if fol and fol.upper() in GROUNDS: fol = None
                    if fol: row["follows"] = fol
                    if ref: row["ref"] = ref
                    if cond and re.search(r"transient|pulse|<", cond, re.I):
                        facts.setdefault(f"{pin}_TRANSIENT_MAX", {"value": val, "unit": f"V ({cond})", "page": r["page"], "quote": quote})
                        continue
                    if pins is None: row["pins_from"] = "label, no symbol given"
                    rows_by[sec].setdefault(pin, []).append(row)
    # class rows ("Voltage on any digital pin", "VIO input or output range"): the symbol pins no other row of the
    # section names, less grounds and supplies already covered elsewhere, get the row, marked for checking
    for sec, r, quote, hi in classrows:
        named = {p for sec2 in rows_by.values() for p in sec2}
        rest = [p for p in pins if p not in named and p.upper() not in GROUNDS and p.upper() not in ("NC", "DNC", "N/C")
                and not re.match(r"^(ANT|RF)", p.upper())                 # RF pins: their limit is a power level, not volts
                and not re.search(r"VDD|VCC|VREG|VBAT|^VIN|VOUT|VSS|^VBUS", p.upper())]   # supplies: not an I/O pin
        plain = [v for v in hi if not v[2]]
        rel = [v for v in hi if v[2] and (pins is None or v[2] in pins)]     # 'IOVDD + 0.5' on a symbol with IOVDD
        if not rest or not (plain or rel): continue
        val = min(v[1] for v in (plain or rel))
        fol = None if plain else rel[0][2]
        for p in rest:
            if fol and p == fol: continue
            row = {"pins": [p], "max_v": val, "page": r["page"], "quote": quote, "status": "draft",
                   "pins_from": "class row: every symbol pin no other row names; check the list"}
            if fol: row["follows"] = fol
            rows_by[sec].setdefault(p, []).append(row)
        notes.append(f"p.{r['page']} {sec}: class row given to {len(rest)} pins by elimination ({', '.join(rest[:12])}"
                     f"{' ...' if len(rest) > 12 else ''}): {quote!r}")
    out = {}
    for sec, by in rows_by.items():
        rows = []
        for pin, cands in by.items():
            # one row per pin (intent_check keys rows by pin): plain limit first, then a two-pin limit, then a relative one;
            # among plain ones the lowest (several rows for one pin, or per-channel columns)
            plain = [c for c in cands if not c.get("ref") and not c.get("follows")]
            # rec_max: several plain rows for one pin are usually operating modes (unipolar or split supply, clock
            # speed), so the highest is kept and promote sends the row to check; abs_max keeps the lowest
            best = max if sec == "rec_max" and all(c.get("_np") == 1 for c in plain) else min
            pick = best(plain, key=lambda c: c["max_v"]) if plain else (
                min([c for c in cands if c.get("ref")], key=lambda c: c["max_v"]) if any(c.get("ref") for c in cands)
                else min(cands, key=lambda c: c["max_v"]))
            if len({(c["max_v"], c.get("ref"), c.get("follows")) for c in cands}) > 1:
                pick = dict(pick); pick["also"] = sorted({f"{c['max_v']:g}" + (f" ref {c['ref']}" if c.get("ref") else "")
                                                          + (f" follows {c['follows']}" if c.get("follows") else "") for c in cands})
            pick = dict(pick); pick.pop("_np", None)
            rows.append(pick)
        # merge pins that share one quote and value, as the hand files do
        merged = {}
        for r in rows:
            k = (r["max_v"], r.get("ref"), r.get("follows"), r["page"], r["quote"])
            if k in merged: merged[k]["pins"] += r["pins"]
            else: merged[k] = r
        if merged: out[sec] = list(merged.values())
    L.update(out)
    if facts: L["facts"] = facts
    if pins:
        have = {p for sec in out.values() for r in sec for p in r["pins"]}
        miss = [p for p in pins if p not in have and p.upper() not in GROUNDS and p.upper() not in ("NC", "DNC", "N/C")]
        if miss: notes.append(f"symbol pins with no row in any table (add a no_limit row or read by hand): {', '.join(miss)}")
    if not tables: notes.append("no rating table found: read this part by hand")
    L["_draft"] = {"tool": "tools/datasheet/ds_limits.py", "tables": [f"p.{t['page']} {t['section']}: {t['heading']}" for t in tables],
                   "notes": notes}
    return L

# ---------------------------------------------------------------- strict row check

def check_row(pdf, row, value):
    """'ok' or the reason the quote fails the row-level check."""
    texts = page_texts(pdf)
    p = row.get("page")
    if not p or p > len(texts): return "page out of range"
    q = norm(row["quote"])
    if q not in texts[p - 1]: return "quote not on the page"
    # match on the text with spaces removed, so subscripts set as separate boxes ('V' 'IN') still line up
    lines = lines_of(page_words(pdf, p))
    toks = [(i, w) for i, L in enumerate(lines) for w in merge_subscripts(L["w"])]
    flat, owner = "", []
    for k, (i, w) in enumerate(toks):
        flat += w["t"]; owner += [k] * len(w["t"])
    target = q.replace(" ", "")
    best, pos = None, flat.find(target)
    while pos >= 0:
        seg = [toks[k] for k in sorted(set(owner[pos:pos + len(target)]))]
        if best is None or len({i for i, _ in seg}) < len({i for i, _ in best}): best = seg
        if len({i for i, _ in seg}) == 1: break
        pos = flat.find(target, pos + 1)
    if best is None: return "quote words not found in the page's word boxes (text out of reading order)"
    if len({i for i, _ in best}) > 1:
        ys = [lines[i]["yc"] for i, _ in best]
        if max(ys) - min(ys) > 1.2 * max(lines[i]["h"] for i, _ in best): return "quote spans more than one table line"
    li = best[0][0]
    vals = value if isinstance(value, list) else [value]
    nums = [(num(re.sub(r"\(\d\)$", "", w["t"])), w) for _, w in best]
    hits = [w for v in vals for n, w in nums if n is not None and abs(abs(n) - abs(v)) < 1e-9]
    if not hits: return f"value {vals} is not a number in the quote"
    # column test: is there a header above with a MAX column, and does the value sit under it?
    for j in range(li - 1, max(-1, li - 40), -1):
        cols = header_cols(lines, j)
        if any(c["kind"] == "max" for c in cols) and len(cols) >= 2:
            maxc = [c for c in cols if c["kind"] == "max"]; others = [c for c in cols if c["kind"] != "max"]
            for w in hits:
                xc = (w["x0"] + w["x1"]) / 2
                dm = min(abs(c["xc"] - xc) for c in maxc); do = min((abs(c["xc"] - xc) for c in others), default=1e9)
                if dm <= do: return "ok"
            return "value sits under a MIN/NOM/UNIT column, not MAX"
    return "ok (no MAX header found above to test the column)"

def check(limits, pdf):
    res = []
    for sec in ("abs_max", "rec_max", "tested_max", "ceiling"):
        for r in limits.get(sec, []):
            res.append((sec, ",".join(r["pins"]), check_row(pdf, r, r["max_v"]) if "quote" in r else "no quote"))
    for k, f in limits.get("facts", {}).items():
        if "quote" in f and isinstance(f.get("value"), (int, float)):
            res.append(("facts", k, check_row(pdf, f, f["value"])))
    return res

# ---------------------------------------------------------------- compare a draft with a hand-read file

def compare(d, h):
    """Per (section, pin): hand value vs draft value. Returns rows and counts."""
    def idx(L, sec):
        o = {}
        for r in L.get(sec, []):
            for p in r["pins"]: o[p] = r
        return o
    out = []
    for sec in ("abs_max", "rec_max"):
        hd, dd = idx(h, sec), idx(d, sec)
        for p in sorted(set(hd) | set(dd)):
            a, b = hd.get(p), dd.get(p)
            if a and b:
                same = abs(a["max_v"] - b["max_v"]) < 1e-6 and (a.get("follows") == b.get("follows"))
                v = "match" if same else "differ"
            else: v = "hand only" if a else "draft only"
            out.append((sec, p, a and fmt(a), b and fmt(b), v, (b or a)["page"]))
    return out

def fmt(r):
    return f"{r['max_v']:g}" + (f" ref {r['ref']}" if r.get("ref") else "") + (f" follows {r['follows']}" if r.get("follows") else "")

def camelot_rows(pdf, page):
    """Table cells of a page read by camelot (lattice, then stream): an independent parser for a second read.
    [] if camelot is not installed."""
    k = ("c", pdf, page)
    if k in _cache: return _cache[k]
    try:
        import camelot, warnings
        warnings.filterwarnings("ignore")
    except ImportError:
        _cache[k] = None; return None
    rows = []
    for flavor in ("lattice", "stream"):
        try: tables = camelot.read_pdf(pdf, pages=str(page), flavor=flavor)
        except Exception: continue
        for t in tables:
            for r in t.df.values.tolist(): rows.append([" ".join(str(c).split()) for c in r])
        if rows: break
    _cache[k] = rows
    return rows

def camelot_agrees(pdf, row):
    """Find camelot's row for this limit by the words of its quote; 'agree' if that row holds the value, 'disagree'
    if a row sharing at least two words with the quote does not, None if camelot is absent or no row fits."""
    rows = camelot_rows(pdf, row["page"])
    if not rows: return None
    words = {w.strip(",.()").upper() for w in row["quote"].split()}
    words = {w for w in words if re.match(r"^[A-Z][A-Z0-9_/]+$", w) and w not in ("V", "MV", "KV", "MIN", "MAX")}
    if not words: return None
    best, score = None, 0
    for r in rows:
        toks = {w.strip(",.()").upper() for c in r for w in c.split()}
        sc = len(words & toks)
        if sc > score: best, score = r, sc
    if not best: return None
    nums = [num(x) for c in best for x in re.findall(NUM, c)]
    if any(n is not None and abs(abs(n) - row["max_v"]) < 1e-6 for n in nums): return "agree"
    return "disagree" if score >= min(2, len(words)) else None

PACKET = """# Second read of {part}: rating tables

You are the second, independent reader of a datasheet's rating tables. A table parser has already read them; you do
not see its answer. Read the page text below and write every voltage limit that applies to a pin.

Rules
- One row per pin per table. "abs_max" rows come from Absolute Maximum Ratings, "rec_max" rows from Recommended
  Operating Conditions. Take the MAX column (the highest allowed voltage), never MIN or typical.
- pins: pin names exactly as the symbol has them: {pins}. A row that names a class ("any digital pin") gets
  every pin it covers. Leave out pins the tables do not cover.
- A limit between two pins (BST to SW, a FET's VGS) has "ref": the other pin. A limit written relative to another
  pin ("VIN + 0.3") has "follows": that pin, and max_v is the offset (0.3). A limit to ground has neither.
- page: the page number given in the header above the text. quote: copy the table line that holds the value,
  character for character as it appears below (it is checked by a program against the page text, so do not
  retype, reorder or tidy it), and it must contain the number.
- Do not guess. A row you cannot read cleanly goes in "unsure" with a sentence on why.

Answer with JSON only:
{{"rows": [{{"section": "abs_max", "pins": ["VIN"], "max_v": 32, "page": 5, "quote": "VIN -0.3 32"}}],
  "unsure": ["..."]}}

{pages}
"""

def packet(pdf, part, pins=None):
    """The located rating-table pages as text, with instructions any LLM can follow: the second-reader packet."""
    pages = sorted({t["page"] for t in find_tables(pdf)} | {pg for t in find_tables(pdf) for pg, _ in t["rows"]})
    raw = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout.split("\f")
    body = "\n".join(f"## Page {p}\n```\n{raw[p - 1].rstrip()}\n```\n" for p in pages)
    return PACKET.format(part=part, pins=", ".join(pins) if pins else "(no symbol given: use the names in the table)", pages=body)

def ingest(L, answer, pdf):
    """Check a second reader's answer (quote on the page, value in the quote) and compare it with the draft.
    Returns {(section, pin): (verdict, text)} for promote, and the list of the reader's rows that failed the check."""
    out, bad, extra = {}, [], []
    idx = {(k, p): r for k in ("abs_max", "rec_max") for r in L.get(k, []) for p in r["pins"]}
    for a in answer.get("rows", []):
        sec = a.get("section")
        if sec not in ("abs_max", "rec_max") or not isinstance(a.get("max_v"), (int, float)): bad.append((a, "no section or value")); continue
        texts = page_texts(pdf)
        q = norm(a.get("quote", ""))
        pg = a.get("page") or 0
        nums = [abs(n) for n in (num(x) for x in re.findall(NUM, q)) if n is not None]
        if not (0 < pg <= len(texts)) or q not in texts[pg - 1]: bad.append((a, "quote not on the page")); continue
        if not any(abs(n - abs(a["max_v"])) < 1e-6 for n in nums): bad.append((a, "value not in the quote")); continue
        for p in a.get("pins", []):
            r = idx.get((sec, p))
            if not r:
                out.setdefault((sec, p), ("reader only", f"{p} {fmt(a)} p.{pg}")); continue
            prev = out.get((sec, p))
            v = "agree" if same_limit(r, a) else "disagree"
            if prev and prev[0] == "agree":
                if v == "disagree": extra.append(f"{sec} {p}: the reader also reads {fmt(a)} (p.{pg}); one row per pin keeps {fmt(r)}")
                continue
            if prev and prev[0] == "disagree" and v == "agree":
                extra.append(f"{sec} {p}: the reader also reads {prev[1]}; one row per pin keeps {fmt(r)}")
            out[(sec, p)] = (v, f"{p} {fmt(a)} p.{pg}")
    ingest.extra = extra
    return out, bad

def same_limit(r, a):
    """Two readings of one limit. 'BST max SW + 5.5' and 'BST-SW max 5.5' are the same limit."""
    if abs(r["max_v"] - a["max_v"]) > 1e-6: return False
    def rel(x):
        v = x.get("follows") or x.get("ref")
        if v and (v.upper() in GROUNDS or (v.upper() == "S" and set(x.get("pins", [])) & {"D", "G"})): return None   # VDS, VGS: to source
        return v
    return rel(r) == rel(a)

def promote(L, pdf, mpn=None, lcsc=None, pcbparts=None, stpins=None, hand=None, use_camelot=True, reader=None):
    """Set each row's status from three checks: the row-level quote check, a machine second source (distributor
    parametrics or ST pin data, through second_source.py) and, where one exists, an independent hand-read file.
      verified  the quote passes and at least one independent source agrees and none disagrees
      draft     the quote passes; nothing independent covers the row (most pin rows: distributors list few pins)
      check     the quote fails, or a source disagrees: a person reads the page (the reason is in "why")
    Each row gets "second": the sources that spoke about it, and "read_twice": whether camelot, a second table
    parser, reads the same value. It is a hint only and never changes the status: on the Monolith sheets its row
    matching gave false disagreements on merged TI cells, and it cannot catch a wrong datasheet."""
    L = json.loads(json.dumps(L))
    said = {}                                       # (section, index) -> [(source, verdict, text)]
    if mpn and (pcbparts or stpins):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import second_source as S
        sec = S.lookup(mpn, lcsc=lcsc, pcbparts=pcbparts, stpins=stpins)
        for c in S.compare(L, sec, mpn=mpn):
            if not c["row"] or c["verdict"] not in ("agree", "disagree"): continue
            s2 = c["second"]
            key = (c["row"]["table"], c["row"]["index"]) if "index" in c["row"] else ("facts", c["row"].get("fact") or c["row"].get("name"))
            said.setdefault(key, []).append(
                (s2.get("source", "second source"), c["verdict"], f"{s2.get('attr', s2['what'])} {s2.get('raw', s2['value'])}"))
    if reader:
        got, bad = ingest(L, reader, pdf)
        for k in ("abs_max", "rec_max"):
            for i, r in enumerate(L.get(k, [])):
                for p in r["pins"]:
                    if (k, p) in got and got[(k, p)][0] in ("agree", "disagree"):
                        said.setdefault((k, i), []).append(("second reader", got[(k, p)][0], got[(k, p)][1]))
        L.setdefault("_draft", {})["reader"] = {"rows_failing_quote_check": [f"{a.get('pins')} {a.get('max_v')}: {why}" for a, why in bad],
                                                "rows_only_the_reader_has": [t for (k, p), (v, t) in sorted(got.items()) if v == "reader only"],
                                                "second_limits": ingest.extra}
    if hand:
        hidx = {(k, p): r for k in ("abs_max", "rec_max") for r in hand.get(k, []) for p in r["pins"]}
        for k in ("abs_max", "rec_max"):
            for i, r in enumerate(L.get(k, [])):
                for p in r["pins"]:
                    h = hidx.get((k, p))
                    if h:
                        same = same_limit(r, h)
                        said.setdefault((k, i), []).append(("hand-read limits file", "agree" if same else "disagree",
                                                            f"{p} {fmt(h)} (p.{h['page']})"))
    counts = {}
    for k in ("abs_max", "rec_max"):
        for i, r in enumerate(L.get(k, [])):
            q = check_row(pdf, r, r["max_v"])
            srcs = said.get((k, i), [])
            cam = camelot_agrees(pdf, r) if use_camelot else None
            if cam: r["read_twice"] = f"camelot: {cam}"
            r["second"] = [f"{src}: {v} ({t})" for src, v, t in srcs] if srcs else []
            if not q.startswith("ok"): r["status"], r["why"] = "check", f"quote: {q}"
            elif any(v == "disagree" for _, v, _ in srcs): r["status"], r["why"] = "check", "a second source disagrees"
            elif any(v == "agree" for _, v, _ in srcs): r["status"] = "verified"; r.pop("why", None)
            else: r["status"] = "draft"; r.pop("why", None)
            if r.get("pins_from", "").startswith("class row") and r["status"] == "verified": r["status"] = "draft"
            plain_also = {a for a in r.get("also", []) if " " not in a}
            if r["status"] != "check" and len(plain_also) > 1:      # two plain limits for one pin: often two operating
                r["status"], r["why"] = "check", f"the table gives this pin several limits ({', '.join(sorted(plain_also))}); abs_max keeps the lowest and rec_max the highest; they may belong to different modes"
            counts[r["status"]] = counts.get(r["status"], 0) + 1
            if not r["second"]: r.pop("second")
    for name, f in (L.get("facts") or {}).items():
        srcs = said.get(("facts", name), [])
        if srcs: f["second"] = [f"{src}: {v} ({t})" for src, v, t in srcs]
    L["status"] = "verified" if counts and set(counts) == {"verified"} else "draft"
    L.setdefault("_draft", {})["promote"] = counts
    return L

def symbol_pins(spec):
    path, name = spec.rsplit(":", 1)
    txt = open(path).read()
    i = txt.find(f'(symbol "{name}"')
    if i < 0: sys.exit(f"no symbol {name} in {path}")
    depth, j = 0, i
    while True:
        if txt[j] == "(": depth += 1
        elif txt[j] == ")":
            depth -= 1
            if depth == 0: break
        j += 1
    body = txt[i:j]
    return sorted(set(re.findall(r'\(pin \w+ \w+.*?\(name "([^"]*)"', body, re.S)))

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("draft"); a.add_argument("pdf"); a.add_argument("--part", required=True)
    a.add_argument("--pins"); a.add_argument("--symbol"); a.add_argument("--out")
    b = sp.add_parser("check"); b.add_argument("limits"); b.add_argument("pdf")
    c = sp.add_parser("compare"); c.add_argument("draft"); c.add_argument("hand")
    t = sp.add_parser("tables"); t.add_argument("pdf")
    pr = sp.add_parser("promote"); pr.add_argument("draft"); pr.add_argument("pdf"); pr.add_argument("--mpn"); pr.add_argument("--lcsc")
    pr.add_argument("--pcbparts", default=os.environ.get("SS_PCBPARTS")); pr.add_argument("--stpins", default=os.environ.get("SS_STPINS"))
    pr.add_argument("--hand"); pr.add_argument("--reader", help="a second reader's answer to `packet` (JSON)"); pr.add_argument("--out")
    pk = sp.add_parser("packet"); pk.add_argument("pdf"); pk.add_argument("--part", required=True); pk.add_argument("--pins"); pk.add_argument("--symbol")
    x = ap.parse_args()
    if x.cmd == "draft":
        pins = x.pins.split(",") if x.pins else symbol_pins(x.symbol) if x.symbol else None
        L = draft(x.pdf, x.part, pins)
        s = json.dumps(L, indent=1, ensure_ascii=False)
        if x.out: open(x.out, "w").write(s + "\n")
        else: print(s)
        for n in L["_draft"]["notes"]: print("NOTE", n, file=sys.stderr)
    elif x.cmd == "check":
        res = check(json.load(open(x.limits)), x.pdf); bad = 0
        for sec, who, v in res:
            print(f"{'OK  ' if v.startswith('ok') else 'FAIL'} {sec:8} {who:20} {v}")
            bad += not v.startswith("ok")
        print(f"{len(res) - bad} of {len(res)} rows pass the row-level check")
        sys.exit(1 if bad else 0)
    elif x.cmd == "compare":
        rows = compare(json.load(open(x.draft)), json.load(open(x.hand)))
        for r in rows: print(" | ".join(str(v) for v in r))
        from collections import Counter
        print(dict(Counter(r[4] for r in rows)))
    elif x.cmd == "promote":
        L = promote(json.load(open(x.draft)), x.pdf, x.mpn, x.lcsc, x.pcbparts, x.stpins, json.load(open(x.hand)) if x.hand else None,
                    reader=json.load(open(x.reader)) if x.reader else None)
        s = json.dumps(L, indent=1, ensure_ascii=False)
        if x.out: open(x.out, "w").write(s + "\n")
        else: print(s)
        for k in ("abs_max", "rec_max"):
            for r in L.get(k, []):
                print(f"{r['status']:9} {k:8} {','.join(r['pins']):24} {fmt(r)} {r.get('why', '')} {'; '.join(r.get('second', []))}", file=sys.stderr)
        print("promote:", L["_draft"]["promote"], file=sys.stderr)
    elif x.cmd == "packet":
        print(packet(x.pdf, x.part, x.pins.split(",") if x.pins else symbol_pins(x.symbol) if x.symbol else None))
    elif x.cmd == "tables":
        for t in find_tables(x.pdf):
            print(f"== p.{t['page']} {t['section']} cols={[c['kind'] for c in t['cols']]} heading={t['heading']!r}")
            for r in read_table(t):
                print(f"  p.{r['page']} [{r['group']}] [{r['label']}] {r['vals']} unit={r['unit'] or r.get('unit_guess')}")

if __name__ == "__main__":
    main()

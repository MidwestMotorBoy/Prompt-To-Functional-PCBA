"""gate.py <netlist.json | bom.csv> [options]: sourcing gate for one board's parts list. Offline: reads parts.db
(fetch_data.sh) and, if given, a file of live checks (live_checks.json). Never calls an ordering or quote API.

For every BOM line (one per LCSC code, or per value+footprint when there is none):
  FAIL  no LCSC code on a part that must be fitted; code not in JLC's list (sold out, or not a JLC part);
        stock under what the order needs (qty x boards + attrition); code is a different part from what the design
        asks for (resistance, capacitance, voltage, dielectric, tolerance, package, LED colour, crystal frequency, or
        another MPN).
  WARN  stock under 10x the need; sold out at JLC in the last 120 days (from the daily history); extended part
        (Economic loading fee); the code left JLC's basic/preferred list; catalogue MPN is not the design's MPN
        though the value fits (one of the two is wrong); part that JLC only fits in the dearer Standard assembly,
        or an extended part whose class nobody has read yet (assembly_class.json).
  For failed and extended resistors, capacitors and LEDs it lists in-stock replacements, basic parts first.
Also estimates the assembly fees for Economic and Standard PCBA (JLC's published fee sheet; an estimate, not a quote).

Options: --boards N (default 5)  --out DIR (writes sourcing.json + sourcing.md; default: next to the input)
         --db PATH  --live PATH (default tools/sourcing/live_checks.json)  --name NAME  --no-suggest
Exit code 1 when any line FAILs, 0 otherwise."""
import sys, os, re, json, csv, math, argparse, datetime, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import partlib as pl

HERE = os.path.dirname(os.path.abspath(__file__))
# JLC fee sheet, https://jlcpcb.com/help/article/pcb-assembly-price (read 2026-12-26, page dated 2026-10-22). USD.
FEES = {"economic": {"setup": 8.18, "stencil": 1.53, "loading_extended": 3.07, "loading_all": 0.0},
        "standard": {"setup": 25.56, "stencil": 8.21, "loading_extended": 0.0, "loading_all": 1.53},
        "joint_smt": 0.0016, "joint_tht": 0.0164, "tht_labour": 3.58}
RECENT_DAYS = 120


def load(path):
    """-> name, {ref: comp}, {ref: pin count}"""
    if path.endswith(".json"):
        nl = json.load(open(path)); pins = collections.Counter()
        for nodes in nl["nets"].values():
            for r, p in nodes: pins[r] += 1
        for r, p in nl.get("nc", []): pins[r] += 1
        return nl["comps"], pins
    comps, pins = {}, {}
    for row in csv.DictReader(open(path, encoding="utf-8-sig")):
        g = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        refs = re.split(r"[,\s]+", g.get("designator", "")); lcsc = g.get("lcsc part #") or g.get("lcsc") or g.get("jlcpcb part #", "")
        for r in filter(None, refs):
            comps[r] = {"value": g.get("comment", ""), "footprint": g.get("footprint", ""), "lib": "",
                        "fields": {"LCSC": lcsc, "MPN": g.get("mpn", "")}}
            pins[r] = 2
    return comps, pins


def attrition(row, basic, qty, size):
    if basic and basic["attrition"] is not None: return basic["attrition"]
    if size in ("0201", "0402", "0603", "0805", "1206") and row is not None and row["subcat"] in pl.SUBCATS["R"] + pl.SUBCATS["C"]:
        return 10
    return max(2, math.ceil(0.05 * qty))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("input"); ap.add_argument("--boards", type=int, default=5)
    ap.add_argument("--out"); ap.add_argument("--db"); ap.add_argument("--live", default=os.path.join(HERE, "live_checks.json"))
    ap.add_argument("--name"); ap.add_argument("--no-suggest", action="store_true")
    a = ap.parse_args()
    name = a.name or os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(a.input)))) or "board"
    out = a.out or os.path.dirname(os.path.abspath(a.input))
    db = pl.open_db(a.db); m = pl.meta(db)
    live = json.load(open(a.live)) if a.live and os.path.exists(a.live) else {}
    live = {k: v for k, v in live.items() if not k.startswith("_")}
    classes = json.load(open(os.path.join(HERE, "assembly_class.json")))
    snap = m.get("scraped_at", "")[:10] or datetime.date.today().isoformat()
    since = (datetime.date.fromisoformat(snap) - datetime.timedelta(days=RECENT_DAYS)).isoformat()
    comps, pins = load(a.input)
    groups = collections.OrderedDict()
    for r in sorted(comps):
        c = comps[r]
        if c.get("value", "").upper().startswith("DNP"): continue
        f = c.get("fields", {}); lcsc = (f.get("LCSC") or "").strip().upper()
        k = lcsc or "%s|%s" % (c.get("value", ""), c.get("footprint", "").split(":")[-1])
        groups.setdefault(k, []).append(r)
    lines = []
    for k, refs in groups.items():
        c = comps[refs[0]]; f = c.get("fields", {}); lcsc = (f.get("LCSC") or "").strip().upper()
        fp = c.get("footprint", "").split(":")[-1]; qty = len(refs)
        L = {"refs": refs, "qty": qty, "value": c.get("value", ""), "footprint": fp, "lcsc": lcsc, "mpn": f.get("MPN", ""),
             "joints": sum(pins.get(r, 2) for r in refs), "tht": bool(pl.THT.search(fp)) and not re.search(r"SMD", fp),
             "status": "ok", "fail": [], "warn": [], "suggest": []}
        lines.append(L)
        want = pl.design_spec(c)
        if not lcsc:
            if pl.PAD_ONLY.search(fp) or (pl.PAD_UNLESS_MPN.search(fp) and not L["mpn"]):
                L["status"] = "no part"; continue
            if L["tht"]:
                L["warn"].append("no LCSC code: through-hole part to source, hand-fit or consign")
            else:
                # ByHand: who solders it. Source: where the factory gets it from when it is not in the shop's catalogue (global sourcing, consigned)
                L["warn" if f.get("ByHand") or f.get("Source") else "fail"].append("no LCSC code" + (", fitted by hand: " + f["ByHand"] if f.get("ByHand") else ", to source: " + f["Source"] if f.get("Source") else ""))
            if want and not a.no_suggest:
                L["suggest"] = [dict(r) for r in pl.candidates(db, want, qty * a.boards)]
            continue
        row = db.execute("select * from parts where lcsc=?", (lcsc,)).fetchone()
        basic = db.execute("select * from basic where lcsc=?", (lcsc,)).fetchone()
        so = db.execute("select * from soldout where lcsc=?", (lcsc,)).fetchone()
        lv = live.get(lcsc)
        stock = row["stock"] if row else 0; typ = row["type"] if row else (so["type"] if so else None)
        price = row["price"] if row else (so["price"] if so else None)
        src = "snapshot %s" % snap
        if lv and lv.get("date", "") >= snap:  # a live check newer than the snapshot wins
            stock, typ = lv.get("stock", stock), lv.get("type", typ) or typ; price = lv.get("price", price); src = "live %s" % lv["date"]
        L.update({"stock": stock, "type": typ, "price": price, "source": src,
                  "cat_mpn": row["mpn"] if row else (so["mpn"] if so else (lv or {}).get("mpn")),
                  "maker": row["maker"] if row else (so["maker"] if so else None)})
        L["need"] = need = qty * a.boards + attrition(row, basic, qty * a.boards, pl.size_of(c.get("footprint", "")))
        h = pl.history(db, lcsc, since); L["history"] = h
        if not row and not (lv and lv.get("stock", 0) >= need):
            if so: L["fail"].append("sold out at JLC since %s (last %s left)" % (so["date"], so["stock"]))
            elif lv: L["fail"].append("live check %s: %s in stock%s" % (lv["date"], lv.get("stock"), ", " + lv["note"] if lv.get("note") else ""))
            else: L["fail"].append("not in JLC's list of parts with stock >= 10 and not tracked as sold out: dead or wrong code")
        elif stock < need: L["fail"].append("%d in stock, the order needs %d" % (stock, need))
        elif stock < 10 * need: L["warn"].append("thin stock: %d, under 10x the need of %d" % (stock, need))
        if h["gone_recent"]: L["warn"].append("sold out at JLC %d time(s) since %s, last on %s" % (len(h["gone_recent"]), since, h["gone_recent"][-1]))
        seen = set()  # one code can stand on lines that differ in value or MPN: check each different line
        for r in refs:
            v = (comps[r].get("value", ""), comps[r].get("footprint", ""), comps[r].get("fields", {}).get("MPN", ""))
            if v in seen: continue
            seen.add(v)
            bad, odd = pl.code_faults(comps[r], lcsc, L.get("cat_mpn"), row["pkg"] if row else "", row, (row or so or {"desc": ""})["desc"])
            tag = "" if len(refs) == 1 or v == (L["value"], c.get("footprint", ""), L["mpn"]) else r + ": "
            L["fail"] += [tag + x for x in bad]; L["warn"] += [tag + x for x in odd]
        if typ == "e": L["warn"].append("extended part ($%.2f loading fee on Economic)" % FEES["economic"]["loading_extended"])
        k = classes.get(lcsc, {}).get("class"); L["standard_only"] = k == "standard"
        if k == "standard": L["warn"].append("STANDARD ONLY: this part moves the whole order to the dearer Standard assembly" + ("; " + classes[lcsc]["note"] if classes[lcsc].get("note") else ""))
        elif typ == "e" and not k: L["warn"].append("assembly class not read: look for 'PCBA Type' on its JLC page and add it to assembly_class.json")
        if basic and basic["last_seen"] and basic["last_seen"] < m.get("basic_list_date", "") and typ == "e":
            L["warn"].append("left JLC's basic/preferred list on %s" % basic["last_seen"])
        if want and not a.no_suggest and (L["fail"] or typ == "e"):
            L["suggest"] = [dict(r) for r in pl.candidates(db, want, need, exclude=(lcsc,))]
            if typ == "e" and not L["fail"]:  # for an extended line only offer cheaper-to-load parts
                L["suggest"] = [s for s in L["suggest"] if s["type"] in ("b", "p")]
    for L in lines:
        if L["status"] != "no part": L["status"] = "FAIL" if L["fail"] else ("warn" if L["warn"] else "ok")
    cost = estimate(lines, a.boards)
    res = {"board": name, "input": a.input, "boards": a.boards, "snapshot": m, "lines": lines, "cost": cost,
           "standard_only": [L["lcsc"] for L in lines if L.get("standard_only")], "fail": sum(L["status"] == "FAIL" for L in lines), "warn": sum(L["status"] == "warn" for L in lines)}
    os.makedirs(out, exist_ok=True)
    for s in res["lines"]:
        for x in s["suggest"]: x.pop("attrs", None); x.pop("desc", None)
    json.dump(res, open(os.path.join(out, "sourcing.json"), "w"), indent=1, default=str)
    open(os.path.join(out, "sourcing.md"), "w").write(report(res))
    print("sourcing gate %s: %s, %d lines, %d FAIL, %d warn; est. assembly for %d boards: Economic $%.2f, Standard $%.2f -> %s"
          % (name, "FAIL" if res["fail"] else "pass", len(lines), res["fail"], res["warn"], a.boards,
             cost["economic"]["total"], cost["standard"]["total"], os.path.join(out, "sourcing.md")))
    if res["standard_only"]: print("  Economic is NOT possible with %s: count the Standard price" % ", ".join(res["standard_only"]))
    return 1 if res["fail"] else 0


def estimate(lines, boards):
    smt = [L for L in lines if L["status"] != "no part" and L.get("lcsc") and not L["tht"]]
    tht = [L for L in lines if L["status"] != "no part" and L["tht"]]
    parts = sum((L.get("price") or 0) * L.get("need", 0) for L in smt + tht if L.get("lcsc"))
    unpriced = [L["refs"][0] for L in smt + tht if not L.get("lcsc") or L.get("price") is None]
    jsmt = sum(L["joints"] for L in smt) * boards; jtht = sum(L["joints"] for L in tht) * boards
    ext = sum(1 for L in smt if L.get("type") == "e")
    res = {"boards": boards, "parts": round(parts, 2), "unpriced_lines": unpriced, "smt_joints": jsmt, "tht_joints": jtht,
           "extended_lines": ext, "smt_lines": len(smt), "tht_lines": len(tht)}
    for mode in ("economic", "standard"):
        F = FEES[mode]
        load = F["loading_extended"] * ext + F["loading_all"] * len(smt)
        hand = (FEES["tht_labour"] + FEES["joint_tht"] * jtht) if tht else 0.0
        t = F["setup"] + F["stencil"] + load + FEES["joint_smt"] * jsmt + hand + parts
        res[mode] = {"setup": F["setup"], "stencil": F["stencil"], "loading": round(load, 2), "joints": round(FEES["joint_smt"] * jsmt, 2),
                     "hand_solder": round(hand, 2), "parts": round(parts, 2), "total": round(t, 2), "per_board": round(t / boards, 2)}
    return res


def report(res):
    m = res["snapshot"]; c = res["cost"]
    L = ["# Sourcing gate: %s (%s)" % (res["board"], "FAIL" if res["fail"] else "pass"), "",
         "Order size %d boards. Catalogue snapshot %s (pcbparts-mcp %s, basic list %s). Live checks override the snapshot when newer."
         % (res["boards"], m.get("scraped_at", "?")[:16], m.get("pcbparts_rev", "?"), m.get("basic_list_date", "?")),
         "Nothing here was ordered or quoted; the fee lines are an estimate from JLC's published fee sheet.", "",
         "%d lines: %d FAIL, %d warn." % (len(res["lines"]), res["fail"], res["warn"]), ""]
    for st in ("FAIL", "warn"):
        rows = [x for x in res["lines"] if x["status"] == st]
        if not rows: continue
        L += ["## %s" % ("Must fix before ordering" if st == "FAIL" else "Warnings"), ""]
        for x in rows:
            L.append("- **%s** %s, %s, %s%s: %s" % (",".join(x["refs"]), x["value"], x["footprint"], x["lcsc"] or "no code",
                     (" (%s, %s in stock)" % (pl.TYPE_NAME.get(x.get("type"), "?"), x.get("stock"))) if x["lcsc"] else "",
                     "; ".join(x["fail"] + x["warn"])))
            for s in x["suggest"]:
                L.append("  - replacement: %s %s (%s), %s, %s in stock, $%.4f" % (s["lcsc"], s["mpn"], s["maker"],
                         pl.TYPE_NAME.get(s["type"], "?"), s["stock"], s["price"] or 0))
        L.append("")
    L += ["## Assembly estimate (%d boards, parts at the snapshot's unit price)" % c["boards"], "",
          *(["**Economic is not possible with this list** (%s): the Standard column counts." % ", ".join(res["standard_only"]), ""] if res["standard_only"] else []),
          "| | Economic | Standard |", "|---|---|---|"]
    for k in ("setup", "stencil", "loading", "joints", "hand_solder", "parts", "total", "per_board"):
        L.append("| %s | $%.2f | $%.2f |" % (k.replace("_", " "), c["economic"][k], c["standard"][k]))
    L += ["", "%d SMT lines (%d extended, each $3.07 on Economic; Standard loads every line at $1.53), %d SMT joints, %d through-hole lines."
          % (c["smt_lines"], c["extended_lines"], c["smt_joints"], c["tht_lines"]),
          "Not counted: PCB fab, shipping, lines without a code or price (%s), Standard's extra handling and fixture fees."
          % (", ".join(c["unpriced_lines"]) or "none"), "", "## All lines", "",
          "| Refs | Value | Code | Type | Stock | Need | Status |", "|---|---|---|---|---|---|---|"]
    for x in res["lines"]:
        L.append("| %s | %s | %s | %s | %s | %s | %s |" % (",".join(x["refs"]), x["value"], x["lcsc"] or "-",
                 pl.TYPE_NAME.get(x.get("type"), "-"), x.get("stock", "-"), x.get("need", "-"), x["status"]))
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    sys.exit(main())

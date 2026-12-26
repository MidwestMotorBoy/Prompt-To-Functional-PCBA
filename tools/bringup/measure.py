"""The measured-against-predicted store.

Readings live next to the plan, one JSON-lines file per built board:
    <design>/bringup/measurements/<rev>-<serial>.jsonl
Each line: {"check", "value", "unit", "at" (UTC), "plan" (the plan's netlist hash), "instrument", "conditions", "note", "by",
            and for a ring record "ring": {"f1_hz", "f2_hz", "cadd_pf", "L_nH", "Cpar_pF"}}.
Later readings of the same check on the same board supersede earlier ones in `compare`; nothing is ever deleted.
"""
import csv, datetime, glob, json, math, os, statistics

from plan import fmt_expect
from design import fmt_si


def plan_of(ddir):
    p = os.path.join(ddir, "bringup", "plan.json")
    if not os.path.exists(p):
        raise SystemExit(f"no plan at {p}: run `bringup.py plan {ddir}` first")
    return json.load(open(p))


def store(ddir, rev, serial):
    os.makedirs(os.path.join(ddir, "bringup", "measurements"), exist_ok=True)
    return os.path.join(ddir, "bringup", "measurements", f"{rev}-{serial}.jsonl")


def ring_L(f1, f2, cadd_pf):
    """Loop inductance and parasitic capacitance from the ring frequency without (f1) and with (f2) a known C_add:
    f = 1 / (2 pi sqrt(L C)) -> L = (1/f2^2 - 1/f1^2) / (4 pi^2 C_add), C_par = C_add / ((f1/f2)^2 - 1)."""
    if not (f1 > 0 and f2 > 0 and cadd_pf > 0) or f2 >= f1:
        raise SystemExit("ring record: need f1 > f2 > 0 (adding C_add lowers the ring frequency) and C_add > 0")
    ca = cadd_pf * 1e-12
    L = (1 / f2 ** 2 - 1 / f1 ** 2) / (4 * math.pi ** 2 * ca)
    cp = ca / ((f1 / f2) ** 2 - 1)
    return L * 1e9, cp * 1e12


def record(ddir, serial, check, value, unit=None, rev="A", instrument="", note="", conditions="", ring=None, by=""):
    p = plan_of(ddir)
    c = next((x for x in p["checks"] if x["id"] == check), None)
    if c is None:
        near = [x["id"] for x in p["checks"] if check.split(".")[-1] in x["id"]][:6]
        raise SystemExit(f"no check '{check}' in the plan. Close: {near}")
    rec = {"check": check, "value": value, "unit": unit or c["expect"].get("unit"), "at": datetime.datetime.now(datetime.timezone.utc)
           .strftime("%Y-%m-%dT%H:%M:%SZ"), "plan": p["inputs"]["netlist"], "instrument": instrument, "conditions": conditions,
           "note": note, "by": by}
    if ring and c["kind"] != "ring":
        raise SystemExit(f"--ring is only for ring checks; {check} is a '{c['kind']}' check")
    if isinstance(value, str) and c["kind"] in ("v", "i", "r", "f", "t", "temp", "drop", "diode"):
        raise SystemExit(f"{check} wants a number (in {c['expect'].get('unit')}), got '{value}'")
    if unit and c["expect"].get("unit") and unit != c["expect"]["unit"]:
        rec["entered"] = f"{value} {unit}"
        value, unit = convert(value, unit, c["expect"]["unit"])
        rec["value"], rec["unit"] = value, unit
    if ring:
        f1, f2, ca = ring
        L, cp = ring_L(f1, f2, ca)
        rec["ring"] = {"f1_hz": f1, "f2_hz": f2, "cadd_pf": ca, "L_nH": round(L, 3), "Cpar_pF": round(cp, 1)}
        rec["value"], rec["unit"] = round(L, 3), "nH"
    with open(store(ddir, rev, serial), "a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec, verdict(c, rec["value"])


_PFX = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "": 1, "k": 1e3, "M": 1e6, "G": 1e9}


def convert(value, unit, want):
    """'2.2 kohm' against 'ohm', '330 mV' against 'V'. Refuses units that do not share a base."""
    def split(u):
        for p in sorted(_PFX, key=len, reverse=True):
            if p and u.startswith(p) and len(u) > len(p):
                return _PFX[p], u[len(p):]
        return 1, u
    fa, ba = split(unit)
    fb, bb = split(want)
    if ba != bb:
        raise SystemExit(f"unit {unit} does not convert to {want}")
    return value * fa / fb, want


def import_csv(ddir, serial, path, rev="A", by=""):
    n = 0
    for row in csv.DictReader(open(path)):
        v = (row.get("measured") or "").strip()
        if not v:
            continue
        try:
            val = float(v)
        except ValueError:
            val = v                      # "ok", "lit", "dark" for visual checks
        record(ddir, serial, row["check"], val, row.get("unit") or None, rev, row.get("instrument", ""), row.get("note", ""), by=by)
        n += 1
    return n


def verdict(c, v):
    e = c["expect"]
    if isinstance(v, str):
        ok = e.get("ok")
        if ok is None:
            return "recorded"
        return "pass" if v.lower() in ("ok", "pass", "yes", "y", ok.lower()) else "fail"
    if v is None:
        return "recorded"
    if isinstance(v, float) and math.isnan(v):
        return "fail"
    if e.get("abs"):
        v = abs(v)
    if "min" in e and v < e["min"]:
        return "fail"
    if "max" in e and v > e["max"]:
        return "fail"
    if "warn_below" in e and v < e["warn_below"]:
        return "warn"
    if any(k in e for k in ("min", "max")):
        return "pass"
    return "recorded"


def predicted(c):
    e = c["expect"]
    for k in ("value", "model"):
        if e.get(k) is not None:
            return e[k]
    return None


def readings(ddir):
    out = {}
    for f in sorted(glob.glob(os.path.join(ddir, "bringup", "measurements", "*.jsonl"))):
        board = os.path.basename(f)[:-6]
        latest = {}
        for line in open(f):
            if line.strip():
                r = json.loads(line)
                latest[r["check"]] = r
        out[board] = latest
    return out


def compare(ddir, board=None):
    p = plan_of(ddir)
    byid = {c["id"]: c for c in p["checks"]}
    rs = readings(ddir)
    if board:
        rs = {k: v for k, v in rs.items() if k == board or k.endswith("-" + board)}
    lines = [f"# Measured against predicted: {p['board']}", ""]
    if not rs:
        lines.append("No readings yet. Record with `bringup.py record`.")
    for b, recs in rs.items():
        stale = {r["plan"] for r in recs.values()} - {p["inputs"]["netlist"]}
        lines += [f"## Board {b}", ""]
        if stale:
            lines += [f"Some readings were taken against another netlist ({', '.join(sorted(stale))}); the current plan is "
                      f"{p['inputs']['netlist']}.", ""]
        lines += ["| Check | What | Expect | Predicted | Measured | Ratio | Verdict |", "|---|---|---|---|---|---|---|"]
        cnt = {}
        for cid in [c["id"] for c in p["checks"]] + sorted(set(recs) - set(byid)):
            if cid not in recs:
                continue
            r, c = recs[cid], byid.get(cid)
            if not c:
                lines.append(f"| `{cid}` | (not in the current plan) | | | {r['value']} | | |"); continue
            v = r["value"]
            pr = predicted(c)
            ratio = f"{v / pr:.3g}" if isinstance(v, (int, float)) and pr not in (None, 0) else ""
            vd = verdict(c, v)
            cnt[vd] = cnt.get(vd, 0) + 1
            u = c["expect"].get("unit", "")
            lines.append(f"| `{cid}` | {c['what']} | {fmt_expect(c['expect'])} | {fmt_si(pr, u) if pr is not None else ''} | "
                         f"{fmt_si(v, u) if isinstance(v, (int, float)) else v} | {ratio} | {vd} |")
        todo = [c["id"] for c in p["checks"] if c["id"] not in recs]
        lines += ["", f"Verdicts: {', '.join(f'{k} {n}' for k, n in sorted(cnt.items()))}. Not yet measured: {len(todo)} of {len(p['checks'])}.", ""]
    return "\n".join(lines)


def calib(root):
    """Pool every model-tagged check with a reading across all designs: ratio measured / predicted per model."""
    rows = {}
    for plan in sorted(glob.glob(os.path.join(root, "designs", "*", "bringup", "plan.json"))):
        ddir = os.path.dirname(os.path.dirname(plan))
        p = json.load(open(plan))
        byid = {c["id"]: c for c in p["checks"]}
        for b, recs in readings(ddir).items():
            for cid, r in recs.items():
                c = byid.get(cid)
                if not c or not c.get("model"):
                    continue
                pr = predicted(c)
                if isinstance(r["value"], (int, float)) and pr not in (None, 0):
                    rows.setdefault(c["model"], []).append((p["board"], b, cid, pr, r["value"], r["value"] / pr))
    L = ["# Model calibration from bring-up readings", "", "| Model | n | median measured / predicted | min | max |", "|---|---|---|---|---|"]
    for m, rs in sorted(rows.items()):
        q = [x[5] for x in rs]
        L.append(f"| {m} | {len(q)} | {statistics.median(q):.3g} | {min(q):.3g} | {max(q):.3g} |")
    if not rows:
        L.append("| (no readings yet) | 0 | | | |")
    L += ["", "| Model | Board | Check | Predicted | Measured | Ratio |", "|---|---|---|---|---|---|"]
    for m, rs in sorted(rows.items()):
        for brd, b, cid, pr, v, q in rs:
            L.append(f"| {m} | {brd} {b} | `{cid}` | {pr:.4g} | {v:.4g} | {q:.3g} |")
    return "\n".join(L) + "\n"

"""spacing.py - clearance and creepage rules from a voltage-domain table.

  python3 tools/spacing/spacing.py <spacing.json> --constraints constraints.json --pro board.kicad_pro --dru board.kicad_dru
          [--budgets budgets.json] [--report spacing_report.md] [--check]

spacing.json (one per design, beside its constraints) names the voltage domains and the policy:

  {"policy": {"insulation": "functional", "outer": "B2", "inner": "B1", "pollution_degree": 2, "creepage": true,
              "edge": "outer"},
   "lv_max_v": 30,                         nets at or under this peak voltage need no domain
   "domains": [{"name": "HVmid", "v_peak": 150, "nets": ["FB_A", ...]},
               {"name": "HV", "v_peak": 250, "v_rms": 250, "nets": ["HV", "HV_SW", ...]}],
   "pairs": [{"a": "HV", "b": "HVmid", "v_peak": 250, "why": "..."}],        optional: a pair's own voltage
   "waivers": {"OVP_A": "why this net may sit in a lower domain than its max_v"},
   "signoff": {"by": null, "date": null, "rows": "which table rows were checked against the standard"}}

What it does:
  1. Gate. Every net of constraints.json with max_v above lv_max_v must sit in a domain whose v_peak covers it, and every
     domain net's max_v must be at or under the domain's v_peak, unless the net is waived. A net in two domains is an
     error. Exit 1 on any failure (with --check nothing is written either way).
  2. Distances from tools/spacing/tables.json: outer clearance = max(IPC-2221 column `outer` at v_peak, creepage at
     v_rms when policy.creepage), inner clearance = IPC-2221 column `inner`, creepage = the pollution-degree column.
     A voltage between two rows takes the higher row. Insulation other than "functional" is refused: the table has
     no basic / reinforced rows the owner has checked.
  3. Writes: the domains as net classes (clearance = outer value; patterns = the member nets) in the .kicad_pro; a
     block of custom rules between "# >>> spacing.py" and "# <<< spacing.py" in the .kicad_dru (replaced on every run):
     per domain, lowest voltage first so that the higher domain of a pair wins (KiCad: the later matching rule wins):
       clearance (layer outer), clearance (layer inner), creepage (layer outer: KiCad 10 also applies a creepage rule
       on inner layers, which would undo the inner value), edge_clearance; then the pair overrides.
     With --budgets, the budgets.json `rules` of kind clearance whose id starts "spacing:" are replaced by one hard rule
     per domain and layer kind, so the grade measures what the rules ask. --report writes a table for the owner.
The router and planner read the same rules through tools/copper/clearance.py (per layer); KiCad DRC is the verdict.
Every value is PROVISIONAL until the owner signs off the table rows (tables.json _status)."""
import argparse, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BEGIN, END = "# >>> spacing.py (generated: do not edit by hand; edit spacing.json and run tools/spacing/spacing.py)", "# <<< spacing.py"


def look(upper, vals, v, per_v=None):
    """the value of the first row whose upper voltage is >= v; above the last row: last + (v - last upper) x per_v"""
    for u, x in zip(upper, vals):
        if v <= u + 1e-9: return x, "up to %g V" % u
    if per_v is None: raise ValueError("%g V is above the table's last row (%g V)" % (v, upper[-1]))
    return round(vals[-1] + (v - upper[-1]) * per_v, 3), "above %g V: %g + %g mm/V" % (upper[-1], vals[-1], per_v)


def ceil_grid(x, g=0.01): return math.ceil(x / g - 1e-6) * g


def distances(dom, pol, T):
    ipc = T["ipc2221_6_1"]; cr = T["iec60664_1_creepage_pwb"]
    vp = float(dom["v_peak"]); vr = float(dom.get("v_rms", vp))
    oc = ipc["columns"][pol.get("outer", "B2")]; ic = ipc["columns"][pol.get("inner", "B1")]
    out, out_row = look(ipc["upper_v"], oc["mm"], vp, oc.get("per_v_above"))
    inn, inn_row = look(ipc["upper_v"], ic["mm"], vp, ic.get("per_v_above"))
    d = dict(v_peak=vp, v_rms=vr, ipc_outer=out, ipc_outer_row="IPC-2221 %s, %s" % (pol.get("outer", "B2"), out_row),
             inner=inn, inner_row="IPC-2221 %s, %s" % (pol.get("inner", "B1"), inn_row), creepage=None, creepage_row=None)
    if pol.get("creepage", True):
        col = "PD%d" % int(pol.get("pollution_degree", 2))
        c, row = look(cr["upper_v_rms"], cr["columns"][col]["mm"], vr)
        d["creepage"] = c; d["creepage_row"] = "IEC 60664-1 PWB %s, %s" % (col, row)
    d["outer"] = round(ceil_grid(max(out, d["creepage"] or 0)), 3)
    d["inner"] = round(ceil_grid(inn), 3)
    d["edge"] = d["outer"] if pol.get("edge", "outer") == "outer" else None
    return d


def gate(S, cons):
    errs, warns = [], []
    lv = float(S.get("lv_max_v", 30)); waiv = S.get("waivers", {}) or {}
    where = {}
    for dm in S["domains"]:
        for n in dm["nets"]:
            if n in where: errs.append("net %s is in two domains (%s, %s)" % (n, where[n]["name"], dm["name"]))
            where[n] = dm
    nets = cons.get("nets", {})
    for n, f in sorted(nets.items()):
        mv = f.get("max_v")
        if mv is None:
            if n not in where: warns.append("net %s has no max_v in the constraints: treated as low voltage" % n)
            continue
        dm = where.get(n)
        if dm is None and mv > lv:
            (warns if n in waiv else errs).append("net %s: max_v %g V is over %g V and the net is in no domain%s" % (n, mv, lv, " (waived: %s)" % waiv[n] if n in waiv else ""))
        elif dm is not None and mv > float(dm["v_peak"]) + 1e-9:
            (warns if n in waiv else errs).append("net %s: max_v %g V is over its domain %s (%g V)%s" % (n, mv, dm["name"], dm["v_peak"], " (waived: %s)" % waiv[n] if n in waiv else ""))
    for n in where:
        if n not in nets: warns.append("domain net %s is not a net of the constraints" % n)
    pol = S.get("policy", {})
    if pol.get("insulation", "functional") != "functional":
        errs.append("insulation %r: the table has no basic or reinforced rows checked by the owner; only functional is generated" % pol["insulation"])
    for p in S.get("pairs", []):
        names = {d["name"] for d in S["domains"]} | {"*"}
        if p["a"] not in names or p["b"] not in names: errs.append("pair %s-%s names an unknown domain" % (p["a"], p["b"]))
    return errs, warns


def cls_cond(a, b=None):
    c = "A.hasNetclass('%s')" % a
    if b == "*" or b is None: return c + " && A.Net != B.Net"
    return c + " && B.hasNetclass('%s') && A.Net != B.Net" % b


def dru_block(S, D, T, provisional):
    tag = " PROVISIONAL (table rows not yet checked against the standard)" if provisional else ""
    L = [BEGIN, "# Voltage spacing from %s.%s" % (S.get("_file", "spacing.json"), tag),
         "# Functional spacing between conductors of one circuit (policy %s). Not a safety-isolation claim." % json.dumps(S.get("policy", {}), sort_keys=True)]
    order = sorted(S["domains"], key=lambda d: d["v_peak"])
    for dm in order:
        d = D[dm["name"]]; n = dm["name"]
        L.append("")
        L.append("# %s: %g V peak / %g V rms. outer %g mm (%s%s); inner %g mm (%s)" % (n, d["v_peak"], d["v_rms"], d["outer"], d["ipc_outer_row"],
                 ("; creepage %s = %g mm" % (d["creepage_row"], d["creepage"])) if d["creepage"] is not None else "", d["inner"], d["inner_row"]))
        L.append('(rule "spacing %s outer"\n\t(layer outer)\n\t(constraint clearance (min %gmm))\n\t(condition "%s"))' % (n, d["outer"], cls_cond(n)))
        L.append('(rule "spacing %s inner"\n\t(layer inner)\n\t(constraint clearance (min %gmm))\n\t(condition "%s"))' % (n, d["inner"], cls_cond(n)))
        if d["creepage"] is not None:
            L.append('(rule "spacing %s creepage"\n\t(layer outer)\n\t(constraint creepage (min %gmm))\n\t(condition "%s"))' % (n, d["creepage"], cls_cond(n)))
        if d["edge"] is not None:
            L.append('(rule "spacing %s edge"\n\t(constraint edge_clearance (min %gmm))\n\t(condition "A.hasNetclass(\'%s\')"))' % (n, d["edge"], n))
    pol = S.get("policy", {})
    for p in S.get("pairs", []):
        d = distances(dict(v_peak=p["v_peak"], v_rms=p.get("v_rms", p["v_peak"])), pol, T)
        nm = "%s-%s" % (p["a"], p["b"])
        L.append("")
        L.append("# pair %s: %g V (%s)" % (nm, p["v_peak"], p.get("why", "")))
        for kind, lay in (("outer", "outer"), ("inner", "inner")):
            for a, b in ((p["a"], p["b"]), (p["b"], p["a"])) if p["a"] != p["b"] else ((p["a"], p["b"]),):
                L.append('(rule "spacing pair %s %s"\n\t(layer %s)\n\t(constraint clearance (min %gmm))\n\t(condition "%s"))' % (nm, kind, lay, d[kind], cls_cond(a, b)))
    L.append(END)
    return "\n".join(L) + "\n"


def write_dru(path, block):
    txt = open(path, encoding="utf-8").read() if os.path.exists(path) else "(version 1)\n"
    i, j = txt.find(BEGIN), txt.find(END)
    if i >= 0 and j > i:
        txt = txt[:i] + block + txt[j + len(END):].lstrip("\n")
    else:
        txt = txt.rstrip("\n") + "\n\n" + block
    open(path, "w", encoding="utf-8").write(txt)


def write_pro(path, S, D):
    P = json.load(open(path, encoding="utf-8"))
    ns = P.setdefault("net_settings", {}); cls = ns.setdefault("classes", [])
    names = [d["name"] for d in S["domains"]]
    dflt = next((c for c in cls if c.get("name") == "Default"), {})
    prio = [c.get("priority", 0) for c in cls if c.get("name") not in names and c.get("name") != "Default"]
    for k, dm in enumerate(sorted(S["domains"], key=lambda d: -d["v_peak"])):
        c = next((c for c in cls if c.get("name") == dm["name"]), None)
        if c is None:
            c = {k2: v for k2, v in dflt.items() if k2 not in ("name", "priority")}; c["name"] = dm["name"]; cls.append(c)
        c["clearance"] = D[dm["name"]]["outer"]
    # the domains outrank every other class (priority 0, 1, ...), the others keep their order behind them
    others = sorted([c for c in cls if c.get("name") not in names and c.get("name") != "Default"], key=lambda c: c.get("priority", 0))
    for k, dm in enumerate(sorted(S["domains"], key=lambda d: -d["v_peak"])):
        next(c for c in cls if c.get("name") == dm["name"])["priority"] = k
    for k, c in enumerate(others): c["priority"] = len(names) + k
    mine = [{"netclass": dm["name"], "pattern": n} for dm in S["domains"] for n in dm["nets"]]
    ns["netclass_patterns"] = mine + [p for p in ns.get("netclass_patterns") or [] if p.get("netclass") not in names]
    json.dump(P, open(path, "w", encoding="utf-8"), indent=2); open(path, "a").write("\n")


def write_budgets(path, S, D, provisional):
    B = json.load(open(path, encoding="utf-8"))
    rules = [r for r in B.get("rules", []) if not str(r.get("id", "")).startswith("spacing:")]
    add = []
    for dm in sorted(S["domains"], key=lambda d: -d["v_peak"]):
        d = D[dm["name"]]
        for kind, layers in (("outer", "outer"), ("inner", "inner")):
            add.append({"id": "spacing:%s:%s" % (dm["name"], kind), "kind": "clearance", "nets": list(dm["nets"]), "to": "*", "mm_min": d[kind],
                        "layers": layers, "hard": True,
                        "why": "generated by tools/spacing/spacing.py from %s (%s, %g V peak)%s" % (S.get("_file", "spacing.json"),
                               d["ipc_outer_row"] if kind == "outer" else d["inner_row"], d["v_peak"], "; PROVISIONAL" if provisional else "")})
    B["rules"] = add + rules
    json.dump(B, open(path, "w", encoding="utf-8"), indent=1); open(path, "a").write("\n")


def report(S, D, T, errs, warns, provisional):
    L = ["# Voltage spacing: %s" % S.get("_file", "spacing.json"), ""]
    if provisional: L += ["**%s**" % T["_status"], ""]
    L += ["Policy: `%s`. Functional spacing only, not a safety-isolation claim." % json.dumps(S.get("policy", {}), sort_keys=True), "",
          "| Domain | V peak / rms | Outer clearance | Inner clearance | Creepage | Edge | Nets |", "|---|---|---|---|---|---|---|"]
    for dm in sorted(S["domains"], key=lambda d: -d["v_peak"]):
        d = D[dm["name"]]
        L.append("| %s | %g / %g | %g mm (%s) | %g mm (%s) | %s | %s | %s |" % (dm["name"], d["v_peak"], d["v_rms"], d["outer"], d["ipc_outer_row"], d["inner"], d["inner_row"],
                 "%g mm (%s)" % (d["creepage"], d["creepage_row"]) if d["creepage"] is not None else "not generated",
                 "%g mm" % d["edge"] if d["edge"] is not None else "board rule", ", ".join(dm["nets"])))
    L += ["", "Tables: %s; %s" % (T["ipc2221_6_1"]["source"], T["iec60664_1_creepage_pwb"]["source"]),
          "", "Table status: IPC-2221: %s IEC 60664-1: %s" % (T["ipc2221_6_1"]["status"], T["iec60664_1_creepage_pwb"]["status"])]
    sg = S.get("signoff") or {}
    L += ["", "Sign-off: %s" % ("by %s on %s (%s)" % (sg.get("by"), sg.get("date"), sg.get("rows")) if sg.get("by") else "none yet")]
    if errs or warns: L += ["", "## Gate"] + ["- ERROR " + e for e in errs] + ["- warning " + w for w in warns]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spacing"); ap.add_argument("--constraints", required=True)
    ap.add_argument("--pro"); ap.add_argument("--dru"); ap.add_argument("--budgets"); ap.add_argument("--report")
    ap.add_argument("--tables", default=os.path.join(HERE, "tables.json")); ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    S = json.load(open(a.spacing)); S["_file"] = os.path.relpath(a.spacing)
    T = json.load(open(a.tables)); cons = json.load(open(a.constraints))
    errs, warns = gate(S, cons)
    pol = S.get("policy", {})
    D = {dm["name"]: distances(dm, pol, T) for dm in S["domains"]}
    provisional = not (S.get("signoff") or {}).get("by") or "PROVISIONAL" in T.get("_status", "")
    for e in errs: print("ERROR", e)
    for w in warns: print("warning", w)
    for dm in sorted(S["domains"], key=lambda d: -d["v_peak"]):
        d = D[dm["name"]]
        print("%-8s %6g V: outer %g mm, inner %g mm, creepage %s, edge %s  (%d nets)" % (dm["name"], d["v_peak"], d["outer"], d["inner"],
              "%g mm" % d["creepage"] if d["creepage"] is not None else "-", "%g mm" % d["edge"] if d["edge"] is not None else "-", len(dm["nets"])))
    if provisional: print("PROVISIONAL: the table rows are not checked against the standards and the owner has not signed off")
    if a.report: open(a.report, "w").write(report(S, D, T, errs, warns, provisional))
    if errs: print("spacing gate: FAIL (%d errors)" % len(errs)); sys.exit(1)
    if a.check: print("spacing gate: pass (check only, nothing written)"); return
    if a.dru: write_dru(a.dru, dru_block(S, D, T, provisional)); print("rules ->", a.dru)
    if a.pro: write_pro(a.pro, S, D); print("net classes ->", a.pro)
    if a.budgets: write_budgets(a.budgets, S, D, provisional); print("budget rules ->", a.budgets)
    print("spacing gate: pass")


if __name__ == "__main__":
    main()

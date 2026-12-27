"""order_notes.py: what the fab order form asks for, read from the board file and the design files, and the gate table at
the top of ORDER-NOTES.md. Used by make_fab.sh and bom_cpl.py; plain python, no pcbnew, no network.
  order_notes.py rules <board.kicad_pcb>                  prints "<rule set> <exact|standin>": the DFM rule set of jlc_rules.json
                                                          for this board's copper layer count and outer copper weight
  order_notes.py finish <out dir> <name> <board.kicad_pcb> <G1> <G2> <forced rule set or -> <sourcing: ran|notrun>
                                                          writes the gate table into ORDER-NOTES.md
A gate that did not run is written as NOT RUN, never as a pass and never as a failure of the board."""
import sys, os, re, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "copper"))
import stack
RULES = os.path.join(HERE, "jlc_rules.json")
PENDING = "**GATES NOT RECORDED: make_fab.sh did not finish. Do not order from this folder.**"
DFM_INSTALL = "pip install --ignore-installed blinker gerbonara shapely"
STACK_NAME = re.compile(r"\bJLC(\d\d)\d{2,4}[A-Z]?-\d{3,4}[A-Z0-9]*")


def oz(mm):
    """nominal copper weight of a finished thickness: 0.0152 and 0.0175 mm -> 0.5, 0.035 -> 1, 0.07 -> 2; None if unknown"""
    if not mm: return None
    w = min((0.5, 1, 2, 3, 4), key=lambda o: abs(mm / 0.035 - o))
    return w if abs(mm / 0.035 - w) <= 0.25 * w else round(mm / 0.035, 2)


def _blocks(txt, head):
    for m in re.finditer(head, txt): yield stack._block(txt[m.start():m.start() + 200000], m.group(0).strip())


def _read(p):
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def facts(pcb):
    """layers, size, thickness, copper per layer (mm, None = not in the file), dielectrics, finish, via covering"""
    t = _read(pcb); setup = stack._block(t, "(setup"); st = stack._block(setup, "(stackup")
    th = {}; seq = []
    for b in _blocks(st, r'\(layer "'):
        n = re.match(r'\(layer "([^"]+)"', b).group(1); ty = re.search(r'\(type "([^"]+)"', b); v = re.search(r"\(thickness ([0-9.]+)", b)
        if not v: continue
        if n.endswith(".Cu"): th[n] = float(v.group(1))
        if ty and "Mask" not in ty.group(1): seq.append("%s %g" % (n if n.endswith(".Cu") else ty.group(1), float(v.group(1))))
    names = [n for n, _ in stack.layers(t)]
    xs, ys = [], []
    for b in _blocks(t, r"\((?:gr_line|gr_arc|gr_rect|gr_circle|gr_poly|gr_curve)\b"):
        if '(layer "Edge.Cuts")' not in b: continue
        p = [(float(x), float(y)) for x, y in re.findall(r"\((?:start|mid|end|center|xy) (-?[0-9.]+) (-?[0-9.]+)\)", b)]
        if b.startswith("(gr_circle") and len(p) == 2:
            (cx, cy), (ex, ey) = p; r = ((cx - ex) ** 2 + (cy - ey) ** 2) ** 0.5; p = [(cx - r, cy - r), (cx + r, cy + r)]
        xs += [q[0] for q in p]; ys += [q[1] for q in p]
    g = re.search(r"\(general.*?\(thickness ([0-9.]+)", t, re.S); fin = re.search(r'\(copper_finish "([^"]+)"', st)
    yes = lambda k: bool(re.search(r"\(%s yes\)" % k, setup))
    ten = stack._block(setup, "(tenting")
    return {"layers": names, "copper": {n: th.get(n) for n in names}, "stack": seq, "size": (max(xs) - min(xs), max(ys) - min(ys)) if xs else None,
            "thickness": float(g.group(1)) if g else None, "finish": fin.group(1) if fin else None,
            "tented": ("front yes" in ten and "back yes" in ten), "filled": yes("filling"), "capped": yes("capping")}


def outer_oz(f):
    w = [oz(f["copper"].get(n)) for n in ("F.Cu", "B.Cu")]
    return None if None in w else max(w)


def choose(f, rules):
    """-> (rule set name, 'exact' | 'standin', one sentence that says which was chosen and why)"""
    n, w = len(f["layers"]), outer_oz(f); S = rules["stackups"]
    what = "%d copper layers, %s outer copper" % (n, "%g oz" % w if w else "UNKNOWN weight (no copper thickness in the board's stackup block)")
    for k, s in S.items():
        if w and s["copper_layers"] == n and s["outer_oz"] == w: return k, "exact", "rule set `%s`, chosen from the board file (%s)" % (k, what)
    # copper weight sets the clearance and ring limits, so it counts before the layer count; unknown weight: the heaviest
    k = min(S, key=lambda k: (abs(S[k]["outer_oz"] - w) if w else -S[k]["outer_oz"], abs(S[k]["copper_layers"] - n)))
    return k, "standin", ("NO RULE SET in jlc_rules.json for this board (%s). `%s` (%d layers, %g oz) was used as a stand-in, so its result is a "
                          "hint, not a pass: compare the board with the fab's capability page for its own stack-up" % (what, k, S[k]["copper_layers"], S[k]["outer_oz"]))


def pairs(pcb, netlist):
    """controlled pairs of the design: [(zdiff, tightest tolerance %, required?, [net, net], 'layer width' of most of the routed length)]"""
    d = os.path.dirname(os.path.dirname(os.path.abspath(netlist))); B = os.path.join(d, "budgets.json")
    if not os.path.exists(B): return None
    P = collections.OrderedDict()
    for r in json.load(open(B)).get("rules", []):
        if r.get("kind") != "impedance": continue
        k = (r.get("zdiff_ohm") or r.get("z0_ohm") or r.get("z_ohm"), tuple(r["nets"])); p = P.setdefault(k, [r.get("tol_pct") or 0, False])
        p[0] = min(p[0], r.get("tol_pct") or p[0]); p[1] = p[1] or bool(r.get("hard"))
    if not P: return []
    t = _read(pcb); num = dict(re.findall(r'\n\s*\(net (\d+) "([^"]*)"\)', t)); L = collections.defaultdict(collections.Counter)
    for b in _blocks(t, r"\(segment\b"):
        a = [float(x) for x in re.search(r"\(start (\S+) (\S+)\)\s*\(end (\S+) (\S+)\)", b).groups()]
        net = re.search(r'\(net "?([^")]*)"?\)', b).group(1)
        L[num.get(net, net)][(re.search(r'\(layer "([^"]+)"', b).group(1), float(re.search(r"\(width ([0-9.]+)", b).group(1)))] += ((a[0] - a[2]) ** 2 + (a[1] - a[3]) ** 2) ** 0.5
    out = []
    for (z, nets), (tol, hard) in P.items():
        c = sum((L[n] for n in nets), collections.Counter()); out.append((z, tol, hard, list(nets), "%s %g mm" % c.most_common(1)[0][0] if c else "not routed"))
    return out


def stack_names(pcb, netlist):
    """stack-up names the design files give: {name: [file, ...]}, and whether the design calls its stack-up unverified"""
    d = os.path.dirname(os.path.dirname(os.path.abspath(netlist))); out = collections.OrderedDict(); unver = False
    for p in (os.path.splitext(pcb)[0] + ".kicad_dru", os.path.join(d, "budgets.json"), os.path.join(d, "README.md")):
        t = _read(p)
        if p.endswith("budgets.json") and t:
            t = str(json.loads(t).get("stack", "")); unver = "UNVERIFIED" in t.upper()
        for m in STACK_NAME.finditer(t):
            s = out.setdefault(m.group(0), [])
            if os.path.basename(p) not in s: s.append(os.path.basename(p))
    return out, unver


def options(pcb, netlist):
    """the 'Board options' section of ORDER-NOTES.md, as lines"""
    f = facts(pcb); n = len(f["layers"]); inner = f["layers"][1:-1]; w = {k: oz(v) for k, v in f["copper"].items()}
    say = lambda v: "%g oz" % v if v else "**NOT IN THE BOARD FILE: ask the designer**"
    L = ["## Board options to set on the order form", "", "Read from the board file. The form's defaults are not this board: set every line.", "",
         "- Layers: **%d** (%s)." % (n, ", ".join(f["layers"])),
         "- Size: **%.2f x %.2f mm**." % f["size"] if f["size"] else "- Size: **no outline found on Edge.Cuts**."]
    t = f["thickness"]; near = min((0.4, 0.6, 0.8, 1.0, 1.2, 1.6, 2.0), key=lambda x: abs(x - t)) if t else None
    L.append("- Thickness: %s." % ("**%g mm**" % t + ("" if t == near else " in the board file (nearest usual option: %g mm)" % near) if t else "**not in the board file**"))
    fb = [w.get("F.Cu"), w.get("B.Cu")]
    L.append("- Outer copper: **%s**%s." % (say(fb[0]) if fb[0] == fb[1] else "F.Cu %s, B.Cu %s" % (say(fb[0]), say(fb[1])), " (the form starts at 1 oz: change it)" if max(x or 0 for x in fb) > 1 else ""))
    if inner:
        ws = {w[k] for k in inner}
        L.append("- Inner copper: **%s**%s." % (say(ws.pop()) if len(ws) == 1 else ", ".join("%s %s" % (k, say(w[k])) for k in inner), " (not the usual 0.5 oz: select it)" if any((w[k] or 0) > 0.5 for k in inner) else ""))
    names, unver = stack_names(pcb, netlist)
    if names:
        L.append("- Stack-up: **%s**%s." % (" / ".join("%s (named in %s)" % (k, ", ".join(v)) for k, v in names.items()), "; the design marks its numbers UNVERIFIED: compare them with the fab's own table" if unver else ""))
        if len(names) > 1: L.append("  - **The design files name %d stack-ups. Settle which one before ordering.**" % len(names))
        for k in names:
            if int(STACK_NAME.match(k).group(1)) != n: L.append("  - **%s is a %d-layer stack-up, the board has %d layers.**" % (k, int(STACK_NAME.match(k).group(1)), n))
    else: L.append("- Stack-up: **not named in the design files.** Choose one that matches the build below, or ask the designer.")
    L.append("- Build in the board file (mm): %s." % (" / ".join(f["stack"]) or "none"))
    P = pairs(pcb, netlist)
    if P is None: L.append("- Impedance control: **unknown** (no budgets.json beside the netlist). Ask the designer if the board has USB, HDMI, Ethernet or RF.")
    elif not P: L.append("- Impedance control: none declared in budgets.json.")
    else:
        G = collections.OrderedDict()
        for z, tol, hard, nets, geo in P: G.setdefault((z, geo), []).append((tol, hard, "/".join(nets)))
        L.append("- Impedance control: **%s**, %d controlled pairs. Order it with the stack-up above; the track widths were worked out for it." % ("YES" if any(p[2] for p in P) else "wanted (declared as a soft rule: the owner decides)", len(P)))
        for (z, geo), ps in G.items(): L.append("  - %s ohm differential, tightest band +-%g %%, mostly %s: %s." % (z, min(p[0] for p in ps), geo, ", ".join(p[2] for p in ps)))
    L.append("- Finish: %s." % (f["finish"] or "not in the board file"))
    L.append("- Vias: %s, %s. Any \"open via\" paste warning in the DFM section needs filled and capped vias on the order, or an accepted reason here."
             % ("tented both sides" if f["tented"] else "not tented on both sides", "filled%s" % (" and capped" if f["capped"] else ", not capped") if f["filled"] else "not filled"))
    return L + [""]


def finish(out, name, pcb, g1, g2, forced, sourcing):
    R = json.load(open(RULES)); f = facts(pcb); st, kind, why = choose(f, R)
    if forced:
        s = R["stackups"].get(forced); same = s and s["copper_layers"] == len(f["layers"]) and s["outer_oz"] == outer_oz(f)
        why = "rule set `%s`, forced with DFM_STACKUP" % forced + ("" if same else "; **it is not this board's** (the board file says %d layers, %s oz outer copper)" % (len(f["layers"]), outer_oz(f)))
        st, kind = forced, "exact" if same else "standin"
    uv = R["stackups"].get(st, {}).get("_status", "")
    if uv: why += ". " + uv
    dj = os.path.join(out, name + "-dfm.json"); sj = os.path.join(out, "sourcing.json"); bold = []
    if g2 in (0, 1) and os.path.exists(dj):
        d = json.load(open(dj)); nw = sum(x["severity"] == "warn" for x in d["findings"]); nf = sum(x["severity"] == "fail" for x in d["findings"])
        res = ("**FAIL**, %d faults" % nf if d["result"] != "pass" else "pass" if kind == "exact" else "**pass on STAND-IN rules only**") + ", %d warnings" % nw
        dfm = "fail" if d["result"] != "pass" else kind
        if kind != "exact": bold.append("**DFM RULES DO NOT FIT THIS BOARD.** %s." % why)
    else:
        dfm = "notrun"; missing = g2 == 3
        log = _read(os.path.join(out, "work", "dfm.log")).strip().splitlines()
        res = "**NOT RUN**"; why = "python modules missing: `%s`, then run make_fab.sh again" % DFM_INSTALL if missing else "the check crashed: %s (work/dfm.log)" % (log[-1] if log else "no output")
        bold.append("**GERBER DFM CHECK DID NOT RUN.** This says nothing about the board, good or bad: %s." % why)
    if sourcing == "ran" and os.path.exists(sj):
        s = json.load(open(sj)); src = "%s, %d warnings" % ("**FAIL**, %d lines" % s["fail"] if s["fail"] else "pass", s["warn"]); swhy = "`sourcing.md`, catalogue of %s" % s["snapshot"].get("scraped_at", "?")[:10]
        if s["fail"]: bold.append("**SOURCING GATE FAILED on %d lines.** Read `sourcing.md`: a missing, sold-out or wrong order code. The assembler fits the code, not the MPN." % s["fail"])
    else:
        crash = sourcing == "ran"; src = "**NOT RUN**"; swhy = "the gate crashed: run `python3 tools/sourcing/gate.py` by hand" if crash else "run `bash tools/sourcing/fetch_data.sh` (GitHub only, about 1 GB), then make_fab.sh again"
        bold.append("**SOURCING GATE DID NOT RUN.** No order code, stock or part value in the BOM has been checked: %s." % swhy)
    T = ["## Gates", ""] + [x for b in bold for x in (b, "")] + ["| Gate | Result | Note |", "|---|---|---|",
         "| Board: DRC on refilled copper, pads against the netlist | %s | next section |" % ("pass" if g1 == 0 else "**FAIL**"),
         "| Gerber DFM on the zip | %s | %s |" % (res, why), "| Sourcing: order codes, stock, values | %s | %s |" % (src, swhy)]
    p = os.path.join(out, "ORDER-NOTES.md"); t = _read(p)
    head = "FAIL" if g1 or dfm == "fail" else {"notrun": "INCOMPLETE (gerber DFM did not run)", "standin": "pass, but the gerber DFM used stand-in rules"}.get(dfm, "pass")
    if g1 == 0 and dfm == "fail": head += " (gerber DFM, see the end of this file)"
    t = re.sub(r"^## Pre-fab gate: .*$", lambda m: "## Pre-fab gate: " + head, t, count=1, flags=re.M)
    t = t.replace(PENDING, "\n".join(T)) if PENDING in t else "\n".join(T) + "\n\n" + t
    open(p, "w").write(t)
    print("gates: board %s | gerber DFM %s | sourcing %s" % ("pass" if g1 == 0 else "FAIL", res.replace("*", ""), src.replace("*", "")))
    print("DFM: " + why.replace("`", ""))


if __name__ == "__main__":
    if sys.argv[1:2] == ["rules"] and len(sys.argv) == 3: print("%s %s" % choose(facts(sys.argv[2]), json.load(open(RULES)))[:2])
    elif sys.argv[1:2] == ["finish"] and len(sys.argv) == 9:
        o, n, p, a, b, fo, s = sys.argv[2:]; finish(o, n, p, int(a), int(b), None if fo == "-" else fo, s)
    else: sys.exit(__doc__)

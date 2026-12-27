"""cpl_rot.py <bom.csv> <cpl.csv> [netlist.json] [--png out.png] [--gerbers zip]
CPL rotation check for JLC assembly. Confirmed corrections (cpl_corrections.csv, keyed by LCSC #) are applied;
footprint-regex rules (cpl_rotation_rules.csv) only flag a part as "likely wrong in JLC's preview, look first".
All parts must be on top (project rule): a bottom part gets status "bottom" (an error).
Rotations are normalised to -180 < r <= 180 (KiCad's pos range; JLC accepts it).
API: correct(rows) -> list of dicts, see its docstring. load_rows(bom, cpl, netlist) builds rows from a package.
overlay_png(results, path, outline) draws parts as dots with rotation arrows, flagged/confirmed/bottom in colour.
CLI prints a table; exit 1 if any part is on the bottom."""
import sys, os, csv, re, math, json, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "cpl_rotation_rules.csv"); CORR = os.path.join(HERE, "cpl_corrections.csv")

def norm(a):
    """Angle in degrees -> -180 < a <= 180, rounded to 1e-6."""
    a = round(math.fmod(float(a), 360.0), 6)
    if a > 180: a -= 360
    if a <= -180: a += 360
    return a + 0.0

def _f(s): return float(s) if str(s or "").strip() else 0.0

def load_rules(path=RULES):
    return [(re.compile(r["pattern"]), _f(r["rotation_delta"]), _f(r["dx_mm"]), _f(r["dy_mm"]), r.get("note", ""))
            for r in csv.DictReader(l for l in open(path) if not l.startswith("#"))]

def load_corrections(path=CORR):
    return {r["lcsc"].strip(): r for r in csv.DictReader(l for l in open(path) if not l.startswith("#")) if r["lcsc"].strip()}

def correct(rows, rules=None, corrections=None):
    """rows: dicts with ref, footprint (with or without "Lib:"), lcsc, x, y (mm, CPL frame, Y up), rot (deg CCW), side.
    Returns one dict per row, in order: ref, footprint, lcsc, side, x, y, rot_raw, rot (corrected, normalised),
    x_corr, y_corr (centroid after a confirmed offset), dx, dy (that offset in the board frame), suggest_delta and
    rule (the matching flag rule, None if none), status ("confirmed" | "flag" | "ok" | "bottom") and reason.
    Only confirmed corrections change rot/x/y. Correction offsets are in the footprint's own frame (KiCad, rotation 0)
    and are turned by the raw KiCad rotation into the board frame. Precedence: bottom > confirmed > flag > ok."""
    rules = load_rules() if rules is None else rules
    corrections = load_corrections() if corrections is None else corrections
    out = []
    for r in rows:
        fp = r.get("footprint", "").split(":")[-1]; lcsc = (r.get("lcsc") or "").strip()
        x, y, raw = float(r["x"]), float(r["y"]), norm(r["rot"]); side = (r.get("side") or "top").lower()
        rule = next((ru for ru in rules if ru[0].search(fp)), None)
        d = dict(ref=r["ref"], footprint=fp, lcsc=lcsc, side=side, x=x, y=y, rot_raw=raw, rot=raw, x_corr=x, y_corr=y,
                 dx=0.0, dy=0.0, suggest_delta=None if rule is None else norm(rule[1]), rule=None if rule is None else rule[0].pattern)
        c = corrections.get(lcsc)
        if side not in ("top", "f.cu", "front"):
            d.update(status="bottom", reason="part on %s side: project rule is all parts on top" % side)
        elif c:
            t = math.radians(raw); cx, cy = _f(c.get("dx_mm")), _f(c.get("dy_mm"))
            d["dx"] = round(cx * math.cos(t) - cy * math.sin(t), 4); d["dy"] = round(cx * math.sin(t) + cy * math.cos(t), 4)
            d["rot"] = norm(raw + _f(c.get("rotation_delta"))); d["x_corr"] = round(x + d["dx"], 4); d["y_corr"] = round(y + d["dy"], 4)
            why = "confirmed %+g deg" % _f(c.get("rotation_delta")) + (", offset %+g,%+g mm" % (d["dx"], d["dy"]) if cx or cy else "")
            why += " (%s, %s, %s)" % (c.get("confirmed_on", ""), c.get("board", ""), c.get("confirmed_by", ""))
            if c.get("footprint") and c["footprint"].split(":")[-1] != fp: why += "; WARNING correction was for footprint %s" % c["footprint"]
            d.update(status="confirmed", reason=why)
        elif rule:
            d.update(status="flag", reason="rule %s: usually %+g deg%s%s" % (rule[0].pattern, rule[1],
                     (" offset %+g,%+g mm" % (rule[2], rule[3])) if rule[2] or rule[3] else "", ("; " + rule[4]) if rule[4] else ""))
        else:
            d.update(status="ok", reason="no confirmed correction, no flag rule")
        out.append(d)
    return out

def load_rows(bom, cpl, netlist=None):
    """Rows for correct() from a JLC BOM + CPL (as bom_cpl.py writes them); netlist.json gives full footprint names."""
    part = {}
    for b in csv.DictReader(open(bom)):
        for ref in b["Designator"].split(","): part[ref.strip()] = (b["Footprint"], b.get("LCSC Part #", ""))
    comps = json.load(open(netlist))["comps"] if netlist else {}
    rows = []
    for c in csv.DictReader(open(cpl)):
        ref = c["Designator"]; fp, lcsc = part.get(ref, ("", ""))
        if ref in comps:
            fp = comps[ref]["footprint"]; lcsc = lcsc or comps[ref].get("fields", {}).get("LCSC", "")
        rows.append(dict(ref=ref, footprint=fp, lcsc=lcsc, x=c["Mid X"], y=c["Mid Y"], rot=c["Rotation"], side=c["Layer"]))
    return rows

def outline_from_zip(path):
    """Edge-cut segments [(x0,y0,x1,y1)] from a gerber zip's profile layer (straight D01 moves; arcs drawn as chords)."""
    z = zipfile.ZipFile(path); name = next((n for n in z.namelist() if re.search(r"Edge_Cuts|\.gm1$|\.gko$", n)), None)
    if not name: return []
    txt = z.read(name).decode(errors="replace"); m = re.search(r"%FSLAX(\d)(\d)Y", txt); sc = 10 ** int(m.group(2)) if m else 1e6
    segs, cur = [], (0.0, 0.0)
    for mm in re.finditer(r"X(-?\d+)Y(-?\d+)(?:I-?\d+J-?\d+)?D0([12])\*", txt):
        p = (int(mm.group(1)) / sc, int(mm.group(2)) / sc)
        if mm.group(3) == "1": segs.append(cur + p)
        cur = p
    return segs

def overlay_png(results, path, outline=None):
    """Dots at centroids, arrows along each part's (corrected) rotation; flag red, confirmed blue, bottom magenta."""
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    col = dict(ok="#888888", flag="#d62728", confirmed="#1f77b4", bottom="#e377c2")
    xs = [d["x_corr"] for d in results]; ys = [d["y_corr"] for d in results]
    fig, ax = plt.subplots(figsize=(10, 10 * (max(ys) - min(ys) + 10) / (max(xs) - min(xs) + 10)))
    for s in outline or []: ax.plot([s[0], s[2]], [s[1], s[3]], color="k", lw=1)
    L = 0.025 * max(max(xs) - min(xs), max(ys) - min(ys), 1)
    for d in results:
        c = col[d["status"]]; t = math.radians(d["rot"])
        ax.plot(d["x_corr"], d["y_corr"], "o", color=c, ms=3 if d["status"] == "ok" else 5)
        ax.annotate("", xy=(d["x_corr"] + L * math.cos(t), d["y_corr"] + L * math.sin(t)), xytext=(d["x_corr"], d["y_corr"]),
                    arrowprops=dict(arrowstyle="->", color=c, lw=1))
        if d["status"] != "ok":
            lab = d["ref"] + ("" if d["suggest_delta"] is None or d["status"] != "flag" else " %+g" % d["suggest_delta"])
            ax.text(d["x_corr"] + 0.4, d["y_corr"] + 0.4, lab, color=c, fontsize=7)
    ax.set_aspect("equal"); ax.set_xlabel("x mm"); ax.set_ylabel("y mm (CPL frame)")
    ax.set_title("CPL overlay: arrow = rotation 0 direction turned by CPL rotation; red = check in JLC preview (usual delta), blue = confirmed fix", fontsize=8)
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close(fig)

def table(results):
    L = ["%-6s %-40s %-9s %8s %8s  %-9s %s" % ("ref", "footprint", "lcsc", "raw", "corr", "status", "reason")]
    for d in results: L.append("%-6s %-40s %-9s %8g %8g  %-9s %s" % (d["ref"], d["footprint"][:40], d["lcsc"], d["rot_raw"], d["rot"], d["status"], d["reason"]))
    return "\n".join(L)

if __name__ == "__main__":
    a = sys.argv[1:]; png = gz = None
    if "--png" in a: i = a.index("--png"); png = a[i + 1]; del a[i:i + 2]
    if "--gerbers" in a: i = a.index("--gerbers"); gz = a[i + 1]; del a[i:i + 2]
    if len(a) not in (2, 3): sys.exit(__doc__)
    res = correct(load_rows(*a)); print(table(res))
    n = {s: sum(d["status"] == s for d in res) for s in ("confirmed", "flag", "ok", "bottom")}
    print("%d parts: %s" % (len(res), ", ".join("%s %d" % kv for kv in n.items())))
    if png: overlay_png(res, png, outline_from_zip(gz) if gz else None); print("wrote", png)
    sys.exit(1 if n["bottom"] else 0)

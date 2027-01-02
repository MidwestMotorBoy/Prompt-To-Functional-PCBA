"""bom_cpl.py <work dir> <netlist.json> <out dir> <name> <board file>     (called by make_fab.sh)
Pre-fab gate and assembly files. Gate: DRC on the refilled board has 0 errors and 0 unconnected; every netlist pin
is a pad on its net on the board and no pad carries a net the netlist does not give it. Then BOM (one line per
unique part: Comment, Designator, Footprint, LCSC Part #, MPN, Qty) and CPL (Designator, Mid X, Mid Y, Layer,
Rotation) for the parts that are fitted: a value starting with "DNP" and parts without a position row are left out
and listed. Parts with no LCSC number are listed as "to source". Writes ORDER-NOTES.md with the board
file's hash and the board options for the order form (order_notes.py); make_fab.sh then writes the gate table into it."""
import sys, os, json, csv, hashlib, collections, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cpl_rot, order_notes
W, NLF, OUT, NAME, PCB = sys.argv[1:6]
nl = json.load(open(NLF)); comps = nl["comps"]
drc = json.load(open(os.path.join(W, "drc.json")))
errs = [v for v in drc.get("violations", []) if v["severity"] == "error"]; unc = drc.get("unconnected_items", [])
warn = collections.Counter(v["type"] for v in drc.get("violations", []) if v["severity"] != "error")
e = json.load(open(os.path.join(W, "board.e.json")))
padnet = collections.defaultdict(set)
for p in e["pads"]: padnet[(p["ref"], str(p["num"]))].add(p.get("net") or "")
diff = []
want = {(r, str(p)): n for n, nodes in nl["nets"].items() for r, p in nodes}
for k, n in want.items():
    if k not in padnet: diff.append("%s.%s: on net %s in the netlist, no such pad on the board" % (k[0], k[1], n))
    elif padnet[k] != {n}: diff.append("%s.%s: netlist %s, board %s" % (k[0], k[1], n, sorted(padnet[k])))
for k, ns in padnet.items():
    # netlist_to_board gives each declared no-connect pad its own one-pad net "unconnected-(REF-PadN)": not a difference
    if k not in want and {n for n in ns if n and not n.startswith("unconnected-(")} and k[0] in comps: diff.append("%s.%s: board net %s, not in the netlist" % (k[0], k[1], sorted(ns)))
for r in comps:
    if not any(k[0] == r for k in padnet): diff.append("%s: in the netlist, not on the board" % r)
pos = {r["Ref"]: r for r in csv.DictReader(open(os.path.join(W, "pos.csv")))}
dnp = sorted(r for r, c in comps.items() if c["value"].upper().startswith("DNP") or ("TestPoint" in c.get("footprint", "") and not c.get("fields", {}).get("LCSC")))      # a test point is only copper: not a part to buy or place
byhand = {r: c["fields"]["ByHand"] for r, c in comps.items() if c.get("fields", {}).get("ByHand") and r not in dnp}    # field ByHand = who solders it and why: left out of the assembly house's BOM and CPL
fitted = [r for r in comps if r not in dnp and r not in byhand]
nopos = sorted(r for r in fitted if r not in pos)
groups = collections.OrderedDict()
key = lambda r: (__import__("re").match(r"[A-Z]+", r).group(), int(__import__("re").search(r"\d+", r).group()))
for r in sorted(fitted, key=key):
    c = comps[r]; f = c.get("fields", {})
    groups.setdefault((c["value"], c["footprint"].split(":")[-1], f.get("LCSC", ""), f.get("MPN", "")), []).append(r)
head = "board file %s, sha256 %s" % (os.path.basename(PCB), hashlib.sha256(open(PCB, "rb").read()).hexdigest()[:16])
with open(os.path.join(OUT, NAME + "-bom.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "MPN", "Qty"])
    for (val, fp, lcsc, mpn), refs in groups.items(): w.writerow([val, ",".join(refs), fp, lcsc, mpn, len(refs)])
# rotations: confirmed per-LCSC corrections are applied, footprint-rule hits are only flagged (tools/fab/cpl_rot.py)
rot = {d["ref"]: d for d in cpl_rot.correct([{"ref": r, "footprint": comps[r]["footprint"], "lcsc": comps[r].get("fields", {}).get("LCSC", ""),
        "x": pos[r]["PosX"], "y": pos[r]["PosY"], "rot": pos[r]["Rot"], "side": "Top" if pos[r]["Side"] == "top" else "Bottom"}
        for r in sorted(fitted, key=key) if r in pos])}
with open(os.path.join(OUT, NAME + "-cpl.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for r, d in rot.items(): w.writerow([r, "%.6f" % d["x_corr"], "%.6f" % d["y_corr"], d["side"], "%.6f" % d["rot"]])
bottom = [r for r, d in rot.items() if d["status"] == "bottom"]
rotlines = ["- %s (%s, %s): %s, KiCad %g, CPL %g. %s" % (r, d["footprint"].split(":")[-1], d["lcsc"] or "no LCSC #", d["status"], d["rot_raw"], d["rot"], d["reason"])
            for r, d in rot.items() if d["status"] != "ok"]
try: cpl_rot.overlay_png(list(rot.values()), os.path.join(OUT, NAME + "-cpl-check.png"), cpl_rot.outline_from_zip(os.path.join(OUT, NAME + "-gerbers.zip")) if os.path.exists(os.path.join(OUT, NAME + "-gerbers.zip")) else None)
except Exception as ex: print("  (no CPL overlay picture: %s)" % ex)
tosource = [(",".join(refs), val, mpn) for (val, fp, lcsc, mpn), refs in groups.items() if not lcsc]
ok = not errs and not unc and not diff and not bottom
L = ["# Order notes: %s" % NAME, "", "Made %s by tools/fab/make_fab.sh from %s." % (datetime.date.today().isoformat(), head),
     "These files belong to that one board file. If the board changes, make the whole set again.", "",
     "**Nothing here has been ordered. The owner places every order.**", "",
     order_notes.PENDING, ""] + order_notes.options(PCB, NLF) + [
     "## Pre-fab gate: %s" % ("pass" if ok else "FAIL"), "",
     "- DRC on the refilled board: %d errors, %d unconnected." % (len(errs), len(unc)),
     "- Warnings, by kind: %s." % (", ".join("%s %d" % kv for kv in warn.most_common()) or "none"),
     "- Board pads against the code netlist: %d differences." % len(diff)] + ["  - " + d for d in diff[:40]] + [
     "- Parts on the bottom side for the assembly house (project rule: top only): %s." % (", ".join(bottom) or "none"), "",
     "## Files", "", "- `%s-gerbers.zip`: copper, mask, paste, silkscreen, outline and drill files." % NAME,
     "- `%s-bom.csv`: %d lines, %d parts fitted." % (NAME, len(groups), len(fitted)),
     "- `%s-cpl.csv`: placement, top side. Rotations are KiCad's except where `tools/fab/cpl_corrections.csv` holds a confirmed fix for that LCSC part. Check every part in JLC's preview anyway, the flagged ones below first. `%s-cpl-check.png` marks them." % (NAME, NAME), "",
     "## Rotations to check in JLC's placement preview", "",
     "Flag = this footprint family is often shown turned in JLC's preview; the usual fix is in the note but is NOT applied. "
     "When the preview shows the real fix, add a row to `tools/fab/cpl_corrections.csv` (LCSC #, delta, date, board) and remake the package.", ""] + (rotlines or ["none"]) + ["",
     "## Soldered by hand, NOT in the BOM and CPL files above: buy these separately", ""] + (["- %s: %s, %s %s, %s side. %s" % (r, comps[r]["value"], comps[r]["fields"].get("LCSC", ""), comps[r]["fields"].get("MPN", ""), pos[r]["Side"] if r in pos else "no position row", why) for r, why in sorted(byhand.items())] or ["none"]) + ["",
     "## Not fitted", "", ", ".join("%s (%s)" % (r, comps[r]["value"]) for r in dnp) or "none", "",
     "## Parts with no LCSC number yet (source or consign before ordering)", ""] + ["- %s: %s, %s" % t for t in tosource] + ["",
     "## Parts with no position row (through-hole or excluded: fit by hand or check)", "", ", ".join(nopos) or "none", ""]
open(os.path.join(OUT, "ORDER-NOTES.md"), "w").write("\n".join(L))
print("pre-fab gate %s: DRC %d errors, %d unconnected; netlist differences %d; BOM %d lines, %d fitted, %d not fitted, %d by hand, %d lines to source"
      % ("pass" if ok else "FAIL", len(errs), len(unc), len(diff), len(groups), len(fitted), len(dnp), len(byhand), len(tosource)))
print("   rotations: %d confirmed fixes applied, %d to check first, %d on the bottom" % (sum(d["status"] == "confirmed" for d in rot.values()), sum(d["status"] == "flag" for d in rot.values()), len(bottom)))
for d in diff[:10]: print("  ", d)
sys.exit(0 if ok else 1)

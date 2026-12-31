#!/usr/bin/env python3
"""hand_parts.py <package dir made by tools/fab/make_fab.sh> <out dir>: BOM, CPL and order notes with the lines no machine fits taken out:
the nine test points (bare pads) and J301, J401, J402 (no order code, soldered by hand). They are listed under "For the owner" instead."""
import csv, os, sys
src, out = sys.argv[1:3]; HAND = {"J301", "J401", "J402"} | {f"TP{i}" for i in range(1, 10)}
def filt(name, col):
    rows = list(csv.reader(open(os.path.join(src, name), newline=""))); keep = [rows[0]]
    for r in rows[1:]:
        refs = set(r[col].split(","))
        if refs & HAND and not refs <= HAND: sys.exit(f"{name}: a line mixes hand and machine parts: {r[col]}")
        if not refs & HAND: keep.append(r)
    csv.writer(open(os.path.join(out, name), "w", newline="")).writerows(keep); return len(keep) - 1, len(rows) - 1
b, c = filt("pdtap-bom.csv", 1), filt("pdtap-cpl.csv", 0)
t = open(os.path.join(src, "ORDER-NOTES.md")).read()
if "## For the owner" not in t:
    i = t.index("## Gates"); t = t[:i] + f"""## For the owner

- **Not fitted by machine:** J301 (screw terminal, Phoenix MKDS 1,5/2-5,08), J401 (2.54 mm header 1x5) and J402 (2.54 mm header 1x6). Buy them apart and
  solder them by hand. TP1 to TP9 are bare pads: nothing to buy or fit.
- `designs/pdtap/fab/hand_parts.py` took these lines out of the BOM ({b[1]} to {b[0]} lines) and the CPL ({c[1]} to {c[0]} rows). The tool's counts and lists below still include them.
- **Vias: order epoxy filled and capped vias (via-in-pad).** U201's thermal pad needs them: 18 vias of 0.3 mm, 12 of them in the solder window. The board file is set to it.
- **C209** (feed-forward capacitor of the buck) is an empty place on purpose: not in the BOM, not in the CPL.
- **Rotation of U201:** the list below does not flag it (the tool has no rule for the name Texas_HSOP), yet it is a gull-wing part like U101. Check pin 1 in the preview:
  on the board it is the corner towards L201 and the test points, marked by the triangle.
- D301 does not protect U302, and U201's temperature at 3 A is not measured: read "Open items" in `designs/pdtap/README.md` first.

""" + t[i:]
import re
t = re.sub(r"(?m)^- Vias: .*$", "- Vias: tented both sides, **epoxy filled and capped (via-in-pad)**, needed for U201's pad.", t)
open(os.path.join(out, "ORDER-NOTES.md"), "w").write(t); print("BOM lines", b[1], "->", b[0], " CPL rows", c[1], "->", c[0])

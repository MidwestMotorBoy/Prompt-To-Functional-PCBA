#!/usr/bin/env python3
"""Cost of 1, 5 and 25 supplies as a workbook with live formulas.
   cost.py <folder with g2.json g5.json g25.json> <out.xlsx>
   The three json files are sourcing.json of  tools/sourcing/gate.py out/netlist.json --boards 2 / 5 / 25  (JLC assembles two at least)."""
import json, os, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as CL
src, out = sys.argv[1:3]
P = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "prices.json")))
G = [json.load(open(f"{src}/g{n}.json")) for n in (2, 5, 25)]
BUILD = (1, 5, 25)
def at(steps, q): return [p for n, p in steps if n <= q][-1] if q >= steps[0][0] else steps[0][1]
wb = Workbook(); S = wb.active; S.title = "Summary"
HEAD = PatternFill("solid", fgColor="E8EEF7"); INP = Font(color="1F4FBF"); B = Font(bold=True); W = Alignment(wrap_text=True, vertical="top")
def header(ws, r, cells):
    for i, c in enumerate(cells, 1):
        x = ws.cell(r, i, c); x.font = B; x.fill = HEAD; x.alignment = W
def table(ws, cols, rows, widths, money):
    header(ws, 1, cols); ws.freeze_panes = "B2"
    for r, row in enumerate(rows, 2):
        for c, v in enumerate(row, 1):
            x = ws.cell(r, c, v)
            if c in money: x.number_format = '$#,##0.00' if c not in unit else '$#,##0.0000'
            if isinstance(v, str) and not v.startswith("="): x.alignment = W
    for i, w in enumerate(widths, 1): ws.column_dimensions[CL(i)].width = w
# ---- parts JLC fits
Q = wb.create_sheet("Board parts"); rows = []
for k, L in enumerate(G[0]["lines"]):
    if L["status"] == "no part" or not L.get("lcsc"): continue
    need, price, frm = [], [], []
    for g, n in zip(G, BUILD):
        l = g["lines"][k]; assert l["refs"] == L["refs"]
        q = l["need"]; live = P["jlc"].get(L["lcsc"]); dk = P["digikey"].get(L["mpn"])
        if live and live["stock"] >= q: need.append(q); price.append(at(live["steps"], q)); frm.append("JLC")
        elif live: q = L["qty"] * n; need.append(q); price.append(at(dk["steps"], q)); frm.append("DigiKey")
        else: need.append(q); price.append(l["price"]); frm.append("JLC")
    note = "live price" if L["lcsc"] in P["jlc"] else "JLC's price for one, list of 2026-12-29; more pieces cost less"
    if frm[2] != frm[0]: note += f"; JLC has {P['jlc'][L['lcsc']]['stock']}, too few for 25, so DigiKey"
    if L["mpn"] == "IRM-10-15": note += "; DigiKey has none, 17 weeks"
    refs = " ".join(L["refs"]); rows.append([L["value"], refs, L["mpn"] or L["cat_mpn"], L["lcsc"], L["qty"], *need, *price, note])
rows.sort(key=lambda r: -r[5+1] * r[8+1])
unit = (9, 10, 11); full = []
for i, r in enumerate(rows, 2):
    full.append(r[:11] + [f"=F{i}*I{i}", f"=G{i}*J{i}", f"=H{i}*K{i}", r[11]])
table(Q, ["Part", "Places", "Maker's number", "JLC code", "Per supply", "Buy for 1", "Buy for 5", "Buy for 25", "Each, 1", "Each, 5", "Each, 25", "Cost, 1", "Cost, 5", "Cost, 25", "Price from"], full,
      [22, 26, 24, 11, 8, 8, 8, 8, 10, 10, 10, 11, 11, 11, 50], set(range(9, 15)))
nq = len(full) + 1
# ---- parts bought apart and fitted by hand
H = wb.create_sheet("Bought apart"); D = []
def dk(name, mpn, per, use, note=""):
    p = P["digikey"][mpn]; q = [use * n if isinstance(use, int) else use[i] for i, n in enumerate(BUILD)]
    s = f"DigiKey, {p['stock']} in stock" if p["stock"] else "DigiKey, NONE in stock" + (f", {p['lead_weeks']} weeks" if "lead_weeks" in p else f", expected {p['expected']}")
    D.append([name, mpn, per, *q, *[at(p["steps"], x) for x in q], s + ("; " + note if note else ""), p["url"]])
def est(name, per, q, price, note): D.append([name, "", per, *q, *price, note, ""])
dk("Power factor choke L201", "760801403", "Magnetics", 1, "comes wound")
dk("Output choke L501", "760800101", "Magnetics", 1, "comes wound")
dk("Transformer core, E half", "B66295G0000X187", "Magnetics", 1, "clamped on, not wound")
dk("Transformer core, plate", "B66295K0000X187", "Magnetics", 1, "clamped on, not wound")
dk("Series inductor core, E half", "E32/6/20/R-3C95", "Magnetics", 1, "clamped on, not wound")
dk("Series inductor core, plate", "PLT32/20/3.2/R-3C95", "Magnetics", 1, "clamped on, not wound")
est("Gap film 0.46 mm", "Magnetics", (1, 1, 1), (10, 10, 25), "Estimate for the whole order")
dk("Input rectifier chip U101", "TEA2209T/1J", "Other parts", 1, "JLC lists it (C3192295) but has none, so solder it yourself")
dk("Mains fuse, cartridge", "0314015.HXP", "Other parts", 1)
est("Second fuse clip", "Other parts", BUILD, (0.55, 0.55, 0.55), "JLC C206903; the holder needs two clips, the parts list orders one")
est("Sockets and pin headers for the transformer board", "Other parts", BUILD, (0.91, 0.91, 0.91), "LCSC, C92271 C92272 C492421 C492420")
est("Thermostat 85 C and heatsink sensor", "Other parts", BUILD, (3, 3, 2), "Estimate")
est("Mains cord with earthed plug", "Other parts", BUILD, (8, 8, 6), "Estimate")
dk("Heatsink bar, 305 mm", "125349", "Cooling and hardware", 1, "cut into three")
dk("Insulating sheet", "SPK10-0.006-00-11.512", "Cooling and hardware", (1, 1, 3), "one sheet does about nine supplies")
dk("Fan 80 mm, 12 V 0.2 A", "QFR0812MJ-00P0", "Cooling and hardware", 1, "my pick for the costing: 49 CFM in free air; air flow in a box not checked")
dk("Nylon spacer M3 x 11", "MTS-11", "Cooling and hardware", 4)
est("Screws, clamp plates, core clamps", "Cooling and hardware", BUILD, (10, 8, 6), "Estimate")
unit = ()
table(H, ["Item", "Maker's number", "Group", "Buy for 1", "Buy for 5", "Buy for 25", "Each, 1", "Each, 5", "Each, 25", "Cost, 1", "Cost, 5", "Cost, 25", "Price from", "Link"],
      [r[:9] + [f"=D{i}*G{i}", f"=E{i}*H{i}", f"=F{i}*I{i}"] + r[9:] for i, r in enumerate(D, 2)], [38, 24, 20, 8, 8, 8, 10, 10, 10, 11, 11, 11, 50, 60], set(range(7, 13)))
nh = len(D) + 1
# ---- boards, assembly, shipping
A = wb.create_sheet("Boards and assembly"); F = [g["cost"]["standard"] for g in G]
asm = lambda k: [f[k] for f in F]
R = [["Main board, bare", "Boards", 181.84, 181.84, 518.47, "JLC calculator: 345 x 217 mm, 4 layers, 2 oz outside, 1 oz inside, gold finish; 5, 5 and 25 pieces. Ten cost $265.73."],
     ["Transformer board, bare", "Boards", 605.78, 605.78, 926.42, "PCBWay calculator: 73 x 179 mm, 8 layers, 2.4 mm, 2 oz everywhere, gold finish; 5, 5 and 25 pieces. Ten cost $685.87. The thick insulating layers are not in this price; PCBWay reviews it first."],
     ["Assembly: set-up", "Assembly", *asm("setup"), "JLC fee list, Standard assembly"], ["Assembly: stencil", "Assembly", *asm("stencil"), "JLC fee list"],
     ["Assembly: loading 98 part types", "Assembly", *asm("loading"), "JLC fee list, $1.53 for each type"], ["Assembly: surface joints", "Assembly", *asm("joints"), "JLC fee list"],
     ["Assembly: hand-soldered parts", "Assembly", *asm("hand_solder"), "JLC fee list"],
     ["Shipping from JLC", "Shipping", 47, 57, 152, "Estimate from weight; the calculator says $41.47 for 1.6 kg and $49.22 for 3.0 kg"],
     ["Shipping from PCBWay", "Shipping", 26.55, 26.55, 40.28, "PCBWay calculator, DHL"], ["Shipping from DigiKey", "Shipping", 15, 25, 50, "Estimate"]]
table(A, ["Item", "Group", "Order for 1", "Order for 5", "Order for 25", "Price from"], R, [34, 14, 13, 13, 13, 80], {3, 4, 5}); na = len(R) + 1
# ---- summary
S["A1"] = "Cost of the 1000 W supply"; S["A1"].font = Font(bold=True, size=14)
S["A2"] = "US dollars, prices read 2026-12-30. Nothing is ordered. No part is hand-wound: both chokes come wound, and the transformer and series inductor are board copper with clamped-on cores."; S["A2"].alignment = W; S.merge_cells("A2:E2"); S.row_dimensions[2].height = 45
header(S, 4, ["Whole order", "1 supply", "5 supplies", "25 supplies", "What it covers", "Share, 5 supplies"])
for r in range(5, 15): S[f"F{r}"] = f"=C{r}/C$15"; S[f"F{r}"].number_format = "0%"
S["F13"] = None
bq = lambda c: f"=SUM('Board parts'!{c}2:{c}{nq})"
g = lambda c, n: f"=SUMIF('Bought apart'!$C$2:$C${nh},\"{n}\",'Bought apart'!{c}$2:{c}${nh})"
b = lambda c, n: f"=SUMIF('Boards and assembly'!$B$2:$B${na},\"{n}\",'Boards and assembly'!{c}$2:{c}${na})"
rows = [["Parts on the main board", bq("L"), bq("M"), bq("N"), "115 part types with JLC's spares"],
        ["Chokes and ferrite cores", g("J", "Magnetics"), g("K", "Magnetics"), g("L", "Magnetics"), "Bought finished, nothing to wind"],
        ["Other parts", *[g(c, "Other parts") for c in "JKL"], "Rectifier chip, fuse, sockets, thermostat, cord"],
        ["Cooling and hardware", *[g(c, "Cooling and hardware") for c in "JKL"], "Heatsink bar, insulating sheet, fan, spacers, screws"],
        ["Main board, bare", *[f"='Boards and assembly'!{c}2" for c in "CDE"], "JLC, five at least"],
        ["Transformer board, bare", *[f"='Boards and assembly'!{c}3" for c in "CDE"], "PCBWay, five at least"],
        ["Assembly", *[b(c, "Assembly") for c in "CDE"], "JLC fits the main board; two at least"],
        ["Shipping", *[b(c, "Shipping") for c in "CDE"], "Partly estimated"]]
for r, row in enumerate(rows, 5):
    for c, v in enumerate(row, 1): S.cell(r, c, v)
S["A13"] = "Total before import duty"; S["A14"] = "Import duty, estimated"; S["A15"] = "Total with duty"
S["E14"] = "Rate below, on the assembled boards and the transformer boards"
S["A17"] = "Per supply"; header(S, 17, ["Per supply", "1 supply", "5 supplies", "25 supplies", ""])
S["A18"] = "Before import duty"; S["A19"] = "With duty"; S["A20"] = "Supplies built"
S["A22"] = "Import duty rate"; S["B22"] = 0.375; S["B22"].number_format = "0.0%"; S["B22"].font = INP
S["C22"] = "Estimate from a trade article; change it here. JLC's own page gives 35 % or more."
for c, n in zip("BCD", BUILD):
    dkpart = f"SUMIF('Board parts'!$O$2:$O${nq},\"*so DigiKey*\",'Board parts'!N$2:N${nq})" if c == "D" else "0"
    S[c + "13"] = f"=SUM({c}5:{c}12)"; S[c + "14"] = f"=$B$22*({c}5-{dkpart}+{c}9+{c}10+{c}11)"; S[c + "15"] = f"={c}13+{c}14"
    S[c + "20"] = n; S[c + "18"] = f"={c}13/{c}20"; S[c + "19"] = f"={c}15/{c}20"
for r in (*range(5, 16), 18, 19):
    for c in "BCD": S[f"{c}{r}"].number_format = '$#,##0'
for r in (13, 15, 18, 19):
    for c in "ABCD": S[f"{c}{r}"].font = B
notes = ["Not included: enclosure, knobs and display, test equipment, your time, sales tax, and any extra tariff DigiKey adds at checkout.",
         "For one supply, JLC still assembles two main boards, so a second fitted main board is left over with its power parts.",
         "Not in stock now: L201 (22 weeks at DigiKey), the transformer's core plate (due 21 January 2027). For 25 supplies also the two IRM-10-15 modules (17 weeks).",
         "Biggest saving at five supplies: the transformer board. JLC's calculator gives $238.54 for five at 2.0 mm, its thickest, against $605.78 at PCBWay for 2.4 mm. A second version of the board that fits JLC's standard 2.05 mm stack is drawn in xfmr/jlc: 0.51 mm between mains and output, 2.7 W more loss at 200 V 5 A and 0.7 W more at 400 V 2.5 A. A third version uses two stacked 6-layer boards per supply (JLC's standard 1.59 mm stack): $154.11 for the ten boards that five supplies need, $308.16 for fifty, and about the same loss as the first board. It needs S2 and S4 swapped on the main board. JLC has not confirmed either stack. The totals here still use PCBWay.",
         "Ten transformer boards cost $80 more than five, because set-up is most of the price. So spares are cheap."]
for i, t in enumerate(notes, 24): S[f"A{i}"] = t; S.merge_cells(f"A{i}:E{i}"); S[f"A{i}"].alignment = W; S.row_dimensions[i].height = 48
for c, w in zip("ABCDEF", (30, 13, 13, 13, 58, 12)): S.column_dimensions[c].width = w
wb.save(out)

"""rules.py board.kicad_pro board.kicad_dru sides.json: adds what tools/spacing does not make: the insulation between the board's four circuits, as net classes LIVE, OUTPUT, USBSIDE, EARTH and distance rules.
Run after tools/spacing/spacing.py wrote its classes and rules. Assumed: reinforced insulation 8 mm between mains and output and between output and USB, 2.5 mm to earth."""
import json, sys
pro, dru, sides = sys.argv[1:4]; d = json.load(open(pro)); ns = d["net_settings"]; S = json.load(open(sides)); name = {"live": "LIVE", "out": "OUTPUT", "usb": "USBSIDE", "pe": "EARTH"}
base = {k: v for k, v in ns["classes"][0].items()}
ns["classes"] = [c for c in ns["classes"] if c["name"] not in name.values()] + [dict({k: v for k, v in base.items() if k in ("pcb_color", "schematic_color", "line_style", "wire_width", "bus_width")}, name=n, priority=900 + i) for i, n in enumerate(name.values())]
ns["netclass_patterns"] = [p for p in ns.get("netclass_patterns") or [] if p["netclass"] not in name.values()] + [{"netclass": name[s], "pattern": n} for n, s in sorted(S.items())]
r = d["board"]["design_settings"]["rules"]; r["min_copper_edge_clearance"] = .5; r["min_track_width"] = .16; json.dump(d, open(pro, "w"), indent=2)
t = open(dru).read().split("# >>> rules.py")[0]; t += "# >>> rules.py: insulation between the circuits (provisional: insulation class to be confirmed)\n"
for a, b, mm in (("LIVE", "EARTH", 2.5), ("OUTPUT", "EARTH", 2.5), ("LIVE", "OUTPUT", 8), ("OUTPUT", "USBSIDE", 8), ("LIVE", "USBSIDE", 8)):
    t += '(rule "insulation %s to %s"\n\t(constraint clearance (min %smm))\n\t(condition "A.hasNetclass(\'%s\') && B.hasNetclass(\'%s\')"))\n' % (a, b, mm, a, b)
# nets that ride together see 20 V at most between them; pads of one part keep the spacing its package has (the part's own rating covers it)
F = {"FLOAT_A": ["LEG_A", "GH_A", "OH_A", "GOFF301", "BOOT_A"], "FLOAT_C": ["LEG_C", "GH_C", "OH_C", "GOFF303", "BOOT_C"]}
ns["classes"] = [c for c in ns["classes"] if c["name"] not in F and c["name"] != "NOPIN"] + [dict({k: v for k, v in base.items() if k in ("pcb_color", "schematic_color", "line_style", "wire_width", "bus_width")}, name=n, priority=950 + i) for i, n in enumerate(list(F) + ["NOPIN"])]
ns["netclass_patterns"] = [p for p in ns["netclass_patterns"] if p["netclass"] not in F] + [{"netclass": c, "pattern": n} for c in F for n in F[c]] + [{"netclass": "NOPIN", "pattern": "unconnected-*"}]; json.dump(d, open(pro, "w"), indent=2)
for n, cond, mm in [(c, "A.hasNetclass('%s') && B.hasNetclass('%s')" % (c, c), .3) for c in F] + [("pins that connect to nothing", "A.hasNetclass('NOPIN') || B.hasNetclass('NOPIN')", .14), ("pads of one part", "A.Type == 'Pad' && B.Type == 'Pad' && A.Parent == B.Parent", .14)]:
    t += '(rule "%s"\n\t(constraint clearance (min %smm))\n\t(constraint creepage (min %smm))\n\t(condition "%s"))\n' % (n, mm, mm, cond)
open(dru, "w").write(t)

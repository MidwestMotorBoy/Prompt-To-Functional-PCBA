def sym(name, ref, fp, desc, left, right, bottom=(), w=12.7):
    """left / right: lists of (number, name, type) or None for a gap; pins 2.54 mm apart"""
    n = max(len(left), len(right)); top = round((n // 2) * 2.54, 2); eff = "(effects (font (size 1.27 1.27)))"
    y0, y1 = top + 2.54, top - n * 2.54
    L = ['\t(symbol "%s" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)' % name,
         '\t\t(property "Reference" "%s" (at %g %g 0) %s)' % (ref, -w, y0 + 1.27, eff), '\t\t(property "Value" "%s" (at 0 %g 0) %s)' % (name, y0 + 1.27, eff),
         '\t\t(property "Footprint" "%s" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))' % fp,
         '\t\t(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))',
         '\t\t(property "Description" "%s" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))' % desc,
         '\t\t(symbol "%s_0_1" (rectangle (start %g %g) (end %g %g) (stroke (width 0.254) (type default)) (fill (type background))))' % (name, -w, y0, w, y1),
         '\t\t(symbol "%s_1_1"' % name]
    for side, x, ang in ((left, -w - 3.81, 0), (right, w + 3.81, 180)):
        for i, p in enumerate(side):
            if p: L.append('\t\t\t(pin %s line (at %g %g %d) (length 3.81) (name "%s" %s) (number "%s" %s))' % (p[2], x, round(top - i * 2.54, 2), ang, p[1], eff, p[0], eff))
    for i, p in enumerate(bottom):
        L.append('\t\t\t(pin %s line (at %g %g 90) (length 2.54) (name "%s" %s) (number "%s" %s))' % (p[2], round(i * 2.54, 2), y1 - 2.54, p[1], eff, p[0], eff))
    L.append("\t\t)\n\t)"); return "\n".join(L)

out = [sym("CH224A", "U", "Package_SO:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm", "USB PD sink controller, voltage chosen by a resistor on CFG1, ESSOP-10",
           [("1", "VHV", "power_in"), ("8", "VBUS", "passive"), None, ("7", "CC1", "bidirectional"), ("6", "CC2", "bidirectional"), ("4", "DP", "bidirectional"), ("5", "DM", "bidirectional")],
           [("10", "PG", "open_collector"), None, ("9", "CFG1", "passive"), ("2", "CFG2", "passive"), ("3", "CFG3", "passive"), None, ("11", "GND", "power_in")], w=7.62),
       # pin table: TI SLVSET9G (April 2026) figure 5-2 and table 5-1, TPS16630 PWP
       sym("TPS16630PWP", "U", "Package_SO:HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm_Mask2.96x2.96mm", "60 V 6 A electronic fuse, adjustable limit, ramp and voltage window, HTSSOP-20",
           [("1", "IN", "power_in"), ("2", "IN", "passive"), ("3", "IN", "passive"), ("6", "P_IN", "power_in"), None, ("7", "UVLO", "input"), None, ("8", "OVP", "input"), None, ("13", "~{SHDN}", "input"), ("12", "MODE", "input"), ("9", "GND", "power_in"), ("21", "GND", "power_in")],
           [("18", "OUT", "power_out"), ("19", "OUT", "passive"), ("20", "OUT", "passive"), None, ("16", "PGOOD", "open_collector"), ("15", "~{FLT}", "open_collector"), ("14", "IMON", "passive"), None, ("11", "ILIM", "passive"), ("10", "dVdT", "passive"), ("4", "NC", "no_connect"), ("5", "NC", "no_connect"), ("17", "NC", "no_connect")], w=10.16)]
open("rgbpower.kicad_sym", "w").write('(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "make_symbols.py")\n\t(generator_version "10.0")\n' + "\n".join(out) + "\n)\n")

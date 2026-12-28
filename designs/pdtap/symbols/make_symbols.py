"""make_symbols.py: writes pdtap.kicad_sym. Run from this folder; it needs nothing from KiCad.
Two new symbols. TPS22965DSG: TI's load switch (SLVSBJ0F, pin table on p.4, package DSG WSON-8), which KiCad has no symbol for.
Pin 9 is the thermal pad ("Tie to GND"). CH224A: see its comment below. `sym` is the function of designs/usbdev/symbols/make_symbols.py."""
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

out = [sym("TPS22965DSG", "U", "Package_SON:Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm",
           "5.7 V 6 A load switch, 16 mohm, adjustable rise time, quick output discharge, active-high ON, WSON-8",
           [("1", "VIN", "power_in"), ("2", "VIN", "power_in"), ("4", "VBIAS", "power_in"), None, ("3", "ON", "input"), None],
           [("7", "VOUT", "power_out"), ("8", "VOUT", "passive"), None, ("6", "CT", "passive"), ("5", "GND", "power_in"), ("9", "GND", "power_in")], w=7.62),
       # pin table: WCH CH224 datasheet V2.1, tables 4-1 and 4-2 (docs/sourcing/replacements.md section 1); KiCad 10 only has the CH224K
       sym("CH224A", "U", "Package_SO:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm",
           "USB PD sink controller, 32 V input on VHV and VBUS, voltage chosen by a resistor on CFG1, ESSOP-10",
           [("1", "VHV", "power_in"), ("8", "VBUS", "passive"), None, ("7", "CC1", "bidirectional"), ("6", "CC2", "bidirectional"),
            ("4", "DP", "bidirectional"), ("5", "DM", "bidirectional")],
           [("10", "PG", "open_collector"), None, ("9", "CFG1", "passive"), ("2", "CFG2", "passive"), ("3", "CFG3", "passive"), None,
            ("11", "GND", "power_in")], w=7.62)]
print("pdtap.kicad_sym: TPS22965DSG, CH224A")
open("pdtap.kicad_sym", "w").write('(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "make_symbols.py")\n\t(generator_version "10.0")\n'
                                   + "\n".join(out) + "\n)\n")

"""make_symbols.py <KiCad symbols folder>: writes usbdev.kicad_sym. Run from this folder.
Three copies of stock KiCad symbols (and one new symbol, TPS2553DBV) with one change each: the pin that feeds a supply net is typed power_out, so
KiCad's ERC sees every supply pin driven (the sheet drawer places no power flags). Nothing else differs from the stock
symbol, pin numbers and names included.
  USB_C_Receptacle_USB2.0_16P_Source  A1 (GND) and A4 (VBUS): the cable is this board's supply
  D_Schottky_Feed                     K: the diode's cathode feeds the 5 V rail
  R_Feed                              2: the filter resistor feeds ADC_AVDD"""
import sys, re, os
src = sys.argv[1]
MAKE = [("Connector", "USB_C_Receptacle_USB2.0_16P", "USB_C_Receptacle_USB2.0_16P_Source", {"A1", "A4"}),
        ("Device", "D_Schottky", "D_Schottky_Feed", {"1"}), ("Device", "R", "R_Feed", {"2"})]

def block(t, i):
    """the balanced ( ... ) that starts at t[i]"""
    d = 0; q = False; j = i
    while True:
        c = t[j]
        if c == '"' and t[j - 1] != "\\": q = not q
        elif not q and c == "(": d += 1
        elif not q and c == ")":
            d -= 1
            if d == 0: return t[i:j + 1]
        j += 1

out = []
for lib, name, new, pins in MAKE:
    t = open(os.path.join(src, lib + ".kicad_sym")).read()
    i = t.index('(symbol "%s"' % name); s = block(t, i)
    if "(extends" in s: sys.exit("%s extends another symbol: copy the base instead" % name)
    s = s.replace('(symbol "%s' % name, '(symbol "%s' % new)
    s = re.sub(r'\(property "Value" "[^"]*"', '(property "Value" "%s"' % new, s, count=1)
    res, k, n = [], 0, 0
    for m in re.finditer(r"\(pin ", s):
        b = block(s, m.start()); num = re.search(r'\(number "([^"]*)"', b).group(1)
        if num in pins:
            res.append(s[k:m.start()]); res.append(re.sub(r"^\(pin \w+", "(pin power_out", b)); k = m.start() + len(b); n += 1
    res.append(s[k:]); s = "".join(res)
    if n != len(pins): sys.exit("%s: %d of %d pins found" % (name, n, len(pins)))
    out.append("\t" + s)
    print("usbdev.kicad_sym:", new, "power_out on", sorted(pins))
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

# TPS2553 (TI SLVS841G table 5-1, SOT-23-6): KiCad has no symbol for it
out.append(sym("TPS2553DBV", "U", "Package_TO_SOT_SMD:SOT-23-6", "current-limited USB power switch, active-high enable, SOT-23-6",
               [("1", "IN", "power_in"), ("3", "EN", "input"), None, ("2", "GND", "power_in")],
               [("6", "OUT", "power_out"), ("5", "ILIM", "passive"), None, ("4", "~{FAULT}", "open_collector")], w=7.62))
print("usbdev.kicad_sym: TPS2553DBV")
open("usbdev.kicad_sym", "w").write('(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "make_symbols.py")\n\t(generator_version "10.0")\n'
                                    + "\n".join(out) + "\n)\n")

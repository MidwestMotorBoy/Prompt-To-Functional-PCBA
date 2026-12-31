"""make_symbols.py <KiCad symbols folder>: writes usbhub.kicad_sym. Run from this folder.
Three copies of stock KiCad symbols with one change each: the pin that feeds a supply net is typed power_out, so
KiCad's ERC sees every supply pin driven (the sheet drawer places no power flags). Nothing else differs from the stock
symbol, pin numbers and names included.
  USB_C_Receptacle_USB2.0_16P_Source  A1 (GND) and A4 (VBUS): the cable is this board's supply
  FerriteBead_Feed                    2: the bead's far side feeds a rail (5V after the input bead, VDDA33)
  TPS2054D_Feed                       OUT1-OUT4: the switch outputs feed each port's VBUS"""
import sys, re, os
src = sys.argv[1]
MAKE = [("Connector", "USB_C_Receptacle_USB2.0_16P", "USB_C_Receptacle_USB2.0_16P_Source", {"A1", "A4"}),
        ("Device", "FerriteBead_Small", "FerriteBead_Feed", {"2"}),
        ("Power_Management", "TPS2054D", "TPS2054D_Feed", {"15", "14", "11", "10"})]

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
    print("usbhub.kicad_sym:", new, "power_out on", sorted(pins))
open("usbhub.kicad_sym", "w").write('(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "make_symbols.py")\n\t(generator_version "10.0")\n'
                                    + "\n".join(out) + "\n)\n")

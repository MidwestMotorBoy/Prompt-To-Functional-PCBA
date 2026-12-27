"""make_symbols.py <KiCad symbols folder>: writes kvm.kicad_sym. Run from this folder.
Two symbols KiCad does not have, drawn from pin tables:
  TS3DV642   TI SCDS343 pin table (42-pin WQFN, RUA): 12-channel 2:1 switch, used for HDMI
  AO4407A    AOS P-channel MOSFET, SOIC-8: 1-3 source, 4 gate, 5-8 drain
and copies of stock symbols with the supply-feeding pin typed power_out, so ERC sees every supply driven:
  Fuse_Feed, L_Feed (pin 2), Barrel_Jack_Feed (both contacts), USB3_A_Stacked_Sink, USB3_B_Sink, HDMI_A_Sink (5 V contact typed passive:
  the board feeds or only senses it)."""
import sys, re, os
src = sys.argv[1]
MAKE = [("Device", "Fuse", "Fuse_Feed", {"2": "power_out"}), ("Device", "L", "L_Feed", {"2": "power_out"}),
        ("Connector", "Barrel_Jack_Switch", "Barrel_Jack_Feed", {"1": "passive", "2": "power_out"}),
        ("Connector", "USB3_A_Stacked", "USB3_A_Stacked_Sink", {"1": "passive", "10": "passive"}),
        ("Connector", "USB3_B", "USB3_B_Sink", {"1": "passive", "4": "passive"}),
        ("Connector", "HDMI_A", "HDMI_A_Sink", {"18": "passive"})]

def block(t, i):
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
    s = block(t, t.index('(symbol "%s"' % name))
    assert "(extends" not in s, name
    s = s.replace('(symbol "%s' % name, '(symbol "%s' % new)
    s = re.sub(r'\(property "Value" "[^"]*"', '(property "Value" "%s"' % new, s, count=1)
    res, k, n = [], 0, 0
    for m in re.finditer(r"\(pin ", s):
        b = block(s, m.start()); num = re.search(r'\(number "([^"]*)"', b).group(1)
        if num in pins:
            res += [s[k:m.start()], re.sub(r"^\(pin \w+", "(pin " + pins[num], b)]; k = m.start() + len(b); n += 1
    assert n == len(pins), (name, n)
    out.append("\t" + "".join(res) + s[k:])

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
    for side, x, ang in ((left, -w - 2.54, 0), (right, w + 2.54, 180)):
        for i, p in enumerate(side):
            if p: L.append('\t\t\t(pin %s line (at %g %g %d) (length 2.54) (name "%s" %s) (number "%s" %s))' % (p[2], x, round(top - i * 2.54, 2), ang, p[1], eff, p[0], eff))
    for i, p in enumerate(bottom):
        L.append('\t\t\t(pin %s line (at %g %g 90) (length 2.54) (name "%s" %s) (number "%s" %s))' % (p[2], round(i * 2.54, 2), y1 - 2.54, p[1], eff, p[0], eff))
    L.append("\t\t)\n\t)"); return "\n".join(L)

P = "passive"; I = "input"
left = [("1", "VCC", "power_in"), ("2", "EN", I), ("16", "SEL1", I), ("17", "SEL2", I), None] + \
       [(str(5 + 2 * k + d + (1 if k > 1 else 0)), "D%d%s" % (k, "+-"[d]), P) for k in range(4) for d in (0, 1)] + \
       [("3", "SCL", P), ("4", "SDA", P), ("14", "HPD", P), ("15", "CEC", P), None, ("9", "NC", "no_connect"), ("30", "NC", "no_connect")]
right = [(str(38 - 2 * k - d), "D%d%sA" % (k, "+-"[d]), P) for k in range(4) for d in (0, 1)] + \
        [("42", "SCL_A", P), ("41", "SDA_A", P), ("19", "HPD_A", P), ("18", "CEC_A", P), None] + \
        [(str(29 - 2 * k - d), "D%d%sB" % (k, "+-"[d]), P) for k in range(4) for d in (0, 1)] + \
        [("40", "SCL_B", P), ("39", "SDA_B", P), ("21", "HPD_B", P), ("20", "CEC_B", P)]
out.append(sym("TS3DV642", "U", "Package_DFN_QFN:WQFN-42-1EP_3.5x9mm_P0.5mm_EP2.05x7.55mm_ThermalVias",
               "12-channel 1:2 mux/demux, HDMI 2.0, WQFN-42", left, right, [("43", "GND", "power_in")]))
nums = [p[0] for p in left + right if p] + ["43"]; assert sorted(map(int, nums)) == list(range(1, 44)), sorted(map(int, nums))
out.append(sym("AO4407A", "Q", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "P-channel MOSFET 30 V 12 A, SOIC-8",
               [("5", "D", P), ("6", "D", P), ("7", "D", P), ("8", "D", P)], [("1", "S", "power_out"), ("2", "S", P), ("3", "S", P), ("4", "G", I)], w=5.08))
open("kvm.kicad_sym", "w").write('(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "make_symbols.py")\n\t(generator_version "10.0")\n' + "\n".join(out) + "\n)\n")
print("kvm.kicad_sym:", len(out), "symbols")

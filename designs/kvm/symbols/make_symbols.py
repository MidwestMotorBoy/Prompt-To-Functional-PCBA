"""make_symbols.py <KiCad symbols folder>: writes kvm.kicad_sym. Run from this folder.
Four symbols KiCad does not have, drawn from pin tables:
  TS3DV642   TI SCDS343 pin table (42-pin WQFN, RUA): 12-channel 2:1 switch, used for HDMI
  TPS56637   TI SLVSEG1A page 3 (10-pin VQFN-HR, RPA): 6 A buck
  HD3SS3220  TI SLLSES1E section 4 (30-pin WQFN, RNH): USB-C port controller with a SuperSpeed 2:1 switch
  AO4407A    AOS P-channel MOSFET, SOIC-8: 1-3 source, 4 gate, 5-8 drain
and copies of stock symbols with the supply-feeding pin typed power_out, so ERC sees every supply driven:
  Fuse_Feed, L_Feed (pin 2), Barrel_Jack_Feed (both contacts), HDMI_A_Sink (5 V contact typed passive:
  the board feeds or only senses it)."""
import sys, re, os
src = sys.argv[1]
MAKE = [("Device", "Fuse", "Fuse_Feed", {"2": "power_out"}), ("Device", "L", "L_Feed", {"2": "power_out"}),
        ("Connector", "Barrel_Jack_Switch", "Barrel_Jack_Feed", {"1": "passive", "2": "power_out"}),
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
    for side, x, ang in ((left, -w - 3.81, 0), (right, w + 3.81, 180)):
        for i, p in enumerate(side):
            if p: L.append('\t\t\t(pin %s line (at %g %g %d) (length 3.81) (name "%s" %s) (number "%s" %s))' % (p[2], x, round(top - i * 2.54, 2), ang, p[1], eff, p[0], eff))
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
out.append(sym("TPS56637", "U", "kvm:Texas_RPA0010A_VQFN-HR-10_3x3mm_P0.5mm", "4.5-28 V input, 6 A synchronous buck, 500 kHz, VQFN-HR-10",
               [("8", "VIN", "power_in"), ("1", "EN", I), ("10", "MODE", I), ("4", "PG", "open_collector")],
               [("7", "BOOT", P), ("6", "SW", "output"), ("2", "FB", I), ("5", "NC", "no_connect")],
               [("3", "AGND", "power_in"), ("9", "PGND", "power_in")], w=7.62))
O = "open_collector"
left = [("30", "VDD5", "power_in"), ("8", "VCC33", "power_in"), None, ("6", "TX+", P), ("7", "TX-", P), ("9", "RX+", P), ("10", "RX-", P), None,
        ("4", "PORT", I), ("22", "ADDR", I), ("3", "CURRENT_MODE", I), ("29", "ENn_CC", I), ("12", "ENn_MUX", I), ("27", "ID", O)]
right = [("5", "VBUS_DET", I), ("2", "CC1", P), ("1", "CC2", P), None, ("17", "TX1+", P), ("16", "TX1-", P), ("15", "RX1+", P), ("14", "RX1-", P), None,
         ("21", "TX2+", P), ("20", "TX2-", P), ("19", "RX2+", P), ("18", "RX2-", P), None,
         ("11", "DIR", O), ("23", "INT_N/OUT3", O), ("24", "VCONN_FAULT_N", O), ("25", "SDA/OUT1", O), ("26", "SCL/OUT2", O)]
nums = [p[0] for p in left + right if p] + ["13", "28", "31"]; assert sorted(map(int, nums)) == list(range(1, 32))
out.append(sym("HD3SS3220", "U", "Package_DFN_QFN:Texas_RNH0030A_WQFN-30-1EP_2.5x4.5mm_P0.4mm_EP1.2x3.2mm_ThermalVias", "USB-C port controller with SuperSpeed 2:1 switch, WQFN-30",
               left, right, [("13", "GND", "power_in"), ("28", "GND", "power_in"), ("31", "GND", "power_in")], w=15.24))
open("kvm.kicad_sym", "w").write('(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "make_symbols.py")\n\t(generator_version "10.0")\n' + "\n".join(out) + "\n)\n")
print("kvm.kicad_sym:", len(out), "symbols")

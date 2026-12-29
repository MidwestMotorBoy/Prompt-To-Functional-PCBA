"""make_symbols.py: writes acdc1k.kicad_sym. Run from this folder. Pin names and numbers from the makers' data sheets:
UCC28180 SLUSBQ5D section 6, UCC28951 SLUSDB2B section 4, AMC1311B SBAS786C table 6-1, PA1005 (Pulse: primary 8-7, secondary 1-3)."""
F = '(effects (font (size 1.27 1.27)))'
def pin(num, name, typ, x, y, ang, l=2.54, hide=False): return f'\t\t\t(pin {typ} line (at {x:.2f} {y:.2f} {ang}) (length {l}) {"(hide yes) " if hide else ""}(name "{name}" {F}) (number "{num}" {F}))\n'
def prop(k, v, x, y, hide=False): return f'\t\t(property "{k}" "{v}" (at {x} {y} 0) {"(hide yes) " if hide else ""}{F})\n'
def sym(name, ref, fp, ds, desc, body, pins, head="", ry=0, vy=0):
    return (f'\t(symbol "{name}" {head}(exclude_from_sim no) (in_bom yes) (on_board yes)\n' + prop("Reference", ref, 0, ry) + prop("Value", name, 0, vy)
            + prop("Footprint", fp, 0, 0, True) + prop("Datasheet", ds, 0, 0, True) + prop("Description", desc, 0, 0, True)
            + f'\t\t(symbol "{name}_0_1" {body})\n\t\t(symbol "{name}_1_1"\n{pins}\t\t)\n\t)\n')
def ic(name, fp, ds, desc, left, right, bot, h, W=10.16):
    X = W + 2.54
    p = "".join(pin(n, m, t, -X, y, 0) for n, m, t, y in left) + "".join(pin(n, m, t, X, y, 180) for n, m, t, y in right) + "".join(pin(n, m, t, x, -h - 2.54, 90) for n, m, t, x in bot)
    return sym(name, "U", fp, ds, desc, f'(rectangle (start {-W} {h}) (end {W} {-h}) (stroke (width 0.254) (type default)) (fill (type background)))', p, ry=h + 1.27, vy=-h - 6.35)
s = '(kicad_symbol_lib (version 20251024) (generator "make_symbols.py") (generator_version "10.0")\n'
TI = "https://www.ti.com/lit/ds/symlink/"
s += ic("UCC28180", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", TI + "ucc28180.pdf", "Continuous-current power factor controller, 18 to 250 kHz",
        [("7", "VCC", "power_in", 7.62), ("6", "VSENSE", "input", 2.54), ("3", "ISENSE", "input", -2.54), ("4", "FREQ", "passive", -7.62)], [("8", "GATE", "output", 7.62), ("5", "VCOMP", "passive", 0), ("2", "ICOMP", "passive", -5.08)], [("1", "GND", "power_in", 0)], 10.16)
L = [("23", "VDD", "power_in"), ("1", "VREF", "power_out"), ("2", "EA+", "input"), ("3", "EA-", "input"), ("4", "COMP", "passive"), ("5", "SS/EN", "passive"), ("15", "CS", "input"), ("14", "ADEL", "input"), ("13", "ADELEF", "input"), ("12", "DCM", "input")]
Rr = [("22", "OUTA", "output"), ("21", "OUTB", "output"), ("20", "OUTC", "output"), ("19", "OUTD", "output"), ("18", "OUTE", "output"), ("17", "OUTF", "output"), ("16", "SYNC", "bidirectional"), ("6", "DELAB", "passive"), ("7", "DELCD", "passive"), ("8", "DELEF", "passive"), ("9", "TMIN", "passive"), ("10", "RT", "passive"), ("11", "RSUM", "passive")]
s += ic("UCC28951", "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", TI + "ucc28951.pdf", "Phase-shifted full-bridge controller", [(n, m, t, 15.24 - 2.54 * i) for i, (n, m, t) in enumerate(L)], [(n, m, t, 15.24 - 2.54 * i) for i, (n, m, t) in enumerate(Rr)], [("24", "GND", "power_in", 0)], 17.78, 12.7)
s += ic("AMC1311B", "Package_SO:SOIC-8_7.5x5.85mm_P1.27mm", TI + "amc1311.pdf", "Reinforced isolated amplifier, 0 to 2 V in, gain 1",
        [("1", "VDD1", "power_in", 5.08), ("2", "IN", "input", 2.54), ("3", "SHTDN", "input", 0), ("4", "GND1", "power_in", -5.08)], [("8", "VDD2", "power_in", 5.08), ("7", "OUTP", "output", 2.54), ("6", "OUTN", "output", 0), ("5", "GND2", "power_in", -5.08)], [], 7.62)
def coil(x, ys, side): return "".join(f' (arc (start {x} {y}) (mid {x + side * 1.27} {y - 1.27}) (end {x} {y - 2.54}) (stroke (width 0.254) (type default)) (fill (type none)))' for y in ys)
line = lambda *p: "(polyline (pts " + " ".join(f"(xy {x} {y})" for x, y in p) + ") (stroke (width 0.254) (type default)) (fill (type none)))"
dot = lambda x, y: f" (circle (center {x} {y}) (radius 0.4) (stroke (width 0.254) (type default)) (fill (type outline)))"
body = (coil(-2.54, (5.08, 2.54, 0, -2.54), 1) + coil(2.54, (5.08, 2.54, 0, -2.54), -1) + " " + line((-.5, 6), (-.5, -6)) + " " + line((.5, 6), (.5, -6)) + dot(-1.9, 5.9) + dot(1.9, 5.9)).strip()
pp = lambda nums, name, x, y, a: "".join(pin(n, name, "passive", x, y, a, 5.08, i > 0) for i, n in enumerate(nums))
nc = lambda nums: "".join(pin(n, "NC", "no_connect", 0, 0, 90, 0, True) for n in nums)
row = lambda a, b: tuple(str(k) for k in range(a, b + 1))
b3 = (coil(-2.54, (7.62, 5.08, 2.54, 0, -2.54, -5.08), 1) + coil(2.54, (10.16, 7.62, 5.08), -1) + coil(2.54, (-2.54, -5.08, -7.62), -1) + " " + line((-.5, 11), (-.5, -11)) + " " + line((.5, 11), (.5, -11)) + dot(-1.9, 8.4) + dot(1.9, 10.9) + dot(1.9, -1.8)).strip()
s += sym("T_PLANAR", "T", "acdc1k:MagneticsBoard_ELP64", "~", "Transformer board: 8 turns to 5 + 5 turns of board copper on an ELP64 ferrite, with a 4 uH series inductor", b3, pp(row(1, 8), "P1", -7.62, 7.62, 0) + pp(row(9, 16), "P2", -7.62, -7.62, 0) + pp(row(17, 22), "S1", 7.62, 10.16, 180) + pp(row(23, 28), "S2", 7.62, 2.54, 180) + pp(row(29, 34), "S3", 7.62, -2.54, 180) + pp(row(35, 40), "S4", 7.62, -10.16, 180), ry=13.97, vy=-13.97)
s += ic("TEA2209T", "Package_SO:SO-16_3.9x9.9mm_P1.27mm", "https://www.nxp.com/docs/en/data-sheet/TEA2209T.pdf", "Active bridge rectifier controller",
        [("14", "VR", "power_in", 12.7), ("1", "L", "input", 7.62), ("10", "R", "input", 2.54), ("6", "VCC", "passive", -5.08), ("7", "GND", "power_in", -12.7)], [("2", "VCCHL", "passive", 12.7), ("3", "GATEHL", "output", 10.16), ("11", "VCCHR", "passive", 5.08), ("12", "GATEHR", "output", 2.54), ("5", "GATELL", "output", -5.08), ("8", "GATELR", "output", -10.16)], [], 15.24).replace('\t\t)\n\t)\n', nc(("4", "9", "13")) + '\t\t)\n\t)\n')
s += sym("PA1005", "T", "Transformer_SMD:Transformer_CurrentSense_8.4x7.2mm", "~", "Current transformer 1 to 100, 20 A", body, pin("8", "P1", "passive", -7.62, 5.08, 0, 5.08) + pin("7", "P2", "passive", -7.62, -5.08, 0, 5.08) + pin("1", "S1", "passive", 7.62, 5.08, 180, 5.08) + pin("3", "S2", "passive", 7.62, -5.08, 180, 5.08) + nc(("2", "4", "5", "6")), ry=8.89, vy=-8.89)
open("acdc1k.kicad_sym", "w").write(s + ")\n")

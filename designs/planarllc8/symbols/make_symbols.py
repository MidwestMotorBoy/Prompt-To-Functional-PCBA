"""make_symbols.py: writes planarllc.kicad_sym. Run from this folder. Pin names and numbers from TI's data sheets:
UCC27201A SLUSAF9C table 4-1, UCC24624 SLUSD48C section 6, LMR38010 SNVSC73B table 6-1. T_PCB and L_PCB2 are parts made of board copper."""
F = '(effects (font (size 1.27 1.27)))'
def pin(num, name, typ, x, y, ang, l=2.54): return f'\t\t\t(pin {typ} line (at {x:.2f} {y:.2f} {ang}) (length {l}) (name "{name}" {F}) (number "{num}" {F}))\n'
def prop(k, v, x, y, hide=False): return f'\t\t(property "{k}" "{v}" (at {x} {y} 0) {"(hide yes) " if hide else ""}{F})\n'
def sym(name, ref, fp, ds, desc, body, pins, head="", ry=0, vy=0):
    return (f'\t(symbol "{name}" {head}(exclude_from_sim no) (in_bom yes) (on_board yes)\n' + prop("Reference", ref, 0, ry) + prop("Value", name, 0, vy)
            + prop("Footprint", fp, 0, 0, True) + prop("Datasheet", ds, 0, 0, True) + prop("Description", desc, 0, 0, True)
            + f'\t\t(symbol "{name}_0_1" {body})\n\t\t(symbol "{name}_1_1"\n{pins}\t\t)\n\t)\n')
W = 10.16; X = W + 2.54
def ic(name, fp, ds, desc, left, right, bot, h):
    p = "".join(pin(n, m, t, -X, y, 0) for n, m, t, y in left) + "".join(pin(n, m, t, X, y, 180) for n, m, t, y in right) + "".join(pin(n, m, t, x, -h - 2.54, 90) for n, m, t, x in bot)
    return sym(name, "U", fp, ds, desc, f'(rectangle (start {-W} {h}) (end {W} {-h}) (stroke (width 0.254) (type default)) (fill (type background)))', p, ry=h + 1.27, vy=-h - 6.35)
s = '(kicad_symbol_lib (version 20251024) (generator "make_symbols.py") (generator_version "10.0")\n'
SO = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"; TI = "https://www.ti.com/lit/ds/symlink/"
s += ic("UCC27201A", SO, TI + "ucc27201a.pdf", "120 V boot, 3 A half-bridge driver, TTL inputs", [("1", "VDD", "power_in", 5.08), ("5", "HI", "input", 0), ("6", "LI", "input", -5.08)], [("2", "HB", "passive", 5.08), ("3", "HO", "output", 2.54), ("4", "HS", "passive", 0), ("8", "LO", "output", -5.08)], [("7", "VSS", "power_in", 0)], 7.62)
s += ic("UCC24624", SO, TI + "ucc24624.pdf", "Dual synchronous rectifier controller for LLC converters", [("4", "VD1", "input", 5.08), ("6", "VD2", "input", 0), ("5", "VSS", "passive", -5.08)], [("7", "VDD", "power_in", 7.62), ("3", "REG", "power_out", 5.08), ("1", "VG1", "output", 0), ("8", "VG2", "output", -5.08)], [("2", "PGND", "power_in", 0)], 10.16)
s += ic("LMR38010", "Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias", TI + "lmr38010.pdf", "4.2 V to 80 V, 1 A synchronous buck", [("3", "VIN", "power_in", 5.08), ("2", "EN", "input", 0), ("4", "RT/SYNC", "passive", -5.08)], [("7", "BOOT", "passive", 5.08), ("8", "SW", "output", 2.54), ("5", "FB", "input", -2.54), ("6", "PG", "open_collector", -5.08)], [("1", "GND", "power_in", -2.54), ("9", "EP", "power_in", 2.54)], 7.62)
def coil(x, ys, side): return "".join(f' (arc (start {x} {y}) (mid {x + side * 1.27} {y - 1.27}) (end {x} {y - 2.54}) (stroke (width 0.254) (type default)) (fill (type none)))' for y in ys)
line = lambda *p: "(polyline (pts " + " ".join(f"(xy {x} {y})" for x, y in p) + ") (stroke (width 0.254) (type default)) (fill (type none)))"
body = coil(-2.54, (5.08, 2.54, 0, -2.54), 1) + coil(2.54, (7.62, 5.08), -1) + coil(2.54, (-2.54, -5.08), -1) + " " + line((-.5, 7), (-.5, -7)) + " " + line((.5, 7), (.5, -7)) + " " + line((2.54, 2.54), (2.54, -2.54))
s += sym("T_PCB", "T", "planarllc:T_PCB_E22_4T_2x2T", "~", "Transformer made of board copper, 4 turns to 2 + 2 turns, on a planar ferrite core", body.strip(), pin("1", "P1", "passive", -7.62, 5.08, 0, 5.08) + pin("2", "P2", "passive", -7.62, -5.08, 0, 5.08) + pin("3", "D1", "passive", 7.62, 7.62, 180, 5.08) + pin("4", "CT", "passive", 7.62, 0, 180, 5.08) + pin("5", "D2", "passive", 7.62, -7.62, 180, 5.08), ry=10.16, vy=-10.16)
arcs = "".join(f' (arc (start {x} 0) (mid {x + 1.27} 1.27) (end {x + 2.54} 0) (stroke (width 0.254) (type default)) (fill (type none)))' for x in (-3.81, -1.27, 1.27))
s += sym("L_PCB2", "L", "planarllc:L_PCB_E22_2T", "~", "Inductor made of board copper around a planar ferrite core", arcs.strip() + " " + line((-3.81, 1.9), (3.81, 1.9)) + " " + line((-3.81, 2.4), (3.81, 2.4)), pin("1", "1", "passive", -6.35, 0, 0) + pin("2", "2", "passive", 6.35, 0, 180), head="(pin_names (hide yes)) ", ry=3.81, vy=-2.54)
open("planarllc.kicad_sym", "w").write(s + ")\n")

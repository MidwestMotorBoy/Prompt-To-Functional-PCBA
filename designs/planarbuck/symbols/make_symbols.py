"""make_symbols.py: writes planarbuck.kicad_sym. Run from this folder.
LM61460 (RJR, 14 pins): pin names and numbers from TI SNVSBD5D table 6-1, page 3.
L_PCB: inductor made of board copper; pins 1 and 2 are the footprint's end pads."""
F = '(effects (font (size 1.27 1.27)))'
def pin(num, name, typ, x, y, ang, l=2.54): return f'\t\t\t(pin {typ} line (at {x:.2f} {y:.2f} {ang}) (length {l}) (name "{name}" {F}) (number "{num}" {F}))\n'
def prop(k, v, x, y, hide=False): return f'\t\t(property "{k}" "{v}" (at {x} {y} 0) {"(hide yes) " if hide else ""}{F})\n'
def sym(name, ref, fp, ds, desc, body, pins, head="", ry=0, vy=0):
    return (f'\t(symbol "{name}" {head}(exclude_from_sim no) (in_bom yes) (on_board yes)\n' + prop("Reference", ref, 0, ry) + prop("Value", name, 0, vy)
            + prop("Footprint", fp, 0, 0, True) + prop("Datasheet", ds, 0, 0, True) + prop("Description", desc, 0, 0, True)
            + f'\t\t(symbol "{name}_0_1" {body})\n\t\t(symbol "{name}_1_1"\n{pins}\t\t)\n\t)\n')
W = 10.16; X = W + 2.54
left = [("8", "VIN1", "power_in", 10.16), ("12", "VIN2", "power_in", 7.62), ("7", "EN/SYNC", "input", 2.54), ("6", "RT", "passive", 0), ("5", "PGOOD", "open_collector", -5.08), ("2", "VCC", "power_out", -10.16)]
right = [("14", "CBOOT", "passive", 10.16), ("13", "RBOOT", "passive", 7.62), ("10", "SW", "output", 2.54), ("1", "BIAS", "input", -2.54), ("4", "FB", "input", -7.62)]
bot = [("3", "AGND", "power_in", -5.08), ("9", "PGND1", "power_in", 0), ("11", "PGND2", "power_in", 5.08)]
p = "".join(pin(n, m, t, -X, y, 0) for n, m, t, y in left) + "".join(pin(n, m, t, X, y, 180) for n, m, t, y in right) + "".join(pin(n, m, t, x, -15.24, 90) for n, m, t, x in bot)
box = f'(rectangle (start {-W} 12.7) (end {W} -12.7) (stroke (width 0.254) (type default)) (fill (type background)))'
s = '(kicad_symbol_lib (version 20251024) (generator "make_symbols.py") (generator_version "10.0")\n'
s += sym("LM61460", "U", "planarbuck:VQFN-HR-14_RJR_3.5x4mm", "https://www.ti.com/lit/ds/symlink/lm61460.pdf", "3 V to 36 V, 6 A synchronous buck, 200 kHz to 2.2 MHz", box, p, ry=13.97, vy=-13.97 - 5.08)
arcs = "".join(f' (arc (start {x} 0) (mid {x + 1.27} 1.27) (end {x + 2.54} 0) (stroke (width 0.254) (type default)) (fill (type none)))' for x in (-3.81, -1.27, 1.27))
core = ' (polyline (pts (xy -3.81 1.9) (xy 3.81 1.9)) (stroke (width 0.254) (type default)) (fill (type none))) (polyline (pts (xy -3.81 2.4) (xy 3.81 2.4)) (stroke (width 0.254) (type default)) (fill (type none)))'
s += sym("L_PCB", "L", "planarbuck:L_PCB_E14_3T", "~", "Inductor made of board copper around a planar ferrite core", arcs.strip() + core, pin("1", "1", "passive", -6.35, 0, 0) + pin("2", "2", "passive", 6.35, 0, 180), head="(pin_names (hide yes)) ", ry=3.81, vy=-2.54)
open("planarbuck.kicad_sym", "w").write(s + ")\n")

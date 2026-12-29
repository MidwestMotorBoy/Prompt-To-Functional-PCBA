"""make_symbols.py: writes hbridge.kicad_sym (symbols KiCad's own library does not have). Run from this folder.
DRV8701P (TI, VQFN-24 RGE): pin numbers and names from the datasheet's pin function table (TI document viewer,
SLVSCX5 / ZHCSDO0A section 6, read 2026-12-15). Pins 14 and 15 of the P version checked in the PDF, SLVSCX5B p.3, 2026-12-27. Pin types as the table gives them."""
L, R, B = [], [], []
# (number, name, type) per side, top to bottom
L = [("1", "VM", "power_in"), ("2", "VCP", "passive"), ("3", "CPH", "passive"), ("4", "CPL", "passive"),
     ("7", "AVDD", "power_out"), ("8", "DVDD", "power_out"), (None,) * 3,
     ("13", "~{SLEEP}", "input"), ("15", "IN1", "input"), ("14", "IN2", "input"), ("12", "IDRIVE", "input"), ("6", "VREF", "input"),
     ("9", "~{FAULT}", "open_collector"), ("10", "SNSOUT", "open_collector"), ("11", "SO", "output")]
R = [("17", "GH1", "output"), ("18", "SH1", "input"), ("19", "GL1", "output"), (None,) * 3,
     ("24", "GH2", "output"), ("23", "SH2", "input"), ("22", "GL2", "output"), (None,) * 3,
     ("21", "SP", "input"), ("20", "SN", "input")]
B = [("5", "GND", "power_in"), ("16", "GND", "power_in"), ("25", "GND", "power_in")]
H = 2.54 * (max(len(L), len(R)) + 1) / 2; W = 10.16

def font(): return '(effects (font (size 1.27 1.27)))'
def pin(num, name, typ, x, y, ang):
    return f'\t\t\t(pin {typ} line (at {x:.2f} {y:.2f} {ang}) (length 2.54) (name "{name}" {font()}) (number "{num}" {font()}))\n'
def prop(k, v, x, y, hide=False):
    return f'\t\t(property "{k}" "{v}" (at {x} {y} 0) {"(hide yes) " if hide else ""}{font()})\n'

pins = ""
top = 2.54 * round(H / 2.54)
for i, p in enumerate(L):
    if p[0]: pins += pin(p[0], p[1], p[2], -W - 2.54, top - 2.54 * (i + 1), 0)
for i, p in enumerate(R):
    if p[0]: pins += pin(p[0], p[1], p[2], W + 2.54, top - 2.54 * (i + 1), 180)
bot = top - 2.54 * (max(len(L), len(R)) + 1)
for i, p in enumerate(B):
    pins += pin(p[0], p[1], p[2], -2.54 + 2.54 * i, bot - 2.54, 90)
name = "DRV8701P"
s = (f'(kicad_symbol_lib (version 20251024) (generator "make_symbols.py") (generator_version "10.0")\n'
     f'\t(symbol "{name}" (exclude_from_sim no) (in_bom yes) (on_board yes)\n'
     + prop("Reference", "U", -W, top + 1.27) + prop("Value", name, W - 5, top + 1.27)
     + prop("Footprint", "Package_DFN_QFN:VQFN-24-1EP_4x4mm_P0.5mm_EP2.45x2.45mm", 0, 0, True)
     + prop("Datasheet", "https://www.ti.com/lit/gpn/drv8701", 0, 0, True)
     + prop("Description", "Brushed DC motor full-bridge gate driver, IN1/IN2 PWM interface, 5.9-45 V, charge pump, shunt amplifier, VQFN-24", 0, 0, True)
     + f'\t\t(symbol "{name}_0_1" (rectangle (start {-W} {top}) (end {W} {bot}) (stroke (width 0.254) (type default)) (fill (type background))))\n'
     + f'\t\t(symbol "{name}_1_1"\n{pins}\t\t)\n\t)\n)\n')
open("hbridge.kicad_sym", "w").write(s)
print("hbridge.kicad_sym:", name)

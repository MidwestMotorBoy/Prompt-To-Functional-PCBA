"""make_symbols.py: writes hvboost.kicad_sym (symbols KiCad's own library does not have). Run from this folder.
MJD340 (onsemi, DPAK): 300 V NPN, pin 1 base, pin 2 and tab collector, pin 3 emitter (UNVERIFIED from memory: the
usual DPAK transistor order; check against the datasheet's pin drawing). The footprint TO-252-2 has pads 1, 2 (tab), 3."""
W = 5.08
def font(): return '(effects (font (size 1.27 1.27)))'
def pin(num, name, typ, x, y, ang):
    return f'\t\t\t(pin {typ} line (at {x:.2f} {y:.2f} {ang}) (length 2.54) (name "{name}" {font()}) (number "{num}" {font()}))\n'
def prop(k, v, x, y, hide=False):
    return f'\t\t(property "{k}" "{v}" (at {x} {y} 0) {"(hide yes) " if hide else ""}{font()})\n'
name = "MJD340"
pins = pin("1", "B", "input", -W - 2.54, 0, 0) + pin("2", "C", "passive", W + 2.54, 2.54, 180) + pin("3", "E", "passive", W + 2.54, -2.54, 180)
s = (f'(kicad_symbol_lib (version 20251024) (generator "make_symbols.py") (generator_version "10.0")\n'
     f'\t(symbol "{name}" (exclude_from_sim no) (in_bom yes) (on_board yes)\n'
     + prop("Reference", "Q", -W, 6.35) + prop("Value", name, W - 5, 6.35)
     + prop("Footprint", "Package_TO_SOT_SMD:TO-252-2", 0, 0, True)
     + prop("Datasheet", "https://www.onsemi.com/pdf/datasheet/mjd340-d.pdf", 0, 0, True)
     + prop("Description", "0.5 A 300 V NPN high-voltage power transistor, DPAK", 0, 0, True)
     + f'\t\t(symbol "{name}_0_1" (rectangle (start {-W} 5.08) (end {W} -5.08) (stroke (width 0.254) (type default)) (fill (type background))))\n'
     + f'\t\t(symbol "{name}_1_1"\n{pins}\t\t)\n\t)\n)\n')
# ES1G (400 V 1 A ultrafast, SMA): its own symbol so that its limits file is not shared with every Device:D. Pad 1 cathode.
d = ('\t(symbol "ES1G" (pin_numbers (hide yes)) (pin_names (offset 1.016) (hide yes)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n'
     + prop("Reference", "D", 0, 2.54) + prop("Value", "ES1G", 0, -2.54)
     + prop("Footprint", "Diode_SMD:D_SMA", 0, 0, True) + prop("Datasheet", "~", 0, 0, True)
     + prop("Description", "400 V 1 A ultrafast recovery rectifier, SMA", 0, 0, True)
     + '\t\t(symbol "ES1G_0_1" (polyline (pts (xy -1.27 1.27) (xy -1.27 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))'
     + ' (polyline (pts (xy 1.27 0) (xy -1.27 0)) (stroke (width 0) (type default)) (fill (type none)))'
     + ' (polyline (pts (xy 1.27 1.27) (xy 1.27 -1.27) (xy -1.27 0) (xy 1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none))))\n'
     + '\t\t(symbol "ES1G_1_1"\n' + pin("1", "K", "passive", -3.81, 0, 0).replace("(length 2.54)", "(length 2.54)") + pin("2", "A", "passive", 3.81, 0, 180) + '\t\t)\n\t)\n')
# AO4485 (AOS, SO-8): 40 V P-FET. Pins 1-3 source, 4 gate, 5-8 drain (AOS data sheet pin drawing read as text; the common SO-8
# order). Pin 1 is typed power_out: V12 is fed through this part. "PMOS" in the name: tools/bringup reads the channel type from it.
q = "AO4485_PMOS"
qp = "".join(pin(str(n), "S", "power_out" if n == 1 else "passive", W + 2.54, 5.08 - 2.54 * n, 180) for n in (1, 2, 3)) \
   + pin("4", "G", "input", W + 2.54, -5.08, 180) + "".join(pin(str(n), "D", "passive", -W - 2.54, 5.08 - 2.54 * (n - 5), 0) for n in (5, 6, 7, 8))
d += (f'\t(symbol "{q}" (exclude_from_sim no) (in_bom yes) (on_board yes)\n' + prop("Reference", "Q", -W, 8.89) + prop("Value", "AO4485", W - 5, 8.89)
      + prop("Footprint", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", 0, 0, True) + prop("Datasheet", "https://www.aosmd.com/res/datasheets/AO4485.pdf", 0, 0, True)
      + prop("Description", "-40 V 15 mohm P-channel MOSFET, SO-8", 0, 0, True)
      + f'\t\t(symbol "{q}_0_1" (rectangle (start {-W} 7.62) (end {W} -7.62) (stroke (width 0.254) (type default)) (fill (type background))))\n'
      + f'\t\t(symbol "{q}_1_1"\n{qp}\t\t)\n\t)\n')
s = s[:-2] + d + ")\n"
open("hvboost.kicad_sym", "w").write(s)
print("hvboost.kicad_sym:", name, "ES1G", q)

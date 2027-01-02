"""rgbedge: contact board, one on each side of a park tile. Three spring pins and three bare pads meet the neighbour's; three wires go to the
LED board, where the side's switch sits (designs/rgbtile). GND at 6 mm, DETECT at 11, 15 V at 16: a 15 V pin has to slide 7.8 mm to touch a ground pad.
The DETECT pin is ground through 10k, so it is harmless on any pad. README.md in designs/rgbtile covers the whole set."""
import sys
from kernel import *
gnd, edge, det, pull = Net("GND"), Net("15V_EDGE"), Net("DETECT"), Net("HERE")
volts(0, gnd); declare(edge, kind="power", current_a=1.5, max_v=17.4, normal_v=15); volts(17.4, det, pull)
SIDE = ((1, 6, gnd, gnd), (2, 11, pull, det), (3, 16, edge, edge))          # number, distance from the middle in mm, pin net, pad net
with block("Contacts"):
    section("Wires to the LED board")
    for k, n, v in ((1, det, "DETECT"), (2, gnd, "GND"), (3, edge, "15V")): part("Connector", "Conn_01x01_Pin", f"W{k}", v, "rgbset:WirePad_3x4mm", LCSC="", MPN="", Notes="bare pad on the back for a soldered wire")[1] += n
    section("Spring pins")
    for k, mm, n, _ in SIDE: part("Connector", "Conn_01x01_Pin", f"P{k}", f"pin {mm} mm", "rgbset:PogoPin_BWCD-L5.0W2.0H2.5", LCSC="C2826549", MPN="BWCD-L5.0W2.0H2.5")[1] += n
    R("R1", "10k 1%", "0402", pull, gnd, LCSC="C25744", MPN="0402WGF1002TCE", Notes="0402 so that nothing on the outer face is taller than 0.4 mm; 15 V across it is 0.03 W")
    section("Bare pads")
    for k, mm, _, n in SIDE: part("Connector", "TestPoint", f"TP{k}", f"pad {mm} mm", "rgbset:ContactPad_D3.4mm")[1] += n
if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

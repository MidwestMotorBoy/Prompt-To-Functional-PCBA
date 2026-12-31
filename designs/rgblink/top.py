"""rgblink: board B of the linked light set. A dog-bone board that joins two tiles: two five-pin headers, facing pins joined straight
across (15 V, ground, data, ground, 15 V), so it works either way round. No other parts. README.md in designs/rgbtile covers the whole set."""
import sys
from kernel import *
gnd, bus, wire = Net("GND"), Net("15V"), Net("DATA")
volts(0, gnd); volts(3.6, wire); declare(bus, kind="power", current_a=3.0, max_v=17.4, normal_v=15)
with block("Link"):
    section("Two headers, facing pins joined")
    for k in (1, 2):
        j = part("Connector_Generic", "Conn_01x05", f"J{k}", "TILE", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical_SMD_Pin1Left", LCSC="C2979991", MPN="PZ254VS-11-05-A", Notes="surface mount, 2.5 mm base, 6 mm pins")
        j[1] += bus; j[2] += gnd; j[3] += wire; j[4] += gnd; j[5] += bus
if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

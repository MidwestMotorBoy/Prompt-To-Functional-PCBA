"""rgbedge: contact board, one on each side of a park tile. Six spring pins and six bare pads meet the neighbour's; a P-channel switch keeps
the 15 V pins dead until the neighbour has been there about a second. Simulated in designs/rgbtile/sim/seam_switch.py. README.md in designs/rgbtile covers the whole set."""
import sys
from kernel import *
gnd, bus, edge, data = Net("GND"), Net("15V"), Net("15V_EDGE"), Net("DATA")
volts(0, gnd); volts(3.6, data)
declare(bus, kind="power", current_a=3.0, max_v=17.4, normal_v=15); declare(edge, kind="power", current_a=3.0, max_v=17.4, normal_v=15)
det, dg, hold, tim, tg, gd, gate = (Net(n) for n in ("DETECT", "DET_G", "HOLD", "TIMER", "TIMER_G", "GATE_ON", "GATE"))
volts(17.4, det, dg, hold, gate, gd); volts(12.6, tim); volts(2.3, tg)
rk = {"1k": ("C21190", "1001"), "10k": ("C25804", "1002"), "47k": ("C25819", "4702"), "100k": ("C25803", "1003"), "220k": ("C22961", "2203"), "470k": ("C23178", "4703"), "1M": ("C22935", "1004")}
def r(ref, v, a, b, **k): R(ref, v + " 1%", "0603", a, b, LCSC=rk[v][0], MPN=f"0603WAF{rk[v][1]}T5E", **k)
SIDE = ((1, 4, data), (2, 8, gnd), (3, 12, gnd), (4, 16, edge), (5, 20, edge), (6, 24, None))          # number, distance from the middle in mm, net

with block("Contacts"):
    section("Cable to the LED board")
    j = part("Connector_Generic_MountingPin", "Conn_01x07_MountingPin", "J1", "TO LED BOARD", "Connector_JST:JST_PH_B7B-PH-SM4-TB_1x07-1MP_P2.00mm_Vertical", LCSC="C495700", MPN="B7B-PH-SM4-TB(LF)(SN)", Notes="reads the same from both ends, so a cable made either way round works")
    for p, n in zip(range(1, 8), (bus, gnd, gnd, data, gnd, gnd, bus)): j[p] += n
    j["MP"] += gnd
    section("Spring pins")
    for k, mm, n in SIDE: part("Connector", "Conn_01x01_Pin", f"P{k}", f"pin {mm} mm", "rgbset:PogoPin_BWCD-L5.0W2.0H2.5", LCSC="C2826549", MPN="BWCD-L5.0W2.0H2.5")[1] += n or det
    section("Bare pads")
    for k, mm, n in SIDE: part("Connector", "TestPoint", f"TP{k}", f"pad {mm} mm", "rgbset:ContactPad_D2.8mm")[1] += n or gnd

with block("Switch"):
    section("Neighbour there?")
    r("R1", "100k", bus, det); d = part("Device", "D_TVS", "D1", "PESD24VL1BA", "Diode_SMD:D_SOD-323", LCSC="C2687132", MPN="PESD24VL1BA"); d[1] += det; d[2] += gnd
    r("R9", "10k", det, dg)
    q = part("Transistor_FET", "Q_Dual_NMOS_S1G1D2S2G2D1", "Q2", "2N7002DW", "Package_TO_SOT_SMD:SOT-363_SC-70-6", LCSC="C83571", MPN="2N7002DW-7-F")
    q[1] += gnd; q[2] += dg; q[6] += tim; q[4] += gnd; q[5] += dg; q[3] += hold
    section("Wait about a second")
    r("R2", "470k", bus, tim); C("C1", "4.7u 50V", "0805", tim, gnd, LCSC="C98192", MPN="CL21A475KBQNNNE"); r("R3", "1M", tim, tg); r("R4", "220k", tg, gnd)
    q = part("Transistor_FET", "BSS138", "Q3", "BSS138", "Package_TO_SOT_SMD:SOT-23", LCSC="C7420339", MPN="BSS138"); q["G"] += tg; q["S"] += gnd; q["D"] += gd
    section("15 V switch")
    q = part("Transistor_FET", "IRF7404", "Q1", "AO4407A", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", LCSC="C2841482", MPN="AO4407A"); q["S"] += bus; q["G"] += gate; q["D"] += edge
    r("R5", "47k", gate, gd); r("R6", "100k", bus, gate); C("C2", "100n 50V", "0603", gate, edge, LCSC="C14663", MPN="CC0603KRX7R9BB104"); r("R8", "10k", edge, gnd)
    q = part("Transistor_FET", "BSS84", "Q4", "BSS84", "Package_TO_SOT_SMD:SOT-23", LCSC="C82079", MPN="BSS84LT1G"); q["G"] += hold; q["S"] += bus; q["D"] += gate
    r("R7", "100k", bus, hold)
    heat("Q1", 0.17, "3.8 A squared x 0.0115 ohm hot")
if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

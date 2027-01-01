"""rgbpower: board C of the linked light set, one per set. USB-C in, asks the charger for 20 V and passes it straight to the tiles. There is no fuse (Logan, 2026-12-31):
the charger's own limit is the only protection on this board, so the charger must be 45 W or smaller. Every part can be soldered with an iron, so the board needs no factory assembly. Its front edge has the same spring pins as a side of a park and two of its blocks, live as long as the charger is plugged in: the parks have the detect circuit, this board does not (Logan, 2026-12-31).
No on/off switch either: it only worked through the side circuit, and one that carries the whole current is one more part. Pull the plug, or switch the lights in the app.
README.md in designs/rgbtile covers the whole set."""
import os, sys
from kernel import *
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../rgbedge"))
from side_circuit import side_live
gnd, bus = Net("GND"), Net("20V"); vbus = bus       # one net from the connector to the side switch; 5 V until the charger has agreed to 20 V
volts(0, gnd)
declare(bus, kind="power", current_a=1.65, max_v=21, normal_v=20)      # 21 V: 20 V + 5 %, the highest a charger may put there
C100N, C1U, C10U = dict(LCSC="C14663", MPN="CC0603KRX7R9BB104"), dict(LCSC="C15849", MPN="CL10A105KB8NNNC"), dict(LCSC="C13585", MPN="CL31A106KBHNNNE")
R10K = dict(LCSC="C25804", MPN="0603WAF1002T5E")
def tp(k, net, val): part("Connector", "TestPoint", f"TP{k}", val, "TestPoint:TestPoint_Pad_D1.5mm")[1] += net

with block("Power"):
    section("USB-C input")
    j = part("Connector", "USB_C_Receptacle_PowerOnly_6P", "J1", "USB-C 6P", "rgbset:USB_C_6P_HH-Y026X", LCSC="C52711237", MPN="HH 6P TYPE-C(Y026X)")
    cc1, cc2 = Net("CC1"), Net("CC2"); volts(5.5, cc1, cc2)
    j["VBUS"] += vbus; j["GND"] += gnd; j["SHIELD"] += gnd; j["CC1"] += cc1; j["CC2"] += cc2
    d = part("Device", "D_Zener", "D1", "SMBJ20A", "Diode_SMD:D_SMB", LCSC="C19077575", MPN="SMBJ20A", Notes="one-way surge clamp, drawn as a zener")
    d["K"] += vbus; d["A"] += gnd
    waive("standoff: D1", "stands off 20 V and breaks down above 22.2 V; the 20 V contract is 21 V at most, where it only leaks. The next size up would clamp above what U1 takes")
    waive("clamp: D1", "32.4 V is the clamp at 18.5 A; a cable plugged in live drives a few amperes at most, where D1 holds about 25 V. U1 takes 32 V")
    C("C1", "10u 50V", "1206", vbus, gnd, **C10U); C("C2", "100n 50V", "0603", vbus, gnd, **C100N)          # USB allows a device 10 uF at plug-in
    dy = Net("LED_USB"); volts(2.6, dy)
    R("R1", "10k 1%", "0603", vbus, dy, **R10K); y = part("Device", "LED", "D2", "yellow USB", "LED_SMD:LED_0603_1608Metric", LCSC="C89811", MPN="NCD0603Y2"); y["A"] += dy; y["K"] += gnd

    section("Asks the charger for 20 V")
    u = part("rgbpower", "CH224A", "U1", "CH224A", "rgbset:CH224A_HandSolder", LCSC="C42459160", MPN="CH224A")
    cfg, dpm = Net("PD_CFG"), Net("PD_DPDM"); volts(3.6, cfg, dpm)
    u["VHV"] += vbus; u["VBUS"] += vbus; u["GND"] += gnd; u["CC1"] += cc1; u["CC2"] += cc2; u["CFG1"] += cfg; u["CFG2", "CFG3"] += NC; u["DP"] += dpm; u["DM"] += dpm; u["PG"] += NC
    R("R2", "120k 1%", "0603", cfg, gnd, serves="U1.CFG1", LCSC="C25808", MPN="0603WAF1203T5E", Notes="120k asks for 20 V")
    C("C3", "1u 50V", "0603", vbus, gnd, serves="U1.VHV", **C1U); heat("U1", 0.24, "12 mA (the larger figure in the data sheet) x 20 V")

    section("Output")
    tp(2, bus, "20V"); tp(3, gnd, "GND")

with block("Side"):
    section("Contacts, always live"); side_live(1, bus, gnd)
if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

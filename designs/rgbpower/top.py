"""rgbpower: board C of the linked light set, one per set. USB-C in, asks the charger for 20 V, passes it to the tiles through a TPS16630
switch that starts slowly, cuts off at about 0.9 A, or 1.5 A with solder bridge JP1 closed, so that one 1.5 A spring pin can carry it all, and stays off below 17.2 V or above 22.6 V. The slide switch only carries the chip's
2.7 V enable signal, never the supply current. Its front edge has the same spring pins and blocks as a side of a park. README.md in designs/rgbtile covers the whole set."""
import os, sys
from kernel import *
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../rgbedge"))
from side_circuit import side
gnd, vbus, bus = Net("GND"), Net("VBUS"), Net("20V")
volts(0, gnd)
declare(vbus, kind="power", current_a=1.65, max_v=21, normal_v=20)      # 21 V: 20 V + 5 %, the highest a charger may put there; OVP opens above 22.6 V
declare(bus, kind="power", current_a=1.65, max_v=23.7, normal_v=20)
C100N, C1U, C10U = dict(LCSC="C14663", MPN="CC0603KRX7R9BB104"), dict(LCSC="C15849", MPN="CL10A105KB8NNNC"), dict(LCSC="C13585", MPN="CL31A106KBHNNNE")
R10K, R100K = dict(LCSC="C25804", MPN="0603WAF1002T5E"), dict(LCSC="C25803", MPN="0603WAF1003T5E")
def tp(k, net, val): part("Connector", "TestPoint", f"TP{k}", val, "TestPoint:TestPoint_Pad_D1.5mm")[1] += net

with block("Power"):
    section("USB-C input")
    j = part("Connector", "USB_C_Receptacle_USB2.0_16P", "J1", "USB-C 16P", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", LCSC="C165948", MPN="TYPE-C-31-M-12")
    cc1, cc2 = Net("CC1"), Net("CC2"); volts(5.5, cc1, cc2)
    j["VBUS"] += vbus; j["GND"] += gnd; j["SHIELD"] += gnd; j["CC1"] += cc1; j["CC2"] += cc2; j["D+", "D-", "SBU1", "SBU2"] += NC
    d = part("Device", "D_Zener", "D1", "SMBJ20A", "Diode_SMD:D_SMB", LCSC="C19077575", MPN="SMBJ20A", Notes="one-way surge clamp, drawn as a zener")
    d["K"] += vbus; d["A"] += gnd
    waive("standoff: D1", "stands off 20 V and breaks down above 22.2 V; the 20 V contract is 21 V at most, where it only leaks. The next size up would clamp above what U1 takes")
    waive("clamp: D1", "32.4 V is the clamp at 18.5 A; a cable plugged in live drives a few amperes at most, where D1 holds about 25 V. U1 takes 32 V")
    C("C1", "1u 50V", "0603", vbus, gnd, serves="U2.IN", **C1U); C("C2", "100n 50V", "0603", vbus, gnd, serves="U2.IN", **C100N)
    dy = Net("LED_USB"); volts(2.6, dy)
    R("R1", "10k 1%", "0603", vbus, dy, **R10K); y = part("Device", "LED", "D2", "yellow USB", "LED_SMD:LED_0603_1608Metric", LCSC="C89811", MPN="NCD0603Y2"); y["A"] += dy; y["K"] += gnd

    section("Asks the charger for 20 V")
    u = part("rgbpower", "CH224A", "U1", "CH224A", "Package_SO:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm", LCSC="C42459160", MPN="CH224A")
    cfg, dpm = Net("PD_CFG"), Net("PD_DPDM"); volts(3.6, cfg, dpm)
    u["VHV"] += vbus; u["VBUS"] += vbus; u["GND"] += gnd; u["CC1"] += cc1; u["CC2"] += cc2; u["CFG1"] += cfg; u["CFG2", "CFG3"] += NC; u["DP"] += dpm; u["DM"] += dpm; u["PG"] += NC
    R("R2", "120k 1%", "0603", cfg, gnd, serves="U1.CFG1", LCSC="C25808", MPN="0603WAF1203T5E", Notes="120k asks for 20 V")
    C("C3", "1u 50V", "0603", vbus, gnd, serves="U1.VHV", **C1U); heat("U1", 0.24, "12 mA (the larger figure in the data sheet) x 20 V")

    section("Main switch: 0.9 or 1.5 A limit, slow start, voltage window")
    s = part("rgbpower", "TPS16630PWP", "U2", "TPS16630", "Package_SO:HTSSOP-20-1EP_4.4x6.5mm_P0.65mm_EP3.4x6.5mm_Mask2.96x2.96mm", LCSC="C1849461", MPN="TPS16630PWPR")
    uv, ov, dv, il, on = Net("UVLO"), Net("OVP"), Net("RAMP"), Net("ILIM"), Net("ON_OFF"); volts(2.1, uv, ov); volts(4.75, dv); volts(3.3, il, on); declare(il, kind="sensitive", max_v=3.3)
    s["IN"] += vbus; s["P_IN"] += vbus; s["OUT"] += bus; s["GND"] += gnd; s["UVLO"] += uv; s["OVP"] += ov; s["dVdT"] += dv; s["ILIM"] += il; s["~{SHDN}"] += on
    s["MODE", "IMON", "~{FLT}", "PGOOD", "NC"] += NC         # MODE open: stays off after an overload until the switch is cycled
    R("R3", "100k 1%", "0603", vbus, uv, **R100K); R("R4", "7.5k 1%", "0603", uv, gnd, LCSC="C23234", MPN="0603WAF7501T5E")
    R("R5", "100k 1%", "0603", vbus, ov, **R100K); R("R6", "5.6k 1%", "0603", ov, gnd, LCSC="C23189", MPN="0603WAF5601T5E")
    R20K = dict(LCSC="C4184", MPN="0603WAF2002T5E"); il2 = Net("ILIM_HIGH"); volts(3.3, il2)
    R("R7", "20k 1%", "0603", il, gnd, serves="U2.ILIM", **R20K); R("R9", "30k 1%", "0603", il2, gnd, LCSC="C22984", MPN="0603WAF3002T5E")
    jp = part("Jumper", "SolderJumper_2_Open", "JP1", "11 to 19 parks", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm"); jp[1] += il; jp[2] += il2         # open: 0.9 A for up to 10 parks
    C("C4", "47n 50V", "0603", dv, gnd, serves="U2.dVdT", LCSC="C1622", MPN="CL10B473KB8NNNC")
    expect("turns on above", "1.2 * (1 + Rt / Rb)", 17.2, 0.045, "V", at="U2.UVLO", Rt="R3", Rb="R4"); expect("cuts off above", "1.2 * (1 + Rt / Rb)", 22.6, 0.05, "V", at="U2.OVP", Rt="R5", Rb="R6")
    for x in ("current limit, up to 10 parks", "current limit, JP1 closed"): waive("exclusive: Power/" + x, "JP1 is the choice between the two limits: open it leaves R7 alone, closed it puts R9 beside it. Both are checked")
    expect("current limit, up to 10 parks", "18000 / Rl", 0.9, 0.02, "A", at="U2.ILIM", Rl="R7"); expect("current limit, JP1 closed", "18000 * (1 / Rl + 1 / Rh)", 1.5, 0.02, "A", at="U2.ILIM", Rl="R7", Rh="R9")
    w = part("rgbpower", "SW_SPDT_FRAME", "SW1", "ON OFF", "Button_Switch_SMD:SW_SPDT_Shouhan_MSK12C02", LCSC="C431540", MPN="MSK12C02"); w["B"] += on; w["A"] += gnd; w["C"] += NC; w["FRAME"] += gnd
    heat("U2", 0.10, "1.5 A squared x 0.045 ohm at 85 C, the highest the data sheet gives there")

    section("Output to the tiles")
    c = part("Device", "C_Polarized", "C5", "100u 35V", "Capacitor_SMD:CP_Elec_6.3x7.7", LCSC="C2836437", MPN="RVE100UF35V67RV0072"); c[1] += bus; c[2] += gnd
    C("C6", "100n 50V", "0603", bus, gnd, serves="U2.OUT", **C100N)
    dg = Net("LED_ON"); volts(3.3, dg)
    R("R8", "10k 1%", "0603", bus, dg, **R10K); g = part("Device", "LED", "D3", "white ON", "LED_SMD:LED_0603_1608Metric", LCSC="C2290", MPN="KT-0603W"); g["A"] += dg; g["K"] += gnd
    tp(2, bus, "20V"); tp(3, gnd, "GND")

with block("Side"):
    section("Dead until a park is there"); side(1, bus, gnd)
if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

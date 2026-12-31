"""planarbuck: 12 V (8 to 18 V) to 3.3 V at 6 A, 2.1 MHz, with the inductor wound in the board's own copper around a bought
Ferroxcube E14 gapped core. Values follow TI SNVSBD5D table 9-2, row 2100 kHz / 3.3 V, except the inductor (0.9 uH, table 1 uH)."""
import sys
from kernel import *

gnd, vin_c, vin, vout = Net("GND"), Net("VIN_CONN"), Net("VIN"), Net("3V3")
volts(0, gnd)
declare(vin_c, kind="power", current_a=3.0, max_v=33, normal_v=18)       # 19.8 W out / 0.85 / 8 V = 2.9 A; SMBJ20A clamps at 32.4 V
declare(vin, kind="power", current_a=3.0, max_v=33, normal_v=18)
declare(vout, kind="power", current_a=6.0, max_v=3.6)
SMALL = dict(c100n=dict(LCSC="C14663", MPN="CC0603KRX7R9BB104"))

with block("Planar Buck"):
    section("Input 8 to 18 V")
    j1 = part("Connector", "Screw_Terminal_01x02", "J1", "8-18V IN", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal", LCSC="C474952", MPN="KF128-5.08-2P-AA")
    j1[1] += vin_c; j1[2] += gnd
    f = part("Device", "Fuse", "F1", "5A 32V", "Fuse:Fuse_1206_3216Metric", LCSC="C52988553", MPN="LTC1206-1500TS")
    f[1] += vin_c; f[2] += vin
    d = part("Device", "D_TVS", "D1", "SMBJ20A", "Diode_SMD:D_SMB", LCSC="C19077575", MPN="SMBJ20A", Notes="pin 1 is the cathode end; also conducts and blows F1 if the input is reversed")
    d[1] += vin; d[2] += gnd
    cb = part("Device", "C_Polarized", "C1", "100u 35V", "Capacitor_SMD:CP_Elec_6.3x7.7", LCSC="C46550467", MPN="MA35V100M6X8", Notes="damps the supply lead against the ceramics")
    cb[1] += vin; cb[2] += gnd

    section("LM61460 buck at 2.1 MHz")
    u = part("planarbuck", "LM61460", "U1", "LM61460AANRJRR", "planarbuck:VQFN-HR-14_RJR_3.5x4mm", LCSC="C2864505", MPN="LM61460AANRJRR")
    sw = declare(Net("SW"), kind="switching", current_a=6.0, swing_v=18, edge_ns=2, max_v=33, normal_v=18)
    boot, rboot, vcc, rt, en, pg, fb, ff = (Net(n) for n in ("BOOT", "RBOOT", "VCC", "RT", "EN", "PGOOD", "FB", "FF"))
    u["VIN1"] += vin; u["VIN2"] += vin; u["PGND1"] += gnd; u["PGND2"] += gnd; u["AGND"] += gnd; u["SW"] += sw
    u["CBOOT"] += boot; u["RBOOT"] += rboot; u["VCC"] += vcc; u["RT"] += rt; u["EN/SYNC"] += en; u["PGOOD"] += pg; u["FB"] += fb; u["BIAS"] += vout
    for ref, pin in (("C2", "U1.VIN1"), ("C3", "U1.VIN2")):
        C(ref, "100n 50V", "0402", vin, gnd, serves=pin, LCSC="C307331", MPN="CL05B104KB54PNC")
    for ref, pin in (("C4", "U1.VIN1"), ("C5", "U1.VIN2")):
        C(ref, "10u 50V", "1206", vin, gnd, serves=pin, LCSC="C89632", MPN="CL31B106KBHNNNE")
    C("C6", "1u 50V", "0603", vcc, gnd, serves="U1.VCC", LCSC="C15849", MPN="CL10A105KB8NNNC")
    C("C7", "100n 50V", "0603", boot, sw, serves="U1.CBOOT", **SMALL["c100n"])
    R("R1", "0R", "0402", boot, rboot, serves="U1.RBOOT", LCSC="C17168", MPN="0402WGF0000TCE", Notes="raise to slow the switch edge if it rings")
    R("R2", "6.04k", "0603", rt, gnd, serves="U1.RT", LCSC="C25977", MPN="0603WAF6041T5E")
    R("R3", "100k", "0603", vin, en, serves="U1.EN/SYNC", LCSC="C25803", MPN="0603WAF1003T5E", Notes="with R4: starts at 7.6 V, stops at 5.5 V")
    R("R4", "20k", "0603", en, gnd, serves="U1.EN/SYNC", LCSC="C4184", MPN="0603WAF2002T5E")
    R("R5", "100k", "0603", vout, pg, serves="U1.PGOOD", LCSC="C25803", MPN="0603WAF1003T5E")
    C("C8", "100n 50V", "0603", vout, gnd, serves="U1.BIAS", **SMALL["c100n"])
    R("R6", "100k", "0603", vout, fb, serves="U1.FB", LCSC="C25803", MPN="0603WAF1003T5E")
    R("R7", "43.2k", "0603", fb, gnd, serves="U1.FB", LCSC="C23053", MPN="0603WAF4322T5E")
    R("R8", "1k", "0603", vout, ff, LCSC="C21190", MPN="0603WAF1001T5E")
    C("C9", "10p 50V", "0603", ff, fb, serves="U1.FB", LCSC="C1634", MPN="CL10C100JB8NNNC")
    volts(38.5, boot, rboot); volts(5.5, vcc, rt); volts(3.6, pg, ff); volts(1.1, fb); volts(5.5, en)
    across(5.5, "C7")
    expect("3V3", "VFB * (1 + Rtop / Rbot)", 3.31, 0.02, "V", at="U1.FB", VFB="LM61460.VFB", Rtop="R6", Rbot="R7")
    waive("exclusive: Planar Buck/3V3", "C9 with R8 is TI's feed-forward branch (table 9-2); it carries no direct current")
    waive("ground: supply pin U1.9", "PGND1 is a ground pin; the gate knows GND, PGND, AGND, VSS by name only")
    waive("ground: supply pin U1.11", "PGND2 is a ground pin; the gate knows GND, PGND, AGND, VSS by name only")
    hot_loop("HL_A", vin, gnd, ["U1.VIN1", "U1.PGND1"], ["C2", "C4"]); hot_loop("HL_B", vin, gnd, ["U1.VIN2", "U1.PGND2"], ["C3", "C5"])
    heat("U1", 2.1, "TI figure 9-10: 90 % at 6 A, 13.5 V in, 2.1 MHz = 2.2 W in all, inductor included; most of it counted here")
    CONSTRAINTS["heat"]["U1"]["pads"] = ["8", "9", "10", "11", "12"]    # the FETs sit on the VIN, PGND and SW pads; the signal pins carry little heat

    section("Inductor in the board copper, and output")
    l = part("planarbuck", "L_PCB", "L1", "0.9uH 3T", "planarbuck:L_PCB_E14_3T", MPN="E14/3.5/5/R-3F4-A100-P + PLT14/5/1.5/S-3F4 + CLM-E14/PLT14",
             Notes="three turns of board copper; fit the gapped E half from the top, the plate from below, clamp across. Buy: Newark 24W5149, 68C5582; DigiKey 1779-1290-ND")
    l[1] += sw; l[2] += vout
    for ref in ("C10", "C11", "C12"): C(ref, "47u 16V", "1210", vout, gnd, serves="L1.2", LCSC="C5440143", MPN="CS3225X7R476K160NRL")
    heat("L1", 0.4, "9.3 mohm copper at 80 C and 6 A plus under 0.07 W in the core (tools/planar)")
    j2 = part("Connector", "Screw_Terminal_01x02", "J2", "3.3V 6A OUT", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal", LCSC="C474952", MPN="KF128-5.08-2P-AA")
    j2[1] += vout; j2[2] += gnd
    led = Net("LED_A"); R("R9", "1k", "0603", vout, led, LCSC="C21190", MPN="0603WAF1001T5E"); volts(3.6, led)
    dl = part("Device", "LED", "D2", "red", "LED_SMD:LED_0603_1608Metric", LCSC="C2286", MPN="KT-0603R"); dl["A"] += led; dl["K"] += gnd

    section("Enable, power good and probe point")
    j3 = part("Connector_Generic", "Conn_01x03", "J3", "EN GND PG", "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", MPN="2.54 mm header 1x3")
    j3[1] += en; j3[2] += gnd; j3[3] += pg
    tp = part("Connector", "TestPoint", "TP1", "SW", "TestPoint:TestPoint_Pad_D1.0mm"); tp[1] += sw

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

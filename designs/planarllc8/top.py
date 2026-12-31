"""planarllc8: isolated 42 to 56 V in, 12 V at 10 A out. The low-loss version of designs/planarllc: half-bridge LLC at 105 to 175 kHz
(UCC25600) with a synchronous rectifier (UCC24624), 8 copper layers. The transformer (4 to 2 + 2 turns, E32 core) and the resonant
inductor (2 turns, E22 core) are both wound in the board's own copper around bought Ferroxcube cores. PGND is the 48 V side's ground, GND the 12 V side's.
Tank values come from tools/planar (field solves) and sim/ (switching simulation)."""
import sys
from kernel import *

pg, gnd, vin_c, vin, v12 = Net("PGND"), Net("GND"), Net("VIN_CONN"), Net("VIN"), Net("12V")
volts(0, pg, gnd)
declare(vin_c, kind="power", current_a=3.1, max_v=64, normal_v=56)      # 120 W / 0.93 / 42 V; the TVS starts to conduct at 64 V
declare(vin, kind="power", current_a=3.1, max_v=64, normal_v=56)
declare(v12, kind="power", current_a=10.0, max_v=15.9, normal_v=12.05)    # OVP trips at 13.5 to 15.9 V
SO8, FET, OPTO = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "Package_TO_SOT_SMD:TDSON-8-1", "Package_DIP:SMDIP-4_W9.53mm"
TERM = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal"
rr = {"10R": "C22859 0603WAF100JT5E", "100R": "C22775 0603WAF1000T5E", "220R": "C22962 0603WAF2200T5E", "820R": "C23253 0603WAF8200T5E", "1k": "C21190 0603WAF1001T5E", "1.2k": "C22765 0603WAF1201T5E", "620R": "C23220 0603WAF6200T5E", "12k": "C22790 0603WAF1202T5E",
      "2.2k": "C4190 0603WAF2201T5E", "6.8k": "C23212 0603WAF6801T5E", "7.5k": "C23234 0603WAF7501T5E", "10k": "C25804 0603WAF1002T5E", "22k": "C31850 0603WAF2202T5E", "13k": "C22797 0603WAF1302T5E", "38.3k": "C23034 0603WAF3832T5E", "64.9k": "C14891 0603WAF6492T5E", "110k": "C25805 0603WAF1103T5E", "300k": "C23024 0603WAF3003T5E"}
cc = {"100n 100V": "C15725 CL10B104KC8NNNC", "100n 50V": "C14663 CC0603KRX7R9BB104", "1u 50V": "C15849 CL10A105KB8NNNC", "2.2u 25V": "C57895 CL10A225KA8NNNC", "4.7n 100V": "C327158 AC0603KRX7R0BB472", "470n 25V": "C1623 CL10B474KA8NNNC", "68n 50V": "C31658 CL10B683KB8NNNC", "47n 50V": "C1622 CL10B473KB8NNNC", "10n 50V": "C1589 CL10B103KB8NNNC",
      "1n C0G 50V": "C163508 CL10C102JB8NNNC", "150p C0G 50V": "C37298 CL10C151JB8NNNC"}
def r(ref, v, a, b, **k): l, m = rr[v].split(); return R(ref, v, "0603", a, b, LCSC=l, MPN=m, **k)
def c(ref, v, a, b, **k): l, m = cc[v].split(); return C(ref, v, "0603", a, b, LCSC=l, MPN=m, **k)

with block("48 V input and bias"):
    section("Input 42 to 56 V")
    j1 = part("Connector", "Screw_Terminal_01x02", "J1", "42-56V IN", TERM, LCSC="C8465", MPN="WJ500V-5.08-2P")
    j1[1] += vin_c; j1[2] += pg
    f = part("Device", "Fuse", "F1", "5A 125V", "Fuse:Fuse_Littelfuse-NANO2-451_453", LCSC="C48467", MPN="0451005.MRL"); f[1] += vin_c; f[2] += vin
    d = part("Device", "D_TVS", "D1", "SMBJ58A", "Diode_SMD:D_SMB", LCSC="C135085", MPN="SMBJ58A-13-F", Notes="pin 1 is the cathode end; also conducts and blows F1 if the input is reversed"); d[1] += vin; d[2] += pg
    cb = part("Device", "C_Polarized", "C1", "100u 80V", "Capacitor_SMD:CP_Elec_10x10.5", LCSC="C46550424", MPN="JVJ80V100M10X10", Notes="damps the supply lead against the ceramics"); cb[1] += vin; cb[2] += pg
    section("12 V bias for the primary side")
    u = part("planarllc", "LMR38010", "U3", "LMR38010SDDAR", "Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias", LCSC="C5219310", MPN="LMR38010SDDAR")
    en, rt3, bst, sw3, fb3, vcc = Net("EN_BIAS"), Net("RT_BIAS"), Net("BOOT_BIAS"), Net("SW_BIAS"), Net("FB_BIAS"), Net("VCC")
    declare(sw3, kind="switching", current_a=0.3, swing_v=56, edge_ns=5, max_v=64, normal_v=56); declare(vcc, kind="power", current_a=0.1, max_v=12.6)
    u["VIN"] += vin; u["GND"] += pg; u["EP"] += pg; u["EN"] += en; u["RT/SYNC"] += rt3; u["BOOT"] += bst; u["SW"] += sw3; u["FB"] += fb3; u["PG"] += NC
    C("C2", "2.2u 100V", "1206", vin, pg, serves="U3.VIN", LCSC="C577211", MPN="CC1206KKX7R0BB225"); c("C3", "100n 100V", vin, pg, serves="U3.VIN")
    r("R1", "300k", vin, en, serves="U3.EN", Notes="with R2: starts at 38.8 V, stops at 34 V"); r("R2", "10k", en, pg, serves="U3.EN")
    r("R3", "64.9k", rt3, pg, serves="U3.RT/SYNC", Notes="400 kHz"); c("C4", "100n 50V", bst, sw3, serves="U3.BOOT")
    l3 = part("Device", "L", "L2", "47uH 1.2A", "Inductor_SMD:L_Sunlord_SWPA6045S", LCSC="C36414", MPN="SWPA6045S470MT"); l3[1] += sw3; l3[2] += vcc
    for ref in ("C5", "C6"): C(ref, "10u 25V", "0805", vcc, pg, serves="L2.2", LCSC="C15850", MPN="CL21A106KAYNNNE")
    r("R4", "110k", vcc, fb3, serves="U3.FB"); r("R5", "10k", fb3, pg, serves="U3.FB")
    volts(3, en); volts(5.5, rt3); volts(1.1, fb3); volts(69.5, bst); across(5.5, "C4")
    expect("VCC", "VFB * (1 + Rtop / Rbot)", 12.0, 0.02, "V", at="U3.FB", VFB="LMR38010.VFB", Rtop="R4", Rbot="R5")

with block("Half bridge and resonant tank"):
    section("LLC controller")
    u1 = part("Regulator_Controller", "UCC25600", "U1", "UCC25600DR", SO8, LCSC="C130223", MPN="UCC25600DR")
    dt, rt, oc, ss, gd1, gd2, ropto = (Net(n) for n in ("DT", "RT", "OC", "SS", "GD1", "GD2", "RT_OPTO"))
    u1["DT"] += dt; u1["RT"] += rt; u1["OC"] += oc; u1["SS"] += ss; u1["GD1"] += gd1; u1["GD2"] += gd2; u1["GND"] += pg; u1["VCC"] += vcc
    c("C7", "1u 50V", vcc, pg, serves="U1.VCC"); r("R6", "7.5k", dt, pg, serves="U1.DT", Notes="200 ns dead time")
    r("R7", "2.2k", rt, pg, serves="U1.RT", Notes="lowest frequency 92 kHz"); r("R8", "620R", rt, ropto, serves="U1.RT", Notes="lets the loop ask for about 360 kHz, where the chip starts skipping (350 typical), and keeps RT under its 5 mA limit")
    c("C8", "470n 25V", ss, pg, serves="U1.SS", Notes="about 0.3 s soft start; a shorter one overshoots towards the over-voltage trip")
    q5 = part("Transistor_BJT", "BC847BPDW1", "Q5", "BC847BPDW1", "Package_TO_SOT_SMD:SOT-363_SC-70-6", LCSC="C164103", MPN="LBC847BPDW1T1G", Notes="start-up helper: raises the first switching frequency to about 335 kHz and fades out as SS passes 2.5 V. Without it the first pulses reach 53 A and saturate L1")
    ssf, rth = Net("SS_F"), Net("RT_H"); q5["C1"] += vcc; q5["B1"] += ss; q5["E1"] += ssf; q5["B2"] += ssf; q5["E2"] += rth; q5["C2"] += pg
    r("R28", "620R", rt, rth, serves="U1.RT", Notes="with R7 takes 4.2 mA from the RT pin at start; its limit is 5 mA"); r("R29", "22k", ssf, pg)
    volts(5, dt, rt, ss, ropto, ssf, rth); volts(5, oc); volts(12.6, gd1, gd2)
    section("Driver and half bridge")
    u2 = part("planarllc", "UCC27201A", "U2", "UCC27201ADR", SO8, LCSC="C913823", MPN="UCC27201ADR")
    sw = declare(Net("SW"), kind="switching", current_a=7.1, swing_v=56, edge_ns=60, max_v=64, normal_v=56); hb, ho, lo, gh, gl = (Net(n) for n in ("HB", "HO", "LO", "GH", "GL"))
    u2["VDD"] += vcc; u2["VSS"] += pg; u2["HI"] += gd1; u2["LI"] += gd2; u2["HB"] += hb; u2["HS"] += sw; u2["HO"] += ho; u2["LO"] += lo
    c("C9", "1u 50V", vcc, pg, serves="U2.VDD"); c("C10", "100n 50V", hb, sw, serves="U2.HB"); across(12.6, "C10")
    R("R9", "4.7R", "0805", ho, gh, serves="Q1.G", LCSC="C17675", MPN="0805W8F470KT5E"); R("R10", "4.7R", "0805", lo, gl, serves="Q2.G", LCSC="C17675", MPN="0805W8F470KT5E")
    q1 = part("Transistor_FET", "BSC070N10NS5", "Q1", "BSC070N10NS5", FET, LCSC="C534364", MPN="BSC070N10NS5"); q1["D"] += vin; q1["S"] += sw; q1["G"] += gh
    q2 = part("Transistor_FET", "BSC070N10NS5", "Q2", "BSC070N10NS5", FET, LCSC="C534364", MPN="BSC070N10NS5"); q2["D"] += sw; q2["S"] += pg; q2["G"] += gl
    across(12.6, "Q1.G", "Q2.G"); volts(76.6, hb, ho, gh); volts(12.6, lo, gl)
    for ref in ("C11", "C12", "C13", "C14"): C(ref, "4.7u 100V", "1210", vin, pg, serves="Q1.D", LCSC="C381466", MPN="FS32X475K101EGG")
    hot_loop("HL_P", vin, pg, ["Q1.D", "Q1.S", "Q2.D", "Q2.S"], ["C11", "C12", "C13", "C14"])
    for q in ("Q1", "Q2"): heat(q, 0.56, "sim/operating.json, worst case 56 V in, 10 A")
    section("Resonant tank in the board copper")
    lx, cr = declare(Net("LX"), kind="power", current_a=7.1, max_v=100), declare(Net("CR"), kind="power", current_a=7.1, max_v=64)
    l = part("planarllc", "L_PCB2", "L1", "2.2uH 2T", "planarllc8:L_PCB_E22_2T_8L", MPN="E22/6/16/R-3C95 + PLT22/16/2.5/S-3C95 + CLM-E22/PLT22", Notes="two turns of board copper, four layers each; 0.102 mm (two layers of 2 mil) Kapton under all three legs of the core"); l[1] += sw; l[2] += lx
    t = part("planarllc", "T_PCB", "T1", "4T:2T+2T Lp 12uH", "planarllc8:T_PCB_E32_4T_2x2T_8L", MPN="E32/6/20/R-3C95 + PLT32/20/3.2/R-3C95", Notes="board copper; 0.127 mm Kapton under all three legs of the core; functional insulation only")
    d1, d2 = (declare(Net(n), kind="switching", current_a=8.8, swing_v=26, edge_ns=50, max_v=32, normal_v=25) for n in ("SR1_D", "SR2_D"))
    t["P1"] += lx; t["P2"] += cr; t["D1"] += d1; t["CT"] += v12; t["D2"] += d2
    for ref in ("C15", "C16", "C17", "C18", "C38", "C39"): C(ref, "100n C0G 100V", "1206", cr, pg, serves="T1.P2", LCSC="C405303", MPN="GRM31C5C2A104JA01L", Notes="resonant capacitor: C0G only")
    heat("T1", 2.4, "sim/operating.json at 42 V, 10 A: 2.1 W copper, 0.15 W core typical, rounded up"); heat("L1", 0.8, "sim/operating.json: 0.4 W copper, 0.35 W core")
    section("Over-current sense on the resonant capacitor")
    ocs, oca = Net("OC_S"), Net("OC_A"); c("C19", "4.7n 100V", cr, ocs); r("R11", "13k", ocs, oca)
    dd = part("Diode", "BAV99", "D2", "BAV99", "Package_TO_SOT_SMD:SOT-23", LCSC="C2500", MPN="BAV99,215", Notes="pin 1 anode, pin 2 cathode, pin 3 the joint"); dd[1] += pg; dd[2] += oc; dd[3] += oca
    r("R12", "1.2k", oc, pg, serves="U1.OC", Notes="trips at about 1.3 times full load at 42 V, 1.15 times with the lowest threshold"); c("C20", "68n 50V", oc, pg, serves="U1.OC")
    volts(40, ocs); volts(6, oca)

with block("Rectifier and output"):
    section("Synchronous rectifier")
    u4 = part("planarllc", "UCC24624", "U4", "UCC24624DR", SO8, LCSC="C2862446", MPN="UCC24624DR")
    reg, vg1, vg2, g3, g4 = (Net(n) for n in ("REG", "VG1", "VG2", "G3", "G4"))
    u4["VD1"] += d1; u4["VD2"] += d2; u4["VSS"] += gnd; u4["PGND"] += gnd; u4["VDD"] += v12; u4["REG"] += reg; u4["VG1"] += vg1; u4["VG2"] += vg2
    c("C21", "1u 50V", v12, gnd, serves="U4.VDD"); c("C22", "2.2u 25V", reg, gnd, serves="U4.REG"); R("R13", "4.7R", "0805", vg1, g3, serves="Q3.G", LCSC="C17675", MPN="0805W8F470KT5E"); R("R14", "4.7R", "0805", vg2, g4, serves="Q4.G", LCSC="C17675", MPN="0805W8F470KT5E")
    for ref, dn, g in (("Q3", d1, g3), ("Q4", d2, g4)):
        q = part("Transistor_FET", "Q_NMOS_SSSGD_AvalancheRated", ref, "BSC026N04LS", FET, LCSC="C3039672", MPN="BSC026N04LS", Notes="45 nC gate charge: two of them take 16 mA at 175 kHz from U4, whose regulator is only sure to give 41 mA"); q["D"] += dn; q["S"] += gnd; q["G"] += g
        heat(ref, 0.3, "sim/operating.json at 56 V, 10 A")
    across(11.5, "Q3.G", "Q4.G"); volts(11.5, reg, vg1, vg2, g3, g4)
    for i, dn in ((1, d1), (2, d2)):
        s = Net("SNUB%d" % i); R("R%d" % (14 + i), "2.2R", "1206", dn, s, LCSC="C17947", MPN="1206W4F220KT5E", Notes="snubber; change after looking at the ringing"); c("C%d" % (22 + i), "1n C0G 50V", s, gnd); volts(32, s)
    section("Output")
    for ref in ("C25", "C26", "C27", "C28", "C29", "C30"): C(ref, "22u 25V", "1210", v12, gnd, serves="T1.CT", LCSC="C309062", MPN="CL32B226KAJNNNE")
    cp = part("Device", "C_Polarized", "C31", "470u 16V", "Capacitor_SMD:CP_Elec_8x10", LCSC="C46550462", MPN="MA16V470M8X10", Notes="polymer, 18 mohm"); cp[1] += v12; cp[2] += gnd
    c2 = part("Device", "C_Polarized", "C37", "470u 16V", "Capacitor_SMD:CP_Elec_8x10", LCSC="C46550462", MPN="MA16V470M8X10", Notes="polymer, 18 mohm"); c2[1] += v12; c2[2] += gnd
    hot_loop("HL_S1", v12, gnd, ["T1.CT", "T1.D1", "Q3.D", "Q3.S"], ["C25", "C26", "C27"]); hot_loop("HL_S2", v12, gnd, ["T1.CT", "T1.D2", "Q4.D", "Q4.S"], ["C28", "C29", "C30"])
    j2 = part("Connector", "Screw_Terminal_01x02", "J2", "12V 10A OUT", TERM, LCSC="C8465", MPN="WJ500V-5.08-2P"); j2[1] += v12; j2[2] += gnd
    led = Net("LED_A"); r("R17", "2.2k", v12, led); volts(3, led); dl = part("Device", "LED", "D3", "red", "LED_SMD:LED_0603_1608Metric", LCSC="C2286", MPN="KT-0603R"); dl["A"] += led; dl["K"] += gnd

with block("Feedback and over-voltage"):
    section("Regulation, type 3")
    vs, vled, la, k, ref_, ff, cm = (Net(n) for n in ("VSENSE", "V_LED", "OPTO_A", "TL_K", "TL_REF", "FF", "COMP"))
    r("R18", "10R", v12, vs, Notes="injection resistor for a loop measurement: TP3 and TP4")
    r("R19", "100R", vs, vled, Notes="with C32 removes the direct path from the output into the opto-coupler"); C("C32", "10u 25V", "0805", vled, gnd, LCSC="C15850", MPN="CL21A106KAYNNNE")
    r("R20", "2.2k", vled, la); r("R21", "1k", la, k, Notes="feeds the TL431 its minimum current")
    o1 = part("Isolator", "LTV-817S", "U5", "LTV-817S-TA1-B", OPTO, LCSC="C109226", MPN="LTV-817S-TA1-B"); o1[1] += la; o1[2] += k; o1[4] += ropto; o1[3] += pg
    u6 = part("Reference_Voltage", "TL431DBZ", "U6", "TL431AIDBZR", "Package_TO_SOT_SMD:SOT-23", LCSC="C23892", MPN="TL431AIDBZR"); u6["K"] += k; u6["REF"] += ref_; u6["A"] += gnd
    r("R22", "38.3k", vs, ref_, serves="U6.REF"); r("R23", "10k", ref_, gnd, serves="U6.REF"); r("R24", "1k", vs, ff); c("C33", "1n C0G 50V", ff, ref_, serves="U6.REF")
    r("R25", "6.8k", ref_, cm, serves="U6.REF"); c("C34", "10n 50V", cm, k); c("C35", "150p C0G 50V", ref_, k)
    volts(15.9, vs, vled, la, k, ff, cm); volts(2.6, ref_)
    expect("12V", "VREF * (1 + Rtop / Rbot)", 12.05, 0.02, "V", at="U6.REF", VREF="TL431.VREF", Rtop="R22", Rbot="R23")
    waive("exclusive: Feedback and over-voltage/12V", "R25, C33 and C35 are the type 3 compensation; they carry no direct current")
    section("Over-voltage latch")
    z = part("Device", "D_Zener", "D4", "BZT52C13", "Diode_SMD:D_SOD-123", LCSC="C571375", MPN="BZT52C13"); za, ol, oe = Net("OVP_Z"), Net("OVP_LED"), Net("OVP_E"); z["K"] += v12; z["A"] += za; r("R26", "220R", za, ol)
    o2 = part("Isolator", "LTV-817S", "U7", "LTV-817S-TA1-B", OPTO, LCSC="C109226", MPN="LTV-817S-TA1-B", Notes="pulls OC above 2 V: the converter stays off until the input is removed"); o2[1] += ol; o2[2] += gnd; o2[4] += vcc; o2[3] += oe
    r("R27", "1k", oe, oc, serves="U1.OC"); volts(3, za, ol); volts(12.6, oe)
    section("Noise return between the two sides, and test points")
    C("C36", "2.2n 2kV", "1206", pg, gnd, LCSC="C41018", MPN="1206B222K202NT")
    for i, n in enumerate((sw, ss, v12, vs, cr), 1): p = part("Connector", "TestPoint", "TP%d" % i, n.name, "TestPoint:TestPoint_Pad_D1.0mm"); p[1] += n

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

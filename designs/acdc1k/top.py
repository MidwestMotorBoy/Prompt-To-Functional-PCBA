"""acdc1k: 120 V AC in, 0 to 400 V DC out, 10 A or 1000 W whichever is lower, output isolated from the mains.
UCC28180 power factor stage to a 390 V bus, UCC28951 phase-shifted full bridge at 150 kHz, transformer 8:10 in the copper of its own small board (nothing is wound by hand),
two silicon carbide rectifier bridges that a range switch puts in parallel (below about 175 V) or in series. Voltage and current loops are analog on the output side; their demand crosses the barrier in an
AMC1311B. Values come from sim/sizing.py, sim/psfb_wave.py and sim/system.c.
Three grounds: PGND = bus minus (live mains side), GND = output minus (floats up to 400 V from earth), UGND = USB (touchable)."""
import json, os, sys
from kernel import *
T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "partcodes.json")))
def r(ref, v, a, b, pk="0603", **k): l, m = T[f"{v} {pk}"]; return R(ref, v, pk, a, b, LCSC=l, MPN=m, **k)
def c(ref, v, a, b, pk="0603", **k): l, m = T[f"{v} {pk}"]; return C(ref, v, pk, a, b, LCSC=l, MPN=m, **k)
def two(lib, name, ref, val, fp, a, b, l, m, **k):
    p = part(lib, name, ref, val, fp, LCSC=l, MPN=m, **k); p[1] += a; p[2] += b; return p
def film(ref, v, fp, a, b, l, m, serves=None, **k): return C(ref, v, "Capacitor_THT:" + fp, a, b, serves=serves, LCSC=l, MPN=m, **k)
def N(*names): return [Net(n) for n in names]
def fet(ref, d, s, g, w, why, sym=("Transistor_FET", "C3M0065090D"), mpn="C3M0045065D", lcsc="C5713515"):
    q = part(*sym, ref, mpn, "Package_TO_SOT_THT:TO-247-3_Vertical", LCSC=lcsc, MPN=mpn, Notes="on the earthed heatsink with an insulating pad"); q["D"] += d; q["S"] += s; q["G"] += g; heat(ref, w, why); return q
def sic(ref, k, a, w, why): return_ = part("Device", "D_Schottky", ref, "IDH08G65C6", "Package_TO_SOT_THT:TO-220-2_Vertical", LCSC="C535867", MPN="IDH08G65C6XKSA1", Notes="650 V silicon carbide, 1.25 V at 8 A, insulating pad"); return_["K"] += k; return_["A"] += a; heat(ref, w, why); return return_
NMOS = ("Transistor_FET", "Q_NMOS_GDS")
def schottky(ref, k, a): d = part("Device", "D_Schottky", ref, "1N5819WS", "Diode_SMD:D_SOD-323", LCSC="C191023", MPN="1N5819WS"); d["K"] += k; d["A"] += a; return d
def sig(ref, k, a): d = part("Device", "D", ref, "1N4148WS", "Diode_SMD:D_SOD-323", LCSC="C2128", MPN="1N4148WS"); d["K"] += k; d["A"] += a; return d
def nfet(ref, d, g, s): q = part("Transistor_FET", "2N7002", ref, "2N7002", "Package_TO_SOT_SMD:SOT-23", LCSC="C65189", MPN="2N7002,215"); q["D"] += d; q["G"] += g; q["S"] += s; return q
def gate(q, drv, g, src, n):
    """turn-on through 10 ohm, turn-off faster through a diode and 3.3 ohm, 10 k holds the gate down"""
    k = Net(f"GOFF{q}"); r(f"R{n}", "10R", drv, g, "0805", serves=f"Q{q}.G"); schottky(f"D{n}", drv, k); r(f"R{n + 1}", "3.3R", g, k, "0805"); r(f"R{n + 2}", "10k", g, src, serves=f"Q{q}.G"); return k
def led(ref, a, k, col="red"): l = {"red": ("C2286", "KT-0603R"), "green": ("C12624", "KT-0603G")}[col]; d = part("Device", "LED", ref, col, "LED_SMD:LED_0603_1608Metric", LCSC=l[0], MPN=l[1]); d["A"] += a; d["K"] += k
def tp(ref, net): p = part("Connector", "TestPoint", ref, net.name, "TestPoint:TestPoint_Pad_D1.5mm"); p[1] += net
Y1, Y1L, Y1M = "C_Disc_D9.0mm_W5.0mm_P10.00mm", "C144389", "CD45-E2GA222M-NKA"
Y1 = "C_Disc_D10.5mm_W5.0mm_P10.00mm"

pe, pg, gnd, ug = N("PE", "PGND", "GND", "UGND"); volts(0, pe, pg, gnd, ug)
declare(pg, kind="power", current_a=12.6); declare(gnd, kind="power", current_a=10); declare(pe, kind="power", current_a=15)
bus, vout = N("BUS", "VOUT"); declare(bus, kind="power", current_a=12.6, max_v=446, normal_v=392); declare(vout, kind="power", current_a=10, max_v=435, normal_v=400)
v15p, v5p, v15s, v5s, v3 = N("15VP", "5VP", "15VS", "5VS", "3V3")
declare(v15p, kind="power", current_a=0.3, max_v=16, normal_v=15.4); declare(v5p, kind="power", current_a=0.05, max_v=5.3, normal_v=5.2); declare(v15s, kind="power", current_a=0.67, max_v=16, normal_v=15.4)
declare(v5s, kind="power", current_a=0.2, max_v=5.3, normal_v=5.2); declare(v3, kind="power", current_a=0.1, max_v=3.5, normal_v=3.37)
run_p, busok, ea_p, ea_n = N("RUN_P", "BUS_OK_P", "DEM_P", "DEM_N"); volts(5.3, run_p, busok, ea_p, ea_n)
demand, trip = N("DEMAND", "OVP_TRIP"); volts(3, demand); volts(5.3, trip); declare(demand, kind="sensitive")
run_s, busok_s, tx_s, rx_s = N("RUN_S", "BUS_OK_S", "UART_TX", "UART_RX"); volts(3.5, run_s, busok_s, tx_s, rx_s)
oa, ob, oc, od = N("DRV_A", "DRV_B", "DRV_C", "DRV_D"); [declare(n, kind="switching", swing_v=15, edge_ns=20, max_v=16, normal_v=15.4) for n in (oa, ob, oc, od)]
cs_hi, off = N("CT_SENSE", "BRIDGE_OFF"); declare(cs_hi, kind="sensitive", max_v=5); volts(5.3, off)
vdiv, isn, isp = N("VOUT_DIV", "RECT_N", "ISENSE_OUT"); volts(2.5, vdiv); volts(1, isn); declare(isn, kind="power", current_a=10); volts(5.3, isp); declare(vdiv, kind="sensitive"); declare(isp, kind="sensitive")
vrect, rneg = N("VRECT", "LINE_NEG"); declare(vrect, kind="power", current_a=12, max_v=395, normal_v=187); declare(rneg, kind="power", current_a=12, max_v=1)

with block("AC Input"):
    note("120 V outlet in. Everything on this page and the next three is LIVE mains: PGND is not earth and is not the output's minus.", "Drawn left to right: terminal, fuse, surge clamp, two filter stages, inrush limiter, active bridge rectifier.")
    section("Mains terminal, fuse and surge clamp")
    note("F101 opens on a short; 15 A because full load at a sagging 108 V is close to 11 A.", "RV101 clamps surges from the outlet. R101 and R102 empty the filter capacitors within a second of unplugging.")
    li, n0, lf = N("L_IN", "N", "L_F"); [declare(x, kind="power", current_a=11, max_v=395, normal_v=187) for x in (li, n0, lf)]
    j = part("Connector", "Screw_Terminal_01x03", "J101", "120V AC IN L N PE", "TerminalBlock_Ningbo-Kagnex:TerminalBlock_Ningbo-Kagnex_HB9500_1x03_P9.5mm", LCSC="C315295", MPN="HB9500-9.5-03P-13-00A"); j[1] += li; j[2] += n0; j[3] += pe
    two("Device", "Fuse", "F101", "15A 250V", "Fuse:Fuseholder_Clip-6.3x32mm_Littelfuse_122_Inline_P34.21x7.62mm_D2.54mm_Horizontal", li, lf, "C206903", "01220088Z", Notes="two Littelfuse 122 clips (30 A) with fuse 0314015.MXP, LCSC C151102")
    two("Device", "Varistor", "RV101", "20D241K", "Varistor:RV_Disc_D21.5mm_W4.7mm_P10mm", lf, n0, "C5381184", "FTR20D241KJ", Notes="150 V AC")
    xm = Net("X_MID"); r("R101", "150k", lf, xm, "1206"); r("R102", "150k", xm, n0, "1206"); volts(200, xm)
    section("Conducted noise filter")
    note("Two common-mode chokes with X capacitors (line to neutral) and Y capacitors (to earth). The Y capacitors are the only parts that let current flow to earth: under 0.5 mA in total.")
    X1 = ("C_Rect_L26.5mm_W10.5mm_P22.50mm_MKS4", "C489089", "MPX105K31E3KN15800")
    l1, n1, l2, n2 = N("L_1", "N_1", "L_2", "N_2"); [declare(x, kind="power", current_a=11, max_v=395, normal_v=187) for x in (l1, n1, l2, n2)]
    film("C101", "1u X2 630V", X1[0], lf, n0, *X1[1:])
    for ref, a, b, a2, b2 in (("L101", lf, n0, l1, n1), ("L102", l1, n1, l2, n2)):
        l = part("Filter", "Choke_CommonMode_PulseElectronics_PH9455x405NL", ref, "4.5mH 12A", "Inductor_THT:L_CommonMode_PulseElectronics_PH9455x405NL_1", LCSC="C5718402", MPN="PH9455.405NL"); l[1] += a; l[2] += a2; l[4] += b; l[3] += b2; heat(ref, 2.0, "12 A rated, 2 x 8.5 mohm at 11 A")
    film("C102", "1u X2 630V", X1[0], l1, n1, *X1[1:]); film("C103", "470n X2 630V", "C_Rect_L18.0mm_W8.0mm_P15.00mm_FKS3_FKP3", l2, n2, "C489083", "MPX474K31D4KN15800")
    for ref, x in (("C104", l1), ("C105", n1), ("C106", l2), ("C107", n2)): film(ref, "2.2n Y1 1kV", Y1, x, pe, Y1L, Y1M)
    section("Inrush limiter")
    note("RT101 limits the first charge of the bus capacitors to about 35 A. After 0.2 s relay K101 shorts it, so it wastes nothing in normal use.")
    l3, rk = N("L_3", "RELAY_N"); declare(l3, kind="power", current_a=11, max_v=395, normal_v=187); volts(16, rk)
    two("Device", "Thermistor_NTC", "RT101", "5R 7A 5D-20", "Varistor:RV_Disc_D21.5mm_W7.1mm_P10mm", l2, l3, "C207385", "NTC 5D-20")
    k = part("Relay", "G2RL-1A", "K101", "G2RL-1A-E DC12", "Relay_THT:Relay_SPST_Omron_G2RL-1A-E", LCSC="C1564126", MPN="G2RL-1A-E DC12"); k["13"] += l2; k["14"] += l3; kc = Net("RELAY_P"); volts(16, kc); k["A1"] += kc; k["A2"] += rk
    r("R103", "91R", v15p, kc, "1206", Notes="drops 3 V: the coil is a 12 V one, 33 mA"); sig("D101", kc, rk)
    section("Active bridge rectifier")
    note("Four transistors do the job of a diode bridge: U101 turns on the pair that a diode would use. It saves about 8 W at full load.", "Before U101 wakes up, and if it fails, the transistors' own body diodes rectify.")
    u = part("acdc1k", "TEA2209T", "U101", "TEA2209T", "Package_SO:SO-16_3.9x9.9mm_P1.27mm", MPN="TEA2209T/1J", Notes="not at LCSC: DigiKey or Mouser"); vcb, hl, hr, ghl, ghr, gll, glr = N("AB_VCC", "AB_BOOT_L", "AB_BOOT_R", "AB_GHL", "AB_GHR", "AB_GLL", "AB_GLR"); volts(13, vcb, gll, glr, normal=12.1); volts(408, hl, hr, ghl, ghr, normal=199)
    u["VR"] += vrect; u["L"] += l3; u["R"] += n2; u["GND"] += rneg; u["VCC"] += vcb; u["VCCHL"] += hl; u["VCCHR"] += hr; u["GATEHL"] += ghl; u["GATEHR"] += ghr; u["GATELL"] += gll; u["GATELR"] += glr; u["NC"] += NC
    c("C110", "2.2u 25V", vcb, rneg, "0805", serves="U101.VCC"); c("C111", "220n 50V", hl, l3, serves="U101.VCCHL"); c("C112", "220n 50V", hr, n2, serves="U101.VCCHR"); across(13, "C111", "C112")
    for ref, d_, s_, g_ in (("Q101", vrect, l3, ghl), ("Q102", vrect, n2, ghr), ("Q103", l3, rneg, gll), ("Q104", n2, rneg, glr)): fet(ref, d_, s_, g_, 2.1, "sim/sizing.json, 108 V full load", NMOS, "IPW60R024CFD7XKSA1", "C537444"); across(13, ref + ".G")
    section("Bias supplies")
    note("Two sealed modules make 15 V from the mains. PS101 feeds the live side, PS102 the output side. PS102's own insulation is part of the safety barrier.")
    lb = Net("L_BIAS"); declare(lb, kind="power", current_a=0.5, max_v=395, normal_v=187)
    two("Device", "Fuse", "F102", "2A 250V slow", "Fuse:Fuse_Littelfuse_395Series", l2, lb, "C142678", "39212000000")
    for ref, vo, rt, cc in (("PS101", v15p, pg, "C108"), ("PS102", v15s, gnd, "C109")):
        p = part("Converter_ACDC", "IRM-10-15", ref, "IRM-10-15", "Converter_ACDC:Converter_ACDC_MeanWell_IRM-10-xx_THT", LCSC="C5439799", MPN="IRM-10-15"); p["AC/L"] += lb; p["AC/N"] += n2; p["+Vo"] += vo; p["-Vo"] += rt
        q = part("Device", "C_Polarized", cc, "220u 25V", "Capacitor_SMD:CP_Elec_8x10", LCSC="C134818", MPN="VZH221M1ETR-0810"); q[1] += vo; q[2] += rt; CONSTRAINTS["serves"][cc] = ref + ".+Vo"

with block("Power Factor Stage"):
    note("A boost converter that draws a clean sine wave of current from the outlet and holds the internal bus at 390 V. Without it the outlet current would be too peaky for 1000 W from a 15 A circuit.")
    sw = declare(Net("PFC_SW"), kind="switching", current_a=18, swing_v=390, edge_ns=15, max_v=450, normal_v=392); g1, dr = N("PFC_G", "PFC_DRV"); [declare(x, kind="switching", swing_v=15, edge_ns=20, max_v=16, normal_v=15.4) for x in (g1, dr)]
    section("Boost converter, 65 kHz")
    note("Q201 stores energy in L201; D202 passes it to the bus. C202 and C203 sit right beside them so the fast current loop stays small.", "D201 carries the first charge of the bus and lightning surges around L201.")
    film("C201", "1u X2 630V", X1[0], vrect, rneg, *X1[1:])
    l = part("Device", "L_Iron", "L201", "355uH 12A", "acdc1k:L_Wuerth_WE-TORPFC_T37", MPN="760801403", Notes="Wuerth WE-TORPFC, not at LCSC: DigiKey; 35 mohm, 23 A for -30 %"); l[1] += vrect; l[2] += sw; heat("L201", 10.2, "sim/sizing.json, 108 V", pads=[1])
    q = fet("Q201", sw, pg, g1, 9.2, "sim/sizing.json, 108 V full load"); d = part("Device", "D_Schottky", "D202", "FFSP1065A", "Package_TO_SOT_THT:TO-220-2_Vertical", LCSC="C464168", MPN="FFSP1065A", Notes="650 V 10 A silicon carbide"); d["K"] += bus; d["A"] += sw; heat("D202", 4.5, "sim/sizing.json")
    two("Diode", "1N5408", "D201", "1N5408", "Diode_THT:D_DO-201AD_P15.24mm_Horizontal", bus, vrect, "C2460", "1N5408")
    kv = dict(LCSC="C2894165", MPN="FV43X104K102EGG"); C1812 = "Capacitor_SMD:C_1812_4532Metric"
    C("C202", "100n 1kV", C1812, bus, pg, serves="D202.K", **kv); film("C203", "10u 500V", "C_Rect_L31.5mm_W15.0mm_P27.50mm_MKS4", bus, pg, "C2979674", "C3D2H106KB00C00", serves="D202.K")
    for ref in ("C204", "C205"):
        q = part("Device", "C_Polarized", ref, "680u 450V", "Capacitor_THT:CP_Radial_D35.0mm_P10.00mm_SnapIn", LCSC="C489115", MPN="450MXK680MEFCSN35X45"); q[1] += bus; q[2] += pg; heat(ref, 1.0, "3.5 A ripple shared by two")
    hot_loop("HL_PFC", bus, pg, ["D202.K", "D202.A", "Q201.D", "Q201.S"], ["C202", "C203"])
    s1, s2 = N("SHP_1", "SHP_2"); [declare(x, kind="power", current_a=12, max_v=1) for x in (s1, s2)]
    for ref, a, b in (("R201", rneg, s1), ("R202", s1, s2), ("R203", s2, pg)): two("Device", "R", ref, "0.005R 3W", "Resistor_SMD:R_2512_6332Metric", a, b, "C844913", "WSLP25125L000FEA"); heat(ref, 0.65, "11 A in 5 mohm")
    section("UCC28180 controller")
    note("Average current mode. ISENSE sees the line current as a negative voltage across R201 to R203: 15 mohm in all, limit at least 17 A.", "R212 and C212 with C213 hold the bus loop below 10 Hz so it does not follow the 120 Hz ripple.")
    u = part("acdc1k", "UCC28180", "U201", "UCC28180DR", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", LCSC="C88567", MPN="UCC28180DR"); fb, ise, fr, vc, vcr, ic = N("PFC_FB", "PFC_IS", "PFC_FREQ", "PFC_VCOMP", "PFC_VC2", "PFC_ICOMP"); [declare(x, kind="sensitive") for x in (fb, ise, vc, ic)]; volts(5.6, fb); volts(1, ise); volts(5, fr, vc, vcr, ic)
    u["VCC"] += v15p; u["GND"] += pg; u["VSENSE"] += fb; u["ISENSE"] += ise; u["FREQ"] += fr; u["GATE"] += dr; u["VCOMP"] += vc; u["ICOMP"] += ic
    c("C206", "1u 50V", v15p, pg, "0805", serves="U201.VCC"); c("C207", "100n 50V", v15p, pg, serves="U201.VCC")
    r("R207", "220R", rneg, ise, serves="U201.ISENSE"); c("C208", "1n 50V", ise, pg, serves="U201.ISENSE"); r("R208", "33k", fr, pg, serves="U201.FREQ", Notes="65 kHz"); c("C209", "2.7n 50V", ic, pg, serves="U201.ICOMP")
    r("R212", "22k", vc, vcr, serves="U201.VCOMP"); c("C212", "4.7u 25V", vcr, pg, "0805"); c("C213", "330n 25V", vc, pg, serves="U201.VCOMP")
    volts(16, gate(201, dr, g1, pg, 204)); across(16, "Q201.G")
    section("Bus voltage feedback")
    note("Three 330 k in series because one resistor may only stand 200 V. 1 M over 13 k sets 390 V.")
    f1, f2, f3 = N("BFB_1", "BFB_2", "BFB_3"); volts(300, f1, normal=265); volts(155, f2, normal=135); volts(12, f3)
    r("R213", "330k", bus, f1, "1206"); r("R214", "330k", f1, f2, "1206"); r("R215", "330k", f2, f3, "1206"); r("R216", "10k", f3, fb); r("R217", "13k", fb, pg, serves="U201.VSENSE"); c("C214", "820p 50V", fb, pg, serves="U201.VSENSE")
    expect("BUS", "VREF * (1 + (R1 + R2 + R3 + R4) / Rb)", 390, 0.04, "V", at="U201.VSENSE", VREF="UCC28180.VREF", R1="R213", R2="R214", R3="R215", R4="R216", Rb="R217")
    section("Bus discharge and warning light")
    note("Empties the bus in about 4 minutes after unplugging. D203 glows while the bus holds a dangerous voltage.")
    b1, b2, b3 = N("BLD_1", "BLD_2", "BLD_3"); volts(300, b1, normal=265); volts(155, b2, normal=135); volts(3, b3)
    for ref, a, b in (("R218", bus, b1), ("R219", b1, b2), ("R220", b2, b3)): two("Device", "R", ref, "33k 1W", "Resistor_SMD:R_2512_6332Metric", a, b, "C30706", "25121WF3302T4E"); heat(ref, 0.52, "130 V in 33 k")
    led("D203", b3, pg); tp("TP201", bus); tp("TP202", pg); tp("TP203", v15p)

with block("Isolated Bridge"):
    note("Four transistors turn the 390 V bus into a 150 kHz square wave for transformer T302. Both legs always run at 50 %; the time they overlap sets the power.")
    bb = declare(Net("BUS_BR"), kind="power", current_a=12.6, max_v=446, normal_v=392)
    pa, pb = (declare(Net(x), kind="switching", current_a=12.6, swing_v=390, edge_ns=20, max_v=446, normal_v=392) for x in ("LEG_A", "LEG_C"))
    section("Bus feed and current sensing")
    note("All bridge current passes T301 (1 to 100), so R301 shows 0.1 V per ampere. D301 lets only forward pulses through; D302 catches the reverse pulse at each commutation.", "Check T301's polarity at low voltage first: reversed, the current limit sees nothing.")
    ct = part("acdc1k", "PA1005", "T301", "1:100 20A", "Transformer_SMD:Transformer_CurrentSense_8.4x7.2mm", LCSC="C428625", MPN="PA1005.100NL"); cta = Net("CT_A"); volts(33, cta)
    ct["P1"] += bus; ct["P2"] += bb; ct["S1"] += cta; ct["S2"] += pg; ct["NC"] += NC
    d = part("Device", "D_TVS", "D302", "SMBJ20CA", "Diode_SMD:D_SMB", LCSC="C78414", MPN="SMBJ20CA"); d[1] += cta; d[2] += pg
    r("R302", "4.7k", cta, pg, Notes="resets the core between pulses"); sig("D301", cs_hi, cta); r("R301", "10R", cs_hi, pg, "1206")
    film("C301", "10u 500V", "C_Rect_L31.5mm_W15.0mm_P27.50mm_MKS4", bus, pg, "C2979674", "C3D2H106KB00C00", serves="T301.P1")
    section("Leg A and leg C")
    note("U301 and U302 switch one leg each. Their dead-time pins (51 ns) stop both transistors of a leg from ever being on together, whatever the controller does.", "High sides are fed by bootstrap: D303 and C304, D304 and C308.", "Behind T301 only 10 nF per leg sits directly on BUS_BR. R307 with C312, and R308 with C314, damp it: 400 nF without them would ring against T301 and upset the current limit.")
    for i, (u_, qh, ql, ph, ih, il, base) in enumerate((("U301", 301, 302, pa, oa, ob, 310), ("U302", 303, 304, pb, oc, od, 330))):
        x = "AC"[i]; u = part("Driver_FET", "UCC21520DW", u_, "UCC21520DWR", "Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm", LCSC="C601651", MPN="UCC21520DWR")
        gh, gl, oh, ol, vb, dt, bk = N(f"GH_{x}", f"GL_{x}", f"OH_{x}", f"OL_{x}", f"BOOT_{x}", f"DT_{x}", f"BOOT_R{x}"); volts(462, gh, oh, vb, normal=407); volts(16, gl, ol, bk); volts(5, dt); [declare(n, kind="switching", swing_v=15, edge_ns=20) for n in (gl, ol)]; [declare(n, kind="switching", swing_v=390, edge_ns=20) for n in (gh, oh, vb)]
        u["INA"] += ih; u["INB"] += il; u["VCCI"] += v15p; u["GND"] += pg; u["DIS"] += off; u["DT"] += dt; u["NC"] += NC; u["VDDA"] += vb; u["VSSA"] += ph; u["OUTA"] += oh; u["VDDB"] += v15p; u["VSSB"] += pg; u["OUTB"] += ol
        c(f"C{303 + 4 * i}", "1u 50V", v15p, pg, "0805", serves=f"{u_}.VCCI"); c(f"C{304 + 4 * i}", "1u 50V", vb, ph, "0805", serves=f"{u_}.VDDA"); c(f"C{305 + 4 * i}", "1u 50V", v15p, pg, "0805", serves=f"{u_}.VDDB"); c(f"C{306 + 4 * i}", "2.2n 50V", dt, pg, serves=f"{u_}.DT"); across(16, f"C{304 + 4 * i}")
        r(f"R{303 + 2 * i}", "5.1k", dt, pg, serves=f"{u_}.DT"); r(f"R{304 + 2 * i}", "4.7R", v15p, bk, "0805"); two("Device", "D", f"D{303 + i}", "ES1J", "Diode_SMD:D_SMA", vb, bk, "C412438", "ES1J")
        fet(f"Q{qh}", bb, ph, gh, 2.8, "sim/sizing.json at 200 V 5 A"); fet(f"Q{ql}", ph, pg, gl, 2.8, "sim/sizing.json at 200 V 5 A"); across(16, f"Q{qh}.G", f"Q{ql}.G")
        volts(462, gate(qh, oh, gh, ph, base), normal=407); volts(16, gate(ql, ol, gl, pg, base + 5))
        C(f"C{311 + 2 * i}", "10n 1kV", "Capacitor_SMD:C_1206_3216Metric", bb, pg, serves=f"Q{qh}.D", LCSC="C107192", MPN="CC1206KKX7RCBB103"); hot_loop(f"HL_{x}", bb, pg, [f"Q{qh}.D", f"Q{qh}.S", f"Q{ql}.D", f"Q{ql}.S"], [f"C{311 + 2 * i}"])
        dn = Net(f"BUS_D{x}"); volts(446, dn, normal=392); C(f"C{312 + 2 * i}", "100n 1kV", C1812, dn, pg, serves=f"R{307 + i}.2", **kv); two("Device", "R", f"R{307 + i}", "4.7R 2W", "Resistor_SMD:R_2512_6332Metric", bb, dn, "C7468231", "FRP2512F4R70TS", serves=f"Q{qh}.D"); heat(f"R{307 + i}", 1.3, "sim/ct_ring.py, 80 nH in the T301 path")
    section("Transformer")
    note("T302 is a separate 8-layer board: 8 turns in, two times 5 turns out, all board copper, with a ferrite core clamped on. The output turns are buried inside it: that is the main barrier between mains and output.", "A 4 uH inductor on the same board sits in series with P1. It lets the transistors switch softly and slows the rectifier edges.")
    sa, sb = (declare(Net(x), kind="switching", current_a=5, swing_v=490, edge_ns=50, max_v=1000, normal_v=910) for x in ("SEC_A1", "SEC_A2")); sc, sd = (declare(Net(x), kind="switching", current_a=5, swing_v=245, edge_ns=50, max_v=510, normal_v=455) for x in ("SEC_B1", "SEC_B2"))
    t = part("acdc1k", "T_PLANAR", "T302", "8T:5T+5T board", "acdc1k:MagneticsBoard_ELP64", MPN="acdc1k transformer board", Notes="own 8-layer 2 oz board; cores TDK B66295G0000X187 + B66295K0000X187 and E32/6/20 + PLT32/20/3.2, 3C95; at least 0.4 mm solid insulation between L2-L3 and L6-L7"); t["P1"] += pa; t["P2"] += pb; t["S1"] += sa; t["S2"] += sb; t["S3"] += sc; t["S4"] += sd; heat("T302", 14.7, "sim/sizing.json at 400 V, core 13 W", pads=[1])

with block("Primary Control"):
    note("Runs the bridge from the demand voltage that arrives through the isolated amplifier, and decides when it is safe to start.")
    section("UCC28951 phase-shift controller")
    note("Peak current mode: a higher demand lets more current through each pulse. R301 reaching 2 V is a hard limit, about 18 A in the transformer's primary.", "Unused: its synchronous rectifier outputs (OUTE, OUTF).")
    u = part("acdc1k", "UCC28951", "U401", "UCC28951PWR", "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", LCSC="C1849524", MPN="UCC28951PWR")
    vr, ep, en_, cm, ss, cs, ad, dab, dcd, def_, tm, rt, rs = N("VREF_P", "EA_P", "EA_N", "COMP", "SS", "CS", "ADEL", "DELAB", "DELCD", "DELEF", "TMIN", "RT", "RSUM"); volts(5.3, vr, ep, en_, cm, ss, cs, ad, dab, dcd, def_, tm, rt, rs); [declare(x, kind="sensitive") for x in (ep, en_, cm, cs, rt, rs, dab, dcd, tm)]
    u["VDD"] += v15p; u["GND"] += pg; u["VREF"] += vr; u["EA+"] += ep; u["EA-"] += en_; u["COMP"] += cm; u["SS/EN"] += ss; u["CS"] += cs; u["ADEL"] += ad; u["ADELEF"] += pg; u["DCM"] += pg
    u["OUTA"] += oa; u["OUTB"] += ob; u["OUTC"] += oc; u["OUTD"] += od; u["OUTE"] += NC; u["OUTF"] += NC; u["SYNC"] += NC; u["DELAB"] += dab; u["DELCD"] += dcd; u["DELEF"] += def_; u["TMIN"] += tm; u["RT"] += rt; u["RSUM"] += rs
    c("C401", "1u 50V", v15p, pg, "0805", serves="U401.VDD"); c("C402", "1u 25V", vr, pg, serves="U401.VREF"); c("C403", "100n 50V", ss, pg, serves="U401.SS/EN")
    r("R401", "39k", vr, rt, serves="U401.RT", Notes="150 kHz"); r("R402", "13k", dab, pg, serves="U401.DELAB"); r("R403", "18k", dcd, pg, serves="U401.DELCD"); r("R404", "13k", def_, pg, serves="U401.DELEF"); r("R405", "33k", tm, pg, serves="U401.TMIN", Notes="shortest pulse 0.2 us"); r("R406", "33k", rs, pg, serves="U401.RSUM", Notes="slope compensation 0.15 V/us")
    r("R407", "100R", cs_hi, cs, serves="U401.CS"); c("C404", "680p 50V", cs, pg, serves="U401.CS"); r("R408", "3.3k", cs, ad, serves="U401.ADEL"); r("R409", "10k", ad, pg, serves="U401.ADEL", Notes="dead time shrinks from about 100 ns at light load to the drivers' 51 ns at full current")
    expect("FSW", "2500 / (RT / 1000 / (VREF - 2.5) + 1)", 150, 0.05, "kHz", at="U401.RT", VREF="UCC28951.VREF", RT="R401")
    section("Demand amplifier")
    note("Turns the isolated amplifier's difference signal into COMP with a gain of 1.7. No signal, or no power on the output side, gives COMP = 0: the bridge stops.")
    r("R410", "10k", ea_p, ep, serves="U401.EA+"); r("R411", "16.9k", ep, pg, serves="U401.EA+"); r("R412", "10k", ea_n, en_, serves="U401.EA-"); r("R413", "16.9k", en_, cm, serves="U401.EA-"); c("C405", "100p 50V", ep, pg, serves="U401.EA+"); c("C406", "100p 50V", en_, cm, serves="U401.EA-")
    section("Isolated signals across the barrier")
    note("U402 carries the demand, U403 carries RUN in and BUS_OK out. The left half of each sits on the output side, the right half on the live side.")
    u = part("acdc1k", "AMC1311B", "U402", "AMC1311BDWVR", "Package_SO:SOIC-8_7.5x5.85mm_P1.27mm", LCSC="C783598", MPN="AMC1311BDWVR"); din = Net("DEMAND_F"); volts(3, din)
    u["VDD1"] += v5s; u["IN"] += din; u["SHTDN"] += trip; u["GND1"] += gnd; u["VDD2"] += v5p; u["OUTP"] += ea_p; u["OUTN"] += ea_n; u["GND2"] += pg
    r("R414", "100R", demand, din, serves="U402.IN"); c("C407", "1n 50V", din, gnd, serves="U402.IN"); c("C408", "100n 50V", v5s, gnd, serves="U402.VDD1"); c("C409", "1u 25V", v5s, gnd, serves="U402.VDD1"); c("C410", "100n 50V", v5p, pg, serves="U402.VDD2"); c("C411", "1u 25V", v5p, pg, serves="U402.VDD2")
    u = part("Isolator", "ISO7721DWV", "U403", "ISO7721FDWV", "Package_SO:SOIC-8_7.5x5.85mm_P1.27mm", LCSC="C5216479", MPN="ISO7721FDWV", Notes="F version: outputs go low when the far side has no power")
    u["VCC1"] += v5p; u["OUTA"] += run_p; u["INB"] += busok; u["GND1"] += pg; u["VCC2"] += v3; u["INA"] += run_s; u["OUTB"] += busok_s; u["GND2"] += gnd; c("C412", "100n 50V", v5p, pg, serves="U403.VCC1"); c("C413", "100n 50V", v3, gnd, serves="U403.VCC2")
    film("C414", "2.2n Y1 1kV", Y1, pg, gnd, Y1L, Y1M, Notes="returns switching noise that crosses T302; class Y1 because it bridges the barrier"); film("C415", "2.2n Y1 1kV", Y1, pg, pe, Y1L, Y1M)
    section("Start order and bus supervision")
    note("U404A closes the inrush relay after 0.2 s. U404B then frees the power factor stage, at 0.45 s. U404C reports BUS_OK above 350 V and drops it below 290 V.", "U404D is a second over-voltage guard with its own divider: above about 436 V it stops the power factor stage.", "The heatsink thermostat (opens when hot) feeds the timer: too hot, or unplugged, and the power factor stage stops.")
    r25, tmr, tth, mon, ovd = N("REF25_P", "TIMER", "THERMOSTAT", "BUS_MON", "BUS_OV"); volts(2.6, r25); volts(16, tmr, tth); volts(5.3, mon, ovd); rly = Net("RELAY_ON"); volts(16, rly); monf = Net("BUS_MON_F"); volts(5.3, monf)
    j = part("Connector_Generic", "Conn_01x02", "J401", "HEATSINK 85C NC", "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical", LCSC="C158012", MPN="B2B-XH-A(LF)(SN)", Notes="KSD9700 85 C normally-closed thermostat, insulated type; live mains side"); j[1] += v15p; j[2] += tth
    r("R415", "100k", tth, tmr); r("R416", "1M", tmr, pg); c("C416", "10u 25V", tmr, pg, "0805"); sig("D401", v15p, tmr)
    u = part("Comparator", "LM339", "U404", "LM339DR", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", LCSC="C7948", MPN="LM339DR"); u["V+"] += v15p; u["V-"] += pg; c("C417", "100n 50V", v15p, pg, serves="U404.V+")
    u[5] += tmr; u[4] += r25; u[2] += rly; u[7] += tmr; u[6] += v5p; u[1] += fb; u[9] += monf; u[8] += r25; u[14] += busok; u[11] += r25; u[10] += ovd; u[13] += fb
    r("R417", "10k", v15p, rly); nfet("Q401", rk, rly, pg); across(16, "Q401.G")
    z = part("Reference_Voltage", "LM4040DBZ-2.5", "U405", "LM4040D25", "Package_TO_SOT_SMD:SOT-23", LCSC="C107244", MPN="LM4040D25FTA"); z["K"] += r25; z["A"] += pg; z["NC"] += NC; r("R418", "2.2k", v5p, r25); c("C418", "100n 50V", r25, pg)
    m1, m2, o1, o2 = N("BMON_1", "BMON_2", "BOV_1", "BOV_2"); volts(300, m1, o1, normal=265); volts(155, m2, o2, normal=135)
    m3, o3 = N("BMON_3", "BOV_3"); volts(12, m3, o3)
    r("R419", "330k", bus, m1, "1206"); r("R420", "330k", m1, m2, "1206"); r("R421", "330k", m2, m3, "1206"); r("R422", "10k", m3, mon); r("R423", "7.87k", mon, pg); r("R424", "10k", mon, monf); r("R425", "180k", monf, busok); r("R426", "10k", v5p, busok); c("C419", "10n 50V", monf, pg)
    r("R427", "330k", bus, o1, "1206"); r("R428", "330k", o1, o2, "1206"); r("R429", "330k", o2, o3, "1206"); r("R430", "10k", o3, ovd); r("R431", "5.76k", ovd, pg); c("C420", "10n 50V", ovd, pg)
    expect("BUS_OV", "VR * (1 + (R1 + R2 + R3 + R4) / Rb)", 436.5, 0.035, "V", at="U404.10", VR="LM4040.VREF", R1="R427", R2="R428", R3="R429", R4="R430", Rb="R431")
    section("Run logic and 5 V")
    note("BRIDGE_OFF is high unless both RUN and BUS_OK are high. It stops the bridge twice over: at the drivers, and by holding soft-start low.")
    u = part("74xGxx", "74LVC1G00", "U406", "SN74LVC1G00DBVR", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C7826", MPN="SN74LVC1G00DBVR"); u[1] += run_p; u[2] += busok; u[4] += off; u["VCC"] += v5p; u["GND"] += pg; c("C421", "100n 50V", v5p, pg, serves="U406.VCC"); nfet("Q402", ss, off, pg)
    r("R432", "100k", run_p, pg)
    u = part("Regulator_Linear", "L78L05_SOT89", "U407", "78L05G", "Package_TO_SOT_SMD:SOT-89-3", LCSC="C71136", MPN="78L05G-AB3-R"); u["IN"] += v15p; u["GND"] += pg; u["OUT"] += v5p; c("C422", "330n 25V", v15p, pg, serves="U407.IN"); c("C423", "10u 25V", v5p, pg, "0805", serves="U407.OUT"); heat("U407", 0.2, "20 mA from 15 V")
    tp("TP401", cm); tp("TP402", cs); tp("TP403", oa); tp("TP404", v5p); tp("TP405", pg)

with block("Rectifier and Output"):
    note("From here on everything is on the isolated side. GND is the output's minus terminal; it may float up to 400 V from earth.")
    section("Two rectifier bridges with clamps")
    note("Each half winding has its own bridge, so each diode sees at most about 490 V.", "D505 with C501, and D514 with C502, catch the ringing at every edge. R501 to R504 pass most of that energy on to the output.")
    rp = declare(Net("RECT_P"), kind="switching", current_a=10, swing_v=910, edge_ns=50, max_v=1000, normal_v=910); ran, rbp = (declare(Net(x), kind="switching", current_a=5, swing_v=455, edge_ns=50, max_v=510, normal_v=455) for x in ("RECT_MID_A", "RECT_MID_B"))
    for ref, k_, a_ in (("D501", rp, sa), ("D502", rp, sb), ("D503", sa, ran), ("D504", sb, ran), ("D510", rbp, sc), ("D511", rbp, sd), ("D512", sc, isn), ("D513", sd, isn)): sic(ref, k_, a_, 2.8, "sim/sizing.json: 5 A bridge, 1.13 V each half the time")
    ca, cb, m1, m2 = N("CLAMP_A", "CLAMP_B", "CLR_A", "CLR_B"); volts(1000, ca, normal=910); volts(510, cb, normal=455); volts(720, m1, normal=655); volts(475, m2, normal=430)
    for d_, c_, top_, cl, bot in (("D505", "C501", rp, ca, ran), ("D514", "C502", rbp, cb, isn)): two("Device", "D", d_, "STTH112U 1200V", "Diode_SMD:D_SMB", cl, top_, "C56792", "STTH112U"); film(c_, "22n 1.6kV", "C_Rect_L18.0mm_W8.0mm_P15.00mm_FKS3_FKP3", cl, bot, "C328908", "C823C223J60C000", serves=d_ + ".K")
    for ref, a, b in (("R501", ca, m1), ("R502", m1, vout), ("R503", cb, m2), ("R504", m2, vout)): two("Device", "R", ref, "10k 5W", "Resistor_THT:R_Axial_DIN0617_L17.0mm_D6.0mm_P25.40mm_Horizontal", a, b, "C122025", "MOF5WS-10KΩ±5% T"); heat(ref, 2.9, "5.7 W in two, sim/psfb_wave.json at 185 V 5.4 A")
    section("Range switch")
    note("Below about 175 V Q502 and Q503 put the two bridges in parallel: 10 A from two times 5 A, and half the current in everything ahead of the transformer.", "Above it Q501 alone puts them in series for up to 400 V. RANGE high = series.", "U502 and U503 keep Q501 off for 0.5 us before and after the other two are on. With no drive at all the body diodes give the parallel range, which is the safe one.")
    gm, gu, gl = N("GR_MID", "GR_UP", "GR_LOW"); fet("Q501", rbp, ran, gm, 1.5, "5 A in 60 mohm"); fet("Q502", rp, rbp, gu, 1.5, "5 A in 60 mohm"); fet("Q503", ran, isn, gl, 1.5, "5 A in 60 mohm"); across(16, "Q501.G", "Q502.G", "Q503.G")
    rng, rngn = N("RANGE", "RANGE_N"); volts(3.5, rng); volts(5.3, rngn); nfet("Q504", rngn, rng, gnd); r("R514", "10k", rng, gnd); r("R515", "10k", v5s, rngn)
    om, ou, ol, bm, bu, bmr, bur, t1, t2 = N("OR_MID", "OR_UP", "OR_LOW", "BOOT_MID", "BOOT_UP", "BOOT_RM", "BOOT_RU", "DT_R1", "DT_R2"); volts(526, gm, gu, om, ou, bm, bu, normal=471); volts(16, gl, ol, bmr, bur); volts(5, t1, t2); [declare(x, kind="switching", swing_v=455, edge_ns=50) for x in (gm, gu, om, ou, bm, bu)]
    for u_, a_, b_ in (("U502", (bm, ran, om), (bu, rbp, ou)), ("U503", None, (v15s, isn, ol))):
        u = part("Driver_FET", "UCC21520DW", u_, "UCC21520DWR", "Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm", LCSC="C601651", MPN="UCC21520DWR"); u["INA"] += rng; u["INB"] += rngn; u["VCCI"] += v5s; u["GND"] += gnd; u["DIS"] += gnd; u["DT"] += (t1 if a_ else t2); u["NC"] += NC
        if a_: u["VDDA"] += a_[0]; u["VSSA"] += a_[1]; u["OUTA"] += a_[2]
        else: u["VDDA"] += v15s; u["VSSA"] += isn; u["OUTA"] += NC
        u["VDDB"] += b_[0]; u["VSSB"] += b_[1]; u["OUTB"] += b_[2]
    r("R516", "51k", t1, gnd, serves="U502.DT", Notes="0.5 us"); r("R517", "51k", t2, gnd, serves="U503.DT", Notes="0.5 us"); c("C511", "2.2n 50V", t1, gnd, serves="U502.DT"); c("C512", "2.2n 50V", t2, gnd, serves="U503.DT"); c("C513", "100n 50V", v5s, gnd, serves="U502.VCCI"); c("C514", "100n 50V", v5s, gnd, serves="U503.VCCI")
    c("C515", "4.7u 25V", bm, ran, "0805", serves="U502.VDDA"); c("C516", "4.7u 25V", bu, rbp, "0805", serves="U502.VDDB"); c("C517", "1u 50V", v15s, isn, "0805", serves="U503.VDDB"); across(16, "C515", "C516")
    for d_, r_, k_, m_ in (("D515", "R518", bm, bmr), ("D516", "R519", bu, bur)): two("Device", "D", d_, "ES1J", "Diode_SMD:D_SMA", k_, m_, "C412438", "ES1J"); r(r_, "4.7R", v15s, m_, "0805")
    for r_, rd, q_, o_, g_, s_ in (("R520", "R521", "Q501", om, gm, ran), ("R522", "R523", "Q502", ou, gu, rbp), ("R524", "R525", "Q503", ol, gl, isn)): r(r_, "10R", o_, g_, "0805", serves=q_ + ".G"); r(rd, "10k", g_, s_, serves=q_ + ".G")
    section("Output filter")
    note("L501 smooths the pulses into DC. The output capacitors are only 200 uF, so a short circuit dumps little energy (16 J at 400 V).")
    l = part("Device", "L_Iron", "L501", "355uH 12A", "acdc1k:L_Wuerth_WE-TORPFC_T37", MPN="760801403", Notes="Wuerth WE-TORPFC, not at LCSC: DigiKey; 35 mohm, 23 A for -30 %"); l[1] += rp; l[2] += vout; heat("L501", 7.5, "sim/sizing.json at 100 V 10 A", pads=[1])
    for ref in ("C503", "C504"): q = part("Device", "C_Polarized", ref, "100u 450V", "Capacitor_THT:CP_Radial_D18.0mm_P7.50mm", LCSC="C365684", MPN="450BXW100MEFR18X30"); q[1] += vout; q[2] += gnd
    film("C505", "4.7u 630V", "C_Rect_L31.5mm_W11.0mm_P27.50mm_MKS4", vout, gnd, "C2763987", "CFC2J475JP1I3300J100"); C("C506", "100n 1kV", C1812, vout, gnd, **kv)
    section("Current shunt and amplifier")
    note("All output current returns through R506. U501 makes 0.2 V per ampere: 2.0 V at 10 A.")
    two("Device", "R", "R506", "0.004R 3W", "Resistor_SMD:R_2512_6332Metric", gnd, isn, "C2091033", "WSLP25124L000FEA"); heat("R506", 0.4, "10 A in 4 mohm"); kp, kn = N("SH_P", "SH_N"); volts(1, kp, kn); r("R507", "10R", gnd, kp, "0805", serves="U501.+"); r("R508", "10R", isn, kn, "0805", serves="U501.-")
    c("C507", "10n 50V", kp, kn, serves="U501.+")
    u = part("Amplifier_Current", "INA180A2", "U501", "INA180A2", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C2059691", MPN="INA180A2QDBVRQ1"); u["+"] += kp; u["-"] += kn; u["V+"] += v5s; u["GND"] += gnd; u[1] += isp; c("C508", "100n 50V", v5s, gnd, serves="U501.V+"); kelvin("K_OUT", "R506", gnd, isn)
    section("Output terminal and protection")
    note("D506 protects the output if a battery or motor is connected backwards for a moment. R509 to R511 drain the output when nothing else does; D507 glows while it holds a dangerous voltage.")
    j = part("Connector", "Screw_Terminal_01x02", "J501", "DC OUT 0-400V 10A + -", "TerminalBlock_Ningbo-Kagnex:TerminalBlock_Ningbo-Kagnex_HB9500_1x02_P9.5mm", LCSC="C60785", MPN="HB9500-9.5-02P-13-00A"); j[1] += vout; j[2] += gnd
    two("Diode", "1N5408", "D506", "1N5408", "Diode_THT:D_DO-201AD_P15.24mm_Horizontal", vout, gnd, "C2460", "1N5408")
    b1, b2, b3 = N("OBL_1", "OBL_2", "OBL_3"); volts(290, b1, normal=267); volts(147, b2, normal=135); volts(3, b3)
    for ref, a, b in (("R509", vout, b1), ("R510", b1, b2), ("R511", b2, b3)): two("Device", "R", ref, "33k 1W", "Resistor_SMD:R_2512_6332Metric", a, b, "C30706", "25121WF3302T4E"); heat(ref, 0.53, "133 V in 33 k")
    led("D507", b3, gnd); film("C509", "2.2n Y1 1kV", Y1, vout, pe, Y1L, Y1M); film("C510", "2.2n Y1 1kV", Y1, gnd, pe, Y1L, Y1M); tp("TP501", vout); tp("TP502", gnd); tp("TP503", isp)

with block("Output Control"):
    note("Two amplifiers watch the output, one for voltage and one for current. Whichever asks for less wins and becomes DEMAND, so the supply slides from constant voltage to constant current by itself.")
    vs, vset, iset = N("VSENSE", "VSET", "ISET"); volts(5.3, vs); volts(2.6, vset, iset); [declare(x, kind="sensitive") for x in (vs, vset, iset)]
    vna, vnb, ina, vo_, co_, vz, iz = N("CV_N", "CV_Z", "CC_N", "CV_OUT", "CC_OUT", "CV_X", "CC_Z"); volts(5.3, vna, vnb, ina, vo_, co_, vz, iz); [declare(x, kind="sensitive") for x in (vna, ina)]
    section("Voltage sense")
    note("Divides the output by 199: 400 V reads as 2.0 V. U601A buffers it for the loop and for the controller.")
    d1, d2 = N("VDIV_1", "VDIV_2"); volts(290, d1, normal=267); volts(147, d2, normal=135)
    r("R601", "330k", vout, d1, "1206"); r("R602", "330k", d1, d2, "1206"); r("R603", "330k", d2, vdiv, "1206"); r("R604", "4.99k", vdiv, gnd); c("C601", "680p 50V", vdiv, gnd)
    u = part("Amplifier_Operational", "TLV9064", "U601", "TLV9064IDR", "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", LCSC="C388176", MPN="TLV9064IDR"); u["V+"] += v5s; u["V-"] += gnd; c("C602", "100n 50V", v5s, gnd, serves="U601.V+")
    u[3] += vdiv; u[2] += vs; u[1] += vs
    section("Voltage loop, current loop, lowest wins")
    note("D601 joins both amplifiers: only the lower one can pull DEMAND down. The capacitors feed back from DEMAND itself, so the idle loop is ready to take over without a jump.")
    r("R605", "10k", vs, vna, serves="U601.6"); u[5] += vset; u[6] += vna; u[7] += vo_; r("R606", "330k", vna, vz, serves="U601.6"); c("C603", "1.5n 50V", vz, demand); c("C604", "22p 50V", vna, demand, serves="U601.6")
    r("R607", "10k", isp, ina, serves="U601.9"); u[10] += iset; u[9] += ina; u[8] += co_; r("R608", "2.2k", ina, iz, serves="U601.9"); c("C605", "2.2n 50V", iz, demand)
    u[12] += gnd; u[13] += vnb; u[14] += vnb
    d = part("Diode", "BAT54A", "D601", "BAT54A", "Package_TO_SOT_SMD:SOT-23", LCSC="C130910", MPN="BAT54A,215"); d[1] += vo_; d[2] += co_; d[3] += demand
    r25 = Net("REF25_OVP"); volts(2.6, r25); r("R609", "5.1k", r25, demand)
    section("Set points")
    note("The controller's two DAC outputs, 0 to 2.5 V: 200 V per volt, 5 A per volt. With blank firmware R612 and R613 hold both at zero.")
    da, di = N("DAC_V", "DAC_I"); volts(3.5, da, di); r("R610", "1k", da, vset); r("R611", "1k", di, iset); r("R612", "100k", vset, gnd); r("R613", "100k", iset, gnd); c("C606", "100n 50V", vset, gnd); c("C607", "100n 50V", iset, gnd)
    section("Independent over-voltage trip, 425 V")
    note("Own divider, own reference, own comparator. It stops the converter two ways: OVP_TRIP shuts the isolated amplifier, OVP_N drops RUN.", "D602 pulls the threshold down after a trip, so it stays tripped until the output is below about 60 V.")
    ovs, ovr, ovn = N("OVP_S", "OVP_REF", "OVP_N"); volts(2.6, ovs, ovr); volts(3.5, ovn); o1, o2 = N("ODIV_1", "ODIV_2"); volts(290, o1, normal=267); volts(147, o2, normal=135)
    r("R614", "330k", vout, o1, "1206"); r("R615", "330k", o1, o2, "1206"); r("R616", "330k", o2, ovs, "1206"); r("R617", "4.99k", ovs, gnd); c("C608", "1n 50V", ovs, gnd)
    z = part("Reference_Voltage", "LM4040DBZ-2.5", "U602", "LM4040D25", "Package_TO_SOT_SMD:SOT-23", LCSC="C107244", MPN="LM4040D25FTA"); z["K"] += r25; z["A"] += gnd; z["NC"] += NC; r("R618", "1k", v5s, r25); c("C609", "100n 50V", r25, gnd)
    r("R619", "3.01k", r25, ovr); r("R620", "17.4k", ovr, gnd); schottky("D602", ovn, ovr)
    u = part("Comparator", "LM393", "U603", "LM393DR2G", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", LCSC="C7955", MPN="LM393DR2G"); u["V+"] += v5s; u["V-"] += gnd; c("C610", "100n 50V", v5s, gnd, serves="U603.V+")
    u[3] += ovr; u[2] += ovs; u[1] += ovn; u[5] += ovs; u[6] += ovr; u[7] += trip; r("R621", "10k", v3, ovn); r("R622", "10k", v5s, trip)
    expect("OVP", "VR * Rb2 / (Rt2 + Rb2) * (1 + (R1 + R2 + R3) / Rb)", 425, 0.035, "V", at="U603.2", VR="LM4040.VREF", Rt2="R619", Rb2="R620", R1="R614", R2="R615", R3="R616", Rb="R617")
    mrun = Net("MCU_RUN"); volts(3.5, mrun)
    u = part("74xGxx", "74LVC1G08", "U604", "SN74LVC1G08DBVR", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C7666", MPN="SN74LVC1G08DBVR"); u[1] += mrun; u[2] += ovn; u[4] += run_s; u["VCC"] += v3; u["GND"] += gnd; c("C611", "100n 50V", v3, gnd, serves="U604.VCC"); r("R623", "10k", mrun, gnd)
    section("Supplies and fan")
    note("15 V to 12 V for the fan, to 5 V for the analog parts, to 3.3 V for the logic. The fan runs at full speed until the controller slows it.")
    v12 = Net("12V_FAN"); declare(v12, kind="power", current_a=0.3, max_v=12.6)
    u = part("Regulator_Linear", "LM78M05_TO252", "U605", "L78M12CDT", "Package_TO_SOT_SMD:TO-252-3_TabPin2", LCSC="C16424", MPN="L78M12CDT-TR"); u["VI"] += v15s; u["GND"] += gnd; u["VO"] += v12; c("C612", "1u 50V", v15s, gnd, "0805", serves="U605.VI"); c("C613", "10u 25V", v12, gnd, "0805", serves="U605.VO"); heat("U605", 0.9, "3 V at 0.3 A")
    u = part("Regulator_Linear", "LM78M05_TO252", "U606", "L78M05ABDT", "Package_TO_SOT_SMD:TO-252-3_TabPin2", LCSC="C58069", MPN="L78M05ABDT-TR"); u["VI"] += v15s; u["GND"] += gnd; u["VO"] += v5s; c("C614", "1u 50V", v15s, gnd, "0805", serves="U606.VI"); c("C615", "10u 25V", v5s, gnd, "0805", serves="U606.VO"); heat("U606", 0.8, "10 V at 80 mA")
    u = part("Regulator_Linear", "AP2112K-3.3", "U607", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C51118", MPN="AP2112K-3.3TRG1"); u["VIN"] += v5s; u["EN"] += v5s; u["GND"] += gnd; u["NC"] += NC; u["VOUT"] += v3; c("C616", "1u 25V", v5s, gnd, serves="U607.VIN"); c("C617", "10u 25V", v3, gnd, "0805", serves="U607.VOUT")
    pwm, tach, fp = N("FAN_PWM", "FAN_TACH", "FAN_G"); volts(5.3, pwm); volts(3.5, fp, tach)
    j = part("Connector_Generic", "Conn_01x04", "J601", "FAN 12V", "Connector:FanPinHeader_1x04_P2.54mm_Vertical", LCSC="C240840", MPN="470531000"); j[1] += gnd; j[2] += v12; j[3] += tach; j[4] += pwm; nfet("Q601", pwm, fp, gnd); r("R624", "10k", fp, gnd); r("R625", "10k", v3, tach)
    tp("TP601", demand); tp("TP602", vs); tp("TP603", v5s); tp("TP604", v15s)

with block("Controller and USB"):
    note("A small microcontroller sets voltage and current, enforces the 1000 W limit and talks over USB. The analog loops and the over-voltage trip work without it.", "The panel and programming headers sit at the OUTPUT's potential: up to 400 V from earth. Only the USB socket is safe to touch.")
    section("STM32G071 microcontroller")
    note("With blank firmware RUN stays low and both set points stay at zero: no output.", "VREF+ comes from U702, 2.5 V within 0.2 %, so the set points do not follow the 3.3 V rail.")
    u = part("MCU_ST_STM32G0", "STM32G081CBTx", "U701", "STM32G071C8T6", "Package_QFP:LQFP-48_7x7mm_P0.5mm", LCSC="C529341", MPN="STM32G071C8T6", Notes="drawn with the pin-identical STM32G081 symbol")
    vrf, vmon, imon, ntc, sda, scl, ea, eb, btn, rst, dio, clk, lg, lr = N("REF25_ADC", "ADC_V", "ADC_I", "HEATSINK_T", "SDA", "SCL", "ENC_A", "ENC_B", "BUTTON", "NRST", "SWDIO", "SWCLK", "LED_RUN", "LED_FAULT"); volts(3.5, vmon, imon, ntc, sda, scl, ea, eb, btn, rst, dio, clk, lg, lr); volts(2.6, vrf)
    m = {"4": v3, "5": vrf, "6": v3, "7": gnd, "10": rst, "11": vmon, "12": imon, "13": ntc, "15": da, "16": di, "17": fp, "18": tach, "19": mrun, "20": busok_s, "21": ovn, "22": ea, "23": eb, "24": btn, "29": tx_s, "32": rx_s, "35": dio, "36": clk, "42": lg, "43": lr, "44": rng, "45": scl, "46": sda}
    for p in u.pins: u[p["num"]] += m.get(p["num"], NC)
    c("C701", "100n 50V", v3, gnd, serves="U701.VDD"); c("C702", "4.7u 25V", v3, gnd, "0805", serves="U701.VDD"); c("C703", "1u 25V", vrf, gnd, serves="U701.VREF+"); c("C704", "100n 50V", rst, gnd, serves="U701.10")
    u = part("Reference_Voltage", "REF3025", "U702", "REF3025AIDBZR", "Package_TO_SOT_SMD:SOT-23", LCSC="C11334", MPN="REF3025AIDBZR"); u["IN"] += v3; u["OUT"] += vrf; u["GND"] += gnd; c("C705", "1u 25V", v3, gnd, serves="U702.IN")
    r("R701", "1k", vs, vmon); c("C706", "10n 50V", vmon, gnd, serves="U701.11"); r("R702", "1k", isp, imon); c("C707", "10n 50V", imon, gnd, serves="U701.12")
    section("Heatsink sensor, lights, headers")
    note("J701: 10 k sensor (NTC) on the rectifier heatsink; a 3-pin plug, so it can not be swapped with the live 2-pin J401. J702: programming. J703: optional front panel with display, knob and button.")
    j = part("Connector_Generic", "Conn_01x03", "J701", "HEATSINK NTC 10k", "Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical", LCSC="C144394", MPN="B3B-XH-A(LF)(SN)", Notes="three pins on purpose: the mains-side thermostat plug J401 has two and must not fit here"); j[1] += ntc; j[2] += gnd; j[3] += gnd; r("R703", "10k", v3, ntc); c("C708", "100n 50V", ntc, gnd)
    a, b = N("LEDG_A", "LEDR_A"); volts(3.5, a, b); r("R704", "1k", lg, a); led("D701", a, gnd, "green"); r("R705", "1k", lr, b); led("D702", b, gnd)
    j = part("Connector_Generic", "Conn_01x05", "J702", "SWD 3V3 IO CLK RST G", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical", LCSC="C492404", MPN="PZ254V-11-05P"); [j[i + 1].__iadd__(n) for i, n in enumerate((v3, dio, clk, rst, gnd))]
    j = part("Connector_Generic", "Conn_01x08", "J703", "PANEL 5V 3V3 G SDA SCL A B BTN", "Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical", LCSC="C492407", MPN="PZ254V-11-08P"); [j[i + 1].__iadd__(n) for i, n in enumerate((v5s, v3, gnd, sda, scl, ea, eb, btn))]
    r("R706", "4.7k", v3, sda); r("R707", "4.7k", v3, scl); r("R708", "10k", v3, ea); r("R709", "10k", v3, eb); r("R710", "10k", v3, btn)
    section("USB, isolated")
    note("U703 is the second reinforced barrier: the output may float 400 V away from the computer. Everything on the USB side is powered by the USB cable.")
    vb, vbf, dp, dn, cc1, cc2, v33u, txd, rxd, shd = N("USB_VBUS", "USB_5V", "USB_DP", "USB_DM", "USB_CC1", "USB_CC2", "USB_V3", "U_TXD", "U_RXD", "USB_SHLD"); volts(5.5, vb, vbf, cc1, cc2, txd, rxd); volts(3.6, dp, dn, v33u); volts(1, shd); declare(vb, kind="power", current_a=0.5); declare(vbf, kind="power", current_a=0.5)
    j = part("Connector", "USB_C_Receptacle_USB2.0_16P", "J704", "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", LCSC="C165948", MPN="TYPE-C-31-M-12"); j["VBUS"] += vb; j["GND"] += ug; j["CC1"] += cc1; j["CC2"] += cc2; j["D+"] += dp; j["D-"] += dn; j["SBU1"] += NC; j["SBU2"] += NC; j["SHIELD"] += shd
    r("R711", "5.1k", cc1, ug); r("R712", "5.1k", cc2, ug); r("R713", "1M", shd, ug); c("C709", "10n 50V", shd, ug)
    two("Device", "Polyfuse", "F701", "0.5A 30V", "Fuse:Fuse_1206_3216Metric", vb, vbf, "C720075", "JK-nSMD050-30")
    e = part("Power_Protection", "USBLC6-2SC6", "D703", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", LCSC="C2687116", MPN="USBLC6-2SC6"); e["I/O1"] += dp; e["I/O2"] += dn; e["VBUS"] += vbf; e["GND"] += ug
    u = part("Interface_USB", "CH340E", "U704", "CH340E", "Package_SO:MSOP-10_3x3mm_P0.5mm", LCSC="C99652", MPN="CH340E"); u["UD+"] += dp; u["UD-"] += dn; u["GND"] += ug; u["VCC"] += vbf; u["V3"] += v33u; u["TXD"] += txd; u["RXD"] += rxd; u["~{RTS}"] += NC; u["~{CTS}"] += NC; u["TNOW"] += NC
    c("C710", "100n 50V", vbf, ug, serves="U704.VCC"); c("C711", "4.7u 25V", vbf, ug, "0805", serves="U704.VCC"); c("C712", "100n 50V", v33u, ug, serves="U704.V3")
    u = part("Isolator", "ISO7721DWV", "U703", "ISO7721FDWV", "Package_SO:SOIC-8_7.5x5.85mm_P1.27mm", LCSC="C5216479", MPN="ISO7721FDWV"); u["VCC1"] += vbf; u["GND1"] += ug; u["INB"] += txd; u["OUTB"] += rx_s; u["INA"] += tx_s; u["OUTA"] += rxd; u["VCC2"] += v3; u["GND2"] += gnd; c("C713", "100n 50V", vbf, ug, serves="U703.VCC1"); c("C714", "100n 50V", v3, gnd, serves="U703.VCC2")

across(510, "Q501.D", "Q502.D", "Q503.D"); across(16, "U301.VDDA", "U301.OUTA", "U302.VDDA", "U302.OUTA", "U502.VDDA", "U502.OUTA", "U502.VDDB", "U502.OUTB")
for p_ in ("U301.9 (VSSB)", "U302.9 (VSSB)", "U402.4 (GND1)", "U402.5 (GND2)", "U403.4 (GND1)", "U403.5 (GND2)", "U404.12 (V-)", "U601.11 (V-)", "U603.4 (V-)", "U703.4 (GND1)", "U703.5 (GND2)"): waive("ground: supply pin " + p_, "a ground pin of the part under another name")
waive("ground: U101.7", "the bridge controller's ground is the bridge minus node, 15 mohm from PGND")
waive("exclusive: Output Control/OVP", "C608 only filters"); waive("exclusive: Power Factor Stage/BUS", "C214 filters; U404 pulls the node low through open collectors to stop the stage"); waive("exclusive: Primary Control/BUS_OV", "C420 only filters")

overview("1000 W isolated supply: 120 V AC in, 0 to 400 V DC out, 10 A or 1000 W", {
    "120 V outlet": (0, 0, "15 A circuit, earthed plug"), "AC Input": (1, 0, "Fuse, filter, inrush limiter, active bridge, bias supplies"), "Power Factor Stage": (2, 0, "Boost converter: sine-wave line current, 390 V bus"),
    "Isolated Bridge": (3, 0, "Four transistors at 150 kHz and the transformer"), "Primary Control": (3, 1, "Phase-shift controller, start order, signals across the barrier"), "Rectifier and Output": (4, 0, "Two rectifiers, range switch, output filter, shunt"),
    "Output Control": (4, 1, "Voltage and current loops, over-voltage trip, fan"), "Controller and USB": (4, 2, "Set points, 1000 W limit, isolated USB"), "Load": (5, 0, "0 to 400 V, floats from earth"), "Computer": (5, 2, "USB-C")},
    [("120 V outlet", "AC Input", "120 V"), ("AC Input", "Power Factor Stage", "rectified line"), ("Power Factor Stage", "Isolated Bridge", "390 V bus"), ("Isolated Bridge", "Rectifier and Output", "transformer, ISOLATED"), ("Rectifier and Output", "Load", "0 to 400 V"),
     ("Primary Control", "Isolated Bridge", "DRV_A to DRV_D"), ("Output Control", "Primary Control", "DEMAND, RUN, ISOLATED"), ("Rectifier and Output", "Output Control", "voltage and current"), ("Controller and USB", "Output Control", "VSET, ISET, RUN"), ("Controller and USB", "Computer", "USB, ISOLATED")],
    ["DANGER: AC Input, Power Factor Stage, Isolated Bridge and Primary Control are live mains. The bus holds 390 V for minutes after unplugging.",
     "Three grounds that must never be joined: PGND = live side, GND = output minus, UGND = USB. PE = earth, on the heatsinks only.",
     "Where the barrier is crossed: T302, PS102, U402, U403 and C414 between mains and output; U703 between output and USB.",
     "Below about 175 V out the two rectifiers work in parallel, above it in series (RANGE).",
     "The output limit is 10 A up to 100 V and 1000 W above it. The analog loop holds the set current; the controller lowers it as the voltage rises.",
     "Part numbers: 1xx AC Input, 2xx Power Factor Stage, 3xx Isolated Bridge, 4xx Primary Control, 5xx Rectifier and Output, 6xx Output Control, 7xx Controller and USB."])

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

"""rgbtile: board A of the linked light set. Round 100 mm, 19 addressable red-green-blue LEDs, an ESP-12F (ESP8266) module that runs WLED
(Wi-Fi, updates over the air, its own device in Home Assistant). Each of the six sides has a contact board (rgbedge) on three wires,
and a switch here that keeps it dead until a neighbour is there. The LED supply latches off above about 0.47 A, so a wrong setting in the app cannot overheat the PLA around it.
Asked for by Logan 2026-12-31. README.md has the choices and their reasons."""
import sys
from kernel import *

gnd, bus, vin, v5, vled, v3 = Net("GND"), Net("15V"), Net("15V_TILE"), Net("5V"), Net("5V_LED"), Net("3V3")
volts(0, gnd)
declare(bus, kind="power", current_a=1.5, max_v=17.4, normal_v=15)        # 17.4 V: the power board's over-voltage cut-off at its highest
declare(vin, kind="power", current_a=0.35, max_v=17.4, normal_v=15)
declare(v5, kind="power", current_a=1.0, max_v=5.2, normal_v=5.05)
declare(vled, kind="power", current_a=0.5, max_v=5.2, normal_v=5.05)
declare(v3, kind="power", current_a=0.5, max_v=3.4, normal_v=3.35)       # AP2112K 3.3 V + 1.5 %; 0.5 A peak in the module's data sheet, about 0.08 A on average
tx_h, rx_h, txd = Net("SET_TX"), Net("SET_RX"), Net("MCU_TX"); volts(3.6, tx_h, rx_h, txd)
led_en, mcu_en, din3, data = Net("LED_EN"), Net("MCU_LED_EN"), Net("LED_DATA_3V3"), Net("LED_DATA"); volts(3.4, led_en, mcu_en, din3); volts(5.2, data, normal=5.05)
declare(din3, kind="switching", swing_v=3.3, edge_ns=5); declare(data, kind="switching", swing_v=5, edge_ns=5)

R10K, R100, R470 = dict(LCSC="C25804", MPN="0603WAF1002T5E"), dict(LCSC="C22775", MPN="0603WAF1000T5E"), dict(LCSC="C23179", MPN="0603WAF4700T5E")
R100K, R56K, R13K = dict(LCSC="C25803", MPN="0603WAF1003T5E"), dict(LCSC="C23206", MPN="0603WAF5602T5E"), dict(LCSC="C22797", MPN="0603WAF1302T5E")
C100N, C1U, C10U, C22U = dict(LCSC="C14663", MPN="CC0603KRX7R9BB104"), dict(LCSC="C15849", MPN="CL10A105KB8NNNC"), dict(LCSC="C15850", MPN="CL21A106KAYNNNE"), dict(LCSC="C45783", MPN="CL21A226MAQNNNE")
def tp(k, net, val): part("Connector", "TestPoint", f"TP{k}", val, "TestPoint:TestPoint_Pad_D1.5mm")[1] += net

with block("Sides"):
    for k in range(1, 7):                        # one per side: 15 V goes out only while the neighbour's DETECT pin is there (sim/seam_lean.py)
        section(f"Side {k}")
        edge, gate, det = declare(Net(f"EDGE{k}"), kind="power", current_a=1.5, max_v=17.4, normal_v=15), Net(f"GATE{k}"), Net(f"DETECT{k}"); volts(17.4, gate, det)
        q = part("Transistor_FET", "AO3401A", f"Q{k}", "AO3401A", "Package_TO_SOT_SMD:SOT-23", LCSC="C15127", MPN="AO3401A"); q["S"] += bus; q["G"] += gate; q["D"] += edge
        R(f"R4{k}1", "10k 1%", "0603", bus, gate, **R10K); C(f"C4{k}1", "10u 25V", "0805", bus, gate, **C10U); across(8.7, f"C4{k}1", f"Q{k}.G")
        R(f"R4{k}2", "10k 1%", "0603", gate, det, **R10K); C(f"C4{k}2", "100n 50V", "0603", gate, edge, **C100N); R(f"R4{k}3", "10k 1%", "0603", edge, gnd, **R10K)
        for w, n, v in ((1, edge, "15V"), (2, gnd, "GND"), (3, det, "DETECT")): part("Connector", "Conn_01x01_Pin", f"W{k}{w}", v, "rgbset:WireHole_D1.1mm", LCSC="", MPN="", Notes="plated hole for a soldered wire to the contact board")[1] += n
        heat(f"Q{k}", 0.16, "1.4 A squared x 0.06 ohm at 4.5 V drive x 1.35 hot")

with block("Power"):
    section("Fuse and 15 V to 5 V")
    f = part("Device", "Polyfuse", "F1", "0.5A 30V PTC", "Fuse:Fuse_1206_3216Metric", LCSC="C883126", MPN="BSMD1206-050-30V"); f[1] += bus; f[2] += vin
    C("C1", "10u 50V", "1206", vin, gnd, serves="U1.IN", LCSC="C13585", MPN="CL31A106KBHNNNE"); C("C2", "100n 50V", "0603", vin, gnd, serves="U1.IN", **C100N)
    u = part("Regulator_Switching", "AP63205WU", "U1", "AP63205", "Package_TO_SOT_SMD:TSOT-23-6", LCSC="C2071056", MPN="AP63205WU-7")
    sw = declare(Net("SW"), kind="switching", current_a=1.2, swing_v=17.4, edge_ns=5, max_v=17.4, normal_v=15); bst, uv = Net("BOOT"), Net("START"); volts(22.6, bst, normal=20); volts(2.1, uv)
    u["IN"] += vin; u["GND"] += gnd; u["SW"] += sw; u["BST"] += bst; u["FB"] += v5; u["EN"] += uv
    R("R1", "100k 1%", "0603", vin, uv, **R100K); R("R2", "13k 1%", "0603", uv, gnd, **R13K)
    expect("start voltage", "1.18 * (1 + Rt / Rb) - 0.0000015 * Rt", 10.1, 0.04, "V", at="U1.EN", Rt="R1", Rb="R2")       # the chip feeds 1.5 uA into EN
    C("C3", "100n 50V", "0603", bst, sw, serves="U1.BST", **C100N); across(5.5, "C3")
    l = part("Device", "L", "L1", "4.7u 2.8A", "Inductor_SMD:L_Changjiang_FXL0420", LCSC="C167208", MPN="FXL0420-4R7-M"); l[1] += sw; l[2] += v5
    C("C4", "22u 25V", "0805", v5, gnd, serves="L1.2", **C22U); C("C5", "22u 25V", "0805", v5, gnd, serves="L1.2", **C22U)
    hot_loop("HL_BUCK", vin, gnd, ["U1.IN", "U1.GND"], ["C2", "C1"])
    heat("U1", 0.22, "2.1 W out at about 88 % (AP63205 figure 4, 12 V in): 0.28 W, less the inductor"); heat("L1", 0.06, "0.42 A squared x 0.105 ohm, and twice that for the core"); heat("F1", 0.01, "0.16 A squared x about 0.3 ohm")

    section("LED supply switch with current limit")
    s = part("rgbtile", "TPS2553DBV", "U2", "TPS2553-1", "Package_TO_SOT_SMD:SOT-23-6", LCSC="C111738", MPN="TPS2553DBVR-1")
    ilim = declare(Net("ILIM"), kind="sensitive", max_v=5.5)
    s["IN"] += v5; s["OUT"] += vled; s["GND"] += gnd; s["EN"] += led_en; s["ILIM"] += ilim; s["~{FAULT}"] += NC
    R("R3", "56k 1%", "0603", ilim, gnd, serves="U2.ILIM", **R56K)
    expect("LED current limit", "23950 / (Rlim / 1000) ** 0.977", 469, 0.03, "mA", at="U2.ILIM", Rlim="R3")      # nominal, about 9 % either way over the part's spread
    R("R4", "100k 1%", "0603", v3, led_en, **R100K)
    C("C8", "22u 25V", "0805", vled, gnd, serves="U2.OUT", **C22U)

    section("3.3 V supply")
    vl = declare(Net("5V_OR"), kind="power", current_a=0.5, max_v=5.5, normal_v=4.8); vusb = declare(Net("USB_5V"), kind="power", current_a=0.5, max_v=5.5, normal_v=5)
    for r, n in (("D2", v5), ("D3", vusb)):
        d = part("Device", "D_Schottky", r, "B5819W", "Diode_SMD:D_SOD-123", LCSC="C8598", MPN="B5819W SL"); d["A"] += n; d["K"] += vl
    r = part("Regulator_Linear", "AP2112K-3.3", "U3", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C51118", MPN="AP2112K-3.3TRG1")
    r["VIN"] += vl; r["EN"] += vl; r["GND"] += gnd; r["VOUT"] += v3; r["NC"] += NC
    C("C11", "1u 50V", "0603", vl, gnd, serves="U3.VIN", **C1U); C("C12", "10u 25V", "0805", v3, gnd, serves="U3.VOUT", **C10U)
    heat("U3", 0.14, "(4.7 - 3.3 V) x 0.1 A on average"); heat("U2", 0.015, "0.32 A squared x 0.15 ohm hot"); heat("D2", 0.035, "0.35 V x 0.1 A")

with block("Controller"):
    section("Wi-Fi module")
    m = part("RF_Module", "ESP-12E", "U4", "ESP-12F", "RF_Module:ESP-12E", LCSC="C19949064", MPN="ESP-12F", Notes="DOIT. C82891 (Ai-Thinker) has the same pads")
    en, boot, io15 = Net("EN"), Net("BUTTON"), Net("BOOT_LOW"); volts(3.4, en, boot, io15)
    m["VCC"] += v3; m["GND"] += gnd; m["EN"] += en; m["GPIO0"] += boot; m["GPIO13"] += mcu_en; m["GPIO3/RXD"] += din3; m["GPIO1/TXD"] += txd; m["GPIO15"] += io15
    for p in m.pins:                             # RST has its pull-up inside the module; GPIO2 also drives the module's blue light, so it stays unused
        if ("U4", p["num"]) not in CIRCUIT["pinnet"]: m[int(p["num"])] += NC
    C("C6", "22u 25V", "0805", v3, gnd, serves="U4.VCC", **C22U); C("C7", "100n 50V", "0603", v3, gnd, serves="U4.VCC", **C100N)
    R("R5", "10k 1%", "0603", v3, en, serves="U4.EN", **R10K); C("C13", "1u 50V", "0603", en, gnd, serves="U4.EN", **C1U)
    R("R11", "10k 1%", "0603", io15, gnd, serves="U4.GPIO15", **R10K)
    R("R6", "470R 1%", "0603", rx_h, din3, **R470); R("R7", "470R 1%", "0603", tx_h, txd, **R470)
    j = part("Connector_Generic", "Conn_01x04", "J7", "DNP SETUP", "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", LCSC="", MPN="", Notes="four holes, nothing fitted: a USB serial adapter with 3.3 V signals goes in for the first firmware")
    j[1] += vusb; j[2] += tx_h; j[3] += rx_h; j[4] += gnd
    heat("U4", 0.26, "3.3 V x 0.08 A on average")

    section("Heat cut-off")                      # open drain on LED_EN: wins over the module, whose pin comes through R12
    t = part("rgbtile", "TMP302A", "U6", "TMP302A", "Package_TO_SOT_SMD:SOT-563", LCSC="C2877557", MPN="TMP302ADRLR")
    t["VS"] += v3; t["GND"] += gnd; t["OUT"] += led_en; t["TRIPSET0"] += v3; t["TRIPSET1"] += gnd; t["HYSTSET"] += gnd                # 50 + 5 = 55 C, back on at 50 C
    C("C14", "100n 50V", "0603", v3, gnd, serves="U6.VS", **C100N); R("R12", "10k 1%", "0603", mcu_en, led_en, **R10K)

    section("Button")
    b = part("Switch", "SW_Push", "SW1", "BUTTON", "Button_Switch_SMD:SW_SPST_TS-1088-xR020", LCSC="C720477", MPN="TS-1088-AR02016"); b[1] += boot; b[2] += gnd
    R("R8", "10k 1%", "0603", v3, boot, **R10K)

    section("LED data, 3.3 V to 5 V")
    q = part("74xGxx", "74AHCT1G125", "U5", "SN74AHCT1G125", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C7484", MPN="SN74AHCT1G125DBVR")
    y = Net("LED_DATA_5V"); declare(y, kind="switching", swing_v=5, edge_ns=5, max_v=5.2, normal_v=5.05)
    q["VCC"] += vled; q["GND"] += gnd; q[1] += gnd; q[2] += din3; q[4] += y
    R("R9", "100k 1%", "0603", din3, gnd, serves="U5.2", **R100K); C("C9", "100n 50V", "0603", vled, gnd, serves="U5.VCC", **C100N)
    R("R10", "100R 1%", "0603", y, data, serves="U5.4", **R100); C("C10", "22u 25V", "0805", vled, gnd, **C22U)
    section("Test points")
    for k, (n, v) in enumerate(((v5, "5V"), (vled, "5V_LED"), (v3, "3V3"), (gnd, "GND"), (data, "LED DATA")), 1): tp(k, n, v)

# the chain: middle, inner ring, outer ring, so each ring is one unbroken range of LED numbers in WLED
chain = data
for title, base, count in (("Middle", 100, 1), ("Inner ring", 200, 6), ("Outer ring", 300, 12)):
    with block(title):
        for i in range(1, count + 1):
            if i % 6 == 1: section(f"{title}, LEDs {i} to {min(i + 5, count)}")
            n = base + i; led = part("LED", "WS2812B", f"D{n}", "XL-5050RGBC", "LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm", LCSC="C22461793", MPN="XL-5050RGBC-2812B-S", Notes="C5181320 (SKC6812RGBW-BW, with a real white) fits the same pads, turned by half a turn")
            led["VDD"] += vled; led["VSS"] += gnd; led["DIN"] += chain
            if n == 312: led["DOUT"] += NC
            else: chain = Net(f"DO{n}"); declare(chain, kind="switching", swing_v=5, edge_ns=20, max_v=5.2, normal_v=5.05); led["DOUT"] += chain
            C(f"C{n}", "100n 50V", "0603", vled, gnd, serves=f"D{n}.VDD", **C100N)
            heat(f"D{n}", 0.084, "320 mA set in WLED, shared by 19, x 5 V; light output not subtracted", pads=["1", "3"])

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

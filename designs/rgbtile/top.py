"""rgbtile: board A of the linked light set. Round 150 mm, 36 addressable red-green-blue-white LEDs, an ESP32-S3 module that runs WLED
(Wi-Fi, updates over the air, its own device in Home Assistant). Six sockets underneath, all in parallel, carry 15 V, ground and one shared
data wire from tile to tile. The LED supply latches off above about 0.79 A, so a wrong setting in the app cannot overheat the PLA around it.
Asked for by Logan 2026-12-31. README.md has the choices and their reasons."""
import sys
from kernel import *

gnd, bus, vin, v5, vled, v3, wire = Net("GND"), Net("15V"), Net("15V_TILE"), Net("5V"), Net("5V_LED"), Net("3V3"), Net("DATA")
volts(0, gnd); volts(3.6, wire)
declare(bus, kind="power", current_a=3.0, max_v=17.4, normal_v=15)        # 17.4 V: the power board's over-voltage cut-off at its highest
declare(vin, kind="power", current_a=0.35, max_v=17.4, normal_v=15)
declare(v5, kind="power", current_a=1.2, max_v=5.2, normal_v=5.05)
declare(vled, kind="power", current_a=0.79, max_v=5.2, normal_v=5.05)
declare(v3, kind="power", current_a=0.36, max_v=3.4, normal_v=3.35)       # AP2112K 3.3 V + 1.5 %; 0.355 A transmit peak, about 0.1 A on average
dp, dm, dpm, dmm = Net("USB_D+"), Net("USB_D-"), Net("MCU_D+"), Net("MCU_D-"); volts(3.6, dp, dm, dpm, dmm)
led_en, din3, data, wm = Net("LED_EN"), Net("LED_DATA_3V3"), Net("LED_DATA"), Net("MCU_DATA"); volts(3.4, led_en, din3); volts(5.2, data, normal=5.05); volts(3.6, wm)
declare(din3, kind="switching", swing_v=3.3, edge_ns=5); declare(data, kind="switching", swing_v=5, edge_ns=5)

R10K, R100, R22 = dict(LCSC="C25804", MPN="0603WAF1002T5E"), dict(LCSC="C22775", MPN="0603WAF1000T5E"), dict(LCSC="C23345", MPN="0603WAF220JT5E")
R100K, R33K, R13K = dict(LCSC="C25803", MPN="0603WAF1003T5E"), dict(LCSC="C4216", MPN="0603WAF3302T5E"), dict(LCSC="C22797", MPN="0603WAF1302T5E")
C100N, C1U, C10U, C22U = dict(LCSC="C14663", MPN="CC0603KRX7R9BB104"), dict(LCSC="C15849", MPN="CL10A105KB8NNNC"), dict(LCSC="C15850", MPN="CL21A106KAYNNNE"), dict(LCSC="C45783", MPN="CL21A226MAQNNNE")
def tp(k, net, val): part("Connector", "TestPoint", f"TP{k}", val, "TestPoint:TestPoint_Pad_D1.5mm")[1] += net

with block("Links"):
    section("Six sockets on the bottom, all in parallel")
    for k in range(1, 7):
        j = part("Connector_Generic", "Conn_01x05", f"J{k}", "LINK", "Connector_PinSocket_2.54mm:PinSocket_1x05_P2.54mm_Vertical_SMD_Pin1Left", LCSC="C46635841", MPN="HX PM2.54-1x5P TP H8.5-YQ", Notes="surface mount, on the bottom side, 8.5 mm tall: no solder tails above the board, where the print rests on it")
        j[1] += bus; j[2] += gnd; j[3] += wire; j[4] += gnd; j[5] += bus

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
    heat("U1", 0.33, "3.7 W out at about 89 % (AP63205 figure 4, 12 V in): 0.45 W, less the inductor"); heat("L1", 0.08, "0.72 A squared x 0.105 ohm, and as much again for the core"); heat("F1", 0.02, "0.28 A squared x about 0.3 ohm")

    section("LED supply switch with current limit")
    s = part("rgbtile", "TPS2553DBV", "U2", "TPS2553-1", "Package_TO_SOT_SMD:SOT-23-6", LCSC="C111738", MPN="TPS2553DBVR-1")
    ilim = declare(Net("ILIM"), kind="sensitive", max_v=5.5)
    s["IN"] += v5; s["OUT"] += vled; s["GND"] += gnd; s["EN"] += led_en; s["ILIM"] += ilim; s["~{FAULT}"] += NC
    R("R3", "33k 1%", "0603", ilim, gnd, serves="U2.ILIM", **R33K)
    expect("LED current limit", "23950 / (Rlim / 1000) ** 0.977", 786, 0.03, "mA", at="U2.ILIM", Rlim="R3")      # nominal; 723 to 859 mA over the part's spread
    R("R4", "10k 1%", "0603", v3, led_en, **R10K)
    C("C8", "22u 25V", "0805", vled, gnd, serves="U2.OUT", **C22U)

    section("3.3 V supply")
    vl = declare(Net("5V_OR"), kind="power", current_a=0.36, max_v=5.5, normal_v=4.8); vusb = declare(Net("USB_5V"), kind="power", current_a=0.36, max_v=5.5, normal_v=5)
    for r, n in (("D2", v5), ("D3", vusb)):
        d = part("Device", "D_Schottky", r, "B5819W", "Diode_SMD:D_SOD-123", LCSC="C8598", MPN="B5819W SL"); d["A"] += n; d["K"] += vl
    r = part("Regulator_Linear", "AP2112K-3.3", "U3", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C51118", MPN="AP2112K-3.3TRG1")
    r["VIN"] += vl; r["EN"] += vl; r["GND"] += gnd; r["VOUT"] += v3; r["NC"] += NC
    C("C11", "1u 50V", "0603", vl, gnd, serves="U3.VIN", **C1U); C("C12", "10u 25V", "0805", v3, gnd, serves="U3.VOUT", **C10U)
    heat("U3", 0.14, "(4.7 - 3.3 V) x 0.1 A on average"); heat("U2", 0.055, "0.604 A squared x 0.15 ohm hot"); heat("D2", 0.035, "0.35 V x 0.1 A")

with block("Controller"):
    section("Wi-Fi module")
    m = part("RF_Module", "ESP32-S3-MINI-1", "U4", "ESP32-S3-MINI-1-N4R2", "RF_Module:ESP32-S2-MINI-1", LCSC="C3013941", MPN="ESP32-S3-MINI-1-N4R2")
    en, boot = Net("EN"), Net("BUTTON"); volts(3.4, en, boot)
    m["3V3"] += v3; m["GND"] += gnd; m["EN"] += en; m["IO0"] += boot; m["IO12"] += led_en; m["IO16"] += din3; m["IO17"] += wm; m["USB_D+"] += dpm; m["USB_D-"] += dmm
    for p in m.pins:
        if ("U4", p["num"]) not in CIRCUIT["pinnet"]: m[int(p["num"])] += NC
    C("C6", "22u 25V", "0805", v3, gnd, serves="U4.3V3", **C22U); C("C7", "100n 50V", "0603", v3, gnd, serves="U4.3V3", **C100N)
    R("R5", "10k 1%", "0603", v3, en, serves="U4.EN", **R10K); C("C13", "1u 50V", "0603", en, gnd, serves="U4.EN", **C1U)
    R("R6", "22R 1%", "0603", dp, dpm, serves="U4.USB_D+", **R22); R("R7", "22R 1%", "0603", dm, dmm, serves="U4.USB_D-", **R22)
    j = part("Connector_Generic", "Conn_01x04", "J7", "DNP USB SETUP", "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", LCSC="", MPN="", Notes="four holes, nothing fitted: a USB cable with four pins goes in for the first firmware")
    j[1] += vusb; j[2] += dm; j[3] += dp; j[4] += gnd
    heat("U4", 0.33, "3.3 V x 0.1 A on average")

    section("Button")
    b = part("Switch", "SW_Push", "SW1", "BUTTON", "Button_Switch_SMD:SW_SPST_TS-1088-xR020", LCSC="C720477", MPN="TS-1088-AR02016"); b[1] += boot; b[2] += gnd
    R("R8", "10k 1%", "0603", v3, boot, **R10K)

    section("LED data, 3.3 V to 5 V")
    q = part("74xGxx", "74AHCT1G125", "U5", "SN74AHCT1G125", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C7484", MPN="SN74AHCT1G125DBVR")
    y = Net("LED_DATA_5V"); declare(y, kind="switching", swing_v=5, edge_ns=5, max_v=5.2, normal_v=5.05)
    q["VCC"] += vled; q["GND"] += gnd; q[1] += gnd; q[2] += din3; q[4] += y
    R("R9", "100k 1%", "0603", din3, gnd, serves="U5.2", **R100K); C("C9", "100n 50V", "0603", vled, gnd, serves="U5.VCC", **C100N)
    R("R10", "100R 1%", "0603", y, data, serves="U5.4", **R100); C("C10", "22u 25V", "0805", vled, gnd, **C22U)
    section("Shared data wire")
    R("R12", "2.2k 1%", "0603", wire, wm, LCSC="C4190", MPN="0603WAF2201T5E")
    t = part("Device", "D_TVS", "D4", "PESD3V3S1BA", "Diode_SMD:D_SOD-323", LCSC="C7472904", MPN="PESD3V3S1BA"); t[1] += wm; t[2] += gnd
    waive("clamp: D4", "ESD part on a 3.3 V pin behind 330 ohm: clamps at about 11 V only at 8.5 A; the pin's own diodes take the rest"); waive("standoff: D4", "3.4 V supply at its highest against 3.3 V stand-off, breakdown is 5.6 V")
    section("Test points")
    for k, (n, v) in enumerate(((v5, "5V"), (vled, "5V_LED"), (v3, "3V3"), (gnd, "GND"), (data, "LED DATA")), 1): tp(k, n, v)

# the chain: outer ring, then middle, then inner, so each ring is one unbroken range of LED numbers in WLED
chain = data
for title, base, count in (("Outer ring", 100, 18), ("Middle ring", 200, 12), ("Inner ring", 300, 6)):
    with block(title):
        for i in range(1, count + 1):
            if i % 6 == 1: section(f"LEDs {i} to {i + 5}")
            n = base + i; led = part("LED", "SK6812", f"D{n}", "SKC6812RGBW-BW", "LED_SMD:LED_SK6812_PLCC4_5.0x5.0mm_P3.2mm", LCSC="C5181320", MPN="SKC6812RGBW-BW")
            led["VDD"] += vled; led["VSS"] += gnd; led["DIN"] += chain
            if n == 306: led["DOUT"] += NC
            else: chain = Net(f"DO{n}"); declare(chain, kind="switching", swing_v=5, edge_ns=20, max_v=5.2, normal_v=5.05); led["DOUT"] += chain
            C(f"C{n}", "100n 50V", "0603", vled, gnd, serves=f"D{n}.VDD", **C100N)
            heat(f"D{n}", 0.084, "white alone at full: 16.8 mA x 5 V, light output not subtracted", pads=["1", "3"])

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

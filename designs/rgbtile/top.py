"""rgbtile: the one board in every 4 inch square park tile. 97.6 mm across its four side tabs, 16 addressable red-green-blue LEDs, an ESP-12F (ESP8266) module
that runs WLED (Wi-Fi, updates over the air, its own device in Home Assistant). Each of the four sides has three flat spring pins and three metal blocks at the board's edge,
and a switch that keeps it dead until a neighbour is there (Logan, 2026-12-31: detect on the light boards, not on the power board). The fuse, and a switch that cuts the LEDs off at 50 C, keep a wrong setting in the app from overheating the PLA around it.
Asked for by Logan 2026-12-31. README.md has the choices and their reasons."""
import os, sys
from kernel import *
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../rgbedge"))
from side_circuit import side

gnd, bus, vin, v5, vled, v3 = Net("GND"), Net("20V"), Net("20V_TILE"), Net("5V"), Net("5V_LED"), Net("3V3")
volts(0, gnd)
declare(bus, kind="power", current_a=1.65, max_v=21, normal_v=20)        # 21 V: 20 V + 5 %, the highest a USB-C charger may put there
declare(vin, kind="power", current_a=0.35, max_v=21, normal_v=20)
declare(v5, kind="power", current_a=1.0, max_v=5.2, normal_v=5.05)
declare(vled, kind="power", current_a=0.4, max_v=5.2, normal_v=5.05)
declare(v3, kind="power", current_a=0.5, max_v=3.4, normal_v=3.35)       # AP2112K 3.3 V + 1.5 %; 0.5 A peak in the module's data sheet, about 0.08 A on average
tx_h, rx_h, txd = Net("SET_TX"), Net("SET_RX"), Net("MCU_TX"); volts(3.6, tx_h, rx_h, txd)
led_en, mcu_en, din3, data = Net("LED_EN"), Net("MCU_LED_EN"), Net("LED_DATA_3V3"), Net("LED_DATA"); volts(3.4, led_en, mcu_en, din3); volts(5.2, data, normal=5.05)
declare(din3, kind="switching", swing_v=3.3, edge_ns=5); declare(data, kind="switching", swing_v=5, edge_ns=5)

R10K, R100, R470 = dict(LCSC="C25804", MPN="0603WAF1002T5E"), dict(LCSC="C22775", MPN="0603WAF1000T5E"), dict(LCSC="C23179", MPN="0603WAF4700T5E")
R100K, R75K = dict(LCSC="C25803", MPN="0603WAF1003T5E"), dict(LCSC="C23242", MPN="0603WAF7502T5E")
C100N, C1U, C10U, C22U = dict(LCSC="C14663", MPN="CC0603KRX7R9BB104"), dict(LCSC="C15849", MPN="CL10A105KB8NNNC"), dict(LCSC="C15850", MPN="CL21A106KAYNNNE"), dict(LCSC="C45783", MPN="CL21A226MAQNNNE")
def tp(k, net, val): part("Connector", "TestPoint", f"TP{k}", val, "TestPoint:TestPoint_Pad_D1.5mm")[1] += net

with block("Sides"):
    for k in range(1, 5): section(f"Side {k}"); side(k, bus, gnd)

with block("Power"):
    section("Fuse and 20 V to 5 V")
    f = part("Device", "Polyfuse", "F1", "0.16A 33V PTC", "Fuse:Fuse_1206_3216Metric", LCSC="C5373978", MPN="BSMD1206-016-33V", Notes="holds 0.16 A, trips at 0.37 A: a fault inside one park stays under about 7 W. C22435905 is a second source"); f[1] += bus; f[2] += vin
    k = part("Device", "D_Schottky", "D1", "B5819W", "Diode_SMD:D_SOD-123", LCSC="C8598", MPN="B5819W SL", Notes="a tile yanked 10 mm sideways can get 20 V backwards (sim/ungrounded_neighbor.py): D1 takes it and F1 opens"); k["K"] += vin; k["A"] += gnd
    C("C1", "10u 50V", "1206", vin, gnd, serves="U1.IN", LCSC="C13585", MPN="CL31A106KBHNNNE"); C("C2", "100n 50V", "0603", vin, gnd, serves="U1.IN", **C100N)
    u = part("Regulator_Switching", "AP63205WU", "U1", "AP63205", "Package_TO_SOT_SMD:TSOT-23-6", LCSC="C2071056", MPN="AP63205WU-7")
    sw = declare(Net("SW"), kind="switching", current_a=1.2, swing_v=21, edge_ns=5, max_v=21, normal_v=20); bst, uv = Net("BOOT"), Net("START"); volts(26.2, bst, normal=25); volts(2.5, uv)
    u["IN"] += vin; u["GND"] += gnd; u["SW"] += sw; u["BST"] += bst; u["FB"] += v5; u["EN"] += uv
    R("R1", "100k 1%", "0603", vin, uv, **R100K); R("R2", "10k 1%", "0603", uv, gnd, **R10K)
    expect("start voltage", "1.18 * (1 + Rt / Rb) - 0.0000015 * Rt", 12.8, 0.04, "V", at="U1.EN", Rt="R1", Rb="R2")       # the chip feeds 1.5 uA into EN
    C("C3", "100n 50V", "0603", bst, sw, serves="U1.BST", **C100N); across(5.5, "C3")
    l = part("Device", "L", "L1", "4.7u 2.8A", "Inductor_SMD:L_Changjiang_FXL0420", LCSC="C167208", MPN="FXL0420-4R7-M"); l[1] += sw; l[2] += v5
    C("C4", "22u 25V", "0805", v5, gnd, serves="L1.2", **C22U); C("C5", "22u 25V", "0805", v5, gnd, serves="L1.2", **C22U)
    hot_loop("HL_BUCK", vin, gnd, ["U1.IN", "U1.GND"], ["C2", "C1"])
    heat("U1", 0.18, "1.7 W out at about 88 % (AP63205 figure 4, 12 V in): 0.23 W, less the inductor"); heat("L1", 0.04, "0.34 A squared x 0.105 ohm, and twice that for the core"); heat("F1", 0.03, "0.07 A squared x 6 ohm, its highest resistance")

    section("LED supply switch")
    gate, drv, base = Net("LED_GATE"), Net("LED_PULL"), Net("LED_ON"); volts(5.2, gate, drv); volts(1, base)
    s = part("Transistor_FET", "AO3401A", "Q6", "AO3401A", "Package_TO_SOT_SMD:SOT-23", LCSC="C15127", MPN="AO3401A"); s["S"] += v5; s["D"] += vled; s["G"] += gate
    n = part("Transistor_BJT", "MMBT3904", "Q7", "MMBT3904", "Package_TO_SOT_SMD:SOT-23", LCSC="C20526", MPN="MMBT3904(RANGE:100-300)"); n["C"] += drv; n["E"] += gnd; n["B"] += base
    R("R3", "10k 1%", "0603", led_en, base, **R10K); R("R17", "10k 1%", "0603", gate, drv, **R10K); R("R15", "100k 1%", "0603", v5, gate, **R100K); C("C15", "100n 50V", "0603", v5, gate, **C100N)      # C15 opens Q6 over about 1 ms, so the LED capacitors do not pull 5 V down
    R("R4", "100k 1%", "0603", v3, led_en, **R100K)
    C("C8", "22u 25V", "0805", vled, gnd, serves="Q6.D", **C22U)

    section("3.3 V supply")
    r = part("Regulator_Linear", "AMS1117-3.3", "U3", "AMS1117-3.3", "Package_TO_SOT_SMD:SOT-223-3_TabPin2", LCSC="C6186", MPN="AMS1117-3.3", Notes="a part JLCPCB places without a fee. Needs 1.3 V over its output: 5 V is there without a diode")
    r["VI"] += v5; r["GND"] += gnd; r["VO"] += v3
    C("C11", "1u 50V", "0603", v5, gnd, serves="U3.VI", **C1U); C("C12", "22u 25V", "0805", v3, gnd, serves="U3.VO", **C22U)
    heat("U3", 0.17, "(5.0 - 3.3 V) x 0.1 A on average"); heat("Q6", 0.01, "0.24 A squared x 0.09 ohm hot")

with block("Controller"):
    section("Wi-Fi module")
    m = part("RF_Module", "ESP-12E", "U4", "ESP-12F", "RF_Module:ESP-12E", LCSC="C19949064", MPN="ESP-12F", Notes="DOIT. C82891 (Ai-Thinker) has the same pads", ByHand="It sits alone on the underside; a second assembly side costs about $70 more per order of five. 22 large pads, 2 mm apart")
    en, boot, io15, io2 = Net("EN"), Net("BUTTON"), Net("BOOT_LOW"), Net("BOOT_HIGH"); volts(3.4, en, boot, io15, io2)
    m["VCC"] += v3; m["GND"] += gnd; m["EN"] += en; m["GPIO0"] += boot; m["GPIO13"] += mcu_en; m["GPIO3/RXD"] += din3; m["GPIO1/TXD"] += txd; m["GPIO15"] += io15; m["~{RST}"] += en; m["GPIO2"] += io2      # DOIT sheet p.9: RST and GPIO2 need pull-ups. RST shares R5; R16 also keeps the module's blue light off
    for p in m.pins:
        if ("U4", p["num"]) not in CIRCUIT["pinnet"]: m[int(p["num"])] += NC
    C("C6", "22u 25V", "0805", v3, gnd, serves="U4.VCC", **C22U); C("C7", "100n 50V", "0603", v3, gnd, serves="U4.VCC", **C100N)
    R("R5", "10k 1%", "0603", v3, en, serves="U4.EN", **R10K); C("C13", "1u 50V", "0603", en, gnd, serves="U4.EN", **C1U)
    R("R11", "10k 1%", "0603", io15, gnd, serves="U4.GPIO15", **R10K); R("R16", "10k 1%", "0402", v3, io2, serves="U4.GPIO2", LCSC="C25744", MPN="0402WGF1002TCE")
    R("R6", "470R 1%", "0603", rx_h, din3, **R470); R("R7", "470R 1%", "0603", tx_h, txd, **R470)
    j = part("Connector_Generic", "Conn_01x04", "J7", "DNP SETUP", "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", LCSC="", MPN="", Notes="four holes, nothing fitted: a USB serial adapter with 3.3 V signals goes in for the first firmware")
    j[1] += v5; j[2] += tx_h; j[3] += rx_h; j[4] += gnd
    t = part("Connector", "TC2030", "J8", "DNP TAG-CONNECT", "Connector:Tag-Connect_TC2030-IDC-NL_2x03_P1.27mm_Vertical", LCSC="", MPN="", Notes="bare pads on the underside, same pinout as Tag-Connect's USB serial cables with 3.3 V on pin 1")
    t[1] += v3; t[2] += boot; t[3] += tx_h; t[4] += rx_h; t[5] += gnd; t[6] += en          # named from the adapter: 3 is its RXD, 4 its TXD, 6 its RTS, which resets the module. 2 is CTS, an input, on Tag-Connect's own USB cable (hold BUTTON then); a plain TC2030 cable on an adapter with DTR there needs no button
    heat("U4", 0.26, "3.3 V x 0.08 A on average")

    section("Heat cut-off")                      # open drain on LED_EN: wins over the module, whose pin comes through R12
    t = part("rgbtile", "TMP302A", "U6", "TMP302A", "Package_TO_SOT_SMD:SOT-563", LCSC="C2877557", MPN="TMP302ADRLR")
    t["VS"] += v3; t["GND"] += gnd; t["OUT"] += led_en; t["TRIPSET0"] += gnd; t["HYSTSET"] += gnd; trip = declare(Net("TRIP_60C"), kind="logic", max_v=3.6); t["TRIPSET1"] += trip
    # As drawn: off at 50 C, back on at 45 C, safe for any park. Fit R13 for 60 C / 55 C ONLY with a hollow PLA park (5 mm shell, 20 mm or more above the board) AND a PETG base (sim/closed_tile.py)
    R("R14", "100k 1%", "0603", trip, gnd, serves="U6.TRIPSET1", **R100K); R("R13", "DNP 10k 1%", "0603", v3, trip, serves="U6.TRIPSET1", **R10K)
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

# the chain: four rows, there and back again, from the bottom right corner up
chain = data
for row, count in enumerate((4, 4, 4, 4), 1):
    with block(f"Row {row}"):
        for i in range(1, count + 1):
            if i == 1: section(f"LEDs, row {row}")
            n = 100 * row + i; led = part("LED", "WS2812B", f"D{n}", "XL-5050RGBC", "LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm", LCSC="C22461793", MPN="XL-5050RGBC-2812B-S", Notes="C5181320 (SKC6812RGBW-BW, with a real white) fits the same pads, turned by half a turn")
            led["VDD"] += vled; led["VSS"] += gnd; led["DIN"] += chain
            if n == 404: led["DOUT"] += NC
            else: chain = Net(f"DO{n}"); declare(chain, kind="switching", swing_v=5, edge_ns=20, max_v=5.2, normal_v=5.05); led["DOUT"] += chain
            C(f"C{n}", "100n 50V", "0603", vled, gnd, serves=f"D{n}.VDD", **C100N)
            heat(f"D{n}", 0.08, "240 mA set in WLED, shared by 16, x 5 V; light output not subtracted", pads=["1", "3"])

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

"""rgbtile: the one board in every 4 inch square park tile. 96.8 mm across its four side tabs, 16 addressable red-green-blue LEDs, an ESP-12F (ESP8266) module
that runs WLED (Wi-Fi, updates over the air, its own device in Home Assistant). Each of the four sides has the same genderless plug at the board's edge,
and a switch that keeps it dead until a neighbour is there (Logan, 2026-12-31: detect on the light boards, not on the power board). RT1 measures the board, and our own add-on to WLED (firmware/) dims the LEDs and then turns them off when it
gets too warm, at a limit set over Wi-Fi. There is no switch in the LED supply: watchdogs restart a frozen module, and a restart turns the LEDs off first (Logan, 2027-01-01: tunable limit, custom software, watchdog, then "look holistically" at the parts).
Asked for by Logan 2026-12-31. README.md has the choices and their reasons."""
import os, sys
from kernel import *
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../rgbedge"))
from side_circuit import side

# One copper, two parts lists (rev V). "4V": the LEDs run on 4.02 V and read the module's 3.3 V data directly. "4.8V": the same board with a 4.78 V supply and the level shifter U5, if a bench test of the LEDs at 3.85 to 4.2 V fails.
LED_SUPPLY = os.environ.get("LED_SUPPLY", "4V"); LOW = LED_SUPPLY == "4V"; DNP = lambda fitted, v: v if fitted else "DNP " + v
gnd, bus, v4, v3 = Net("GND"), Net("20V"), Net("4V"), Net("3V3"); vin = bus       # no fuse (Logan, 2027-01-01): the USB charger's own limit is the only protection
volts(0, gnd)
declare(bus, kind="power", current_a=1.65, max_v=21, normal_v=20)        # 21 V: 20 V + 5 %, the highest a USB-C charger may put there
declare(v4, kind="power", current_a=1.0, max_v=4.95, normal_v=4.21 if LOW else 4.95)       # 4.02 V, 3.85 to 4.21 with all tolerances; up to 4.6 V while an adapter feeds it through D10 or D11. The other list: 4.78 V, 4.6 to 4.95
declare(v3, kind="power", current_a=0.5, max_v=3.4, normal_v=3.37)       # ME6118 3.3 V + 2 %; 0.5 A peak in the module's data sheet, about 0.08 A on average
tx_h, rx_h, txd = Net("SET_TX"), Net("SET_RX"), Net("MCU_TX"); volts(3.6, tx_h, rx_h, txd)
temp, adc, din3, data = Net("TEMP"), Net("TEMP_ADC"), Net("LED_DATA_3V3"), Net("LED_DATA"); volts(3.4, din3); volts(3.4, temp, normal=0.6); volts(1.07, adc, normal=0.2); volts(3.4 if LOW else 4.95, data)
declare(din3, kind="switching", swing_v=3.3, edge_ns=5); declare(data, kind="switching", swing_v=3.3 if LOW else 4.8, edge_ns=5)

R10K, R100, R470 = dict(LCSC="C25804", MPN="0603WAF1002T5E"), dict(LCSC="C22775", MPN="0603WAF1000T5E"), dict(LCSC="C23179", MPN="0603WAF4700T5E")
R100K, R75K = dict(LCSC="C25803", MPN="0603WAF1003T5E"), dict(LCSC="C23242", MPN="0603WAF7502T5E")
C100N, C1U, C10U, C22U = dict(LCSC="C14663", MPN="CC0603KRX7R9BB104"), dict(LCSC="C15849", MPN="CL10A105KB8NNNC"), dict(LCSC="C15850", MPN="CL21A106KAYNNNE"), dict(LCSC="C45783", MPN="CL21A226MAQNNNE")
ping, heard = Net("PING"), [Net(f"HEARD{k}") for k in range(1, 5)]; volts(23.7, ping); volts(3.4, *heard)
def tp(k, net, val): part("Connector", "TestPoint", f"TP{k}", val, "rgbset:TestPoint_Hole_TopMask_D2.0mm_Drill1.0mm" if k in (2, 4, 6, 7, 8) else "TestPoint:TestPoint_Pad_D1.5mm")[1] += net       # 20 V and ground are plated holes: a wire for the first power-up can be soldered in

with block("Sides"):
    for k in range(1, 5): section(f"Side {k}"); side(k, bus, gnd, ping, heard[k - 1])

with block("USB"):                                 # Logan, 2027-01-01: "USB-C on every park", in place of a separate power board
    section("USB-C input")
    vbus, cc1, cc2, chg = declare(Net("VBUS"), kind="power", current_a=1.65, max_v=21, normal_v=20), Net("CC1"), Net("CC2"), Net("CHARGER"); volts(5.5, cc1, cc2); volts(3.25, chg)
    j = part("Connector", "USB_C_Receptacle_PowerOnly_6P", "J1", "USB-C 6P", "rgbset:USB_C_6P_HH-Y026X", LCSC="C52711237", MPN="HH 6P TYPE-C(Y026X)")
    j["VBUS"] += vbus; j["GND"] += gnd; j["SHIELD"] += gnd; j["CC1"] += cc1; j["CC2"] += cc2
    d = part("Device", "D_Zener", "D2", "SMAJ20A", "Diode_SMD:D_SMA", LCSC="C41376408", MPN="SMAJ20A", Notes="one-way surge clamp, drawn as a zener"); d["K"] += vbus; d["A"] += gnd
    waive("standoff: D2", "stands off 20 V and breaks down above 22.2 V; the 20 V contract is 21 V at most, where it only leaks. The next size up would clamp above what U6 takes")
    waive("clamp: D2", "32.4 V is the clamp at 12 A; a cable plugged in live drives a few amperes at most, where D2 holds about 25 V. U6 takes 32 V")
    # in, never out: Q6 joins VBUS to the 20 V ring only while VBUS is the higher of the two (sim/usb_in.py). A Schottky in its place makes 0.2 to 0.5 W, in the warmest park
    node, sense, usbg = Net("USB_NODE"), Net("USB_SENSE"), Net("USB_GATE"); volts(23.7, node, sense, usbg)
    q = part("Transistor_FET", "Si2319CDS", "Q6", "HL3407A", "Package_TO_SOT_SMD:SOT-23", LCSC="C28646269", MPN="HL3407A", Notes="lets power in and never out: an unused USB-C socket stays dead, and two chargers cannot feed each other"); q["D"] += vbus; q["S"] += bus; q["G"] += usbg; across(7.5, "Q6.G")
    R("R23", "100R 1%", "0603", vbus, sense, Notes="tilts the comparison by 75 mV, so that no mix of parts can hold Q6 on by itself", **R100); d = part("Device", "D", "D3", "1N4148WS", "Diode_SMD:D_SOD-323", LCSC="C2128", MPN="1N4148WS"); d["A"] += sense; d["K"] += node
    x = part("Transistor_BJT", "MMBT3906", "Q7", "MMBT3906", "Package_TO_SOT_SMD:SOT-23", LCSC="C7420354", MPN="MMBT3906"); x["E"] += bus; x["B"] += node; x["C"] += usbg
    R("R20", "27k 1%", "0603", node, gnd, LCSC="C22967", MPN="0603WAF2702T5E"); R("R21", "220k 1%", "0603", usbg, gnd, LCSC="C22961", MPN="0603WAF2203T5E"); R("R22", "100k 1%", "0603", bus, usbg, **R100K)
    C("C16", "1u 50V", "0603", vbus, gnd, **C1U)          # USB allows a device 10 uF at plug-in: this, C17 and C1 behind Q6
    R("R18", "100k 1%", "0603", vbus, chg, **R100K); R("R19", "18k 1%", "0603", chg, gnd, LCSC="C25810", MPN="0603WAF1802T5E"); expect("charger seen at 20 V", "20 * Rb / (Rt + Rb)", 3.05, 0.04, "V", at="U4.GPIO13", Rt="R18", Rb="R19")
    heat("Q6", 0.10, "0.16 V at most x 0.5 A with 10 parks, 0.17 W with 19; typically half (sim/usb_in.py)")

    section("Asks the charger for 20 V")
    u = part("rgbpower", "CH224A", "U6", "CH224A", "Package_SO:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm", LCSC="C42459160", MPN="CH224A"); cfg, dpm = Net("PD_CFG"), Net("PD_DPDM"); volts(3.6, cfg, dpm)
    u["VHV"] += vbus; u["VBUS"] += vbus; u["GND"] += gnd; u["CC1"] += cc1; u["CC2"] += cc2; u["CFG1"] += cfg; u["CFG2", "CFG3"] += NC; u["DP"] += dpm; u["DM"] += dpm; u["PG"] += NC
    R("R17", "120k 1%", "0603", cfg, gnd, serves="U6.CFG1", LCSC="C25808", MPN="0603WAF1203T5E", Notes="120k asks for 20 V")
    C("C17", "1u 50V", "0603", vbus, gnd, serves="U6.VHV", **C1U); heat("U6", 0.24, "12 mA (the larger figure in the data sheet) x 20 V, only in the park with the charger")

with block("Power"):
    section("20 V to 4 V")
    k = part("Device", "D_Schottky", "D1", "B5819W", "Diode_SMD:D_SOD-123", LCSC="C8598", MPN="B5819W SL", Notes="a tile yanked 10 mm sideways can get 20 V backwards (sim/ungrounded_neighbor.py): D1 takes it. If D1 fails it fails short, and the charger cuts off"); k["K"] += vin; k["A"] += gnd
    C("C1", "10u 50V", "1206", vin, gnd, serves="U1.VIN", LCSC="C13585", MPN="CL31A106KBHNNNE"); C("C2", "100n 50V", "0603", vin, gnd, serves="U1.VIN", **C100N)
    u = part("Regulator_Switching", "TPS54202DDC", "U1", "TPS54202", "Package_TO_SOT_SMD:TSOT-23-6", LCSC="C191884", MPN="TPS54202DDCR", Notes="500 kHz, 2 A. TPS54302DDCR C311983 and LMR51420XDDCR C5246146 (36 V, for the case that more than 28 V is ever seen on the ring) fit the same pads")
    sw = declare(Net("SW"), kind="switching", current_a=1.2, swing_v=21, edge_ns=5, max_v=21, normal_v=20); bst, uv, fb = Net("BOOT"), Net("START"), Net("FB"); volts(27, bst, normal=25); volts(2.5, uv); volts(0.65, fb)
    u["VIN"] += vin; u["GND"] += gnd; u["SW"] += sw; u["BOOT"] += bst; u["FB"] += fb; u["EN"] += uv
    R("R1", "100k 1%", "0603", vin, uv, **R100K); R("R2", "10k 1%", "0603", uv, gnd, **R10K)
    expect("start voltage", "1.21 * (1 + Rt / Rb) - 0.0000007 * Rt", 13.2, 0.04, "V", at="U1.EN", Rt="R1", Rb="R2")       # the chip feeds 0.7 uA into EN
    R("R28", *(("27k 1%",) if LOW else ("33k 1%",)), "0603", fb, v4, **(dict(LCSC="C22967", MPN="0603WAF2702T5E") if LOW else dict(LCSC="C4216", MPN="0603WAF3302T5E"))); R("R27", "4.7k 1%", "0603", fb, gnd, LCSC="C23162", MPN="0603WAF4701T5E")
    expect("LED supply", "0.596 * (1 + Rt / Rb)", 4.02 if LOW else 4.78, 0.01, "V", at="U1.FB", Rt="R28", Rb="R27")       # reference 0.581 to 0.611 V
    waive("exclusive: Power/LED supply", "C18 is TI's feed-forward capacitor across R28; no direct current flows in it")
    C("C18", "220p 50V", "0603", fb, v4, LCSC="C1603", MPN="CL10B221KB8NNNC", Notes="feed-forward: with R28 5.9 us, TI's table keeps this product at 5 to 7 us")
    C("C3", "100n 50V", "0603", bst, sw, serves="U1.BOOT", **C100N); across(6, "C3")
    l = part("Device", "L", "L1", "10u 1.6A", "Inductor_SMD:L_Changjiang_FXL0420", LCSC="C177242", MPN="FXL0420-100-M"); l[1] += sw; l[2] += v4
    C("C4", "22u 25V", "0805", v4, gnd, serves="L1.2", **C22U); C("C5", "22u 25V", "0805", v4, gnd, serves="L1.2", **C22U)
    d = part("Device", "D_Zener", "D4", "SMAJ5.0A", "Diode_SMD:D_SMA", LCSC="C19077523", MPN="SMAJ5.0A", Notes="only for the case that U1 fails and lets 20 V through: D4 then shorts the 4 V line and the charger cuts off. It limits the damage; the LEDs stand 7.5 V"); d["K"] += v4; d["A"] += gnd
    hot_loop("HL_BUCK", vin, gnd, ["U1.VIN", "U1.GND"], ["C1", "C2"])
    heat("U1", 0.09, "0.91 W out at the highest LED setting, 89 % (TPS54202 figures for 24 V in): 0.11 W, less the inductor"); heat("L1", 0.03, "0.23 A squared x 0.28 ohm, and as much again for the core")

    section("3.3 V supply")
    r = part("Regulator_Linear", "AMS1117-3.3", "U3", "ME6118A33", "Package_TO_SOT_SMD:SOT-223-3_TabPin2", LCSC="C151063", MPN="ME6118A33B3G", Notes="drops 0.08 V at 0.1 A and 0.4 V in a 0.5 A burst, so 4 V is enough. AMS1117-3.3 has the same pins but needs 1.3 V over its output: only with the 4.8 V list")
    r["VI"] += v4; r["GND"] += gnd; r["VO"] += v3
    C("C11", "1u 50V", "0603", v4, gnd, serves="U3.VI", **C1U); C("C12", "22u 25V", "0805", v3, gnd, serves="U3.VO", **C22U)
    heat("U3", 0.06, "(4.02 - 3.3 V) x 0.08 A on average")

with block("Controller"):
    section("Wi-Fi module")
    m = part("RF_Module", "ESP-12E", "U4", "ESP-12F", "rgbset:ESP-12F_NarrowLands", LCSC="C19949064", MPN="ESP-12F", Notes="DOIT. C82891 (Ai-Thinker) has the same pads")
    en, boot, io15, io2 = Net("EN"), Net("BUTTON"), Net("BOOT_LOW"), Net("BOOT_HIGH"); volts(3.4, en, boot, io15, io2)
    m["VCC"] += v3; m["GND"] += gnd; m["EN"] += en; m["GPIO0"] += boot; m["ADC"] += adc; m["GPIO3/RXD"] += din3; m["GPIO1/TXD"] += txd; m["GPIO15"] += io15; m["~{RST}"] += en; m["GPIO2"] += io2      # DOIT sheet p.9: RST and GPIO2 need pull-ups. RST shares R5; R16 also keeps the module's blue light off
    say = Net("SAY"); volts(3.4, say); m["GPIO16"] += say; m["GPIO13"] += chg
    for p, n in zip(("GPIO14", "GPIO12", "GPIO4", "GPIO5"), heard): m[p] += n
    for p in m.pins:
        if ("U4", p["num"]) not in CIRCUIT["pinnet"]: m[int(p["num"])] += NC
    C("C6", "22u 25V", "0805", v3, gnd, serves="U4.VCC", **C22U); C("C7", "100n 50V", "0603", v3, gnd, serves="U4.VCC", **C100N)
    R("R5", "10k 1%", "0603", v3, en, serves="U4.EN", **R10K); C("C13", "1u 50V", "0603", en, gnd, serves="U4.EN", **C1U)
    R("R11", "10k 1%", "0603", io15, gnd, serves="U4.GPIO15", **R10K); R("R16", "10k 1%", "0402", v3, io2, serves="U4.GPIO2", LCSC="C25744", MPN="0402WGF1002TCE")
    R("R6", "470R 1%", "0603", rx_h, din3, **R470); R("R7", "470R 1%", "0603", tx_h, txd, **R470)
    # the two lines an adapter pulls low by itself, DTR and RTS: with them nobody holds a button while a board is loaded. 1 k each, so an adapter that drives them hard cannot hurt the module
    pull_b, pull_r, in5, tag5 = Net("PULL_BUTTON"), Net("PULL_RESET"), Net("SETUP_5V"), Net("TAG_5V"); volts(5.2, pull_b, pull_r, normal=3.3); volts(5.25, in5, tag5, normal=5)
    R("R25", "1k 1%", "0603", pull_b, boot, LCSC="C21190", MPN="0603WAF1001T5E"); R("R26", "1k 1%", "0603", pull_r, en, LCSC="C21190", MPN="0603WAF1001T5E")
    j = part("Connector_Generic", "Conn_01x06", "J7", "DNP SETUP", "rgbset:SetupHoles_1x06_P2.54mm_Staggered", LCSC="", MPN="", Notes="six holes, nothing fitted: a 1x6 header pushed in stays by itself. For a USB serial adapter with 3.3 V signals: the first firmware and the self-test")
    j[1] += gnd; j[2] += rx_h; j[3] += tx_h; j[4] += in5; j[5] += pull_r; j[6] += pull_b
    t = part("Connector", "TC2030", "J8", "DNP TAG-CONNECT", "Connector:Tag-Connect_TC2030-IDC-NL_2x03_P1.27mm_Vertical", LCSC="", MPN="", Notes="bare pads on the underside, same pinout as Tag-Connect's USB serial cables with 5 V on pin 1")
    t[1] += tag5; t[2] += pull_b; t[3] += tx_h; t[4] += rx_h; t[5] += gnd; t[6] += pull_r          # named from the adapter: 3 is its RXD, 4 its TXD, 6 its RTS, which resets the module. 2 is CTS, an input, on Tag-Connect's own USB cable (hold BUTTON then); a plain TC2030 cable on an adapter with DTR there needs no button
    for r, n in (("D10", in5), ("D11", tag5)): d = part("Device", "D", r, "SM4007PL", "Diode_SMD:D_SOD-123", LCSC="C64898", MPN="SM4007PL", Notes="in from an adapter, never out to it: the charger may feed the board at the same time"); d["A"] += n; d["K"] += v4
    heat("U4", 0.26, "3.3 V x 0.08 A on average")

    section("Says its number to the neighbors")      # one dip on all four DETECT lines for each rising edge of GPIO16. C15 passes edges only, so a pin that stays high cannot hold the sides off. A train of 40 us every 200 us can (sim/hold_off.py): the park with the charger uses it to restart or switch off all others, and when its module stops, the train stops and the sides come back
    b1, b2 = Net("SAY_EDGE"), Net("SAY_BASE"); volts(3.4, b1, b2)
    C("C15", "10n 50V", "0603", say, b1, LCSC="C57112", MPN="0603B103K500NT"); R("R14", "1k 1%", "0603", b1, b2, LCSC="C21190", MPN="0603WAF1001T5E"); R("R15", "10k 1%", "0603", b2, gnd, Notes="resets C15 within 0.1 ms, so a fast train of edges can hold the sides off; with 1M it could not", **R10K)
    w = part("Transistor_BJT", "MMBT3904", "Q5", "MMBT3904", "Package_TO_SOT_SMD:SOT-23", LCSC="C20526", MPN="MMBT3904(RANGE:100-300)"); w["B"] += b2; w["E"] += gnd; w["C"] += ping

    section("Temperature")                       # RT1 and R24 to 3.3 V, R13 to ground: 0.13 V at 25 C, 0.32 V at 50 C, 0.42 V at 60 C at the module, whose input reads 0 to 1 V. An open RT1, R24 or track reads 0 V, which the firmware takes as a fault; an open R13 reads as very hot. Both turn the LEDs off
    t = part("Device", "Thermistor_NTC", "RT1", "100k NTC B4250", "Resistor_SMD:R_0402_1005Metric", LCSC="C95942", MPN="SDNT1005X104F4250FTF"); t[1] += v3; t[2] += temp
    R("R24", "10k 1%", "0603", temp, adc, Notes="part of the divider: a shorted RT1 gives 1.06 V at the module and not 3.3 V", **R10K); R("R13", "4.7k 1%", "0603", adc, gnd, LCSC="C23162", MPN="0603WAF4701T5E"); C("C14", "100n 50V", "0603", adc, gnd, serves="U4.ADC", **C100N)

    section("Button")
    b = part("Switch", "SW_Push_Shielded", "SW1", "BUTTON", "rgbset:SW_TS24CA", LCSC="C393942", MPN="TS24CA", Notes="at side 1's edge, left of the plug: a paper clip reaches it through a 3 mm hole in the park while the set stands joined"); b[1] += boot; b[2] += gnd; b["SH"] += gnd
    R("R8", "10k 1%", "0603", v3, boot, **R10K)

    section("LED data")
    q = part("74xGxx", "74AHCT1G125", "U5", DNP(not LOW, "SN74AHCT1G125"), "Package_TO_SOT_SMD:SOT-23-5", LCSC="C7484", MPN="SN74AHCT1G125DBVR", Notes="only with the 4.8 V list: lifts the module's 3.3 V data")
    y = Net("LED_DRIVE"); declare(y, kind="switching", swing_v=3.3 if LOW else 4.8, edge_ns=5, max_v=3.4 if LOW else 4.95)
    q["VCC"] += v4; q["GND"] += gnd; q[1] += gnd; q[2] += din3; q[4] += y
    R("R29", DNP(LOW, "0R"), "0603", din3, y, LCSC="C21189", MPN="0603WAF0000T5E", Notes="only with the 4 V list: the module drives the first LED itself. It wants 0.7 x supply = 2.94 V at most, the module gives 3.16 V or more")
    R("R9", "10k 1%", "0603", din3, gnd, serves="R29.1", Notes="keeps the LEDs dark until the firmware runs: the module's own pull-up on this pin is 30 to 100k", **R10K); C("C9", DNP(not LOW, "100n 50V"), "0603", v4, gnd, serves="U5.VCC", **C100N)
    R("R10", "100R 1%", "0603", y, data, serves="R29.2", **R100); C("C10", "22u 25V", "0805", v4, gnd, **C22U)
    section("Test points")
    for k, n, v in ((1, v4, "4V"), (2, bus, "20V IN"), (3, v3, "3V3"), (4, gnd, "GND"), (5, data, "LED DATA")): tp(k, n, v)

# the chain: four rows, there and back again, from the bottom right corner up
chain = data
for row, count in enumerate((4, 4, 4, 4), 1):
    with block(f"Row {row}"):
        for i in range(1, count + 1):
            if i == 1: section(f"LEDs, row {row}")
            n = 100 * row + i; led = part("LED", "WS2812B", f"D{n}", "TZ-5050S2RGB", "rgbset:LED_WS2812B_PLCC4_ShortPads34" if n == 401 else "LED_SMD:LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm", LCSC="C26167850", MPN="TZ-5050S2RGB-5V-I4-H1", Notes="C22461793 (XL-5050RGBC-2812B-S) has the same pads and pins, but JLCPCB fits it only in the dearer Standard assembly")
            led["VDD"] += v4; led["VSS"] += gnd; led["DIN"] += chain
            chain = Net(f"DO{n}"); declare(chain, kind="switching", swing_v=4, edge_ns=20, max_v=4.95, normal_v=4.21 if LOW else 4.95); led["DOUT"] += chain
            C(f"C{n}", "100n 50V", "0603", v4, gnd, serves=f"D{n}.VDD", **C100N)
            heat(f"D{n}", 0.04, "160 mA of LEDs, the most the firmware allows, shared by 16, x 4.02 V; light output not subtracted", pads=["1", "3"])

with block("Light in the model"):                 # Logan, 2027-01-02: three holes for later. More LEDs of the same kind, lit by the same chain and counted by the same current limit
    section("More LEDs, later")
    for k, n, v in ((6, v4, "4V OUT"), (7, chain, "LED OUT"), (8, gnd, "GND OUT")): tp(k, n, v)

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

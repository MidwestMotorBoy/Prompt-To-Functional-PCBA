"""USB Dev: RP2040 (QFN-56) development board. USB-C (USB 2.0 full speed) through an ESD array and 27 ohm series
resistors, a current-limited switch, 12 MHz crystal, W25Q128JV QSPI flash, 3.3 V LDO from VBUS, BOOTSEL and RESET buttons, SWD header, two rows
of I/O headers, Qwiic connector with an SHT40 on the same I2C bus, addressable status LED and a plain user LED.
Test-set board (2026-12-16, changed 2026-12-27 after review): the hard part of the layout is digital, not power. No switching converter: zero hot loops.
Built with the kernel in spikes/01-blocks-as-code/design. The circuit follows "Hardware design with RP2040"
(Raspberry Pi, RP-008279-DS-2, chapter 2 "Minimal design example"); where it differs the README says why.
Datasheet facts are in limits/ with their source; numbers not read from a datasheet page are marked UNVERIFIED there.
symbols/usbdev.kicad_sym: stock KiCad symbols with the supply-feeding pin typed power_out (see symbols/make_symbols.py).
Part blocks: 1xx USB and power, 2xx MCU with crystal and flash, 3xx headers, buttons, LEDs, I2C."""
import sys
from kernel import *

gnd, vbus, v5, v3v3 = Net("GND"), Net("VBUS"), Net("5V"), Net("3V3")
volts(0, gnd)
# operating point: 5 V bus, 0.30 A on 3V3 (RP2040 about 0.05 A, flash 0.025 A, 0.2 A allowed on the header pins),
# 0.05 A on 5V for the addressable LED and the header: 0.35 A from VBUS
declare(vbus, kind="power", current_a=0.35, max_v=5.5, normal_v=5.25)      # USB Type-C default power: 5.5 V highest at the receptacle
declare(v5, kind="power", current_a=0.35, max_v=5.3, normal_v=5.0)        # from USB: 5.5 V at the receptacle less at least 0.2 V in D101 (UNVERIFIED:
                                                                         # typical B5819W curve at the board's own 30 mA); from the header pin: 4.5 to 5.25 V
declare(v3v3, kind="power", current_a=0.30, max_v=3.6, normal_v=3.37)      # LDO 3.3 V + 2 %; 3.6 V is the ceiling every 3.3 V pin is rated against

def tp(k, net, val):
    """a bare 1 mm pad to probe: no part, no order code"""
    p = part("Connector", "TestPoint", f"TP{k}", val, "TestPoint:TestPoint_Pad_D1.0mm")
    p[1] += net

def usb_power(dp, dm):
    """USB-C receptacle as a 5 V sink (Rd on both CC pins), ESD array at the connector, TPS2553 current-limited switch
    (475 to 565 mA at any temperature), Schottky to the 5 V rail (so 5 V fed into the header cannot reach the cable),
    AP7361C 3.3 V LDO, power LED, test points on the rails."""
    with block("USB Power"):
        section("USB-C receptacle and ESD")
        j = part("usbdev", "USB_C_Receptacle_USB2.0_16P_Source", "J101", "USB-C 16P", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
                 LCSC="C165948", MPN="TYPE-C-31-M-12")
        cc1, cc2 = Net("CC1"), Net("CC2")
        j["VBUS"] += vbus; j["GND"] += gnd; j["SHIELD"] += gnd
        j["CC1"] += cc1; j["CC2"] += cc2; j["D+"] += dp; j["D-"] += dm     # A6+B6 and A7+B7 are joined on the board
        j["SBU1", "SBU2"] += NC
        R("R101", "5.1k", "0402", cc1, gnd, serves="J101.CC1", LCSC="C25905", MPN="0402WGF5101TCE")
        R("R102", "5.1k", "0402", cc2, gnd, serves="J101.CC2", LCSC="C25905", MPN="0402WGF5101TCE")
        u = part("Power_Protection", "USBLC6-2SC6", "U101", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", LCSC="C7519", MPN="USBLC6-2SC6",
                 Notes="flow-through: D+ enters on pin 1 and leaves on pin 6, D- on pins 3 and 4")
        u["I/O1"] += dp; u["I/O2"] += dm; u["VBUS"] += vbus; u["GND"] += gnd
        C("C101", "100n 16V", "0402", vbus, gnd, serves="J101.VBUS", LCSC="C1525", MPN="CL05B104KO5NNNC")
        volts(5.5, cc1, cc2); volts(3.6, dp, dm)
        waive("standoff: U101", "VBUS may sit at 5.5 V (Type-C limit) while ST gives the leakage at 5.25 V (150 nA maximum, p.2): the breakdown is "
              "6 V minimum, so above 5.25 V the cost is leakage, not conduction")

        section("Current limit, reverse block, 3.3 V LDO")
        vf = declare(Net("VBUS_F"), kind="power", current_a=0.35, max_v=5.5, normal_v=5.25)
        ilim = declare(Net("ILIM"), kind="sensitive", max_v=5.5)
        sw = part("usbdev", "TPS2553DBV", "U103", "TPS2553DBV", "Package_TO_SOT_SMD:SOT-23-6", LCSC="C55266", MPN="TPS2553DBVR",
                  Notes="in place of a 0.5 A polyfuse, which holds less than 0.35 A when warm: current limit 475 to 565 mA from -40 to 125 C junction with 49.9k (SLVS841G 6.5)")
        sw["IN"] += vbus; sw["EN"] += vbus; sw["GND"] += gnd; sw["OUT"] += vf; sw["ILIM"] += ilim; sw["~{FAULT}"] += NC
        R("R104", "49.9k", "0402", ilim, gnd, serves="U103.ILIM", LCSC="C25897", MPN="0402WGF4992TCE")
        expect("USB current limit", "23950 / (Rlim / 1000) ** 0.977", 525, 0.03, "mA", at="U103.ILIM", Rlim="R104")   # equation 2, nominal; 3 % = the 1 % resistor and the rounding of the formula. The part's own spread (475 to 565 mA) is in limits/TPS2553.json
        C("C104", "100n 16V", "0402", vbus, gnd, serves="U103.IN", LCSC="C1525", MPN="CL05B104KO5NNNC")
        vd = Net("VBUS_DAMP"); volts(5.5, vd)      # hot plug: cable inductance and 0.2 uF alone ring to 9 to 10.5 V, U103 stands 7 V; with this branch 6.2 V at most (hotplug.py)
        R("R105", "1R", "0805", vbus, vd, serves="U103.IN", LCSC="C25271", MPN="0805W8F100KT5E")
        C("C105", "4.7u 25V", "0805", vd, gnd, LCSC="C1779", MPN="CL21A475KAQNNNE")
        d = part("usbdev", "D_Schottky_Feed", "D101", "B5819W", "Diode_SMD:D_SOD-123", LCSC="C8598", MPN="B5819W")
        d["A"] += vf; d["K"] += v5
        ldo = part("Regulator_Linear", "AP7361C-33E", "U102", "AP7361C-33E", "Package_TO_SOT_SMD:SOT-223-3_TabPin2",
                   LCSC="C500795", MPN="AP7361C-33E-13", Notes="SOT-223, the tab is GND: its heat goes into the ground plane through vias")
        ldo["VI"] += v5; ldo["GND"] += gnd; ldo["VO"] += v3v3
        C("C102", "10u 25V", "0805", v5, gnd, serves="U102.VI", LCSC="C15850", MPN="CL21A106KAYNNNE")
        C("C103", "10u 25V", "0805", v3v3, gnd, serves="U102.VO", LCSC="C15850", MPN="CL21A106KAYNNNE")
        heat("U102", 0.47, "(5.25 V - 0.4 V Schottky - 3.3 V) x 0.30 A")
        heat("D101", 0.14, "0.35 A at about 0.4 V")

        section("Power LED")
        la = Net("LED_PWR_A")
        R("R103", "1k", "0402", v3v3, la, LCSC="C11702", MPN="0402WGF1001TCE")
        led = part("Device", "LED", "D102", "green", "LED_SMD:LED_0603_1608Metric", LCSC="C965804", MPN="XL-1608UGC-04")
        led["A"] += la; led["K"] += gnd
        volts(3.6, la)

        section("Test points")
        for k, (n, val) in enumerate(((vbus, "VBUS"), (vf, "VBUS_F"), (v5, "5V"), (v3v3, "3V3"), (gnd, "GND"), (gnd, "GND")), 1): tp(k, n, val)

def mcu(dp, dm, gp, run, swclk, swdio, bootsel):
    """RP2040 with its decoupling (one 100 nF per supply pin, 1 uF on each side of the 1.1 V core regulator), filtered
    ADC supply, 27 ohm USB series resistors, 12 MHz crystal, W25Q128JV flash."""
    with block("MCU"):
        section("RP2040")
        u = part("MCU_RaspberryPi", "RP2040", "U201", "RP2040", "Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm",
                 LCSC="C2040", MPN="RP2040")
        dvdd = declare(Net("DVDD"), kind="power", current_a=0.05, max_v=1.16, normal_v=1.1)   # core rail from the on-chip regulator
        avdd = declare(Net("ADC_AVDD"), kind="sensitive", max_v=3.6)
        u["IOVDD"] += v3v3; u["USB_VDD"] += v3v3; u["VREG_VIN"] += v3v3; u["GND"] += gnd
        u["VREG_VOUT"] += dvdd; u["DVDD"] += dvdd; u["ADC_AVDD"] += avdd
        u["TESTEN"] += gnd
        u["RUN"] += run; u["SWCLK"] += swclk; u["SWDIO"] += swdio
        for k, n in gp.items():
            u[f"GPIO{k}/ADC{k - 26}" if k >= 26 else f"GPIO{k}"] += n
        u["GPIO13", "GPIO14", "GPIO15", "GPIO24"] += NC
        # one 100 nF at each IOVDD pin (pads 1, 10, 22, 33, 42, 49), one at USB_VDD, one at each DVDD pin
        for ref, pad in (("C201", 1), ("C202", 10), ("C203", 22), ("C204", 33), ("C205", 42), ("C206", 49)):
            C(ref, "100n 16V", "0402", v3v3, gnd, serves=f"U201.{pad}", LCSC="C1525", MPN="CL05B104KO5NNNC")
        C("C207", "100n 16V", "0402", v3v3, gnd, serves="U201.USB_VDD", LCSC="C1525", MPN="CL05B104KO5NNNC")
        C("C208", "100n 16V", "0402", dvdd, gnd, serves="U201.23", LCSC="C1525", MPN="CL05B104KO5NNNC")
        C("C209", "100n 16V", "0402", dvdd, gnd, serves="U201.50", LCSC="C1525", MPN="CL05B104KO5NNNC")
        C("C210", "1u 25V", "0402", v3v3, gnd, serves="U201.VREG_VIN", LCSC="C52923", MPN="CL05A105KA5NQNC")
        C("C211", "1u 25V", "0402", dvdd, gnd, serves="U201.VREG_VOUT", LCSC="C52923", MPN="CL05A105KA5NQNC")
        C("C212", "10u 10V", "0603", v3v3, gnd, serves="U201.VREG_VIN", within_mm=10, LCSC="C19702", MPN="CL10A106KP8NNNC",
          Notes="bulk for the MCU's 3.3 V pins")
        r = part("usbdev", "R_Feed", "R201", "200R", "Resistor_SMD:R_0402_1005Metric", LCSC="C25087", MPN="0402WGF2000TCE",
                 Notes="with C213: the ADC supply filter of the Pico (200 ohm, 2.2 uF)")
        r[1] += v3v3; r[2] += avdd
        tp(7, dvdd, "1V1"); tp(8, avdd, "AVDD")
        CONSTRAINTS["serves"]["R201"] = "U201.ADC_AVDD"
        C("C213", "2.2u 10V", "0603", avdd, gnd, serves="U201.ADC_AVDD", within_mm=6, LCSC="C23630", MPN="CL10A225KO8NNNC")
        C("C214", "100n 16V", "0402", avdd, gnd, serves="U201.ADC_AVDD", LCSC="C1525", MPN="CL05B104KO5NNNC")

        section("USB series resistors")
        mdp, mdm = Net("USB_DP_MCU"), Net("USB_DM_MCU")
        u["USB_DP"] += mdp; u["USB_DM"] += mdm
        R("R202", "27R", "0402", dp, mdp, serves="U201.USB_DP", LCSC="C25100", MPN="0402WGF270JTCE")
        R("R203", "27R", "0402", dm, mdm, serves="U201.USB_DM", LCSC="C25100", MPN="0402WGF270JTCE")
        expect("USB series resistance", "Rp + Rm", 54, 0.02, "ohm", Rp="R202", Rm="R203")
        volts(3.6, mdp, mdm)

        section("12 MHz crystal")
        xin = declare(Net("XIN"), kind="sensitive", max_v=3.6)
        xout = declare(Net("XOUT"), kind="sensitive", max_v=3.6)
        xo2 = declare(Net("XOUT_X"), kind="sensitive", max_v=3.6)
        u["XIN"] += xin; u["XOUT"] += xout
        y = part("Device", "Crystal_GND24", "Y201", "12MHz 10pF", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
                 LCSC="C20625731", MPN="ABM8-272-T3", Notes="the crystal the RP2040 design guide is tuned for: 12 MHz, 10 pF load, 50 ohm ESR maximum")
        y[1] += xin; y[3] += xo2; y["G"] += gnd
        C("C215", "15p 50V", "0402", xin, gnd, serves="Y201.1", LCSC="C1548", MPN="0402CG150J500NT")
        C("C216", "15p 50V", "0402", xo2, gnd, serves="Y201.3", LCSC="C1548", MPN="0402CG150J500NT")
        R("R204", "1k", "0402", xout, xo2, serves="U201.XOUT", LCSC="C11702", MPN="0402WGF1001TCE",
          Notes="limits the drive level into the crystal (design guide 2.3.1)")
        # the two load capacitors in series plus about 3 pF of board and pin capacitance (the kernel reads "15p" as 15)
        expect("crystal load", "Ca * Cb / (Ca + Cb) + 3", 10.5, 0.08, "pF", Ca="C215", Cb="C216")

        section("QSPI flash")
        ss, sclk = Net("QSPI_SS"), declare(Net("QSPI_SCLK"), kind="switching", swing_v=3.3, edge_ns=2, max_v=3.6)
        sd = [Net(f"QSPI_SD{k}") for k in range(4)]
        fl = part("Memory_Flash", "W25Q128JVS", "U202", "W25Q128JVSIQ", "Package_SO:SOIC-8_5.3x5.3mm_P1.27mm", LCSC="C97521", MPN="W25Q128JVSIQ")
        u["~{QSPI_SS}"] += ss; u["QSPI_SCLK"] += sclk
        for k in range(4): u[f"QSPI_SD{k}"] += sd[k]
        fl["~{CS}"] += ss; fl["CLK"] += sclk; fl["DI/IO_{0}"] += sd[0]; fl["DO/IO_{1}"] += sd[1]
        fl["~{WP}/IO_{2}"] += sd[2]; fl["~{HOLD}/~{RESET}/IO_{3}"] += sd[3]; fl["VCC"] += v3v3; fl["GND"] += gnd
        C("C217", "100n 16V", "0402", v3v3, gnd, serves="U202.VCC", LCSC="C1525", MPN="CL05B104KO5NNNC")
        R("R205", "10k", "0402", v3v3, ss, serves="U202.~{CS}", LCSC="C25744", MPN="0402WGF1002TCE",
          Notes="keeps the flash deselected while the MCU is in reset (not fitted in the design guide; harmless when fitted)")
        R("R206", "1k", "0402", ss, bootsel, serves="U202.~{CS}", LCSC="C11702", MPN="0402WGF1001TCE",
          Notes="BOOTSEL: the button pulls the chip select low through 1k at reset")
        volts(3.6, ss, *sd, bootsel, run, swclk, swdio, *gp.values())

def io(gp, run, swclk, swdio, bootsel):
    """Two 15-pin header rows, SWD header, Qwiic connector and SHT40 on I2C1 with pull-ups, the two buttons,
    WS2812B-2020 status LED on GP12, plain LED on GP25 (the Pico's LED pin, so a stock blink works)."""
    with block("IO"):
        section("Pin headers")
        # 17.78 mm apart for a breadboard, so the plastic goes under the board: the headers are not machine-fitted, they are
        # soldered by hand from the top (DNP keeps them out of the assembly list; the code is for buying them).
        HDR = dict(LCSC="C7501269", MPN="ZX-PZ2.54-1-15PZZ", Notes="fit by hand, plastic body UNDER the board for a breadboard")
        a = part("Connector_Generic", "Conn_01x15", "J301", "DNP GP0-GP11", "Connector_PinHeader_2.54mm:PinHeader_1x15_P2.54mm_Vertical", **HDR)
        a[1] += gnd; a[14] += v3v3; a[15] += gnd
        for k in range(12): a[2 + k] += gp[k]
        b = part("Connector_Generic", "Conn_01x15", "J302", "DNP PWR ADC GP16-21", "Connector_PinHeader_2.54mm:PinHeader_1x15_P2.54mm_Vertical", **HDR)
        b[1] += v5; b[2] += gnd; b[3] += v3v3; b[4] += run; b[15] += gnd
        for k in range(4): b[5 + k] += gp[29 - k]          # ADC3..ADC0
        for k in range(6): b[9 + k] += gp[21 - k]          # GP21..GP16
        s = part("Connector_Generic", "Conn_01x03", "J303", "DNP SWD", "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
                 LCSC="C49257", MPN="2.54-1*3PPin", Notes="fit by hand, pins UP")
        s[1] += swclk; s[2] += gnd; s[3] += swdio

        section("Buttons")
        for ref, val, n in (("SW301", "BOOTSEL", bootsel), ("SW302", "RESET", run)):
            sw = part("Switch", "SW_Push", ref, val, "Button_Switch_SMD:SW_SPST_PTS810", LCSC="C116501", MPN="PTS810SJM250SMTRLFS")
            sw[1] += n; sw[2] += gnd
        R("R303", "10k", "0402", v3v3, run, LCSC="C25744", MPN="0402WGF1002TCE")

        section("I2C: Qwiic and SHT40")
        sda, scl = gp[22], gp[23]                           # I2C1 on GP22 / GP23
        q = part("Connector_Generic_MountingPin", "Conn_01x04_MountingPin", "J304", "Qwiic", "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal",
                 LCSC="C160404", MPN="SM04B-SRSS-TB")
        q[1] += gnd; q[2] += v3v3; q[3] += sda; q[4] += scl; q["MP"] += gnd
        tp(9, sda, "SDA"); tp(10, scl, "SCL")
        R("R301", "2.2k", "0402", v3v3, sda, LCSC="C25879", MPN="0402WGF2201TCE")
        R("R302", "2.2k", "0402", v3v3, scl, LCSC="C25879", MPN="0402WGF2201TCE")
        t = part("Sensor_Humidity", "SHT4x", "U301", "SHT40-AD1B", "Sensor_Humidity:Sensirion_DFN-4_1.5x1.5mm_P0.8mm_SHT4x_NoCentralPad",
                 LCSC="C2909890", MPN="SHT40-AD1B-R2", Notes="keep away from the LDO and the MCU: it measures the board's own heat otherwise")
        t["SDA"] += sda; t["SCL"] += scl; t["VDD"] += v3v3; t["VSS"] += gnd
        C("C301", "100n 16V", "0402", v3v3, gnd, serves="U301.VDD", LCSC="C1525", MPN="CL05B104KO5NNNC")
        waive("bus: U301.", "the RP2040 symbol names its pins GPIO22 / GPIO23, so the bus rule sees only the sensor's SDA and SCL pins; "
              "GP22 is I2C1 SDA and GP23 is I2C1 SCL (RP2040 datasheet p.15, GPIO function table)")

        section("LEDs")
        px = part("LED", "WS2812B-2020", "D301", "WS2812B-2020", "LED_SMD:LED_WS2812B-2020_PLCC4_2.0x2.0mm", LCSC="C52917434", MPN="WS2812B-2020-V6",
                  Notes="on 5V (about 4.6 V after D101). WS2812B-2020-V6: VDD 5.3 V absolute maximum, DIN high threshold 0.55 x VDD (2.5 V), so 3.3 V data is fine; its reset low time is longer than the old WS2812B-2020 (check the firmware's latch delay against the V6 datasheet)")
        px["VDD"] += v5; px["VSS"] += gnd; px["DIN"] += gp[12]; px["DOUT"] += NC
        C("C302", "100n 16V", "0402", v5, gnd, serves="D301.VDD", LCSC="C1525", MPN="CL05B104KO5NNNC")
        ua = Net("LED_USR_A")
        R("R304", "1k", "0402", gp[25], ua, LCSC="C11702", MPN="0402WGF1001TCE")
        led = part("Device", "LED", "D302", "blue", "LED_SMD:LED_0603_1608Metric", LCSC="C965807", MPN="XL-1608UBC-04")
        led["A"] += ua; led["K"] += gnd
        volts(3.6, ua)

dp, dm = Net("USB_DP"), Net("USB_DM")
run, swclk, swdio, bootsel = Net("RUN"), Net("SWCLK"), Net("SWDIO"), Net("BOOTSEL")
gp = {k: Net({22: "SDA", 23: "SCL"}.get(k, f"GP{k}")) for k in list(range(0, 13)) + list(range(16, 24)) + [25, 26, 27, 28, 29]}   # GP22 / GP23 carry I2C1
for k in (26, 27, 28, 29): declare(gp[k], kind="sensitive")        # ADC inputs
usb_power(dp, dm)
mcu(dp, dm, gp, run, swclk, swdio, bootsel)
io(gp, run, swclk, swdio, bootsel)

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out")
    print(len(comps), "parts,", len(nets), "nets")

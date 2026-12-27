"""PD Tap: USB-C PD sink (20 V request) -> 5 V 3 A buck -> measured, switched output, with an STM32G030 watching it.
Second board through the flow (2026-12-10). Built with the kernel in spikes/01-blocks-as-code/design.
Datasheet facts used here are listed with their source in SPEC.md; items not confirmed against a PDF are marked there."""
import sys
from kernel import *

gnd, vbus, v5, v3v3 = Net("GND"), Net("VBUS"), Net("5V"), Net("3V3")
volts(0, gnd)
declare(vbus, kind="power", current_a=1.0, max_v=21, normal_v=20)      # 20 V contract +5 %; 15 W out / 0.9 / 20 V = 0.83 A
declare(v5, kind="power", current_a=3.0, max_v=5.5)
declare(v3v3, kind="power", current_a=0.05, max_v=3.6)

def pd_input(pd_ok_n):
    """USB-C receptacle, TVS, CH224K sink controller asking for 20 V (CFG1 open). pd_ok_n: low when the contract is made."""
    with block("PD Input"):
        section("USB-C receptacle and clamp")
        j = part("Connector", "USB_C_Receptacle_USB2.0_16P", "J101", "USB-C 16P", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
                 LCSC="C165948", MPN="TYPE-C-31-M-12")
        cc1, cc2 = Net("CC1"), Net("CC2")
        j["VBUS"] += vbus; j["GND"] += gnd; j["SHIELD"] += gnd
        j["CC1"] += cc1; j["CC2"] += cc2
        j["D+", "D-", "SBU1", "SBU2"] += NC          # PD only: data pins unused (CH224K section 5.5)
        # TVS2200 flat clamp (2026-12-26): an SMAJ20A clamps at 32.4 V, over the TPS54302's 30 V VIN abs max, and its
        # 20 V working voltage is under a 21 V PD bus. The TVS2200 works to 22 V and clamps at 27.7 V (datasheet p.3).
        # In-stock clone if TI stock runs out: C55616459 (Maxinmicro TVS2200DRVR(MX), used on the Monolith board).
        d = part("Power_Protection", "TVS2200DRV", "D101", "TVS2200DRVR", "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm",
                 LCSC="C523793", MPN="TVS2200DRVR")
        d["IN"] += vbus; d["GND"] += gnd
        C("C101", "100n 50V", "0603", vbus, gnd, serves="J101.VBUS", LCSC="C14663", MPN="CC0603KRX7R9BB104")

        section("CH224K PD sink controller")
        u = part("Interface_USB", "CH224K", "U101", "CH224K", "Package_SO:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm",
                 LCSC="C970725", MPN="CH224K")
        vdd, det, cfg1, dpdm = Net("PD_VDD"), Net("PD_VBUS_DET"), Net("PD_CFG1"), Net("PD_DPDM")
        u["VDD"] += vdd; u["GND"] += gnd; u["CC1"] += cc1; u["CC2"] += cc2
        u["VBUS"] += det; u["CFG1"] += cfg1; u["CFG2", "CFG3"] += NC   # single-resistor mode: CFG2/3 must stay open
        u["DP"] += dpdm; u["DM"] += dpdm                                # PD only: DP shorted to DM
        u["PG"] += pd_ok_n
        R("R101", "1k", "1206", vbus, vdd, serves="U101.VDD", LCSC="C844867", MPN="CRCW12061K00FKEAHP",
          Notes="VDD feed from VBUS; value from WCH reference drawings, not confirmed against the PDF. "
                "At 20 V into the 3.3 V VDD clamp it takes (20 - 3.3)^2 / 1k = 0.28 W (0.31 W at 21 V): 1206 rated 0.75 W, not an 0603's 0.1 W")
        C("C102", "1u 25V", "0603", vdd, gnd, serves="U101.VDD", LCSC="C15849", MPN="CL10A105KB8NNNC")
        R("R102", "10k", "0603", vbus, det, serves="U101.VBUS", LCSC="C25804", MPN="0603WAF1002T5E",
          Notes="series resistor the datasheet asks for on the VBUS detect pin; value not confirmed against the PDF")
        R("R103", "DNP 24k", "0603", cfg1, gnd, serves="U101.CFG1", LCSC="C23352", MPN="0603WAF2402T5E",
          Notes="not fitted = 20 V request; 24k = 12 V, 56k = 15 V, 6.8k = 9 V (CH224K 5.2.1)")
        R("R104", "10k", "0603", v3v3, pd_ok_n, serves="U101.PG", LCSC="C25804", MPN="0603WAF1002T5E")
        volts(8, cc1, cc2); volts(3.6, vdd, dpdm, pd_ok_n); volts(21, det); volts(3.6, cfg1)
        waive("absmax: U101.VBUS", "the datasheet asks for a series resistor from this detect pin to VBUS (R102) and the part is made to "
              "request 20 V, so the pin clamps and R102 limits the current. OPEN: R102's value is not confirmed against the datasheet "
              "drawing; confirm before fabrication")

def buck():
    """TPS54302 20 V -> 5.08 V, 3 A, 400 kHz."""
    with block("Buck 5V"):
        section("TPS54302 5 V 3 A buck")
        u = part("Regulator_Switching", "TPS54302", "U201", "TPS54302DDCR", "Package_TO_SOT_SMD:SOT-23-6",
                 LCSC="C311983", MPN="TPS54302DDCR")
        sw = declare(Net("SW"), kind="switching", current_a=3.0, swing_v=21, edge_ns=5, max_v=21)
        bst, fb = Net("BOOT"), Net("FB")
        u["VIN"] += vbus; u["GND"] += gnd; u["SW"] += sw; u["BOOT"] += bst; u["FB"] += fb
        u["EN"] += NC                         # floats high on its internal pull-up: runs from 4.5 V up
        C("C201", "100n 50V", "0603", vbus, gnd, serves="U201.VIN", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        C("C202", "10u 50V", "1206", vbus, gnd, serves="U201.VIN", LCSC="C13585", MPN="CL31A106KBHNNNE")
        C("C203", "100n 50V", "0603", bst, sw, serves="U201.BOOT", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        l = part("Device", "L", "L201", "10u 5A", "Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm", LCSC="", MPN="SRP7028A-100M")
        l[1] += sw; l[2] += v5
        R("R201", "100k", "0603", v5, fb, serves="U201.FB", LCSC="C25803", MPN="0603WAF1003T5E")
        R("R202", "13.3k", "0603", fb, gnd, serves="U201.FB", LCSC="", MPN="0603WAF1332T5E")
        C("C204", "22u 25V", "1206", v5, gnd, serves="L201.2", LCSC="C12891", MPN="CL31A226KAHNNNE")
        C("C205", "22u 25V", "1206", v5, gnd, serves="L201.2", LCSC="C12891", MPN="CL31A226KAHNNNE")
        hot_loop("HL_BUCK", vbus, gnd, ["U201.VIN", "U201.GND"], ["C202", "C201"])   # C202 first: a 1206 spans VIN and GND with SW passing under it
        expect("5V", "VFB * (1 + Rtop / Rbot)", 5.08, 0.02, "V", at="U201.FB", VFB="TPS54302.VFB", Rtop="R201", Rbot="R202")
        across(5.5, "C203"); volts(26.5, bst); volts(1, fb)
        heat("U201", 0.75, "15 W out at about 91 % from 20 V: 85 and 40 mohm FETs at 3 A plus switching, estimate")
        heat("L201", 0.35, "about 30 mohm DCR at 3 A plus core, estimate")
        draw_as("buck", "U201", vin="VIN", sw="SW", fb="FB", div=["R201", "R202"], bst="BOOT", boot="C203",
                inductor="L201", cin=["C201", "C202"], cout=["C204", "C205"])

def output(isense, vout_sns, vin_sns, ntc, out_en):
    """10 mohm shunt + INA180A2 (50 V/V: 1.5 V at 3 A), P-FET output switch, screw terminal, dividers to the ADC."""
    with block("Output"):
        section("Current sense")
        v5s = declare(Net("5V_SW"), kind="power", current_a=3.0, max_v=5.5)       # after the shunt, into the switch
        vout = declare(Net("5V_OUT"), kind="power", current_a=3.0, max_v=5.5)
        rs = R("R301", "10m 1%", "1206", v5, v5s, LCSC="C7467248", MPN="FRM121WFR010TM")
        sp, sn, amp = Net("SNS_P"), Net("SNS_N"), Net("INA_OUT")
        R("R302", "10R", "0603", v5, sp, LCSC="C22859", MPN="0603WAF100JT5E")
        R("R303", "10R", "0603", v5s, sn, LCSC="C22859", MPN="0603WAF100JT5E")
        C("C301", "100n 50V", "0603", sp, sn, serves="U301.+", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        u = part("Amplifier_Current", "INA180A2", "U301", "INA180A2IDBVR", "Package_TO_SOT_SMD:SOT-23-5",
                 LCSC="C192764", MPN="INA180A2IDBVR")
        u["+"] += sp; u["-"] += sn; u["V+"] += v3v3; u["GND"] += gnd; u[1] += amp
        C("C302", "100n 50V", "0603", v3v3, gnd, serves="U301.V+", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        R("R304", "1k", "0603", amp, isense, LCSC="C21190", MPN="0603WAF1001T5E")
        C("C303", "100n 50V", "0603", isense, gnd, LCSC="C14663", MPN="CC0603KRX7R9BB104")
        kelvin("RSNS", "R301", sp, sn)
        across(0.1, "C301")
        heat("R301", 0.09, "10 mohm at 3 A")

        section("Output switch")
        q = part("Transistor_FET", "CSD25402Q3A", "Q301", "CSD25402Q3A", "Package_SON:VSON-8_3.3x3.3mm_P0.65mm_NexFET",
                 LCSC="C111356", MPN="CSD25402Q3A")
        gate, gd = Net("SW_GATE"), Net("SW_GATE_PULL")
        q["S"] += v5s; q["D"] += vout; q["G"] += gate
        R("R305", "100k", "0603", v5s, gate, LCSC="C25803", MPN="0603WAF1003T5E")          # off by default
        R("R306", "10k", "0603", gate, gd, LCSC="C25804", MPN="0603WAF1002T5E")
        C("C308", "100n 50V", "0603", v5s, gate, serves="Q301.G", LCSC="C14663", MPN="CC0603KRX7R9BB104",
          Notes="with R306: about 1 ms turn-on, so charging C304 and the load does not dip the 5 V rail (review item 9)")
        qn = part("Transistor_FET", "2N7002", "Q302", "2N7002", "Package_TO_SOT_SMD:SOT-23", LCSC="C8545", MPN="2N7002")
        qn["D"] += gd; qn["S"] += gnd; qn["G"] += out_en
        R("R307", "100k", "0603", out_en, gnd, LCSC="C25803", MPN="0603WAF1003T5E")        # MCU pin floats at reset: stay off
        heat("Q301", 0.1, "about 10 mohm at 3 A with 5 V gate drive")
        across(5.5, "Q301.G", "C308")

        section("Output terminal")
        j = part("Connector", "Screw_Terminal_01x02", "J301", "5V OUT", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
                 LCSC="", MPN="MKDS 1,5/2-5,08")
        j[1] += vout; j[2] += gnd
        C("C304", "22u 25V", "1206", vout, gnd, serves="J301.1", LCSC="C12891", MPN="CL31A226KAHNNNE")
        dz = part("Device", "D_TVS", "D301", "SMAJ5.0A", "Diode_SMD:D_SMA", LCSC="C2925443", MPN="SMAJ5.0A")
        dz[1] += vout; dz[2] += gnd

        section("Measurements to the MCU")
        R("R308", "10k", "0603", vout, vout_sns, LCSC="C25804", MPN="0603WAF1002T5E")
        R("R309", "10k", "0603", vout_sns, gnd, LCSC="C25804", MPN="0603WAF1002T5E")
        C("C305", "100n 50V", "0603", vout_sns, gnd, LCSC="C14663", MPN="CC0603KRX7R9BB104")
        R("R310", "100k", "0603", vbus, vin_sns, LCSC="C25803", MPN="0603WAF1003T5E")
        R("R311", "15k", "0603", vin_sns, gnd, LCSC="C22809", MPN="0603WAF1502T5E")
        C("C306", "100n 50V", "0603", vin_sns, gnd, LCSC="C14663", MPN="CC0603KRX7R9BB104")
        R("R312", "10k", "0603", v3v3, ntc, LCSC="C25804", MPN="0603WAF1002T5E")
        th = part("Device", "Thermistor_NTC", "TH301", "10k B3950", "Resistor_SMD:R_0603_1608Metric", LCSC="", MPN="10k NTC 0603 B3950",
                  Notes="place beside L201 / U201: it reads the hottest area of the board")
        th[1] += ntc; th[2] += gnd
        C("C307", "100n 50V", "0603", ntc, gnd, LCSC="C14663", MPN="CC0603KRX7R9BB104")
        expect("VIN full scale", "21 * Rbot / (Rtop + Rbot)", 2.74, 0.03, "V", Rtop="R310", Rbot="R311")
        volts(5.5, sp, sn, gate, gd)
        volts(3.6, amp, isense, vin_sns, ntc, out_en); volts(2.8, vout_sns)

def mcu(isense, vout_sns, vin_sns, ntc, out_en, pd_ok_n):
    """AP2112K 3.3 V and STM32G030F6P6 with SWD header, I2C/UART header, two LEDs and a button."""
    with block("MCU"):
        section("3.3 V regulator")
        r = part("Regulator_Linear", "AP2112K-3.3", "U401", "AP2112K-3.3TRG1", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C51118", MPN="AP2112K-3.3TRG1")
        r["VIN"] += v5; r["EN"] += v5; r["GND"] += gnd; r["VOUT"] += v3v3; r["NC"] += NC
        C("C401", "1u 25V", "0603", v5, gnd, serves="U401.VIN", LCSC="C15849", MPN="CL10A105KB8NNNC")
        C("C402", "1u 25V", "0603", v3v3, gnd, serves="U401.VOUT", LCSC="C15849", MPN="CL10A105KB8NNNC")

        section("STM32G030F6P6")
        u = part("MCU_ST_STM32G0", "STM32G030F6Px", "U402", "STM32G030F6P6", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", LCSC="C724040", MPN="STM32G030F6P6")
        nrst, swdio, swclk = Net("NRST"), Net("SWDIO"), Net("SWCLK")
        sda, scl, tx, rx = Net("SDA"), Net("SCL"), Net("UART_TX"), Net("UART_RX")
        led_g, led_r, btn = Net("LED_G"), Net("LED_R"), Net("BTN")
        u["VDD"] += v3v3; u["VSS"] += gnd; u["NRST"] += nrst
        u["PA0"] += isense; u["PA1"] += vout_sns; u["PA4"] += vin_sns; u["PA5"] += ntc      # ADC IN0, IN1, IN4, IN5
        u["PA2"] += tx; u["PA3"] += rx                                                     # USART2
        u["PA6"] += out_en; u["PA7"] += pd_ok_n
        u[15] += led_g; u[20] += led_r; u[1] += btn                                        # PA8, PB3, PB7
        u[16] += scl; u[17] += sda                                                         # PA9 / PA10 remapped: I2C1
        u["PA13"] += swdio; u[19] += swclk
        u[2] += NC; u["PC15"] += NC
        C("C403", "4.7u 10V", "0603", v3v3, gnd, serves="U402.VDD", LCSC="C19666", MPN="CL10A475KQ8NNNC")
        C("C404", "100n 50V", "0603", v3v3, gnd, serves="U402.VDD", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        C("C405", "100n 50V", "0603", nrst, gnd, serves="U402.NRST", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        R("R401", "4.7k", "0603", v3v3, scl, LCSC="C23162", MPN="0603WAF4701T5E")
        R("R402", "4.7k", "0603", v3v3, sda, LCSC="C23162", MPN="0603WAF4701T5E")

        section("Headers, LEDs, button")
        j = part("Connector_Generic", "Conn_01x05", "J401", "SWD", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical", LCSC="", MPN="2.54 mm header 1x5")
        j[1] += v3v3; j[2] += swclk; j[3] += gnd; j[4] += swdio; j[5] += nrst
        k = part("Connector_Generic", "Conn_01x06", "J402", "I2C+UART", "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", LCSC="", MPN="2.54 mm header 1x6")
        k[1] += gnd; k[2] += v3v3; k[3] += sda; k[4] += scl; k[5] += tx; k[6] += rx
        ag, ar = Net("LED_G_A"), Net("LED_R_A")
        R("R403", "1k", "0603", led_g, ag, LCSC="C21190", MPN="0603WAF1001T5E")
        R("R404", "1k", "0603", led_r, ar, LCSC="C21190", MPN="0603WAF1001T5E")
        for ref, a, col, lcsc in (("D401", ag, "green", "C965804"), ("D402", ar, "red", "C2286")):
            d = part("Device", "LED", ref, col, "LED_SMD:LED_0603_1608Metric", LCSC=lcsc, MPN=f"0603 {col} LED")
            d["A"] += a; d["K"] += gnd
        s = part("Switch", "SW_Push", "SW401", "BTN", "Button_Switch_SMD:SW_SPST_B3U-1000P-B", LCSC="", MPN="B3U-1000P-B")
        s[1] += btn; s[2] += gnd
        volts(3.6, nrst, swdio, swclk, sda, scl, tx, rx, led_g, led_r, btn, ag, ar)

isense, vout_sns, vin_sns, ntc, out_en, pd_ok_n = (Net(n) for n in ("ISENSE", "VOUT_SNS", "VIN_SNS", "NTC", "OUT_EN", "PD_OK_N"))
pd_input(pd_ok_n)
buck()
output(isense, vout_sns, vin_sns, ntc, out_en)
mcu(isense, vout_sns, vin_sns, ntc, out_en, pd_ok_n)

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out")
    print(len(comps), "parts,", len(nets), "nets")

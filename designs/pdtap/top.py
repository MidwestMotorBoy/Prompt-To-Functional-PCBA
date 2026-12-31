"""PD Tap: USB-C PD sink (9 V request) -> 5 V 3 A buck -> measured, switched output, with an STM32G030 watching it.
Second board through the flow (2026-12-10); circuit changed 2026-12-27 after the design review (README, "Changes").
Built with the kernel in spikes/01-blocks-as-code/design. Ratings and their pages are in limits/; what is not confirmed says UNVERIFIED."""
import sys
from kernel import *

gnd, vbus, v5, v3v3 = Net("GND"), Net("VBUS"), Net("5V"), Net("3V3")
volts(0, gnd)
# 9 V contract: 15.1 W out / 0.89 = 16.9 W, 1.88 A at 9 V and 1.98 A at 9 V - 5 %. max_v stays 21 (20 V + 5 %), so that the 12, 15 and
# 20 V options of R103 stay inside every rating.
declare(vbus, kind="power", current_a=2.0, max_v=21, normal_v=9)
declare(v5, kind="power", current_a=3.0, max_v=5.5)
declare(v3v3, kind="power", current_a=0.05, max_v=3.6)
vout = declare(Net("5V_OUT"), kind="power", current_a=3.0, max_v=5.5)

def pd_input(pd_ok_n):
    """USB-C receptacle, TVS, CH224A sink controller asking for 9 V (R103 = 6.8k on CFG1). pd_ok_n: low when the contract is made."""
    with block("PD Input"):
        section("USB-C receptacle and clamp")
        j = part("Connector", "USB_C_Receptacle_USB2.0_16P", "J101", "USB-C 16P", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
                 LCSC="C165948", MPN="TYPE-C-31-M-12")
        cc1, cc2 = Net("CC1"), Net("CC2")
        j["VBUS"] += vbus; j["GND"] += gnd; j["SHIELD"] += gnd
        j["CC1"] += cc1; j["CC2"] += cc2
        j["D+", "D-", "SBU1", "SBU2"] += NC          # PD only: data pins unused
        # TVS2200 flat clamp (2026-12-26): an SMAJ20A clamps at 32.4 V, over the CH224A's 32 V VHV rating, and its
        # 20 V working voltage is under a 21 V PD bus. The TVS2200 works to 22 V and clamps at 27.7 V (datasheet p.3).
        # In-stock clone if TI stock runs out: C55616459 (Maxinmicro TVS2200DRVR(MX), used on the Monolith board).
        d = part("Power_Protection", "TVS2200DRV", "D101", "TVS2200DRVR", "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm",
                 LCSC="C523793", MPN="TVS2200DRVR")
        d["IN"] += vbus; d["GND"] += gnd
        C("C101", "100n 50V", "0603", vbus, gnd, serves="J101.VBUS", LCSC="C14663", MPN="CC0603KRX7R9BB104")

        section("CH224A PD sink controller")
        # CH224A instead of the CH224K, which has no stock (owner's decision 2026-12-28). Same package and pin numbers, but pin 1 is VHV, a
        # 32 V input of an internal regulator, and VBUS "must be shorted to VHV" (CH224 datasheet V2.1, read as text through WebFetch).
        # A CH224K can still be fitted: R101 = 1k (0.03 W at 9 V; at 20 V it would be 0.28 W, too much for the 0603), R102 = 10k.
        u = part("pdtap", "CH224A", "U101", "CH224A", "Package_SO:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm",
                 LCSC="C42459160", MPN="CH224A",
                 Notes="exposed pad size taken from KiCad's CH224K footprint; the drawing in the datasheet is a picture and was not read")
        vhv, det, cfg1, dpdm = Net("PD_VHV"), Net("PD_VBUS_DET"), Net("PD_CFG1"), Net("PD_DPDM")
        for n in (vhv, det): declare(n, kind="power", current_a=0.02, max_v=21, normal_v=9)     # supply columns in the text: 1.8 and 12 mA
        u["VHV"] += vhv; u["GND"] += gnd; u["CC1"] += cc1; u["CC2"] += cc2
        u["VBUS"] += det; u["CFG1"] += cfg1; u["CFG2", "CFG3"] += NC   # single-resistor mode: CFG2/3 may float (internal pull-ups)
        u["DP"] += dpdm; u["DM"] += dpdm                                # PD only: DP shorted to DM, as on the CH224K (not in the CH224A text: UNVERIFIED)
        u["PG"] += pd_ok_n
        R("R101", "0R", "0603", vbus, vhv, serves="U101.VHV", LCSC="C21189", MPN="0603WAF0000T5E",
          Notes="0 ohm for the CH224A: VHV sits on VBUS and draws some 2 to 12 mA. Kept as a part so that a CH224K can be fitted with 1k here (9 V only, 0.03 W)")
        C("C102", "1u 50V", "0805", vhv, gnd, serves="U101.VHV", LCSC="C28323", MPN="CL21B105KBFNNNE")
        R("R102", "0R", "0603", vbus, det, serves="U101.VBUS", LCSC="C21189", MPN="0603WAF0000T5E",
          Notes="0 ohm for the CH224A: its VBUS pin must be shorted to VHV. 10k if a CH224K is fitted")
        R("R103", "6.8k 1%", "0603", cfg1, gnd, serves="U101.CFG1", LCSC="C23212", MPN="0603WAF6801T5E",
          Notes="6.8k = 9 V request. CH224A options (V2.1 section 5.2.1): 24k = 12 V, 56k = 15 V, 120k = 20 V; 210k = 28 V is NOT allowed on this board. "
                "Do not leave it open: the datasheet does not say what the CH224A then asks for")
        R("R104", "10k", "0603", v3v3, pd_ok_n, serves="U101.PG", LCSC="C25804", MPN="0603WAF1002T5E")
        heat("U101", 0.11, "12 mA (the larger of the two supply figures in the datasheet text, columns not legible) x 9 V; the chip may lose 0.3 W")
        volts(5.5, cc1, cc2); volts(3.6, dpdm, pd_ok_n, cfg1)

def buck():
    """LMR33630A 9 V (up to 20 V by option) -> 5.02 V, 3 A, 400 kHz: TI's 5 V design (SNVSAN3F table 9-2: 8 uH, 4 x 22 uF, 100k, 24.9k, no CFF)."""
    with block("Buck 5V"):
        section("LMR33630 5 V 3 A buck")
        # In place of the TPS54302 (SOT-23-6) since 2026-12-28: its heat had no way out (73 K or more over ambient at 3 A). This one has a thermal pad.
        u = part("Regulator_Switching", "LMR33630ADDA", "U201", "LMR33630ADDAR", "Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm",
                 LCSC="C841384", MPN="LMR33630ADDAR", Notes="land DDA0008J; the vias in the thermal pad are the layout's (copper.txt), not the footprint's")
        sw = declare(Net("SW"), kind="switching", current_a=3.0, swing_v=21, edge_ns=5, max_v=21)   # 9 V in use; 21 V is the highest option
        bst, fb, vcc = Net("BOOT"), Net("FB"), Net("BUCK_VCC")
        u["VIN"] += vbus; u[1] += gnd; u[9] += gnd; u["SW"] += sw; u["BOOT"] += bst; u["FB"] += fb; u["VCC"] += vcc
        u["EN"] += vbus                       # may go straight to VIN (table 6-1) and must not float: runs whenever VBUS is there
        u["PG"] += NC                         # "can be left open when not used"
        C("C201", "220n 50V", "0603", vbus, gnd, serves="U201.VIN", LCSC="C64705", MPN="CL10B224KB8NNNC",
          Notes="TI's CHF: 220 nF X7R 50 V as close as possible to VIN and PGND (9.2.2.6)")
        C("C202", "10u 50V", "1206", vbus, gnd, serves="U201.VIN", LCSC="C13585", MPN="CL31A106KBHNNNE")
        C("C203", "100n 50V", "0603", bst, sw, serves="U201.BOOT", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        C("C206", "1u 25V", "0603", vcc, gnd, serves="U201.VCC", LCSC="C15849", MPN="CL10A105KB8NNNC",
          Notes="the internal 5 V LDO's capacitor (9.2.2.8: 1 uF, 16 V); nothing else may load this pin")
        l = part("Device", "L", "L201", "10u 8.5A", "Inductor_SMD:L_Sunlord_MWSA1004S", LCSC="C408487", MPN="MWSA1004S-100MT",
                 Notes="10 uH +-20 % (TI: 8 uH; 0.56 A ripple at 9 V in, 19 % of 3 A; 10 % is the least), Isat 8.5 A (above the buck's 5.05 A maximum peak limit), "
                       "7.8 A, 30 mohm max: catalogue snapshot values, Sunlord's own sheet not read. Body 11 x 10 x 3.8 mm")
        l[1] += sw; l[2] += v5
        R("R201", "100k", "0603", v5, fb, serves="U201.FB", LCSC="C25803", MPN="0603WAF1003T5E")
        R("R202", "24.9k", "0603", fb, gnd, serves="U201.FB", LCSC="C25962", MPN="0603WAF2492T5E")
        # C209: an empty place for TI's CFF (eq. 9 of SNVSAN3F), to be filled only if the load step on the bench rings. "DNP" keeps it out of BOM and CPL.
        C("C209", "DNP CFF 50V", "0603", v5, fb, serves="U201.FB", LCSC="", MPN="", Notes="not fitted: feed-forward capacitor across R201, value from the bench load step")
        waive("exclusive: Buck 5V/5V: the node at U201.FB also carries C209", "C209 is the empty place for TI's feed-forward capacitor across R201; not fitted, and no direct current would flow in it")
        for ref in ("C204", "C205", "C207", "C208"):                    # 4 x 22 uF: table 9-2. The loop is compensated inside for about this much
            C(ref, "22u 25V", "1206", v5, gnd, serves="L201.2", LCSC="C12891", MPN="CL31A226KAHNNNE")
        hot_loop("HL_BUCK", vbus, gnd, ["U201.VIN", "U201.1"], ["C201", "C202"])   # C201 first: across VIN and PGND, 1.3 mm apart
        expect("5V", "VFB * (1 + Rtop / Rbot)", 5.02, 0.035, "V", at="U201.FB", VFB="LMR33630.VFB", Rtop="R201", Rbot="R202")   # worst case: VFB 0.985 to 1.015 V and 1 % resistors = 4.86 to 5.17 V
        across(5.5, "C203"); volts(26.5, bst); volts(1.1, fb); volts(5.5, vcc)
        # Heat at 9 V in, 3 A out, from TI's efficiency curves for this package and frequency (SNVSAN3F figure 9-7, read from the picture at 400 dpi, +-0.3 %):
        #   8 V in: 93.1 %; 12 V in: 92.8 %; 9 V between them: 93.0 % -> 15 / 0.930 - 15 = 1.13 W, TI's 8 uH 14 mohm inductor (table 9-3) included
        #   less that inductor: 0.126 W copper + 0.03 W core assumed -> 0.98 W in the IC. FET conduction alone, typical at 25 C: 9 A2 x (0.557 x 95 + 0.443 x 66 mohm) = 0.74 W
        #   A part at the FETs' hot maxima (160 / 110 mohm) loses 0.50 W more, 1.48 W; figure 9-5 (125 C at 82 C ambient, 30 K/W, 12 V) means 1.43 W at 125 C
        heat("U201", 0.98, "TI efficiency curve between 8 and 12 V in, 3 A: 1.13 W with TI's inductor, less 0.15 W for that inductor. The die sits on the thermal pad: "
                           "4.3 K/W to it (RthJC(bot)); to the board as a whole 13.6 K/W", pads=["9"])
        heat("L201", 0.30, "30 mohm max DCR x 9 A2 = 0.27 W, plus 0.03 W core assumed (0.56 A ripple at 9 V in)")
        draw_as("buck", "U201", vin="VIN", sw="SW", fb="FB", div=["R201", "R202"], bst="BOOT", boot="C203",
                inductor="L201", cin=["C201", "C202"], cout=["C204", "C205", "C207", "C208"])

def output(vout, isense, vout_sns, vin_sns, ntc, out_en):
    """10 mohm shunt + INA180A2 (50 V/V: 1.5 V at 3 A), TPS22965 load switch with a slow start, screw terminal, dividers to the ADC."""
    with block("Output"):
        section("Current sense")
        v5s = declare(Net("5V_SW"), kind="power", current_a=3.0, max_v=5.5)       # after the shunt, into the switch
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
        # TPS22965 (TI SLVSBJ0F): one part for the P-FET, its driver and the RC of the first version, which had no real soft start (review, C3).
        # Rise time, eq. 1: SR = 0.38 x CT + 34 us/V; CT 4700 pF: 1820 us/V x 5.02 V = 9.1 ms (10 to 90 %; table 1 measured 8.2 ms at 5 V).
        # Inrush, eq. 2, C x 5.02 V / 9.1 ms = 549 V/s: C304 alone 0.01 A; with 470 uF outside 0.27 A; with 1000 uF 0.56 A.
        # What the buck has for it, weakest part: (valley limit 2.9 A + peak limit 3.85 A) / 2 = 3.37 A (SNVSAN3F eq. 1; over 3.18 A it lowers its
        # frequency), less 0.02 A for the 3V3 rail. Fastest ramp (table 1, CT -10 %): 680 V/s. Largest load capacitance: 500 uF with 3 A drawn during
        # the ramp; with no load 880 uF outside, because TI limits the buck's total output capacitance to 1000 uF (9.2.2.5), not the current (README).
        # No current limit: the buck's limit and hiccup remain. Its body diode still conducts from 5V_OUT to 5V_SW when off (GEN-002).
        u = part("pdtap", "TPS22965DSG", "U302", "TPS22965DSGR", "Package_SON:Texas_DSG0008A_WSON-8-1EP_2x2mm_P0.5mm_EP0.9x1.6mm",
                 LCSC="C122837", MPN="TPS22965DSGR")
        ct = Net("SW_CT")
        u["VIN"] += v5s; u["VBIAS"] += v5s; u["ON"] += out_en; u["VOUT"] += vout; u["GND"] += gnd; u["CT"] += ct
        C("C308", "4700p 50V", "0603", ct, gnd, serves="U302.CT", LCSC="C53987", MPN="0603B472K500NT",
          Notes="sets the output rise time, about 9 ms. The CT pin reaches 12 V; TI asks for 25 V or more (SLVSBJ0F 9.3.1)")
        C("C309", "1u 25V", "0603", v5s, gnd, serves="U302.VIN", LCSC="C15849", MPN="CL10A105KB8NNNC")
        R("R307", "100k", "0603", out_en, gnd, LCSC="C25803", MPN="0603WAF1003T5E")        # MCU pin floats at reset or when blank: stay off
        # the rise time and the inrush are checked in sim.json (windows "rise" and "inrush")
        heat("U302", 0.225, "25 mohm (maximum, -40 to 105 C, SLVSBJ0F 7.5) x 9 A2; 0.14 W with the typical 16 mohm")
        volts(12, ct)

        section("Output terminal")
        j = part("Connector", "Screw_Terminal_01x02", "J301", "5V OUT", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
                 LCSC="", MPN="MKDS 1,5/2-5,08")
        j[1] += vout; j[2] += gnd
        C("C304", "22u 25V", "1206", vout, gnd, serves="J301.1", LCSC="C12891", MPN="CL31A226KAHNNNE")
        dz = part("Device", "D_TVS", "D301", "SMAJ5.0A", "Diode_SMD:D_SMA", LCSC="C2925443", MPN="SMAJ5.0A")
        dz[1] += vout; dz[2] += gnd
        waive("clamp: D301 (SMAJ5.0A)", "OPEN: no 5 V TVS clamps below U302's 6 V absolute maximum. D301 takes the energy of a surge at the terminal; "
              "C304 and, through U302's body diode, the 5 V rail's capacitors slow it. An inductive or hot-plugged load is not covered")
        waive("standoff: D301 (SMAJ5.0A)", "the rail is 5.02 V nominal, 5.17 V at most with VFB and 1 % resistor tolerance, under the 6.4 V minimum breakdown; "
              "it costs leakage (up to 0.8 mA at 5.0 V), not a clamp. max_v 5.5 V is the declared ceiling, not a working voltage")

        section("Measurements to the MCU")
        R("R308", "10k", "0603", vout, vout_sns, LCSC="C25804", MPN="0603WAF1002T5E")
        R("R309", "10k", "0603", vout_sns, gnd, LCSC="C25804", MPN="0603WAF1002T5E")
        C("C305", "100n 50V", "0603", vout_sns, gnd, LCSC="C14663", MPN="CC0603KRX7R9BB104")
        R("R310", "100k", "0603", vbus, vin_sns, LCSC="C25803", MPN="0603WAF1003T5E")
        R("R311", "15k", "0603", vin_sns, gnd, LCSC="C22809", MPN="0603WAF1502T5E")
        C("C306", "100n 50V", "0603", vin_sns, gnd, LCSC="C14663", MPN="CC0603KRX7R9BB104")
        R("R312", "10k", "0603", v3v3, ntc, LCSC="C25804", MPN="0603WAF1002T5E")
        th = part("Device", "Thermistor_NTC", "TH301", "10k B3950", "Resistor_SMD:R_0603_1608Metric", LCSC="C279936", MPN="SDNT1608X103F3950FTF",
                  Notes="beside U201 on the ground pour that takes its heat. By the thermal model it reads about 10 K less than U201's thermal pad at 3 A (15 K with the worst part)")
        th[1] += ntc; th[2] += gnd
        C("C307", "100n 50V", "0603", ntc, gnd, LCSC="C14663", MPN="CC0603KRX7R9BB104")
        expect("VIN full scale", "21 * Rbot / (Rtop + Rbot)", 2.74, 0.03, "V", Rtop="R310", Rbot="R311")
        volts(5.5, sp, sn)
        volts(3.6, amp, isense, vin_sns, ntc, out_en); volts(2.8, vout_sns)

def mcu(isense, vout_sns, vin_sns, ntc, out_en, pd_ok_n):
    """AP2112K 3.3 V and STM32G030F6P6 with SWD header, I2C/UART header, four LEDs (two need no firmware) and a button."""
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
        C("C403", "4.7u 16V", "0603", v3v3, gnd, serves="U402.VDD", LCSC="C19666", MPN="CL10A475KO8NNNC")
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
        # Two LEDs that need no firmware: 3V3 present (also on a plain 5 V port), and PD contract made.
        ap, ad = Net("LED_PWR_A"), Net("LED_PD_A")
        R("R405", "1k", "0603", v3v3, ap, LCSC="C21190", MPN="0603WAF1001T5E")
        R("R406", "1k", "0603", v3v3, ad, LCSC="C21190", MPN="0603WAF1001T5E",
          Notes="with D404 about 0.7 mA (Vf 2.6 V assumed at this current), 1.3 mA at Vf 2.0 V; with R104 U101.PG sinks 1.0 to 1.6 mA. "
                "The pin's sink limit is UNVERIFIED: not found in the CH224 datasheet text")
        for ref, a, k_, col, lcsc in (("D403", ap, gnd, "yellow", "C89811"), ("D404", ad, pd_ok_n, "green", "C965804")):
            d = part("Device", "LED", ref, col, "LED_SMD:LED_0603_1608Metric", LCSC=lcsc, MPN=f"0603 {col} LED")
            d["A"] += a; d["K"] += k_
        s = part("Switch", "SW_Push", "SW401", "BTN", "Button_Switch_SMD:SW_SPST_B3U-1000P", LCSC="C231329", MPN="B3U-1000P",
                 Notes="without the locating boss: same pads as the B3U-1000P-B of the first version, no 0.8 mm peg hole")
        s[1] += btn; s[2] += gnd
        volts(3.6, nrst, swdio, swclk, sda, scl, tx, rx, led_g, led_r, btn, ag, ar, ap, ad)

isense, vout_sns, vin_sns, ntc, out_en, pd_ok_n = (Net(n) for n in ("ISENSE", "VOUT_SNS", "VIN_SNS", "NTC", "OUT_EN", "PD_OK_N"))
pd_input(pd_ok_n)
buck()
output(vout, isense, vout_sns, vin_sns, ntc, out_en)
mcu(isense, vout_sns, vin_sns, ntc, out_en, pd_ok_n)

def testpoints():
    """1 mm pads for the first power-up: each rail and signal the bring-up plan measures, and two grounds."""
    with block("Test points"):
        section("Test points")
        for ref, net in (("TP1", gnd), ("TP2", gnd), ("TP3", vbus), ("TP4", v5), ("TP5", vout), ("TP6", v3v3), ("TP7", pd_ok_n),
                         ("TP8", isense), ("TP9", out_en)):
            t = part("Connector", "TestPoint", ref, "TestPoint", "TestPoint:TestPoint_Pad_D1.0mm", LCSC="", MPN="",
                     Notes="bare copper pad, nothing to fit")
            t[1] += net

testpoints()

# The load switch is an IC in series with the output: name the pads that carry the 3 A, so that the copper planner and the loss score see them
CONSTRAINTS["copper"] = {"terminals": {"5V_SW": ["R301.2", "U302.1", "U302.2"], "5V_OUT": ["U302.7", "U302.8", "J301.1"]}}

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out")
    print(len(comps), "parts,", len(nets), "nets")

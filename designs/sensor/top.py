"""Sensor: mixed-signal precision load-cell board. 12-24 V industrial input with fuse, reverse-polarity diode and TVS,
a small buck to 5 V (LMR16006X, one hot loop), a low-noise LDO to a 3.3 V analog rail and a separate 3.3 V digital
rail, an ADS1220 24-bit delta-sigma ADC reading a 4-wire bridge ratiometrically (the reference pair senses the
excitation at the sensor connector pins), an STM32G030 on SPI, a half-duplex RS-485 port with termination and TVS.
Test-set board (2026-12-16): the hard part of the layout is quiet analog beside a switcher and digital, not power.
Built with the kernel in spikes/01-blocks-as-code/design. Datasheet facts are in limits/ with their source; numbers
not read from a datasheet page are marked UNVERIFIED there.
Part blocks: 1xx power input, 2xx 5 V buck, 3xx rails, 4xx analog front end, 5xx MCU, 6xx RS-485, TPn test points."""
import sys
from kernel import *

gnd, vin, v5, v3v3, avdd = Net("GND"), Net("VIN"), Net("5V0"), Net("3V3"), Net("AVDD")
volts(0, gnd)
# 12-24 V supply (26.4 V high line). Positive surges are clamped by D102 (SMBJ28A, 45.4 V at full pulse current,
# UNVERIFIED); a reversed supply is blocked by D101.
declare(vin, kind="power", current_a=0.1, max_v=46, normal_v=26.4)
declare(v5, kind="power", current_a=0.15, max_v=5.5)
declare(v3v3, kind="power", current_a=0.1, max_v=3.6)
declare(avdd, kind="power", current_a=0.02, max_v=3.6)

P100N = dict(LCSC="C14663", MPN="CC0603KRX7R9BB104")
P1U = dict(LCSC="C15849", MPN="CL10A105KB8NNNC")
P10K = dict(LCSC="C25804", MPN="0603WAF1002T5E")
P1K = dict(LCSC="C21190", MPN="0603WAF1001T5E")
P10R = dict(LCSC="C22859", MPN="0603WAF100JT5E")
C0G100N = dict(LCSC="C97946", MPN="GRM31C5C1H104JA01L", Notes="C0G/NP0: no voltage coefficient, no microphony at the ADC inputs")
C0G10N = dict(LCSC="C85973", MPN="GRM1885C1H103JA01D", Notes="C0G/NP0")

def power_input():
    """Supply terminal, resettable fuse, series Schottky against a reversed supply, TVS, ferrite and bulk capacitor."""
    with block("Power Input"):
        section("Supply terminal, fuse, reverse diode, clamp")
        raw, fused, prot = Net("VIN_RAW"), Net("VIN_F"), Net("VIN_P")
        for n in (raw, fused, prot): declare(n, kind="power", current_a=0.1, max_v=46, normal_v=26.4)
        j = part("Connector", "Screw_Terminal_01x02", "J101", "12-24V IN", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-2-3.5-H_1x02_P3.50mm_Horizontal",
                 LCSC="C3819527", MPN="1984617", Notes="Phoenix PT 1,5/ 2-3,5-H; through-hole: hand-solder")
        j[1] += raw; j[2] += gnd
        f = part("Device", "Polyfuse", "F101", "200mA 60V", "Fuse:Fuse_1812_4532Metric", LCSC="C20608683", MPN="1812L020/60GR",
                 Notes="hold 0.2 A, trip 0.4 A, 60 V (catalogue figures, UNVERIFIED against the maker's sheet); resettable; trips on a shorted board, not on the 0.03 A the board draws")
        f[1] += raw; f[2] += fused
        d = part("Device", "D_Schottky", "D101", "SS16", "Diode_SMD:D_SMA", LCSC="C408259", MPN="SS16",
                 Notes="series diode: a reversed supply sees 60 V of blocking; 0.45 V lost at 0.1 A")
        d["A"] += fused; d["K"] += prot
        t = part("Device", "D_TVS", "D102", "SMBJ28A", "Diode_SMD:D_SMB", LCSC="C178227", MPN="SMBJ28A",
                 Notes="unidirectional part drawn with the two-way symbol: cathode (pad 1) on VIN_P; behind D101, so it never sees a reversed supply")
        t[1] += prot; t[2] += gnd
        C("C101", "100n 50V", "0603", prot, gnd, serves="D102.1", **P100N)
        heat("D101", 0.05, "0.45 V at 0.1 A")

        section("Input filter")
        fb = part("Device", "FerriteBead", "FB101", "600R@100MHz 500mA", "Inductor_SMD:L_0805_2012Metric", LCSC="C1017", MPN="GZ2012D601TF",
                  Notes="keeps the buck's input ripple off the supply cable")
        fb[1] += prot; fb[2] += vin
        C("C102", "10u 50V", "1206", vin, gnd, serves="FB101.2", LCSC="C13585", MPN="CL31A106KBHNNNE")

def buck():
    """LMR16006X 0.7 MHz non-synchronous buck, VIN -> 5 V, 0.15 A used of 0.6 A, external Schottky."""
    with block("Buck 5V"):
        section("LMR16006X 5 V buck")
        u = part("Regulator_Switching", "LMR16006YQ", "U201", "LMR16006XDDCR", "Package_TO_SOT_SMD:SOT-23-6",
                 LCSC="C87080", MPN="LMR16006XDDCR", Notes="X = 0.7 MHz version (symbol of the Y-Q1 part, same pins); on time at 26.4 V in is 270 ns, the Y version's 90 ns would be at its minimum")
        sw = declare(Net("SW"), kind="switching", current_a=0.6, swing_v=26.4, edge_ns=5, max_v=46, normal_v=26.4)
        cb, fb = Net("BOOT"), Net("FB")
        u["VIN"] += vin; u["~{SHDN}"] += vin; u["GND"] += gnd; u["SW"] += sw; u["CB"] += cb; u["FB"] += fb
        C("C201", "2.2u 50V", "1206", vin, gnd, serves="U201.VIN", LCSC="C50254", MPN="CL31B225KBHNNNE")
        C("C202", "100n 50V", "0603", vin, gnd, serves="U201.VIN", **P100N)
        C("C203", "100n 50V", "0603", cb, sw, serves="U201.CB", **P100N)
        d = part("Device", "D_Schottky", "D201", "SS16", "Diode_SMD:D_SMA", LCSC="C408259", MPN="SS16")
        d["K"] += sw; d["A"] += gnd
        l = part("Device", "L", "L201", "22u", "Inductor_SMD:L_Changjiang_FNR4030S", LCSC="C167883", MPN="FNR4030S220MT",
                 Notes="ripple 0.26 A at 24 V in; shielded; saturation current to confirm (open item)")
        l[1] += sw; l[2] += v5
        R("R201", "56k", "0603", v5, fb, serves="U201.FB", LCSC="C23206", MPN="0603WAF5602T5E")
        R("R202", "10k", "0603", fb, gnd, serves="U201.FB", **P10K)
        C("C204", "22u 25V", "1206", v5, gnd, serves="L201.2", LCSC="C12891", MPN="CL31A226KAHNNNE")
        C("C205", "100n 50V", "0603", v5, gnd, serves="L201.2", **P100N)
        # power light: on whenever the buck runs, no firmware needed. On 5V0 and not on 3V3: about 0.5 mA whatever the green LED's drop
        pl = Net("PWR_LED"); volts(5.5, pl)
        R("R203", "4.7k", "0603", v5, pl, LCSC="C23162", MPN="0603WAF4701T5E")
        d = part("Device", "LED", "D202", "green", "LED_SMD:LED_0603_1608Metric", LCSC="C965804", MPN="XL-1608UGC-04", Notes="PWR")
        d["A"] += pl; d["K"] += gnd
        # input loop: C202/C201 -> VIN pin -> internal high-side switch -> SW -> D201 -> GND -> capacitor
        hot_loop("HL_BUCK", vin, gnd, ["U201.VIN", "U201.SW", "D201.K", "D201.A"], ["C202", "C201"])
        expect("5V0", "VFB * (1 + Rtop / Rbot)", 5.05, 0.03, "V", at="U201.FB", VFB="LMR16006.VFB", Rtop="R201", Rbot="R202")
        across(7, "C203"); volts(53, cb, normal=33); volts(1, fb)
        heat("U201", 0.08, "0.4 W out at about 80 % from 24 V, estimate")
        heat("D201", 0.03, "0.08 A average at 0.4 V, estimate")
        draw_as("buck", "U201", vin="VIN", sw="SW", fb="FB", div=["R201", "R202"], bst="CB", boot="C203",
                inductor="L201", cin=["C201", "C202"], cout=["C204", "C205"])

def rails():
    """Two 3.3 V rails from the 5 V bus: AVDD through a ferrite and a low-noise LDO, 3V3 (digital) from its own LDO."""
    with block("Rails"):
        section("Analog 3.3 V (AVDD)")
        v5a = declare(Net("5V0_A"), kind="power", current_a=0.02, max_v=5.5)
        fb = part("Device", "FerriteBead", "FB301", "600R@100MHz 500mA", "Inductor_SMD:L_0805_2012Metric", LCSC="C1017", MPN="GZ2012D601TF",
                  Notes="with C301: second-order filter for the buck's switching edges, which are above the LDO's bandwidth")
        fb[1] += v5; fb[2] += v5a
        C("C301", "10u 25V", "1206", v5a, gnd, serves="U301.IN", LCSC="C13585", MPN="CL31A106KBHNNNE")
        a = part("Regulator_Linear", "LP5907MFX-3.3", "U301", "LP5907MFX-3.3/NOPB", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C80670", MPN="LP5907MFX-3.3/NOPB")
        a["IN"] += v5a; a["EN"] += v5a; a["GND"] += gnd; a["OUT"] += avdd; a["NC"] += NC
        C("C302", "1u 25V", "0603", v5a, gnd, serves="U301.IN", **P1U)
        C("C303", "1u 25V", "0603", avdd, gnd, serves="U301.OUT", **P1U)
        heat("U301", 0.02, "1.7 V at 12 mA (bridge 9 mA, ADC, reference filter)")

        section("Digital 3.3 V")
        r = part("Regulator_Linear", "AP2112K-3.3", "U302", "AP2112K-3.3TRG1", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C51118", MPN="AP2112K-3.3TRG1")
        r["VIN"] += v5; r["EN"] += v5; r["GND"] += gnd; r["VOUT"] += v3v3; r["NC"] += NC
        C("C304", "1u 25V", "0603", v5, gnd, serves="U302.VIN", **P1U)
        C("C305", "1u 25V", "0603", v3v3, gnd, serves="U302.VOUT", **P1U)
        heat("U302", 0.12, "1.7 V at 70 mA (RS-485 driver into 54 ohm, MCU, LED)")
    return v5a

def afe(sclk, din, dout, cs, drdy):
    """ADS1220 with a 4-wire bridge: excitation from AVDD through 10 ohm in each leg, the reference pair taken at the
    connector's excitation pins (ratiometric, Kelvin), matched RC filters on the signal and reference pairs."""
    with block("Analog Front End"):
        section("Sensor connector and protection")
        exc_p, exc_n, sig_p, sig_n, shield = Net("EXC_P"), Net("EXC_N"), Net("SIG_P"), Net("SIG_N"), Net("SHIELD")
        j = part("Connector", "Screw_Terminal_01x05", "J401", "LOAD CELL", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-5-3.5-H_1x05_P3.50mm_Horizontal",
                 LCSC="C3818418", MPN="1984646", Notes="Phoenix PT 1,5/ 5-3,5-H; 1 SHIELD, 2 EXC-, 3 EXC+, 4 SIG-, 5 SIG+; through-hole: hand-solder")
        j[1] += shield; j[2] += exc_n; j[3] += exc_p; j[4] += sig_n; j[5] += sig_p     # the order the ADC pins leave its package: no pair crosses another
        # 1206 0.75 W (Vishay CRCW-HP): a shorted excitation puts 3.3 V / 20 ohm = 165 mA through both, 0.27 W each (an 0603 is 0.1 W)
        P10R_HP = dict(LCSC="C511457", MPN="CRCW120610R0FKEAHP")
        R("R401", "10R", "1206", avdd, exc_p, **P10R_HP, Notes="limits the current into a shorted cable; its drop is outside the measurement (reference sensed behind it); 0.27 W into a short, rated 0.75 W")
        R("R402", "10R", "1206", exc_n, gnd, **P10R_HP)
        C("C401", "100n 50V", "0603", exc_p, gnd, **P100N)
        C("C402", "100n 50V", "0603", exc_n, gnd, **P100N)
        t = part("Device", "D_TVS", "D401", "PESD5V0S1BA", "Diode_SMD:D_SOD-323", LCSC="C19224", MPN="PESD5V0S1BA,115",
                 Notes="ESD clamp on the excitation line; also takes what D402 / D403 steer into AVDD")
        t[1] += exc_p; t[2] += gnd
        # one BAV199 (SOT-23) per line. The BAV199DW (two pairs in SOT-363) of the first version is end of life (Diodes Inc.
        # PCN-2584, 2022) and sold out at JLC. Pins: 1 anode (GND), 2 cathode (AVDD), 3 the middle (the line); NXP / Nexperia BAV199 sheet.
        # KiCad has no BAV199 symbol; BAV99 is the same pinout (its drawing is right, its pin names are not).
        for ref, line in (("D402", sig_p), ("D403", sig_n)):
            k = part("Diode", "BAV99", ref, "BAV199", "Package_TO_SOT_SMD:SOT-23", LCSC="C40919", MPN="BAV199,215",
                     Notes="low-leakage (5 nA max) clamp of a signal line to AVDD and GND; an ordinary TVS array leaks enough through the bridge resistance to show as offset drift")
            k[1] += gnd; k[2] += avdd; k[3] += line
        C("C403", "1n 2kV", "1206", shield, gnd, LCSC="C9196", MPN="1206B102K202NT", Notes="shield to ground at RF only")
        R("R403", "1M", "0603", shield, gnd, LCSC="C22935", MPN="0603WAF1004T5E", Notes="bleeds static off the cable shield")
        volts(3.6, exc_p, sig_p, sig_n); volts(0.2, exc_n); volts(60, shield)

        section("Reference and signal filters")
        refp, refn, ainp, ainn = Net("REFP"), Net("REFN"), Net("AIN_P"), Net("AIN_N")
        R("R404", "1k", "0603", exc_p, refp, **P1K, Notes="tap EXC_P at the connector pin (Kelvin), not at R401")
        R("R405", "1k", "0603", exc_n, refn, **P1K, Notes="tap EXC_N at the connector pin (Kelvin), not at R402")
        C("C404", "100n 50V C0G", "1206", refp, refn, serves="U401.REFP0", **C0G100N)
        C("C405", "10n 50V C0G", "0603", refp, gnd, serves="U401.REFP0", **C0G10N)
        C("C406", "10n 50V C0G", "0603", refn, gnd, serves="U401.REFN0", **C0G10N)
        R("R406", "1k", "0603", sig_p, ainp, **P1K)
        R("R407", "1k", "0603", sig_n, ainn, **P1K)
        C("C407", "100n 50V C0G", "1206", ainp, ainn, serves="U401.AIN0/REFP1", **C0G100N)
        C("C408", "10n 50V C0G", "0603", ainp, gnd, serves="U401.AIN0/REFP1", **C0G10N)
        C("C409", "10n 50V C0G", "0603", ainn, gnd, serves="U401.AIN1", **C0G10N)
        for n in (exc_p, exc_n, sig_p, sig_n, refp, refn, ainp, ainn): declare(n, kind="sensitive")
        # the "resistor" of this Kelvin pair is the bridge behind J401: REFP / REFN sense it at J401 pins 3 and 2
        kelvin("EXC", "J401", refp, refn)
        across(3.6, "C404", "C407")
        volts(3.6, refp, ainp, ainn); volts(0.2, refn)

        section("ADS1220")
        u = part("Analog_ADC", "ADS1220xPW", "U401", "ADS1220IPWR", "Package_SO:TSSOP-16_4.4x5mm_P0.65mm", LCSC="C48263", MPN="ADS1220IPWR")
        sclk_a, din_a, dout_a = Net("ADC_SCLK"), Net("ADC_DIN"), Net("ADC_DOUT")
        u["AVDD"] += avdd; u["AVSS"] += gnd; u["DVDD"] += v3v3; u["DGND"] += gnd; u["CLK"] += gnd     # CLK low: internal oscillator
        u["AIN0/REFP1"] += ainp; u["AIN1"] += ainn; u["REFP0"] += refp; u["REFN0"] += refn
        u["AIN2", "AIN3/REFN1"] += NC
        u["SCLK"] += sclk_a; u["DIN"] += din_a; u["DOUT/~{DRDY}"] += dout_a; u["~{CS}"] += cs; u["~{DRDY}"] += drdy
        C("C410", "100n 50V", "0603", avdd, gnd, serves="U401.AVDD", **P100N)
        C("C411", "1u 25V", "0603", avdd, gnd, serves="U401.AVDD", **P1U)
        C("C412", "100n 50V", "0603", v3v3, gnd, serves="U401.DVDD", **P100N)
        P47 = dict(LCSC="C23182", MPN="0603WAF470JT5E", Notes="slows the SPI edge at the ADC")
        R("R408", "47R", "0603", sclk, sclk_a, serves="U401.SCLK", **P47)
        R("R409", "47R", "0603", din, din_a, serves="U401.DIN", **P47)
        R("R410", "47R", "0603", dout_a, dout, serves="U401.DOUT/~{DRDY}", **P47)
        R("R411", "10k", "0603", v3v3, cs, serves="U401.~{CS}", **P10K, Notes="ADC deselected while the MCU is in reset")
        volts(3.6, sclk_a, din_a, dout_a, sclk, din, dout, cs, drdy)
        # the SPI lines are this board's second aggressor: 3.3 V edges that run to within 3 mm of inputs resolved to
        # 0.1 uV. Declared as switching nets so the coupling solve takes them as a source (no current: not power).
        for n in (sclk, din, dout, sclk_a, din_a, dout_a): declare(n, kind="switching", swing_v=3.3, edge_ns=5)
        waive("ground: supply pin U401.4", "DGND is the ADC's digital ground pin; the gate knows GND, PGND, AGND, VSS by name only")
        waive("ground: supply pin U401.5", "AVSS is the ADC's analog ground pin (single-supply use: AVSS = GND)")

def mcu(sclk, din, dout, cs, drdy, tx, rx, de):
    """STM32G030F6P6: SPI1 to the ADC, USART2 with hardware driver-enable to the RS-485 transceiver, SWD, status LED."""
    with block("MCU"):
        section("STM32G030F6P6")
        u = part("MCU_ST_STM32G0", "STM32G030F6Px", "U501", "STM32G030F6P6", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", LCSC="C724040", MPN="STM32G030F6P6")
        nrst, swdio, swclk, led = Net("NRST"), Net("SWDIO"), Net("SWCLK"), Net("LED")
        u["VDD"] += v3v3; u["VSS"] += gnd; u["NRST"] += nrst
        u["PA5"] += sclk; u["PA6"] += dout; u["PA7"] += din; u["PA4"] += cs       # SPI1 SCK, MISO, MOSI (AF0, UNVERIFIED), CS by GPIO
        u["PA0"] += drdy                                                         # EXTI0, falling edge = conversion ready
        u["PA2"] += tx; u["PA3"] += rx; u["PA1"] += de                           # USART2 TX, RX, RTS_DE (AF1, UNVERIFIED)
        u[15] += led                                                             # PA8
        u["PA13"] += swdio; u[19] += swclk
        u[1] += NC; u[2] += NC; u["PC15"] += NC; u[16] += NC; u[17] += NC; u[20] += NC
        C("C501", "4.7u 16V", "0603", v3v3, gnd, serves="U501.VDD", LCSC="C19666", MPN="CL10A475KO8NNNC")
        C("C502", "100n 50V", "0603", v3v3, gnd, serves="U501.VDD", **P100N)
        C("C503", "100n 50V", "0603", nrst, gnd, serves="U501.NRST", **P100N)

        section("SWD, LED")
        s = part("Connector_Generic", "Conn_01x05", "J501", "SWD", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical",
                 LCSC="C492404", MPN="PZ254V-11-05P")
        s[1] += v3v3; s[2] += swclk; s[3] += gnd; s[4] += swdio; s[5] += nrst
        la = Net("LED_A")
        R("R501", "1k", "0603", led, la, **P1K)
        d = part("Device", "LED", "D501", "green", "LED_SMD:LED_0603_1608Metric", LCSC="C965804", MPN="XL-1608UGC-04")
        d["A"] += la; d["K"] += gnd
        volts(3.6, nrst, swdio, swclk, led, la)

def rs485(tx, rx, de):
    """SP3485 half-duplex transceiver, 10 ohm in each bus line, SM712 clamp at the connector, 120 ohm termination by
    solder jumper."""
    with block("RS-485"):
        section("Transceiver")
        t = part("Interface_UART", "SP3485EN", "U601", "SP3485EN-L/TR", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", LCSC="C8963", MPN="SP3485EN-L/TR")
        a, b, bus_a, bus_b, term = Net("RS485_A"), Net("RS485_B"), Net("BUS_A"), Net("BUS_B"), Net("BUS_TERM")
        t["DI"] += tx; t["RO"] += rx; t["DE"] += de; t["~{RE}"] += de; t["VCC"] += v3v3; t["GND"] += gnd
        t["A"] += a; t["B"] += b
        C("C601", "100n 50V", "0603", v3v3, gnd, serves="U601.VCC", **P100N)
        R("R601", "10k", "0603", de, gnd, serves="U601.DE", **P10K, Notes="receive (driver off) while the MCU is in reset")
        R("R602", "10k", "0603", v3v3, rx, serves="U601.RO", **P10K, Notes="RX idles high while the receiver is disabled (transmitting)")

        section("Bus protection, termination, connector")
        R("R603", "10R", "0805", a, bus_a, LCSC="C17415", MPN="0805W8F100JT5E", Notes="limits the current into the transceiver while D601 clamps")
        R("R604", "10R", "0805", b, bus_b, LCSC="C17415", MPN="0805W8F100JT5E")
        tv = part("Device", "D_TVS_Dual_AAC", "D601", "SM712", "Package_TO_SOT_SMD:SOT-23", LCSC="C12067", MPN="SM712.TCT",
                  Notes="asymmetric RS-485 clamp (-7 V / +12 V working)")
        tv[1] += bus_a; tv[2] += bus_b; tv[3] += gnd
        R("R605", "120R", "0805", bus_a, term, LCSC="C17437", MPN="0805W8F1200T5E")
        jp = part("Jumper", "SolderJumper_2_Open", "JP601", "TERM", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
                  LCSC="", MPN="solder jumper", Notes="bridge to terminate the bus on this board (last node only)")
        jp[1] += term; jp[2] += bus_b
        k = part("Connector", "Screw_Terminal_01x03", "J601", "RS-485", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-3-3.5-H_1x03_P3.50mm_Horizontal",
                 LCSC="C3816291", MPN="1984620", Notes="Phoenix PT 1,5/ 3-3,5-H; A, B, GND; through-hole: hand-solder")
        k[1] += bus_a; k[2] += bus_b; k[3] += gnd
        volts(12, a, b, bus_a, bus_b, term); volts(3.6, tx, rx, de)

def test_points(v5a, tx, rx, de, drdy, cs):
    """Probe pads for what the bring-up plan measures (2026-12-27, after the design review). None on FB, SW, REFP / REFN or the
    signal pairs on purpose: a pad there is an antenna or a load; the plan probes those at a part."""
    with block("Test Points"):
        section("Rails, ground, digital")
        for k, net in enumerate((vin, v5, v5a, avdd, v3v3, gnd, gnd, gnd, de, tx, rx, drdy, cs), 1):
            t = part("Connector", "TestPoint", f"TP{k}", net.name, "TestPoint:TestPoint_Pad_D1.0mm", Notes="bare pad, not a part")
            t[1] += net

sclk, din, dout, cs, drdy, tx, rx, de = (Net(n) for n in ("SPI_SCLK", "SPI_MOSI", "SPI_MISO", "ADC_CS", "ADC_DRDY", "RS485_TX", "RS485_RX", "RS485_DE"))
power_input()
buck()
v5a = rails()
afe(sclk, din, dout, cs, drdy)
mcu(sclk, din, dout, cs, drdy, tx, rx, de)
rs485(tx, rx, de)
test_points(v5a, tx, rx, de, drdy, cs)

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out")
    print(len(comps), "parts,", len(nets), "nets")

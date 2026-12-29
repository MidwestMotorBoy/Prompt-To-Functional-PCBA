"""H-Bridge: 12-24 V brushed DC motor controller, 10 A continuous, discrete H-bridge (DRV8701P + four 60 V N-FETs),
low-side shunt read by the driver's amplifier, 3.3 V buck from the motor supply, STM32G0B1 with CAN, encoder input.
Third board through the flow (2026-12-15). Built with the kernel in spikes/01-blocks-as-code/design.
Datasheet facts are in limits/ with their source; numbers not read from a datasheet page are marked UNVERIFIED there.
Changed 2026-12-27 after the design review (docs/design-reviews/2026-12-27, table in README.md).
Part blocks: 1xx power input, 2xx H-bridge, 3xx 3.3 V buck, 4xx MCU, CAN and I/O."""
import sys
from kernel import *

gnd, vin, vm, v3v3 = Net("GND"), Net("VIN"), Net("VM"), Net("3V3")
volts(0, gnd)
# 12-24 V supply (24 V high line = D101's working voltage; above it the TVS leaks); transients clamped by D101 at 38.9 V (SMBJ24CA clamping voltage at full pulse, maker table)
declare(vin, kind="power", current_a=10.0, max_v=39, normal_v=24)
declare(vm, kind="power", current_a=10.0, max_v=39, normal_v=24)
declare(v3v3, kind="power", current_a=0.15, max_v=3.6)

def power_input(vm_sns):
    """Supply terminal, bidirectional TVS, P-FET reverse-polarity switch, bulk capacitors, VM divider to the ADC."""
    with block("Power Input"):
        section("Supply terminal and clamp")
        j = part("Connector", "Screw_Terminal_01x02", "J101", "12-24V IN", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-2-5.08_1x02_P5.08mm_Horizontal",
                 LCSC="C89120", MPN="1711725", Notes="Phoenix MKDS 3/ 2-5,08, through-hole: hand-solder or consign; 24 A rated block")
        j[1] += vin; j[2] += gnd
        d = part("Device", "D_TVS", "D101", "SMBJ24CA", "Diode_SMD:D_SMB", LCSC="C353372", MPN="SMBJ24CA")
        d[1] += vin; d[2] += gnd
        C("C101", "100n 50V", "0603", vin, gnd, serves="J101.1", LCSC="C14663", MPN="CC0603KRX7R9BB104")

        section("Reverse-polarity switch")
        q = part("Transistor_FET", "SQJ409EP", "Q101", "SQJ409EP", "Package_SO:PowerPAK_SO-8L_Single",
                 LCSC="C727776", MPN="SQJ409EP-T1_GE3",
                 Notes="P-FET, drain to the input, source to VM: the body diode feeds VM until the gate pulls on; blocks a reversed supply")
        g = Net("RP_GATE")
        q["D"] += vin; q["S"] += vm; q["G"] += g
        z = part("Device", "D_Zener", "D102", "15V", "Diode_SMD:D_SOD-123", LCSC="C2126", MPN="MMSZ5245B")
        z["K"] += vm; z["A"] += g                       # clamps VGS at -15 V above 15 V supply
        R("R101", "47k", "0603", g, gnd, LCSC="C25819", MPN="0603WAF4702T5E")
        across(16, "Q101.G")
        heat("Q101", 0.7, "7 mohm (KiCad library description) at 10 A")

        section("Bulk capacitors")
        # The bridge takes a 0 to 10 A square wave from VM: 5.0 A rms of ripple at 50 % duty. Panasonic EEH-ZS hybrid, 10 x 16.5 mm:
        # 3.7 A rms at 100 kHz, 125 C each, x 0.60 at 20 kHz = 2.2 A; four carry 8.9 A at 20 kHz. Numbers and split: ripple.py.
        for ref in ("C102", "C103", "C105", "C106"):
            C(ref, "220u 50V", "Capacitor_SMD:CP_Elec_10x14.3", vm, gnd, lib=("Device", "C_Polarized"), LCSC="C385885", MPN="EEHZS1H221P",
              Notes="polymer hybrid, 16.5 mm tall; KiCad's 10 x 14.3 footprint has the same body and leads. Low-ESR part: do not swap for a plain electrolytic")
            heat(ref, 0.05, "worst split of 5 A rms (ripple.py), 13 mohm x 2 for ESR at 20 kHz, estimate")

        section("Supply measurement")
        R("R102", "100k", "0603", vm, vm_sns, LCSC="C25803", MPN="0603WAF1003T5E")
        R("R103", "7.5k", "0603", vm_sns, gnd, LCSC="C23234", MPN="0603WAF7501T5E")
        C("C104", "100n 50V", "0603", vm_sns, gnd, LCSC="C14663", MPN="CC0603KRX7R9BB104")
        expect("VM full scale", "39 * Rbot / (Rtop + Rbot)", 2.72, 0.05, "V", Rtop="R102", Rbot="R103")
        volts(39, g); volts(2.8, vm_sns)

def hbridge(in1, in2, nsleep, nfault, snsout, vref, isense):
    """DRV8701P full-bridge gate driver (two PWM inputs: drive, brake and coast), four CSD18540Q5B, 3 mohm low-side shunt read by the driver's amplifier (20 V/V)."""
    with block("H-Bridge"):
        section("DRV8701P gate driver")
        u = part("hbridge", "DRV8701P", "U201", "DRV8701PRGER", "Package_DFN_QFN:VQFN-24-1EP_4x4mm_P0.5mm_EP2.45x2.45mm",
                 LCSC="C114178", MPN="DRV8701PRGER")
        vcp, cph, cpl, avdd, dvdd, idrive = Net("VCP"), Net("CPH"), Net("CPL"), Net("AVDD"), Net("DVDD"), Net("IDRIVE")
        gh1, gl1, gh2, gl2 = Net("GH1"), Net("GL1"), Net("GH2"), Net("GL2")
        sp, sn, so = Net("SNS_P"), Net("SNS_N"), Net("SO")
        mot_a = declare(Net("MOT_A"), kind="switching", current_a=10.0, swing_v=39, edge_ns=60, max_v=39)
        mot_b = declare(Net("MOT_B"), kind="switching", current_a=10.0, swing_v=39, edge_ns=60, max_v=39)
        ls = declare(Net("LS_SRC"), kind="power", current_a=10.0, max_v=0.5)
        u["VM"] += vm; u["GND"] += gnd; u["VCP"] += vcp; u["CPH"] += cph; u["CPL"] += cpl
        u["AVDD"] += avdd; u["DVDD"] += dvdd; u["IDRIVE"] += idrive; u["VREF"] += vref
        u["~{SLEEP}"] += nsleep; u["IN1"] += in1; u["IN2"] += in2; u["~{FAULT}"] += nfault; u["SNSOUT"] += snsout; u["SO"] += so
        u["GH1"] += gh1; u["SH1"] += mot_a; u["GL1"] += gl1; u["GH2"] += gh2; u["SH2"] += mot_b; u["GL2"] += gl2
        u["SP"] += sp; u["SN"] += sn
        tp = dict(MOT_A=mot_a, MOT_B=mot_b, SO=so, AVDD=avdd, DVDD=dvdd)
        C("C201", "100n 50V", "0603", vm, gnd, serves="U201.VM", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        C("C202", "10u 50V", "1206", vm, gnd, serves="U201.VM", LCSC="C13585", MPN="CL31A106KBHNNNE")
        C("C203", "1u 25V", "0603", vm, vcp, serves="U201.VCP", LCSC="C15849", MPN="CL10A105KB8NNNC",
          Notes="charge-pump storage, VM to VCP (datasheet pin table: 1 uF)")
        C("C204", "100n 50V", "0603", cph, cpl, serves="U201.CPH", LCSC="C14663", MPN="CC0603KRX7R9BB104",
          Notes="charge-pump flying capacitor, rated for VM")
        C("C205", "1u 25V", "0603", avdd, gnd, serves="U201.AVDD", LCSC="C15849", MPN="CL10A105KB8NNNC")
        C("C206", "1u 25V", "0603", dvdd, gnd, serves="U201.DVDD", LCSC="C15849", MPN="CL10A105KB8NNNC")
        R("R201", "1M", "0603", idrive, gnd, serves="U201.IDRIVE", LCSC="C22935", MPN="0603WAF1004T5E",
          Notes="over 500k to GND: 100 mA source / 200 mA sink gate current (DRV8701 datasheet SLVSCX5B section 6.5)")
        R("R202", "100k", "0603", vref, gnd, serves="U201.VREF", LCSC="C25803", MPN="0603WAF1003T5E",
          Notes="VREF held low (no chopping current, bridge effectively off) until the MCU's DAC drives it")
        C("C207", "10n 50V", "0603", vref, gnd, serves="U201.VREF", LCSC="C57112", MPN="0603B103K500NT")
        R("R203", "10k", "0603", v3v3, nfault, serves="U201.~{FAULT}", LCSC="C25804", MPN="0603WAF1002T5E")
        R("R204", "10k", "0603", v3v3, snsout, serves="U201.SNSOUT", LCSC="C25804", MPN="0603WAF1002T5E")
        across(12, "C203"); across(39, "C204")
        volts(51, vcp, cph, gh1, gh2); volts(39, cpl); volts(5.2, avdd, idrive, so); volts(3.5, dvdd)
        volts(11, gl1, gl2)

        section("Current sense")
        rs = R("R207", "3m 1%", "Resistor_SMD:R_2512_6332Metric", ls, gnd, LCSC="C500615", MPN="LR2512D-2W-3mR-1%")
        R("R208", "10R", "0603", ls, sp, LCSC="C22859", MPN="0603WAF100JT5E")
        R("R209", "10R", "0603", gnd, sn, LCSC="C22859", MPN="0603WAF100JT5E")
        C("C209", "1n 50V", "0603", sp, sn, serves="U201.SP", LCSC="C1588", MPN="CL10B102KB8NNNC")
        kelvin("RSNS", "R207", sp, sn)
        across(0.5, "C209")
        R("R205", "1.5k", "0603", so, isense, LCSC="C22843", MPN="0603WAF1501T5E")
        R("R206", "3.3k", "0603", isense, gnd, LCSC="C22978", MPN="0603WAF3301T5E")
        C("C208", "470p 50V", "0603", isense, gnd, LCSC="C22396", MPN="CL10B471KB8NNNC",
          Notes="0.48 us with R205 || R206: settles inside a 3 us on-time; firmware samples the ADC near the end of the on-time (TIM1 trigger)")
        expect("ISENSE time constant (us)", "Rtop * Rbot / (Rtop + Rbot) * 470e-12 * 1e6", 0.485, 0.05, "us", Rtop="R205", Rbot="R206")
        expect("ISENSE ceiling", "5.2 * Rbot / (Rtop + Rbot)", 3.575, 0.03, "V", Rtop="R205", Rbot="R206")
        heat("R207", 0.3, "3 mohm at 10 A")
        volts(0.5, sp); volts(0.1, sn); volts(3.6, isense)

        section("Half bridge A")
        gha, gla = Net("G_HS1"), Net("G_LS1")
        for ref, d_, s_, g_, gd in (("Q201", vm, mot_a, gha, gh1), ("Q202", mot_a, ls, gla, gl1)):
            q = part("Transistor_FET", "CSD18540Q5B", ref, "CSD18540Q5B", "Package_TO_SOT_SMD:TDSON-8-1", LCSC="C86513", MPN="CSD18540Q5B")
            q["D"] += d_; q["S"] += s_; q["G"] += g_
        R("R210", "4.7R", "0603", gh1, gha, serves="Q201.G", LCSC="C23164", MPN="0603WAF470KT5E")
        R("R211", "4.7R", "0603", gl1, gla, serves="Q202.G", LCSC="C23164", MPN="0603WAF470KT5E")
        C("C210", "10u 50V", "1206", vm, gnd, serves="Q201.D", LCSC="C13585", MPN="CL31A106KBHNNNE")
        C("C211", "100n 50V", "0603", vm, gnd, serves="Q201.D", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        # the input loop of half bridge A, as the path the current takes: C211/C210 -> Q201 drain to source -> MOT_A -> Q202
        # drain to source -> LS_SRC -> R207 -> GND -> capacitor
        hot_loop("HL_HB_A", vm, gnd, ["Q201.D", "Q201.S", "Q202.D", "Q202.S", "R207.1", "R207.2"], ["C211", "C210"])
        volts(51, gha); volts(11, gla)
        across(12, "Q201.G")

        section("Half bridge B")
        ghb, glb = Net("G_HS2"), Net("G_LS2")
        for ref, d_, s_, g_ in (("Q203", vm, mot_b, ghb), ("Q204", mot_b, ls, glb)):
            q = part("Transistor_FET", "CSD18540Q5B", ref, "CSD18540Q5B", "Package_TO_SOT_SMD:TDSON-8-1", LCSC="C86513", MPN="CSD18540Q5B")
            q["D"] += d_; q["S"] += s_; q["G"] += g_
        R("R212", "4.7R", "0603", gh2, ghb, serves="Q203.G", LCSC="C23164", MPN="0603WAF470KT5E")
        R("R213", "4.7R", "0603", gl2, glb, serves="Q204.G", LCSC="C23164", MPN="0603WAF470KT5E")
        C("C212", "10u 50V", "1206", vm, gnd, serves="Q203.D", LCSC="C13585", MPN="CL31A106KBHNNNE")
        C("C213", "100n 50V", "0603", vm, gnd, serves="Q203.D", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        hot_loop("HL_HB_B", vm, gnd, ["Q203.D", "Q203.S", "Q204.D", "Q204.S", "R207.1", "R207.2"], ["C213", "C212"])
        volts(51, ghb); volts(11, glb)
        across(12, "Q203.G")
        for q in ("Q201", "Q202", "Q203", "Q204"):
            heat(q, 0.35, "2.2 mohm (KiCad library description) at 10 A, hot, plus switching at 20 kHz, estimate")

        section("Motor terminal")
        j = part("Connector", "Screw_Terminal_01x02", "J201", "MOTOR", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-2-5.08_1x02_P5.08mm_Horizontal",
                 LCSC="C89120", MPN="1711725", Notes="Phoenix MKDS 3/ 2-5,08, through-hole: hand-solder or consign")
        j[1] += mot_a; j[2] += mot_b
        volts(3.6, in1, in2, nsleep, nfault, snsout, vref)
    return tp

def buck():
    """LMR16006X 0.7 MHz non-synchronous buck, VM -> 3.3 V, 0.6 A, external Schottky.
    X, not Y (2026-12-26): at 2.1 MHz, 3.3 V from 24-39 V needs a 45-73 ns on-time, under the part's 80 ns typical
    minimum, so the Y version skips pulses there. At 0.7 MHz the on-time is 134 ns at 39 V and 220 ns at 24 V."""
    with block("Buck 3V3"):
        section("LMR16006 3.3 V buck")
        u = part("Regulator_Switching", "LMR16006YQ", "U301", "LMR16006XDDCR", "Package_TO_SOT_SMD:SOT-23-6",
                 LCSC="C87080", MPN="LMR16006XDDCR", Notes="X = 0.7 MHz version (symbol of the Y-Q1 part, same pins); the Y version's minimum on-time is above what 3.3 V from 24-39 V needs")
        sw = declare(Net("SW_3V3"), kind="switching", current_a=0.6, swing_v=39, edge_ns=5, max_v=39)
        cb, fb = Net("CB_3V3"), Net("FB_3V3")
        u["VIN"] += vm; u["~{SHDN}"] += vm; u["GND"] += gnd; u["SW"] += sw; u["CB"] += cb; u["FB"] += fb
        C("C301", "2.2u 50V", "1206", vm, gnd, serves="U301.VIN", LCSC="C50254", MPN="CL31B225KBHNNNE")
        C("C302", "100n 50V", "0603", vm, gnd, serves="U301.VIN", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        C("C303", "100n 50V", "0603", cb, sw, serves="U301.CB", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        d = part("Device", "D_Schottky", "D301", "SS16", "Diode_SMD:D_SMA", LCSC="C408259", MPN="SS16")
        d["K"] += sw; d["A"] += gnd
        l = part("Device", "L", "L301", "22u", "Inductor_SMD:L_Changjiang_FNR4030S", LCSC="C167883", MPN="FNR4030S220MT")
        # 22 uH for 0.7 MHz: ripple about 0.22 A at 39 V in; 1.2 A saturation
        l[1] += sw; l[2] += v3v3
        R("R301", "33k", "0603", v3v3, fb, serves="U301.FB", LCSC="C4216", MPN="0603WAF3302T5E")
        R("R302", "10k", "0603", fb, gnd, serves="U301.FB", LCSC="C25804", MPN="0603WAF1002T5E")
        C("C304", "22u 25V", "1206", v3v3, gnd, serves="L301.2", LCSC="C12891", MPN="CL31A226KAHNNNE")
        C("C305", "100n 50V", "0603", v3v3, gnd, serves="L301.2", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        # input loop: C302/C301 -> VIN pin -> internal high-side switch -> SW -> D301 -> GND -> capacitor
        hot_loop("HL_BUCK", vm, gnd, ["U301.VIN", "U301.SW", "D301.K", "D301.A"], ["C302", "C301"])
        expect("3V3", "VFB * (1 + Rtop / Rbot)", 3.29, 0.03, "V", at="U301.FB", VFB="LMR16006.VFB", Rtop="R301", Rbot="R302")
        across(7, "C303"); volts(46, cb); volts(1, fb)
        heat("U301", 0.15, "0.5 W out at about 75 % from 24 V, estimate")
        heat("D301", 0.1, "0.15 A average at 0.5 V, estimate")
        draw_as("buck", "U301", vin="VIN", sw="SW", fb="FB", div=["R301", "R302"], bst="CB", boot="C303",
                inductor="L301", cin=["C301", "C302"], cout=["C304", "C305"])

def testpoints(**n):
    """Probe pads for the bring-up plan: copper only, no part to buy. TP1 is a plated hole for a ground clip or wire loop."""
    with block("Test Points"):
        section("Test points")
        k = [("TP1", "GND", "TestPoint_THTPad_D2.0mm_Drill1.0mm"), ("TP2", "GND", ""), ("TP3", "GND", ""), ("TP4", "GND", ""), ("TP5", "VM", ""),
             ("TP6", "3V3", ""), ("TP7", "MOT_A", ""), ("TP8", "MOT_B", ""), ("TP9", "IN1_PWM", ""), ("TP10", "IN2_PWM", ""), ("TP11", "NSLEEP", ""),
             ("TP12", "VREF", ""), ("TP13", "SO", ""), ("TP14", "ISENSE", ""), ("TP15", "NFAULT", ""), ("TP16", "AVDD", ""),
             ("TP17", "DVDD", ""), ("TP18", "SNSOUT", "")]
        for ref, net, fp in k:
            part("Connector", "TestPoint", ref, net, "TestPoint:" + (fp or "TestPoint_Pad_D1.0mm"), LCSC="", MPN="", Notes="bare copper pad, not a part")[1] += n[net.replace("3V3", "V3")]

def mcu(in1, in2, nsleep, nfault, snsout, vref, isense, vm_sns):
    """STM32G0B1KBT6 (FDCAN) with an 8 MHz oscillator, SN65HVD233 CAN transceiver with two connectors and a termination jumper, encoder
    input with filters, SWD header, power and fault LEDs."""
    with block("MCU"):
        section("STM32G0B1KBT6")
        u = part("MCU_ST_STM32G0", "STM32G0B1KBTx", "U401", "STM32G0B1KBT6", "Package_QFP:LQFP-32_7x7mm_P0.8mm",
                 LCSC="C5270165", MPN="STM32G0B1KBT6")
        nrst, swdio, swclk = Net("NRST"), Net("SWDIO"), Net("SWCLK")
        can_tx, can_rx, led_f = Net("CAN_TX"), Net("CAN_RX"), Net("LED_FAULT")
        enc_a, enc_b, enc_i = Net("ENC_A"), Net("ENC_B"), Net("ENC_I")
        u["VDD"] += v3v3; u["VSS"] += gnd; u["PF2"] += nrst                  # pin 6: PF2-NRST
        u["PA0"] += isense; u["PA1"] += vm_sns                               # ADC1 IN0, IN1
        dac, osc = Net("VREF_DAC"), declare(Net("OSC_8M"), kind="switching", swing_v=3.3, edge_ns=5, max_v=3.6)
        u["PA4"] += dac                                                      # DAC1 OUT1 -> R214 -> driver VREF (current limit)
        u["PA8"] += in2                                                      # TIM1_CH1 PWM -> IN2
        u["PB1"] += in1                                                      # TIM1_CH3N PWM -> IN1 (not TIM3_CH4: TIM3 counts the encoder)
        u["PC14"] += osc                                                     # OSC_IN on the 32-pin package, HSE bypass
        u["PB2"] += nsleep; u["PA5"] += nfault; u["PA15"] += snsout
        u["PA6"] += enc_a; u["PA7"] += enc_b; u["PB0"] += enc_i              # TIM3 CH1/CH2 encoder mode, index on EXTI
        u["PA9/PA11"] += can_rx; u["PA10/PA12"] += can_tx                    # PA11/PA12 FDCAN1 RX/TX (AF3, DS13560 table 13)
        u["PB3"] += led_f
        u["PA13"] += swdio; u["PA14"] += swclk
        u["PB9", "PC15", "PA2", "PA3", "PA9/UCPD1_DBCC1", "PC6", "PA10/UCPD1_DBCC2", "PB4", "PB5", "PB6", "PB7", "PB8"] += NC
        C("C401", "4.7u 16V", "0603", v3v3, gnd, serves="U401.VDD", LCSC="C19666", MPN="CL10A475KO8NNNC")
        C("C402", "100n 50V", "0603", v3v3, gnd, serves="U401.VDD", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        C("C403", "100n 50V", "0603", nrst, gnd, serves="U401.PF2", LCSC="C14663", MPN="CC0603KRX7R9BB104")

        # the DAC's buffer may see 50 pF at most (DS13560 table 66); R214 stands between it and C207. VREF = DAC x 100k / 104.7k
        R("R214", "4.7k", "0603", dac, vref, serves="U401.PA4", LCSC="C23162", MPN="0603WAF4701T5E",
          Notes="keeps C207 off the DAC pin; corrects in firmware: VREF = 0.955 x DAC")
        expect("VREF at a 1.257 V DAC setting", "1.257 * Rbot / (Rtop + Rbot)", 1.2, 0.02, "V", Rtop="R214", Rbot="R202")
        volts(3.6, dac)

        section("8 MHz clock")
        # CAN needs better than about 1 %: the MCU's own RC oscillator drifts -1.75 / +1.5 % over 0 to 85 C
        y = part("Oscillator", "ASE-xxxMHz", "Y401", "8MHz", "Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm",
                 LCSC="C717687", MPN="OT32258MJBA4SL", Notes="3.3 V CMOS oscillator, SMD3225")
        y["EN"] += v3v3; y["Vdd"] += v3v3; y["GND"] += gnd; y["OUT"] += osc
        C("C408", "100n 50V", "0603", v3v3, gnd, serves="Y401.Vdd", LCSC="C14663", MPN="CC0603KRX7R9BB104")

        section("CAN transceiver")
        t = part("Interface_CAN_LIN", "SN65HVD233", "U402", "SN65HVD233DR", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
                 LCSC="C61643", MPN="SN65HVD233DR", Notes="bus pins stand -36 to +36 V, so a CAN wire on the 24 V feed does not kill it")
        canh, canl, rs, term = Net("CANH"), Net("CANL"), Net("CAN_RS"), Net("CAN_TERM")
        t["D"] += can_tx; t["R"] += can_rx; t["VCC"] += v3v3; t["GND"] += gnd
        t["CANH"] += canh; t["CANL"] += canl; t["Rs"] += rs; t["LBK"] += gnd
        C("C404", "100n 50V", "0603", v3v3, gnd, serves="U402.VCC", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        R("R401", "10k", "0603", rs, gnd, serves="U402.Rs", LCSC="C25804", MPN="0603WAF1002T5E",
          Notes="slope control; fit 0R for 1 Mbit/s")
        tv = part("Device", "D_TVS_Dual_AAC", "D401", "PESD1CAN", "Package_TO_SOT_SMD:SOT-23", LCSC="C15771", MPN="PESD1CAN,215")
        tv[1] += canh; tv[2] += canl; tv[3] += gnd
        R("R402", "120R", "0805", canh, term, LCSC="C17437", MPN="0805W8F1200T5E")
        jp = part("Jumper", "SolderJumper_2_Open", "JP401", "TERM", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm",
                  LCSC="", MPN="solder jumper", Notes="bridge to terminate the bus on this board")
        jp[1] += term; jp[2] += canl
        for ref in ("J401", "J402"):
            k = part("Connector_Generic", "Conn_01x03", ref, "CAN", "Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical",
                     LCSC="C144394", MPN="B3B-XH-A(LF)(SN)", Notes="through-hole; two in parallel for a daisy chain")
            k[1] += canh; k[2] += canl; k[3] += gnd
        volts(24, canh, canl, term, normal=5); volts(3.6, can_tx, can_rx, rs)

        section("Encoder input")
        e = part("Connector_Generic", "Conn_01x05", "J403", "ENCODER", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical",
                 LCSC="C492404", MPN="PZ254V-11-05P", Notes="3V3, GND, A, B, I; the encoder runs from 3.3 V")
        ins = [Net("ENC_A_IN"), Net("ENC_B_IN"), Net("ENC_I_IN")]
        e[1] += v3v3; e[2] += gnd; e[3] += ins[0]; e[4] += ins[1]; e[5] += ins[2]
        for k, (src, dst) in enumerate(zip(ins, (enc_a, enc_b, enc_i))):
            R(f"R{403 + k}", "10k", "0603", v3v3, src, LCSC="C25804", MPN="0603WAF1002T5E")              # pull-up for open-collector encoders
            R(f"R{406 + k}", "1k", "0603", src, dst, LCSC="C21190", MPN="0603WAF1001T5E")
            C(f"C{405 + k}", "1n 50V", "0603", dst, gnd, LCSC="C1588", MPN="CL10B102KB8NNNC")
        volts(3.6, *ins, enc_a, enc_b, enc_i)

        section("SWD, LEDs")
        s = part("Connector_Generic", "Conn_01x05", "J404", "SWD", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical",
                 LCSC="C492404", MPN="PZ254V-11-05P")
        s[1] += v3v3; s[2] += swclk; s[3] += gnd; s[4] += swdio; s[5] += nrst
        ap, af = Net("LED_PWR_A"), Net("LED_FAULT_A")
        R("R409", "1k", "0603", v3v3, ap, LCSC="C21190", MPN="0603WAF1001T5E")
        R("R410", "1k", "0603", led_f, af, LCSC="C21190", MPN="0603WAF1001T5E")
        for ref, a, col, lcsc in (("D402", ap, "green", "C965804"), ("D403", af, "red", "C2286")):
            d = part("Device", "LED", ref, col, "LED_SMD:LED_0603_1608Metric", LCSC=lcsc, MPN=f"0603 {col} LED")
            d["A"] += a; d["K"] += gnd
        volts(3.6, nrst, swdio, swclk, led_f, ap, af)

in1, in2, nsleep, nfault, snsout, vref, isense, vm_sns = (Net(n) for n in ("IN1_PWM", "IN2_PWM", "NSLEEP", "NFAULT", "SNSOUT", "VREF", "ISENSE", "VM_SNS"))
power_input(vm_sns)
tp = hbridge(in1, in2, nsleep, nfault, snsout, vref, isense)
buck()
mcu(in1, in2, nsleep, nfault, snsout, vref, isense, vm_sns)
testpoints(GND=gnd, VM=vm, V3=v3v3, IN1_PWM=in1, IN2_PWM=in2, NSLEEP=nsleep, VREF=vref, ISENSE=isense, NFAULT=nfault, SNSOUT=snsout, **tp)

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out")
    print(len(comps), "parts,", len(nets), "nets")

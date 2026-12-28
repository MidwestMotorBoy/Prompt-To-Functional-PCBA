"""HV Boost: 12 V (9-16 V) in, 171 V at 25 mA out (a nixie / EL supply), two switched open-collector high-voltage outputs.
LT3757 boost controller with an external 500 V N-FET in discontinuous conduction, ultrafast diode, 250 V ceramics,
low-side current-sense resistor, a feedback divider of three series 1206 resistors, an over-voltage shutdown that does not use
the feedback pin (D202, R218, Q202 into SHDN/UVLO, since 2026-12-27), a series P-FET against a reversed supply, bleeder and a "high voltage present" LED, a 3.3 V LDO and an STM32G030 that enables the converter and drives the outputs.
Fourth board through the flow (2026-12-16), made as a layout test: a high-voltage switching stage on a small board.
PAPER DESIGN, HAZARDOUS VOLTAGE: see README.md (safety). Built with the kernel in spikes/01-blocks-as-code/design.
Datasheet facts are in limits/ with their source; numbers not read from a datasheet page are marked UNVERIFIED there.
Part blocks: 1xx input, 2xx boost converter, 3xx high-voltage outputs, 4xx 3.3 V and MCU."""
import sys
from kernel import *

gnd, vin, v12, v3v3, hv = Net("GND"), Net("VIN"), Net("V12"), Net("3V3"), Net("HV")
volts(0, gnd)
# 9-16 V supply. D101 (SMBJ16A, after the fuse) clamps a surge at 26 V (clamping voltage at full pulse current, maker
# table, UNVERIFIED): that is the max_v of V12. VIN is the terminal side of the fuse.
# current_a of the supply nets: the average input current at 9 V and full load (5.4 W in / 9 V = 0.6 A; rms 0.85 A,
# peak 1.8 A in the inductor, see README)
declare(vin, kind="power", current_a=0.7, max_v=28, normal_v=16)
declare(v12, kind="power", current_a=0.7, max_v=26, normal_v=16)
declare(v3v3, kind="power", current_a=0.02, max_v=3.6)
# output: 171 V regulated; 225 V is the most the over-voltage shutdown (D202 into Q202 into SHDN) lets it reach, whatever
# the feedback pin does (sim/ovp.py: worst corner 223.7 V with D202 at 75 C; 225.9 V if D202 were at 85 C)
declare(hv, kind="power", current_a=0.03, max_v=225, normal_v=171)

vf, rpg = Net("VIN_F"), Net("RP_G")      # between fuse and reverse-blocking FET; its gate
declare(vf, kind="power", current_a=0.7, max_v=28, normal_v=16)

def power_input():
    """Supply terminal, fuse, series P-FET that blocks a reversed supply of any size (the fuse is not needed for that),
    unidirectional TVS behind it (clamps surges), input capacitors."""
    with block("Input"):
        section("Supply terminal, fuse and clamp")
        j = part("Connector", "Screw_Terminal_01x02", "J101", "12V IN", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
                 LCSC="C480516", MPN="1715721", Notes="through-hole: hand-solder or consign")
        j[1] += vin; j[2] += gnd
        f = part("Device", "Fuse", "F101", "2A slow", "Fuse:Fuse_1206_3216Metric", LCSC="C187611", MPN="0468002.NRHF",
                 Notes="Slo-Blo 63 V, melting I2t 0.51 A2s; for a short on the board, not for a reversed supply (Q101 does that)")
        f[1] += vin; f[2] += vf
        # reversed supply: gate at GND, source (V12) at 0 V, body diode blocking, so nothing flows and V12 stays at 0 V with a
        # supply of any current limit. Forward: the body diode starts it, then the channel takes over (VGS = -9 V at 9 V in).
        q = part("hvboost", "AO4485_PMOS", "Q101", "AO4485", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", LCSC="C51499", MPN="AO4485",
                 Notes="40 V P-FET, 23 mohm max hot: 8 mW at the 0.6 A of 9 V in. Drain to the fuse, source to V12")
        q["D"] += vf; q["S"] += v12; q["G"] += rpg
        R("R101", "10k", "0603", rpg, gnd, serves="Q101.G", LCSC="C25804", MPN="0603WAF1002T5E")
        z = part("Device", "D_Zener", "D102", "BZT52C12", "Diode_SMD:D_SOD-123", LCSC="C173429", MPN="BZT52C12",
                 Notes="holds VGS of Q101 under 12.7 V when V12 surges to 26 V")
        z["K"] += v12; z["A"] += rpg
        across(12.7, "Q101.G"); volts(16, rpg, normal=4.6)
        heat("Q101", 0.01, "0.6 A at 9 V in: 0.36 x 23 mohm = 8 mW")
        d = part("Device", "D_TVS", "D101", "SMBJ16A", "Diode_SMD:D_SMB", LCSC="C151254", MPN="SMBJ16A",
                 Notes="unidirectional: pad 1 is the cathode, on V12")
        d[1] += v12; d[2] += gnd
        waive("standoff: D101", "V12's max_v (26 V) is D101's own clamping level during a surge; in normal use V12 is at most "
              "16 V, D101's working voltage. A supply held above 16 V heats D101 until F101 opens")
        C("C101", "100n 50V", "0603", v12, gnd, serves="D101.1", LCSC="C14663", MPN="CC0603KRX7R9BB104")

        section("Input capacitors")
        C("C102", "10u 50V", "1206", v12, gnd, serves="L201.1", LCSC="C13585", MPN="CL31A106KBHNNNE")
        C("C103", "100u 35V", "Capacitor_SMD:CP_Elec_6.3x7.7", v12, gnd, lib=("Device", "C_Polarized"), LCSC="C2836437", MPN="RVE100UF35V67RV0072",
          Notes="0.23 A at 120 Hz, 0.6 ohm at 100 kHz (order-code data): the 2 x 10 uF ceramics carry most of the ripple")

def boost(en_mcu):
    """LT3757 boost controller, 100 kHz, discontinuous conduction: L201 33 uH, Q201 500 V FET, D201 ultrafast diode,
    C208-C210 250 V ceramics, R207 47 mohm sense resistor in the FET source. Feedback R209-R211 (3 x 360k) over R212."""
    with block("Boost"):
        section("LT3757 controller")
        u = part("Regulator_Switching", "LT3757EMSE", "U201", "LT3757EMSE", "Package_SO:MSOP-10-1EP_3x3mm_P0.5mm_EP1.68x1.88mm",
                 LCSC="C671465", MPN="LT3757AEMSE#TRPBF", Notes="LCSC number is the LT3757A (same pins; faster load response)")
        intvcc, gate, g_sw, vc, vc_rc, ss, rt = (Net(n) for n in ("INTVCC", "GATE", "G_SW", "VC", "VC_RC", "SS", "RT"))
        shdn, en_arm = Net("SHDN"), Net("EN_ARM")
        fbx = declare(Net("FBX"), kind="sensitive", max_v=4.7, normal_v=1.6)      # clamped by D203 to 3V3, which U403 holds under 3.71 V: 3.71 + 1.0 V
        cs_p = declare(Net("CS_P"), kind="sensitive", max_v=0.3)
        sw = declare(Net("HV_SW"), kind="switching", current_a=2.0, swing_v=172, edge_ns=20, max_v=250, normal_v=172)
        src = declare(Net("SW_SRC"), kind="power", current_a=2.0, max_v=0.3)
        u["VIN"] += v12; u["GND"] += gnd; u["INTVCC"] += intvcc; u["GATE"] += gate; u["SENSE"] += cs_p
        u["FBX"] += fbx; u["VC"] += vc; u["SS"] += ss; u["RT"] += rt; u["SYNC"] += gnd; u["~{SHDN}/UVLO"] += shdn
        C("C201", "100n 50V", "0603", v12, gnd, serves="U201.VIN", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        C("C202", "10u 50V", "1206", v12, gnd, serves="U201.VIN", LCSC="C13585", MPN="CL31A106KBHNNNE")
        C("C203", "4.7u 25V", "0805", intvcc, gnd, serves="U201.INTVCC", LCSC="C98195", MPN="CL21B475KAFNNNE",
          Notes="gate-drive reservoir (datasheet: 4.7 uF minimum on INTVCC)")
        R("R203", "140k", "0603", rt, gnd, serves="U201.RT", LCSC="C22875", MPN="0603WAF1403T5E", Notes="100 kHz (datasheet table 1)")
        C("C205", "100n 50V", "0603", ss, gnd, serves="U201.SS", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        # compensation from the simulation gate (tools/sim, 2026-12-26): PM >= 51 deg and crossover <= 8.1 kHz at every
        # corner, outputs off included; the earlier 10k + 47 nF had 13-25 deg with both outputs off. Both JLC basic parts.
        R("R204", "68k", "0603", vc, vc_rc, serves="U201.VC", LCSC="C23231", MPN="0603WAF6802T5E")
        C("C206", "22n 50V", "0603", vc_rc, gnd, LCSC="C21122", MPN="CL10B223KB8NNNC", Notes="compensation: simulated, see sim.json")
        C("C212", "22p 50V", "0603", vc, gnd, serves="U201.VC", LCSC="C1653", MPN="CL10C220JB8NNNC",
          Notes="data sheet: 10 to 100 pF on VC against ripple and pickup; 106 kHz with R204, costs about 4 deg of phase margin")
        volts(7.5, intvcc, gate, g_sw); volts(3, vc, vc_rc, ss); volts(1.5, rt)

        section("Enable")
        # the MCU pin through the arming jumper is the top of the SHDN divider: no 3.3 V, no firmware or no jumper = off
        jp = part("Connector_Generic", "Conn_01x02", "JP201", "HV ARM", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
                  LCSC="", MPN="2.54 mm header 1x2 + jumper", Notes="fit the jumper to let the MCU enable the converter")
        jp[1] += en_mcu; jp[2] += en_arm
        R("R201", "10k", "0603", en_arm, shdn, serves="U201.~{SHDN}/UVLO", LCSC="C25804", MPN="0603WAF1002T5E")
        R("R202", "100k", "0603", shdn, gnd, serves="U201.~{SHDN}/UVLO", LCSC="C25803", MPN="0603WAF1003T5E")
        C("C204", "10n 50V", "0603", shdn, gnd, serves="U201.~{SHDN}/UVLO", LCSC="C57112", MPN="0603B103K500NT",
          Notes="was 100 nF: smaller so that Q202 empties it in microseconds")
        expect("SHDN when enabled", "3.3 * Rbot / (Rtop + Rbot)", 3.0, 0.02, "V", Rtop="R201", Rbot="R202")
        volts(3.6, en_mcu, en_arm, shdn)

        section("Power stage")
        l = part("Device", "L", "L201", "33u 3.7A", "Inductor_SMD:L_Bourns_SRR1210A", LCSC="C3224641", MPN="SRR1210-330M",
                 Notes="Bourns table: Isat 3.7 A (20 % drop), Irms 4.4 A (40 K rise), 52 mohm max; the current limit is at most 2.58 A. 10 mm high")
        l[1] += v12; l[2] += sw
        q = part("Transistor_FET", "IPD50R380CE", "Q201", "IPD50R380CE", "Package_TO_SOT_SMD:TO-252-2", LCSC="C536786", MPN="IPD50R380CEAUMA1")
        q["D"] += sw; q["S"] += src; q["G"] += g_sw
        R("R205", "4.7R", "0603", gate, g_sw, serves="Q201.G", LCSC="C23164", MPN="0603WAF470KT5E")
        d = part("hvboost", "ES1G", "D201", "ES1G", "Diode_SMD:D_SMA", LCSC="C124478", MPN="ES1G", Notes="400 V 1 A ultrafast (35 ns)")
        d["A"] += sw; d["K"] += hv
        C("C208", "100n 250V", "1206", hv, gnd, serves="D201.K", LCSC="C106241", MPN="CC1206KKX7RYBB104")
        C("C209", "1u 250V", "Capacitor_SMD:C_1812_4532Metric", hv, gnd, serves="D201.K", LCSC="C381468", MPN="FS43X105K251EGG")
        C("C210", "1u 250V", "Capacitor_SMD:C_1812_4532Metric", hv, gnd, serves="D201.K", LCSC="C381468", MPN="FS43X105K251EGG")
        across(7.5, "Q201.G")
        heat("Q201", 0.8, "9 V in, full load: 0.82 A rms in 0.38 ohm x 1.5 hot = 0.39 W, turn-off 0.25 W, Coss 0.1 W (README)")
        heat("L201", 0.3, "0.85 A rms in 52 mohm (maker, max) = 0.04 W plus core loss at full flux swing, estimate")
        heat("D201", 0.05, "26 mA average at about 1 V; no reverse recovery in discontinuous conduction")

        section("Current sense")
        R("R207", "47m 1%", "1206", src, gnd, LCSC="C201300", MPN="STE1206M1W0R047F")
        R("R208", "22R", "0603", src, cs_p, LCSC="C23345", MPN="0603WAF220JT5E", Notes="SENSE sources 65 uA: 1.4 mV across 22 ohm")
        C("C207", "1n 50V", "0603", cs_p, gnd, serves="U201.SENSE", LCSC="C1588", MPN="CL10B102KB8NNNC")
        # single-ended sense: the pair is the tap from R207's source-side pad and the controller's own ground
        kelvin("RSNS", "R207", cs_p, gnd)
        heat("R207", 0.04, "0.82 A rms in 47 mohm")
        expect("current limit (minimum)", "VSENSE / Rs", 2.13, 0.03, "A", VSENSE="LT3757.VSENSE_MIN", Rs="R207")
        # the boost hot loop is on the OUTPUT side: C208 (then C209, C210) -> D201 cathode to anode (it conducts when the FET
        # opens) -> switch node -> Q201 drain to source -> R207 -> GND -> capacitor
        hot_loop("HL_BOOST", hv, gnd, ["D201.K", "D201.A", "Q201.D", "Q201.S", "R207.1", "R207.2"], ["C208", "C209", "C210"])

        section("Feedback and over-voltage")
        fb_a, fb_b = Net("FB_A"), Net("FB_B")
        R("R209", "360k", "1206", hv, fb_a, LCSC="C17931", MPN="1206W4F3603T5E")
        R("R210", "360k", "1206", fb_a, fb_b, LCSC="C17931", MPN="1206W4F3603T5E")
        R("R211", "360k", "1206", fb_b, fbx, LCSC="C17931", MPN="1206W4F3603T5E")
        R("R212", "10.2k", "0603", fbx, gnd, serves="U201.FBX", LCSC="C22772", MPN="0603WAF1022T5E")
        expect("HV", "VFB * (1 + (R1 + R2 + R3) / Rbot)", 171.0, 0.02, "V", at="U201.FBX", VFB="LT3757.VFB", R1="R209", R2="R210", R3="R211", Rbot="R212")
        # Over-voltage shutdown, independent of FBX: above D202's breakdown its current through R218 turns on Q202, which pulls
        # SHDN/UVLO under its 1.22 V threshold against R201 (0.21 mA). The LT3757 then stops switching and resets its soft start
        # (data sheet, SHDN/UVLO pin), HV falls, D202 stops, the converter starts again: a slow saw-tooth, not a regulated level.
        # Trip = VBR + VBE + (VBE / R219 + IB) x R218 = VBR + 1.3 V. It works with FBX or R212 shorted, FBX open, the feedback
        # string open. D202 failed short: SHDN is held low for good (fail-safe). D202, R218 or Q202 OPEN, C211 or R219 SHORTED is not visible in
        # normal use: the bring-up plan tests it, and firmware must watch HV_MON as a third layer.
        ovp, ovb = Net("OVP_A"), Net("OVP_B")
        dz = part("Device", "D_TVS", "D202", "SMAJ170A", "Diode_SMD:D_SMA", LCSC="C148218", MPN="SMAJ170A",
                  Notes="unidirectional: pad 1 is the cathode, on HV. Own copper to the output, apart from the feedback's (README)")
        dz[1] += hv; dz[2] += ovp
        waive("standoff: D202", "D202 is the over-voltage sensor, used at its breakdown (189-209 V at 1 mA, 25 C). HV is 164-178 V in "
              "normal use, up to 8 V over the 170 V working voltage but at least 6 V under the lowest breakdown at 0 C; its "
              "leakage there goes into R219 (50 uA needed to start turning Q202 on) and not into the feedback")
        R("R218", "10k", "1206", ovp, ovb, LCSC="C17902", MPN="1206W4F1002T5E", Notes="1206 for its pad gap: OVP_A is at HV if D202 fails short")
        qs = part("Transistor_BJT", "MMBT3904", "Q202", "MMBT3904", "Package_TO_SOT_SMD:SOT-23", LCSC="C81464", MPN="MMBT3904LT1G",
                  Notes="over-voltage: pulls SHDN low")
        qs["B"] += ovb; qs["C"] += shdn; qs["E"] += gnd
        R("R219", "10k", "0603", ovb, gnd, serves="Q202.B", LCSC="C25804", MPN="0603WAF1002T5E", Notes="D202's leakage must not turn Q202 on")
        C("C211", "1n 50V", "0603", ovb, gnd, serves="Q202.B", LCSC="C1588", MPN="CL10B102KB8NNNC", Notes="against pickup from the switch node")
        volts(1, ovb, normal=0.05)
        dc = part("Device", "D", "D203", "1N4148W", "Diode_SMD:D_SOD-123", LCSC="C81598", MPN="1N4148W",
                  Notes="keeps FBX under its 6 V limit if R212 opens: up to 0.2 mA goes into the 3.3 V rail")
        dc["A"] += fbx; dc["K"] += v3v3
        waive("exclusive: Boost/HV", "D203 (clamp to 3V3, reverse biased at 1.6 V) sits on the FBX node on purpose")
        volts(150, fb_a, normal=114); volts(75, fb_b, normal=57); volts(225, ovp, normal=0.1)

        section("Bleeder and high-voltage indicator")
        bl, la, lk = Net("BLD_M"), Net("LED_HV_M"), Net("LED_HV_A")
        R("R213", "220k", "1206", hv, bl, LCSC="C17956", MPN="1206W4F2203T5E")
        R("R214", "220k", "1206", bl, gnd, LCSC="C17956", MPN="1206W4F2203T5E")
        R("R215", "180k", "1206", hv, la, LCSC="C17923", MPN="1206W4F1803T5E")
        R("R216", "180k", "1206", la, lk, LCSC="C17923", MPN="1206W4F1803T5E")
        led = part("Device", "LED", "D204", "red", "LED_SMD:LED_0603_1608Metric", LCSC="C2286", MPN="KT-0603R",
                   Notes="HIGH VOLTAGE PRESENT: starts to glow at 30-35 V, clear at 171 V, with or without firmware")
        led["A"] += lk; led["K"] += gnd
        R("R217", "22k", "0603", lk, gnd, LCSC="C31850", MPN="0603WAF2202T5E", Notes="keeps LED_HV_A near ground if the LED opens")
        volts(113, bl, la, normal=86); volts(11, lk, normal=2.2)
        

def outputs(ch1, ch2):
    """Two open-collector high-voltage outputs (MJD340, 300 V NPN in DPAK) and the load terminal: HV, OUT2, OUT1, GND."""
    with block("HV Outputs"):
        section("Open-collector channels")
        outs = []
        for k, ch in enumerate((ch1, ch2)):
            out, b = Net(f"OUT{k + 1}"), Net(f"B{k + 1}")
            q = part("hvboost", "MJD340", f"Q30{k + 1}", "MJD340", "Package_TO_SOT_SMD:TO-252-2", LCSC="C140579", MPN="MJD340T4G")
            q["C"] += out; q["E"] += gnd; q["B"] += b
            R(f"R30{2 * k + 1}", "1k", "0603", ch, b, LCSC="C21190", MPN="0603WAF1001T5E")       # 2.6 mA base current
            R(f"R30{2 * k + 2}", "10k", "0603", b, gnd, LCSC="C25804", MPN="0603WAF1002T5E")     # off while the MCU pin floats
            volts(225, out, normal=171); volts(1, b); volts(3.6, ch)
            outs.append(out)
        section("Load terminal")
        j = part("Connector", "Screw_Terminal_01x04", "J301", "HV LOAD", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal",
                 LCSC="C5443561", MPN="1715747", Notes="through-hole: hand-solder or consign; 2.48 mm between pads")
        j[1] += gnd; j[2] += outs[0]; j[3] += outs[1]; j[4] += hv

def mcu(en_mcu, ch1, ch2):
    """HT7533 3.3 V LDO from V12, STM32G030F6P6: enables the converter, drives the two outputs, reads the output voltage
    through its own divider, I2C control header, SWD header, status LED."""
    with block("MCU"):
        section("3.3 V regulator")
        r = part("Regulator_Linear", "HT75xx-1-SOT89", "U401", "HT7533-1", "Package_TO_SOT_SMD:SOT-89-3", LCSC="C14289", MPN="HT7533-1")
        r["VIN"] += v12; r["GND"] += gnd; r["VOUT"] += v3v3
        C("C401", "1u 50V", "0805", v12, gnd, serves="U401.VIN", LCSC="C28323", MPN="CL21B105KBFNNNE")
        C("C402", "10u 25V", "0805", v3v3, gnd, serves="U401.VOUT", LCSC="C15850", MPN="CL21A106KAYNNNE")
        heat("U401", 0.2, "15 mA at 16 V in: (16 - 3.3) x 0.015")

        # 3V3 shunt clamp (2026-12-26): takes what comes in through D203 when FBX is pushed up. Since 2026-12-27 D202 no longer ends
        # on FBX, so that is only the feedback string's 0.16 mA with R212 open (it was 17 mA with D202 shorted). Kept: an idle MCU
        # may draw less than that, and the LDO cannot sink. U403 starts at 2.495 x (1 + 10k / 22k) = 3.63 V, above the LDO's 3.4 V.
        sref = Net("CLAMP_REF")
        t = part("Reference_Voltage", "TL431DBZ", "U403", "TL431BIDBZR", "Package_TO_SOT_SMD:SOT-23", LCSC="C41283", MPN="TL431BIDBZR",
                 Notes="3V3 shunt clamp for current that enters through D203 (README); off in normal use")
        t["K"] += v3v3; t["A"] += gnd; t["REF"] += sref
        R("R406", "10k", "0603", v3v3, sref, serves="U403.REF", LCSC="C25804", MPN="0603WAF1002T5E")
        R("R407", "22k", "0603", sref, gnd, serves="U403.REF", LCSC="C31850", MPN="0603WAF2202T5E")

        section("STM32G030F6P6")
        u = part("MCU_ST_STM32G0", "STM32G030F6Px", "U402", "STM32G030F6P6", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", LCSC="C724040", MPN="STM32G030F6P6")
        nrst, swdio, swclk, sda, scl, led = (Net(n) for n in ("NRST", "SWDIO", "SWCLK", "SDA", "SCL", "LED_ST"))
        mon = declare(Net("HV_MON"), kind="sensitive", max_v=3.3, normal_v=2.4)
        u["VDD"] += v3v3; u["VSS"] += gnd; u["NRST"] += nrst
        u["PA0"] += mon                                                    # ADC IN0: output voltage
        u["PA1"] += en_mcu; u["PA2"] += ch1; u["PA3"] += ch2; u["PA4"] += led
        u[16] += scl; u[17] += sda                                         # PA9 / PA10 remapped: I2C1 (as on PD Tap, UNVERIFIED)
        u["PA13"] += swdio; u[19] += swclk
        u[1] += NC; u[2] += NC; u["PC15"] += NC; u["PA5"] += NC; u["PA6"] += NC; u["PA7"] += NC; u[15] += NC; u[20] += NC
        C("C403", "4.7u 16V", "0603", v3v3, gnd, serves="U402.VDD", LCSC="C19666", MPN="CL10A475KO8NNNC")
        C("C404", "100n 50V", "0603", v3v3, gnd, serves="U402.VDD", LCSC="C14663", MPN="CC0603KRX7R9BB104")
        C("C405", "100n 50V", "0603", nrst, gnd, serves="U402.NRST", LCSC="C14663", MPN="CC0603KRX7R9BB104")

        section("Output voltage measurement")
        ma, mb = Net("MON_A"), Net("MON_B")
        R("R401", "1M", "1206", hv, ma, LCSC="C17927", MPN="1206W4F1004T5E")
        R("R402", "1M", "1206", ma, mb, LCSC="C17927", MPN="1206W4F1004T5E")
        R("R403", "1M", "1206", mb, mon, LCSC="C17927", MPN="1206W4F1004T5E")
        R("R404", "43k", "0603", mon, gnd, serves="U402.PA0", LCSC="C23172", MPN="0603WAF4302T5E")
        C("C406", "10n 50V", "0603", mon, gnd, serves="U402.PA0", LCSC="C57112", MPN="0603B103K500NT")
        expect("HV_MON at 171 V", "171 * Rbot / (R1 + R2 + R3 + Rbot)", 2.42, 0.02, "V", R1="R401", R2="R402", R3="R403", Rbot="R404")
        volts(150, ma, normal=114); volts(75, mb, normal=57)

        section("Headers and status LED")
        j = part("Connector_Generic", "Conn_01x05", "J401", "SWD", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical", LCSC="", MPN="2.54 mm header 1x5")
        j[1] += v3v3; j[2] += swclk; j[3] += gnd; j[4] += swdio; j[5] += nrst
        k = part("Connector_Generic", "Conn_01x04", "J402", "I2C", "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", LCSC="", MPN="2.54 mm header 1x4",
                 Notes="GND, 3V3, SDA, SCL; the bus master provides the pull-ups")
        k[1] += gnd; k[2] += v3v3; k[3] += sda; k[4] += scl
        a = Net("LED_ST_A")
        R("R405", "1k", "0603", led, a, LCSC="C21190", MPN="0603WAF1001T5E")
        d = part("Device", "LED", "D401", "green", "LED_SMD:LED_0603_1608Metric", LCSC="C965804", MPN="XL-1608UGC-04")
        d["A"] += a; d["K"] += gnd
        volts(3.6, nrst, swdio, swclk, sda, scl, led, a)

def test_points():
    """Bare pads for the bring-up plan (no part fitted). None on FBX, on purpose. The two GND pads take a soldered wire loop."""
    with block("Test points"):
        section("Test points")
        N = CIRCUIT["nets"]
        for ref, net, big in (("TP1", "GND", 1), ("TP2", "GND", 1), ("TP3", "V12", 0), ("TP4", "3V3", 0), ("TP5", "SHDN", 0),
                              ("TP6", "INTVCC", 0), ("TP7", "SW_SRC", 0), ("TP9", "OVP_B", 0), ("TP10", "HV_MON", 0)):
            t = part("Connector", "TestPoint", ref, net, "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm" if big else "TestPoint:TestPoint_Pad_D1.0mm", LCSC="", MPN="", Notes="bare pad or hole, not a part")
            t[1] += N[net]

en_mcu, ch1, ch2 = Net("EN_MCU"), Net("CH1"), Net("CH2")
power_input()
boost(en_mcu)
outputs(ch1, ch2)
mcu(en_mcu, ch1, ch2)
test_points()
# declared for the layout kit (drawing template "boost" does not exist: the sheet drawer ignores kinds it does not know)
draw_as("boost", "U201", fb="FBX", div=["R209", "R210", "R211", "R212"], inductor="L201", switch="Q201", diode="D201",
        rsense="R207", cin=["C102", "C202", "C201"], cout=["C208", "C209", "C210"])

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out")
    print(len(comps), "parts,", len(nets), "nets")

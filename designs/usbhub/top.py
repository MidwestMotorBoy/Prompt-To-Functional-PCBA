"""USB Hub: a bus-powered four-port USB 2.0 high-speed hub (480 Mbit/s). USB-C upstream receptacle, Microchip USB2514B
hub controller (QFN-36), 24 MHz crystal, AP7361C 3.3 V LDO, TPS2054 quad power switch (one switch and one fault flag
per port), four USB-A receptacles downstream, an ESD array at every connector.
Test-set board (2026-12-27) for high-speed differential pairs: five 90 ohm pairs at 480 Mbit/s (one upstream, four
downstream) from connectors through flow-through ESD arrays to one 0.5 mm pitch QFN. No switching converter: zero hot
loops. The circuit follows Microchip's "USB2514B QFN schematic checklist" (Rev A, read through a web fetch
2026-12-27); where it differs the README says why. Datasheet facts are in limits/ with page and quote; numbers not read
from a datasheet page are marked UNVERIFIED there.
symbols/usbhub.kicad_sym: stock KiCad symbols with the supply-feeding pin typed power_out (see symbols/make_symbols.py).
Part blocks: 1xx upstream port and power, 2xx hub controller, 3xx downstream ports (3x0 shared, 3k1..3k9 port k),
TPxx test points."""
import sys
from kernel import *

gnd, vbus, v5, v3v3, v3a = Net("GND"), Net("VBUS"), Net("5V"), Net("3V3"), Net("VDDA33")
volts(0, gnd)
# operating point: bus-powered, 0.5 A from the cable in ALL (USB 2.0 high-power device). The hub takes 0.16 A of it on 3V3:
# USB2514Bi, high-speed host, 85 mA max for the first port + 25 mA for each further one = 160 mA (DS00001692E table 6-4,
# p.41). About 0.34 A is left for the four ports together, so four 100 mA devices (the USB 2.0 rule for a bus-powered hub)
# do NOT fit at the maxima: 0.56 A. The port switches do not enforce this: TPS2054B limits a shorted port at 0.7 to 1.3 A
# (SLVS514Q p.8) and flags it after 4 to 15 ms, so a short on one port can trip the host's own limit first.
# current_a = 0.5 on each port rail sizes its copper for one port taking everything; it is not a rating of the port.
declare(vbus, kind="power", current_a=0.5, max_v=5.5, normal_v=5.25)
declare(v5, kind="power", current_a=0.5, max_v=5.5, normal_v=5.25)
declare(v3v3, kind="power", current_a=0.16, max_v=3.6, normal_v=3.37)
declare(v3a, kind="power", current_a=0.06, max_v=3.6, normal_v=3.37)


def upstream(dp, dm):
    """USB-C receptacle as a 5 V sink (Rd on both CC pins), ESD array at the connector, 2 A ferrite bead on VBUS,
    AP7361C 3.3 V LDO, power LED."""
    with block("Upstream"):
        section("USB-C receptacle and ESD")
        j = part("usbhub", "USB_C_Receptacle_USB2.0_16P_Source", "J101", "USB-C 16P", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
                 LCSC="C165948", MPN="TYPE-C-31-M-12")
        cc1, cc2 = Net("CC1"), Net("CC2")
        j["VBUS"] += vbus; j["GND"] += gnd; j["SHIELD"] += gnd
        j["CC1"] += cc1; j["CC2"] += cc2; j["D+"] += dp; j["D-"] += dm      # A6+B6 and A7+B7 are joined on the board
        j["SBU1", "SBU2"] += NC
        R("R101", "5.1k", "0402", cc1, gnd, serves="J101.CC1", LCSC="C25905", MPN="0402WGF5101TCE")
        R("R102", "5.1k", "0402", cc2, gnd, serves="J101.CC2", LCSC="C25905", MPN="0402WGF5101TCE")
        u = part("Power_Protection", "USBLC6-2SC6", "U101", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", LCSC="C7519", MPN="USBLC6-2SC6",
                 Notes="flow-through: D+ enters on pin 1 and leaves on pin 6, D- on pins 3 and 4")
        u["I/O1"] += dp; u["I/O2"] += dm; u["VBUS"] += vbus; u["GND"] += gnd
        volts(5.5, cc1, cc2); volts(3.6, dp, dm)
        waive("standoff: U101", "VBUS may sit at 5.5 V (Type-C limit) against the 5.25 V working voltage: the array's breakdown is 6 V minimum, "
              "so the cost is leakage, not conduction (datasheet: 150 nA max at 5.25 V, 6 V minimum breakdown at 1 mA)")

        section("VBUS bead and 3.3 V LDO")
        fb = part("usbhub", "FerriteBead_Feed", "FB101", "120R@100MHz 3A", "Inductor_SMD:L_0805_2012Metric", LCSC="C79382",
                  MPN="BLM21PG121SN1D",
                  Notes="checklist: upstream VBUS through a 2000 mA ferrite bead in a bus-powered hub; no bulk capacitor on the cable side")
        fb[1] += vbus; fb[2] += v5
        C("C101", "4.7u 10V", "0603", v5, gnd, serves="U102.VI", LCSC="C19666", MPN="CL10A475KO8NNNC",
          Notes="checklist (bus-powered): at most 4.7 uF on the regulator side of the bead, 10 uF in all seen by the cable at plug-in")
        ldo = part("Regulator_Linear", "AP7361C-33E", "U102", "AP7361C-33E", "Package_TO_SOT_SMD:SOT-223-3_TabPin2",
                   LCSC="C500795", MPN="AP7361C-33E-13", Notes="SOT-223, the tab is GND")
        ldo["VI"] += v5; ldo["GND"] += gnd; ldo["VO"] += v3v3
        C("C102", "4.7u 10V", "0603", v3v3, gnd, serves="U102.VO", LCSC="C19666", MPN="CL10A475KO8NNNC")
        heat("U102", 0.31, "(5.25 V - 3.3 V) x 0.16 A")

        section("Power LED")
        la = Net("LED_PWR_A")
        R("R103", "1k", "0402", v3v3, la, LCSC="C11702", MPN="0402WGF1001TCE")
        led = part("Device", "LED", "D101", "green", "LED_SMD:LED_0603_1608Metric", LCSC="C965804", MPN="XL-1608UGC-04")
        led["A"] += la; led["K"] += gnd
        volts(3.6, la)


vdn = []      # the four port supplies, for the test points
smb = {}      # hub nets that also go to a test point: RESET_N, CFG_SEL0 (SCL), NON_REM1 (SDA)


def hub(up, dn, prtpwr, ocs):
    """USB2514B with the checklist's supplies (VDDA33 behind a ferrite bead, 10 nF at every supply pin, 4.7 uF bulk on
    each side of the bead), its two internal regulator filters, 12k RBIAS, 24 MHz crystal, a reset supervisor, and the
    configuration straps for a bus-powered hub with every port removable."""
    with block("Hub"):
        section("USB2514B")
        u = part("Interface_USB", "USB2514B_Bi", "U201", "USB2514B", "Package_DFN_QFN:QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm",
                 LCSC="C220679", MPN="USB2514B-I/M2", Notes="exposed pad is VSS: one solid ground plane (checklist)")
        u["VSS"] += gnd; u["TEST"] += gnd
        u["VDD33"] += v3v3; u["VDDA33"] += v3a
        u["USBDP_UP"] += up[0]; u["USBDM_UP"] += up[1]
        for k in range(4):
            u[f"USBDP_DN{k + 1}/PRT_DIS_P{k + 1}"] += dn[k][0]; u[f"USBDM_DN{k + 1}/PRT_DIS_M{k + 1}"] += dn[k][1]
            u[f"PRTPWR{k + 1}/BC_EN{k + 1}"] += prtpwr[k]; u[f"OCS_N{k + 1}"] += ocs[k]
        fb = part("usbhub", "FerriteBead_Feed", "FB201", "600R@100MHz 0.5A", "Inductor_SMD:L_0402_1005Metric", LCSC="C76886",
                  MPN="BLM15AX601SN1D", Notes="checklist: VDDA33 through a ferrite bead")
        fb[1] += v3v3; fb[2] += v3a
        for ref, pad in (("C201", 5), ("C202", 10), ("C203", 29), ("C204", 36)):
            C(ref, "10n 16V", "0402", v3a, gnd, serves=f"U201.{pad}", LCSC="C15195", MPN="CL05B103KB5NNNC")
        C("C205", "4.7u 10V", "0603", v3a, gnd, serves="U201.29", within_mm=6, LCSC="C19666", MPN="CL10A475KO8NNNC",
          Notes="bulk on the VDDA33 side of the bead")
        for ref, pad in (("C206", 15), ("C207", 23)):
            C(ref, "10n 16V", "0402", v3v3, gnd, serves=f"U201.{pad}", LCSC="C15195", MPN="CL05B103KB5NNNC")
        C("C208", "4.7u 10V", "0603", v3v3, gnd, serves="U201.15", within_mm=8, LCSC="C19666", MPN="CL10A475KO8NNNC",
          Notes="bulk on the 3V3 side of the bead")

        section("Internal regulator filters")
        cr = declare(Net("CRFILT"), kind="power", current_a=0.05, max_v=2.0)     # core regulator output, internal use only
        pf = declare(Net("PLLFILT"), kind="sensitive", max_v=2.0)                # PLL regulator output, internal use only
        u["CRFILT"] += cr; u["PLLFILT"] += pf
        C("C209", "10n 16V", "0402", cr, gnd, serves="U201.CRFILT", LCSC="C15195", MPN="CL05B103KB5NNNC",
          Notes="checklist: as close to the pin as possible, no vias")
        C("C210", "100n 16V", "0402", cr, gnd, serves="U201.CRFILT", within_mm=3, LCSC="C1525", MPN="CL05B104KO5NNNC",
          Notes="data sheet DS00001692 table 3-2 p.14: up to 0.1 uF, low ESR. 1 uF was too much; with the 10 nF the pin sees 0.11 uF nominal")
        C("C211", "10n 16V", "0402", pf, gnd, serves="U201.PLLFILT", LCSC="C15195", MPN="CL05B103KB5NNNC",
          Notes="checklist: as close to the pin as possible, no vias")
        C("C212", "100n 16V", "0402", pf, gnd, serves="U201.PLLFILT", within_mm=3, LCSC="C1525", MPN="CL05B104KO5NNNC",
          Notes="as C210: data sheet table 3-2 p.14 allows up to 0.1 uF")

        section("Bias and 24 MHz crystal")
        rb = declare(Net("RBIAS"), kind="sensitive", max_v=3.6)
        u["RBIAS"] += rb
        R("R201", "12k 1%", "0402", rb, gnd, serves="U201.RBIAS", LCSC="C25752", MPN="0402WGF1202TCE",
          Notes="checklist: 12.0 kohm 1 % to digital ground; sets the high-speed driver current")
        xi = declare(Net("XTALIN"), kind="sensitive", max_v=3.6)
        xo = declare(Net("XTALOUT"), kind="sensitive", max_v=2.5)       # only the hub's own oscillator drives it; 2.5 V is the pin's rating
        u["XTALIN/CLKIN"] += xi; u["XTALOUT"] += xo
        y = part("Device", "Crystal_GND24", "Y201", "24MHz 12pF", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
                 LCSC="C70590", MPN="X322524MOB4SI", Notes="24.000 MHz, 12 pF load, +-10 ppm, ESR 50 ohm (catalogue data of C70590); C9006 is the 25 MHz sister part, never use it; no feedback resistor, it is inside the hub")
        y[1] += xi; y[3] += xo; y["G"] += gnd
        C("C213", "18p 50V", "0402", xi, gnd, serves="Y201.1", LCSC="C1549", MPN="0402CG180J500NT")
        C("C214", "18p 50V", "0402", xo, gnd, serves="Y201.3", LCSC="C1549", MPN="0402CG180J500NT")
        # the two load capacitors in series plus about 3 pF of board and pin capacitance (the kernel reads "18p" as 18)
        expect("crystal load", "Ca * Cb / (Ca + Cb) + 3", 12, 0.08, "pF", Ca="C213", Cb="C214")

        section("Reset")
        rst = Net("RESET_N")
        s = part("Power_Supervisor", "TPS3839DBZ", "U202", "TPS3839G33", "Package_TO_SOT_SMD:SOT-23", LCSC="C485802", MPN="TPS3839G33DBZR",
                 Notes="checklist: no RC on RESET_N; a supervisor holds the hub in reset until 3V3 is good (push-pull output, "
                       "200 ms typical delay). G33: threshold 3.003 / 3.08 / 3.126 V, so the hub never runs below its 3.0 V minimum un-reset; "
                       "margin to the LDO's low limit is 0.06 to 0.09 V, thin but positive")
        s["VDD"] += v3v3; s["GND"] += gnd; s["~{RESET}"] += rst
        u["RESET_N"] += rst
        C("C215", "100n 16V", "0402", v3v3, gnd, serves="U202.VDD", LCSC="C1525", MPN="CL05B104KO5NNNC")

        section("Configuration straps (latched at reset)")
        vdet, cfg0, cfg1, nr0, nr1 = Net("VBUS_DET"), Net("CFG_SEL0"), Net("CFG_SEL1"), Net("NON_REM0"), Net("NON_REM1")
        u["VBUS_DET"] += vdet
        u["SCL/SMBCLK/CFG_SEL0"] += cfg0; u["HS_IND/CFG_SEL1"] += cfg1
        u["SUSP_IND/LOCAL_PWR/NON_REM0"] += nr0; u["SDA/SMBDATA/NON_REM1"] += nr1
        R("R202", "10k", "0402", v3v3, vdet, serves="U201.VBUS_DET", LCSC="C25744", MPN="0402WGF1002TCE",
          Notes="checklist, bus-powered: VBUS_DET tied to VDD33 through an optional 820 ohm to 10k resistor")
        R("R203", "100k", "0402", cfg0, gnd, LCSC="C25741", MPN="0402WGF1003TCE", Notes="CFG_SEL0 = 0")
        R("R204", "10k", "0402", v3v3, cfg1, LCSC="C25744", MPN="0402WGF1002TCE",
          Notes="CFG_SEL1 = 1: with CFG_SEL0 = 0, default configuration, bus-powered, individual port power switching and sensing")
        R("R205", "100k", "0402", nr0, gnd, LCSC="C25741", MPN="0402WGF1003TCE", Notes="NON_REM0 = 0")
        R("R206", "100k", "0402", nr1, gnd, LCSC="C25741", MPN="0402WGF1003TCE", Notes="NON_REM1 = 0: every port removable")
        volts(3.6, rst, vdet, cfg0, cfg1, nr0, nr1)
        smb.update({"RESET_N": rst, "CFG_SEL0": cfg0, "NON_REM1": nr1})


def downstream(dn, prtpwr, ocs):
    """TPS2054 quad switch (active-high enables from PRTPWR1-4, open-drain fault flags into OCS_N1-4 with pull-ups),
    then per port: USB-A receptacle, ESD array at the connector, bulk and 100 nF on the port's VBUS."""
    with block("Downstream"):
        section("Port power switch")
        sw = part("usbhub", "TPS2054D_Feed", "U301", "TPS2054", "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm", LCSC="C485546", MPN="TPS2054BDR",
                  Notes="checklist: the switch needs an active-high enable and an active-low fault flag; 0.5 A per channel, short-circuit limit 0.7 / 1.0 / 1.3 A (SLVS514Q p.8)")
        sw["IN1"] += v5; sw["IN2"] += v5; sw["GND"] += gnd
        C("C301", "100n 16V", "0402", v5, gnd, serves="U301.IN1", LCSC="C1525", MPN="CL05B104KO5NNNC")
        C("C302", "100n 16V", "0402", v5, gnd, serves="U301.IN2", LCSC="C1525", MPN="CL05B104KO5NNNC")
        for k in range(4):
            sw[f"EN{k + 1}"] += prtpwr[k]; sw[f"~{{OC{k + 1}}}"] += ocs[k]
            R(f"R30{k + 1}", "10k", "0402", v3v3, ocs[k], serves=f"U201.OCS_N{k + 1}", LCSC="C25744", MPN="0402WGF1002TCE")
        volts(3.6, *prtpwr, *ocs)
        for k in range(4):
            p = k + 1
            section(f"Port {p}")
            vp = declare(Net(f"VBUS_DN{p}"), kind="power", current_a=0.5, max_v=5.5, normal_v=5.25)
            sw[f"OUT{p}"] += vp
            vdn.append(vp)
            j = part("Connector", "USB_A", f"J3{p}1", "USB-A", "Connector_USB:USB_A_Receptacle_GCT_USB1046",
                     LCSC="C6307429", MPN="USB1046-GF-0190-L-B-A", Notes="female, USB 2.0, SMD signal pins, through-hole shell legs")
            j["VBUS"] += vp; j["GND"] += gnd; j["Shield"] += gnd
            j["D+"] += dn[k][0]; j["D-"] += dn[k][1]
            e = part("Power_Protection", "USBLC6-2SC6", f"U3{p}2", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", LCSC="C7519", MPN="USBLC6-2SC6",
                     Notes="flow-through: D- enters on pin 1 and leaves on pin 6, D+ on pins 3 and 4 (the two channels are equal; this "
                           "way round matches the receptacle's pin order GND D+ D- VBUS)")
            e["I/O1"] += dn[k][1]; e["I/O2"] += dn[k][0]; e["VBUS"] += vp; e["GND"] += gnd
            C(f"C3{p}3", "47u 10V", "1206", vp, gnd, serves=f"J3{p}1.1", within_mm=8, LCSC="C96123", MPN="CL31A476MPHNNNE",
              Notes="checklist asks 150 uF per port; 47 uF ceramic here (README open item)")
            C(f"C3{p}4", "100n 16V", "0402", vp, gnd, serves=f"J3{p}1.1", within_mm=6, LCSC="C1525", MPN="CL05B104KO5NNNC")
            volts(3.6, *dn[k])
            waive(f"standoff: U3{p}2", "VBUS may sit at 5.5 V against the 5.25 V working voltage (see U101)")


up = (Net("USB_UP_DP"), Net("USB_UP_DM"))
dn = [(Net(f"USB_DN{k}_DP"), Net(f"USB_DN{k}_DM")) for k in range(1, 5)]
prtpwr = [Net(f"PRTPWR{k}") for k in range(1, 5)]
ocs = [Net(f"OCS_N{k}") for k in range(1, 5)]
upstream(*up)
hub(up, dn, prtpwr, ocs)
downstream(dn, prtpwr, ocs)

def testpoints():
    """1 mm pads for the first power-up: ground, every rail and the signals that tell reset, strap and port faults apart."""
    with block("Test points"):
        section("Test points")
        for ref, net in (("TP1", gnd), ("TP2", gnd), ("TP3", v5), ("TP4", v3v3), ("TP5", v3a), ("TP6", "RESET_N"),
                         ("TP7", prtpwr[0]), ("TP8", prtpwr[1]), ("TP9", prtpwr[2]), ("TP10", prtpwr[3]),
                         ("TP11", "CFG_SEL0"), ("TP12", "NON_REM1"), ("TP13", vbus),
                         *((f"TP{13 + k}", vdn[k - 1]) for k in range(1, 5))):
            t = part("Connector", "TestPoint", ref, "TestPoint", "TestPoint:TestPoint_Pad_D1.0mm", LCSC="", MPN="",
                     Notes="bare copper pad, nothing to fit")
            t[1] += smb[net] if isinstance(net, str) else net


testpoints()

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out")
    print(len(comps), "parts,", len(nets), "nets")

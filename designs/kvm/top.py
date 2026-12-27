"""KVM: two computers share one HDMI monitor and a four-port USB 3.0 hub, with one button.
HDMI side: a TS3DV642 passive switch joins one of two HDMI inputs to the HDMI output (4 TMDS pairs, DDC, HPD, CEC).
USB side: an HD3SS6126 switch joins one of two computers to a TUSB8041 hub with four device ports. All six USB ports are
USB-C (Logan, 2026-12-27), each with an HD3SS3220 that joins the side of the plug in use to one SuperSpeed lane.
12 V in -> 5 V (TPS56637) -> 1.1 V (TPS562201) and 3.3 V (AP7361C). An STM32G030 reads the button and sequences the switch.
With blank firmware the pull resistors select computer 1 with everything enabled, so the board passes video and USB.
Datasheet facts are in limits/ with their source. Blocks: 1xx power, 2xx hub, 3xx USB computers, 4xx USB devices,
5xx HDMI, 6xx control.

Pin-order choices that keep the pairs from crossing (README, "Pair order"):
  HD3SS6126 port B = computer 1, port C = computer 2; channel 0 carries TX (hub to computer), channel 1 carries RX.
  Both upstream SuperSpeed pairs are swapped P/N at the hub on purpose (TI SLLSEE4: SuperSpeed polarity may be
  swapped, the link detects it in training; the USB 2.0 pair may not).
  TS3DV642 port A = computer 1, port B = computer 2; channels 0-3 carry TMDS D2, D1, D0, CK."""
import sys
from kernel import *

gnd, vj, vf, v12, v5, v3v3, v1v1 = (Net(n) for n in ("GND", "12V_JACK", "12V_FUSED", "12V", "5V", "3V3", "1V1"))
volts(0, gnd)
# worst case: four ports at 0.9 A, hub core 0.78 A at 1.1 V, 3V3 0.15 A, HDMI 5 V 0.055 A: 4.0 A on 5 V, 1.9 A from 12 V
for n in (vj, vf, v12): declare(n, kind="power", current_a=2.0, max_v=24.4, normal_v=12.6)
declare(v5, kind="power", current_a=4.0, max_v=5.5, normal_v=5.2)
declare(v3v3, kind="power", current_a=0.15, max_v=3.6, normal_v=3.37)
declare(v1v1, kind="power", current_a=0.8, max_v=1.26, normal_v=1.15)

R04 = {"2.2k": ("C25879", "0402WGF2201TCE"), "100k": ("C25741", "0402WGF1003TCE"), "10k": ("C25744", "0402WGF1002TCE"), "1k": ("C11702", "0402WGF1001TCE"),
       "1M": ("C26083", "0402WGF1004TCE"), "120k": ("C25750", "0402WGF1203TCE"), "24.9k": ("C25874", "0402WGF2492TCE"),
       "9.53k": ("C96273", "0402WGF9531TCE"), "51k": ("C25794", "0402WGF5102TCE"), "47k": ("C25792", "0402WGF4702TCE"),
       "100R": ("C25076", "0402WGF1000TCE"), "73.2k": ("C26986", "0402WGF7322TCE"), "20k": ("C25765", "0402WGF2002TCE"),
       "4.3k": ("C25899", "0402WGF4301TCE"), "910k": ("C25800", "0402WGF9103TCE")}
CAP = {"100n": ("100n 16V", "0402", "C1525", "CL05B104KO5NNNC"), "1u": ("1u 25V", "0402", "C52923", "CL05A105KA5NQNC"),
       "100p": ("100p 50V", "0402", "C1546", "0402CG101J500NT"), "18p": ("18p 50V", "0402", "C1549", "0402CG180J500NT"), "10u": ("10u 10V", "0603", "C19702", "CL10A106KP8NNNC"),
       "220n50": ("220n 50V", "0603", "C64705", "CL10B224KB8NNNC"), "10u50": ("10u 50V", "1206", "C13585", "CL31A106KBHNNNE"),
       "4.7u": ("4.7u 10V", "0402", "C23733", "CL05A475MP5NRNC"), "22u": ("22u 25V", "0805", "C45783", "CL21A226MAQNNNE")}


def r(ref, v, a, b, serves=None, **k): return R(ref, v, "0402", a, b, serves=serves, LCSC=R04[v][0], MPN=R04[v][1], **k)
def c(ref, v, a, b=gnd, serves=None, **k): return C(ref, CAP[v][0], CAP[v][1], a, b, serves=serves, LCSC=CAP[v][2], MPN=CAP[v][3], **k)


def pair(name, max_v): p = (Net(name + "P"), Net(name + "N")); volts(max_v, *p); return p


def ss_esd(ref, a, b):
    """TPD4E02B04 beside a connector, wired flow-through: each line crosses the package from pad 1/2/4/5 to 10/9/7/6"""
    u = part("Power_Protection", "TPD4E02B04DQA", ref, "TPD4E02B04", "Package_SON:USON-10_2.5x1.0mm_P0.5mm", LCSC="C106794", MPN="TPD4E02B04DQAR")
    for net, pads in zip((*a, *b), ((1, 10), (2, 9), (4, 7), (5, 6))): u[pads[0]] += net; u[pads[1]] += net
    u[3] += gnd; u[8] += gnd


def io_esd(ref, *nets):
    """TPD4E05U06 (5.5 V) for slow lines, wired flow-through like ss_esd; an unused channel goes to ground"""
    u = part("Power_Protection", "TPD4E05U06DQA", ref, "TPD4E05U06", "Package_SON:USON-10_2.5x1.0mm_P0.5mm", LCSC="C138714", MPN="TPD4E05U06DQAR")
    for net, pads in zip(nets, ((1, 10), (2, 9), (4, 7), (5, 6))): u[pads[0]] += net; u[pads[1]] += net
    u[3] += gnd; u[8] += gnd


def power():
    with block("Power"):
        note("12 V comes in, one converter makes 5 V, and 5 V feeds everything else: the USB ports, the 1.1 V converter for the hub core and the 3.3 V regulator.",
             "Worst case is 4 A on 5 V (four ports at 0.9 A plus the hub), which is about 1.9 A from the 12 V adapter.")
        section("12 V input: fuse, clamp, reverse protection")
        note("Read left to right: jack, 3 A fuse, reverse-polarity switch Q101, clamp D101.",
             "Q101 blocks a reversed adapter. With the right polarity its body diode conducts first, then R101 pulls the gate to 0 V and turns it fully on.",
             "D101 clamps spikes. It sits after Q101 so a reversed adapter does not blow the fuse. C101 damps the ringing when a live plug goes in.")
        j = part("kvm", "Barrel_Jack_Feed", "J101", "12V 2.5A", "Connector_BarrelJack:BarrelJack_Wuerth_6941xx301002", LCSC="C5441017", MPN="694106301002",
                 Notes="5.5 x 2.1 mm, centre positive")
        j[1] += vj; j[2] += gnd; j[3] += gnd
        f = part("kvm", "Fuse_Feed", "F101", "3A 63V", "Fuse:Fuse_1206_3216Metric", LCSC="C136347", MPN="JFC1206-1300FS")
        f[1] += vj; f[2] += vf
        d = part("Device", "D_TVS", "D101", "SMBJ15A", "Diode_SMD:D_SMB", LCSC="C83846", MPN="SMBJ15A",
                 Notes="unidirectional, cathode (pad 1) to 12V, behind the reverse switch so a reversed adapter does not blow the fuse")
        waive("standoff: D101", "24.4 V is this part's own clamp level; the adapter stays under 12.6 V, below its 15 V working voltage")
        d[1] += v12; d[2] += gnd
        q = part("kvm", "AO4407A", "Q101", "AO4407A", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", LCSC="C16072", MPN="AO4407A",
                 Notes="reverse-polarity switch: body diode conducts first, then the gate at 0 V turns it on")
        gt = Net("PFET_G"); volts(24.4, gt)
        q["D"] += vf; q["S"] += v12; q["G"] += gt
        r("R101", "100k", gt, gnd, serves="Q101.G")
        cb = part("Device", "C_Polarized", "C101", "100u 25V", "Capacitor_SMD:CP_Elec_6.3x7.7", LCSC="C72477", MPN="RVT1E101M0607",
                  Notes="damps the adapter cable at hot plug")
        cb[1] += v12; cb[2] += gnd

        draw_as("feed", "J101", out="1", series=["F101", ["Q101", "D", "S", "G", "R101"]], shunt=["D101", "C101"])

        section("5 V 4 A buck")
        note("Steps 12 V down to 5 V at 500 kHz. The part can do 6 A, so at 4 A it stays cooler.",
             "R108 and R109 hold it off until the input passes about 7 V, and keep the enable pin (6 V limit) at 2 V.",
             "R102 and R103 set the output: 0.6 V x (1 + 73.2k / 10k) = 4.99 V. R110 and C115 speed up its answer to a load step (TI's table 4).",
             "Layout: C102, C103 and C104 must sit right at the VIN and ground pins. That loop is what rings.")
        u = part("kvm", "TPS56637", "U101", "TPS56637", "kvm:Texas_RPA0010A_VQFN-HR-10_3x3mm_P0.5mm", LCSC="C841386", MPN="TPS56637RPAR",
                 Notes="6 A part run at 4 A: 26 + 12 mohm switches keep it cool")
        sw = declare(Net("SW5"), kind="switching", current_a=4.0, swing_v=12.6, edge_ns=3, max_v=24.4)
        bst, fb, en, ff, pg = Net("BOOT5"), declare(Net("FB5"), kind="sensitive", max_v=0.7), Net("EN5"), Net("FF5"), Net("PG5")
        u["VIN"] += v12; u["EN"] += en; u["PGND"] += gnd; u["AGND"] += gnd; u["MODE"] += gnd     # MODE low: skips pulses at light load
        u["SW"] += sw; u["BOOT"] += bst; u["FB"] += fb; u["PG"] += pg; u["NC"] += NC
        volts(29.9, bst); volts(5.5, pg); volts(5.5, ff); volts(4.2, en); across(5.5, "C105")
        c("C102", "220n50", v12, serves="U101.VIN"); c("C103", "10u50", v12, serves="U101.VIN"); c("C104", "10u50", v12, serves="U101.VIN")
        c("C105", "100n", bst, sw, serves="U101.BOOT")
        r("R108", "100k", v12, en, serves="U101.EN"); r("R109", "20k", en, gnd, serves="U101.EN")   # on at about 7 V; the pin takes 6 V
        l = part("kvm", "L_Feed", "L101", "3.3u 11A", "Inductor_SMD:L_Changjiang_FXL1040", LCSC="C167229", MPN="FXL1040-3R3-M")
        l[1] += sw; l[2] += v5
        r("R102", "73.2k", v5, fb, serves="U101.FB"); r("R103", "10k", fb, gnd, serves="U101.FB")
        r("R110", "20k", v5, ff, serves="C115.1"); c("C115", "100p", ff, fb, serves="U101.FB")       # feed-forward, TI table 4 and figure 17
        waive("exclusive: Power/5V", "C115 and R110 are the feed-forward path of TI table 4; no direct current flows in them")
        for k in range(107, 111): c(f"C{k}", "22u", v5, serves="L101.2")
        hot_loop("HL_5V", v12, gnd, ["U101.VIN", "U101.PGND"], ["C102", "C103", "C104"])
        expect("5V", "VFB * (1 + Rtop / Rbot)", 4.99, 0.02, "V", at="U101.FB", VFB="TPS56637.VFB", Rtop="R102", Rbot="R103")
        heat("U101", 1.1, "20 W out at 93.3 % (TI SLVSEG1A figure 18, 12 V in, 4 A) loses 1.4 W; the test board's inductor takes about 0.3 W of it",
             pads=(6, 8, 9))      # HotRod package: the two switches sit on the VIN, SW and PGND bars
        heat("L101", 0.3, "11.8 mohm at 4 A, plus 0.1 W for the core")
        draw_as("buck", "U101", en="EN", en_div=["R108", "R109"], ff=["R110", "C115"], vin="VIN", sw="SW", fb="FB", div=["R102", "R103"], bst="BOOT", boot="C105", inductor="L101",
                cin=["C102", "C103", "C104"], cout=["C107", "C108", "C109", "C110"])

        section("1.1 V hub core buck")
        note("Powers only the hub's core: 1.1 V, about 0.8 A.",
             "Its enable is tied to 3V3 because the hub wants 3.3 V up before 1.1 V.",
             "R104 and R105 set the output: 0.768 V x (1 + 4.3k / 10k) = 1.1 V. The switch pin takes 19 V, so spikes on this 5 V supply are far below its limit.")
        u = part("Regulator_Switching", "TPS562200", "U102", "TPS562201", "Package_TO_SOT_SMD:SOT-23-6", LCSC="C90061", MPN="TPS562201DDCR",
                 Notes="19 V switch pin on a 5 V supply: room for the switching spike. Same pins as the TPS562200 symbol")
        s1 = declare(Net("SW1V1"), kind="switching", current_a=0.8, swing_v=5.5, edge_ns=3, max_v=5.5)
        f1, b1 = declare(Net("FB1V1"), kind="sensitive", max_v=0.9), Net("BOOT1V1"); volts(11.0, b1); across(5.5, "C116")
        u["VIN"] += v5; u["EN"] += v3v3; u["GND"] += gnd; u["SW"] += s1; u["VFB"] += f1; u["VBST"] += b1     # EN from 3V3: the hub wants 3.3 V first
        c("C111", "10u", v5, serves="U102.VIN"); c("C116", "100n", b1, s1, serves="U102.VBST")
        l = part("kvm", "L_Feed", "L102", "2.2u 4.5A", "Inductor_SMD:L_Changjiang_FXL0420", LCSC="C167206", MPN="FXL0420-2R2-M")
        l[1] += s1; l[2] += v1v1
        r("R104", "4.3k", v1v1, f1, serves="U102.VFB"); r("R105", "10k", f1, gnd, serves="U102.VFB")
        c("C112", "22u", v1v1, serves="L102.2")
        hot_loop("HL_1V1", v5, gnd, ["U102.VIN", "U102.GND"], ["C111"])
        expect("1V1", "VFB * (1 + Rtop / Rbot)", 1.1, 0.02, "V", at="U102.VFB", VFB="TPS562201.VFB", Rtop="R104", Rbot="R105")
        heat("U102", 0.15, "0.86 W out at about 85 %"); heat("L102", 0.04, "58 mohm at 0.8 A")
        draw_as("buck", "U102", vin="VIN", sw="SW", fb="VFB", div=["R104", "R105"], bst="VBST", boot="C116", inductor="L102", cin=["C111"], cout=["C112"])

        section("3.3 V LDO and power LED")
        note("Clean 3.3 V for the switches, the hub's I/O and the controller: only 0.15 A, so a linear regulator is enough.",
             "D102 lights when 5 V is up. PG5 is the 5 V converter's power-good output, pulled up here as a test point.")
        u = part("Regulator_Linear", "AP7361C-33E", "U103", "AP7361C-33E", "Package_TO_SOT_SMD:SOT-223-3_TabPin2", LCSC="C500795", MPN="AP7361C-33E-13")
        u["VI"] += v5; u["GND"] += gnd; u["VO"] += v3v3
        c("C113", "10u", v5, serves="U103.VI"); c("C114", "10u", v3v3, serves="U103.VO")
        heat("U103", 0.27, "(5.1 - 3.3) V x 0.15 A")
        r("R106", "10k", v3v3, pg)
        la = Net("LED_PWR_A"); volts(5.5, la)
        r("R107", "1k", v5, la); led("D102", "green", la)


def led(ref, col, a):
    lc = {"green": ("C965804", "XL-1608UGC-04"), "blue": ("C965807", "XL-1608UBC-04")}[col]
    d = part("Device", "LED", ref, col, "LED_SMD:LED_0603_1608Metric", LCSC=lc[0], MPN=lc[1]); d["A"] += a; d["K"] += gnd


def hub(up_tx, up_rx, up_d, dn, en, flt, rst, vb, gr):
    """TUSB8041: upstream from the USB switch, four downstream ports, individual power switching, no EEPROM"""
    with block("Hub"):
        note("One computer connection in, four device ports out. This page has only the hub; the connectors are on USB Computers and USB Devices.")
        section("TUSB8041")
        note("Four-port USB 3.0 hub. No memory chip: with these pins left open it uses its built-in settings, switches each port's power on its own and offers no battery charging.",
             "The + and - of both SuperSpeed pairs to the computer side are crossed on purpose so the tracks do not have to. USB 3.0 allows it and sorts it out at link-up. USB 2.0 (UM_D) does not, so that pair is straight.",
             "Every supply pin has its own 100 nF capacitor; C265 to C267 are the shared 10 uF ones.",
             "R201 sets the transmitter current; the hub needs exactly 9.53k 1 %.",
             "R203 and C272 hold the hub in reset for about 40 ms after 3.3 V comes up (TI wants at least 3 ms after both supplies are good). The controller can also pull HUB_RST low.",
             "HUB_ON tells the hub a computer is there. R205 pulls it high, so the hub runs with no firmware; low makes the hub let go of the computer before a switch.")
        u = part("Interface_USB", "TUSB8041", "U201", "TUSB8041I", "Package_DFN_QFN:QFN-64-1EP_9x9mm_P0.5mm_EP6x6mm_ThermalVias", LCSC="C544686", MPN="TUSB8041IRGCR")
        u["VSS"] += gnd; u["VDD"] += v1v1; u["VDD33"] += v3v3; u["NC"] += NC; u["TEST"] += NC
        u["SDA/SMBDAT", "SCL/SMBCLK", "SMBUSz/SS_SUSPEND", "FULLPWRMGMTz/SMBA1/SS_UP", "PWRCTL_POL", "GANGED/SMBA2/HS_UP", "AUTOENz/HS_SUSPEND"] += NC
        u["USB_SSTXM_UP"] += up_tx[0]; u["USB_SSTXP_UP"] += up_tx[1]          # both upstream pairs are swapped P/N on
        u["USB_SSRXM_UP"] += up_rx[0]; u["USB_SSRXP_UP"] += up_rx[1]          # purpose: see the module docstring
        u["USB_DP_UP"] += up_d[0]; u["USB_DM_UP"] += up_d[1]
        for k in range(1, 5):
            tx, rx, d = dn[k - 1]
            u[f"USB_SSTXP_DN{k}"] += tx[0]; u[f"USB_SSTXM_DN{k}"] += tx[1]; u[f"USB_SSRXP_DN{k}"] += rx[0]; u[f"USB_SSRXM_DN{k}"] += rx[1]
            u[f"USB_DP_DN{k}"] += d[0]; u[f"USB_DM_DN{k}"] += d[1]
            u[f"PWRCTL{k}/BATEN{k}"] += en[k - 1]; u[f"OVERCUR{k}z"] += flt[k - 1]
        for i, pad in enumerate((5, 8, 13, 21, 28, 31, 51, 57)): c(f"C25{i}", "100n", v1v1, serves=f"U201.{pad}")
        for i, pad in enumerate((16, 34, 52, 63)): c(f"C26{i}", "100n", v3v3, serves=f"U201.{pad}")
        c("C265", "10u", v1v1, serves="U201.28", within_mm=8); c("C266", "10u", v1v1, serves="U201.57", within_mm=8); c("C267", "10u", v3v3, serves="U201.63", within_mm=10)
        heat("U201", 1.0, "0.78 A at 1.1 V plus 49 mA at 3.3 V (TI SLLSEE4 supply table, four SuperSpeed devices)")

        r1 = declare(Net("USB_R1"), kind="sensitive", max_v=3.6); u["USB_R1"] += r1
        r("R201", "9.53k", r1, gnd, serves="U201.USB_R1", Notes="1 %, sets the transmitter current")
        xi, xo = declare(Net("XI"), kind="sensitive", max_v=2.0), declare(Net("XO"), kind="sensitive", max_v=2.0)
        u["XI"] += xi; u["XO"] += xo
        section("Crystal")
        note("24 MHz clock for the hub. C270 and C271 of 18 pF, with about 3 pF of track, give the 12 pF the crystal asks for.",
             "R202 on the hub's own drawing starts the oscillator. Keep the tracks short and away from the fast pairs.")
        y = part("Device", "Crystal_GND24", "Y201", "24MHz 12pF", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", LCSC="C70590", MPN="X322524MOB4SI")
        y[1] += xi; y[3] += xo; y["G"] += gnd
        r("R202", "1M", xi, xo, serves="U201.XI"); c("C270", "18p", xi, serves="Y201.1"); c("C271", "18p", xo, serves="Y201.3")
        expect("crystal load", "Ca * Cb / (Ca + Cb) + 3", 12, 0.08, "pF", Ca="C270", Cb="C271")
        section("TUSB8041")
        u["GRSTz"] += gr; volts(3.6, gr, rst)
        r("R203", "10k", v3v3, gr); c("C272", "4.7u", gr, serves="U201.GRSTz", within_mm=10); r("R204", "1k", rst, gr)
        vd = Net("HUB_VBUS"); u["USB_VBUS"] += vd; volts(0.8, vd); volts(3.6, vb)
        r("R205", "10k", v3v3, vb, Notes="blank firmware: hub sees an upstream port")
        r("R206", "47k", vb, vd); r("R207", "10k", vd, gnd, serves="U201.USB_VBUS")


def usbc(port, k, tx, rx, d, vb, source):
    """One USB-C port: receptacle, protection, and an HD3SS3220 that reads which way up the plug is and joins the matching
    SuperSpeed contacts to tx / rx (the names as this board sees them: tx goes out to the cable).
    port: part number prefix (30 computers, 40 devices); source: True feeds the cable, False is fed by it."""
    b = f"{port[0]}{k}"; n = ("P" if source else "U") + str(k)
    j = part("Connector", "USB_C_Receptacle", f"J{port}{k}", "USB-C", "Connector_USB:USB_C_Receptacle_Molex_105450-0101", LCSC="C134092", MPN="1054500101")
    m = part("kvm", "HD3SS3220", f"U{b}4", "HD3SS3220", "Package_DFN_QFN:Texas_RNH0030A_WQFN-30-1EP_2.5x4.5mm_P0.4mm_EP1.2x3.2mm_ThermalVias", LCSC="C701817", MPN="HD3SS3220IRNHR")
    j["GND"] += gnd; j["SHIELD"] += gnd; j["VBUS"] += vb; j["SBU1"] += NC; j["SBU2"] += NC; j["D+"] += d[0]; j["D-"] += d[1]
    m["VDD5"] += v5; m["VCC33"] += v3v3; m["GND"] += gnd; m["ENn_CC"] += gnd; m["ENn_MUX"] += gnd
    h = (1, 0) if source else (0, 1)                             # + and - as the tracks from the hub arrive, see the note on polarity
    m["TX+"] += tx[h[0]]; m["TX-"] += tx[h[1]]; m["RX+"] += rx[h[0]]; m["RX-"] += rx[h[1]]
    m["ADDR", "CURRENT_MODE", "DIR", "INT_N/OUT3", "VCONN_FAULT_N", "SDA/OUT1", "SCL/OUT2"] += NC
    cc = Net(f"{n}_CC1"), Net(f"{n}_CC2"); volts(5.5, *cc); m["CC1"] += cc[0]; m["CC2"] += cc[1]; j["CC1"] += cc[0]; j["CC2"] += cc[1]
    side = []
    for q in (1, 2):                                             # q = 1: plug one way up, 2: the other
        t, x, y = pair(f"{n}_TX{q}", 1.4), pair(f"{n}_MT{q}", 1.4), pair(f"{n}_RX{q}", 1.4); side.append((t, y))
        j[f"TX{q}+"] += t[0]; j[f"TX{q}-"] += t[1]; j[f"RX{q}+"] += y[0]; j[f"RX{q}-"] += y[1]
        g = (1, 0) if q == 1 else (0, 1)                         # the receptacle mirrors + and - between its two lanes, the switch does not
        m[f"TX{q}+"] += x[g[0]]; m[f"TX{q}-"] += x[g[1]]; m[f"RX{q}+"] += y[g[0]]; m[f"RX{q}-"] += y[g[1]]
        c(f"C{b}{2 * q + 1}", "100n", x[0], t[0]); c(f"C{b}{2 * q + 2}", "100n", x[1], t[1])
    ss_esd(f"U{b}1", side[0][1], side[0][0]); io_esd(f"U{b}2", cc[0], d[0], d[1], cc[1]); ss_esd(f"U{b}3", side[1][1][::-1], side[1][0][::-1])
    c(f"C{b}7", "100n", v5, serves=f"U{b}4.VDD5"); c(f"C{b}8", "100n", v3v3, serves=f"U{b}4.VCC33")
    vd, po = Net(f"{n}_VDET"), Net(f"{n}_PORT"); volts(4.0, vd); volts(5.5, po); m["VBUS_DET"] += vd; m["PORT"] += po
    r(f"R{b}3", "910k", vb, vd, serves=f"U{b}4.VBUS_DET")
    r(f"R{b}4", "10k", po, v5 if source else gnd)
    return m


def upstream(k, tx, rx, d, sense):
    """USB-C port for computer k. Its 5 V is only measured; it powers nothing."""
    with block("USB Computers"):
        section(f"Computer {k} USB-C port")
        note("Plugs into the computer. The board acts as the device and never powers this cable.",
             f"The plug can go in either way up. U3{k}4 reads CC1 and CC2, finds which way, and connects that side's fast pairs.",
             f"R3{k}4 to ground tells U3{k}4 it is the device end. R3{k}3 lets it see the computer's 5 V (TI asks for 900k).",
             f"R3{k}1 and R3{k}2 halve the computer's 5 V for the controller: about 2.5 V means the cable is in and the computer is on.",
             "+ and - of the pairs named 1 (and of the device ports' hub side) swap at the switch chip so that no tracks cross. USB 3.0 detects and corrects this on its own.",
             f"C3{k}3 to C3{k}6 block DC on the two pairs this board sends. The computer has its own on the other two.",
             f"U3{k}1, U3{k}2 and U3{k}3 take static discharge at the connector.")
        vb = Net(f"U{k}_VBUS"); volts(5.5, vb, normal=5.25)
        m = usbc("30", k, tx, rx, d, vb, source=False); m["ID"] += NC
        c(f"C3{k}1", "1u", vb, serves=f"J30{k}.A4", within_mm=12)
        r(f"R3{k}1", "100k", vb, sense); r(f"R3{k}2", "100k", sense, gnd); c(f"C3{k}2", "100n", sense); volts(2.8, sense)


def usb_switch(p1, p2, com, sel, oe):
    with block("USB Computers"):
        note("Two computers in, one hub out. Each computer port sorts out the plug direction, then U301 picks the computer.")
        section("USB 2:1 switch")
        note("Joins one computer's three pairs (send, receive, USB 2.0) to the hub. It is only a set of contacts and changes nothing in the signal.",
             "USB_SEL low = computer 1, high = computer 2. R301 pulls it low, so a board with no firmware shows computer 1.",
             "USB_OE_N high disconnects USB 2.0, which makes the computer see an unplug. R302 keeps it connected by default.")
        u = part("Interface_USB", "HD3SS6126", "U301", "HD3SS6126", "Package_DFN_QFN:WQFN-42-1EP_3.5x9mm_P0.5mm_EP2.05x7.55mm_ThermalVias", LCSC="C701818", MPN="HD3SS6126RUAR")
        for side, (tx, rx, d) in (("B", p1), ("C", p2), ("A", com)):
            u[f"SS{side}0(p)"] += tx[0]; u[f"SS{side}0(n)"] += tx[1]; u[f"SS{side}1(n)"] += rx[1]; u[f"SS{side}1(p)"] += rx[0]
            u[f"HS{side}(p)"] += d[0]; u[f"HS{side}(n)"] += d[1]
        u["VDD"] += v3v3; u["GND"] += gnd; u["EPAD"] += gnd; u["SEL"] += sel; u["HS_~{OE}"] += oe
        for q in (1, 2, 3, 4, 5, 18, 35, 36, 37, 38, 39, 40, 41, 42): u[q] += NC
        c("C301", "100n", v3v3, serves="U301.13"); c("C302", "100n", v3v3, serves="U301.20"); c("C303", "100n", v3v3, serves="U301.30"); c("C304", "1u", v3v3, serves="U301.30", within_mm=6)
        r("R301", "10k", sel, gnd, Notes="low = port B = computer 1"); r("R302", "10k", oe, gnd, Notes="low = USB 2.0 pair connected"); volts(3.6, sel, oe)


def devices(dn, en, flt):
    """four USB-C device ports, each with its own 5 V switch channel (two TPS2561) that turns on only once a device is seen"""
    with block("USB Devices"):
        note("Four USB-C ports for a keyboard, a mouse and two more devices. All four are wired the same way; the first digit after the 4 is the port.",
             "5 V reaches a port only when two things agree: the hub allows it (PWR_EN), and the port's own chip has seen a device plugged in (ID goes low).")
        vbs = [declare(Net(f"P{k}_VBUS"), kind="power", current_a=0.9, max_v=5.5, normal_v=5.2) for k in range(1, 5)]
        ons = [Net(f"P{k}_ON") for k in range(1, 5)]
        for k in range(1, 5):
            section(f"Device port {k}")
            tx, rx, d = dn[k - 1]; vb = vbs[k - 1]
            note(f"U4{k}4 finds which way up the plug is from CC1 and CC2 and connects that side's fast pairs to the hub.",
                 f"R4{k}4 to 5 V tells it this is the host end. CURRENT_MODE left open offers the cable 900 mA.",
                 f"Q4{k}1 is the and-gate: with ID low it passes the hub's PWR_EN{k} on to the power switch. R4{k}1 keeps the port off otherwise.",
                 f"C4{k}3 to C4{k}6 block DC on the two pairs this board sends; the device has its own on the other two.",
                 f"C4{k}1 holds the port's 5 V up when a device is plugged in (USB asks for at least 120 uF per hub).",
                 f"R4{k}7 empties it when the port is switched off: below 0.8 V in about 0.5 s, USB-C allows 0.65 s.")
            m = usbc("40", k, tx, rx, d, vb, source=True)
            idn = Net(f"P{k}_ID"); volts(3.6, idn, ons[k - 1], en[k - 1], flt[k - 1]); m["ID"] += idn; r(f"R4{k}5", "100k", v3v3, idn)
            c(f"C4{k}9", "10u", v5, serves=f"U4{k}4.VDD5", within_mm=6)
            q = part("Transistor_FET", "AO3401A", f"Q4{k}1", "AO3401A", "Package_TO_SOT_SMD:SOT-23", LCSC="C15127", MPN="AO3401A")
            q["G"] += idn; q["S"] += en[k - 1]; q["D"] += ons[k - 1]
            r(f"R4{k}1", "47k", ons[k - 1], gnd); r(f"R4{k}6", "47k", en[k - 1], gnd, Notes="battery-charging strap 0 while the hub is in reset")
            cb = part("Device", "C_Polarized", f"C4{k}1", "100u 16V", "Capacitor_SMD:CP_Elec_6.3x5.4", LCSC="C37308", MPN="RVT1C101M0605"); cb[1] += vb; cb[2] += gnd
            c(f"C4{k}2", "100n", vb, serves=f"J40{k}.A4", within_mm=12)
            r(f"R4{k}7", "2.2k", vb, gnd, Notes="empties the port's 100 uF in about 0.5 s after the switch opens")
        for s in (1, 2):
            section(f"5 V switches for ports {2 * s - 1} and {2 * s}")
            note(f"One chip, two switches. R40{s} (51k) limits each port to 1.1 A nominal, at least 0.98 A, so a short on one port cannot pull the others down.",
                 "A tripped port pulls its OC line low, and the hub reports it to the computer.")
            u = part("Interface_USB", "TPS2561", f"U40{s}", "TPS2561", "Package_SON:VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm_ThermalVias", LCSC="C140303", MPN="TPS2561DRCR")
            il = Net(f"ILIM{s}"); volts(5.5, il); u["ILM"] += il; r(f"R40{s}", "51k", il, gnd, serves=f"U40{s}.ILM", Notes="0.98 A minimum, 1.1 A nominal per port")
            u["IN"] += v5; u["GND"] += gnd; u["PAD"] += gnd
            c(f"C40{s}", "100n", v5, serves=f"U40{s}.IN"); c(f"C40{s + 2}", "10u", v5, serves=f"U40{s}.IN", within_mm=6)
            heat(f"U40{s}", 0.08, "two channels, 44 mohm at 0.9 A")
            for m in (1, 2):
                k = 2 * (s - 1) + m; u[f"OUT{m}"] += vbs[k - 1]; u[f"EN{m}"] += ons[k - 1]; u[f"~{{FAULT{m}}}"] += flt[k - 1]; r(f"R4{k}2", "10k", v3v3, flt[k - 1])


def hdmi_conn(ref, t, ctl, v, title):
    """HDMI receptacle with TMDS arrays (two pairs each) and a 5.5 V array on DDC, HPD and CEC. t = pairs D2, D1, D0, CK"""
    n = int(ref[-1]); section(title)
    j = part("kvm", "HDMI_A_Sink", ref, "HDMI-A", "Connector_Video:HDMI_A_Molex_208658-1001_Horizontal", LCSC="C916313", MPN="2086581001")
    for q, x in zip(("D2", "D1", "D0", "CK"), t): j[q + "+"] += x[0]; j[q + "-"] += x[1]; j[q + "S"] += gnd
    j["GND"] += gnd; j["SH"] += gnd; j["UTILITY"] += NC; j["+5V"] += v
    for q, x in ctl.items(): j[q] += x
    ss_esd(f"U5{n}1", t[0], t[1]); ss_esd(f"U5{n}2", t[2], t[3])
    io_esd(f"U5{n}3", ctl["CEC"], ctl["SCL"], ctl["SDA"], ctl["HPD"])
    volts(5.5, *ctl.values(), normal=5.3)
    waive(f"ground: supply pin {ref}", "HDMI pair shields are grounds, the symbol types them as supplies")
    waive(f"bus: {ref}", "each computer's DDC runs from the connector to the switch only; the switch's pins are named SCL_A, SCL_B")


def notes_hdmi(k):
    section(f"HDMI from computer {k}")
    note(f"R5{k}1 and R5{k}2 halve the computer's 5 V for the controller, so it knows the cable is in and the computer is on.",
         f"R5{k}3 pulls HPD low when this computer is not selected, so it sees no monitor instead of a floating line.",
         f"U5{k}1 and U5{k}2 protect the picture pairs, U5{k}3 the slow lines.")


def hdmi(sel, en, sense):
    with block("HDMI"):
        note("Two computers in, one monitor out. H1 and H2 are the computers, HO is the monitor. D2, D1, D0 are the picture pairs and CK is the clock pair.",
             "DDC (SCL, SDA) is how the computer reads what the monitor can do, HPD tells it a monitor is there, CEC is remote control. All switch together with the picture.")
        t = {s: [pair(f"{s}_{q}", 3.6) for q in ("D2", "D1", "D0", "CK")] for s in ("H1", "H2", "HO")}
        ctl = {s: {q: Net(f"{s}_{q}") for q in ("SCL", "SDA", "HPD", "CEC")} for s in t}
        for k in (1, 2):
            v = Net(f"H{k}_5V"); volts(5.5, v, normal=5.3)
            notes_hdmi(k); hdmi_conn(f"J50{k}", t[f"H{k}"], ctl[f"H{k}"], v, f"HDMI from computer {k}")
            r(f"R5{k}1", "100k", v, sense[k - 1]); r(f"R5{k}2", "100k", sense[k - 1], gnd); c(f"C5{k}1", "100n", sense[k - 1]); volts(2.8, sense[k - 1])
            r(f"R5{k}3", "100k", ctl[f"H{k}"]["HPD"], gnd, Notes="hot-plug reads low at the computer that is not selected")
        v = declare(Net("HO_5V"), kind="power", current_a=0.3, max_v=5.5, normal_v=5.2)
        section("HDMI to the monitor")
        note("U505 feeds the monitor's 5 V pin. It limits the current and stops a powered monitor from feeding this board.",
             "HDMI_EN turns it on together with the HDMI switch. The controller can pull it low for a moment so the monitor and the computers see a clean unplug.",
             "U531 and U532 protect the picture pairs, U533 the slow lines.")
        hdmi_conn("J503", t["HO"], ctl["HO"], v, "HDMI to the monitor")
        s = part("Power_Management", "TPS2051CDBV", "U505", "TPS2051C", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C129581", MPN="TPS2051CDBVR",
                 Notes="monitor's 5 V: current limited, and blocks back-feed")
        s["IN"] += v5; s["EN"] += en; s["GND"] += gnd; s["OUT"] += v; s["~{FLT}"] += NC
        c("C501", "1u", v5, serves="U505.IN"); c("C502", "10u", v, serves="U505.OUT")
        section("HDMI 2:1 switch")
        note("Twelve contacts that join computer 1 (port A) or computer 2 (port B) to the monitor. Good to HDMI 2.0, 4K at 60 Hz.",
             "HDMI_SEL low = computer 1, high = computer 2. R501 pulls it low and R502 enables the chip, so a board with no firmware shows computer 1.",
             "SEL1 is tied high so that SEL2 switches the picture pairs and the slow lines together.")
        u = part("kvm", "TS3DV642", "U501", "TS3DV642", "Package_DFN_QFN:WQFN-42-1EP_3.5x9mm_P0.5mm_EP2.05x7.55mm_ThermalVias", LCSC="C157482", MPN="TS3DV642A0RUAR")
        for i in range(4):
            for s, x in (("HO", ""), ("H1", "A"), ("H2", "B")): u[f"D{i}+{x}"] += t[s][i][0]; u[f"D{i}-{x}"] += t[s][i][1]
        for q in ("SCL", "SDA", "HPD", "CEC"):
            u[q] += ctl["HO"][q]; u[q + "_A"] += ctl["H1"][q]; u[q + "_B"] += ctl["H2"][q]
        u["VCC"] += v3v3; u["GND"] += gnd; u["SEL1"] += v3v3; u["SEL2"] += sel; u["EN"] += en; u["NC"] += NC
        c("C503", "100n", v3v3, serves="U501.VCC"); c("C504", "1u", v3v3, serves="U501.VCC", within_mm=6)
        r("R501", "10k", sel, gnd, Notes="low = port A = computer 1"); r("R502", "10k", v3v3, en); volts(3.6, sel, en)


def control(io, rst):
    with block("Control"):
        note("A small microcontroller reads the button and tells both switches which computer to use. The board also works with a blank controller: it then stays on computer 1.")
        section("Controller")
        note("Inputs: button, and one line per cable that says it is plugged in and live (U1_SNS, U2_SNS, H1_SNS, H2_SNS).",
             "Outputs: USB_SEL and HDMI_SEL pick the computer; HUB_ON, HUB_RST and USB_OE_N make the change look like a clean unplug and replug to Windows or macOS.")
        u = part("MCU_ST_STM32G0", "STM32G030F6Px", "U601", "STM32G030F6P6", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", LCSC="C529330", MPN="STM32G030F6P6TR")
        nrst, dio, clk, btn, l1, l2 = (Net(n) for n in ("NRST", "SWDIO", "SWCLK", "BTN", "LED1", "LED2"))
        u["VDD"] += v3v3; u["VSS"] += gnd; u["NRST"] += nrst
        for pin, net in ((7, "U1_SNS"), (8, "U2_SNS"), (9, "H1_SNS"), (10, "H2_SNS"), (11, "USB_SEL"), (12, "USB_OE_N"), (13, "HUB_RST"), (14, "HUB_ON"),
                         (15, "HDMI_SEL"), (16, "HDMI_EN")): u[pin] += io[net]
        u[17] += l1; u[20] += l2; u[1] += btn; u[2] += NC; u[3] += NC; u["PA13"] += dio; u[19] += clk
        c("C601", "100n", v3v3, serves="U601.VDD"); c("C602", "10u", v3v3, serves="U601.VDD", within_mm=6); c("C603", "100n", nrst, serves="U601.NRST")
        volts(3.6, nrst, dio, clk, btn, l1, l2)
        section("Button, remote button, LEDs, SWD")
        note("SW601 or a switch wired to J602 pulls BTN low. R601 and C604 filter the contact bounce (about 1 ms).",
             "R605 protects the controller from what comes in on the remote button's wire.",
             "D601 is lit for computer 1, D602 for computer 2.",
             "J601 is for loading firmware with an ST-Link: 3V3, clock, ground, data, reset.")
        s = part("Switch", "SW_Push", "SW601", "SELECT", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", LCSC="C318884", MPN="TS-1187A-B-A-B")
        s[1] += btn; s[2] += gnd
        r("R601", "10k", v3v3, btn); c("C604", "100n", btn)
        j = part("Connector_Generic", "Conn_01x02", "J602", "REMOTE", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", LCSC="", MPN="2.54 mm header 1x2"); rem = Net("REMOTE"); volts(3.6, rem); j[1] += rem; j[2] += gnd; r("R605", "1k", rem, btn)
        j = part("Connector_Generic", "Conn_01x05", "J601", "SWD", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical", LCSC="", MPN="2.54 mm header 1x5")
        j[1] += v3v3; j[2] += clk; j[3] += gnd; j[4] += dio; j[5] += nrst
        a1, a2 = Net("LED1_A"), Net("LED2_A"); volts(3.6, a1, a2)
        r("R602", "1k", l1, a1); r("R603", "1k", l2, a2); led("D601", "blue", a1); led("D602", "blue", a2)
        section("Computer 2 without firmware")
        note("Solder JP601 closed to move both switches to computer 2 on a board with a blank controller. Leave it open otherwise.",
             "R606 and R607 (1k) win against the 10k pull-downs, and the controller can still win against them.")
        f2 = Net("FORCE_2"); volts(3.6, f2)
        jp = part("Jumper", "SolderJumper_2_Open", "JP601", "PC 2", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", LCSC="", MPN="solder jumper", Notes="open: normal; closed: computer 2 with blank firmware")
        jp[1] += v3v3; jp[2] += f2; r("R606", "1k", f2, io["HDMI_SEL"]); r("R607", "1k", f2, io["USB_SEL"])
        section("Test pads")
        note("Bare copper dots for a meter or scope probe. TP608 and TP609 are ground.")
        for i, (net, name) in enumerate(((v12, "12V"), (v5, "5V"), (v3v3, "3V3"), (v1v1, "1V1"), (rst, "GRST"), (io["HDMI_SEL"], "HDMI_SEL"), (io["USB_SEL"], "USB_SEL"), (gnd, "GND"), (gnd, "GND"))):
            part("Connector", "TestPoint", f"TP60{i + 1}", name, "TestPoint:TestPoint_Pad_D1.5mm", LCSC="", MPN="bare copper")[1] += net


io = {n: Net(n) for n in ("U1_SNS", "U2_SNS", "H1_SNS", "H2_SNS", "USB_SEL", "USB_OE_N", "HUB_RST", "HUB_ON", "HDMI_SEL", "HDMI_EN")}
ports = {k: (pair(k + "_TX", 1.4), pair(k + "_RX", 1.4), pair(k + "_D", 3.6)) for k in ("U1", "U2", "UM", "P1", "P2", "P3", "P4")}
dn = [ports[f"P{k}"] for k in range(1, 5)]
en, flt = [Net(f"PWR_EN{k}") for k in range(1, 5)], [Net(f"OC{k}_N") for k in range(1, 5)]
overview("KVM: two computers share one monitor and four USB 3.0 devices", {
    "Computers 1 and 2": (0, 0, "Each needs one HDMI cable and one USB-C cable", 2),
    "USB Computers": (1, 0, "Two USB-C ports and the switch that picks one computer"), "Hub": (2, 0, "USB 3.0 hub: one computer in, four ports out"),
    "USB Devices": (3, 0, "Four USB-C ports with their own 5 V switches"),
    "HDMI": (1, 1, "Two HDMI inputs, the 2:1 switch, one output"), "Control": (2, 1, "Button, lights and the controller that runs both switches"),
    "Power": (3, 1, "12 V to 5 V, then 1.1 V and 3.3 V"), "Monitor": (1, 2, "HDMI 2.0, up to 4K at 60 Hz"), "12 V adapter": (3, 2, "2.5 A barrel plug, centre positive")},
    [("Computers 1 and 2", "USB Computers", "USB 3.0 x2"), ("USB Computers", "Hub", "USB 3.0"), ("Hub", "USB Devices", "USB 3.0 x4"), ("Computers 1 and 2", "HDMI", "HDMI x2"),
     ("HDMI", "Monitor", "HDMI"), ("Control", "HDMI", "HDMI_SEL, HDMI_EN"), ("Control", "Hub", "HUB_ON, HUB_RST"), ("12 V adapter", "Power", "12 V"), ("Power", "USB Devices", "5 V"),
     ("Power", "Control", "3.3 V")],
    ["Press the button: the controller moves the HDMI switch and the USB switch to the other computer together.",
     "USB_SEL and USB_OE_N also run from Control to USB Computers. 5 V, 3.3 V and 1.1 V go to every page that needs them.",
     "Net names: U1, U2 = USB to computer 1, 2. UM = USB between the switch and the hub. P1 to P4 = device ports. H1, H2 = HDMI from computer 1, 2. HO = HDMI out.",
     "Name endings: TX = leaves this board, RX = comes in, D = USB 2.0, SNS = cable is live, SEL = which computer, _N = active when low.",
     "Part numbers: 1xx Power, 2xx Hub, 3xx USB Computers, 4xx USB Devices, 5xx HDMI, 6xx Control. A capacitor drawn 'close to U201.5' must sit at that pin on the board."])
power()
grst = Net("GRST_N")
hub(*ports["UM"], dn, en, flt, io["HUB_RST"], io["HUB_ON"], grst)
upstream(1, *ports["U1"], io["U1_SNS"]); upstream(2, *ports["U2"], io["U2_SNS"])
usb_switch(ports["U1"], ports["U2"], ports["UM"], io["USB_SEL"], io["USB_OE_N"])
devices(dn, en, flt)
hdmi(io["HDMI_SEL"], io["HDMI_EN"], (io["H1_SNS"], io["H2_SNS"]))
control(io, grst)

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out")
    print(len(comps), "parts,", len(nets), "nets")

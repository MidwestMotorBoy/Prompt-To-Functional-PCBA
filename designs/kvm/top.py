"""KVM: two computers share one HDMI monitor and a four-port USB 3.0 hub, with one button.
HDMI side: a TS3DV642 passive switch joins one of two HDMI inputs to the HDMI output (4 TMDS pairs, DDC, HPD, CEC).
USB side: an HD3SS6126 switch joins one of two USB 3.0 Type-B ports to a TUSB8041 hub with four USB 3.0 Type-A ports.
12 V in -> 5 V (LMR33640) -> 1.1 V (TLV62569) and 3.3 V (AP7361C). An STM32G030 reads the button and sequences the switch.
With blank firmware the pull resistors select computer 1 with everything enabled, so the board passes video and USB.
Datasheet facts are in limits/ with their source. Blocks: 1xx power, 2xx hub, 3xx USB computers, 4xx USB devices,
5xx HDMI, 6xx control.

Pin-order choices that keep the pairs from crossing (README, "Pair order"):
  HD3SS6126 port B = computer 1, port C = computer 2; channel 1 carries TX (hub to computer), channel 0 carries RX.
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

R04 = {"100k": ("C25741", "0402WGF1003TCE"), "10k": ("C25744", "0402WGF1002TCE"), "1k": ("C11702", "0402WGF1001TCE"),
       "1M": ("C26083", "0402WGF1004TCE"), "120k": ("C25750", "0402WGF1203TCE"), "24.9k": ("C25874", "0402WGF2492TCE"),
       "9.53k": ("C96273", "0402WGF9531TCE"), "51k": ("C25794", "0402WGF5102TCE"), "47k": ("C25792", "0402WGF4702TCE"),
       "100R": ("C25076", "0402WGF1000TCE")}
CAP = {"100n": ("100n 16V", "0402", "C1525", "CL05B104KO5NNNC"), "1u": ("1u 25V", "0402", "C52923", "CL05A105KA5NQNC"),
       "18p": ("18p 50V", "0402", "C1549", "0402CG180J500NT"), "10u": ("10u 10V", "0603", "C19702", "CL10A106KP8NNNC"),
       "220n50": ("220n 50V", "0603", "C64705", "CL10B224KB8NNNC"), "10u50": ("10u 50V", "1206", "C13585", "CL31A106KBHNNNE"),
       "22u": ("22u 25V", "0805", "C45783", "CL21A226MAQNNNE")}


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
        section("12 V input: fuse, clamp, reverse protection")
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

        section("5 V 4 A buck")
        u = part("Regulator_Switching", "LMR33640DDDA", "U101", "LMR33640DDDA", "Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias", LCSC="C1852154", MPN="LMR33640DDDAR")
        sw = declare(Net("SW5"), kind="switching", current_a=4.0, swing_v=12.6, edge_ns=3, max_v=24.4)
        bst, fb, vcc, pg = Net("BOOT5"), declare(Net("FB5"), kind="sensitive", max_v=1.1), Net("VCC5"), Net("PG5")
        u["VIN"] += v12; u["EN"] += v12; u["GND"] += gnd; u["SW"] += sw; u["BOOT"] += bst; u["FB"] += fb; u["VCC"] += vcc; u["PG"] += pg
        volts(29.9, bst); volts(5.5, vcc); volts(5.5, pg); across(5.5, "C105")
        c("C102", "220n50", v12, serves="U101.VIN"); c("C103", "10u50", v12, serves="U101.VIN"); c("C104", "10u50", v12, serves="U101.VIN")
        c("C105", "100n", bst, sw, serves="U101.BOOT"); c("C106", "1u", vcc, serves="U101.VCC")
        l = part("kvm", "L_Feed", "L101", "3.3u 6A", "Inductor_SMD:L_Bourns_SRP7028A_7.3x6.6mm", LCSC="C913186", MPN="SRP7028A-3R3M")
        l[1] += sw; l[2] += v5
        r("R102", "100k", v5, fb, serves="U101.FB"); r("R103", "24.9k", fb, gnd, serves="U101.FB")
        for k in range(107, 111): c(f"C{k}", "22u", v5, serves="L101.2")
        hot_loop("HL_5V", v12, gnd, ["U101.VIN", "U101.GND"], ["C102", "C103", "C104"])
        expect("5V", "VFB * (1 + Rtop / Rbot)", 5.02, 0.02, "V", at="U101.FB", VFB="LMR33640.VFB", Rtop="R102", Rbot="R103")
        heat("U101", 1.5, "20 W out at about 90 % at 1 MHz from 12 V, less the inductor's share"); heat("L101", 0.5, "30 mohm at 4 A")
        draw_as("buck", "U101", vin="VIN", sw="SW", fb="FB", div=["R102", "R103"], bst="BOOT", boot="C105", inductor="L101",
                cin=["C102", "C103", "C104"], cout=["C107", "C108", "C109", "C110"])

        section("1.1 V hub core buck")
        u = part("Regulator_Switching", "TLV62569DBV", "U102", "TLV62569DBV", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C141836", MPN="TLV62569DBVR")
        s1 = declare(Net("SW1V1"), kind="switching", current_a=0.8, swing_v=5.5, edge_ns=3, max_v=5.5)
        f1 = declare(Net("FB1V1"), kind="sensitive", max_v=0.7)
        u["VIN"] += v5; u["EN"] += v3v3; u["GND"] += gnd; u["SW"] += s1; u["FB"] += f1        # EN from 3V3: the hub wants 3.3 V first
        c("C111", "10u", v5, serves="U102.VIN")
        l = part("kvm", "L_Feed", "L102", "2.2u 4.5A", "Inductor_SMD:L_Changjiang_FXL0420", LCSC="C167206", MPN="FXL0420-2R2-M")
        l[1] += s1; l[2] += v1v1
        r("R104", "100k", v1v1, f1, serves="U102.FB"); r("R105", "120k", f1, gnd, serves="U102.FB")
        c("C112", "22u", v1v1, serves="L102.2")
        hot_loop("HL_1V1", v5, gnd, ["U102.VIN", "U102.GND"], ["C111"])
        expect("1V1", "VFB * (1 + Rtop / Rbot)", 1.1, 0.02, "V", at="U102.FB", VFB="TLV62569.VFB", Rtop="R104", Rbot="R105")
        heat("U102", 0.15, "0.86 W out at about 85 %"); heat("L102", 0.04, "58 mohm at 0.8 A")
        draw_as("buck", "U102", vin="VIN", sw="SW", fb="FB", div=["R104", "R105"], inductor="L102", cin=["C111"], cout=["C112"])

        section("3.3 V LDO and power LED")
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


def hub(up_tx, up_rx, up_d, dn, en, flt, rst, vb):
    """TUSB8041: upstream from the USB switch, four downstream ports, individual power switching, no EEPROM"""
    with block("Hub"):
        section("TUSB8041")
        u = part("Interface_USB", "TUSB8041", "U201", "TUSB8041I", "Package_DFN_QFN:QFN-64-1EP_9x9mm_P0.5mm_EP6x6mm_ThermalVias", LCSC="C544686", MPN="TUSB8041IRGCR")
        u["VSS"] += gnd; u["VDD"] += v1v1; u["VDD33"] += v3v3; u["NC"] += NC; u["TEST"] += NC
        u["SDA/SMBDAT", "SCL/SMBCLK", "SMBUSz/SS_SUSPEND", "FULLPWRMGMTz/SMBA1/SS_UP", "PWRCTL_POL", "GANGED/SMBA2/HS_UP", "AUTOENz/HS_SUSPEND"] += NC
        ht = pair("UH_TX", 1.4)
        u["USB_SSTXM_UP"] += ht[0]; u["USB_SSTXP_UP"] += ht[1]                # both upstream pairs are swapped P/N on
        u["USB_SSRXM_UP"] += up_rx[0]; u["USB_SSRXP_UP"] += up_rx[1]          # purpose: see the module docstring
        u["USB_DP_UP"] += up_d[0]; u["USB_DM_UP"] += up_d[1]
        c("C201", "100n", ht[0], up_tx[0]); c("C202", "100n", ht[1], up_tx[1])
        for k in range(1, 5):
            h = pair(f"HD{k}_TX", 1.4); tx, rx, d = dn[k - 1]
            u[f"USB_SSTXP_DN{k}"] += h[0]; u[f"USB_SSTXM_DN{k}"] += h[1]; u[f"USB_SSRXP_DN{k}"] += rx[0]; u[f"USB_SSRXM_DN{k}"] += rx[1]
            u[f"USB_DP_DN{k}"] += d[0]; u[f"USB_DM_DN{k}"] += d[1]
            c(f"C2{k}1", "100n", h[0], tx[0]); c(f"C2{k}2", "100n", h[1], tx[1])
            u[f"PWRCTL{k}/BATEN{k}"] += en[k - 1]; u[f"OVERCUR{k}z"] += flt[k - 1]
        for i, pad in enumerate((5, 8, 13, 21, 28, 31, 51, 57)): c(f"C25{i}", "100n", v1v1, serves=f"U201.{pad}")
        for i, pad in enumerate((16, 34, 52, 63)): c(f"C26{i}", "100n", v3v3, serves=f"U201.{pad}")
        c("C265", "10u", v1v1, serves="U201.28", within_mm=8); c("C266", "10u", v1v1, serves="U201.57", within_mm=8); c("C267", "10u", v3v3, serves="U201.63", within_mm=10)
        heat("U201", 1.0, "0.78 A at 1.1 V plus 49 mA at 3.3 V (TI SLLSEE4 supply table, four SuperSpeed devices)")

        section("Bias, crystal, reset, VBUS detect")
        r1 = declare(Net("USB_R1"), kind="sensitive", max_v=3.6); u["USB_R1"] += r1
        r("R201", "9.53k", r1, gnd, serves="U201.USB_R1", Notes="1 %, sets the transmitter current")
        xi, xo = declare(Net("XI"), kind="sensitive", max_v=2.0), declare(Net("XO"), kind="sensitive", max_v=2.0)
        u["XI"] += xi; u["XO"] += xo
        y = part("Device", "Crystal_GND24", "Y201", "24MHz 12pF", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", LCSC="C70590", MPN="X322524MOB4SI")
        y[1] += xi; y[3] += xo; y["G"] += gnd
        r("R202", "1M", xi, xo, serves="U201.XI"); c("C270", "18p", xi, serves="Y201.1"); c("C271", "18p", xo, serves="Y201.3")
        expect("crystal load", "Ca * Cb / (Ca + Cb) + 3", 12, 0.08, "pF", Ca="C270", Cb="C271")
        gr = Net("GRST_N"); u["GRSTz"] += gr; volts(3.6, gr, rst)
        r("R203", "10k", v3v3, gr); c("C272", "1u", gr, serves="U201.GRSTz", within_mm=10); r("R204", "100R", rst, gr)
        vd = Net("HUB_VBUS"); u["USB_VBUS"] += vd; volts(0.8, vd); volts(3.6, vb)
        r("R205", "10k", v3v3, vb, Notes="blank firmware: hub sees an upstream port")
        r("R206", "47k", vb, vd); r("R207", "10k", vd, gnd, serves="U201.USB_VBUS")


def upstream(k, tx, rx, d, sense):
    """USB 3.0 Type-B receptacle for computer k. Its VBUS is only measured; it powers nothing."""
    with block("USB Computers"):
        section(f"Computer {k} USB port")
        j = part("kvm", "USB3_B_Sink", f"J30{k}", "USB3-B", "kvm:USB3_B_Wuerth_692221030100_Horizontal", LCSC="C5334230", MPN="692221030100")
        vb = Net(f"U{k}_VBUS"); volts(5.5, vb, normal=5.25)
        j["VBUS"] += vb; j["GND"] += gnd; j["DRAIN"] += gnd; j["SHIELD"] += gnd
        j["SSTX+"] += tx[0]; j["SSTX-"] += tx[1]; j["SSRX+"] += rx[0]; j["SSRX-"] += rx[1]; j["D+"] += d[0]; j["D-"] += d[1]
        ss_esd(f"U3{k}1", rx, tx); io_esd(f"U3{k}2", vb, gnd, d[1], d[0])
        c(f"C3{k}1", "1u", vb, serves=f"J30{k}.1", within_mm=12)
        r(f"R3{k}1", "100k", vb, sense); r(f"R3{k}2", "100k", sense, gnd); c(f"C3{k}2", "100n", sense); volts(2.8, sense)


def usb_switch(p1, p2, com, sel, oe):
    with block("USB Computers"):
        section("USB 2:1 switch")
        u = part("Interface_USB", "HD3SS6126", "U301", "HD3SS6126", "Package_DFN_QFN:WQFN-42-1EP_3.5x9mm_P0.5mm_EP2.05x7.55mm_ThermalVias", LCSC="C701818", MPN="HD3SS6126RUAR")
        for side, (tx, rx, d) in (("B", p1), ("C", p2), ("A", com)):
            u[f"SS{side}1(p)"] += tx[0]; u[f"SS{side}1(n)"] += tx[1]; u[f"SS{side}0(n)"] += rx[1]; u[f"SS{side}0(p)"] += rx[0]
            u[f"HS{side}(p)"] += d[0]; u[f"HS{side}(n)"] += d[1]
        u["VDD"] += v3v3; u["GND"] += gnd; u["EPAD"] += gnd; u["SEL"] += sel; u["HS_~{OE}"] += oe
        for q in (1, 2, 3, 4, 5, 18, 35, 36, 37, 38, 39, 40, 41, 42): u[q] += NC
        c("C301", "100n", v3v3, serves="U301.13"); c("C302", "100n", v3v3, serves="U301.20"); c("C303", "100n", v3v3, serves="U301.30"); c("C304", "1u", v3v3, serves="U301.30", within_mm=6)
        r("R301", "10k", sel, gnd, Notes="low = port B = computer 1"); r("R302", "10k", oe, gnd, Notes="low = USB 2.0 pair connected"); volts(3.6, sel, oe)


def devices(dn, en, flt):
    """two stacked USB 3.0 Type-A receptacles; one TPS2561 per receptacle limits each port to about 1.1 A"""
    with block("USB Devices"):
        for s in (1, 2):
            section(f"Ports {2 * s - 1} and {2 * s}")
            j = part("kvm", "USB3_A_Stacked_Sink", f"J40{s}", "2x USB3-A", "Connector_USB:USB3_A_Molex_48406-0001_Horizontal_Stacked", LCSC="C565298", MPN="484060003")
            j["SHIELD"] += gnd; waive(f"ground: supply pin J40{s}", "GND1 and GND2 are the ground contacts of the two receptacles")
            u = part("Interface_USB", "TPS2561", f"U40{s}", "TPS2561", "Package_SON:VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm_ThermalVias", LCSC="C140303", MPN="TPS2561DRCR")
            il = Net(f"ILIM{s}"); volts(5.5, il); u["ILM"] += il; r(f"R40{s}", "51k", il, gnd, serves=f"U40{s}.ILM", Notes="0.98 A minimum, 1.1 A nominal per port")
            u["IN"] += v5; u["GND"] += gnd; u["PAD"] += gnd
            c(f"C40{s}", "100n", v5, serves=f"U40{s}.IN"); c(f"C40{s + 2}", "10u", v5, serves=f"U40{s}.IN", within_mm=6)
            heat(f"U40{s}", 0.08, "two channels, 44 mohm at 0.9 A")
            lo, up = dn[2 * s - 2][2], dn[2 * s - 1][2]
            io_esd(f"U40{s + 2}", lo[1], lo[0], up[1], up[0])           # both ports' USB 2.0 pairs
            for m in (1, 2):
                k = 2 * (s - 1) + m; tx, rx, d = dn[k - 1]
                # hub port order is left to right on the receptacle; m = 1 is the lower receptacle (pads 1-9)
                vb = declare(Net(f"P{k}_VBUS"), kind="power", current_a=0.9, max_v=5.5, normal_v=5.2)
                j[f"VBUS{m}"] += vb; j[f"GND{m}"] += gnd; j[f"DRAIN{m}"] += gnd
                j[f"SSTX{m}+"] += tx[0]; j[f"SSTX{m}-"] += tx[1]; j[f"SSRX{m}+"] += rx[0]; j[f"SSRX{m}-"] += rx[1]; j[f"D{m}+"] += d[0]; j[f"D{m}-"] += d[1]
                u[f"OUT{m}"] += vb; u[f"EN{m}"] += en[k - 1]; u[f"~{{FAULT{m}}}"] += flt[k - 1]; volts(3.6, en[k - 1], flt[k - 1])
                r(f"R4{k}1", "47k", en[k - 1], gnd, Notes="port off and battery-charging strap 0 while the hub is in reset"); r(f"R4{k}2", "10k", v3v3, flt[k - 1])
                ss_esd(f"U4{k}1", tx, rx)
                cb = part("Device", "C_Polarized", f"C4{k}1", "100u 16V", "Capacitor_SMD:CP_Elec_6.3x5.4", LCSC="C37308", MPN="RVT1C101M0605"); cb[1] += vb; cb[2] += gnd
                c(f"C4{k}2", "100n", vb, serves=f"J40{s}.{1 if m == 1 else 10}", within_mm=12)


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


def hdmi(sel, en, sense):
    with block("HDMI"):
        t = {s: [pair(f"{s}_{q}", 3.6) for q in ("D2", "D1", "D0", "CK")] for s in ("H1", "H2", "HO")}
        ctl = {s: {q: Net(f"{s}_{q}") for q in ("SCL", "SDA", "HPD", "CEC")} for s in t}
        for k in (1, 2):
            v = Net(f"H{k}_5V"); volts(5.5, v, normal=5.3)
            hdmi_conn(f"J50{k}", t[f"H{k}"], ctl[f"H{k}"], v, f"HDMI from computer {k}")
            r(f"R5{k}1", "100k", v, sense[k - 1]); r(f"R5{k}2", "100k", sense[k - 1], gnd); c(f"C5{k}1", "100n", sense[k - 1]); volts(2.8, sense[k - 1])
            r(f"R5{k}3", "100k", ctl[f"H{k}"]["HPD"], gnd, Notes="hot-plug reads low at the computer that is not selected")
        v = declare(Net("HO_5V"), kind="power", current_a=0.3, max_v=5.5, normal_v=5.2)
        hdmi_conn("J503", t["HO"], ctl["HO"], v, "HDMI to the monitor")
        s = part("Power_Management", "TPS2051CDBV", "U505", "TPS2051C", "Package_TO_SOT_SMD:SOT-23-5", LCSC="C129581", MPN="TPS2051CDBVR",
                 Notes="monitor's 5 V: current limited, and blocks back-feed")
        s["IN"] += v5; s["EN"] += v3v3; s["GND"] += gnd; s["OUT"] += v; s["~{FLT}"] += NC
        c("C501", "1u", v5, serves="U505.IN"); c("C502", "10u", v, serves="U505.OUT")
        section("HDMI 2:1 switch")
        u = part("kvm", "TS3DV642", "U501", "TS3DV642", "Package_DFN_QFN:WQFN-42-1EP_3.5x9mm_P0.5mm_EP2.05x7.55mm_ThermalVias", LCSC="C157482", MPN="TS3DV642A0RUAR")
        for i in range(4):
            for s, x in (("HO", ""), ("H1", "A"), ("H2", "B")): u[f"D{i}+{x}"] += t[s][i][0]; u[f"D{i}-{x}"] += t[s][i][1]
        for q in ("SCL", "SDA", "HPD", "CEC"):
            u[q] += ctl["HO"][q]; u[q + "_A"] += ctl["H1"][q]; u[q + "_B"] += ctl["H2"][q]
        u["VCC"] += v3v3; u["GND"] += gnd; u["SEL1"] += v3v3; u["SEL2"] += sel; u["EN"] += en; u["NC"] += NC
        c("C503", "100n", v3v3, serves="U501.VCC"); c("C504", "1u", v3v3, serves="U501.VCC", within_mm=6)
        r("R501", "10k", sel, gnd, Notes="low = port A = computer 1"); r("R502", "10k", v3v3, en); volts(3.6, sel, en)


def control(io):
    with block("Control"):
        section("Controller")
        u = part("MCU_ST_STM32G0", "STM32G030F6Px", "U601", "STM32G030F6P6", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", LCSC="C529330", MPN="STM32G030F6P6TR")
        nrst, dio, clk, btn, l1, l2 = (Net(n) for n in ("NRST", "SWDIO", "SWCLK", "BTN", "LED1", "LED2"))
        u["VDD"] += v3v3; u["VSS"] += gnd; u["NRST"] += nrst
        for pin, net in ((7, "U1_SNS"), (8, "U2_SNS"), (9, "H1_SNS"), (10, "H2_SNS"), (11, "USB_SEL"), (12, "USB_OE_N"), (13, "HUB_RST"), (14, "HUB_ON"),
                         (15, "HDMI_SEL"), (16, "HDMI_EN")): u[pin] += io[net]
        u[17] += l1; u[20] += l2; u[1] += btn; u[2] += NC; u[3] += NC; u["PA13"] += dio; u[19] += clk
        c("C601", "100n", v3v3, serves="U601.VDD"); c("C602", "10u", v3v3, serves="U601.VDD", within_mm=6); c("C603", "100n", nrst, serves="U601.NRST")
        volts(3.6, nrst, dio, clk, btn, l1, l2)
        section("Button, remote button, LEDs, SWD")
        s = part("Switch", "SW_Push", "SW601", "SELECT", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", LCSC="C318884", MPN="TS-1187A-B-A-B")
        s[1] += btn; s[2] += gnd
        r("R601", "10k", v3v3, btn); c("C604", "100n", btn)
        j = part("Connector_Generic", "Conn_01x02", "J602", "REMOTE", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", LCSC="", MPN="2.54 mm header 1x2"); j[1] += btn; j[2] += gnd
        j = part("Connector_Generic", "Conn_01x05", "J601", "SWD", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical", LCSC="", MPN="2.54 mm header 1x5")
        j[1] += v3v3; j[2] += clk; j[3] += gnd; j[4] += dio; j[5] += nrst
        a1, a2 = Net("LED1_A"), Net("LED2_A"); volts(3.6, a1, a2)
        r("R602", "1k", l1, a1); r("R603", "1k", l2, a2); led("D601", "blue", a1); led("D602", "blue", a2)


io = {n: Net(n) for n in ("U1_SNS", "U2_SNS", "H1_SNS", "H2_SNS", "USB_SEL", "USB_OE_N", "HUB_RST", "HUB_ON", "HDMI_SEL", "HDMI_EN")}
ports = {k: (pair(k + "_TX", 1.4), pair(k + "_RX", 1.4), pair(k + "_D", 3.6)) for k in ("U1", "U2", "UM", "P1", "P2", "P3", "P4")}
dn = [ports[f"P{k}"] for k in range(1, 5)]
en, flt = [Net(f"PWR_EN{k}") for k in range(1, 5)], [Net(f"OC{k}_N") for k in range(1, 5)]
power()
hub(*ports["UM"], dn, en, flt, io["HUB_RST"], io["HUB_ON"])
upstream(1, *ports["U1"], io["U1_SNS"]); upstream(2, *ports["U2"], io["U2_SNS"])
usb_switch(ports["U1"], ports["U2"], ports["UM"], io["USB_SEL"], io["USB_OE_N"])
devices(dn, en, flt)
hdmi(io["HDMI_SEL"], io["HDMI_EN"], (io["H1_SNS"], io["H2_SNS"]))
control(io)

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out")
    print(len(comps), "parts,", len(nets), "nets")

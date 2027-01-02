"""ledring: round 130 mm light board, 36 white 2835 LEDs in three switched groups of 12, 5 V from USB-C, no firmware.
Each LED has its own 100 ohm resistor. LED anodes sit on the 5 V pour; the cathode (the pad that carries the chip's heat)
has its own copper patch, then the resistor, then the group's low-side MOSFET. Spec: Logan, 2026-12-31 (README.md)."""
import sys
from kernel import *

gnd, vbus, v5 = Net("GND"), Net("VBUS"), Net("5V")
volts(0, gnd)
declare(vbus, kind="power", current_a=0.9, max_v=9.2, normal_v=5.25)      # max_v: TVS clamp level; normal: USB's upper limit
declare(v5, kind="power", current_a=0.9, max_v=9.2, normal_v=5.25)
drain = [declare(Net(f"LED_RTN{g}"), kind="power", current_a=0.3, max_v=9.2, normal_v=5.25) for g in (1, 2, 3)]

with block("Power and Brightness"):
    section("USB-C input, 5 V power only")
    j = part("Connector", "USB_C_Receptacle_USB2.0_16P", "J1", "USB-C 16P", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", LCSC="C165948", MPN="TYPE-C-31-M-12")
    cc1, cc2 = Net("CC1"), Net("CC2"); volts(5.5, cc1, cc2)
    j["VBUS"] += vbus; j["GND"] += gnd; j["SHIELD"] += gnd; j["CC1"] += cc1; j["CC2"] += cc2
    j["D+"] += NC; j["D-"] += NC; j["SBU1", "SBU2"] += NC
    R("R1", "5.1k 1%", "0603", cc1, gnd, LCSC="C23186", MPN="0603WAF5101T5E", serves="J1.CC1")
    R("R2", "5.1k 1%", "0603", cc2, gnd, LCSC="C23186", MPN="0603WAF5101T5E", serves="J1.CC2")

    section("Resettable fuse, surge clamp, input capacitors")
    f = part("Device", "Polyfuse", "F1", "1.1A 8V PTC", "Fuse:Fuse_1206_3216Metric", LCSC="C269119", MPN="SMD1206B110TFT")
    f[1] += vbus; f[2] += v5
    d = part("Device", "D_Zener", "D1", "SMF5.0A", "Diode_SMD:D_SOD-123F", LCSC="C19077497", MPN="SMF5.0A", Notes="one-way TVS, drawn as a zener; the cathode band is on 5 V")
    d["K"] += v5; d["A"] += gnd
    waive("standoff: D1", "Logan asked for a 5 V TVS. USB may sit at 5.25 V (5.5 V on USB-C); breakdown starts at 6.4 V, so the cost is up to 0.4 mA of leakage, not conduction. 9.2 V is only the clamp level itself")
    C("C1", "10u 25V", "0805", v5, gnd, LCSC="C15850", MPN="CL21A106KAYNNNE")
    C("C2", "100n 50V", "0603", v5, gnd, LCSC="C14663", MPN="CC0603KRX7R9BB104")

    section("Brightness switch: 1/3, 2/3, full")
    s = part("Switch", "SW_DIP_x03", "SW1", "3-way DIP", "Button_Switch_SMD:SW_DIP_SPSTx03_Slide_KingTek_DSHP03TS_W7.62mm_P1.27mm", LCSC="C3293143", MPN="DSHP03TSGER")
    gate = []
    for g in (1, 2, 3):
        sw, gt = Net(f"SW{g}"), Net(f"GATE{g}"); volts(9.2, sw, gt, normal=5.25); gate.append(gt)
        s[g] += v5; s[7 - g] += sw
        R(f"R{2 + g}", "100R 1%", "0603", sw, gt, LCSC="C22775", MPN="0603WAF1000T5E")
        R(f"R{5 + g}", "100k 1%", "0603", gt, gnd, LCSC="C25803", MPN="0603WAF1003T5E")

    section("Low-side switches")
    for g in (1, 2, 3):
        q = part("Transistor_FET", "AO3400A", f"Q{g}", "AO3400A", "Package_TO_SOT_SMD:SOT-23", LCSC="C20917", MPN="AO3400A")
        q["G"] += gate[g - 1]; q["S"] += gnd; q["D"] += drain[g - 1]

for g in (1, 2, 3):
    with block(f"LED Group {g}"):
        for i in range(1, 13):
            if i % 4 == 1: section(f"LEDs {i} to {i + 3}")
            n = 100 * g + i; k = Net(f"K{n}"); declare(k, current_a=0.025, max_v=9.2, normal_v=2.6)
            led = part("Device", "LED", f"D{n}", "white 6000K", "LED_SMD:LED_PLCC_2835", LCSC="C210318", MPN="HL-AM-2835H421W-S1-08-HR3")
            led["A"] += v5; led["K"] += k
            R(f"R{n}", "100R 1%", "0603", k, drain[g - 1], LCSC="C22775", MPN="0603WAF1000T5E")
            heat(f"D{n}", 0.060, "21 mA x 2.83 V, light output not subtracted", pads=["1"]); heat(f"R{n}", 0.045, "21 mA squared x 100 ohm")

heat("F1", 0.09, "0.76 A squared x about 0.15 ohm (0.04 to 0.21 in the data sheet)")

if __name__ == "__main__":
    comps, nets = build(sys.argv[1] if len(sys.argv) > 1 else "out"); print(len(comps), "parts,", len(nets), "nets")

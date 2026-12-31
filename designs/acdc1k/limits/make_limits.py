"""make_limits.py: writes the limits files of this design. TI rows were read from the PDFs (2026-12-29); rows marked UNVERIFIED were not read from a data sheet."""
import json, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
A = lambda pins, v, page, q, **k: dict(pins=[p if p != "~" else "" for p in pins.split()],   # KiCad 10 leaves unnamed pins empty
    max_v=v, page=page, quote=q, **k)
def w(name, pdf, rows=(), facts=None, no=None, **k):
    d = dict(part=name, pdf=pdf)
    if "waiver" in k: d["waiver"] = k["waiver"]
    else:
        d["abs_max"] = list(rows)
        if facts: d["facts"] = {n: dict(value=v, unit=u, page=p, quote=q) for n, v, u, p, q in facts}
        if no: d["no_limit"] = [dict(pins=p.split(), why=y) for p, y in no]
        d.update(k)
    json.dump(d, open(name + ".json", "w"), indent=1, ensure_ascii=False)
w("UCC28180", "SLUSBQ5 (TI)", [A("VCC GATE", 22, 5, "Input voltage range VCC, GATE -0.3 22 V"), A("FREQ VSENSE VCOMP ICOMP ISENSE", 7, 5, "FREQ, VSENSE, VCOMP, ICOMP -0.3 7; ISENSE -24 7")],
  [("VREF", 5.0, "V", 6, "VSENSE reference 5 V")], rec_max=[A("VCC", 21, 5, "VCC input voltage from a low-impedance source, 21 V")])
w("UCC28951", "SLUSDB2 (TI)", [A("VDD", 20, 4, "Input supply voltage, VDD -0.4 20 V"), A("OUTA OUTB OUTC OUTD OUTE OUTF", .4, 4, "OUTA to OUTF -0.4 VDD + 0.4", follows="VDD"),
  A("VREF", 5.6, 4, "Output voltage on VREF -0.4 5.6 V"), A("DELAB DELCD DELEF SS/EN DCM TMIN RT SYNC RSUM EA+ EA- COMP CS ADEL ADELEF", .4, 4, "-0.4 VREF + 0.4", follows="VREF")],
  [("VREF", 5.0, "V", 5, "VREF 5 V nominal")], rec_max=[A("VDD", 17, 4, "Supply voltage, VDD 8 12 17 V")])
w("UCC21520", "SLUSCJ9 (TI)", [A("VCCI", 20, 5, "VCCI to GND -0.3 20 V"), A("INA INB DIS DT", .3, 5, "INA, INB, DIS, DT to GND -0.3 VCCI + 0.3", follows="VCCI"),
  A("VDDA", 30, 5, "VDDA-VSSA -0.3 30 V", ref="VSSA"), A("VDDB", 30, 5, "VDDB-VSSB -0.3 30 V", ref="VSSB"), A("OUTA", 30, 5, "OUTA to VSSA -0.3 VDDA + 0.3", ref="VSSA"), A("OUTB", 30, 5, "OUTB to VSSB -0.3 VDDB + 0.3", ref="VSSB"), A("VSSA VSSB", 1500, 5, "Channel to channel voltage 1500 V; to the input side the isolation rating applies")],
  rec_max=[A("VCCI", 18, 5, "VCCI Input supply voltage 3 18 V")])
w("AMC1311B", "SBAS786 (TI)", [A("VDD1 VDD2", 6.5, 6, "VDD1 to GND1, VDD2 to GND2 -0.3 6.5"), A("IN SHTDN", .5, 6, "IN GND1 - 6 VDD1 + 0.5; SHTDN VDD1 + 0.5", follows="VDD1"), A("OUTP OUTN", .5, 6, "OUTP, OUTN VDD2 + 0.5", follows="VDD2")], rec_max=[A("VDD1 VDD2", 5.5, 6, "Recommended VDD1, VDD2 up to 5.5 V")])
w("ISO7721", "SLLSEP3 (TI)", [A("VCC1 VCC2", 6, 7, "VCC1, VCC2 -0.5 6 V"), A("INA INB OUTA OUTB", 6, 7, "Voltage at INx, OUTx -0.5 VCCX + 0.5, not above 6 V")])
w("LM339", "SLCS006 (TI)", [A("V+ + - ~", 36, 5, "Supply 36 V; input -0.3 36 V; output 36 V (non-B versions)")]); w("LM393", "SLCS005 (TI)", [A("V+ + - ~", 36, 4, "Supply 36 V; input -0.3 36 V; output 36 V (non-B versions)")])
w("TLV9064", "SBOS839 (TI)", [A("V+", 6, 10, "Supply voltage (V+) - (V-) 0 6 V"), A("+ - ~", 6, 10, "Signal input pins (V+) + 0.5 V")])
w("LM4040", "SLOS456 (TI)", [], [("VREF", 2.5, "V", 9, "VZ Reverse breakdown voltage IZ = 100 uA 2.5 V")], [("K A", "shunt reference: current limited, 25 mA absolute maximum (p. 5); fed through 1k or 2.2k")])
w("INA180", "SBOS741 (TI)", [A("V+", 6, 7, "Supply voltage, VS 6 V"), A("+ -", 26, 7, "Common-mode GND - 0.3 26 V"), A("~", .3, 7, "Output voltage VS + 0.3", follows="V+")], rec_max=[A("V+", 5.5, 7, "VS 2.7 5 5.5 V")])
w("LVC1G", "SCES212, SCES217 (TI)", [A("VCC A B ~", 6.5, 4, "VCC -0.5 6.5 V; VI -0.5 6.5 V")], rec_max=[A("VCC", 5.5, 4, "Supply voltage operating up to 5.5 V")])
w("C3M0045065D", "Wolfspeed C3M0045065D, not read", [A("D", 650, 0, "UNVERIFIED (parts table): VDS 650 V", ref="S"), A("G", 19, 0, "UNVERIFIED (from memory): VGS -8 to +19 V", ref="S")], no=[("S", "reference terminal")])
w("IPW60R024CFD7", "Infineon, not read", [A("D", 600, 0, "UNVERIFIED (parts table): VDS 600 V", ref="S"), A("G", 20, 0, "UNVERIFIED (from memory): VGS +-20 V static", ref="S")], no=[("S", "reference terminal")])
w("TEA2209T", "NXP TEA2209T, read through a web page reader 2026-12-29", [A("VR", 440, 5, "VR 0 to 440 V operating, 700 V transient"), A("L R", 440, 5, "L, R -5 to 440 V operating"), A("VCCHL GATEHL VCCHR GATEHR", 440, 5, "0 to 440 V operating"), A("VCC GATELL GATELR", 14, 5, "VCC, GATELL, GATELR 0 to 14 V")], no=[("GND", "ground pin, on the bridge minus node ahead of the 15 mohm shunt")])
w("2N7002", "Nexperia 2N7002, not read", [A("D", 60, 0, "UNVERIFIED from memory: VDS 60 V"), A("G", 30, 0, "UNVERIFIED from memory: VGS +-30 V", ref="S")], no=[("S", "source")])
w("AP2112", "Diodes AP2112, from the sensor design", [A("VIN EN VOUT", 6.5, 3, "VCC Power Supply Voltage 6.5 V")], rec_max=[A("VIN", 6.0, 3, "VIN 2.5 6.0")])
w("REF3025", "SBVS032 (TI)", [A("IN OUT", 7.0, 0, "UNVERIFIED from memory: supply voltage 7 V")]); w("L78M", "ST L78M, not read", [A("VI", 35, 0, "UNVERIFIED from memory: input 35 V"), A("VO", 20, 0, "UNVERIFIED")]); w("L78L05", "UTC 78L05, not read", [A("IN", 30, 0, "UNVERIFIED from memory: input 30 V"), A("OUT", 20, 0, "UNVERIFIED")])
w("STM32G071", "ST DS12232, not read; same pins as STM32G081", [A(" ".join(["VBAT", "VDD", "VREF+", "PF2", "PA0", "PA1", "PA2", "PA3", "PA4", "PA5", "PA6", "PA7", "PA13", "PA14", "PA9/UCPD1_DBCC1", "PA10/UCPD1_DBCC2"] + ["PB%d" % i for i in range(16)]), 4.0, 0, "UNVERIFIED from memory: VDD, VBAT, VREF+ -0.3 4.0; analog pins VDD + 0.3")])
w("USBLC6", "usblc6-2.pdf (ST), from the usbhub design", [A("VBUS I/O1 I/O2", 6, 2, "IR = 1 mA 6 V")]); w("CH340E", "WCH CH340, not read", [A("VCC UD+ UD- V3 TXD RXD", 6, 0, "UNVERIFIED from memory: VCC -0.5 6 V, pins VCC + 0.5")])
w("BAT54A", "Nexperia BAT54A, not read", [A("~", 30, 0, "UNVERIFIED from memory: VR 30 V")])
w("PASSIVE", "", waiver="wound, relay and mains parts: no silicon limits; voltage and current ratings are in README 'Ratings' and the parts table"); w("CONN", "", waiver="connectors: no silicon. HB9500 terminals 600 V 57 A class per the parts table (UNVERIFIED)")

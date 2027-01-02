"""side_circuit.py: the switch, the contacts and the map link of one side of a park, and the plain side of the power board. Contacts: three spring pins, and one upright gold card with three pads (rgbedge/card)."""
from kernel import *
R10K, R100K, R27K = dict(LCSC="C25804", MPN="0603WAF1002T5E"), dict(LCSC="C25803", MPN="0603WAF1003T5E"), dict(LCSC="C22967", MPN="0603WAF2702T5E")
R33K, R470K = dict(LCSC="C4216", MPN="0603WAF3302T5E"), dict(LCSC="C23178", MPN="0603WAF4703T5E")
C100N, C10U = dict(LCSC="C14663", MPN="CC0603KRX7R9BB104"), dict(LCSC="C15850", MPN="CL21A106KAYNNNE")
def card(k, edge, det, gnd):
    b = part("Connector", "Conn_01x03_Pin", f"B{k}", "gold card", "rgbset:SideCard_15x6.4mm", LCSC="", MPN="rgbcard", ByHand="our own 15 x 6.4 x 1.6 mm gold-plated card (rgbedge/card), soldered upright against the board's edge")
    b[1] += edge; b[2] += det; b[3] += gnd

def side(k, bus, gnd, ping, heard, so8=False):
    """20 V goes out only while the neighbour's HERE pin, and no other, is on the DETECT pad (sim/seam_lean.py, sim/detect_window.py in designs/rgbtile)"""
    edge, gate, det, base, lock, here = declare(Net(f"EDGE{k}"), kind="power", current_a=1.65, max_v=23.7, normal_v=20), Net(f"GATE{k}"), Net(f"DETECT{k}"), Net(f"OFF{k}"), Net(f"LOCK{k}"), Net(f"HERE{k}"); volts(23.7, gate, det, base, lock, here)
    if so8: q = part("Transistor_FET", "IRF7404", f"Q{k}", "AO4407A", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", LCSC="C2841482", MPN="AO4407A", Notes="UMW; SO-8, so that an iron can solder it")
    else: q = part("Transistor_FET", "Si2319CDS", f"Q{k}", "HL3407A", "Package_TO_SOT_SMD:SOT-23", LCSC="C28646269", MPN="HL3407A", Notes="JLCPCB adds no loading fee for it. 30 V, 20 V gate. Second source: AO3407A, same pads")
    q["S"] += bus; q["G"] += gate; q["D"] += edge
    R(f"R4{k}1", "33k 1%", "0603", bus, gate, **R33K); C(f"C4{k}1", "10u 25V", "0805", bus, gate, **C10U); across(8.7, f"C4{k}1", f"Q{k}.G")
    # fast off: the moment DETECT opens, R4k4 lifts the base and Q4k empties C4k1, so a tile yanked sideways is harmless before its pins meet the wrong ones (sim/slide_cases.py)
    f = part("Transistor_BJT", "MMBT3904", f"Q4{k}", "MMBT3904", "Package_TO_SOT_SMD:SOT-23", LCSC="C20526", MPN="MMBT3904(RANGE:100-300)"); f["C"] += bus; f["B"] += base; f["E"] += gate; across(1.5, f"Q4{k}.B", f"Q4{k}.E")
    d = part("Device", "D", f"D4{k}", "1N4148WS", "Diode_SMD:D_SOD-323", LCSC="C2128", MPN="1N4148WS"); d["A"] += gate; d["K"] += base
    R(f"R4{k}4", "100k 1%", "0603", bus, base, **R100K); R(f"R4{k}2", "10k 1%", "0603", base, det, **R10K)
    C(f"C4{k}2", "100n 50V", "0603", gate, edge, **C100N); R(f"R4{k}3", "470k 1%", "0603", edge, gnd, **R470K)
    # map link (sim/map_link.py): our HERE current comes from the neighbour's DETECT. While it flows, Q6k pulls HEARDk low: a live neighbour. The neighbour says its number by dipping its DETECT for some 20 us at a time
    lis = Net(f"LISTEN{k}"); volts(0.9, lis); R(f"R4{k}5", "27k 1%", "0603", here, lis, **R27K); R(f"R4{k}8", "4.7k 1%", "0603", lis, gnd, LCSC="C23162", MPN="0603WAF4701T5E")
    w = part("Transistor_BJT", "MMBT3904", f"Q6{k}", "MMBT3904", "Package_TO_SOT_SMD:SOT-23", LCSC="C20526", MPN="MMBT3904(RANGE:100-300)"); w["B"] += lis; w["E"] += gnd; w["C"] += heard
    y = part("Device", "D", f"D5{k}", "1N4148WS", "Diode_SMD:D_SOD-323", LCSC="C2128", MPN="1N4148WS"); y["A"] += det; y["K"] += ping
    # lock-out: only the neighbour's 27k may switch the side on. A ground pin on the DETECT pad pulls harder, Q5k conducts and holds the gate off (sim/detect_window.py)
    x = part("Transistor_BJT", "MMBT3906", f"Q5{k}", "MMBT3906", "Package_TO_SOT_SMD:SOT-23", LCSC="C7420354", MPN="MMBT3906"); x["E"] += bus; x["B"] += lock; x["C"] += gate; across(1.3, f"Q5{k}.E", f"Q5{k}.B")
    R(f"R4{k}6", "3.9k 1%", "0603", bus, lock, LCSC="C23018", MPN="0603WAF3901T5E"); R(f"R4{k}7", "62k 1%", "0603", lock, det, LCSC="C23221", MPN="0603WAF6202T5E")
    for j, n, v in ((1, edge, "20V"), (2, gnd, "GND"), (3, here, "HERE")): part("Connector", "Conn_01x01_Pin", f"P{k}{j}", f"pin {v}", "rgbset:SidePin_BWCD-L6.5", LCSC="C2826552", MPN="BWCD-L6.5W2.0H2.0", ByHand="The 5 cent pin comes standing up in its tape; it has to lie flat with its foot in the slot, which a machine cannot do")[1] += n
    card(k, edge, det, gnd)
    heat(f"Q{k}", 0.04 if so8 else 0.17, "1.5 A squared x 0.06 ohm at 6 V drive x 1.25 hot")
    return base

def side_live(k, bus, gnd):
    """The power board's side (Logan, 2026-12-31: "i want detect on the light boards just not on the power board"): 20 V is always there. It senses nothing, but it still shows its HERE resistor,
    because the park's own side switch opens only when it finds one; without it the whole set would run through that transistor's body diode."""
    here, det = Net(f"HERE{k}"), Net(f"SILENT{k}"); volts(23.7, here, det); R(f"R4{k}9", "22k 1%", "0603", bus, det, LCSC="C31850", MPN="0603WAF2202T5E")      # the park's HERE pin finds 20 V here, but no number ever comes: that is how the map knows the power board
    R(f"R4{k}5", "27k 1%", "0603", here, gnd, **R27K)
    for j, n, v in ((1, bus, "20V"), (2, gnd, "GND"), (3, here, "HERE")):
        part("Connector", "Conn_01x01_Pin", f"P{k}{j}", f"pin {v}", "rgbset:SidePin_BWCD-L6.5", LCSC="C2826552", MPN="BWCD-L6.5W2.0H2.0", ByHand="The 5 cent pin comes standing up in its tape; it has to lie flat with its foot in the slot, which a machine cannot do")[1] += n
    card(k, bus, det, gnd)

"""Spike-01 3V3 rail alone, with the change variants used in spike 08.

usage: rail_top.py <outdir> <variant>   variant: base | add | remove | rename
  base   : spike-01 block as is (10 parts)
  add    : + C214 22u second output cap on 3V3 (in the buck template's cout list)
  remove : - C213 (last pack-rail bulk cap)
  rename : net SW_3V3 renamed to SW_BUCK
  pullup : + R215 10k pull-up from 3V3_SLEEP to 3V3 (a part outside the buck template)
  rewire : U204 EN moved from PACK_P to 3V3_SLEEP (a kept pin changes net)
Copy of spikes/01-blocks-as-code/design/blocks/rail_3v3.py with the variants added (from spike 08, plus rewire).
"""
import os, sys
D01 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../01-blocks-as-code/design")
sys.path.insert(0, D01)
from kernel import *

def rail_3v3(pack_p, v3v3, gnd, sleep_n, variant):
    with block("3V3 Rail"):
        section("TPS62177 3.3 V always-on buck")
        u = part("Regulator_Switching", "TPS62177DQC", "U204", "TPS62177DQCR",
                 "Package_SON:WSON-10-1EP_2x3mm_P0.5mm_EP0.84x2.4mm", LCSC="C91241", MPN="TPS62177DQCR")
        sw = declare(Net("SW_BUCK" if variant == "rename" else "SW_3V3"), kind="switching", swing_v=16.8, edge_ns=5)
        u["VIN"] += pack_p
        u["EN"] += sleep_n if variant == "rewire" else pack_p
        u["SW"] += sw
        u["VOS"] += v3v3
        u["FB"] += gnd
        u["~{SLEEP}"] += sleep_n
        u["PGND", "AGND", "PAD"] += gnd
        u["NC"] += gnd
        u["PG"] += NC
        l = part("Device", "L", "L201", "10u", "Inductor_SMD:L_Changjiang_FNR4030S",
                 LCSC="C167879", MPN="FNR4030S100MT (Changjiang)")
        l[1] += sw; l[2] += v3v3
        C("C206", "2.2u 50V", "0805", pack_p, gnd, serves="U204.VIN", LCSC="C377773", MPN="CL21A225KBQNNNE")
        C("C207", "22u 25V", "0805", v3v3, gnd, serves="L201.2", LCSC="C45783", MPN="CL21A226MAQNNNE")
        cout = ["C207"]
        if variant == "add":
            C("C214", "22u 25V", "0805", v3v3, gnd, serves="L201.2", LCSC="C45783", MPN="CL21A226MAQNNNE")
            cout.append("C214")
        if variant == "pullup":
            R("R215", "10k", "0402", sleep_n, v3v3, LCSC="C25744", MPN="0402WGF1002TCE")
        bulk = list(range(6)) if variant != "remove" else list(range(5))
        hot_loop("HL_3V3", pack_p, gnd, ["U204.VIN", "U204.PGND"], ["C206"])
        declare(v3v3, kind="power", current_a=0.5)
        volts(16.8, sw); volts(3.6, sleep_n)
        draw_as("buck", "U204", vin="VIN", sw="SW", sense="VOS", inductor="L201",
                cin=["C206"] + [f"C{208 + i}" for i in bulk], cout=cout)
        section("Pack-rail bulk capacitance")
        for i in bulk:
            C(f"C{208 + i}", "22u 35V", "1210", pack_p, gnd, LCSC="C778721", MPN="GMK325BJ226MM-P")

if __name__ == "__main__":
    out, variant = sys.argv[1], sys.argv[2]
    gnd, pack_p, v3v3 = Net("GND"), Net("PACK_P"), Net("3V3")
    rail_3v3(pack_p, v3v3, gnd, Net("3V3_SLEEP"), variant)
    comps, nets = build(out, partial=True)
    print(variant, len(comps), "parts,", len(nets), "nets")

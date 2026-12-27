"""Did a human tidy-up survive a rebuild?
usage: tidy_kept.py BASE.kicad_sch TIDY.kicad_sch AFTER.kicad_sch
Items that the tidy-up changed (parts by identity and position; labels, power symbols, wires, junctions by exact
geometry) are looked up in AFTER. Prints kept/total for parts and for other items."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sch_diff import load
pb, ob = load(sys.argv[1]); pt, ot = load(sys.argv[2]); pa, oa = load(sys.argv[3])
ref_a = {v["ref"]: v for v in pa.values()}
moved = [k for k in pt if k in pb and pt[k]["pos"] != pb[k]["pos"]]
kept_p = [pt[k]["ref"] for k in moved if (pa.get(k) or ref_a.get(pt[k]["ref"], {})).get("pos") == pt[k]["pos"]]
changed = ot - ob
kept_o = changed & oa
print(f"tidy parts kept: {len(kept_p)}/{len(moved)} {sorted(kept_p)}")
print(f"tidy other items kept: {sum(kept_o.values())}/{sum(changed.values())}")

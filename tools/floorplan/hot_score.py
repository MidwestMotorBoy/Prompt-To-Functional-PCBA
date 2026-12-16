"""PCB=<board with copper> python3 hot_score.py <constraints.json> [out.json] [loop name ...]
Loop inductance of every hot loop the circuit code declares, on the board's copper, with the Battery-Bank PEEC solver
(tools/battery-bank/groundup/compare). Per loop: board inductance through each declared capacitor alone (nH), and all
capacitors in parallel with their package inductance, seen from the switch. Cell 0.2 mm for small loops, 0.3 mm
for large ones (recorded per loop), each solved on two grid positions half a cell apart and averaged; compare
placements loop by loop, on the same cell. Solver accuracy and cell-size checks: spikes/04-solver-calibration.
A switch of several parts (switch_pins of a discrete half bridge: high-side FET, low-side FET, shunt; see hotpath.py)
is solved from the first part with the others conducting, the nets between them in the model.
Loop names select by full name or a part of it that ends at '/' or the end (hotpath.name_matches), never by a plain
substring (HL_B does not select HL_BUCK)."""
import sys, os, json, math
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "battery-bank", "groundup", "compare"))
from loops import *
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hotpath
a = sys.argv[1:]; C = json.load(open(a[0])); outf = a[1] if len(a) > 1 and a[1].endswith(".json") else None; only = [x for x in a[1:] if not x.endswith(".json")]
nets = {p["net"] for d in FP for p in d["pads"]}
def netname(s): return next(n for n in nets if n == s or n.endswith("/" + s))
def pinname(p): return p["pinfn"][:-len(p["num"]) - 1] if p["num"] and p["pinfn"].endswith("_" + p["num"]) else p["pinfn"]   # pins are named "<name>_<pad>"
FAR_MM = 15.0
AVG = os.environ.get('HOT_AVG', '1') == '1'      # two grid positions, averaged (HOT_AVG=0: one)
SMALL_MM2 = 80.0      # loops in a box up to this size are solved on a 0.2 mm cell, larger ones on 0.3 mm
res = {}
for name, hl in sorted(C["hot_loops"].items()):
    if only and not any(hotpath.name_matches(o, name) for o in only): continue
    P = netname(hl["supply"]); G = netname(hl["ret"]); dev = hl["switch_pins"][0].split(".")[0]; fns = {s.split(".")[1] for s in hl["switch_pins"]}
    pp = C.get("pin_pads", {}); chain = []; mids = []
    if hotpath.is_chain(hl):
        # a switch of several parts: the first part's pads on its way in / out, the others shorted, the nets between in the model
        def pads_of(r, pin):
            t = r + "." + pin; return sorted({p["num"] for p in REF[r]["pads"] if (p["num"] in pp[t] if t in pp else pinname(p) == pin)})
        el = hotpath.path(hl["switch_pins"]); dp = pads_of(*el[0][:2]); sp = pads_of(el[0][0], el[0][2])
        chain = [(r, pads_of(r, a), pads_of(r, b)) for r, a, b in el[1:]]
        mids = sorted({p["net"] for r, a, b in el for p in REF[r]["pads"] if p["num"] in pads_of(r, a) + pads_of(r, b)} - {P, G})
        if not dp or not sp or not all(a and b for _, a, b in chain):
            raise SystemExit("%s: switch pads not found on the board for %s" % (name, hl["switch_pins"]))
    else:
        nums = {n for t in hl["switch_pins"] for n in pp.get(t, [])}; isw = lambda p: p["num"] in nums if nums else pinname(p) in fns
        dp = sorted({p["num"] for p in REF[dev]["pads"] if isw(p) and p["net"] == P}); sp = sorted({p["num"] for p in REF[dev]["pads"] if isw(p) and p["net"] == G})
    devs = [dev] + [r for r, _, _ in chain]
    caps = [c for c in hl["caps"] if REF[c]["fp"].split(":")[1] in ESL]
    far = [c for c in caps if min(math.hypot(REF[c]["x"] - REF[d]["x"], REF[c]["y"] - REF[d]["y"]) for d in devs) > FAR_MM]; caps = [c for c in caps if c not in far]
    if caps:
        bx = autobox(devs + caps, 1.5); cells = (0.2,) if (bx[1] - bx[0]) * (bx[3] - bx[2]) <= SMALL_MM2 else (0.3, 0.2)
        for h in cells:      # a neck of copper thinner than the cell reads as open: an open result is solved again on the finer cell before it counts
            # the grid is laid twice, the second time shifted by half a cell in x and y, and the two answers are
            # averaged: what is left of the raster's grid-position noise (+/-7 % on a 0.2 nH loop) drops by half
            os_ = [hot_loop(name, (bx[0] + d, bx[1] + d, bx[2] + d, bx[3] + d), P, caps, dev, dp, sp, h=h, nnet=G, extra_nets=mids, chain=chain)[0] for d in ((0.0, h / 2) if AVG else (0.0,))]
            o = dict(os_[0]); o["caps"] = {c: sum(x["caps"][c] for x in os_) / len(os_) for c in caps}; o["eff_all"] = sum(x["eff_all"] for x in os_) / len(os_)
            if max(o["caps"].values()) < 1e-7: break
        res[name] = dict(per_cap_nH={c: round(v * 1e9, 3) for c, v in o["caps"].items()}, all_parallel_with_esl_nH=round(o["eff_all"] * 1e9, 3), branches=o["branches"], vias=o["vias"], cell_mm=h, grids=len(os_))
        if chain: res[name]["switch_path"] = devs
    else: res[name] = dict(per_cap_nH={}, all_parallel_with_esl_nH=1e6)
    for c in far: res[name]["per_cap_nH"][c] = 1e6      # too far to be part of the loop: counted as open, and kept out of the solve (memory grows with the box squared)
    print(name, json.dumps(res[name]), flush=True)
    if outf: json.dump(res, open(outf, "w"), indent=1)
if only and not res: sys.exit("hot_score: no hot loop of %s is named %s (full names or a part that ends at '/' or the end; hotpath.name_matches)" % (a[0], " / ".join(only)))

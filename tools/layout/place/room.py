"""room.py <base dump.json> [placement.json] [--json=out.json] [--quiet]
Room the copper and the router will need, measured on a placement (seconds, no KiCad). Built from how the owner lays
out: fan-out room at busy chip edges, what each passive's ends do, and where power copper has to come in.

FANOUT  per chip edge (chips with 8+ pads): the signals that must leave that edge (not tied to the exposed pad, not a
        plane net that a via drops straight down, not a pour net), and a keep-back band in front of the edge sized
        for them: 1.0 mm for straight exits, plus 0.7 mm per row of vias when the signals going down (half of them)
        need more than one row at 0.6 mm pitch along the edge. WARN when parts not on those pins' nets cover more
        than 25 % of the band.
ENDS    every two-pad C/R: 'two-sided' (both ends on signal/power nets: place tight, no via), 'GND' / '3V3' (one end
        stitched to a plane: needs a via spot beside that pad). WARN STITCH when a stitched end has no free via spot
        (0.45 mm via + 0.15 mm clearance) within 0.8 mm of its pad.
MOUTH   the 2.5 mm in front of a power-path chip's pin (rules power_parts, drawn converters, hot-loop switches) on a
        1 A+ net, where its pour comes in. WARN when a part on other nets sits
        in it.
Last line: 'ROOM fanout <n> warn (<worst %>) | stitch <m> of <k> ends without a via spot | mouth <j> | parts <p>'."""
import sys, os, json, re, math, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import plib
from plib import box_gap, box_overlap
from plib import pad_side, NORM

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    B = plib.Board(a[0], constraints=os.environ.get("BOARD_CONSTRAINTS"), netlist=os.environ.get("BOARD_NETLIST"))
    if len(a) > 1 and os.path.exists(a[1]): B.set(json.load(open(a[1])))
    R = B.rules; con = B.con
    U = set(B.unplaced())
    plane = set(R.get("plane_nets", [n for n in os.environ.get("LAYOUT_SOFTNETS", "GND").split(",") if n]))
    cur = {plib.norm_net(k): float(v["current_a"]) for k, v in con.get("nets", {}).items() if v.get("current_a")}
    pour = set(R.get("pour_nets", [])) | {n for n, c in cur.items() if c >= 1.0}
    pour -= plane
    nets = B.nets(); courts = {r: B.court(r) for r in B.fp}
    allpads = [p for r in B.fp if r not in U for p in B.pads(r)]
    warns = []; feats = dict(fanout=[], stitch=[], mouth=[], mouths=[], ends=[])
    # ---- FANOUT
    worst = 0.0
    for chip in sorted(r for r in B.fp if re.match(r"U\d", r) and r not in U and len(B.fp[r]["pads"]) >= 8):
        cps = B.pads(chip); sides = pad_side(B, chip, cps)
        ep = {p["net"] for p, s in zip(cps, sides) if s == "C" and p["net"]}
        for s in "NESW":
            row = [p for p, sd in zip(cps, sides) if sd == s]
            if len(row) < 2: continue
            out = [p for p in row if p["net"] and not p["net"].startswith("unconnected-") and p["net"] not in ep
                   and p["net"] not in plane and p["net"] not in pour
                   and any(q["ref"] != chip for q in nets.get(p["net"], []))]
            if not out: continue
            nx, ny = NORM[s]
            xs0 = min(p["box"][0] for p in row); xs1 = max(p["box"][2] for p in row); ys0 = min(p["box"][1] for p in row); ys1 = max(p["box"][3] for p in row)
            elen = (xs1 - xs0) if ny else (ys1 - ys0)
            ndown = math.ceil(len(out) / 2); rows = max(1, math.ceil(ndown * 0.6 / (elen + 1.0)))
            depth = 1.0 + (0.7 * rows if len(out) > 2 else 0.0)
            if ny: band = [xs0 - 0.5, ys1, xs1 + 0.5, ys1 + depth] if ny > 0 else [xs0 - 0.5, ys0 - depth, xs1 + 0.5, ys0]
            else: band = [xs1, ys0 - 0.5, xs1 + depth, ys1 + 0.5] if nx > 0 else [xs0 - depth, ys0 - 0.5, xs0, ys1 + 0.5]
            mine = {p["net"] for p in row}
            area = (band[2] - band[0]) * (band[3] - band[1]); cov = 0.0; who = []
            for r, c in courts.items():
                if r == chip or r in U or B.fixed(r) or B.side(r) != B.side(chip): continue   # fixed parts cannot move
                ox, oy = box_overlap(c, band)
                if ox <= 0 or oy <= 0: continue
                if {p["net"] for p in B.pads(r)} & mine and len(B.fp[r]["pads"]) <= 2: continue   # a part on those pins
                cov += ox * oy; who.append(r)
            frac = min(cov / area, 1.0) if area > 0 else 0.0
            worst = max(worst, frac)
            feats["fanout"].append(dict(chip=chip, side=s, signals=len(out), depth=round(depth, 2), covered=round(frac, 3), parts=who, band=[round(v, 3) for v in band], layer=B.side(chip)))
            if frac > 0.25:
                warns.append(("FANOUT", "%s side %s: %d signals leave here and need a %.1f mm band; %.0f %% of it is taken by %s" % (chip, s, len(out), depth, 100 * frac, ", ".join(who[:5])), who))
    # ---- ENDS / STITCH
    vr, vc = 0.225, 0.15
    k_ends = 0
    for r in sorted(B.fp):
        if r in U or B.fixed(r) or not re.match(r"[CR]\d", r) or len(B.fp[r]["pads"]) != 2: continue
        ps = B.pads(r); kinds = [("plane:" + p["net"]) if p["net"] in plane else "sig" for p in ps]
        cls = "two-sided" if all(k == "sig" for k in kinds) else ("/".join(sorted({k[6:] for k in kinds if k != "sig"})) + "-stitched")
        for p, k in zip(ps, kinds):
            feats["ends"].append(dict(ref=r, pad=p["num"], x=p["x"], y=p["y"], kind=k, layer=B.side(r)))
            if k == "sig": continue
            k_ends += 1
            b = p["box"]
            gx = np.arange(b[0] - 0.8, b[2] + 0.8 + 1e-9, 0.05); gy = np.arange(b[1] - 0.8, b[3] + 0.8 + 1e-9, 0.05)     # from the pad's edges: a pad may be larger than the reach
            X, Y = np.meshgrid(gx, gy); X = X.ravel(); Y = Y.ravel()
            dpad = np.hypot(np.maximum(np.maximum(b[0] - X, X - b[2]), 0), np.maximum(np.maximum(b[1] - Y, Y - b[3]), 0))
            m = dpad <= 0.8; X, Y = X[m], Y[m]
            ok = np.ones(len(X), bool)
            for q in allpads:
                qb = q["box"]
                if box_gap(qb, b) > 1.5: continue
                d = np.hypot(np.maximum(np.maximum(qb[0] - X, X - qb[2]), 0), np.maximum(np.maximum(qb[1] - Y, Y - qb[3]), 0))
                ok &= d >= (vr + (0.05 if q["net"] == p["net"] else vc))
            if not ok.any():
                feats["stitch"].append(dict(ref=r, pad=p["num"], net=p["net"], cls=cls, x=p["x"], y=p["y"]))
                warns.append(("STITCH", "%s pad %s (%s end, %s part) has no via spot within 0.8 mm: it cannot drop to its plane" % (r, p["num"], p["net"], cls), [r]))
    # ---- MOUTH
    # only chips in the power path carry a pour's current into a pin (rules power_parts, converters drawn in the
    # constraints, hot-loop switches); a gate driver's sense pin on a 10 A switch node carries none
    pchips = set(R.get("power_parts", [])) | set(con.get("draw", {})) | {t.split(".")[0] for h in con.get("hot_loops", {}).values() for t in h["switch_pins"]}
    for chip in sorted(r for r in B.fp if re.match(r"U\d", r) and r not in U and (r in pchips or "power_parts" not in R)):
        cps = B.pads(chip); sides = pad_side(B, chip, cps)
        for p, sd in zip(cps, sides):
            if sd == "C" or cur.get(p["net"], 0) < 1.0: continue
            b = p["box"]; nx, ny = NORM[sd]; L = 2.5; e = 0.25
            mb = [b[0] - e if nx == 0 else (b[2] if nx > 0 else b[0] - L), b[1] - e if ny == 0 else (b[3] if ny > 0 else b[1] - L),
                  b[2] + e if nx == 0 else (b[2] + L if nx > 0 else b[0]), b[3] + e if ny == 0 else (b[3] + L if ny > 0 else b[1])]
            feats["mouths"].append(dict(chip=chip, pad=p["num"], box=[round(v, 3) for v in mb], layer=B.side(chip)))
            for r, c in courts.items():
                if r == chip or r in U or B.fixed(r) or B.side(r) != B.side(chip): continue   # fixed parts cannot move
                if p["net"] in {q["net"] for q in B.pads(r)}: continue
                ox, oy = box_overlap(c, mb)
                if ox > 0.05 and oy > 0.05:
                    feats["mouth"].append(dict(chip=chip, pad=p["num"], net=p["net"], part=r))
                    first = any(h["caps"][:1] == [r] and any(t.split(".")[0] == chip for t in h["switch_pins"]) for h in con.get("hot_loops", {}).values())
                    warns.append(("MOUTH", "%s pin %s (%s, net %.0f A): %s stands in the 2.5 mm its pour comes in through%s" % (chip, p["num"], p["net"].split("/")[-1], cur[p["net"]], r,
                                  " (the hot loop's first capacitor: HOTCAP wants it there, so check that this pin's copper gets out another way)" if first else ""), [r]))
    cnt = collections.Counter(k for k, _, _ in warns)
    if "quiet" not in opt:
        for k, s, _ in warns: print("WARN %-7s %s" % (k, s))
    summ = "ROOM fanout %d warn (worst %.0f %%) | stitch %d of %d ends without a via spot | mouth %d" % (cnt["FANOUT"], 100 * worst, cnt["STITCH"], k_ends, cnt["MOUTH"])
    print(summ)
    if opt.get("json"):
        json.dump(dict(warn=[dict(kind=k, what=s, parts=p) for k, s, p in warns], features=feats, summary=summ, worst_fanout=worst), open(opt["json"], "w"), indent=1)

if __name__ == "__main__":
    main()

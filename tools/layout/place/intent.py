"""intent.py <base dump.json> <intent.txt> <out moves.txt> [--placement=start.json] [--seed=N] [--log=FILE]
Intent in, coordinates out. The agent writes what it wants (blocks, where they go relative to fixed parts, power-path
order, chip turns); this tool writes absolute move lines for every movable part. Run the result through
`layout.sh moves` like any hand-written moves.txt.

intent.txt, one statement per line, '#' starts a comment. REFS: refs or globs, comma or space separated.
    block NAME REFS...              parts of a block; 'sec:TEXT' adds every part whose schematic section or block
                                    contains TEXT (case-insensitive; '_' for a space; fixed parts are not added this way). A fixed part
                                    named in a block is OWNED by it:
                                    the block's box is built round it (a power stage round its fixed inductor).
    near A TARGET MAX               A (block or part) within MAX mm of TARGET (for a part: a price of 5 per mm past
                                    MAX, refused past MAX + 2 mm; for a block: hard) (part, 'REF.PAD', or block): for a block,
                                    box edge to courtyard edge; for a part, courtyard to courtyard, or for a REF.PAD
                                    target, the nearest pad of A on that pad's net to that pad (pad edge to pad edge)
    side A TARGET N|E|S|W [GAP]     A lies on that side of TARGET (wholly beyond its edge, by GAP mm at least;
                                    for a part a price of 5 per mm short of it, for a block hard)
    region A x0 y0 x1 y1            A stays inside the box
    path REF REF REF ...            a power path in current order: parts placed in this order, each pulled to the one
                                    before on the nets they share (current-weighted). Several path lines are fine.
    turn REF rN                     the turn of a part (0/90/180/270 from the template); without it the tool tries all
    twin BLOCK BLOCK2 [dx dy]       BLOCK2 is BLOCK shifted by the rules' port offset (or dx dy): every part of
                                    BLOCK2 copies its twin's spot when that spot is legal, else it is searched
    hot CAP                         force CAP to its HOTFIT spot / nearest legal spot at its switch (default: the first
                                    capacitor of every hot loop is handled this way)
    place REF x y [rN]  # reason    escape hatch: an absolute spot (counted; every use says what the language lacks)
    fill BLOCK                      leave the block's two-pad C/R parts to the passive placer (default for all blocks)

Steps (log lines name each):
 1. blocks: CP-SAT (OR-Tools) places one box per block. Box area = courtyard area of its core parts (not
    the two-pad C/R parts) x 2.5 (2.0, 1.6, 1.3, 1.0 when the board is too full for that), five aspect choices,
    owned fixed parts inside, other fixed parts / keep-outs / off-board cells as obstacles, no overlap, the near /
    side / region lines as hard constraints; objective: current-weighted L1 distance between blocks that share
    nets (signal nets 0.2, power nets their current).
 2. core parts (chips, FETs, diodes, power-stage passives) in path order, then by current: grid search inside
    their block's box (soft: 2 per mm outside), current-weighted pad distance to placed parts, rules 'near' and the
    connector-bound list (rules 'bound') as hard limits, no courtyard overlap.
 3. hot-loop first capacitors at the HOTFIT spot (IC loops) or nearest to the switch pins (FET loops).
 4. twins copied; 5. passives.py places the two-pad C/R parts.
Last line: 'intent: <n> lines in, <m> parts placed (<k> by hand lines), <b> blocks, CP-SAT <status> in <t> s'."""
import sys, os, json, re, math, time, collections, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import plib
from plib import box_gap, box_overlap
import passives as PV

HERE = os.path.dirname(os.path.abspath(__file__))
UNIT = 0.25          # CP-SAT grid, mm

def parse(path, B):
    I = dict(blocks=collections.OrderedDict(), near=[], side=[], region=[], path=[], turn={}, twin=[], hot=[], place={}, n=0)
    for ln, raw in enumerate(open(path), 1):
        t = raw.split("#")[0].replace(",", " ").split()
        if not t: continue
        I["n"] += 1; k = t[0]
        try:
            if k == "block":
                refs = []
                for s in t[2:]:
                    if s.startswith("sec:"):
                        txt = s[4:].replace("_", " ").lower()
                        refs += sorted(r for r in B.fp if txt in B.block(r).lower() and not B.fixed(r))
                    else: refs += B.refs(s)
                seen = set(); I["blocks"][t[1]] = [r for r in refs if not (r in seen or seen.add(r))]
            elif k == "near": I["near"].append((t[1], t[2], float(t[3])))
            elif k == "side": I["side"].append((t[1], t[2], t[3].upper(), float(t[4]) if len(t) > 4 else 0.0))
            elif k == "region": I["region"].append((t[1], tuple(map(float, t[2:6]))))
            elif k == "path": I["path"].append([r for s in t[1:] for r in B.refs(s)])
            elif k == "turn": I["turn"][t[1]] = int(t[2].lstrip("r")) % 360
            elif k == "twin": I["twin"].append((t[1], t[2], (float(t[3]), float(t[4])) if len(t) > 4 else None))
            elif k == "hot": I["hot"].append(t[1])
            elif k == "place": I["place"][t[1]] = (float(t[2]), float(t[3]), int(t[4].lstrip("r")) % 360 if len(t) > 4 else 0)
            elif k == "fill": pass
            else: raise SystemExit("intent line %d: unknown statement %s" % (ln, k))
        except (IndexError, ValueError) as e:
            raise SystemExit("intent line %d: %s (%s)" % (ln, raw.strip(), e))
    # a part in two blocks: the first wins
    owner = {}
    for b, refs in I["blocks"].items():
        for r in refs: owner.setdefault(r, b)
    for b in I["blocks"]: I["blocks"][b] = [r for r in I["blocks"][b] if owner[r] == b]
    I["owner"] = owner
    return I

class Ctx:
    def __init__(self, B, I, log):
        self.B, self.I, self.log = B, I, log
        R = B.rules; con = B.con
        self.plane = set(R.get("plane_nets", [n for n in os.environ.get("LAYOUT_SOFTNETS", "GND").split(",") if n]))
        self.cur = {}
        for k, v in con.get("nets", {}).items():
            if v.get("current_a"): self.cur[plib.norm_net(k)] = float(v["current_a"]) * (1.5 if v.get("kind") == "switching" else 1.0)
        self.hot = {c for h in con.get("hot_loops", {}).values() for c in h["caps"]}
        self.first = {h["caps"][0]: h for h in con.get("hot_loops", {}).values()}
        self.netpads = {}
        self.small = set()
        self.pathnb = {}

    def w(self, net):
        if not net or net in self.plane or net.startswith("unconnected-"): return 0.0
        return self.cur.get(net, 0.2)

# ------------------------------------------------------------------ step 1: blocks
def solve_blocks(C, seed=0, tlimit=20.0, fill=1.7):
    from ortools.sat.python import cp_model
    B, I = C.B, C.I
    bx0, by0, bx1, by1 = B.box
    U = lambda v: int(round(v / UNIT))
    W, H = U(bx1 - bx0), U(by1 - by0)
    m = cp_model.CpModel()
    poly = B.outline_poly()
    from shapely.geometry import box as sbox
    # obstacles: fixed parts not owned by a block, keep-outs on F, off-board: rasterised on the CP-SAT grid and merged
    # into disjoint rectangles (NoOverlap2D needs the obstacles apart from each other)
    owned = {r for b, refs in I["blocks"].items() for r in refs if B.fixed(r)}
    occ = np.zeros((H, W), bool)
    def mark(b, grow=0.0):
        x0, y0, x1, y1 = U(b[0] - grow - bx0), U(b[1] - grow - by0), U(b[2] + grow - bx0), U(b[3] + grow - by0)
        occ[max(y0, 0):max(min(y1, H), 0), max(x0, 0):max(min(x1, W), 0)] = True
    for r in B.fp:
        if B.fixed(r) and r not in owned and B.side(r) == "F": mark(B.court(r))
    for k in B.keepouts:
        if "F.Cu" in k.get("layers", []): mark(k["box"])
    from shapely import prepared
    pin = prepared.prep(poly.buffer(-0.2))
    from shapely.geometry import Point
    for j in range(H):
        for i in range(W):
            if not occ[j, i] and not pin.contains(sbox(bx0 + i * UNIT, by0 + j * UNIT, bx0 + (i + 1) * UNIT, by0 + (j + 1) * UNIT)): occ[j, i] = True
    rects = []; open_r = {}
    for j in range(H + 1):
        runs = set()
        if j < H:
            row = occ[j]; i = 0
            while i < W:
                if row[i]:
                    k = i
                    while k < W and row[k]: k += 1
                    runs.add((i, k)); i = k
                else: i += 1
        for key in list(open_r):
            if key not in runs: rects.append((key[0], open_r.pop(key), key[1], j))
        for key in runs:
            if key not in open_r: open_r[key] = j
    xi, yi = [], []
    for (x0, y0, x1, y1) in rects:
        xi.append(m.NewFixedSizeIntervalVar(x0, x1 - x0, "ox")); yi.append(m.NewFixedSizeIntervalVar(y0, y1 - y0, "oy"))
    V = {}
    for b, refs in I["blocks"].items():
        # box = the block's core parts (chips, FETs, power-stage parts): the two-pad C/R parts go round their pins
        # afterwards and may spill out of it
        area = sum((B.court(r)[2] - B.court(r)[0]) * (B.court(r)[3] - B.court(r)[1]) for r in refs if not B.fixed(r) and r not in C.small)
        fixed_in = [[max(c[0], bx0), max(c[1], by0), min(c[2], bx1), min(c[3], by1)] for c in (B.court(r) for r in refs if B.fixed(r))]
        fa = sum((c[2] - c[0]) * (c[3] - c[1]) for c in fixed_in)
        A = area * fill + fa
        cr = [r for r in refs if not B.fixed(r) and r not in C.small] or refs
        mind = max([min(B.fp[r]["court"][2] - B.fp[r]["court"][0], B.fp[r]["court"][3] - B.fp[r]["court"][1]) for r in cr] or [1.0])
        opts = []
        for asp in (0.5, 0.7, 1.0, 1.4, 2.0):
            w = max(math.sqrt(A * asp), mind); h = max(A / w, mind)
            if fixed_in:
                w = max(w, max(c[2] for c in fixed_in) - min(c[0] for c in fixed_in))
                h = max(h, max(c[3] for c in fixed_in) - min(c[1] for c in fixed_in))
            opts.append((U(w), U(h)))
        opts = sorted(set(opts))
        x = m.NewIntVar(0, W, "x" + b); y = m.NewIntVar(0, H, "y" + b)
        wv = m.NewIntVar(min(o[0] for o in opts), max(o[0] for o in opts), "w" + b)
        hv = m.NewIntVar(min(o[1] for o in opts), max(o[1] for o in opts), "h" + b)
        m.AddAllowedAssignments([wv, hv], opts)
        x1 = m.NewIntVar(0, W, "x1" + b); y1 = m.NewIntVar(0, H, "y1" + b)
        m.Add(x1 == x + wv); m.Add(y1 == y + hv)
        if fixed_in:
            m.Add(x <= U(min(c[0] for c in fixed_in) - bx0)); m.Add(x1 >= U(max(c[2] for c in fixed_in) - bx0))
            m.Add(y <= U(min(c[1] for c in fixed_in) - by0)); m.Add(y1 >= U(max(c[3] for c in fixed_in) - by0))
            # owned fixed parts sit inside: their intervals are not obstacles for this block, but are for others
        xi_b = m.NewIntervalVar(x, wv, x1, "ix" + b); yi_b = m.NewIntervalVar(y, hv, y1, "iy" + b)
        V[b] = dict(x=x, y=y, x1=x1, y1=y1, w=wv, h=hv, ix=xi_b, iy=yi_b, fixed=fixed_in, refs=refs)
    # no overlap among blocks and with obstacles; owned fixed parts are obstacles for the other blocks
    m.AddNoOverlap2D([v["ix"] for v in V.values()] + xi, [v["iy"] for v in V.values()] + yi)
    for b, v in V.items():                       # owned fixed parts of other blocks
        for b2, v2 in V.items():
            if b2 == b: continue
            for c in v2["fixed"]:
                L = [m.NewBoolVar("") for _ in range(4)]
                m.Add(v["x1"] <= U(c[0] - bx0)).OnlyEnforceIf(L[0]); m.Add(v["x"] >= U(c[2] - bx0)).OnlyEnforceIf(L[1])
                m.Add(v["y1"] <= U(c[1] - by0)).OnlyEnforceIf(L[2]); m.Add(v["y"] >= U(c[3] - by0)).OnlyEnforceIf(L[3])
                m.AddBoolOr(L)
    def tbox(t):
        """target -> box (board mm) or block name"""
        if t in V: return t
        r = t.split(".")[0]
        if "." in t:
            px, py = B.pad(r, t.split(".", 1)[1]); return [px, py, px, py]
        return B.court(r)
    def blockof(a):
        return a if a in V else I["owner"].get(a)
    for a, t, mx in I["near"]:
        b = blockof(a)
        if b is None or b not in V: continue
        T = tbox(t); v = V[b]; M = U(mx)
        if isinstance(T, str):
            o = V[T]; m.Add(v["x"] <= o["x1"] + M); m.Add(v["x1"] + M >= o["x"]); m.Add(v["y"] <= o["y1"] + M); m.Add(v["y1"] + M >= o["y"])
        else:
            m.Add(v["x"] <= U(T[2] - bx0) + M); m.Add(v["x1"] + M >= U(T[0] - bx0)); m.Add(v["y"] <= U(T[3] - by0) + M); m.Add(v["y1"] + M >= U(T[1] - by0))
    for a, t, sd, gap in I["side"]:
        b = blockof(a)
        if b is None or b not in V: continue
        T = tbox(t); v = V[b]; G = U(gap)
        if isinstance(T, str):
            o = V[T]
            if sd == "N": m.Add(v["y1"] + G <= o["y"])
            if sd == "S": m.Add(v["y"] >= o["y1"] + G)
            if sd == "W": m.Add(v["x1"] + G <= o["x"])
            if sd == "E": m.Add(v["x"] >= o["x1"] + G)
        else:
            if sd == "N": m.Add(v["y1"] + G <= U(T[1] - by0))
            if sd == "S": m.Add(v["y"] >= U(T[3] - by0) + G)
            if sd == "W": m.Add(v["x1"] + G <= U(T[0] - bx0))
            if sd == "E": m.Add(v["x"] >= U(T[2] - bx0) + G)
    for a, (x0, y0, x1, y1) in I["region"]:
        b = blockof(a)
        if b not in V: continue
        v = V[b]; m.Add(v["x"] >= U(x0 - bx0)); m.Add(v["y"] >= U(y0 - by0)); m.Add(v["x1"] <= U(x1 - bx0)); m.Add(v["y1"] <= U(y1 - by0))
    twin_dev = []
    for b1, b2, off in I["twin"]:
        if b1 in V and b2 in V:
            o = off or tuple(B.rules.get("twin", {}).get("offset", (0, 0)))
            # soft: a twin that cannot be an exact copy (other blocks, fixed parts in the way) stays as close as it can
            m.Add(V[b2]["w"] == V[b1]["w"]); m.Add(V[b2]["h"] == V[b1]["h"])
            for k, d in (("x", U(o[0])), ("y", U(o[1]))):
                dv = m.NewIntVar(0, 2 * max(W, H), ""); m.AddAbsEquality(dv, V[b2][k] - V[b1][k] - d); twin_dev.append(dv)
    # objective: current-weighted L1 distance between block centres (x2 to stay integral), and to fixed partners
    netblocks = collections.defaultdict(set); netfixed = collections.defaultdict(list)
    for r in B.fp:
        b = I["owner"].get(r)
        for p in B.pads(r) if (b or B.fixed(r)) else []:
            if not p["net"] or p["net"] in C.plane: continue
            if b in V: netblocks[p["net"]].add(b)
            elif B.fixed(r): netfixed[p["net"]].append((p["x"], p["y"]))
    pairs = collections.Counter(); fixedpulls = collections.Counter()
    for n, bs in netblocks.items():
        w = C.w(n); bs = sorted(bs)
        for i in range(len(bs)):
            for j in range(i + 1, len(bs)): pairs[bs[i], bs[j]] += w
            for (fx, fy) in netfixed.get(n, [])[:4]: fixedpulls[bs[i], round(fx, 1), round(fy, 1)] += w
    terms = []
    def cx(v): return v["x"] + v["x1"]
    def cy(v): return v["y"] + v["y1"]
    for (a, b), w in pairs.items():
        dx = m.NewIntVar(0, 2 * W, ""); dy = m.NewIntVar(0, 2 * H, "")
        m.AddAbsEquality(dx, cx(V[a]) - cx(V[b])); m.AddAbsEquality(dy, cy(V[a]) - cy(V[b]))
        terms.append((int(round(w * 10)), dx)); terms.append((int(round(w * 10)), dy))
    for (a, fx, fy), w in fixedpulls.items():
        dx = m.NewIntVar(0, 2 * W, ""); dy = m.NewIntVar(0, 2 * H, "")
        m.AddAbsEquality(dx, cx(V[a]) - 2 * U(fx - bx0)); m.AddAbsEquality(dy, cy(V[a]) - 2 * U(fy - by0))
        terms.append((int(round(w * 10)), dx)); terms.append((int(round(w * 10)), dy))
    m.Minimize(sum(c * v for c, v in terms) + sum(500 * v for v in twin_dev))
    s = cp_model.CpSolver(); s.parameters.max_time_in_seconds = tlimit; s.parameters.num_workers = 4; s.parameters.random_seed = seed
    t0 = time.time(); st = s.Solve(m); dt = time.time() - t0
    name = s.StatusName(st)
    out = {}
    if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for b, v in V.items():
            out[b] = [bx0 + s.Value(v["x"]) * UNIT, by0 + s.Value(v["y"]) * UNIT, bx0 + s.Value(v["x1"]) * UNIT, by0 + s.Value(v["y1"]) * UNIT]
    return out, name, dt

# ------------------------------------------------------------------ step 2: core parts
def place_core(C, r, boxes, placed, rots=None, extra_cost=None):
    """grid search for one multi-pad part; returns (cost, x, y, q) or None"""
    B, I = C.B, C.I
    side = "F"
    blk = I["owner"].get(r); bb = boxes.get(blk)
    NP = C.netpads
    # targets per net: placed pads (box)
    mine = collections.defaultdict(list)
    for i, p in enumerate(B.fp[r]["pads"]):
        if C.w(p["net"]) > 0: mine[p["net"]].append(i)
    # power nets (1 A and up) pull only toward parts of the same block or the part's neighbours on a path line:
    # a pack-wide net such as PACK_P would otherwise drag a part to whatever placed pad of it is nearest
    mates = set(I["blocks"].get(blk, [])) | C.pathnb.get(r, set())
    def ok_partner(n, q):
        if q["ref"] not in placed or q["ref"] == r: return False
        return C.w(n) < 1.0 or q["ref"] in mates or not mates
    tgt = {n: [q["box"] for q in NP.get(n, []) if ok_partner(n, q)] for n in mine}
    # search centre
    pts = [((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, C.w(n)) for n, L in tgt.items() for b in L]
    anchor = [t for a_, t, mx in I["near"] if a_ == r] + [t for a_, t, *_ in I["side"] if a_ == r]
    anchor = [B.court(t.split(".")[0]) if t.split(".")[0] in B.fp else boxes.get(t) for t in anchor]
    anchor = [x for x in anchor if x]
    if anchor:
        cx = sum((x[0] + x[2]) / 2 for x in anchor) / len(anchor); cy = sum((x[1] + x[3]) / 2 for x in anchor) / len(anchor)
    elif bb: cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    elif pts:
        ws = sum(w for _, _, w in pts); cx = sum(x * w for x, _, w in pts) / ws; cy = sum(y * w for _, y, w in pts) / ws
    else: cx, cy = (B.box[0] + B.box[2]) / 2, (B.box[1] + B.box[3]) / 2
    obs = [B.court(q) for q in placed if B.side(q) == side and q != r] + [k["box"] for k in B.keepouts if side + ".Cu" in k.get("layers", [])]
    TH = [q for r2 in placed for q in B.pads(r2) if q["th"]]
    poly = B.outline_poly()
    from shapely.geometry import box as sbox
    from shapely import prepared
    pp = prepared.prep(poly.buffer(-0.01))
    rules_near = [n for n in B.rules.get("near", []) if n["a"] == r and any(b in placed for b in n["b"])]
    bound = [b for b in B.rules.get("bound", []) if b["part"] == r and b["to"] in placed]
    inear = [(t, mx) for a, t, mx in I["near"] if a == r]
    iside = [(t, sd, g) for a, t, sd, g in I["side"] if a == r]
    best = None
    span = 0.0
    if bb: span = max(bb[2] - bb[0], bb[3] - bb[1]) / 2 + 3.0
    if anchor:
        c0 = B.fp[r]["court"]; span = max(span, max(c0[2] - c0[0], c0[3] - c0[1]) + max([mx for a_, t, mx in I["near"] if a_ == r] or [3.0]))
    whole = max(B.box[2] - B.box[0], B.box[3] - B.box[1])
    for rad, step in ((max(span, 6.0), 0.1), (max(span, 6.0) * 2 + 6, 0.1), (whole, 0.1)):
        g = np.arange(-rad, rad + 1e-9, step)
        GX, GY = np.meshgrid(cx + g, cy + g); GX = np.round(GX.ravel() / 0.05) * 0.05; GY = np.round(GY.ravel() / 0.05) * 0.05
        for q in (rots if rots else [0, 90, 180, 270]):
            B.P[r] = [0.0, 0.0, q, side]
            c = B.court(r); pads = B.pads(r)
            X0, Y0, X1, Y1 = GX + c[0], GY + c[1], GX + c[2], GY + c[3]
            ok = ~PV.boxes_hit(X0, Y0, X1, Y1, obs, 0.0)
            for hq in TH:
                for p in pads:
                    if hq["net"] and hq["net"] == p["net"]: continue
                    pb = p["box"]; hb = hq["box"]; hc = 0.2
                    ok &= ~((np.minimum(GX + pb[2] + hc, hb[2]) > np.maximum(GX + pb[0] - hc, hb[0])) & (np.minimum(GY + pb[3] + hc, hb[3]) > np.maximum(GY + pb[1] - hc, hb[1])))
            cost = np.zeros(len(GX))
            for n, idx in mine.items():
                if not tgt[n]: continue
                d = None
                for i in idx:
                    p = pads[i]; PX, PY = GX + p["x"], GY + p["y"]
                    di = np.min(np.stack([PV.gap_to_box(PX, PY, tb) for tb in tgt[n]]), axis=0)
                    d = di if d is None else np.minimum(d, di)
                cost += C.w(n) * d
            if bb:
                out = np.maximum(np.maximum(bb[0] - X0, X1 - bb[2]), 0) + np.maximum(np.maximum(bb[1] - Y0, Y1 - bb[3]), 0)
                cost += 2.0 * out
            for n in rules_near:
                gs = np.min(np.stack([np.hypot(np.maximum(np.maximum(B.court(b)[0] - X1, X0 - B.court(b)[2]), 0), np.maximum(np.maximum(B.court(b)[1] - Y1, Y0 - B.court(b)[3]), 0)) for b in n["b"] if b in placed]), axis=0)
                ok &= gs <= n["max"]
            for bd in bound:
                tp = [qq for qq in B.pads(bd["to"]) if qq["num"] in [str(x) for x in bd["pads"]]]
                for net in {qq["net"] for qq in tp}:
                    myp = [p for p in pads if p["net"] == net]
                    if not myp: continue
                    d = np.min(np.stack([PV.gap_to_box(GX + p["x"], GY + p["y"], qq["box"]) for p in myp for qq in tp if qq["net"] == net]), axis=0)
                    ok &= d <= bd["max"]
            for t, mx in inear:
                if "." in t:
                    tr, tn = t.split(".", 1)
                    tq = [qq for qq in B.pads(tr) if qq["num"] == tn]
                    myp = [p for p in pads if tq and p["net"] == tq[0]["net"]] or pads
                    d = np.min(np.stack([PV.gap_to_box(GX + p["x"], GY + p["y"], qq["box"]) for p in myp for qq in tq]), axis=0)
                else:
                    T = B.court(t); d = np.hypot(np.maximum(np.maximum(T[0] - X1, X0 - T[2]), 0), np.maximum(np.maximum(T[1] - Y1, Y0 - T[3]), 0))
                # soft past MAX (5 per mm), hard past MAX + 2 mm: a tight line must not leave a part with no spot
                cost += 5.0 * np.maximum(d - mx, 0); ok &= d <= mx + 2.0
            for t, sd, gp in iside:
                T = boxes.get(t) or B.court(t)
                v = (Y1 + gp - T[1]) if sd == "N" else (T[3] + gp - Y0) if sd == "S" else (X1 + gp - T[0]) if sd == "W" else (T[2] + gp - X0)
                cost += 5.0 * np.maximum(v, 0)                                  # soft: 5 per mm on the wrong side
            if extra_cost: cost += extra_cost(GX, GY, q, pads)
            cost += 0.01 * np.hypot(GX - cx, GY - cy)
            idx = np.nonzero(ok)[0]
            if len(idx):
                inside = np.array([pp.contains(sbox(X0[i], Y0[i], X1[i], Y1[i])) for i in idx], bool)
                ok[idx[~inside]] = False
            if ok.any():
                i = int(np.argmin(np.where(ok, cost, np.inf)))
                if best is None or cost[i] < best[0]: best = (float(cost[i]), float(GX[i]), float(GY[i]), q)
        if best is not None: break
    return best

def hot_extra(C, cap, placed):
    """cost for a hot-loop first capacitor: pad gaps to the switch supply / return pads, x 10"""
    B = C.B; h = C.first[cap]; sup, ret = plib.norm_net(h["supply"]), plib.norm_net(h["ret"]); sw = h["switch_pins"]; swr = sw[0].split(".")[0]
    if swr not in placed: return None
    rr = sw[-1].split(".")[0]      # the part the loop leaves the switch by (the switch itself, or a discrete leg's shunt)
    sp = [p for p in B.pads(swr) if p["num"] in B.pin_pads(sw[0])]; rp = [p for p in B.pads(rr) if p["num"] in B.pin_pads(sw[-1])] if rr in placed else []
    def f(GX, GY, q, pads):
        c = np.zeros(len(GX))
        for p in pads:
            T = sp if p["net"] == sup else rp if p["net"] == ret else []
            if T: c += 10 * np.min(np.stack([PV.gap_to_box(GX + p["x"], GY + p["y"], t["box"]) for t in T]), axis=0)
        return c
    return f

def twin_name(B, r, I):
    for b1, b2, off in I["twin"]:
        if r in I["blocks"].get(b2, []):
            tw = B.rules.get("twin", {})
            m = re.match(r"([A-Z]+)(\d)(\d*)$", r)
            if m and m.group(2) == str(tw.get("to")):
                src = m.group(1) + str(tw.get("from")) + m.group(3)
                return src, off or tuple(tw.get("offset", (0, 0)))
    return None, None

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    logf = open(opt["log"], "w") if opt.get("log") else None
    def log(s):
        print(s)
        if logf: logf.write(s + "\n")
    B = plib.Board(a[0], constraints=os.environ.get("BOARD_CONSTRAINTS"), netlist=os.environ.get("BOARD_NETLIST"))
    I = parse(a[1], B)
    C = Ctx(B, I, log)
    movable = [r for r in B.fp if not B.fixed(r)]
    # passives left to passives.py
    hot, draw = C.hot, set()
    for d in B.con.get("draw", {}).values():
        for v in d.values():
            if isinstance(v, list): draw |= set(v)
            elif isinstance(v, str) and re.match(r"[A-Z]+\d", v): draw.add(v)
    power = set(B.rules.get("power_parts", []))
    small = {r for r in movable if re.match(r"[CR]\d", r) and len(B.fp[r]["pads"]) == 2 and r not in hot and r not in draw and r not in power}
    core = [r for r in movable if r not in small]
    unb = [r for r in movable if r not in I["owner"]]
    if unb: log("intent: %d movable parts in no block (placed near their nets): %s" % (len(unb), " ".join(sorted(unb)[:30])))
    # step 1
    C.small = small
    # CP-SAT boxes only for blocks that a near / side / region line names; the others have no box
    named = {x for k in ("near", "side", "region") for t in I[k] for x in (t[0], t[1]) if isinstance(x, str) and x in I["blocks"]}
    named |= {x for t in I["twin"] for x in t[:2] if (t[0] in named or t[1] in named)}
    Ib = dict(I); Ib["blocks"] = collections.OrderedDict((b, v) for b, v in I["blocks"].items() if b in named)
    Ib["near"] = [t for t in I["near"] if t[0] in named]
    Ib["side"] = [t for t in I["side"] if t[0] in named]
    Ib["region"] = [t for t in I["region"] if t[0] in named]
    Ib["twin"] = [t for t in I["twin"] if t[0] in named and t[1] in named]
    Cb = Ctx(B, Ib, log); Cb.small = small
    boxes, st, dt, fill = {}, "no block lines", 0.0, 0
    for fill in (2.5, 2.0, 1.6, 1.3, 1.0) if Ib["blocks"] else ():
        boxes, st, dt = solve_blocks(Cb, seed=int(opt.get("seed", 0)), fill=fill)
        if boxes: break
    log("blocks: CP-SAT %s in %.1f s, box area = part area x %.2f" % (st, dt, fill))
    for b, bb in boxes.items(): log("  block %-12s %6.2f %6.2f %6.2f %6.2f  (%d parts)" % (b, bb[0], bb[1], bb[2], bb[3], len(I["blocks"][b])))
    if Ib["blocks"] and not boxes:
        I = Ib
        # name the lines that cannot hold together: add them one at a time, keep each that still solves
        import copy
        G = ("near", "side", "region"); J = copy.deepcopy(I); bad = []
        for k in G: J[k] = []
        for k in G:
            for item in I[k]:
                J[k].append(item)
                Cj = Ctx(B, J, log); Cj.small = small
                if not solve_blocks(Cj, tlimit=5.0, fill=fill)[0]: J[k].pop(); bad.append((k, item))
        for k, item in bad: log("blocks: CONFLICT %s %s (with the lines before it)" % (k, " ".join(str(x) for x in item)))
        raise SystemExit("blocks: no solution (%s) even at box area x %.2f; loosen or drop the CONFLICT lines" % (st, fill))
    placed = {r for r in B.fp if B.fixed(r)}
    lines = []
    def put(r, x, y, q, why):
        B.P[r] = [round(x, 4), round(y, 4), q, "F"]; B.moved.add(r); placed.add(r)
        lines.append("%s %.4f %.4f r%d   # %s" % (r, x, y, q, why))
        for p in B.pads(r):
            if p["net"]: C.netpads.setdefault(p["net"], []).append(p)
    for r2 in placed:
        for p in B.pads(r2):
            if p["net"]: C.netpads.setdefault(p["net"], []).append(p)
    for r, (x, y, q) in I["place"].items(): put(r, x, y, q, "hand line")
    # order: path lines, then core parts by current weight, Port 1 before Port 2
    C.pathnb = collections.defaultdict(set)
    for P in I["path"]:
        for x, y in zip(P, P[1:]): C.pathnb[x].add(y); C.pathnb[y].add(x)
    order = []
    for P in I["path"]:
        for r in P:
            if r in core and r not in order and r not in placed: order.append(r)
    def wt(r): return sum(C.w(p["net"]) for p in B.fp[r]["pads"])
    rest = sorted([r for r in core if r not in order and r not in placed], key=lambda r: (-wt(r) - (5 if re.match(r"[UQL]\d", r) else 0), r))
    order += rest
    # a part named as the target of another part's side / near line goes first
    deps = collections.defaultdict(set)
    for a_, t, *_ in I["near"] + I["side"]:
        t = t.split(".")[0]
        if a_ in B.fp and t in B.fp and t in core and t != a_: deps[a_].add(t)
    done_, out_ = set(placed), []
    def visit(r, stack=()):
        if r in done_ or r in stack: return
        for t in sorted(deps.get(r, ())): visit(t, stack + (r,))
        done_.add(r); out_.append(r)
    for r in order: visit(r)
    order = [r for r in out_ if r in core]
    twinned = 0
    deferred = []
    for r in order:
        if r in placed: continue
        src, off = twin_name(B, r, I)
        if src:
            deferred.append(r); continue
        ex = hot_extra(C, r, placed) if r in C.first else None
        res = place_core(C, r, boxes, placed, rots=[I["turn"][r]] if r in I["turn"] else None, extra_cost=ex)
        if res is None: log("core: no legal spot for %s" % r); continue
        put(r, res[1], res[2], res[3], "core, cost %.2f" % res[0])
        # a switch just placed: its hot-loop first capacitor next, before anything takes the spot
        for cap, h in C.first.items():
            if h["switch_pins"][0].split(".")[0] == r and cap not in placed and cap in core and not twin_name(B, cap, I)[0]:
                res = place_core(C, cap, boxes, placed, rots=[I["turn"][cap]] if cap in I["turn"] else None, extra_cost=hot_extra(C, cap, placed))
                if res: put(cap, res[1], res[2], res[3], "hot-loop first capacitor of %s, cost %.2f" % (r, res[0]))
    for r in deferred:
        src, off = twin_name(B, r, I)
        if src in placed and src in B.moved:
            x, y, q, s = B.P[src]
            B.P[r] = [x + off[0], y + off[1], q, "F"]
            c = B.court(r)
            clash = [o for o in placed if o != r and B.side(o) == "F" and min(box_overlap(c, B.court(o))) > 0.06]
            if not clash and not B.off_board(r):
                put(r, x + off[0], y + off[1], q, "twin of %s" % src); twinned += 1; continue
            log("twin: %s at %s's spot hits %s; searched instead" % (r, src, " ".join(clash[:3]) or "the outline"))
        ex = hot_extra(C, r, placed) if r in C.first else None
        res = place_core(C, r, boxes, placed, rots=[I["turn"][r]] if r in I["turn"] else None, extra_cost=ex)
        if res is None: log("core: no legal spot for %s" % r); continue
        put(r, res[1], res[2], res[3], "core (twin fallback), cost %.2f" % res[0])
    # placement so far -> passives
    pj = a[2] + ".core.json"
    json.dump(B.changed(), open(pj, "w"))
    pm = a[2] + ".passives"
    cmd = [sys.executable, os.path.join(HERE, "passives.py"), a[0], pj, a[2] + ".all.json", "--moves=" + pm]
    if opt.get("copper"): cmd.append("--copper=" + opt["copper"])
    # passives.py places only parts in its auto set; the core parts already sit where we put them
    r = subprocess.run(cmd, capture_output=True, text=True)
    log((r.stdout.strip().splitlines() or ["passives: no output"])[-1] + (("\n" + r.stderr[-800:]) if r.returncode else ""))
    with open(a[2], "w") as f:
        f.write("# intent.py from %s: %d core lines, then passives.py\n" % (a[1], len(lines)))
        f.write("\n".join(lines) + "\n")
        f.write(open(pm).read() if os.path.exists(pm) else "")
    log("intent: %d lines in, %d core parts placed (%d by hand lines, %d twin copies), %d blocks, CP-SAT %s in %.1f s"
        % (I["n"], len(lines), len(I["place"]), twinned, len(boxes), st, dt))

if __name__ == "__main__":
    main()

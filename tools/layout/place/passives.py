"""passives.py <base dump.json> <placement.json> <out placement.json> [options]
Places the small two-pad parts (capacitors and resistors) by tool, from the parts the agent placed (chips, FETs,
power-stage parts, hot-loop first capacitors). The agent no longer writes coordinates for them.

Which parts (default --auto): every movable two-pad C* / R* that is not a hot-loop capacitor, not in a power stage's
'draw' list, not in the rules' power_parts. --refs=C401,R4* names them instead; --keep=REFS leaves those where the
placement has them.

Each part goes where its pads are closest to the pads they connect to, by a grid search (0.05 mm, four turns):
  - pads on plane nets (GND, 3V3) cost nothing (the planner gives them a via), except the pad of a capacitor on the
    net of the pin it serves (a 3V3 supply pin): that pad goes to that pin;
  - a served pin (constraints 'serves') weighs 3, an IC or FET pin 2, any other placed pad 1; pour nets 0.3;
  - it must not overlap any courtyard on its side, leave the outline, enter a no-footprint keep-out, come within
    0.2 mm of a drilled pad of another net, or cover a via from copper.txt;
  - it should not stand in a fine-pitch pin's access strip (1.0 mm out from the pad) unless it shares that pin's net:
    each strip it covers costs 2 mm;
  - its non-plane pads should not land within 0.375 mm of a copper.txt via of another net.
Order: served capacitors first, smallest value first (the smallest sits closest to the pin), then the rest, always
the part with the most weight already placed next. Port 2 parts (rules 'twin') first try their Port 1 twin's spot +
the port offset when their anchor chip is twinned too, so the ports stay copies.

Tuning: --gap=MM keeps that much room between two tool-placed parts (a track's way between them, default 0);
--strip_mm (1.0), --strip_price (2.0 per strip), --strip_pitch (0.65: chips with this pitch or finer get strips).
--corridor_price (4): price per high-current band (minimum spanning tree of a 1 A+ net's placed pads, 0.4 mm per
amp wide) a part on other nets covers, twice that for the 2.5 mm in front of a chip pin on such a net.
--avoid=FILE: JSON list of [x, y, r]: no courtyard of a placed part within r mm of the point (repair.py writes it
from the trial route's blocked pins).
--moves=FILE writes the placed parts as absolute move lines (REF x y rN) to append to a moves.txt.
Last line: 'passives: <n> placed, <m> twin copies, <k> with strip cost, mean cost <c> mm'."""
import sys, os, json, re, math, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import plib
from plib import box_gap

NORM = {"N": (0, -1), "S": (0, 1), "W": (-1, 0), "E": (1, 0)}
STEP = 0.05

def cap_uF(v):
    m = re.match(r"\s*([\d.]+)\s*([pnuµm]?)", v or "")
    if not m: return None
    return float(m.group(1)) * {"p": 1e-6, "n": 1e-3, "u": 1.0, "µ": 1.0, "m": 1e3, "": 1e6}[m.group(2)]

def pad_side(B, r, pads):
    """N/E/S/W per pad from its position in the courtyard; C for a centre pad"""
    c = B.court(r); cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2; out = []
    for p in pads:
        dx, dy = p["x"] - cx, p["y"] - cy; hw, hh = (c[2] - c[0]) / 2, (c[3] - c[1]) / 2
        if abs(dx) < 0.35 * hw and abs(dy) < 0.35 * hh: out.append("C"); continue
        out.append(("E" if dx > 0 else "W") if abs(dx) / max(hw, 1e-6) > abs(dy) / max(hh, 1e-6) else ("S" if dy > 0 else "N"))
    return out

def hand_copper(path):
    """copper.txt -> (vias [(net, x, y)], F.Cu track points [(net, x, y, r)]); 'shift' lines applied"""
    vias, pts = [], []
    if not path or not os.path.exists(path): return vias, pts
    dx = dy = 0.0
    for ln in open(path):
        t = ln.split("#")[0].split()
        if not t: continue
        try:
            if t[0] == "shift": dx, dy = float(t[1]), float(t[2]); continue
            if t[0] == "via":
                for xy in t[2:]:
                    x, y = map(float, xy.split(",")[:2]); vias.append((t[1], x + dx, y + dy))
            if t[0] == "track" and t[2] == "F.Cu":
                w = float(t[3]); P = [tuple(map(float, xy.split(",")[:2])) for xy in t[4:]]
                for (x0, y0), (x1, y1) in zip(P, P[1:]):
                    n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 0.1))
                    for k in range(n + 1):
                        pts.append((t[1], x0 + (x1 - x0) * k / n + dx, y0 + (y1 - y0) * k / n + dy, w / 2 + 0.15))
        except (ValueError, IndexError): pass
    return vias, pts

def same_net(cn, pn):
    """copper.txt net name (NAME@N, a full name or its end) against a pad's net"""
    if "@" in cn:
        nm, n = cn.rsplit("@", 1); cn = plib.norm_net(os.environ.get("NET_AT_FMT", "/USB Port %s/%s") % (n, nm))
    cn = plib.norm_net(cn)
    return pn == cn or pn.endswith("/" + cn)

def boxes_hit(X0, Y0, X1, Y1, obs, margin=0.0):
    """for candidate boxes (arrays) -> bool array: overlaps any obstacle box by more than margin both ways"""
    if not len(obs): return np.zeros(len(X0), bool)
    O = np.array(obs)
    ox = np.minimum(X1[:, None], O[None, :, 2]) - np.maximum(X0[:, None], O[None, :, 0])
    oy = np.minimum(Y1[:, None], O[None, :, 3]) - np.maximum(Y0[:, None], O[None, :, 1])
    return ((ox > margin) & (oy > margin)).any(1)

def boxes_count(X0, Y0, X1, Y1, obs):
    if not len(obs): return np.zeros(len(X0))
    O = np.array(obs)
    ox = np.minimum(X1[:, None], O[None, :, 2]) - np.maximum(X0[:, None], O[None, :, 0])
    oy = np.minimum(Y1[:, None], O[None, :, 3]) - np.maximum(Y0[:, None], O[None, :, 1])
    return ((ox > 0.02) & (oy > 0.02)).sum(1)

def gap_to_box(X, Y, b):
    dx = np.maximum(np.maximum(b[0] - X, X - b[2]), 0.0); dy = np.maximum(np.maximum(b[1] - Y, Y - b[3]), 0.0)
    return np.hypot(dx, dy)

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    B = plib.Board(a[0], constraints=os.environ.get("BOARD_CONSTRAINTS"), netlist=os.environ.get("BOARD_NETLIST"))
    B.set(json.load(open(a[1])))
    R = B.rules; con = B.con
    plane = set(R.get("plane_nets", ["GND", "3V3"])); pour = set(R.get("pour_nets", []))
    pour |= {plib.norm_net(k) for k, v in con.get("nets", {}).items() if v.get("kind") == "power"}
    pour -= plane
    hot = {c for h in con.get("hot_loops", {}).values() for c in h["caps"]}
    draw = set()
    for d in con.get("draw", {}).values():
        for v in d.values():
            if isinstance(v, list): draw |= set(v)
            elif isinstance(v, str) and re.match(r"[A-Z]+\d", v): draw.add(v)
    power = set(R.get("power_parts", []))
    if opt.get("refs"): S = B.refs(opt["refs"])
    else:
        S = [r for r in B.fp if not B.fixed(r) and re.match(r"[CR]\d", r) and len(B.fp[r]["pads"]) == 2
             and r not in hot and r not in draw and r not in power]
    keep = set(B.refs(opt["keep"])) if opt.get("keep") else set()
    S = [r for r in S if r not in keep]
    Sset = set(S); placed = set(r for r in B.fp if r not in Sset and r not in B.unplaced())
    serves = con.get("serves", {}); comps = B.net.get("comps", {})
    vias, tpts = hand_copper(opt.get("copper"))
    hc = R.get("hole_clear_mm", 0.2)
    poly = B.outline_poly()
    from shapely.geometry import box as sbox
    from shapely import prepared
    ppoly = prepared.prep(poly.buffer(-0.01))
    tw = R.get("twin") or {}
    twoff = tw.get("offset", [0, 0])
    def twin_src(r):
        m = re.match(r"([A-Z]+)(\d)(\d*)$", r)
        if tw and m and m.group(2) == str(tw["to"]): return m.group(1) + str(tw["from"]) + m.group(3)
        return None

    # fine-pitch access strips (1.0 mm out from each signal pin of fine-pitch chips)
    fp_mm = float(opt.get("strip_pitch", 0.65)); SL = float(opt.get("strip_mm", 1.0)); SW = float(opt.get("strip_price", 2.0))
    GAP = float(opt.get("gap", 0.0))
    AVOID = [tuple(v) for v in json.load(open(opt["avoid"]))] if opt.get("avoid") else []
    strips = []          # (net, box, side)
    chips = [r for r in placed if re.match(r"U\d", r)]
    for chip in chips:
        cps = B.pads(chip)
        if len(cps) < 6: continue
        pitch = min((math.hypot(p["x"] - q["x"], p["y"] - q["y"]) for i, p in enumerate(cps) for q in cps[i + 1:]), default=9)
        if pitch > fp_mm + 0.01: continue
        sides = pad_side(B, chip, cps)
        for p, s in zip(cps, sides):
            if s == "C" or not p["net"] or p["net"].startswith("unconnected-"): continue
            b = p["box"]; nx, ny = NORM[s]
            st = [b[0] if nx == 0 else (b[2] if nx > 0 else b[0] - SL), b[1] if ny == 0 else (b[3] if ny > 0 else b[1] - SL),
                  b[2] if nx == 0 else (b[2] + SL if nx > 0 else b[0]), b[3] if ny == 0 else (b[3] + SL if ny > 0 else b[1])]
            strips.append((p["net"], st, B.side(chip)))

    # power corridors: for every net of 1 A or more, the minimum spanning tree over the placed pads of its parts
    # (two-pad parts the tool places excluded), each edge a band 0.4 mm per amp wide (0.8 to 2.5 mm). A part on other
    # nets that stands in a band blocks that net's pour: --corridor_price (default 4) per band edge it covers.
    CP = float(opt.get("corridor_price", 4.0))
    cur = {plib.norm_net(k): float(v["current_a"]) for k, v in con.get("nets", {}).items() if v.get("current_a")}
    corridors = []       # (net, x array, y array, radius)
    if CP > 0:
        netpads0 = B.nets()
        for n, amps in cur.items():
            if amps < 1.0 or n in plane: continue
            P = [(q["x"], q["y"]) for q in netpads0.get(n, []) if q["ref"] in placed and q["ref"] not in Sset]
            P = list(dict.fromkeys((round(x, 2), round(y, 2)) for x, y in P))
            if len(P) < 2: continue
            inn = {0}; edges = []
            while len(inn) < len(P):
                d, i, j = min((math.hypot(P[i][0] - P[j][0], P[i][1] - P[j][1]), i, j) for i in inn for j in range(len(P)) if j not in inn)
                inn.add(j); edges.append((P[i], P[j]))
            rad = min(max(0.4 * amps, 0.8), 2.5) / 2
            for (x0, y0), (x1, y1) in edges:
                L = math.hypot(x1 - x0, y1 - y0)
                if L < 0.3: continue
                k = max(2, int(L / 0.25) + 1)
                corridors.append((n, np.linspace(x0, x1, k), np.linspace(y0, y1, k), rad))

    # power pin mouths: the 2.5 mm in front of every chip pin on a 1 A+ net, where its pour comes in
    mouths = []
    if CP > 0:
        for chip in [q for q in placed if re.match(r"U\d", q) and q not in Sset]:
            cps = B.pads(chip); sides = pad_side(B, chip, cps)
            for p, sd in zip(cps, sides):
                if sd == "C" or cur.get(p["net"], 0) < 1.0: continue
                b = p["box"]; nx, ny = NORM[sd]; L = 2.5; e = 0.25
                mouths.append((p["net"], [b[0] - e if nx == 0 else (b[2] if nx > 0 else b[0] - L), b[1] - e if ny == 0 else (b[3] if ny > 0 else b[1] - L),
                                          b[2] + e if nx == 0 else (b[2] + L if nx > 0 else b[0]), b[3] + e if ny == 0 else (b[3] + L if ny > 0 else b[1])], B.side(chip)))

    def obstacles(r, side):
        g = lambda c, q: [c[0] - GAP, c[1] - GAP, c[2] + GAP, c[3] + GAP] if q in Sset else c
        cb = [g(B.court(q), q) for q in placed if B.side(q) == side and q != r]
        cb += [k["box"] for k in B.keepouts if side + ".Cu" in k.get("layers", [])]
        return cb
    TH = [q for r2 in B.fp if r2 not in Sset for q in B.pads(r2) if q["th"]]

    def weight_of(pad_net, q, r):
        if pad_net in pour: return 0.3
        w = 2.0 if re.match(r"[UQ]\d", q["ref"]) else 1.0
        sv = serves.get(r)
        if sv and q["ref"] == sv.split(".")[0] and q["num"] in B.pin_pads(sv): w = 3.0
        return w

    NP = {}
    def targets(r):
        """per pad index: list of (weight, box) of placed pads on its net"""
        out = []; netpads = NP
        for p in B.fp[r]["pads"]:
            n = p["net"]; L = []
            sv = serves.get(r); sr = sv.split(".")[0] if sv else None
            spads = [q for q in B.pads(sr) if q["num"] in B.pin_pads(sv) and q["net"] == n] if sr in placed else []
            if spads:                          # the pad on the served pin's net goes to that pin and nowhere else
                L = [(3.0, q["box"]) for q in spads]
            elif sv and n in plane: pass
            elif n and n not in plane and not n.startswith("unconnected-"):
                for q in netpads.get(n, []):
                    if q["ref"] == r or q["ref"] not in placed: continue
                    L.append((weight_of(n, q, r), q["box"]))
            out.append(L)
        return out

    def placed_weight(r):
        return sum(max((w for w, _ in L), default=0) for L in targets(r))

    def legal_and_cost(r, side, X, Y, q, T, obs, allow_strips=True):
        """X, Y candidate origins for turn q -> (ok mask, cost array, strip count)"""
        B.P[r] = [0.0, 0.0, q, side]
        c = B.court(r); pads = B.pads(r)
        X0, Y0, X1, Y1 = X + c[0], Y + c[1], X + c[2], Y + c[3]
        ok = ~boxes_hit(X0, Y0, X1, Y1, obs, 0.0)
        idx = np.nonzero(ok)[0]
        if len(idx):
            inside = np.array([ppoly.contains(sbox(X0[i], Y0[i], X1[i], Y1[i])) for i in idx], bool)
            ok[idx[~inside]] = False
        cost = np.zeros(len(X)); nstrip = np.zeros(len(X))
        for i, p in enumerate(pads):
            PX, PY = X + p["x"], Y + p["y"]; pb = p["box"]
            if T[i]:
                d = np.min(np.stack([w * gap_to_box(PX, PY, tb) for w, tb in T[i]]), axis=0)
                cost += d
            # drilled pads of other nets
            for hq in TH:
                if hq["net"] and hq["net"] == p["net"]: continue
                hb = hq["box"]
                bx0, by0, bx1, by1 = X + pb[0] - hc, Y + pb[1] - hc, X + pb[2] + hc, Y + pb[3] + hc
                ok &= ~((np.minimum(bx1, hb[2]) > np.maximum(bx0, hb[0])) & (np.minimum(by1, hb[3]) > np.maximum(by0, hb[1])))
            for vn, vx, vy in vias:
                if same_net(vn, p["net"]): continue
                bx0, by0, bx1, by1 = X + pb[0], Y + pb[1], X + pb[2], Y + pb[3]
                dx = np.maximum(np.maximum(bx0 - vx, vx - bx1), 0); dy = np.maximum(np.maximum(by0 - vy, vy - by1), 0)
                ok &= np.hypot(dx, dy) >= 0.375
        # hand F.Cu tracks of other nets: clear of the pads
        for i, p in enumerate(pads):
            pb = p["box"]
            near = [(tx, ty, tr) for tn, tx, ty, tr in tpts if not same_net(tn, p["net"]) and abs(tx - X.mean()) < 30 and abs(ty - Y.mean()) < 30]
            for tx, ty, tr in near:
                bx0, by0, bx1, by1 = X + pb[0], Y + pb[1], X + pb[2], Y + pb[3]
                dx = np.maximum(np.maximum(bx0 - tx, tx - bx1), 0); dy = np.maximum(np.maximum(by0 - ty, ty - by1), 0)
                ok &= np.hypot(dx, dy) >= tr
        # --avoid discs (repair loop): no courtyard within r of the point
        for ax, ay, ar in AVOID:
            dx = np.maximum(np.maximum(X0 - ax, ax - X1), 0); dy = np.maximum(np.maximum(Y0 - ay, ay - Y1), 0)
            ok &= np.hypot(dx, dy) >= ar
        # vias under the courtyard
        for vn, vx, vy in vias:
            ok &= ~((X0 < vx) & (vx < X1) & (Y0 < vy) & (vy < Y1))
        mynets = {p["net"] for p in pads}
        if corridors:
            mx, my = float(np.mean(X)), float(np.mean(Y)); span = float(np.ptp(X) + np.ptp(Y)) + 10
            for n, cx_, cy_, rad in corridors:
                if n in mynets: continue
                sel = (np.abs(cx_ - mx) < span) & (np.abs(cy_ - my) < span)
                if not sel.any(): continue
                px, py = cx_[sel], cy_[sel]
                hit = np.zeros(len(X), bool)
                for qx, qy in zip(px, py):
                    hit |= (X0 - rad < qx) & (qx < X1 + rad) & (Y0 - rad < qy) & (qy < Y1 + rad)
                cost = cost + CP * hit
        mb = [st for n, st, s in mouths if s == side and n not in mynets]
        if mb: cost = cost + 2 * CP * boxes_count(X0, Y0, X1, Y1, mb)
        sb = [st for n, st, s in strips if s == side and n not in mynets]
        nstrip = boxes_count(X0, Y0, X1, Y1, sb)
        cost = cost + SW * nstrip
        return ok, cost, nstrip

    order_serve = sorted([r for r in S if r in serves], key=lambda r: (cap_uF(comps.get(r, {}).get("value") or B.value(r)) or 1.0, r))
    todo = list(S); done = []; twins = 0; withstrip = 0; costs = []
    lines = []
    while todo:
        NP.clear(); NP.update(B.nets())
        # serve caps in value order first (Port 1 before Port 2 so twins can copy), then most weight placed
        cand = [r for r in order_serve if r in todo]
        if cand:
            p1 = [r for r in cand if not twin_src(r) or twin_src(r) not in todo]
            r = p1[0] if p1 else cand[0]
        else:
            ws = sorted(((placed_weight(r), -int(bool(twin_src(r) and twin_src(r) in todo)), r) for r in todo), reverse=True)
            r = ws[0][2]
        todo.remove(r)
        side = "F"; T = targets(r); obs = obstacles(r, side)
        best = None
        # twin copy
        src = twin_src(r)
        if src and src in done:
            sx, sy, sq, ss = B.P[src]
            X = np.array([round(sx + twoff[0], 4)]); Y = np.array([round(sy + twoff[1], 4)])
            ok, cost, ns = legal_and_cost(r, side, X, Y, sq, T, obs)
            # accept the copy only if it is as good as the twin's own cost + 0.3 mm
            if ok[0]:
                srccost = costs[done.index(src)] if src in done else 0
                if cost[0] <= srccost + 0.3: best = (cost[0], X[0], Y[0], sq, ns[0]); twins += 1
        if best is None:
            # search centre: weighted mean of target box centres, else the 2-hop placed pads, else board centre
            pts = [(w, (tb[0] + tb[2]) / 2, (tb[1] + tb[3]) / 2) for L in T for w, tb in L]
            if not pts:
                netpads = NP; hop = []
                for p in B.fp[r]["pads"]:
                    if p["net"] in plane: continue
                    for q in netpads.get(p["net"], []):
                        if q["ref"] in Sset and q["ref"] != r:
                            for q2 in B.pads(q["ref"]):
                                for q3 in netpads.get(q2["net"], []):
                                    if q3["ref"] in placed and q2["net"] not in plane: hop.append((1.0, q3["x"], q3["y"]))
                pts = hop or [(1.0, (B.box[0] + B.box[2]) / 2, (B.box[1] + B.box[3]) / 2)]
            W = sum(w for w, _, _ in pts); cx = sum(w * x for w, x, _ in pts) / W; cy = sum(w * y for w, _, y in pts) / W
            for rad in (3.0, 6.0, 12.0, 25.0):
                g = np.arange(-rad, rad + 1e-9, STEP if rad <= 3 else 0.1 if rad <= 6 else 0.25)
                GX, GY = np.meshgrid(cx + g, cy + g); GX = np.round(GX.ravel() / STEP) * STEP; GY = np.round(GY.ravel() / STEP) * STEP
                for q in (0, 90, 180, 270):
                    ok, cost, ns = legal_and_cost(r, side, GX, GY, q, T, obs)
                    if not pts or not T or not any(T):
                        cost = cost + 0.2 * np.hypot(GX - cx, GY - cy)
                    cost = cost + 0.01 * np.hypot(GX - cx, GY - cy)       # tie-break toward the centre
                    if ok.any():
                        i = int(np.argmin(np.where(ok, cost, np.inf)))
                        if best is None or cost[i] < best[0] - 1e-9: best = (cost[i], GX[i], GY[i], q, ns[i])
                if best is not None: break
        if best is None:
            print("passives: no legal spot for %s, left parked" % r); continue
        c, x, y, q, ns = best
        B.P[r] = [round(float(x), 4), round(float(y), 4), int(q), side]; B.moved.add(r)
        placed.add(r); done.append(r); costs.append(float(c))
        if ns > 0: withstrip += 1
        lines.append("%s %.4f %.4f r%d" % (r, x, y, q))
    out = B.changed()
    json.dump(out, open(a[2], "w"), indent=0)
    if opt.get("moves"):
        open(opt["moves"], "w").write("# passives.py: %d parts placed by tool\n" % len(lines) + "\n".join(lines) + "\n")
    print("passives: %d placed, %d twin copies, %d with strip cost, mean cost %.2f mm" % (len(done), twins, withstrip, sum(costs) / max(len(costs), 1)))

if __name__ == "__main__":
    main()

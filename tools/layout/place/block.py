"""block.py <run dir> <target> [--cu] [--tries=6] [--nofix] [--rips=150] [--json=out.json]
Trial route of one block, right after you place it (about 30 s, plus about 30 s for the fixes; no KiCad). It lays the
signal nets that have a pad in the block (the router's own rules, a small rip-up budget, the rest of the board as it
stands) and, for every pin the trial leaves open, says why and which part to move, with the move tested.

target   a part (U403: its schematic section, every placed part of it), a section name or part of one ("charger"),
         or a box x0,y0,x1,y1. The window is the parts' courtyards plus 1.5 mm.
--cu     route on the planned board <run>/cu.e.json (power copper counts as an obstacle); fixes are not tried then
--nofix  only the open pins, no tested moves
--jobs=N tested moves in N processes (default 2, so a shared machine keeps cores for routes)
--edges=U403:W,U403:N   also try spreading these chip edges (the row in front pushed out 0.5 and 1.0 mm)

OPEN  <net> at <pin> (x, y): <what fills its way out> | parts at the pin: <part (gap mm, side)> ...
      the routes in its way belong to the nets named; the parts listed are the movable parts nearest the pin.
FIX   <move line> -> <net> closes (opens round the pin a -> b)     a tested move: paste it into moves.txt
      For each open pin the nearest movable parts are each pushed 0.5 and 1.0 mm away from the pin (and turned 90
      degrees once); a move counts when the local trial (pin +-3.5 mm) has fewer opens and no new courtyard overlap.
NOFIX <net>: none of the tried moves helps; the block itself needs more room (spread the row, turn the chip)
Last line: 'BLOCK <target> | nets <n> | open <k> | fixes found for <j> | <s> s'."""
import sys, os, json, math, time, collections, re, copy
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "route"))
import numpy as np
import plib
from sites import placed_dump


def setup(D, window):
    """the World of a placed dump, and the signal nets with a pad in the window"""
    import er
    bx = [min(p[0] for o in D["outline"] for p in o["ring"]), min(p[1] for o in D["outline"] for p in o["ring"]),
          max(p[0] for o in D["outline"] for p in o["ring"]), max(p[1] for o in D["outline"] for p in o["ring"])]
    onb = lambda p: bx[0] - 0.5 <= p["x"] <= bx[2] + 0.5 and bx[1] - 0.5 <= p["y"] <= bx[3] + 0.5
    parked = {p["ref"] for p in D["pads"] if not onb(p)}
    if parked: D = dict(D, pads=[p for p in D["pads"] if p["ref"] not in parked], fps=[f for f in D["fps"] if f["ref"] not in parked])
    W = er.World(D, verbose=False)
    R = plib.load_rules(); con = json.load(open(os.environ["BOARD_CONSTRAINTS"])) if os.environ.get("BOARD_CONSTRAINTS") else {}
    nn = plib.norm_net
    plane = {nn(x) for x in R.get("plane_nets", [])} | {nn(x) for x in er.SOFTNETS}
    skipn = plane | {nn(x) for x in R.get("pour_nets", [])} | {nn(k) for k, v in con.get("nets", {}).items() if v.get("kind") in ("power", "return")}
    padsof = collections.defaultdict(list)
    for p in D["pads"]:
        if p["net"] and not p["net"].startswith("unconnected-"): padsof[p["net"]].append(p)
    x0, y0, x1, y1 = window
    sig = [W.netid[nm] for nm, ps in sorted(padsof.items()) if nn(nm) not in skipn and len(ps) > 1 and nm in W.netid
           and any(x0 <= p["x"] <= x1 and y0 <= p["y"] <= y1 for p in ps) and W.net_window(W.netid[nm]) is not None]
    sig = [n for n in sig if W.pieces(n)[2] > 1]
    return W, sig, padsof, D


def route_all(W, nets, rips):
    import er, eroute
    o2 = dict(w=0.2, neck=0.15, layers=er.ROUTE_LAYERS, rips=rips, maxrip=3)
    def key(n):
        c = W.cls.get(n, ""); return (0 if "Kelvin" in c else 1 if "GateDrive" in c else 2, eroute.net_span(W, n))
    st = dict(routed=0, rips=0, ripcount={}); queue = sorted(nets, key=key); failed = []
    while queue:
        n = queue.pop(0); ok, ripped = eroute.route_net(W, n, o2, st, lambda s: None)
        for m in ripped:
            if m not in queue: queue.insert(0, m)
            if m in failed: failed.remove(m)
        if not ok and n not in failed: failed.append(n)
    return [n for n in failed if W.pieces(n)[2] > 1]


def describe(W, failed, padsof):
    import er
    out = []
    for n in failed:
        win, lab, k, cu, thr = W.pieces(n); sizes = np.bincount(lab.ravel(), minlength=k + 1); sizes[0] = 10 ** 12
        sp = int(np.argmin(sizes))
        res2 = W.connect(n, src_piece=sp, w=0.2, neck=0.15, layers=er.ROUTE_LAYERS, win=win, ghost=True)
        bl = sorted({W.netname[W.dyn[b]["net"]] for b in (res2 or {}).get("blockers", [])})
        c = np.argwhere(lab == sp); L0, cy0, cx0 = c[len(c) // 2]
        x, y = W.xy(int(cx0) + win[0], int(cy0) + win[1])
        near = min(padsof[W.netname[n]], key=lambda q: math.hypot(q["x"] - x, q["y"] - y))
        out.append(dict(net=W.netname[n], ref=near["ref"], pad=near["num"], x=near["x"], y=near["y"], blockers=bl))
    return out


def trial(D, window, rips=150):
    """windowed trial route. Returns (n nets tested, [open dicts], routes [(net name, items)])"""
    W, sig, padsof, D = setup(D, window)
    failed = route_all(W, sig, rips)
    return len(sig), describe(W, failed, padsof), [(W.netname[rec["net"]], rec["items"]) for rec in W.dyn.values()]


def _near_box(items, box, m):
    for it in items:
        pts = [(it[2], it[3]), (it[4], it[5])] if it[0] == "T" else [(it[2], it[3])]
        if it[0] == "T":    # a few points along the track
            pts += [((it[2] * k + it[4] * (4 - k)) / 4, (it[3] * k + it[5] * (4 - k)) / 4) for k in (1, 2, 3)]
        if any(box[0] - m <= x <= box[2] + m and box[1] - m <= y <= box[3] + m for x, y in pts): return True
    return False


def _cand(args):
    """re-route only the nets round a moved part, every other route of the block trial kept as it was"""
    base, P, newv, pin, window, routes, rips = args          # newv: {ref: [x, y, turn, side]} (a push moves several)
    P2 = dict(P); P2.update(newv)
    W, sig, padsof, D = setup(placed_dump(base, P2), window)
    cs = [next(f["court"] for f in D["fps"] if f["ref"] == q) for q in newv]
    loc = [min([c[0] for c in cs] + [pin[0]]) - 1.5, min([c[1] for c in cs] + [pin[1]]) - 1.5,
           max([c[2] for c in cs] + [pin[0]]) + 1.5, max([c[3] for c in cs] + [pin[1]]) + 1.5]
    names = {W.netname[n] for n in sig}
    local = {nm for nm in names if any(loc[0] <= p["x"] <= loc[2] and loc[1] <= p["y"] <= loc[3] for p in padsof[nm])}
    for nm, items in routes:
        if nm in local or nm not in W.netid: continue
        if any(_near_box(items, c, 0.45) for c in cs): local.add(nm); continue
    for nm, items in routes:
        if nm not in local and nm in W.netid: W.add_route(W.netid[nm], [tuple(it) for it in items])
    failed = route_all(W, [W.netid[nm] for nm in sorted(local) if nm in W.netid and W.pieces(W.netid[nm])[2] > 1], rips)
    return sorted({W.netname[n] for n in sig if W.pieces(n)[2] > 1})


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    t0 = time.time()
    R = a[0]; target = a[1]
    base = os.path.join(R, "base.e.json"); P = json.load(open(os.path.join(R, "placement.json")))
    B = plib.Board(base, constraints=os.environ.get("BOARD_CONSTRAINTS"), netlist=os.environ.get("BOARD_NETLIST")); B.set(P)
    U = set(B.unplaced())
    comps = B.net.get("comps", {})
    # ---- window
    if re.match(r"^[\d.]+,[\d.]+,[\d.]+,[\d.]+$", target):
        win = [float(v) for v in target.split(",")]; name = target
    else:
        if target in B.fp:
            c = comps.get(target); refs = [r for r in B.fp if c and comps.get(r, {}).get("section") == c["section"] and comps[r]["block"] == c["block"]] or [target]
            name = "%s (%s)" % (target, c["section"][:40] if c else "")
        else:
            refs = [r for r, c in comps.items() if r in B.fp and target.lower() in (c["block"] + " / " + c["section"]).lower()]
            name = target
        refs = [r for r in refs if r not in U]
        if not refs: raise SystemExit("no placed part matches '%s'" % target)
        cs = [B.court(r) for r in refs]
        win = [min(c[0] for c in cs) - 1.5, min(c[1] for c in cs) - 1.5, max(c[2] for c in cs) + 1.5, max(c[3] for c in cs) + 1.5]
    rips = int(opt.get("rips") or 150)
    D = json.load(open(os.path.join(R, "cu.e.json"))) if "cu" in opt else placed_dump(base, P)
    nsig, opens, routes = trial(D, win, rips=rips)
    inw = lambda o: win[0] <= o["x"] <= win[2] and win[1] <= o["y"] <= win[3]
    elsewhere = [o for o in opens if not inw(o)]; opens = [o for o in opens if inw(o)]
    # ---- why: movable parts at each open pin
    def gap_side(r, p):
        c = B.court(r); dx = max(c[0] - p["x"], 0, p["x"] - c[2]); dy = max(c[1] - p["y"], 0, p["y"] - c[3])
        cx, cy = (c[0] + c[2]) / 2 - p["x"], (c[1] + c[3]) / 2 - p["y"]
        side = ("E" if cx > 0 else "W") if abs(cx) > abs(cy) else ("S" if cy > 0 else "N")
        return math.hypot(dx, dy), side
    lines = []; fixes = {}; found = 0
    for o in opens:
        near = []
        for r in B.fp:
            if r == o["ref"] or r in U or B.fixed(r) or B.side(r) != B.side(o["ref"]): continue
            g, s = gap_side(r, o)
            if g < 2.0: near.append((g, r, s))
        near.sort(); o["near"] = near[:int(opt.get("tries") or 6)]
        bl = ", ".join(n.split("/")[-1] for n in o["blockers"][:5]) or "pads and holes only (no route in the way: the pin is walled in)"
        lines.append("OPEN  %s at %s.%s (%.2f, %.2f): routes of %s fill its way out | parts at the pin: %s" % (
            o["net"].split("/")[-1], o["ref"], o["pad"], o["x"], o["y"], bl, ", ".join("%s (%.2f mm, %s)" % (r, g, s) for g, r, s in o["near"]) or "none movable within 2 mm"))
    # ---- tested moves: each nearby movable part pushed away from the pin, slid along it, or turned
    if opens and "nofix" not in opt and "cu" not in opt:
        import multiprocessing as mp
        jobs = []
        for i, o in enumerate(opens):
            for g, r, s in o["near"]:
                x, y, t, sd = B.P[r]; dx, dy = plib.NORM[s]
                for ddx, ddy in [(dx * d, dy * d) for d in (0.25, 0.5, 1.0)] + [(dy * 0.5, dx * 0.5), (-dy * 0.5, -dx * 0.5)]:
                    jobs.append((i, [(r, ddx, ddy, None)]))
                jobs.append((i, [(r, 0.0, 0.0, (t + 90) % 360)]))
        # a whole chip edge given more room: every small part in front of the edge pushed out together
        spreads = {}
        edges = []
        for i, o in enumerate(opens):
            chip = o["ref"]
            if len(B.fp[chip]["pads"]) < 8: continue
            p = next(q for q in B.pads(chip) if q["num"] == o["pad"]); edges.append((i, chip, plib.pad_side(B, chip, [p])[0]))
        for e in (opt.get("edges") or "").split(","):          # --edges=U403:W,U403:N : edges to try whatever opens
            if ":" in e: edges.append((0, e.split(":")[0], e.split(":")[1].upper()))
        for i, chip, s_ in edges:
            if s_ == "C" or (chip, s_) in spreads: continue
            cc = B.court(chip); dx, dy = plib.NORM[s_]; band = []
            for r in B.fp:
                if r == chip or r in U or B.fixed(r) or len(B.fp[r]["pads"]) > 8 or B.side(r) != B.side(chip): continue
                c = B.court(r); cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
                gap = (c[0] - cc[2]) if dx > 0 else (cc[0] - c[2]) if dx < 0 else (c[1] - cc[3]) if dy > 0 else (cc[1] - c[3])
                along = (cc[1] - 0.5 <= cy <= cc[3] + 0.5) if dx else (cc[0] - 0.5 <= cx <= cc[2] + 0.5)
                if -0.05 <= gap <= 3.0 and along: band.append(r)
            spreads[(chip, s_)] = (i, band)
            for d in (0.5, 1.0):
                if band: jobs.append((i, [(r, dx * d, dy * d, None) for r in sorted(band)], "spread", "%s side %s" % (chip, s_)))
        def push(r, ddx, ddy, turn=None, depth=0, acc=None, cap=4):
            """move r; parts its courtyard lands on are pushed the same way (up to 2 deep). {ref: new} or None"""
            acc = dict(acc or {})
            x, y, t, sd = B.P[r]; x0_, y0_ = acc.get(r, B.P[r])[:2]
            new = [max(x0_, x + ddx) if ddx > 0 else min(x0_, x + ddx) if ddx < 0 else x0_,
                   max(y0_, y + ddy) if ddy > 0 else min(y0_, y + ddy) if ddy < 0 else y0_, t if turn is None else turn, sd]; acc[r] = new
            keep = {q: B.P[q] for q in acc}
            for q, v in acc.items(): B.P[q] = v
            c = B.court(r); hit = [q for q in B.fp if q != r and q not in U and B.side(q) == B.side(r) and min(plib.box_overlap(c, B.court(q))) > 0.06]
            off = B.off_board(r)
            cq = {q: B.court(q) for q in hit}
            for q, v in keep.items(): B.P[q] = v
            if off: return None
            for q in hit:
                if B.fixed(q) or len(B.fp[q]["pads"]) > 8 or depth >= 3 or len(acc) >= cap: return None
                o = cq[q]; g = 0.12
                if abs(ddx) >= abs(ddy) and ddx != 0: sx = (c[2] - o[0] + g) if ddx > 0 else -(o[2] - c[0] + g); acc = push(q, sx + (acc.get(q, B.P[q])[0] - B.P[q][0]), 0, None, depth + 1, acc, cap)
                elif ddy != 0: sy = (c[3] - o[1] + g) if ddy > 0 else -(o[3] - c[1] + g); acc = push(q, 0, sy + (acc.get(q, B.P[q])[1] - B.P[q][1]), None, depth + 1, acc, cap)
                else: return None
                if acc is None: return None
            return acc
        ok, crowded = [], collections.Counter()
        for job in jobs:
            i, mv = job[0], job[1]; kind = job[2] if len(job) > 2 else "part"; acc = {}
            for r, ddx, ddy, turn in mv:
                acc = push(r, ddx, ddy, turn, 0, acc, 4 if kind == "part" else 24)
                if acc is None: break
            if acc is None: crowded[i] += 1; continue
            r = mv[0][0]
            text = "; ".join(("nudge %s %.2f %.2f" % (q, nv[0] - B.P[q][0], nv[1] - B.P[q][1])) if nv[2] == B.P[q][2] else ("%s %.4f %.4f r%d" % (q, nv[0], nv[1], nv[2])) for q, nv in acc.items())
            if kind == "spread": text = "spread %s by %.1f mm (%d parts): %s" % (job[3], abs(mv[0][1] or mv[0][2]), len(acc), text)
            ok.append((i, text, r, acc))
        base_open = {o["net"] for o in opens}
        frips = int(opt.get("fixrips") or 40)
        tasks = [(base, P, acc, (opens[i]["x"], opens[i]["y"]), win, routes, frips) for i, line, r, acc in ok]
        with mp.get_context("fork").Pool(int(opt.get("jobs") or min(2, os.cpu_count() or 1))) as pool: res = pool.map(_cand, tasks, chunksize=1)
        spread_res = []
        for (i, line, r, v), after in zip(ok, res):
            o = opens[i]
            if line.startswith("spread"):
                if len(after) < len(base_open): spread_res.append((len(after), line, sorted(set(after) - base_open)))
                continue
            if o["net"] not in after and len(after) <= len(base_open):
                fixes.setdefault(i, []).append((len(after), line, sorted(set(after) - base_open)))
        for i, o in enumerate(opens):
            nm = o["net"].split("/")[-1]
            if i in fixes:
                found += 1
                for k, line, new in sorted(fixes[i], key=lambda f: (f[0], len(f[2]), f[1].count(";")))[:3]:
                    lines.append("FIX   %s -> %s closes; block opens %d -> %d%s" % (line, nm, len(base_open), k,
                                 ("; newly open: " + ", ".join(x.split("/")[-1] for x in new)) if new else ""))
            else:
                lines.append("NOFIX %s: %d moves tried (pushing up to 2 neighbours), %d more had no room; the block needs more room here (spread the row, turn the chip)" % (
                    nm, sum(1 for j in ok if j[0] == i), crowded[i]))
    if opens and "nofix" not in opt and "cu" not in opt:
        for k, line, new in sorted(spread_res)[:4]:
            lines.append("SPREAD %s -> block opens %d -> %d%s" % (line, len(base_open), k, ("; newly open: " + ", ".join(x.split("/")[-1] for x in new)) if new else ""))
    if elsewhere:
        lines.append("ALSO  open outside the block (a net of the block that leaves it): " + ", ".join("%s at %s.%s" % (o["net"].split("/")[-1], o["ref"], o["pad"]) for o in elsewhere))
    for l in lines: print(l)
    summ = "BLOCK %s | nets %d | open %d | fixes found for %d | %.0f s" % (name, nsig, len(opens), found, time.time() - t0)
    R0 = plib.load_rules(); con0 = json.load(open(os.environ["BOARD_CONSTRAINTS"])) if os.environ.get("BOARD_CONSTRAINTS") else {}
    pn = {plib.norm_net(x) for x in R0.get("pour_nets", [])} | {plib.norm_net(k) for k, v in con0.get("nets", {}).items() if v.get("kind") == "power"}
    pn -= {plib.norm_net(x) for x in R0.get("plane_nets", [])}
    left = sorted({p["net"].split("/")[-1] for p in D["pads"] if plib.norm_net(p["net"]) in pn and win[0] <= p["x"] <= win[2] and win[1] <= p["y"] <= win[3]})
    if left: summ += " | not tested (power): " + " ".join(left)
    print(summ)
    if opt.get("json"):
        json.dump(dict(window=win, opens=opens, lines=lines, summary=summ), open(opt["json"], "w"), indent=1)


if __name__ == "__main__":
    main()

"""sites.py <base dump.json> <placement.json> [--json=out.json] [--jobs=4] [--trial] [--dump=placed.e.json]
       sites.py --board=<board.e.json> [...]          (a dump that already holds the placement, e.g. <run>/cu.e.json)
Via-site and escape check of a placement with the router's own rules (route/er.py), no KiCad. About 1 min.

The placement is laid on the board as pads only (no copper plan), or --board takes a dump with its copper (planned
and hand copper then count as obstacles). Every signal net (not a plane, pour or power net) is routed on its own;
then the vias those routes want are handed out one site per pin, so that neighbours cannot all claim the same spot.

FAIL SHUTIN   a net has no path at all on its own: a pad boxed by other parts' pads, holes, the board edge or a
              keep-out. No routing order fixes this; move a part.
WARN NOSITE   a pin's route needs a via within reach of the pin and its neighbours' pins use up every legal site
              (via 0.45 mm, 0.15 mm clearance to every pad on every layer, 0.25 mm to the edge, drilled pads and
              holes, keep-outs). The line says what removes the sites: board edge, connector / hole (drilled pads),
              back-side part, top-side part, keep-out, or the pins it shares the gap with (percent of the cells the pin's
              track can reach that each one blocks; they overlap).
--window=x0,y0,x1,y1   only the signal nets with a pad in the box (with --trial: a local trial route)
--noalone     skip the one-net-at-a-time routes and the via-site hand-out (with --trial: only the trial route)
--trial       also lays every signal net one after another with a small rip-up budget (a trial route of the bare
              placement, a few minutes) and prints the nets left open as WARN BOXED with the nets in their way.
Last line: 'SITES fail <n> warn <m> | nets <k> tested | pins needing a via <a>, sited <b>'. Exit 1 with --strict on FAIL."""
import sys, os, json, math, time, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "route"))
import numpy as np
import plib

def placed_dump(base, placement):
    """The base dump with every pad and courtyard moved to the placement (pads only: zones, tracks, vias dropped)."""
    D = json.load(open(base)) if isinstance(base, str) else base
    B = plib.Board(D, rules={}); B.set(placement)
    fp0 = {f["ref"]: f for f in D["fps"]}
    out = dict(layers=D["layers"], outline=D["outline"], keepouts=D["keepouts"], netclass=D["netclass"], zones=[], tracks=[], vias=[], pads=[], fps=[])
    swap = lambda l: "B.Cu" if l == "F.Cu" else "F.Cu" if l == "B.Cu" else l
    for f in D["fps"]:
        r = f["ref"]; x, y, a, s = B.P[r]; c = B.court(r)
        out["fps"].append(dict(f, x=x, y=y, layer=s + ".Cu", court=c, rot=(f.get("rot", 0) - a) % 360))
    for p in D["pads"]:
        r = p["ref"]; f = fp0.get(r)
        if f is None: continue
        if r not in B.moved: out["pads"].append(p); continue
        flip = B.P[r][3] != B.fp[r]["side0"]; th = len(p["shapes"]) > 2
        xf = lambda q: [round(v, 4) for v in B._xf(r, q[0] - f["x"], q[1] - f["y"])]
        shapes = {}
        for l, recs in p["shapes"].items():
            shapes[swap(l) if flip and not th else l] = [dict(ring=[xf(q) for q in rec["ring"]], holes=[[xf(q) for q in h] for h in rec.get("holes", [])]) for rec in recs]
        px, py = xf((p["x"], p["y"])); b = p["box"]
        pts = [xf((b[i], b[j])) for i in (0, 2) for j in (1, 3)]
        out["pads"].append(dict(p, x=px, y=py, shapes=shapes, box=[min(q[0] for q in pts), min(q[1] for q in pts), max(q[0] for q in pts), max(q[1] for q in pts)]))
    return out

_W = None; _OPT = None
def _alone(n):
    """Route net n on its own. Returns (n, pieces left, [(x, y) vias])."""
    import eroute
    W = _W; snap = W.snapshot(); st = dict(routed=0, rips=0, ripcount={})
    ok, _ = eroute.route_net(W, n, _OPT, st, lambda s: None)
    vias = [(it[2], it[3]) for r, rec in W.dyn.items() if r not in snap for it in rec["items"] if it[0] == "V"]
    k = 1 if ok else W.pieces(n)[2]
    W.restore(snap)
    return n, k, vias

def main():
    global _W, _OPT, reach_x0, reach_y0
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    t0 = time.time()
    if opt.get("board"): D = json.load(open(opt["board"]))
    else:
        D = placed_dump(a[0], json.load(open(a[1])) if len(a) > 1 and os.path.exists(a[1]) else {})
        if opt.get("dump"): json.dump(D, open(opt["dump"], "w"))
    R = plib.load_rules(); con = json.load(open(os.environ["BOARD_CONSTRAINTS"])) if os.environ.get("BOARD_CONSTRAINTS") else {}
    bx = [min(p[0] for o in D["outline"] for p in o["ring"]), min(p[1] for o in D["outline"] for p in o["ring"]),
          max(p[0] for o in D["outline"] for p in o["ring"]), max(p[1] for o in D["outline"] for p in o["ring"])]
    onb = lambda p: bx[0] - 0.5 <= p["x"] <= bx[2] + 0.5 and bx[1] - 0.5 <= p["y"] <= bx[3] + 0.5
    parked = {p["ref"] for p in D["pads"] if not onb(p)}
    if parked:           # parts still beside the board: leave them out
        D = dict(D, pads=[p for p in D["pads"] if p["ref"] not in parked], fps=[f for f in D["fps"] if f["ref"] not in parked])
    import er, eroute
    from scipy import ndimage
    W = er.World(D, verbose=False); _W = W
    G = er.G; NL = er.NL
    _OPT = dict(w=0.2, neck=0.15, layers=er.ROUTE_LAYERS, rips=0, maxrip=0)
    nn = plib.norm_net
    plane = {nn(x) for x in R.get("plane_nets", [])} | {nn(x) for x in er.SOFTNETS}
    skipn = plane | {nn(x) for x in R.get("pour_nets", [])} | {nn(k) for k, v in con.get("nets", {}).items() if v.get("kind") in ("power", "return")}
    padsof = collections.defaultdict(list)
    for p in D["pads"]:
        if p["net"] and not p["net"].startswith("unconnected-"): padsof[p["net"]].append(p)
    sig = [W.netid[nm] for nm, ps in sorted(padsof.items()) if nn(nm) not in skipn and len(ps) > 1 and nm in W.netid and W.net_window(W.netid[nm]) is not None]
    sig = [n for n in sig if W.pieces(n)[2] > 1]
    if opt.get("window"):          # only nets with a pad in the window (the what-if of layout.sh try)
        wx0, wy0, wx1, wy1 = map(float, opt["window"].split(","))
        sig = [n for n in sig if any(wx0 <= p["x"] <= wx1 and wy0 <= p["y"] <= wy1 for p in padsof[W.netname[n]])]
    jobs = int(opt.get("jobs") or os.cpu_count() or 1)
    if "noalone" in opt: res = []
    elif jobs > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(jobs) as pool: res = pool.map(_alone, sig, chunksize=4)
    else: res = [_alone(n) for n in sig]
    fails, warns = [], []
    short = lambda nm: nm.split("/")[-1]
    # ---- blockers of via sites, for the messages
    fpside = {f["ref"]: f["layer"][0] for f in D["fps"]}
    from shapely.geometry import Polygon as _Pg, Point as _Pt
    _edge = [_Pg(o["ring"]).exterior for o in D["outline"]]
    def why(n, px, py, reach):
        """what removes via sites in the reach mask (cells a track from the pin gets to): share per cause"""
        return _why(n, px, py, reach) + _near(n, px, py)
    def _near(n, px, py):
        out = []; de = min(e.distance(_Pt(px, py)) for e in _edge)
        if de < 1.6: out.append("the pad centre is %.2f mm from the board edge (a via needs its centre 0.48 mm in)" % de)
        dr = sorted((math.hypot(q["x"] - px, q["y"] - py) - max(q["drill"]) / 2, q["ref"]) for q in D["pads"] if max(q["drill"]) > 0 and q["net"] != W.netname.get(n) and abs(q["x"] - px) < 3 and abs(q["y"] - py) < 3)
        if dr and dr[0][0] < 1.5: out.append("a drilled pad of %s is %.2f mm away" % (dr[0][1], dr[0][0]))
        return ("; " + "; ".join(out)) if out else ""
    def _why(n, px, py, reach):
        ys, xs = np.nonzero(reach)
        if len(xs) == 0: return "the pin cannot leave its pad at all"
        X = W.X0 + (xs + reach_x0) * G; Y = W.Y0 + (ys + reach_y0) * G
        need = er.CLR + er.VIA_D / 2 + er.TOL_O
        cause = collections.Counter()
        edge = W.As.d1[0, reach_y0:reach_y0 + reach.shape[0], reach_x0:reach_x0 + reach.shape[1]]
        en = W.As.n1[0, reach_y0:reach_y0 + reach.shape[0], reach_x0:reach_x0 + reach.shape[1]]
        m_edge = (en == er.EDGE_NET) & (edge < need) & reach
        if W.cclr: m_edge = (W.edge[reach_y0:reach_y0 + reach.shape[0], reach_x0:reach_x0 + reach.shape[1]] < need) & reach
        cause["the board edge or a bare hole"] = int(m_edge.sum())
        ko = W.ko_via[reach_y0:reach_y0 + reach.shape[0], reach_x0:reach_x0 + reach.shape[1]] & reach
        cause["a no-via keep-out"] = int(ko.sum())
        near = [q for q in D["pads"] if abs(q["x"] - px) < 6 and abs(q["y"] - py) < 6 and q["net"] != W.netname.get(n)]
        for q in near:
            b = q["box"]; dr = max(q["drill"])
            d = np.hypot(np.maximum(np.maximum(b[0] - X, X - b[2]), 0), np.maximum(np.maximum(b[1] - Y, Y - b[3]), 0))
            c = int((d < need + (W.xtra(n, q["_n"], True) if W.cclr else 0.0) + (0.1 if dr else 0)).sum())
            if not c: continue
            if dr: k = "%s's drilled pads" % q["ref"]
            elif fpside.get(q["ref"], "F") == "B": k = "back-side part %s" % q["ref"]
            else: k = "%s" % q["ref"]
            cause[k] += c
        tot = len(xs); top = [(k, v) for k, v in cause.most_common(4) if v > 0.08 * tot]
        return "sites blocked by " + ", ".join("%s (%d %%)" % (k, min(100, round(100.0 * v / tot))) for k, v in top) if top else "the sites are there, its neighbours' vias fill them"
    # ---- via sites: each via an alone route used belongs to the nearest pad of its net; that pin needs a site
    REACH = float(opt.get("reach") or 2.0)
    need = []        # (net, pad, [candidate cells sorted by distance], reach mask info)
    for n, k, vias in res:
        nm = W.netname[n]; seen = set()
        for vx, vy in vias:
            p = min(padsof[nm], key=lambda q: math.hypot(q["x"] - vx, q["y"] - vy))
            if math.hypot(p["x"] - vx, p["y"] - vy) > REACH or max(p["drill"]) > 0 or (p["ref"], p["num"]) in seen: continue
            seen.add((p["ref"], p["num"]))
            need.append((n, p))
    def pad_reach(n, p):
        cx, cy = W.cell(p["x"], p["y"]); r = int(round((REACH + 0.6) / G))
        x0, y0, x1, y1 = max(cx - r, 0), max(cy - r, 0), min(cx + r + 1, W.NX), min(cy + r + 1, W.NY)
        fs, fsd, vs, _, _, _ = W.masks(n, (x0, y0, x1, y1), 0.075)
        L = er.LAYERS.index(sorted(p["shapes"])[0]) if "F.Cu" not in p["shapes"] else 0
        own = W.padnet[L, y0:y1, x0:x1] == n
        lab, k = ndimage.label(fs[L] | own, structure=np.ones((3, 3), int))
        mine = lab[cy - y0, cx - x0]
        yy, xx = np.mgrid[y0:y1, x0:x1]
        dist = np.hypot((xx - cx) * G, (yy - cy) * G)
        reach = (lab == mine) & (mine > 0) & (dist <= REACH + max(p["box"][2] - p["box"][0], p["box"][3] - p["box"][1]) / 2) & ~own
        ok = reach & vs
        ys, xs = np.nonzero(ok); o = np.argsort(dist[ys, xs])
        # other pads of the net the pin reaches on its own layer without a via
        others = {int(v) for v in np.unique(lab[own & (lab != 0)])}
        return dict(n=n, p=p, cells=[(int(xs[i]) + x0, int(ys[i]) + y0) for i in o], reach=reach, x0=x0, y0=y0)
    cands = [pad_reach(n, p) for n, p in need]
    # ---- shut in: name the pads that reach neither a via site nor (drilled pads aside) anything else
    for n, k, vias in res:
        if k > 1:
            nm = W.netname[n]; ps = sorted("%s.%s" % (p["ref"], p["num"]) for p in padsof[nm]); boxed = []
            for p in padsof[nm]:
                if max(p["drill"]) > 0: continue
                c = pad_reach(n, p)
                if not c["cells"]:
                    reach_x0, reach_y0 = c["x0"], c["y0"]
                    boxed.append("%s.%s at %.2f,%.2f has no via site within %.1f mm: %s" % (p["ref"], p["num"], p["x"], p["y"], REACH, why(n, p["x"], p["y"], c["reach"])))
            fails.append(("SHUTIN", "%s: no path on its own, whatever the routing order (%d pieces; pads %s%s). %s"
                          % (short(nm), k, " ".join(ps[:8]), " ..." if len(ps) > 8 else "", "; ".join(boxed[:3]) if boxed else "Every pad has a via site: the way between them is shut on every layer (holes, keep-outs, pad rows)"), sorted({p["ref"] for p in padsof[nm]})))
    taken = []       # (cx, cy, net)
    pitch = (er.VIA_D + er.CLR) / G + 1
    sited = 0
    for c in sorted(cands, key=lambda c: len(c["cells"])):
        spot = None
        for (x, y) in c["cells"]:
            if all(tn == c["n"] or math.hypot(x - tx, y - ty) >= pitch for tx, ty, tn in taken): spot = (x, y); break
        if spot: taken.append((spot[0], spot[1], c["n"])); sited += 1; c["spot"] = W.xy(*spot); continue
        reach_x0, reach_y0 = c["x0"], c["y0"]; p = c["p"]; nm = W.netname[c["n"]]
        rivals = sorted({short(W.netname[tn]) for tx, ty, tn in taken if tn != c["n"] and math.hypot(tx - (p["x"] - W.X0) / G, ty - (p["y"] - W.Y0) / G) * G < REACH + 1.0})
        msg = "%s.%s (%s) at %.2f,%.2f: no via site left within %.1f mm (%d legal cells before its neighbours take theirs); %s" % (
            p["ref"], p["num"], short(nm), p["x"], p["y"], REACH, len(c["cells"]), why(c["n"], p["x"], p["y"], c["reach"]))
        if rivals: msg += "; shares the gap with " + ", ".join(rivals[:6])
        warns.append(("NOSITE", msg, [p["ref"]]))
    # ---- trial route of the bare placement: every signal net, one after another, small rip-up budget
    if "trial" in opt:
        o2 = dict(_OPT, rips=int(opt.get("rips") or 150), maxrip=3)
        def key(n):
            c = W.cls.get(n, ""); return (0 if "Kelvin" in c else 1 if "GateDrive" in c else 2, eroute.net_span(W, n))
        st = dict(routed=0, rips=0, ripcount={}); queue = sorted(sig, key=key); failed = []
        while queue:
            n = queue.pop(0); ok, ripped = eroute.route_net(W, n, o2, st, lambda s: None)
            for m in ripped:
                if m not in queue: queue.insert(0, m)
                if m in failed: failed.remove(m)
            if not ok and n not in failed: failed.append(n)
        for n in failed:
            if W.pieces(n)[2] < 2: continue
            win, lab, k, cu, thr = W.pieces(n); sizes = np.bincount(lab.ravel(), minlength=k + 1); sizes[0] = 10 ** 12
            sp = int(np.argmin(sizes)); res2 = W.connect(n, src_piece=sp, w=0.2, neck=0.15, layers=_OPT["layers"], win=win, ghost=True)
            bl = sorted({short(W.netname[W.dyn[b]["net"]]) for b in (res2 or {}).get("blockers", [])})
            x0, y0 = win[0], win[1]; c = np.argwhere(lab == sp); L0, cy0, cx0 = c[len(c) // 2]
            x, y = W.xy(int(cx0) + x0, int(cy0) + y0)
            near = min(padsof[W.netname[n]], key=lambda q: math.hypot(q["x"] - x, q["y"] - y))
            warns.append(("BOXED", "%s: left open by the trial route at %s.%s (%.2f,%.2f)%s" % (short(W.netname[n]), near["ref"], near["num"], near["x"], near["y"],
                          ("; in its way: " + ", ".join(bl[:6])) if bl else "; no way through even across other routes"), [near["ref"]]))
    if "quiet" not in opt:
        for k, s, _ in fails: print("FAIL %-8s %s" % (k, s))
        for k, s, _ in warns: print("WARN %-8s %s" % (k, s))
    nbox = sum(1 for k, _, _ in warns if k == "BOXED")
    summ = "SITES fail %d warn %d%s | nets %d tested%s | pins needing a via %d, sited %d | %.0f s" % (
        len(fails), len(warns), ((" (trial route left %d nets open: these will likely stay open in the real route too)" % nbox) if nbox else " (trial route closed every signal net)") if "trial" in opt else "", len(sig), (", %d parts beside the board left out" % len(parked)) if parked else "", len(cands), sited, time.time() - t0)
    left = sorted({short(nm) for nm, ps in padsof.items() if nn(nm) in skipn - plane and len(ps) > 1})
    if left: summ += " | not tested (power): " + " ".join(left)
    print(summ)
    if opt.get("json"):
        json.dump(dict(fail=[dict(kind=k, what=s, parts=ps) for k, s, ps in fails], warn=[dict(kind=k, what=s, parts=ps) for k, s, ps in warns],
                       sites=[dict(ref=c["p"]["ref"], pad=c["p"]["num"], net=W.netname[c["n"]], spot=c.get("spot"), cells=len(c["cells"])) for c in cands], summary=summ), open(opt["json"], "w"), indent=1)
    sys.exit(1 if fails and "strict" in opt else 0)

if __name__ == "__main__":
    main()

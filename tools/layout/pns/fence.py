"""fence.py <board.e.json> <board.drc.json> --json=out.json [--protect=nets.json] [--protect-classes=A,B]
            [--norip=nets.json] [--nets=a,b] [--groups=5] [--k=6] [--reach=2.0]
fence.py <board.e.json> --reroute=<req.json> --json=out.json [...]

The fence step of `layout.sh pns` (pns_close.py --mode=fence), planned with the kit router's own world (route/er.py)
and search, no KiCad.

plan (default): for every open signal connection KiCad's DRC lists that has an end FENCED in the vsites sense (no via
  site on the routed board, sites once the routed signal copper is taken off), the nets whose routes take those sites
  are the fence. Their branches (the chains of tracks and vias between pads and junctions) that cross the sites' room
  are pulled (rip), dangling leftovers with them. Then, in the router's world:
    1. the boxed connection: the router's search as it stands, else stub + via at a site of either end and the search
       from there (vsites.reach), else vias at both ends;
    2. every pulled net made whole again (as many pieces as before): the search without touching anything
       (eroute.join), then rip-up of the other pulled nets' new routes (eroute.route_net; the boxed route is a wall).
  Fence nets are never: power / plane / protected nets, nets of the protected classes, Kelvin nets, nets with a
  Kelvin tap or a routes.txt / power join (--norip: pns_close.py gives the nets of <board>.routes.json routes with
  tap, join or power meta), nets with a copper pour. Groups tried per connection (--groups, 5): each fence net alone,
  fewest pulled copper first, then the first two, the first three, all. A group that the world closes is a plan.
  --json: [{net, a, b, fence, plans: [{group, rip: [items with uuid], boxed: [items], routes: {net: [items]},
  ends: {net: [[x, y, layer]]}, pieces0: {net: k}}], tried: [why each group failed]}]

reroute (--reroute=req.json {"dyn": {net: [items]}, "route": [nets], "target": {net: pieces}, "pin": [nets]}): the
  dyn items (copper laid since the group started, e.g. by PNS) are taken off the board's static copper and laid as
  rip-able routes of their nets (the nets in "pin": walls); then every net of "route" is brought down to its target
  pieces as in step 2. --json: {ok, routes: {net: [items]} (the whole new copper of every net whose dyn copper
  changed or that got routes), open: [nets still above target]}."""
import sys, os, json, math, time, collections, itertools
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "route")); sys.path.insert(0, HERE)
import numpy as np
import vsites                                   # parses the same --protect / --protect-classes / --k / --reach / --nets
import er, eroute
from shapely.geometry import LineString, Point

A = vsites.A; POS = vsites.POS
WIDE = [float(x) for x in os.environ.get("PNS_FENCE_WIDE", "3,6").split(",") if x]   # mm: the neighbourhood groups
GROUPS = int(A.get("groups", os.environ.get("PNS_FENCE_GROUPS", "7")))
NORIP = set(json.load(open(A["norip"]))) if A.get("norip") else set()
OPT = dict(w=vsites.SIGW, neck=vsites.SIGW, layers=vsites.SIG_LAYERS, rips=60, maxrip=3)
os.environ.setdefault("EROUTE_RRR_ITERS", os.environ.get("PNS_FENCE_ITERS", "10"))   # the router's negotiation, kept short
os.environ.setdefault("EROUTE_RRR_S", os.environ.get("PNS_FENCE_RRR_S", "60"))
os.environ.setdefault("EROUTE_RRR", "1")     # eroute's escape step acts only with these on
os.environ["EROUTE_ESC_TRIM"] = "0"        # planner copper never moves (the escape step may otherwise take out planner vias)
ESC = os.environ.get("PNS_FENCE_ESC", "1") == "1"
TMAX = float(A.get("tmax", os.environ.get("PNS_FENCE_S", "120")))      # seconds of world search per group
log = vsites.log

def short(nm):
    """a net's name for the prints: the last part, with the sheet when that names a port ('Port 1/I2CC_SDA')"""
    p = nm.strip("/").split("/")
    return (p[-2].replace("USB ", "") + "/" + p[-1]) if len(p) > 1 and "Port" in p[-2] else p[-1]

def world(D):
    W = er.World(D, verbose=False); W.esc_lay = True
    con = os.environ.get("BOARD_CONSTRAINTS")
    if con and os.path.exists(con): eroute.set_hotpen(W, con, log=lambda *a: None)
    return W

def cls_of(D, nm): return set(D["netclass"].get(nm, "Default").split(","))

def rippable(D, nm, pours):
    """a fence net that may be pulled: a signal net, no Kelvin, no tap or join, no pour"""
    if not nm or nm in vsites.PROTECT or nm in NORIP or nm in er.SOFTNETS or nm in pours: return False
    c = cls_of(D, nm)
    return not (c & vsites.PCLS) and "Kelvin" not in c

# ---------------------------------------------------------------- branches of a net's routed copper
def branches(D, nm):
    """the net's tracks and vias split into branches: chains between pads, junctions and loose ends.
    Returns (branches [[('T', i) | ('V', i)]], node of each track end, pad nodes, degree)."""
    T = [(i, t) for i, t in enumerate(D["tracks"]) if t["net"] == nm]
    V = [(i, v) for i, v in enumerate(D["vias"]) if v["net"] == nm]
    P = [p for p in D["pads"] if p["net"] == nm]
    par = {}
    def f(a):
        par.setdefault(a, a)
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    def u(a, b): par[f(a)] = f(b)
    ends = []
    for i, t in T:
        for e, q in ((0, t["a"]), (1, t["b"])): ends.append((("e", i, e), t["layer"], q[0], q[1]))
    tw = {i: t["w"] / 2 for i, t in T}
    for k, (ka, La, xa, ya) in enumerate(ends):     # same layer, the round ends overlap
        for kb, Lb, xb, yb in ends[k + 1:]:
            if La == Lb and math.hypot(xa - xb, ya - yb) < max(0.005, 0.9 * (tw[ka[1]] + tw[kb[1]])): u(ka, kb)
    padn = set()
    wof = {("e", i, e): t["w"] / 2 for i, t in T for e in (0, 1)}
    for key, L, x, y in ends:      # an end whose round cap reaches a via or a pad is on it (as KiCad joins them)
        for i, v in V:
            if math.hypot(x - v["x"], y - v["y"]) < v["size"] / 2 + wof[key] * 0.9: u(key, ("v", i))
        for p in P:
            b = p["box"]; m = wof[key] * 0.9
            if (L in p["shapes"] or max(p["drill"]) > 0) and b[0] - m <= x <= b[2] + m and b[1] - m <= y <= b[3] + m:
                u(key, ("p", p["ref"], p["num"]))
    for i, v in V: f(("v", i))
    for p in P: padn.add(f(("p", p["ref"], p["num"])))
    node = {(i, e): f(("e", i, e)) for i, t in T for e in (0, 1)}
    deg = collections.Counter()
    for i, t in T: deg[node[(i, 0)]] += 1; deg[node[(i, 1)]] += 1
    vnode = {i: f(("v", i)) for i, v in V}
    term = lambda nd: nd in padn or deg[nd] != 2
    inc = collections.defaultdict(list)
    for i, t in T: inc[node[(i, 0)]].append(i); inc[node[(i, 1)]].append(i)
    seen = set(); out = []
    starts = [nd for nd in set(node.values()) if term(nd)] + [nd for nd in set(node.values())]
    for s in starts:
        for i in inc[s]:
            if i in seen: continue
            br = []; cur = s; j = i
            while True:
                seen.add(j); br.append(("T", j))
                nxt = node[(j, 1)] if node[(j, 0)] == cur else node[(j, 0)]
                cur = nxt
                if term(cur): break
                vv = [k for k, vn in vnode.items() if vn == cur]
                br += [("V", k) for k in vv]
                j2 = [k for k in inc[cur] if k not in seen]
                if not j2: break
                j = j2[0]
            out.append(br)
    # vias with no track (stray): a branch each
    for i, v in V:
        if deg[vnode[i]] == 0 and vnode[i] not in padn: out.append([("V", i)])
    return out, node, padn, deg, vnode

def prune(D, nm, gone):
    """after taking `gone` (set of ('T', i) / ('V', i)) off: take every dangling track and lone via with them"""
    gone = set(gone); pre = dangling(D, nm, set()) if gone else set()     # what dangles already stays
    while True:
        Dk = dict(D, tracks=[t if ("T", i) not in gone else dict(t, net="\0") for i, t in enumerate(D["tracks"])],
                  vias=[v if ("V", i) not in gone else dict(v, net="\0") for i, v in enumerate(D["vias"])])
        add = dangling(Dk, nm, gone) - pre - gone
        if not add: return gone
        gone |= add

def dangling(Dk, nm, gone):
    """tracks with a loose end and vias with at most one track (no pad), of net nm, not in gone"""
    if True:
        brs, node, padn, deg, vnode = branches(Dk, nm)
        vat = collections.Counter(vnode.values())
        add = set()
        for (i, e), nd in node.items():
            if deg[nd] == 1 and nd not in padn and not vat.get(nd):
                if not touches_body(Dk, nm, i, e): add.add(("T", i))
        for i, nd in vnode.items():
            if nd not in padn and deg[nd] <= 1:
                add.add(("V", i))
                for (j, e), n2 in node.items():
                    if n2 == nd: add.add(("T", j))
        return add

def touches_body(D, nm, i, e):
    t = D["tracks"][i]; q = t["a"] if e == 0 else t["b"]
    for j, s in enumerate(D["tracks"]):
        if j == i or s["net"] != nm or s["layer"] != t["layer"]: continue
        if vsites_segd(s["a"], s["b"], q) < 0.95 * (s["w"] + t["w"]) / 2: return True
    return False

def vsites_segd(a, b, p):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]; dx, dy = bx - ax, by - ay; q = dx * dx + dy * dy
    u = 0 if q == 0 else max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / q))
    return math.hypot(ax + u * dx - p[0], ay + u * dy - p[1])

def room(sites):
    """the room the bare-board sites need: stub (on its layer) and via (all layers) grown by the rules"""
    g = {}
    for s in sites:
        v = Point(s["via"]).buffer(er.VIA_D / 2 + er.CLR)
        g.setdefault("*", []).append(v)
        if len(s["pts"]) > 1: g.setdefault(s["layer"], []).append(LineString(s["pts"]).buffer(vsites.SIGW / 2 + er.CLR))
    from shapely.ops import unary_union
    return {k: unary_union(v) for k, v in g.items()}

def hits(D, br, rm):
    for kind, i in br:
        if kind == "T":
            t = D["tracks"][i]; g = LineString([t["a"], t["b"]]).buffer(t["w"] / 2)
            if g.intersects(rm["*"]) or (t["layer"] in rm and g.intersects(rm[t["layer"]])): return True
        else:
            v = D["vias"][i]; g = Point(v["x"], v["y"]).buffer(v["size"] / 2)
            if any(g.intersects(x) for x in rm.values()): return True
    return False

def item_of(D, kind, i):
    if kind == "T":
        t = D["tracks"][i]; return dict(kind="T", idx=i, net=t["net"], layer=t["layer"], a=t["a"], b=t["b"], w=t["w"], uuid=t.get("uuid"))
    v = D["vias"][i]; return dict(kind="V", idx=i, net=v["net"], x=v["x"], y=v["y"], size=v["size"], drill=v.get("drill", er.VIA_DRILL), uuid=v.get("uuid"))

def drop(W, it):
    n = W.netid[it["net"]]
    if it["kind"] == "T": return W.drop_static_track(n, er.LAYERS.index(it["layer"]), tuple(it["a"]), tuple(it["b"]))
    return W.drop_static_via(n, it["x"], it["y"])

def undrop(W, it):
    if it["kind"] == "T": W.add_static_track(it["net"], er.LAYERS.index(it["layer"]), tuple(it["a"]), tuple(it["b"]), it["w"])
    else: W.add_static_via(it["net"], it["x"], it["y"], it["size"], it.get("drill", er.VIA_DRILL))

# ---------------------------------------------------------------- routing in the world
def make_whole(W, nets, target, log=log, t0=None):
    """bring every net down to its target pieces: join without touching anything, else rip-up of loose (dyn, not
    pinned) routes; pulled nets queue again. Returns the nets still above target."""
    t0 = t0 or time.time(); stats = dict(routed=0, rips=0, ripcount={})
    queue = list(nets); tries = collections.Counter()
    while queue and time.time() - t0 < TMAX:
        m = queue.pop(0)
        if W.pieces(m)[2] <= target[m]: continue
        if eroute.join(W, m, OPT, upto=target[m]) and W.pieces(m)[2] <= target[m]: continue
        tries[m] += 1
        if tries[m] > 3: continue
        ok, ripped = eroute.route_net(W, m, OPT, stats, lambda *a: None)
        for r in ripped:
            if r not in queue: queue.append(r)
        if W.pieces(m)[2] > target[m] and m not in queue and tries[m] < 3: queue.append(m)
    return [m for m in nets if W.pieces(m)[2] > target[m]]

def boxed_route(W, n, rec, ctx):
    """lay the boxed connection in W as a pinned route: the search as it stands, else a via at a site, else at both
    ends (the sites of each pad end found again on W, with the group pulled). Returns (items, how) or (None, why)."""
    for e, c in zip(rec["ends"], (rec["a"], rec["b"])):
        e["sites"] = end_sites(W, ctx["D"], n, rec["net"], c, ctx["fpc"], ctx["padsof"])[1]
    r = vsites.reach(W, n, [])
    cands = []
    if r and r.get("items"): cands.append((0, r["len"], r["items"], [], "router path, no via drop"))
    if r and r.get("done"): return [], "already joined"
    for e in rec["ends"]:
        for s in e.get("sites", [])[:vsites.K]:
            q = vsites.reach(W, n, [s])
            if q and q.get("items"): cands.append((1 + sum(1 for it in q["items"] if it[0] == "V"), s["dist"] + q["len"], q["items"], [s], "via %s.%s %.2f,%.2f" % (e.get("ref"), e.get("pad"), s["via"][0], s["via"][1])))
            elif q and q.get("done"): cands.append((1, s["dist"], [], [s], "via %s.%s %.2f,%.2f, joined by the stub" % (e.get("ref"), e.get("pad"), s["via"][0], s["via"][1])))
    ea, eb = rec["ends"]
    if not cands and ea.get("sites") and eb.get("sites"):
        q = vsites.reach(W, n, [ea["sites"][0], eb["sites"][0]])
        if q and q.get("items"): cands.append((2, q["len"], q["items"], [ea["sites"][0], eb["sites"][0]], "vias at both ends"))
    if not cands: return None, "no way for the boxed connection even with the group pulled"
    cands.sort(key=lambda c: (c[0], c[1]))
    _, _, path, sites, how = cands[0]
    items = [tuple(it) for s in sites for it in vsites.stub_items(s)] + [tuple(it) for it in path]
    return items, how

def end_sites(W, D, n, nm, e, fpc, padsof):
    """vsites' sites of one DRC end of the connection on world W (list, maybe empty), plus the pad"""
    if e["kind"] not in ("pad", "teardrop"): return None, []
    p = min(padsof[nm], key=lambda q: math.hypot(q["x"] - e["x"], q["y"] - e["y"]))
    if math.hypot(p["x"] - e["x"], p["y"] - e["y"]) > 1.5 or max(p["drill"]) > 0: return None, []
    hot = W.allpen[0] > 0 if W.allpen is not None else np.zeros((W.NY, W.NX), bool)
    s = vsites.pad_sites(W, n, p, fpc.get(p["ref"]), hot)
    return p, [x for x in s if vsites.POURS or not (set(x["pours"]) - vsites.SOFT_OK)]

def plan_all():
    t00 = time.time()
    D = json.load(open(POS[0])); D["zones"] = [z for z in D["zones"] if z["name"]]
    pours = {z["net"] for z in D["zones"]}
    W = world(dict(D, tracks=list(D["tracks"]), vias=list(D["vias"])))     # W.D changes as copper is pulled; D does not
    keep = lambda nm: not rippable(D, nm, pours) or nm in er.SOFTNETS
    Db = dict(D, tracks=[t for t in D["tracks"] if keep(t["net"])], vias=[v for v in D["vias"] if keep(v["net"])])
    Wb = world(Db)
    padsof = collections.defaultdict(list)
    for p in D["pads"]:
        if p["net"]: padsof[p["net"]].append(p)
    fpc = {f["ref"]: f for f in D["fps"]}
    out = []
    for c in vsites.open_conns(POS[1]):
        nm = c["net"]
        if vsites.ONLY is not None and nm not in vsites.ONLY: continue
        if not nm or nm in vsites.PROTECT or nm not in W.netid or (cls_of(D, nm) & vsites.PCLS): continue
        if c["a"]["kind"] == "zone" or c["b"]["kind"] == "zone": continue
        n = W.netid[nm]; rec = dict(net=nm, a=c["a"], b=c["b"], ends=[], plans=[], tried=[])
        fence = collections.Counter(); bare = []
        for e in (c["a"], c["b"]):
            p, s = end_sites(W, D, n, nm, e, fpc, padsof)
            ed = dict(kind=e["kind"], x=e["x"], y=e["y"], sites=s)
            if p is not None: ed.update(ref=p["ref"], pad=p["num"])
            rec["ends"].append(ed)
            if p is None or s: continue
            p2, bs = end_sites(Wb, Db, Wb.netid[nm], nm, e, fpc, padsof)
            if bs:
                ed["fenced"] = True; bare += bs[:8]
                for k, x in enumerate(vsites.fence_nets(D, nm, bs[:8])): fence[x] += 1
        if not bare:
            continue
        fnets = [x for x in fence if rippable(D, x, pours)]
        held = [x for x in fence if x not in fnets]
        pin = ", ".join("%s.%s" % (e["ref"], e["pad"]) for e in rec["ends"] if e.get("fenced"))
        rec["pin"] = pin
        rm = room(bare)
        # the branches of each fence net that cross the room, pruned of what dangles after
        rips = {}
        for x in fnets:
            brs = branches(D, x)[0]
            g = {it for br in brs if hits(D, br, rm) for it in br}
            if g: rips[x] = sorted(prune(D, x, g))
        ln = lambda x: sum(math.hypot(D["tracks"][i]["b"][0] - D["tracks"][i]["a"][0], D["tracks"][i]["b"][1] - D["tracks"][i]["a"][1]) for k, i in rips[x] if k == "T")
        order = sorted(rips, key=lambda x: (ln(x), len(rips[x])))
        rec["fence"] = order; rec["held"] = held; rec["rip_mm"] = {x: round(ln(x), 1) for x in order}
        log("FENCE %s %s: fence %s%s" % (short(nm), pin, ", ".join("%s (%.1f mm)" % (short(x), ln(x)) for x in order) or "-",
            ("; not pulled (power, tap, join, pour, Kelvin): " + ", ".join(short(x) for x in held)) if held else ""))
        # each net alone (fewest pulled copper first, at most 3), then the first two, three, ..., all of them
        groups = [[x] for x in order[:3]] + [order[:k] for k in range(2, len(order) + 1)]
        groups = [(g, "+".join(short(x) for x in g)) for g in groups[:max(GROUPS - len(WIDE), 1)]]
        # last: every pullable signal net with copper within R mm of the fenced pads (the pulled nets may need the
        # room of their own neighbours to get back in; the router pulls only what it must)
        fp = [(e["x"], e["y"]) for e in rec["ends"] if e.get("fenced")]
        for R_ in WIDE:
            near = sorted({t["net"] for t in D["tracks"] if rippable(D, t["net"], pours) and t["net"] != nm and
                           min(vsites_segd(t["a"], t["b"], q) for q in fp) < R_} |
                          {v["net"] for v in D["vias"] if rippable(D, v["net"], pours) and v["net"] != nm and min(math.hypot(v["x"] - q[0], v["y"] - q[1]) for q in fp) < R_})
            near = order + [x for x in near if x not in order]
            if near and near not in [g for g, _ in groups]: groups.append((near, "%d nets within %.0f mm" % (len(near), R_)))
        for g, tag in groups:
            t0 = time.time()
            pl, why = try_group(W, D, n, nm, rec, g, dict(D=D, fpc=fpc, padsof=padsof))
            if pl is None:
                rec["tried"].append(dict(group=g, tag=tag, why=why)); log("  pull %s: %s (%.0f s)" % (tag, why, time.time() - t0)); continue
            key = (tuple(sorted((it["kind"], it["idx"]) for it in pl["rip"])), tuple(map(tuple, pl["boxed"])))
            if any(p_.get("key") == key for p_ in rec["plans"]):
                log("  pull %s: the same plan as before (%s), %.0f s" % (tag, pl["how"], time.time() - t0)); continue
            pl["tag"] = tag; pl["key"] = key; rec["plans"].append(pl)
            log("  pull %s: %s; pulled %d tracks/vias (%.1f mm) of %s, laid again %.1f mm, %.0f s" % (
                tag, pl["how"], len(pl["rip"]), pl["rip_mm"], ", ".join(short(x) for x in pl["pulled"]) or "-", pl["new_mm"], time.time() - t0))
            if len(rec["plans"]) >= int(os.environ.get("PNS_FENCE_PLANS", "2")): break
        out.append(rec)
    log("FENCEPLAN %d fenced connections, %d with a plan | %.0f s" % (len(out), sum(1 for r in out if r["plans"]), time.time() - t00))
    if A.get("json"): json.dump(out, open(A["json"], "w"), indent=1)

def tlen(its): return sum(math.hypot(it[4] - it[2], it[5] - it[3]) for it in its if it[0] == "T")

def as_item(it):
    if it["kind"] == "T": return ("T", er.LAYERS.index(it["layer"]), it["a"][0], it["a"][1], it["b"][0], it["b"][1], it["w"])
    return ("V", -1, it["x"], it["y"], it["size"], it.get("drill", er.VIA_DRILL))

def try_group(W, D, n, nm, rec, g, ctx):
    """one group of fence nets: their routed copper becomes loose routes (one per branch) the router may pull and lay
    again; the boxed connection is closed by the router's negotiated rip-up (eroute.negotiate, EROUTE_RRR) from the
    board as it stands, else from a stub + via at a site of a fenced pad (the loose routes in the site's room pulled
    first). Kept when the boxed net has fewer pieces and no pulled net more than before. Returns (plan, None) or
    (None, why); W is as it came in either way."""
    pieces0 = {x: W.pieces(W.netid[x])[2] for x in g + [nm]}
    snap0 = W.snapshot(); moved = []; orig = {}
    for x in g:
        for br in branches(D, x)[0]:
            its = [item_of(D, k, i) for k, i in br]
            ok = [it for it in its if drop(W, it)]
            moved += ok
            if ok: orig[W.add_route(W.netid[x], [as_item(it) for it in ok], dict(fence_orig=True))] = ok
    try:
        def done():
            return W.pieces(n)[2] < pieces0[nm] and all(W.pieces(W.netid[x])[2] <= pieces0[x] for x in g)
        def state():
            bad = [short(x) for x in g if W.pieces(W.netid[x])[2] > pieces0[x]]
            return ("boxed net still open" if W.pieces(n)[2] >= pieces0[nm] else "boxed closed") + ((", " + "+".join(bad) + " not laid again") if bad else "")
        def result(how):
            gone = [it for r_, its in orig.items() if r_ not in W.dyn for it in its]
            for x in sorted({it["net"] for it in gone}):     # what dangles once those branches are off goes too
                ids = prune(D, x, {(it["kind"], it["idx"]) for it in gone if it["net"] == x})
                have = {(it["kind"], it["idx"]) for it in gone}
                gone += [item_of(D, k, i) for k, i in sorted(ids - have)]
            new = collections.defaultdict(list)
            for r_, rr in W.dyn.items():
                if r_ not in orig and r_ not in snap0: new[W.netname[rr["net"]]] += [list(it) for it in rr["items"]]
            boxed = new.pop(nm, [])
            return dict(group=g, how=how, rip=gone, boxed=boxed, routes=dict(new), ends=cut_ends(D, gone, moved), pieces0=pieces0,
                        pulled=sorted({it["net"] for it in gone}), rip_mm=round(sum(math.hypot(it["b"][0] - it["a"][0], it["b"][1] - it["a"][1]) for it in gone if it["kind"] == "T"), 1),
                        new_mm=round(sum(tlen(v) for v in new.values()), 1), boxed_mm=round(tlen(boxed), 1))
        snap1 = W.snapshot(); W.hist = None
        eroute.negotiate(W, [n] + [W.netid[x] for x in g if W.pieces(W.netid[x])[2] > pieces0[x]], OPT, log=lambda *a: None)
        if done(): return result("router rip-up from the board as it stands"), None
        fails = [state()]
        # the router's own next step (route_all with EROUTE_ESC): escapes solved together for the fine-pitch pins of
        # the nets still open and their neighbours, loose routes in them pulled, then the negotiation again
        if ESC:
            try:
                for rnd in range(2):
                    left = [m for m in [n] + [W.netid[x] for x in g] if W.pieces(m)[2] > pieces0[W.netname[m]]]
                    again = eroute.escape_step(W, left, OPT, lambda *a: None, lay=rnd > 0)
                    if again is None: break
                    W.esc_lay = True
                    eroute.negotiate(W, sorted(set(again) | set(left)), OPT, log=lambda *a: None)
                    if done(): return result("router escapes%s + rip-up" % (" laid" if rnd else "")), None
                fails.append(state())
            finally:
                W.esc_lay = True; W.resv = {}; W.Rs = None; W.esc_names = set()
        W.restore(snap1)
        # a stub + via at a site of a fenced pad (sites see the loose routes as gone), the routes in its room pulled
        tried = 0
        for e, c in zip(rec["ends"], (rec["a"], rec["b"])):
            if not e.get("fenced"): continue
            p, sites = end_sites(W, ctx["D"], n, nm, c, ctx["fpc"], ctx["padsof"])
            for s in sites[:3]:
                tried += 1
                rm = room([s]); its = vsites.stub_items(s)
                hit = [r_ for r_, rr in W.dyn.items() if r_ in orig and r_ in W.dyn and hits_items(rr["items"], rm)]
                W.rip(hit); W.add_route(n, [tuple(x) for x in its], dict(pin=True, fence=True)); W.hist = None
                eroute.negotiate(W, [n] + [W.netid[x] for x in g if W.pieces(W.netid[x])[2] > pieces0[x]], OPT, log=lambda *a: None)
                fails.append(state())
                if done(): return result("via %s.%s %.2f,%.2f (%.2f mm stub), then router rip-up" % (p["ref"], p["num"], s["via"][0], s["via"][1], s["dist"])), None
                W.restore(snap1)
        return None, ("not closed: %s%s" % ( "; ".join(sorted(set(fails))), (", %d via sites tried" % tried) if tried else ", no via site at the fenced pad with them loose"))
    finally:
        W.restore(snap0); W.hist = None
        for it in moved: undrop(W, it)

def hits_items(items, rm):
    for it in items:
        if it[0] == "T":
            g = LineString([it[2:4], it[4:6]]).buffer(it[6] / 2)
            if g.intersects(rm["*"]) or (er.LAYERS[it[1]] in rm and g.intersects(rm[er.LAYERS[it[1]]])): return True
        else:
            g = Point(it[2], it[3]).buffer(it[4] / 2)
            if any(g.intersects(x) for x in rm.values()): return True
    return False

def cut_ends(D, items, moved=None):
    """per pulled net: the points where its pulled copper met what stays (pads or kept tracks): where PNS starts"""
    gone = {(it["kind"], it.get("uuid")) for it in items}
    out = collections.defaultdict(list)
    for it in items:
        if it["kind"] != "T": continue
        for q in (it["a"], it["b"]):
            keep_t = [t for t in D["tracks"] if t["net"] == it["net"] and ("T", t.get("uuid")) not in gone and t["layer"] == it["layer"]
                      and (math.hypot(t["a"][0] - q[0], t["a"][1] - q[1]) < 0.005 or math.hypot(t["b"][0] - q[0], t["b"][1] - q[1]) < 0.005)]
            pad = [p for p in D["pads"] if p["net"] == it["net"] and (it["layer"] in p["shapes"] or max(p["drill"]) > 0)
                   and p["box"][0] - 0.005 <= q[0] <= p["box"][2] + 0.005 and p["box"][1] - 0.005 <= q[1] <= p["box"][3] + 0.005]
            if pad: e = [pad[0]["x"], pad[0]["y"], it["layer"], "pad"]
            elif keep_t: e = [q[0], q[1], it["layer"], "track"]
            else: continue
            if e not in out[it["net"]]: out[it["net"]].append(e)
    return dict(out)

def reroute():
    t0 = time.time()
    R = json.load(open(A["reroute"]))
    D = json.load(open(POS[0])); D["zones"] = [z for z in D["zones"] if z["name"]]
    dyn = R.get("dyn", {})
    def isdyn(nm, it):
        for d in dyn.get(nm, []):
            if d[0] == "T" and it.get("layer") == er.LAYERS[d[1]] and max(abs(it["a"][0] - d[2]), abs(it["a"][1] - d[3]), abs(it["b"][0] - d[4]), abs(it["b"][1] - d[5])) < 0.002: return True
            if d[0] == "V" and "x" in it and max(abs(it["x"] - d[2]), abs(it["y"] - d[3])) < 0.002: return True
        return False
    D["tracks"] = [t for t in D["tracks"] if not isdyn(t["net"], t)]
    D["vias"] = [v for v in D["vias"] if not isdyn(v["net"], v)]
    W = world(D); pin = set(R.get("pin", []))
    for nm, its in dyn.items():
        if its: W.add_route(W.netid[nm], [tuple(x) for x in its], dict(pin=nm in pin))
    before = {nm: [list(x) for x in its] for nm, its in dyn.items()}
    nets = [W.netid[x] for x in R["route"]]
    left = make_whole(W, nets, {W.netid[x]: R["target"][x] for x in R["route"]}, t0=t0)
    routes = collections.defaultdict(list)
    for r_, rr in W.dyn.items(): routes[W.netname[rr["net"]]] += [list(it) for it in rr["items"]]
    changed = {nm: v for nm, v in routes.items() if sorted(map(tuple, v)) != sorted(map(tuple, before.get(nm, [])))}
    for nm in before:
        if nm not in routes and before[nm]: changed[nm] = []
    json.dump(dict(ok=not left, routes=changed, open=[W.netname[m] for m in left]), open(A["json"], "w"), indent=1)
    log("FENCEREROUTE %d nets, %d still open, %d nets changed | %.0f s" % (len(nets), len(left), len(changed), time.time() - t0))

if __name__ == "__main__":
    if A.get("reroute"): reroute()
    else: plan_all()

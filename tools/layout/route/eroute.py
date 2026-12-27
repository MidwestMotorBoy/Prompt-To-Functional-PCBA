"""eroute.py <dir> <base board> <out name> [options]       team E full route
  <dir>/<base>.kicad_pcb is the placed board with its power copper. Writes <dir>/<out>.routes.json, then (unless --noapply)
  <out>.kicad_pcb (zones refilled), <out>.drc.json and <out>.e.json through eapply.sh.
  --routes=FILE     start from earlier routes (kept, rip-able unless --pin)
  --fills=FILE      take every pour as KiCad filled it in this dump (a routed board's .e.json)
  --only=REGEX --skip=REGEX   nets to route
  --rips=N          rip-up budget (default 400)         --maxrip=K   times one net may be pulled (default 4)
  --w=0.2 --neck=0.15   track width and the width used where 0.2 does not fit
  --softpen=NET:L:PRICE[,NET:L:PRICE...]   flat price per cell for other nets' tracks on net's soft pour on layer index L
  --flow=FILE[:K[:CAP[:KVIA[:PAR]]]]   price tracks and vias by the current the copper plan carries where they cut across it
                    (FILE: <base>.jmap.npz from dc_score.py --jmap, written by layout.sh place; defaults 10, 60, 30, 0.25)
  --layers=0,2,3,5  routing layers, indices into the board's stack (0 = F.Cu) or names (F,In2,B); default every
                    layer that is not a plane (er.configure: planes from the board's layer table or $PLANE_LAYERS)
  --improve[=FLOOR] with --routes and --flow / --softpen on a routed board: no routing; pull each loose route that pays
                    more than FLOOR (default 40) under the sheet prices, dearest first, and lay it again with the
                    prices on; keep the new one only when it pays clearly less, else put the old one back (improve)
  --pin             earlier routes are fixed
  --reopen=FILE     a KiCad DRC report (.drc.json) of the board those earlier routes made: where KiCad reports a
                    connection open on a net this router counts as whole, the routes ending there are pulled and
                    laid again
  --keep=FILE       after the taps and power joins: lay the loose routes of an earlier result (a routes.json) again wherever they are
                    still legal and still join two pieces of their net; the rest is routed as usual (keep_routes)
  --drop=NET,NET    with --keep: every route of these nets in that file is thrown away and the nets are routed afresh.
                    NET: full name, the end of it, or NAME@N (as in copper.txt); a name that fits no net stops the run
  --taps=FILE       first lay the Kelvin taps listed in FILE (see tap_pass); these stay pinned
  --alone           after the taps and joins, test every signal net on its own (alone_check), print the ones that
                    are shut in and stop: no routing, no KiCad (layout.sh joins)
  <dir>/route_plan.txt, when there: net order and per-net prices (layer, corridor, box to avoid), see eplan.py
  --power[=terms.json]  first join the power pieces (pads that carry current) with wide tracks; these stay pinned
  --pairs=P:N,P:N | auto | 0   coupled differential pairs after the power pass (pairs.py; default $EROUTE_PAIRS, else
                    auto: nets of a pair net class with diff_pair_width / diff_pair_gap whose names differ by _P/_N, +/-,
                    DP/DM or P/N); laid once as pinned routes, kept by later passes"""
import sys, os, re, json, time, subprocess, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import er, padexit

def _esc_on():
    """Escapes (EROUTE_ESC, default 1) act only with the rip-up loop on (EROUTE_RRR=1)."""
    return os.environ.get("EROUTE_ESC", "1") == "1" and os.environ.get("EROUTE_RRR") == "1"

def load_routes(W, path, pin=False):
    J = json.load(open(path)); n = 0
    for nm, x, y in J.get("drop_vias", []):          # planner vias an earlier pass took out for an escape
        if nm in W.netid: W.drop_static_via(W.netid[nm], x, y)
    for nm, L, ax_, ay_, bx_, by_, w_ in J.get("drop_tracks", []):
        if nm in W.netid: W.drop_static_track(W.netid[nm], L, (ax_, ay_), (bx_, by_))
    W.voids += [v for v in J.get("voids", []) if (v["x"], v["y"]) not in {(u["x"], u["y"]) for u in W.voids}]
    for r in J["routes"]:
        nid = W.netid[r["net"]]
        rid = W.add_route(nid, [tuple(it) for it in r["items"]], dict(r.get("meta", {}), pin=pin or r.get("meta", {}).get("pin", False)))
        n += 1
    if _esc_on():      # the escape reservations of the pass before stay
        for e in J.get("escapes", []):
            if e["net"] in W.netid: W.reserve(W.netid[e["net"]], [tuple(it) for it in e["items"]])
    return n

def drop_nets(names, words):
    """--drop: the board nets the comma list names (full name, end of the name after a '/', or NAME@N)."""
    out = set()
    for w in [x.strip() for x in words.split(",") if x.strip()]:
        n = os.environ.get("NET_AT_FMT", "%s/%s") % (w.split("@")[1], w.split("@")[0]) if "@" in w else w
        m = [x for x in names if x == n] or [x for x in names if x.endswith("/" + n)]
        if len(m) != 1: sys.exit("--drop: net %r matches %s" % (w, m or "no net of this board"))
        out.add(m[0])
    return out

def keep_routes(W, path, log=print, onew=None, drop=()):
    """--keep: lay the loose routes of an earlier result again where they still fit. A route is kept when every track
    and via of it is legal against the board as it stands now (parts, planned and hand copper, taps, power joins and
    the routes kept before it) and it still joins two pieces of its net; everything else is left to the router.
    Kept routes stay rip-able. Nets in drop lose every route of the file. Pinned routes of the file (taps, joins, power) are not taken: this pass lays its own."""
    J = json.load(open(path)); kept = tot = 0; cand = []; why = {}; rew = [0]; gone = {}
    for r in J["routes"]:
        m = r.get("meta", {})
        if m.get("pin") or m.get("tap") or m.get("join") or m.get("power") or not r.get("items"): continue
        tot += 1; n = W.netid.get(r["net"])
        if r["net"] in drop: gone[r["net"]] = gone.get(r["net"], 0) + 1; continue
        if n is None or W.net_window(n) is None: why[r["net"]] = "net not on this board"; continue
        its = [tuple(it) for it in r["items"]]
        if onew:                              # one signal width: the two-width tracks of an older result come down to it
            nw = sum(1 for it in its if it[0] == "T" and onew + 0.004 < it[6] <= 0.2 + 0.004)
            if nw: rew[0] += nw; its = [it[:6] + (onew,) if it[0] == "T" and onew + 0.004 < it[6] <= 0.2 + 0.004 else it for it in its]
        cand.append((n, its, m))
    def legal(n, items):
        x0, y0, x1, y1 = W._items_bbox(items, 0.6)
        X0w, Y0w = W.X0 + x0 * er.G, W.Y0 + y0 * er.G
        os_ = np.minimum(W.sd(n, y0, y1, x0, x1), W.dd(n, y0, y1, x0, x1))
        if n in W.small: os_ = np.minimum(os_, np.minimum(W.Hs.other(n, y0, y1, x0, x1), W.Hd.other(n, y0, y1, x0, x1)) - (er.HC_CLR - er.CLR))
        elif n in W.hc: os_ = np.minimum(os_, np.minimum(W.Ss.other(n, y0, y1, x0, x1), W.Sd.other(n, y0, y1, x0, x1)) - (er.HC_CLR - er.CLR))
        hole = np.minimum(W.hole_s[y0:y1, x0:x1], W.hole_d[y0:y1, x0:x1])
        for it in items:
            mk = np.zeros((y1 - y0, x1 - x0), np.uint8)
            if it[0] == "T":
                er.paint_seg(mk, it[2], it[3], it[4], it[5], 0.03, X0w, Y0w, 1)
                if (os_[it[1]][mk > 0] < er.CLR + it[6] / 2 - 0.004).any() or W.ko_trk[it[1], y0:y1, x0:x1][mk > 0].any(): return False
            else:
                er.paint_seg(mk, it[2], it[3], it[2], it[3], 0.03, X0w, Y0w, 1)
                if (os_.min(axis=0)[mk > 0] < er.CLR + it[4] / 2 - 0.004).any() or (hole[mk > 0] < er.HOLE2HOLE + it[5] / 2 - 0.004).any() or W.ko_via[y0:y1, x0:x1][mk > 0].any(): return False
        return True
    # a branch may come before its trunk in the file: go round until a round keeps nothing more
    while cand:
        later = []
        for n, items, m in cand:
            if not legal(n, items): why[W.netname[n]] = "no longer legal here (parts or copper moved)"; continue
            k0 = W.pieces(n)[2]
            if k0 < 2: continue      # the net is whole without it
            rid = W.add_route(n, items, dict(m, kept=True))
            if W.pieces(n)[2] < k0: kept += 1; why.pop(W.netname[n], None) if W.pieces(n)[2] < 2 else None
            else: W.rip([rid]); later.append((n, items, m))
        if len(later) == len(cand): break
        cand = later
    # what is left joins nothing alone. Two or more records of one net can still make one connection between them
    # (a route laid again in parts by the improve, quiet or knot steps): try each net's leftovers together
    bynet = {}
    for n, items, m in cand: bynet.setdefault(n, []).append((items, m))
    for n, lst in bynet.items():
        k0 = W.pieces(n)[2]
        if k0 < 2: continue
        rids = [W.add_route(n, items, dict(m, kept=True)) for items, m in lst if legal(n, items)]
        if rids and W.pieces(n)[2] < k0: kept += len(rids)
        elif rids: W.rip(rids)
        if W.pieces(n)[2] > 1: why.setdefault(W.netname[n], "joins nothing as the board stands")
        else: why.pop(W.netname[n], None)
    log("kept %d of %d earlier routes from %s" % (kept, tot, os.path.basename(path)))
    for nm in sorted(drop): log("  dropped, routed afresh: %s (%d routes thrown away)" % (nm, gone.get(nm, 0)))
    if rew[0]: log("  one signal width: %d tracks of the earlier routes narrowed to %.2f mm" % (rew[0], onew))
    left = sorted(nm for nm in why if nm in W.netid and W.net_window(W.netid[nm]) is not None and W.pieces(W.netid[nm])[2] > 1)
    for nm in left: log("  not kept, routed again: %s (%s)" % (nm, why[nm]))
    return kept

def reopen(W, drc_path, log=print):
    """--reopen=<earlier pass>.drc.json: KiCad's word on what is joined is final. For every connection KiCad reports
    unconnected on a net this router counts as whole, pull the loose routes of that net that end within 0.6 mm of
    either reported spot (a track that stops just short of a pad, a via beside a pour's rim) so the net is routed
    there again. Returns the net ids touched."""
    try: U = json.load(open(drc_path)).get("unconnected_items", [])
    except Exception: return []
    hit = set(); pulled = 0
    for u in U:
        its = u.get("items", [])
        nm = None
        for i in its:
            d = i.get("description", "")
            if "[" in d and "]" in d: nm = d[d.index("[") + 1:d.rindex("]")]; break
        n = W.netid.get(nm)
        if n is None or n in W.soft_ids or W.net_window(n) is None or W.pieces(n)[2] > 1: continue
        pts = [(i["pos"]["x"], i["pos"]["y"]) for i in its if "pos" in i]
        rids = []
        for rid, rec in W.dyn.items():
            if rec["net"] != n or rec["meta"].get("pin"): continue
            ends = [(it[2], it[3]) for it in rec["items"]] + [(it[4], it[5]) for it in rec["items"] if it[0] == "T"]
            if any(math.hypot(ex - px, ey - py) < 0.6 for ex, ey in ends for px, py in pts): rids.append(rid)
        if rids: W.rip(rids); pulled += len(rids); hit.add(n)
        log("  reopen %s at %s: %d routes pulled%s" % (nm, " / ".join("%.2f,%.2f" % p for p in pts), len(rids), "" if W.pieces(n)[2] > 1 else " (the router still counts the net as whole: lay this join by hand in copper.txt)"))
    return sorted(hit)

def route_price(W, rec, hot_only=False):
    """What a route pays under the sheet prices (--softpen, --flow): the sum over its track cells and vias."""
    tot = 0.0; n = rec["net"]; hot = W.allpen is not None and n not in W.allpen_free
    for it in rec["items"]:
        if it[0] == "T":
            L = it[1]; ln = math.hypot(it[4] - it[2], it[5] - it[3]); k = max(1, int(round(ln / er.G)))
            dx, dy = abs(it[4] - it[2]), abs(it[5] - it[3])
            for i in range(k + 1):
                cx, cy = W.cell(it[2] + (it[4] - it[2]) * i / k, it[3] + (it[5] - it[3]) * i / k)
                if not (0 <= cx < W.NX and 0 <= cy < W.NY): continue
                if hot: tot += float(W.allpen[L, cy, cx])
                if hot_only: continue
                if W.softpen is not None: tot += float(W.softpen[L, cy, cx])
                if W.flow is not None:
                    fx, fy = float(W.flow[0, L, cy, cx]), float(W.flow[1, L, cy, cx])
                    tot += fx if dy < 1e-6 else fy if dx < 1e-6 else 0.7071 * (fx + fy)
        else:
            cx, cy = W.cell(it[2], it[3])
            if 0 <= cx < W.NX and 0 <= cy < W.NY:
                if W.flow_via is not None and not hot_only: tot += float(W.flow_via[cy, cx])
                if hot: tot += 4.0 * float(W.allpen[:, cy, cx].max())
    return tot

def pours_crossed(W, new_rids):
    """Net ids of the pours (any net but the route's own) that the tracks and vias of these routes run through."""
    hit = set()
    for r in new_rids:
        rec = W.dyn[r]; n = rec["net"]
        for it in rec["items"]:
            if it[0] == "T":
                k = max(1, int(round(math.hypot(it[4] - it[2], it[5] - it[3]) / er.G))); Ls = [it[1]]
                pts = [(it[2] + (it[4] - it[2]) * i / k, it[3] + (it[5] - it[3]) * i / k) for i in range(k + 1)]
            else: Ls = range(er.NL); pts = [(it[2], it[3])]
            for x, y in pts:
                cx, cy = W.cell(x, y)
                if 0 <= cx < W.NX and 0 <= cy < W.NY:
                    for L in Ls:
                        m = int(W.znet[L, cy, cx])
                        if m >= 0 and m != n: hit.add(m)
    return hit

def whole_after(W, snap, pk, opt):
    """After new routes were laid (everything not in snap): is every pour they run through in as few pieces as
    before? A plane sheet cut in two is joined again when that can be done. pk: net id -> pieces before (filled in
    the caller takes before any change)."""
    for m in sorted(pours_crossed(W, [r for r in W.dyn if r not in snap]) | set(W.soft_ids)):     # the plane sheets are not in the pour map: always looked at
        if m not in pk or W.net_window(m) is None: continue
        if W.pieces(m)[2] > pk[m]:
            if m in W.soft_ids and join(W, m, opt, upto=pk[m]): continue
            return False
    return True

def _paint(W):
    """A painter of board geometry onto [NL] cell masks: returns (ims, poly, seg, via, done) ."""
    from PIL import Image, ImageDraw
    G, NL = er.G, er.NL
    cx = lambda x: (x - W.X0) / G; cy = lambda y: (y - W.Y0) / G
    ims = [Image.new("1", (W.NX, W.NY), 0) for _ in range(NL)]; dr = [ImageDraw.Draw(im) for im in ims]
    def poly(L, ring): dr[L].polygon([(cx(x), cy(y)) for x, y in ring], fill=1)
    def seg(L, ax, ay, bx, by, w):
        r = max(1, int(round(w / G))); dr[L].line([(cx(ax), cy(ay)), (cx(bx), cy(by))], fill=1, width=r)
    def via(x, y, s):
        for L in range(NL): dr[L].ellipse([cx(x) - s / 2 / G, cy(y) - s / 2 / G, cx(x) + s / 2 / G, cy(y) + s / 2 / G], fill=1)
    return poly, seg, via, lambda: np.stack([np.array(im, dtype=bool) for im in ims])

def set_hotpen(W, con_path, price=6.0, margin=0.3, log=print):
    """--hotpen=PRICE[:MARGIN]: every hot loop of the board's constraints (BOARD_CONSTRAINTS) gets a priced area on
    every layer: the hull of the switch part's supply and return pads with each loop capacitor, grown by MARGIN mm.
    A signal track through it pays PRICE per cell and a via 4 times that: tracks and via holes there cut the return
    copper under the loop (measured: 0.08 to 0.23 nH per board). The loop's own nets and every net with a pad on
    the switch part do not pay. A net that ends inside still gets in, by the shortest way."""
    from shapely.geometry import MultiPoint
    con = json.load(open(con_path)); norm = lambda s_: s_ if s_ in W.netid else "/" + s_
    poly, seg, via, done = _paint(W); n_area = 0; free = set()
    by = {}
    for q in W.D["pads"]: by.setdefault(q["ref"], []).append(q)
    for name, hl in sorted(con.get("hot_loops", {}).items()):
        sup, ret = norm(hl["supply"]), norm(hl["ret"]); refs = []
        for t in hl["switch_pins"]:          # every part of the switch path (one for a package; a discrete leg's FETs and shunt)
            if t.split(".")[0] not in refs: refs.append(t.split(".")[0])
        pp_ = con.get("pin_pads", {})
        mids = {q.get("net") for t in hl["switch_pins"] for q in by.get(t.split(".")[0], []) if q.get("num") in pp_.get(t, [t.split(".", 1)[1]])} if len(refs) > 1 else set()
        for sw in refs:
            for q in by.get(sw, []):
                if q.get("net") in W.netid: free.add(W.netid[q["net"]])
        swp = [c for sw in refs for q in by.get(sw, []) if q.get("net") in ({sup, ret} | mids) for shp in q["shapes"].values() for sh in shp for c in sh["ring"]]
        for cap in hl["caps"]:
            cp = [c for q in by.get(cap, []) for shp in q["shapes"].values() for sh in shp for c in sh["ring"]]
            if not swp or not cp: continue
            hull = MultiPoint(swp + cp).convex_hull.buffer(margin)
            for L in range(er.NL): poly(L, list(hull.exterior.coords))
            n_area += 1
    m = done()
    if not m.any(): return 0
    W.allpen = np.where(m, np.float32(price), np.float32(0.0)).astype(np.float32); W.allpen_free = free
    log("hot-loop price %.0f per cell on %d loop areas (%.0f mm2 a layer), %d nets exempt" % (price, n_area, m[0].sum() * er.G * er.G, len(free)))
    return n_area

def set_quietpen(W, agg_rx, quiet_rx, scale=1.0, log=print):
    """--quietpen=SCALE: the quiet nets (board.sh QUIET_NETS) pay to run near the pads and planned copper of the
    switching nets (QUIET_AGG) from the first pass on: SCALE times the prices of the quiet step (25 within 0.65 mm
    on the same layer falling to 0 at 1.2 mm; 40 straight over or under on the neighbour signal layer)."""
    import re
    from scipy import ndimage
    G, NL = er.G, er.NL; A = re.compile(agg_rx); Q = re.compile(quiet_rx)
    agg_n = {n for n, nm in W.netname.items() if A.search(nm)}
    vict = [n for n, nm in W.netname.items() if Q.search(nm) and n not in agg_n and nm not in er.SOFTNETS]
    if not agg_n or not vict: return 0
    names = {W.netname[n] for n in agg_n}; poly, seg, via, done = _paint(W)
    for q in W.D["pads"]:
        if q.get("net") in names:
            for ln, shapes in q["shapes"].items():
                if ln in er.LAYERS:
                    for sh in shapes: poly(er.LAYERS.index(ln), sh["ring"])
    for z in W.D["zones"]:
        if z["net"] in names:
            for f in z["fill"]: poly(er.LAYERS.index(z["layer"]), f["ring"])
    for tr in W.D["tracks"]:
        if tr["net"] in names: seg(er.LAYERS.index(tr["layer"]), *tr["a"], *tr["b"], tr["w"])
    for v in W.D["vias"]:
        if v["net"] in names: via(v["x"], v["y"], v["size"])
    agg = done()
    dist = [ndimage.distance_transform_edt(~agg[L]) * G if agg[L].any() else None for L in range(NL)]
    extra = np.zeros((NL, W.NY, W.NX), np.float32)
    for L in range(NL):
        if dist[L] is not None: dd = dist[L]; extra[L] += np.where(dd < 0.65, 25.0, np.where(dd < 1.2, 8.0 * (1.2 - dd) / 0.55, 0.0)).astype(np.float32)
    for L in range(1, NL - 1):
        for O_ in (L - 1, L + 1):
            if 0 < O_ < NL - 1 and dist[O_] is not None: dd = dist[O_]; extra[L] += np.where(dd < 0.15, 40.0, np.where(dd < 0.5, 6.0, 0.0)).astype(np.float32)
    extra *= np.float32(scale)
    for n in vict: W.netpen[n] = extra
    log("quiet price x%.2f for %d quiet nets near %d switching nets" % (scale, len(vict), len(agg_n)))
    return len(vict)

def retree(W, opt, log=print, gain=0.92, max_s=900):
    """--retree: the board is routed; draw each net with three or more loose routes again as one tree. Routes pile
    up over the passes (a branch laid before its trunk, a detour round a route that has since moved), so a net can
    hold doubled runs and needless vias. All loose routes of the net are pulled and it is joined again, smallest
    piece first, on the board as it stands. The new tree is kept when it is as whole as before, cuts no pour in two,
    pays no more under the sheet prices and its shape (mm + 1.5 per via + 0.3 per segment) is under `gain` of the
    old one; otherwise the old routes go back exactly."""
    t0 = time.time(); by = {}
    for rid, rec in W.dyn.items():
        if not rec["meta"].get("pin") and W.netname[rec["net"]] not in er.SOFTNETS: by.setdefault(rec["net"], []).append(rid)
    def steps(recs):                  # short pieces between two bends: what a staircase or a jog is made of
        k = 0
        for r in recs:
            tr = [it for it in r["items"] if it[0] == "T"]
            for a, b, c in zip(tr, tr[1:], tr[2:]):
                if a[1] == b[1] == c[1] and math.hypot(b[4] - b[2], b[5] - b[3]) < er.STAIR_RUN * er.G: k += 1
        return k
    def shape(recs):
        mm = sum(math.hypot(it[4] - it[2], it[5] - it[3]) for r in recs for it in r["items"] if it[0] == "T")
        return mm + 1.5 * sum(1 for r in recs for it in r["items"] if it[0] == "V") + 0.3 * sum(1 for r in recs for it in r["items"] if it[0] == "T") + 1.0 * steps(recs)
    pads_of = {}
    for q in W.D["pads"]:
        if q.get("_n") is not None: pads_of.setdefault(q["_n"], []).append(q)
    def badx(recs):                   # bad pad exits (padexit.py) of these routes
        if not recs or er.EXIT <= 0: return 0
        return sum(1 for q in recs and pads_of.get(recs[0]["net"], ()) if q.get("size") and max(q["drill"]) == 0 for r in recs for it in r["items"]
                   if it[0] == "T" and er.LAYERS[it[1]] in q["shapes"] for j in (padexit.judge(dict(x=q["x"], y=q["y"], w=q["size"][0], h=q["size"][1], rot=q["rot"], shape=q["shape"]), (it[2], it[3]), (it[4], it[5]), it[6]),) if j and j[0])
    hotpay = lambda recs: sum(route_price(W, r, hot_only=True) for r in recs) if W.allpen is not None else 0.0
    cand = sorted(((shape([W.dyn[r] for r in rids]), n) for n, rids in by.items() if len(rids) >= 3 or steps([W.dyn[r] for r in rids]) >= 2 or badx([W.dyn[r] for r in rids]) or hotpay([W.dyn[r] for r in rids]) > 20), reverse=True)
    h0 = sum(hotpay([W.dyn[r] for r in rids]) for rids in by.values())
    bx0 = sum(badx([W.dyn[r] for r in rids]) for rids in by.values())
    st0 = sum(steps([W.dyn[r] for r in rids]) for rids in by.values())
    pk = {m: W.pieces(m)[2] for m in sorted(set(int(v) for v in np.unique(W.znet) if v >= 0) | set(W.soft_ids)) if W.net_window(m) is not None}
    done = kept = 0; s0 = s1 = 0.0
    for sh0, n in cand:
        if time.time() - t0 > max_s: break
        rids = [r for r in by[n] if r in W.dyn]; k0 = W.pieces(n)[2]; p0 = sum(route_price(W, W.dyn[r]) for r in rids)
        old = [W.dyn[r] for r in rids]
        snap = W.snapshot(); W.rip(rids); done += 1
        ok = join(W, n, opt, upto=k0) and whole_after(W, snap, pk, opt)
        new = [r2 for r, r2 in W.dyn.items() if r not in snap] if ok else []
        mm = lambda recs: sum(math.hypot(it[4] - it[2], it[5] - it[3]) for r in recs for it in r["items"] if it[0] == "T")
        vias = lambda recs: sum(1 for r in recs for it in r["items"] if it[0] == "V")
        better = ok and (shape(new) < gain * sh0 or (steps(new) < steps(old) and mm(new) <= 1.08 * mm(old) + 0.3 and vias(new) <= vias(old))   # fewer steps for a little length counts too
                         or (badx(new) < badx(old) and steps(new) <= steps(old) + 1 and mm(new) <= 1.1 * mm(old) + 0.6 and vias(new) <= vias(old))      # a straighter way out of a pad
                         or (hotpay(old) > 20 and hotpay(new) < 0.7 * hotpay(old) and mm(new) <= 1.5 * mm(old) + 2.0))   # out of a hot loop's area
        better = better and badx(new) <= badx(old)
        take = better and W.pieces(n)[2] <= k0 and sum(route_price(W, r2) for r2 in new) <= p0 + 5.0
        if os.environ.get("EROUTE_DEBUG"): log("  retree %-28s shape %6.1f -> %s%s" % (W.netname[n], sh0, "%6.1f" % shape(new) if ok else "no path", "" if take else " (old routes back)"))
        if take: kept += 1; s0 += sh0; s1 += shape(new)
        else: W.restore(snap)
    st1 = sum(steps([rec]) for rec in W.dyn.values() if not rec["meta"].get("pin") and W.netname[rec["net"]] not in er.SOFTNETS)
    log("retree: %d nets with stair steps, bad pad exits or 3 or more routes drawn again, %d kept (shape %.0f -> %.0f), stair steps %d -> %d, bad pad exits %d -> %d, paid in hot-loop areas %.0f -> %.0f, %.0f s" % (done, kept, s0, s1, st0, st1, bx0, sum(badx([rec]) for rec in W.dyn.values() if not rec["meta"].get("pin") and W.netname[rec["net"]] not in er.SOFTNETS), h0, sum(hotpay([rec]) for rec in W.dyn.values() if not rec["meta"].get("pin") and W.netname[rec["net"]] not in er.SOFTNETS), time.time() - t0))
    return kept

def improve(W, opt, log=print, floor=40.0, gain=0.8, max_s=900):
    """--improve: the board is routed; win back loss without opening anything. Every loose route that pays more than
    `floor` under the sheet prices is pulled, dearest first, and laid again with the prices on. The new route is kept
    when it pays under `gain` of the old one; otherwise, or when there is no path, the old route goes back exactly as
    it was. A net is never left more open than it was."""
    t0 = time.time(); cand = sorted(((route_price(W, rec), rid) for rid, rec in W.dyn.items() if not rec["meta"].get("pin") and W.netname[rec["net"]] not in er.SOFTNETS), reverse=True)
    cand = [(p, r) for p, r in cand if p >= floor]
    before = sum(p for p, r in cand); after = 0.0; done = kept = 0
    pk = {m: W.pieces(m)[2] for m in sorted(set(int(v) for v in np.unique(W.znet) if v >= 0) | set(W.soft_ids)) if W.net_window(m) is not None}   # pieces of every net with a pour, as the board stands
    for p0, rid in cand:
        if time.time() - t0 > max_s: after += p0; continue
        if rid not in W.dyn: continue
        rec = W.dyn[rid]; n = rec["net"]; k0 = W.pieces(n)[2]
        snap = W.snapshot(); W.rip([rid]); done += 1
        win, lab, k1, cu, thr = W.pieces(n)
        if k1 <= k0:                 # the net looks as whole without it. It goes back all the same: where the grid
            W.restore(snap); after += p0; continue     # sees two pieces of copper touch that KiCad does not join, this route is the only real link (leftovers are etidy's work)
        ok = join(W, n, opt, upto=k0)
        ok = ok and whole_after(W, snap, pk, opt)     # no pour cut in two (a plane sheet is joined again; the join is part of the price)
        p1 = sum(route_price(W, r2) for r, r2 in W.dyn.items() if r not in snap) if ok else None
        take = ok and W.pieces(n)[2] <= k0 and p1 < gain * p0
        if os.environ.get("EROUTE_DEBUG"): log("  improve %-28s paid %6.0f, new %s%s pieces %d->%d->%d" % (W.netname[n], p0, "%6.0f" % p1 if ok else "no path or a pour cut", "" if take else " (old route back)", k0, k1, W.pieces(n)[2]))
        if take: kept += 1; after += p1
        else: W.restore(snap); after += p0
    log("improve: %d routes paid over %.0f (sum %.0f); %d laid again, %d kept, sum now %.0f, %.0f s" % (len(cand), floor, before, done, kept, after, time.time() - t0))
    return kept

def quiet(W, opt, agg_rx, quiet_rx, fills=None, log=print, gain=0.8, max_s=600):
    """--quiet=AGGRESSORS;;QUIET (two regular expressions on net names): the board is routed; move the quiet nets away
    from switching copper without opening anything. Every cell near copper of an aggressor net gets a price: on the
    same layer 25 within 0.65 mm falling to 0 at 1.2 mm, and 40 straight over or under it on the neighbour signal
    layer (6 within 0.5 mm). The loose routes of each quiet net, dearest net first, are pulled and laid again under
    that price (the sheet prices stay on). When the new path is still dear, loose routes of other nets that block a
    much quieter path are pulled and joined again behind it (never pinned copper, plane nets, supply or aggressor
    nets). A net keeps its new routes only when they pay under `gain` of the old ones and every net touched is as
    whole as before; otherwise everything goes back. (Grew out of a pass the stronger bench model wrote for itself.)"""
    import re
    from PIL import Image, ImageDraw
    from scipy import ndimage
    G, NL = er.G, er.NL; t0 = time.time()
    A = re.compile(agg_rx); Q = re.compile(quiet_rx)
    agg_n = {n for n, nm in W.netname.items() if A.search(nm)}
    vict = [n for n, nm in W.netname.items() if Q.search(nm) and n not in agg_n and nm not in er.SOFTNETS and W.net_window(n) is not None]
    if not agg_n or not vict: log("quiet: no aggressor or no quiet net matches"); return 0
    cx = lambda x: (x - W.X0) / G; cy = lambda y: (y - W.Y0) / G
    ims = [Image.new("1", (W.NX, W.NY), 0) for _ in range(NL)]; dr = [ImageDraw.Draw(im) for im in ims]
    def poly(L, ring): dr[L].polygon([(cx(x), cy(y)) for x, y in ring], fill=1)
    def seg(L, ax, ay, bx, by, w):
        r = max(1, int(round(w / G))); dr[L].line([(cx(ax), cy(ay)), (cx(bx), cy(by))], fill=1, width=r)
        for x, y in ((ax, ay), (bx, by)): dr[L].ellipse([cx(x) - r / 2, cy(y) - r / 2, cx(x) + r / 2, cy(y) + r / 2], fill=1)
    def via(x, y, s):
        for L in range(NL): dr[L].ellipse([cx(x) - s / 2 / G, cy(y) - s / 2 / G, cx(x) + s / 2 / G, cy(y) + s / 2 / G], fill=1)
    names = {W.netname[n] for n in agg_n}
    for q in W.D["pads"]:
        if q.get("net") in names:
            for ln, shapes in q["shapes"].items():
                if ln in er.LAYERS:
                    for sh in shapes: poly(er.LAYERS.index(ln), sh["ring"])
    for z in (fills or W.D)["zones"]:
        if z["net"] in names:
            for f in z["fill"]: poly(er.LAYERS.index(z["layer"]), f["ring"])
    for tr in W.D["tracks"]:
        if tr["net"] in names: seg(er.LAYERS.index(tr["layer"]), *tr["a"], *tr["b"], tr["w"])
    for v in W.D["vias"]:
        if v["net"] in names: via(v["x"], v["y"], v["size"])
    for rec in W.dyn.values():
        if rec["net"] in agg_n:
            for it in rec["items"]:
                if it[0] == "T": seg(it[1], it[2], it[3], it[4], it[5], it[6])
                else: via(it[2], it[3], it[4])
    agg = np.stack([np.array(im, dtype=bool) for im in ims])
    dist = np.stack([ndimage.distance_transform_edt(~agg[L]) * G if agg[L].any() else np.full(agg[L].shape, 99.0) for L in range(NL)])
    extra = np.zeros((NL, W.NY, W.NX), np.float32); sig = [L for L in opt["layers"]]
    for L in sig:
        dd = dist[L]; extra[L] += np.where(dd < 0.65, 25.0, np.where(dd < 1.2, 8.0 * (1.2 - dd) / 0.55, 0.0)).astype(np.float32)
    inner = [L for L in sig if 0 < L < NL - 1]
    for L in inner:
        for O in inner:
            if O != L and abs(O - L) == 1:
                dd = dist[O]; extra[L] += np.where(dd < 0.15, 40.0, np.where(dd < 0.5, 6.0, 0.0)).astype(np.float32)
    def price(items):
        s = 0.0
        for it in items:
            if it[0] != "T": continue
            k = max(1, int(math.hypot(it[4] - it[2], it[5] - it[3]) / G))
            for i in range(k + 1):
                c = W.cell(it[2] + (it[4] - it[2]) * i / k, it[3] + (it[5] - it[3]) * i / k)
                s += float(extra[it[1], min(max(c[1], 0), W.NY - 1), min(max(c[0], 0), W.NX - 1)])
        return s
    vset = set(vict)
    vprice = lambda nets: sum(price(rec["items"]) for rec in W.dyn.values() if rec["net"] in nets and rec["net"] in vset)
    def lay(m, upto=1):
        ex = extra if m in vset else None
        while True:
            win, lab, k, cu, thr = W.pieces(m)
            if k <= max(upto, 1): return True
            sizes = np.bincount(lab.ravel(), minlength=k + 1); order = [int(i) for i in np.argsort(sizes) if i > 0 and sizes[i] > 0]
            for sp in order[:max(1, k - 1)]:
                res = W.connect(m, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win, extra_pen=ex)
                if res and res.get("items"): W.add_route(m, res["items"], dict(t=time.time(), quiet=m in vset)); break
            else: return False
    loose = lambda n: [r for r, rec in W.dyn.items() if rec["net"] == n and not rec["meta"].get("pin")]
    order = sorted(vict, key=lambda n: -sum(price(W.dyn[r]["items"]) for r in loose(n)))
    pk = {m: W.pieces(m)[2] for m in sorted(set(int(v) for v in np.unique(W.znet) if v >= 0) | set(W.soft_ids)) if W.net_window(m) is not None}
    done = 0; before = after = 0.0
    for n in order:
        rids = loose(n); p0 = sum(price(W.dyn[r]["items"]) for r in rids)
        if p0 < 40 or not rids: continue
        before += p0
        if time.time() - t0 > max_s: after += p0; continue
        k0 = W.pieces(n)[2]; snap = W.snapshot(); t1 = time.time(); W.rip(rids); ok = True; moved = set()
        while True:
            win, lab, k, cu, thr = W.pieces(n)
            if k <= k0: break
            sizes = np.bincount(lab.ravel(), minlength=k + 1); cand = [int(i) for i in np.argsort(sizes) if i > 0 and sizes[i] > 0][:max(1, k - 1)]
            res = None
            for sp in cand:
                res = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win, extra_pen=extra)
                if res and res.get("items"): break
            pc = price(res["items"]) if res and res.get("items") else None
            took = False
            if pc is None or pc > 150:           # still dear: is there a much quieter path through other loose routes?
                for sp in cand:
                    rg = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win, ghost=True, extra_pen=extra)
                    bl = (rg or {}).get("blockers") or []
                    if not bl or any(W.dyn[b]["meta"].get("pin") or W.dyn[b]["net"] in agg_n or W.dyn[b]["net"] in W.soft_ids
                                     or any(c in W.cls.get(W.dyn[b]["net"], "") for c in ("Power", "GND")) for b in bl): continue
                    s2 = W.snapshot(); nets = sorted({W.dyn[b]["net"] for b in bl}); pv0 = vprice(nets); kk = {m: W.pieces(m)[2] for m in nets}; W.rip(bl)
                    r2 = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win, extra_pen=extra)
                    if r2 and r2.get("items") and (pc is None or price(r2["items"]) < 0.6 * pc):
                        W.add_route(n, r2["items"], dict(t=time.time(), quiet=True))
                        if all(lay(m, kk[m]) for m in nets) and vprice(nets) - pv0 < 0.5 * ((pc if pc is not None else 1e9) - price(r2["items"])):
                            took = True; moved |= {W.netname[m] for m in nets}; break
                    W.restore(s2)
            if took: continue
            if not (res and res.get("items")): ok = False; break
            W.add_route(n, res["items"], dict(t=time.time(), quiet=True))
        ok = ok and whole_after(W, snap, pk, opt)
        p1 = sum(price(W.dyn[r]["items"]) for r in W.dyn if r not in snap and W.dyn[r]["net"] == n) if ok else None
        if ok and p1 < gain * p0:
            done += 1; after += p1
            log("  quiet %s: laid again, price %.0f -> %.0f, %.0f s%s" % (W.netname[n], p0, p1, time.time() - t1, "; moved for it: " + " ".join(sorted(moved)) if moved else ""))
        else:
            W.restore(snap); after += p0
            log("  quiet %s: stays (price %.0f, new %s)" % (W.netname[n], p0, "no path" if p1 is None else "%.0f" % p1))
    log("quiet: %d quiet nets near %d switching nets; %d laid again, price sum %.0f -> %.0f, %.0f s" % (len(vict), len(agg_n), done, before, after, time.time() - t0))
    return done

def save_routes(W, path):
    J = {"routes": [dict(net=W.netname[rec["net"]], items=[list(it) for it in rec["items"]], meta=rec["meta"]) for rid, rec in sorted(W.dyn.items())]}
    # pour voids: no pour may touch a Kelvin tap's vias (the tap would sense the pour there instead of the shunt pad)
    V = {(v["x"], v["y"]): v for v in W.voids}
    for rec in W.dyn.values():
        if rec["meta"].get("tap"):
            for it in rec["items"]:
                if it[0] == "V": V.setdefault((it[2], it[3]), dict(x=it[2], y=it[3], r=0.52))
    J["voids"] = list(V.values())
    if W.dropped:                    # planner vias taken out for an escape (trim_for_escapes): eapply.py removes them
        J["drop_vias"] = [list(d) for d in W.dropped]
    if W.dropped_t:                  # planner stubs that ended on nothing, taken out for an escape
        J["drop_tracks"] = [list(d) for d in W.dropped_t]
    if W.resv:                       # escape reservations: the next pass keeps them (reserve_escapes)
        J["escapes"] = [dict(net=W.netname[m], items=[list(it) for it in its]) for m, its in sorted(W.resv.items())]
    json.dump(J, open(path, "w"))

def net_span(W, n):
    xs, ys = [], []
    for it in W.net_items.get(n, []):
        if it[0] == "P": xs += [it[2].mean()]; ys += [it[3].mean()]
    if len(xs) < 2: return 0.0
    return (max(xs) - min(xs)) + (max(ys) - min(ys))

def route_net(W, n, opt, stats, log):
    """Join all pieces of net n. Returns (ok, ripped net ids)."""
    ripped = []
    tried_fail = 0
    while True:
        win, lab, k, cu, thr = W.pieces(n)
        if k < 2: return True, ripped
        sizes = np.bincount(lab.ravel(), minlength=k + 1); order = [int(i) for i in np.argsort(sizes) if i > 0 and sizes[i] > 0]
        done = False
        for sp in order[:max(1, k - 1)]:
            res = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win)
            if res and res.get("items"):
                W.add_route(n, res["items"], dict(t=time.time())); stats["routed"] += 1; done = True; break
        if done: continue
        # no clean path from any piece: look for the cheapest crossing of other routes
        best = None
        if stats["rips"] < opt["rips"]:
            for sp in order[:max(1, k - 1)]:
                res = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win, ghost=True)
                if res and res.get("blockers"):
                    bl = res["blockers"]
                    if any(W.dyn[b]["meta"].get("pin") or stats["ripcount"].get(W.dyn[b]["net"], 0) >= opt["maxrip"] for b in bl): continue
                    if best is None or len(bl) < len(best[1]): best = (sp, bl)
        if best is None:
            return False, ripped
        sp, bl = best
        nets = sorted({W.dyn[b]["net"] for b in bl})
        for m in nets: stats["ripcount"][m] = stats["ripcount"].get(m, 0) + 1
        W.rip(bl); stats["rips"] += len(bl); ripped += nets
        res = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win)
        if res and res.get("items"):
            W.add_route(n, res["items"], dict(t=time.time())); stats["routed"] += 1
        else:
            tried_fail += 1
            if tried_fail > 3: return False, ripped

def join(W, n, opt, upto=1):
    """Join the pieces of net n without touching other routes. True when it is one piece (or `upto` pieces)."""
    while True:
        win, lab, k, cu, thr = W.pieces(n)
        if k <= max(upto, 1): return True
        sizes = np.bincount(lab.ravel(), minlength=k + 1); order = [int(i) for i in np.argsort(sizes) if i > 0 and sizes[i] > 0]
        for sp in order[:max(1, k - 1)]:
            res = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win)
            if res and res.get("items"):
                W.add_route(n, res["items"], dict(t=time.time())); break
        else:
            return False

def swap(W, n, opt, depth=0, locked=frozenset(), log=print):
    """Net n cannot be finished. Pull the routes in its way, route n, route them again; keep the result only when
    every net involved ends up whole (otherwise everything is put back). Tries a few different crossings."""
    win, lab, k, cu, thr = W.pieces(n)
    if k < 2: return True
    sizes = np.bincount(lab.ravel(), minlength=k + 1); order = [int(i) for i in np.argsort(sizes) if i > 0 and sizes[i] > 0]
    seen = set(); opts = []
    for sp in order[:3]:
        extra = None
        for alt in range(opt.get("alts", 2)):
            res = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win, ghost=True, extra_pen=extra)
            if not res or not res.get("blockers"): break
            bl = frozenset(res["blockers"])
            if any(W.dyn[b]["net"] in locked or W.dyn[b]["meta"].get("pin") for b in bl): bl = None
            elif bl not in seen: seen.add(bl); opts.append(bl)
            # next alternative: make this crossing dear
            if extra is None: extra = np.zeros((er.NL, W.NY, W.NX), np.float32)
            for (L, cy, cx) in res["cells"]: extra[L, max(cy - 3, 0):cy + 4, max(cx - 3, 0):cx + 4] += 15.0
    opts.sort(key=len)
    for bl in opts:
        if any(b not in W.dyn for b in bl): continue
        snap = W.snapshot(); nets = sorted({W.dyn[b]["net"] for b in bl})
        W.rip(bl)
        ok = join(W, n, opt)
        if ok:
            for m in nets:
                if join(W, m, opt): continue
                if depth < opt.get("depth", 1) and swap(W, m, opt, depth + 1, locked | {n}, log): continue
                ok = False; break
        if ok and W.pieces(n)[2] < 2:
            return True
        W.restore(snap)
    return False

def knot(W, n, opt, log=print, grow=1.5, maxnets=4, maxperm=60):
    """Net n is still open after rip-up and swap. Pull every loose route in the box round its unconnected pads that
    belongs to n or to a net with a pad in that box (the local nets), then lay those nets again in every order
    (n first), until one order closes them all. If none does, keep the best order when it leaves fewer connections
    open than before, else put everything back. Returns the nets left open (empty list = all closed), or None."""
    import itertools
    win, lab, k, cu, thr = W.pieces(n)
    if k < 2: return []
    x0, y0, x1, y1 = win
    sizes = np.bincount(lab.ravel(), minlength=k + 1); sizes[0] = 0; big = int(np.argmax(sizes))
    small = [p for p in range(1, k + 1) if p != big]
    c = np.argwhere(np.isin(lab, small))
    if len(c) == 0: return None
    if (c[:, 1].max() - c[:, 1].min() + c[:, 2].max() - c[:, 2].min()) * er.G > 12.0:
        c = np.argwhere(lab == min(small, key=lambda p: sizes[p]))
    bx0, by0 = W.xy(int(c[:, 2].min()) + x0, int(c[:, 1].min()) + y0); bx1, by1 = W.xy(int(c[:, 2].max()) + x0, int(c[:, 1].max()) + y0)
    # the box also holds the cheapest way across (through loose routes) from the smallest piece to the rest
    res = W.connect(n, src_piece=min(small, key=lambda p: sizes[p]), w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win, ghost=True)
    if res and res.get("cells"):
        for (L, cy, cx) in res["cells"]:
            x, y = W.xy(cx, cy); bx0 = min(bx0, x); bx1 = max(bx1, x); by0 = min(by0, y); by1 = max(by1, y)
    bx0 -= grow; by0 -= grow; bx1 += grow; by1 += grow
    inbox = lambda x, y: bx0 <= x <= bx1 and by0 <= y <= by1
    def touches(items):
        return any((inbox(it[2], it[3]) or (it[0] == "T" and inbox(it[4], it[5]))) for it in items)
    cand = {}
    for rid, rec in W.dyn.items():
        if not rec["meta"].get("pin") and touches(rec["items"]): cand.setdefault(rec["net"], []).append(rid)
    npad = {}
    for m in cand:
        npad[m] = sum(1 for it in W.net_items.get(m, []) if it[0] == "P" and inbox(float(it[2].mean()), float(it[3].mean())))
    local = sorted([m for m in cand if m != n and npad[m] > 0 and m not in W.soft_ids], key=lambda m: -npad[m])[:maxnets]
    nets = [n] + local
    before = sum(W.pieces(m)[2] - 1 for m in nets)
    if opt.get("verbose"): log("  knot %s box %.1f,%.1f,%.1f,%.1f nets %s open %d" % (W.netname[n], bx0, by0, bx1, by1, [W.netname[m].split("/")[-1] for m in nets], before))
    snap0 = W.snapshot()
    W.rip([r for m in nets for r in cand.get(m, [])])
    snap1 = W.snapshot()
    best = None
    perms = list(itertools.permutations(nets))
    if len(perms) > maxperm:
        import random
        random.Random(1).shuffle(perms); perms = perms[:maxperm]
    t0 = time.time()
    for perm in perms:
        if time.time() - t0 > opt.get("knot_s", 60): break
        left = []
        for m in perm:
            if not join(W, m, opt): left.append(m)
        if not left:
            log("  knot at %s closed: order %s" % (W.netname[n], ", ".join(W.netname[m].split("/")[-1] for m in perm)))
            return []
        op = sum(W.pieces(m)[2] - 1 for m in nets)
        if opt.get("verbose"): log("    order %s: open %d (%s)" % ([W.netname[m].split("/")[-1] for m in perm], op, [W.netname[m].split("/")[-1] for m in left]))
        if best is None or op < best[0]: best = (op, perm, left)
        W.restore(snap1)
    if best and best[0] < before:
        for m in best[1]: join(W, m, opt)
        log("  knot at %s: %d of %d connections still open (%s)" % (W.netname[n], best[0], before, ", ".join(W.netname[m].split("/")[-1] for m in best[2])))
        return list(best[2])
    W.restore(snap0)
    return None

# power pass widths: EROUTE_POWER_W="amps:width,..." (a piece carrying up to <amps> gets <width> mm; the last entry
# also serves every larger current), default 0.4 mm to 1 A, 0.8 mm to 2 A, 1.2 mm above. EROUTE_POWER_LCOST: price
# per cell per layer for these joins (default er.JOIN_LCOST: outer layers 1.0, inner routing layers 2.2), e.g.
# "3,9,6,9,6,1" keeps wide joins off a component side where they would wall in signal pins.
POWER_W = sorted((float(a), float(b)) for a, b in (v.split(":") for v in (os.environ.get("EROUTE_POWER_W") or "1:0.4,2:0.8,1e9:1.2").split(",")))
POWER_LCOST = tuple(float(v) for v in os.environ["EROUTE_POWER_LCOST"].split(",")) if os.environ.get("EROUTE_POWER_LCOST") else None


def power_pass(W, terms, opt, log=print):
    """Power paths the copper plan left open: join the pieces that hold current-carrying pads (terms.json from go.sh:
    the scorecard's terminals) with wide tracks, widest first, before any signal. These routes are pinned."""
    pads = {}
    for p in W.D["pads"]:
        ls = [er.LAYERS.index(l) for l in p["shapes"]] or [0]
        pads[(p["ref"], p["num"])] = (ls, p["x"], p["y"])
    done = 0; failed = []
    order = sorted(terms.items(), key=lambda kv: -max([g["current_a"] for g in kv[1]] or [0]))
    for net, T in order:
        n = W.netid.get(net)
        if n is None or W.net_window(n) is None: continue
        bad = set()
        while True:
            win, lab, k, cu, thr = W.pieces(n)
            if k < 2: break
            x0, y0, x1, y1 = win; cur = {}; ser = set()
            for g in T:
                for num in g["pads"]:
                    if (g["ref"], num) not in pads: continue
                    ls, px, py = pads[(g["ref"], num)]; cx, cy = W.cell(px, py)
                    for L in ls:
                        pc = int(lab[L, cy - y0, cx - x0])
                        if pc:
                            cur[pc] = max(cur.get(pc, 0.0), g["current_a"])
                            if g["kind"] == "series": ser.add(pc)
                            break
            if len(cur) < 2: break
            sizes = np.bincount(lab.ravel(), minlength=k + 1)
            cand = sorted([p for p in cur if p not in bad and p != max(cur, key=lambda q: sizes[q])], key=lambda p: (-cur[p], sizes[p]))
            # pieces are renumbered after every route, so 'bad' holds piece sizes instead of labels
            cand = [p for p in cand if (int(sizes[p]), round(cur[p], 2)) not in bad]
            if not cand: break
            sp = cand[0]; I = cur[sp]
            w = next((ww for amax, ww in POWER_W if I <= amax), POWER_W[-1][1])
            res = None
            for neck in ([0.25] if w <= 0.4 else ([0.6] if w > 1.2 else []) + [0.4, 0.25, 0.2]):
                res = W.connect(n, src_piece=sp, w=w, neck=neck, layers=opt["layers"], win=win, only_target=[p for p in cur if p != sp],
                                lcost=POWER_LCOST or er.JOIN_LCOST, via_cost=120.0, narrow_pen=4.0, pref=(0,) * er.NL)
                if res and res.get("items"): break
            ln = sum(math.hypot(it[4] - it[2], it[5] - it[3]) for it in res["items"] if it[0] == "T") if res and res.get("items") else 0
            if sp not in ser and ln > 4.0:
                bad.add((int(sizes[sp]), round(I, 2))); log("  power %s: a capacitor %.1f mm from its net's copper is left to the signal pass" % (net, ln)); continue
            if res and res.get("items"):
                W.add_route(n, res["items"], dict(pin=True, power=I, ends=cell_ends(W, res))); done += 1
                log("  power %s: %.1f A piece joined, %.1f mm, %d vias, widths %s" % (net, I, ln, sum(1 for it in res["items"] if it[0] == "V"), sorted({it[6] for it in res["items"] if it[0] == "T"})))
            else:
                bad.add((int(sizes[sp]), round(I, 2))); failed.append((net, I)); log("  power %s: NO PATH for a %.1f A piece" % (net, I))
    return done, failed

def tap_pass(W, path, opt, log=print):
    """Kelvin taps (place/taps.txt): 'NET x,y REF.PAD [layers]' = a thin track of NET from pad REF.PAD to the tap via at
    x, y (a hand via at the inner edge of the shunt pad), arriving on an inner layer (default: the last inner routing
    layer, er.TAP_LAYERS, In3 on a 6-layer board with In1/In4 planes; B.Cu on a 2-layer board; '2,3' or 'In2,In3'
    names the layers)
    and keeping the clearance from every other piece of NET's copper. Pinned."""
    ok = bad = 0; sh = [0.0, 0.0]
    def xy(s): v = s.split(","); return round(float(v[0]) + sh[0], 4), round(float(v[1]) + sh[1], 4)
    spaced = sorted([x for x in W.netid if " " in x], key=len, reverse=True)
    def words(line):                 # a full net name with spaces in it (quoted or not) stays one word
        line = line.split("#")[0]; held = {}
        for x in spaced:
            for q in ('"%s"' % x, "'%s'" % x, x):
                if q in line: k = "\x00%d\x00" % len(held); held[k] = x; line = line.replace(q, k)
        return [held.get(w, w.strip("\"'")) for w in line.split()]
    for line in open(path):          # 'void x,y [r]': keep every pour away from a hand via of a tap at x, y
        a = words(line)
        if a and a[0] == "shift": sh[0], sh[1] = float(a[1]), float(a[2])
        if a and a[0] == "void":
            vx, vy = xy(a[1])
            W.voids.append(dict(x=vx, y=vy, r=float(a[2]) if len(a) > 2 else 0.52, hand=True))
    sh[0] = sh[1] = 0.0
    for line in open(path):
        a = words(line)
        if a and a[0] == "shift": sh[0], sh[1] = float(a[1]), float(a[2]); continue   # 'shift dx dy': add to every x,y below ('shift 0 0' ends it)
        if not a or a[0] == "void": continue
        join = a[0] == "join"
        if join: a = a[1:]
        nm = a[0]
        if "@" in nm: nm = os.environ.get("NET_AT_FMT", "%s/%s") % (nm.split("@")[1], nm.split("@")[0])
        m = [x for x in W.netid if x == nm or x.endswith("/" + nm)]
        if len(m) != 1: log("  tap: net %s matches %s" % (a[0], m)); bad += 1; continue
        n = W.netid[m[0]]; tx, ty = xy(a[1])
        if join:
            # 'join NET x,y LAYERS W': the piece of NET that has copper at x, y is joined to the rest of the net on the
            # given layers only (5 = B.Cu), at width W; pinned. For a power pin that must leave on one layer.
            ls = er.layer_list(a[2]); wj = float(a[3])
            win, lab, k, cu, thr = W.pieces(n); x0, y0, x1, y1 = win; cx, cy = W.cell(tx, ty)
            sp = max(int(lab[L, cy - y0, cx - x0]) for L in range(er.NL))
            res = None
            if k < 2: log("  join %s at %s: already one piece" % (a[0], a[1])); ok += 1; continue
            for neck in (min(wj, 0.4), 0.25):
                res = W.connect(n, src_piece=sp, w=wj, neck=neck, layers=ls, win=win, narrow_pen=4.0, pref=(0,) * er.NL, lcost=(1.0,) * er.NL) if sp and k > 1 else None
                if res and res.get("items"): break
            if res and res.get("items"):
                W.add_route(n, res["items"], dict(pin=True, join=a[1], jl=list(ls), jw=wj, ends=cell_ends(W, res))); ok += 1
                log("  join %s at %s: %.1f mm, widths %s" % (a[0], a[1], sum(math.hypot(it[4] - it[2], it[5] - it[3]) for it in res["items"] if it[0] == "T"), sorted({it[6] for it in res["items"] if it[0] == "T"})))
            else: bad += 1; log("  join %s at %s: NO PATH" % (a[0], a[1]))
            continue
        ref, num = a[2].split(".")
        tl = er.layer_list(a[3]) if len(a) > 3 else er.TAP_LAYERS
        p = [q for q in W.D["pads"] if q["ref"] == ref and q["num"] == num]
        if not p: log("  tap: no pad %s" % a[2]); bad += 1; continue
        win, lab, k, cu, thr = W.pieces(n); x0, y0, x1, y1 = win
        cx, cy = W.cell(p[0]["x"], p[0]["y"]); L = er.LAYERS.index(list(p[0]["shapes"])[0])
        sp = int(lab[L, cy - y0, cx - x0])
        res = W.connect(n, src_piece=sp, w=0.15, neck=0.15, layers=opt["layers"], win=win, tap=(tx, ty, tl), via_cost=40.0) if sp else None
        if res and res.get("items"):
            W.add_route(n, res["items"], dict(pin=True, tap=a[2])); ok += 1
            W.voids += [dict(x=it[2], y=it[3], r=0.52) for it in res["items"] if it[0] == "V"]
            log("  tap %s %s: %.1f mm, %d vias" % (a[0], a[2], sum(math.hypot(it[4] - it[2], it[5] - it[3]) for it in res["items"] if it[0] == "T"), sum(1 for it in res["items"] if it[0] == "V")))
        else: bad += 1; log("  tap %s %s: NO PATH" % (a[0], a[2]))
    return ok, bad

def alone_check(W, nets, opt, log=print):
    """Each net on its own against the board as it stands (power copper, taps and joins, no other signal): a net with
    no path here cannot be routed at all, whatever the order. For each such net, lift the taps and joins one at a
    time to name the one that shuts it in; a net still shut in with all of them lifted is shut in by parts or power
    copper. Leaves the board as it found it. Returns [(net id, pieces left, what shuts it in)]."""
    st = dict(routed=0, rips=0, ripcount={}); o = dict(opt, rips=0); quiet = lambda s: None
    def free(n):
        snap = W.snapshot(); ok, _ = route_net(W, n, o, st, quiet); W.restore(snap); return ok
    bad = []
    for n in nets:
        if free(n): continue
        k = W.pieces(n)[2]; pins = [r for r, rec in W.dyn.items() if rec["meta"].get("pin") and (rec["meta"].get("join") or rec["meta"].get("tap"))]
        why = []
        for r in pins:
            rec = W.dyn[r]; snap = W.snapshot(); W.rip([r]); ok = free(n); W.restore(snap)
            if ok: why.append("%s %s %s" % ("join" if rec["meta"].get("join") else "tap", W.netname[rec["net"]].split("/")[-1], rec["meta"].get("join") or rec["meta"].get("tap")))
        if not why and pins:
            snap = W.snapshot(); W.rip(pins); ok = free(n); W.restore(snap)
            why = ["several taps / joins together"] if ok else []
        bad.append((n, k, why))
    return bad

def cell_ends(W, res):
    """The two ends of a laid connection, [[layer, x, y], [layer, x, y]]: the first and last cell of its search."""
    c = res.get("cells") or []
    if not c: return None
    return [[int(c[0][0])] + list(W.xy(c[0][2], c[0][1])), [int(c[-1][0])] + list(W.xy(c[-1][2], c[-1][1]))]

def route_ends(W, rec):
    """The ends of a pinned route: meta 'ends', else the track ends that no other track or via of it meets."""
    e = rec["meta"].get("ends")
    if e: return [tuple(v) for v in e]
    cnt = {}; vias = {(round(it[2], 3), round(it[3], 3)) for it in rec["items"] if it[0] == "V"}
    for it in rec["items"]:
        if it[0] == "T":
            for q in ((it[2], it[3]), (it[4], it[5])):
                k = (it[1], round(q[0], 3), round(q[1], 3)); cnt[k] = cnt.get(k, 0) + 1
    ends = [k for k, v in cnt.items() if v == 1 and (k[1], k[2]) not in vias]
    if len(ends) >= 2: return [ends[0], ends[-1]]
    pts = [(it[1], it[2], it[3]) for it in rec["items"] if it[0] == "T"] + [(it[1], it[4], it[5]) for it in rec["items"] if it[0] == "T"]
    pts += [(-1, it[2], it[3]) for it in rec["items"] if it[0] == "V"]
    return [pts[0], pts[-1]] if len(pts) >= 2 else None

def label_at(W, win, lab, L, x, y, r=3):
    """Piece label of the copper at (x, y) on layer L (-1: any layer), looking up to r cells round it; 0 none."""
    x0, y0 = win[0], win[1]; cx, cy = W.cell(x, y); cx -= x0; cy -= y0
    Ls = range(er.NL) if L < 0 else [L]
    for rr in range(r + 1):
        for dy in range(-rr, rr + 1):
            for dx in range(-rr, rr + 1):
                if max(abs(dx), abs(dy)) != rr: continue
                yy, xx = cy + dy, cx + dx
                if not (0 <= yy < lab.shape[1] and 0 <= xx < lab.shape[2]): continue
                for L2 in Ls:
                    if lab[L2, yy, xx] > 0: return int(lab[L2, yy, xx])
    return 0

def hard_labels(W, m, pts):
    """Pieces of net m on hard copper only (the plane sheets left out), one label per point (layer, x, y)."""
    W.no_soft = True
    try:
        win, lab, k, cu, thr = W.pieces(m)
        return [label_at(W, win, lab, L, x, y) for (L, x, y) in pts]
    finally:
        W.no_soft = False

def guard_points(W, nets, opt):
    """Points that must stay joined by hard copper while negotiate pulls and lays again pinned joins: the ends of
    every relayable pinned route, the net's terminal pads (terms.json) and its hot-loop pads (BOARD_CONSTRAINTS)."""
    pads = {}
    for p in W.D["pads"]:
        L = er.LAYERS.index(list(p["shapes"])[0]) if (max(p["drill"]) == 0 and p["shapes"]) else -1
        pads[(p["ref"], p["num"])] = (L, p["x"], p["y"], p["net"])
    out = {}
    for m in nets:
        nm = W.netname[m]; pts = []
        for rec in W.dyn.values():
            if rec["net"] == m and er.relayable(rec["meta"]):
                pts += [tuple(e) for e in (route_ends(W, rec) or [])]
        for g in opt.get("terms", {}).get(nm, []):
            pts += [pads[(g["ref"], q)][:3] for q in g["pads"] if (g["ref"], q) in pads]
        for ref in opt.get("hotrefs", ()):
            pts += [v[:3] for k, v in pads.items() if k[0] == ref and v[3] == nm]
        out[m] = sorted(set(pts))
    return out

def guard_broken(W, m, pts, before):
    """Pairs of points that hard copper joined before (labels 'before') and no longer does: [(a, b)]."""
    now = hard_labels(W, m, pts); bad = []
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            if before[i] and before[i] == before[j] and now[i] != now[j]: bad.append((pts[i], pts[j]))
    return bad

def power_relay(W, m, meta, items, opt):
    """Lay a pulled pinned join of net m (a power-pass join or a routes.txt join) again between the pieces that hold
    its own two ends, at the width it had, with the power pass's prices; pinned. On hard copper first (the plane
    sheets left out), so a capacitor's join to its loop comes back as copper and not as a via into a plane. False
    (the caller undoes the step) when the ends cannot be found apart or no way is found: the join is never laid
    between other pieces of the net."""
    ends = meta.get("ends") or route_ends(W, dict(meta=meta, items=items))
    if not ends: return False
    w = max([it[6] for it in items if it[0] == "T"] or [0.4])
    ls, lc, necks = opt["layers"], er.JOIN_LCOST, ([0.25] if w <= 0.4 else [0.4, 0.25, 0.2])
    if meta.get("join"):                 # a routes.txt join: its own layers and width, as tap_pass lays it
        w = meta["jw"]; ls = tuple(meta["jl"]); lc = (1.0,) * er.NL; necks = (min(w, 0.4), 0.25)
    try:
        for hard in (True, False):
            W.no_soft = hard
            win, lab, k, cu, thr = W.pieces(m)
            la, lb = [label_at(W, win, lab, L, x, y) for (L, x, y) in ends[:2]]
            if la and lb and la != lb: break
        else:
            return False                 # its two ends are joined without it (or gone): nothing to lay it between
        res = None
        for sp, tg in ((la, lb), (lb, la)):
            for neck in necks:
                res = W.connect(m, src_piece=sp, w=w, neck=neck, layers=ls, win=win, lcost=lc, only_target=[tg],
                                via_cost=120.0, narrow_pen=4.0, pref=(0, 0, 0, 0, 0, 0))
                if res and res.get("items"): break
            if res and res.get("items"): break
        if not (res and res.get("items")): return False
        W.add_route(m, res["items"], dict(meta, pin=True, rrr_relaid=True, ends=cell_ends(W, res)))
        return True
    finally:
        W.no_soft = False

def _segd_v(P, A, B):
    """Distance from points P [k, 2] to segments A-B ([k, 2] or [2]) (numpy, row by row)."""
    AB = B - A; L2 = (AB * AB).sum(-1)
    t = np.clip(((P - A) * AB).sum(-1) / np.where(L2 > 1e-12, L2, 1.0), 0.0, 1.0)
    Q = A + AB * t[..., None]
    return np.hypot(*(P - Q).T) if P.ndim > 1 else float(np.hypot(*(P - Q)))

def _segseg_v(A, B, C, D):
    """Distance between segments A-B and C-D, row by row (0 where they cross)."""
    d = np.minimum(np.minimum(_segd_v(A, C, D), _segd_v(B, C, D)), np.minimum(_segd_v(C, A, B), _segd_v(D, A, B)))
    cr = lambda P, Q, R: (Q[..., 0] - P[..., 0]) * (R[..., 1] - P[..., 1]) - (Q[..., 1] - P[..., 1]) * (R[..., 0] - P[..., 0])
    x = (np.sign(cr(A, B, C)) * np.sign(cr(A, B, D)) < 0) & (np.sign(cr(C, D, A)) * np.sign(cr(C, D, B)) < 0)
    return np.where(x, 0.0, d)

def escape_pins(W, power_nets=(), log=print, whole=False):
    """Fine-pitch IC pins on open signal nets that need an escape of their own: an SMD pad of a part with 8 or more
    pads, narrow (<= 0.4 mm) and long, whose nearest neighbour on the part is at most EROUTE_ESC_PITCH (0.65 mm)
    centre to centre, on a small-signal net (net class, not a plane or power net) that is not whole yet and that has a
    pad farther than EROUTE_ESC_LOCAL (2.5 mm) away (a pin whose net ends next to it needs no via)."""
    pitch_max = float(os.environ.get("EROUTE_ESC_PITCH", "0.65")); local = float(os.environ.get("EROUTE_ESC_LOCAL", "2.5"))
    fpc = {f["ref"]: f for f in W.D.get("fps", [])}; byref = {}; bynet = {}
    for p in W.D["pads"]:
        byref.setdefault(p["ref"], []).append(p)
        if p["net"]: bynet.setdefault(p["net"], []).append(p)
    pins = []; isw = {}; whole_ok = whole
    for ref, ps in sorted(byref.items()):
        f = fpc.get(ref)
        if f is None or f.get("npads", 0) < 8: continue
        smd = [p for p in ps if max(p["drill"]) == 0 and p["shapes"]]
        for p in smd:
            nm = p["net"]; n = W.netid.get(nm)
            if not nm or n is None or n not in W.sig or n in W.soft_ids or nm in power_nets: continue
            b = p["box"]; pw, ph = b[2] - b[0], b[3] - b[1]
            if min(pw, ph) > 0.4 or max(pw, ph) < 1.5 * min(pw, ph): continue
            d = min([math.hypot(q["x"] - p["x"], q["y"] - p["y"]) for q in smd if q is not p] or [9.0])
            if d > pitch_max: continue
            others = [q for q in bynet.get(nm, []) if q is not p]
            if not others or all(math.hypot(q["x"] - p["x"], q["y"] - p["y"]) < local for q in others): continue
            gap = lambda q: math.hypot(max(q["box"][0] - b[2], b[0] - q["box"][2], 0), max(q["box"][1] - b[3], b[1] - q["box"][3], 0))
            if any(gap(q) < 0.5 for q in others): continue     # joins its own net's pad (an exposed pad, a neighbour) right there
            if not whole_ok:
                if n not in isw: isw[n] = W.pieces(n)[2] < 2
                if isw[n]: continue
            if ph > pw: ax = (0.0, 1.0 if p["y"] > f["y"] else -1.0); hl = ph / 2
            else: ax = (1.0 if p["x"] > f["x"] else -1.0, 0.0); hl = pw / 2
            L = er.LAYERS.index(sorted(p["shapes"])[0]) if "F.Cu" not in p["shapes"] else 0
            pins.append(dict(n=n, p=p, L=L, ax=ax, part_xy=(f["x"], f["y"]), P=(p["x"], p["y"]), E=(p["x"] + ax[0] * hl, p["y"] + ax[1] * hl), name="%s.%s" % (ref, p["num"])))
    return pins

def escape_cands(W, pin, reach, stub=False):
    """Escape candidates of one pin, each a path P (pad centre) - A - B - V (via) on the pad's layer, legal on the
    board as it stands for that net (parts, planned and hand copper, pinned routes) with the router's clearances:
      out and 45: straight out of the pad's end, then at most one 45 degree leg to the via;
      lane: straight out 0.2 to 1 mm, then along the pin row (up to EROUTE_ESC_LANE, 3 mm) past the neighbours'
            pins, then straight or one short 45 degree leg to the via (a person's two lanes between a chip and a
            connector);
      stub (stub=True, a pin with no via site at all): the longest straight run out of the pad up to `reach`, no via.
    Returns (Q [k, 4, 2] the four points, cost [k])."""
    n, L = pin["n"], pin["L"]; ax = np.array(pin["ax"]); pp = np.array([-ax[1], ax[0]]); E = np.array(pin["E"]); P = np.array(pin["P"])
    lane = float(os.environ.get("EROUTE_ESC_LANE", "3.0"))
    r = max(reach, lane) + 1.5; cx, cy = W.cell(*pin["P"]); rc = int(r / er.G) + 2
    win = (max(cx - rc, 0), max(cy - rc, 0), min(cx + rc + 1, W.NX), min(cy + rc + 1, W.NY)); x0, y0 = win[0], win[1]
    fs, fsd, vs, bd, bdd, vbd = W.masks(n, win, 0.075, ghost=True, tol=0.003 if getattr(W, "esc_lay", False) else None)
    # pinned joins the negotiation may lay again (EROUTE_RRR=1, er.relayable) do not shut an escape out: an escape
    # over one pays, and the join is moved later when the pin's net needs the room
    gp0 = W.ghost_power; W.ghost_power = 1.0 if os.environ.get("EROUTE_RRR") == "1" and os.environ.get("EROUTE_RRR_POWER", "4") != "0" and not getattr(W, "esc_lay", False) else 0.0
    try: pb, pvb, ppw, pvw = W.pin_block(n, win, 0.075)
    finally: W.ghost_power = gp0
    fs = fs[L] & ~pb[L]; fsd = fsd[L] & ~pb[L]; vs = vs & ~pvb; ppw = ppw[L]
    lay = getattr(W, "esc_lay", False)
    if lay:
        # laid as copper: off the router's grid (5 um steps), checked against the exact distance store with the
        # bound d(p) >= d(cell) - |p - cell| (a distance is 1-Lipschitz)
        y0_, y1_, x0_, x1_ = win[1], win[3], win[0], win[2]
        dd = W.sd(n, y0_, y1_, x0_, x1_)
        if W.Rs is not None: dd = np.minimum(dd, W.rd(n, y0_, y1_, x0_, x1_))
        if n in W.small: dd = np.minimum(dd, W.Hs.other(n, y0_, y1_, x0_, x1_) - (er.HC_CLR - er.CLR))
        dT = np.where(W.ko_trk[L, y0_:y1_, x0_:x1_] | pb[L], -9.0, dd[L])
        dV = np.where(W.ko_via[y0_:y1_, x0_:x1_] | pvb | (W.smd[y0_:y1_, x0_:x1_] != 0), -9.0, dd.min(axis=0))
        dH = W.hole_s[y0_:y1_, x0_:x1_]
    snap = (lambda Q: np.round(Q / 0.005) * 0.005) if lay else (lambda Q: np.round((Q - np.array([W.X0, W.Y0])) / er.G) * er.G + np.array([W.X0, W.Y0]))
    cells = lambda Q: np.round((Q - np.array([W.X0, W.Y0])) / er.G).astype(int)
    fam = []
    if stub:
        T = np.arange(0.2, reach + 1e-6, 0.05); V = snap(E + T[:, None] * ax)
        fam.append((V, V, V, T * 0 + 3.0, False))
    else:
        T, O = np.meshgrid(np.arange(0.35, reach + 1e-6, 0.05), np.arange(-0.8, 0.8 + 1e-6, 0.05), indexing="ij")
        T, O = T.ravel(), O.ravel(); k = np.abs(O) <= T - 0.05 + 1e-9; T, O = T[k], O[k]
        V = snap(E + T[:, None] * ax + O[:, None] * pp); A = snap(V - np.abs(O)[:, None] * ax - O[:, None] * pp)
        fam.append((A, A, V, T + 0.6 * np.abs(O), True))
        T, O, D, S_ = [a.ravel() for a in np.meshgrid(np.arange(0.15 if lay else 0.2, 1.0 + 1e-6, 0.01 if lay else 0.05), np.concatenate([np.arange(-lane, -0.25, 0.1), np.arange(0.3, lane + 1e-6, 0.1)]),
                                                      np.array([0.0, 0.25, 0.4]), np.array([1.0, -1.0]), indexing="ij")]
        k = ~((D == 0) & (S_ < 0)); T, O, D, S_ = T[k], O[k], D[k], S_[k]
        A = snap(E + T[:, None] * ax); B = snap(A + O[:, None] * pp); V = snap(B + D[:, None] * (np.sign(O)[:, None] * pp + S_[:, None] * ax))
        fam.append((A, B, V, T + 0.5 * np.abs(O) + 0.5 * D + 0.3, True))
        # out a little, one 45 degree step sideways, then along the row to the via (a pin between two neighbours'
        # vias leaves at an angle before it turns)
        T, Ee, O = [a.ravel() for a in np.meshgrid(np.arange(0.05, 0.3 + 1e-6, 0.05), np.arange(0.15, 0.5 + 1e-6, 0.05),
                                                    np.concatenate([np.arange(-lane, -0.25, 0.1), np.arange(0.3, lane + 1e-6, 0.1)]), indexing="ij")]
        A = snap(E + T[:, None] * ax); B = snap(A + Ee[:, None] * (ax + np.sign(O)[:, None] * pp)); V = snap(B + O[:, None] * pp)
        fam.append((A, B, V, T + Ee * 1.2 + 0.5 * np.abs(O) + 0.4, True))
    def look(mask, Q):
        c = cells(Q) - np.array([x0, y0])
        ok = (c[..., 0] >= 0) & (c[..., 0] < mask.shape[1]) & (c[..., 1] >= 0) & (c[..., 1] < mask.shape[0])
        return ok & mask[np.clip(c[..., 1], 0, mask.shape[0] - 1), np.clip(c[..., 0], 0, mask.shape[1] - 1)]
    def lookd(dist, Q, need):
        c = cells(Q); off = np.hypot(*np.moveaxis(Q - (c * er.G + np.array([W.X0, W.Y0])), -1, 0)); c = c - np.array([x0, y0])
        ok = (c[..., 0] >= 0) & (c[..., 0] < dist.shape[1]) & (c[..., 1] >= 0) & (c[..., 1] < dist.shape[0])
        return ok & (dist[np.clip(c[..., 1], 0, dist.shape[0] - 1), np.clip(c[..., 0], 0, dist.shape[1] - 1)] - off >= need)
    S = np.linspace(0, 1, 40)[None, :, None]; Qs, Cs = [], []
    if lay: geo = _exact_geo(W, n, L, (W.X0 + x0 * er.G, W.Y0 + y0 * er.G, W.X0 + win[2] * er.G, W.Y0 + win[3] * er.G))
    for A, B, V, C, via in fam:
        Pk = np.broadcast_to(P, A.shape)
        if lay:
            # the raster bound first; what it rejects by less than 0.06 mm is measured exactly on the copper shapes
            m = 0.06; vn, tn = er.CLR + er.VIA_D / 2 + 0.002, er.CLR + 0.075 + 0.002
            gv = (lookd(dV, V, vn) & lookd(dH, V, er.HOLE2HOLE + er.VIA_DRILL / 2 + 0.002)) if via else np.ones(len(C), bool)
            cv = (lookd(dV, V, vn - m) & lookd(dH, V, er.HOLE2HOLE + er.VIA_DRILL / 2 - m)) if via else np.ones(len(C), bool)
            gt = np.ones(len(C), bool); ct = np.ones(len(C), bool)
            for (a, b) in ((Pk, A), (A, B), (B, V)):
                seg = a[:, None, :] + (b - a)[:, None, :] * S
                gt &= lookd(dT, seg, tn).all(axis=1); ct &= lookd(dT, seg, tn - m).all(axis=1)
            good = gv & gt
            for i in np.flatnonzero(cv & ct & ~good)[:3000]:
                good[i] = _exact_ok(geo, [tuple(P), tuple(A[i]), tuple(B[i]), tuple(V[i])], via, tn, vn)
            if geo["dynL"] is not None or geo["dynA"] is not None:
                # pinned routes and reservations of other nets are not in the raster bound: every survivor is
                # measured on them exactly
                gd = dict(onL=geo["dynL"], anyL=geo["dynA"] if via else None, holes=None)
                for i in np.flatnonzero(good):
                    good[i] = _exact_ok(gd, [tuple(P), tuple(A[i]), tuple(B[i]), tuple(V[i])], via, tn, vn)
            Q = np.stack([Pk, A, B, V], 1)[good]; C = C[good]
            if len(C) > 250:
                k = np.argsort(C, kind="stable"); key = np.round(Q[k, 3] / 0.1).astype(np.int64)
                _, first = np.unique(key[:, 0] * 100003 + key[:, 1], return_index=True)
                k = k[np.sort(first)][:250]; Q, C = Q[k], C[k]
            Qs.append(Q); Cs.append(C); continue
        else: good = look(vs, V) if via else np.ones(len(C), bool)
        for (a, b) in ((Pk, A), (A, B), (B, V)):
            seg = a[:, None, :] + (b - a)[:, None, :] * S
            dg = (np.abs(b - a) > 1e-6).all(axis=1)          # a 45 degree leg needs the diagonal margin
            good &= look(fs, seg).all(axis=1) & (~dg | look(fsd, seg).all(axis=1))
            C = C + np.where(look(ppw, seg).any(axis=1), 2.0, 0.0)
        if via: C = C + np.where(look(pvw, V), 2.0, 0.0)
        Q = np.stack([Pk, A, B, V], 1)[good]; C = C[good]
        if not stub and len(C) > 250:
            # spread, then cheap: the cheapest escape for each 0.1 mm via spot, then the 250 cheapest of those (a
            # long lane that is the only way past two neighbours must not be crowded out by near copies of a short one)
            k = np.argsort(C, kind="stable"); key = np.round(Q[k, 3] / 0.1).astype(np.int64)
            _, first = np.unique(key[:, 0] * 100003 + key[:, 1], return_index=True)
            k = k[np.sort(first)][:250]; Q, C = Q[k], C[k]
        if stub and len(C): i = int(np.argmax(C * 0 + np.arange(len(C)))); Q, C = Q[i:i + 1], np.array([3.0])
        Qs.append(Q); Cs.append(C)
    return np.concatenate(Qs).reshape(-1, 4, 2), np.concatenate(Cs)

def _exact_geo(W, n, L, box):
    """Copper shapes of other nets near box (x0, y0, x1, y1): (on layer L, on any layer, drilled holes) as shapely
    geometries; for escapes laid as copper (exact clearances)."""
    from shapely.geometry import Polygon as _Pg, Point as _Pt, LineString as _Ls, box as _bx
    from shapely.ops import unary_union
    x0, y0, x1, y1 = box; bb = _bx(x0 - 1, y0 - 1, x1 + 1, y1 + 1); nm = W.netname[n]; onL, anyL, holes = [], [], []
    LN = er.LAYERS[L]
    for p in W.D["pads"]:
        b = p["box"]
        if b[2] < x0 - 1 or b[0] > x1 + 1 or b[3] < y0 - 1 or b[1] > y1 + 1: continue
        if max(p["drill"]) > 0: holes.append(_Pt(p["x"], p["y"]).buffer(max(p["drill"]) / 2 + (0.25 if p["npth"] else 0.0)))
        if p["net"] == nm and nm: continue
        for ln, recs in p["shapes"].items():
            for r in recs:
                if len(r["ring"]) < 3: continue
                g = _Pg(r["ring"]).buffer(W.xtra(n, p["_n"], True) if W.cclr else 0)      # drawn wider by what the pair needs over CLR
                anyL.append(g)
                if ln == LN or max(p["drill"]) > 0: onL.append(g)
    small = n in W.small; dynL, dynA = [], []
    def items(it, net, dyn=False):
        # HighCurrent tracks and vias keep HC_CLR from a small signal: drawn that much wider
        ex = (er.HC_CLR - er.CLR) if small and W.netid.get(net) in W.hc else W.xtra(n, W.netid[net]) if W.cclr and net in W.netid else 0.0
        oL, aL = (dynL, dynA) if dyn else (onL, anyL)
        if it[0] == "T":
            g = _Ls([(it[2], it[3]), (it[4], it[5])]).buffer(it[6] / 2 + ex)
            if not g.intersects(bb): return
            aL.append(g)
            if it[1] == L: oL.append(g)
        else:
            g = _Pt(it[2], it[3]).buffer(it[4] / 2 + ex)
            if not g.intersects(bb): return
            aL.append(g); oL.append(g); holes.append(_Pt(it[2], it[3]).buffer(it[5] / 2))
    for t in W.D["tracks"]:
        if t["net"] != nm and t["layer"] in er.LAYERS: items(("T", er.LAYERS.index(t["layer"]), t["a"][0], t["a"][1], t["b"][0], t["b"][1], t["w"]), t["net"])
    for v in W.D["vias"]:
        if v["net"] != nm: items(("V", -1, v["x"], v["y"], v["size"], v["drill"]), v["net"])
    for rec in W.dyn.values():
        if rec["net"] != n and rec["meta"].get("pin"):
            for it in rec["items"]: items(it, W.netname[rec["net"]], dyn=True)
    for m, its in W.resv.items():
        if m != n:
            for it in its: items(it, W.netname[m], dyn=True)
    U = lambda gs: unary_union(gs) if gs else None
    dL, dA = U(dynL), U(dynA)
    return dict(onL=U(onL + dynL), anyL=U(anyL + dynA), holes=U(holes), edge=W.outside, dynL=dL, dynA=dA)

def _exact_ok(geo, pts, via, tn, vn):
    from shapely.geometry import LineString as _Ls, Point as _Pt
    path = _Ls(pts) if len({tuple(p) for p in pts}) > 1 else _Pt(pts[0])
    if geo["onL"] is not None and path.distance(geo["onL"]) < tn: return False
    if via:
        v = _Pt(pts[-1])
        if geo["anyL"] is not None and v.distance(geo["anyL"]) < vn: return False
        if geo["holes"] is not None and v.distance(geo["holes"]) < er.HOLE2HOLE + er.VIA_DRILL / 2: return False
    return True

def trim_for_escapes(W, pins, S, chosen, reach, reach2, budget, K, log=print):
    """A fine-pitch pin left without an escape, beside planner copper of a plane net (board.sh SOFTNETS) that is not
    needed: a stub track that ends on nothing (no pad, via, track or pour of its net at one end), or a via with another
    via or plated hole of that net within 1.2 mm (the same copper reaches the planes). Take such copper out one piece
    at a time, stubs first, nearest first, and keep a removal only when the pins round it then all find more escapes
    and the net is in no more pieces than before (the copper check). EROUTE_ESC_TRIM=0 never takes one out. The
    removals go into routes.json ("drop_vias"); eapply.py takes them off the board; loss is checked by the
    scoring as usual. Returns the number of vias taken out."""
    miss = [S[i] for i, c in chosen.items() if c is None]
    if not miss: return 0
    pn = {}
    for q in pins: pn.setdefault(q["name"], q)
    thr = {}
    for v in W.D["vias"]:
        thr.setdefault(v["net"], []).append((v["x"], v["y"]))
    for p in W.D["pads"]:
        if max(p["drill"]) > 0 and p["net"]: thr.setdefault(p["net"], []).append((p["x"], p["y"]))
    cand = []
    for v in W.D["vias"]:
        n = W.netid.get(v["net"])
        if n not in W.soft_ids: continue
        d = min(math.hypot(v["x"] - s["E"][0][0], v["y"] - s["E"][0][1]) for s in miss)
        if d > 2.5: continue
        if not any(0.05 < math.hypot(v["x"] - x, v["y"] - y) < 1.2 for x, y in thr.get(v["net"], [])): continue
        cand.append((d, v["net"], v["x"], v["y"], v["size"], v["drill"]))
    # planner stubs of a plane net that end on nothing (a via a hand line took out, a pad that moved): no current
    from shapely.geometry import Point as _P, Polygon as _Pg
    zp = {}
    for z in W.D["zones"]:
        for f in z["fill"]:
            if len(f["ring"]) >= 3: zp.setdefault((z["net"], z["layer"]), []).append(_Pg(f["ring"], f.get("holes", [])).buffer(0))
    def dead(t, e):
        x, y = e; nm = t["net"]
        for p in W.D["pads"]:
            if p["net"] == nm and t["layer"] in p["shapes"] or (p["net"] == nm and max(p["drill"]) > 0):
                b = p["box"]
                if b[0] - 0.01 <= x <= b[2] + 0.01 and b[1] - 0.01 <= y <= b[3] + 0.01: return False
        for v in W.D["vias"]:
            if v["net"] == nm and math.hypot(v["x"] - x, v["y"] - y) < v["size"] / 2: return False
        for u in W.D["tracks"]:
            if u is t or u["net"] != nm or u["layer"] != t["layer"]: continue
            if er._segd(u["a"][0], u["a"][1], u["b"][0], u["b"][1], x, y) < u["w"] / 2 + 0.01: return False
        if any(g.contains(_P(x, y)) for g in zp.get((nm, t["layer"]), [])): return False
        return True
    tcand = []
    for t in W.D["tracks"]:
        n = W.netid.get(t["net"])
        if n not in W.soft_ids or t["layer"] not in er.LAYERS: continue
        d = min(min(math.hypot(e[0] - s["E"][0][0], e[1] - s["E"][0][1]) for e in (t["a"], t["b"])) for s in miss)
        if d > 2.5: continue
        if dead(t, t["a"]) or dead(t, t["b"]): tcand.append((d, t["net"], er.LAYERS.index(t["layer"]), tuple(t["a"]), tuple(t["b"]), t["w"]))
    done = 0; k0 = {}
    for d, nm, L, a, b, w in sorted(tcand)[:8]:
        loc = [q for q in pins if min(math.hypot(q["P"][0] - e[0], q["P"][1] - e[1]) for e in (a, b)) < 5.0]
        if not loc: continue
        S0, c0 = _escape_solve(W, loc, reach, reach2, budget, K); m0 = sum(1 for c in c0.values() if c is None)
        if m0 == 0: continue
        n = W.netid[nm]
        if n not in k0: k0[n] = W.pieces(n)[2]
        W.drop_static_track(n, L, a, b)
        S1, c1 = _escape_solve(W, loc, reach, reach2, budget, K); m1 = sum(1 for c in c1.values() if c is None)
        if os.environ.get("EROUTE_DEBUG"): log("    trim try stub %s %s-%s: missing %d -> %d" % (nm, a, b, m0, m1))
        if m1 < m0 and W.pieces(n)[2] <= k0[n]:
            done += 1; log("  escapes: planner stub %s %.3f,%.3f-%.3f,%.3f (ends on nothing) taken out (pins round it without an escape %d -> %d)" % (nm, a[0], a[1], b[0], b[1], m0, m1))
        else:
            W.add_static_track(nm, L, a, b, w)
    for d, nm, x, y, size, drill in sorted(cand)[:8]:
        loc = [q for q in pins if math.hypot(q["P"][0] - x, q["P"][1] - y) < 5.0]
        if not loc: continue
        S0, c0 = _escape_solve(W, loc, reach, reach2, budget, K); m0 = sum(1 for c in c0.values() if c is None)
        if m0 == 0: continue
        n = W.netid[nm]
        if n not in k0: k0[n] = W.pieces(n)[2]
        W.drop_static_via(n, x, y)
        S1, c1 = _escape_solve(W, loc, reach, reach2, budget, K); m1 = sum(1 for c in c1.values() if c is None)
        if os.environ.get("EROUTE_DEBUG"): log("    trim try %s %.3f,%.3f: missing %s -> %s" % (nm, x, y, [S0[i]["name"] for i, c in c0.items() if c is None], [S1[i]["name"] for i, c in c1.items() if c is None]))
        if m1 < m0 and W.pieces(n)[2] <= k0[n]:
            done += 1; log("  escapes: planner via %s at %.3f,%.3f taken out (pins round it without an escape %d -> %d)" % (nm, x, y, m0, m1))
        else:
            W.add_static_via(nm, x, y, size, drill)
    return done

def _escape_solve(W, pins, reach, reach2, budget, K):
    """Candidates and the choice for these pins (reserve_escapes): returns (S, chosen {slot: candidate or None})."""
    S = []
    for q in pins:
        Q, C = escape_cands(W, q, reach)
        if not len(C): Q, C = escape_cands(W, q, reach2); C = C + 1.0
        hv = np.ones(len(C), bool)
        if not len(C):               # no via site at all: keep its way out on the surface (a stub straight out of the pad)
            Q, C = escape_cands(W, q, 1.0, stub=True); hv = np.zeros(len(C), bool)
        S.append(dict(n=q["n"], L=q["L"], name=q["name"], E=[q["E"]], Q=Q, V=Q[:, 3], C=C, hv=hv, part_xy=q["part_xy"], w=10 if q.get("seed") else 1))
    # a via in front of another net's pin (within 0.7 mm of its pad end) shuts that pin's own way out: it pays; a
    # track that runs past the end of another net's pin (within 0.45 mm) pays more, once per pin it passes
    ends = [(s["n"], e) for s in S for e in s["E"]]
    for s in S:
        if len(s["C"]):
            for m, e in ends:
                if m == s["n"]: continue
                ea = np.array(e)
                if np.abs(s["Q"].reshape(-1, 2) - ea).min(axis=0).max() > 3.5: continue
                s["C"] = s["C"] + np.where(np.hypot(*(s["V"] - ea).T) < 0.7, 0.5, 0.0)
                eb = np.broadcast_to(ea, s["V"].shape)
                near = np.zeros(len(s["C"]), bool)
                for t in (1, 2):
                    near |= _segd_v(eb, s["Q"][:, t], s["Q"][:, t + 1]) < 0.45
                s["C"] = s["C"] + np.where(near, 1.5, 0.0)
    tol = -0.001 if getattr(W, "esc_lay", False) else 0.03; cache = {}     # laid as copper: exact clearances (no raster margin)
    def clash(i, j, cj):
        """Mask over every candidate of slot i: clashes with candidate cj of slot j."""
        key = (i, j, cj)
        if key in cache: return cache[key]
        a, b = S[i], S[j]
        Qa, Qb = a["Q"], b["Q"][cj]; Va, Vb = Qa[:, 3], Qb[3]
        bc = lambda x: np.broadcast_to(x, Va.shape)
        ha, hb = a["hv"], bool(b["hv"][cj]); CLR = er.CLR + W.xtra(a["n"], b["n"]) if W.cclr else er.CLR
        m = (np.hypot(*(Va - Vb).T) < er.VIA_D + CLR + tol) & ha & hb
        for t in range(3):
            if hb: m |= _segd_v(bc(Vb), Qa[:, t], Qa[:, t + 1]) < er.VIA_D / 2 + CLR + 0.075 + tol
            m |= (_segd_v(Va, bc(Qb[t]), bc(Qb[t + 1])) < er.VIA_D / 2 + CLR + 0.075 + tol) & ha
        if a["L"] == b["L"]:
            for t in range(3):
                for u in range(3):
                    m |= _segseg_v(Qa[:, t], Qa[:, t + 1], bc(Qb[u]), bc(Qb[u + 1])) < 0.15 + CLR + tol
        cache[key] = m
        return m
    # groups: slots whose escapes can touch
    def close(a, b):
        if a["n"] == b["n"] or not len(a["C"]) or not len(b["C"]): return False
        pa = a["Q"].reshape(-1, 2); pb = b["Q"].reshape(-1, 2)
        r = 1.0 + (W.xtra(a["n"], b["n"]) if W.cclr else 0.0)
        return (pa.min(0) - r <= pb.max(0)).all() and (pb.min(0) - r <= pa.max(0)).all()
    near = [{j for j in range(len(S)) if j != i and close(S[i], S[j])} for i in range(len(S))]
    par = list(range(len(S)))
    def find(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for i in range(len(S)):
        for j in near[i]: par[find(i)] = find(j)
    groups = {}
    for i in range(len(S)): groups.setdefault(find(i), []).append(i)
    chosen = {}
    for g in groups.values():
        # pins in ring order round their part (neighbours clash with neighbours), parts one after another; a beam
        # search keeps the EROUTE_ESC_BEAM best partial choices (fewest pins without an escape, then the cheapest)
        def ring(i):
            q = S[i]; ref = q["name"].split(".")[0]; c = S[i]["part_xy"]
            return (ref, math.atan2(q["E"][0][1] - c[1], q["E"][0][0] - c[0]))
        order = sorted(g, key=lambda i: (-S[i]["w"],) + ring(i))      # the open nets' own pins first
        beam = [(0, 0.0, {})]
        for i in order:
            nxt = []
            for none, cost, asg in beam:
                ok = np.ones(len(S[i]["C"]), bool)
                for j in near[i]:
                    cj = asg.get(j)
                    if cj is not None and ok.any(): ok &= ~clash(i, j, cj)
                idx = np.flatnonzero(ok); idx = idx[np.argsort(S[i]["C"][idx], kind="stable")][:K]
                for c in idx:
                    a2 = dict(asg); a2[i] = int(c); nxt.append((none, cost + float(S[i]["C"][c]), a2))
                a2 = dict(asg); a2[i] = None; nxt.append((none + S[i]["w"], cost, a2))
            nxt.sort(key=lambda t: (t[0], t[1])); beam = nxt[:budget]
        best = [beam[0]]
        asg = best[0][2]
        if os.environ.get("EROUTE_ESC_DEBUG"):
            print("    esc group %s: beam none %d, unassigned %s" % (",".join(S[i]["name"] for i in order), best[0][0], [S[i]["name"] for i in order if asg.get(i) is None]))
        # repair: a slot left without an escape takes one of its own, cheapest first, when every neighbour in its
        # way can move to another escape of its own that clashes with nothing
        def free_of(i, c, skip):
            return all(asg.get(j) is None or j in skip or not clash(i, j, asg[j])[c] for j in near[i])
        for i in sorted(order, key=lambda i: -S[i]["w"]):    # the open nets' own pins first
            if asg.get(i) is not None or not len(S[i]["C"]): continue
            for c in np.argsort(S[i]["C"], kind="stable")[:int(os.environ.get("EROUTE_ESC_REPAIR", "400"))]:
                c = int(c); way = [j for j in near[i] if asg.get(j) is not None and clash(i, j, asg[j])[c]]
                if len(way) > 3: continue
                old_ = {j: asg[j] for j in way}; asg[i] = c; ok = True
                for j in way: asg[j] = None
                for j in way:
                    for cj in np.argsort(S[j]["C"], kind="stable"):
                        if free_of(j, int(cj), ()): asg[j] = int(cj); break
                    else: ok = False; break
                if ok: break
                asg[i] = None
                for j, cj in old_.items(): asg[j] = cj
        chosen.update(asg)
    return S, chosen

def reserve_escapes(W, opt, log=print, pins=None):
    """EROUTE_ESC=1, before the signals: the fine-pitch IC pins of every open signal net (escape_pins) get an escape of
    their own on each part, a short track out of one of the net's pads on that part and a via site, chosen together
    with the neighbours' so that no two clash (via to via 0.6 mm, via to track 0.45 mm, track to track 0.3 mm on one
    layer: the router's clearances). Escapes that can touch are solved as one group by a search with backtracking
    (fewest nets left without an escape, then the shortest escapes; a via in front of another net's pin pays extra).
    The chosen escapes are kept as reservations (er.World.reserve): every other net routes round them as if they were
    copper of the pin's net; the pin's own net is free to use them or not. A reservation is dropped when its net is
    whole (route_all). EROUTE_ESC_REACH (1.4 mm): how far out of the pad's end a via may sit; a pin with no site that
    near looks again out to EROUTE_ESC_REACH2 (2.2 mm). Returns the number of escapes reserved."""
    t0 = time.time(); reach = float(os.environ.get("EROUTE_ESC_REACH", "1.4")); reach2 = float(os.environ.get("EROUTE_ESC_REACH2", "2.2"))
    budget = int(os.environ.get("EROUTE_ESC_BEAM", "48")); K = int(os.environ.get("EROUTE_ESC_BRANCH", "8"))
    if pins is None: pins = escape_pins(W, opt.get("power_nets", ()), log)
    if not pins: log("escapes: no fine-pitch pins on open signal nets"); return 0
    S, chosen = _escape_solve(W, pins, reach, reach2, budget, K)
    ntrim = trim_for_escapes(W, pins, S, chosen, reach, reach2, budget, K, log) if os.environ.get("EROUTE_ESC_TRIM", "1") == "1" else 0
    if ntrim: S, chosen = _escape_solve(W, pins, reach, reach2, budget, K)
    if W.dropped or W.dropped_t: opt["dropped"] = True
    nres = 0; miss = []; W.esc = []
    for i, c in sorted(chosen.items()):
        s = S[i]
        if c is None: miss.append("%s(%d)" % (s["name"], len(s["C"]))); continue
        Q = [tuple(round(float(v), 4) for v in q_) for q_ in s["Q"][c]]; its = []
        for t in range(3):
            if math.hypot(Q[t + 1][0] - Q[t][0], Q[t + 1][1] - Q[t][1]) > 1e-6: its.append(("T", s["L"], Q[t][0], Q[t][1], Q[t + 1][0], Q[t + 1][1], 0.15))
        if s["hv"][c]: its.append(("V", -1, Q[3][0], Q[3][1], er.VIA_D, er.VIA_DRILL))
        W.reserve(s["n"], its); nres += 1; W.esc.append((s["name"], W.netname[s["n"]], its))
        if getattr(W, "esc_lay", False): W.add_route(s["n"], its, dict(pin=True, esc=s["name"]))
    log("escapes: %d fine-pitch pins: %d escapes reserved, %d without a site (%s), %d planner vias taken out, %.0f s" % (
        len(pins), nres, len(miss), " ".join(miss[:40]) + (" ..." if len(miss) > 40 else ""), ntrim, time.time() - t0))
    return nres

def in_reserved(W, rec):
    """Does this route come closer than the clearance to an escape reservation of another net?"""
    if W.Rs is None: return False
    n = rec["net"]; R = W.Rs
    # reservations are small-signal nets: HighCurrent copper keeps HC_CLR from them; a margin for the raster
    clr = (er.HC_CLR if n in W.hc else er.CLR) + 0.03
    def d(L, x, y):
        cx, cy = W.cell(x, y)
        if not (0 <= cx < W.NX and 0 <= cy < W.NY): return er.BIG
        if W.cclr: return float(W.rd(n, cy, cy + 1, cx, cx + 1)[L, 0, 0])
        return float(R.d2[L, cy, cx] if R.n1[L, cy, cx] == n else R.d1[L, cy, cx])
    for it in rec["items"]:
        if it[0] == "T":
            k = max(1, int(math.hypot(it[4] - it[2], it[5] - it[3]) / er.G))
            for i in range(k + 1):
                x = it[2] + (it[4] - it[2]) * i / k; y = it[3] + (it[5] - it[3]) * i / k
                if d(it[1], x, y) < clr + it[6] / 2: return True
        elif any(d(L, it[2], it[3]) < clr + it[4] / 2 for L in range(er.NL)): return True
    return False

def escape_step(W, failed, opt, log=print, lay=False):
    """EROUTE_ESC=1, after the negotiation left nets open: the fine-pitch pins of the open nets, and every fine-pitch
    signal pin within EROUTE_ESC_NEAR (2.5 mm) of them, get escapes solved together (reserve_escapes); loose routes
    of other nets that sit in those escapes are pulled. Returns the nets to lay again (the open ones and the pulled
    ones), or None when there is nothing new to reserve."""
    near_mm = float(os.environ.get("EROUTE_ESC_NEAR", "2.5"))
    allp = escape_pins(W, opt.get("power_nets", ()), log, whole=True)
    done = getattr(W, "esc_names", set())
    seeds = [q for q in allp if q["n"] in set(failed)]
    for q in seeds: q["seed"] = True              # the open nets' pins: an escape for one of them beats ten for neighbours
    sel = [q for q in allp if (lay or q["name"] not in done) and any(math.hypot(q["P"][0] - s_["P"][0], q["P"][1] - s_["P"][1]) < near_mm for s_ in seeds)]
    if not sel: log("  escapes: no fine-pitch pins at the open nets"); return None
    if lay:
        # the reservations alone did not do: the escapes of these pins are laid as copper (pinned), solved again with
        # the exact clearances (two lanes 0.3 mm apart fit where the router's raster margin cannot lay them)
        W.release(sorted({q["n"] for q in sel})); W.esc_lay = True
        for r in [r for r, rec in W.dyn.items() if rec["meta"].get("esc") and rec["net"] in {q["n"] for q in sel}]: W.rip([r])
    # the loose routes of these pins' own nets near the pins are pulled first, so the pins are solved together
    # (a neighbour's via laid by the router does not wall a pin in); undone when nothing gets reserved
    snap = W.snapshot(); seln = {q["n"] for q in sel}; rnear = float(os.environ.get("EROUTE_ESC_FREE", "1.5"))
    def near_sel(rec):
        for it in rec["items"]:
            pts = [(it[2], it[3])]
            if it[0] == "T":
                for q in sel:
                    if _segd_v(np.array(q["P"], float), np.array(it[2:4], float), np.array(it[4:6], float)) < rnear: return True
            elif any(math.hypot(x - q["P"][0], y - q["P"][1]) < rnear for q in sel for x, y in pts): return True
        return False
    own = [r for r, rec in W.dyn.items() if rec["net"] in seln and not rec["meta"].get("pin") and near_sel(rec)]
    ownn = {W.dyn[r]["net"] for r in own}; W.rip(own)
    try: nres = reserve_escapes(W, opt, log, pins=sel)
    finally: W.esc_lay = False
    W.esc_names = done | {q["name"] for q in sel}
    if not nres: W.restore(snap); return None
    bad = [r for r, rec in W.dyn.items() if not rec["meta"].get("pin") and in_reserved(W, rec)]
    nets = sorted({W.dyn[r]["net"] for r in bad} | ownn); W.rip(bad)
    # pinned joins the negotiation may move (power-pass and routes.txt joins) that sit in an escape are laid again
    # between their own two ends round the reservations; kept only when every guarded pad is still joined
    nmv = [0, 0]
    if os.environ.get("EROUTE_RRR") == "1" and os.environ.get("EROUTE_RRR_POWER", "4") != "0":
        for r in [r for r, rec in W.dyn.items() if relayable_rec(rec) and in_reserved(W, rec)]:
            if r not in W.dyn: continue
            rec = W.dyn[r]; m = rec["net"]; gp = guard_points(W, [m], opt); gb = {k: hard_labels(W, k, gp[k]) for k in gp}
            snap2 = W.snapshot(); W.rip([r])
            if power_relay(W, m, rec["meta"], rec["items"], opt) and not any(guard_broken(W, k, gp[k], gb[k]) for k in gp): nmv[0] += 1
            else: W.restore(snap2); nmv[1] += 1
    if nmv[0] or nmv[1]: log("  escapes: pinned joins in the way laid again %d, left %d" % tuple(nmv))
    log("  escapes: %d pins at %d open nets: %d routes of %d nets in their way pulled" % (len(sel), len(set(failed)), len(bad), len(nets)))
    return sorted(set(failed) | set(nets))

def release_whole(W):
    """Drop the escape reservations of nets that are whole now and do not use them (their own vias are elsewhere):
    that room is free for the others. A net that uses its reserved via keeps it, so the escape is still its own when
    a later step pulls the net and lays it again."""
    if not W.resv: return
    drop = []
    for m, its in W.resv.items():
        if W.pieces(m)[2] > 1: continue
        mine = [(it[2], it[3]) for rec in W.dyn.values() if rec["net"] == m for it in rec["items"] if it[0] == "V"]
        if not any(math.hypot(it[2] - x, it[3] - y) < 0.2 for it in its if it[0] == "V" for x, y in mine): drop.append(m)
    W.release(drop)

def relayable_rec(rec, gpow=4.0):
    return er.relayable(rec["meta"]) and gpow > 0

def negotiate(W, failed, opt, log=print):
    """EROUTE_RRR=1: negotiated-congestion rip-up and reroute (PathFinder style, kept legal at every step) for the nets
    route_net, swap and knot left open. Each iteration, every open net looks for its cheapest way through the loose
    routes of other nets (a ghost search: crossing another net's loose route costs the present-sharing price, which
    grows each iteration; pinned taps, joins and power tracks are walls). The cells where it had to cross get a history
    price that every net pays in every later search, the routes in the way are pulled, the open net is laid, and the
    pulled nets are laid again under the history price (somewhere else if they can). Nets that cannot get back in are
    the open nets of the next iteration. Stops when nothing is open, at the iteration cap or the time cap, and ends on
    the iteration with the fewest open connections. Settings (environment):
      EROUTE_RRR_ITERS (30)  iterations   EROUTE_RRR_S (900) seconds   EROUTE_RRR_HINC (3.0) history added per crossing
      EROUTE_RRR_P0 (8) present price at iteration 0, x EROUTE_RRR_PGROW (1.3) each iteration (cap 400)
      EROUTE_RRR_MAXBL (10) most routes one search may pull   EROUTE_RRR_SEED (7) order of the open nets"""
    import random
    iters = int(os.environ.get("EROUTE_RRR_ITERS", "30")); tmax = float(os.environ.get("EROUTE_RRR_S", "900"))
    hinc = float(os.environ.get("EROUTE_RRR_HINC", "3.0")); p0 = float(os.environ.get("EROUTE_RRR_P0", "8"))
    pgrow = float(os.environ.get("EROUTE_RRR_PGROW", "1.3")); maxbl = int(os.environ.get("EROUTE_RRR_MAXBL", "10"))
    t0 = time.time(); rng = random.Random(int(os.environ.get("EROUTE_RRR_SEED", "7"))); npw = [0, 0]
    gpow = float(os.environ.get("EROUTE_RRR_POWER", "4"))      # 0: power-pass joins stay walls
    relayable = lambda b: relayable_rec(W.dyn[b], gpow)
    if W.hist is None: W.hist = np.zeros((er.NL, W.NY, W.NX), np.float32)
    pres0, gp0, gw0 = W.pres, W.ghost_pins, W.ghost_power
    W.ghost_pins = True; W.ghost_power = gpow; sa0 = W.soft_anchor; W.soft_anchor = os.environ.get("EROUTE_RRR_ANCHOR", "1") == "1"
    openc = lambda ns: sum(max(W.pieces(m)[2] - 1, 0) for m in ns)
    touched = set(failed); cur = [m for m in failed if W.pieces(m)[2] > 1]
    best = (openc(cur), W.snapshot(), list(cur), -1); start = best[1]
    # guard: what hard copper joins at the start among the ends of the pinned joins negotiation may pull, the
    # terminal pads and the hot-loop pads of their nets must still be joined after every step and at the end
    gnets = sorted({rec["net"] for rec in W.dyn.values() if relayable_rec(rec, gpow)})
    gpts = guard_points(W, gnets, opt) if gnets else {}
    gbase = {m: hard_labels(W, m, gpts[m]) for m in gnets}
    nguard = [0]
    def guard_ok(ms):
        for m in ms:
            if m in gpts and guard_broken(W, m, gpts[m], gbase[m]): return False
        return True
    log("  rrr: start, %d nets open (%d connections)" % (len(cur), best[0]))
    idle = 0
    stuck = {}                            # net -> iterations with no way even through loose routes
    for it in range(iters):
        if not cur or time.time() - t0 > tmax: break
        W.pres = min(p0 * pgrow ** it, 400.0)
        rng.shuffle(cur)
        queue = list(cur); later = []; pulled = 0; fought = set()
        while queue:
            if time.time() - t0 > tmax: later += queue; break
            n = queue.pop(0)
            if W.pieces(n)[2] < 2: continue
            if join(W, n, opt): continue                 # room again (things moved): laid under the history price
            if n in fought: later.append(n); continue   # one ghost search and rip-up per net and iteration (no ping-pong)
            fought.add(n)
            win, lab, k, cu, thr = W.pieces(n)
            sizes = np.bincount(lab.ravel(), minlength=k + 1); order = [int(i) for i in np.argsort(sizes) if i > 0 and sizes[i] > 0]
            got = None
            for sp in order[:max(1, k - 1)]:
                res = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win, ghost=True)
                if res and res.get("cells"):
                    bl = [b for b in res.get("blockers", ()) if b in W.dyn and (not W.dyn[b]["meta"].get("pin") or relayable(b))]
                    if len(bl) <= maxbl and (got is None or len(bl) < len(got[1])): got = (sp, bl, res.get("hit", []))
                    if got and not got[1]: break
            if got is None:
                stuck[n] = stuck.get(n, 0) + 1; later.append(n); continue
            sp, bl, hit = got
            for (L, cy, cx) in hit:                       # the room fought over: dearer for everyone from now on
                W.hist[L, max(cy - 2, 0):cy + 3, max(cx - 2, 0):cx + 3] += hinc
            snap = W.snapshot()
            pw = [(W.dyn[b]["net"], W.dyn[b]["meta"], W.dyn[b]["items"]) for b in bl if W.dyn[b]["meta"].get("pin")]
            nets = sorted({W.dyn[b]["net"] for b in bl if not W.dyn[b]["meta"].get("pin")})
            W.rip(bl); pulled += len(bl)
            res = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win)
            if not (res and res.get("items")):
                if os.environ.get("EROUTE_DEBUG"): log("    rrr %s: no way after pulling %s" % (W.netname[n], sorted({W.netname[W.dyn[b]['net']] if b in W.dyn else '?' for b in bl} | {W.netname[snap[b]['net']] for b in bl if b in snap})))
                W.restore(snap); later.append(n); continue
            W.add_route(n, res["items"], dict(t=time.time(), rrr=it))
            if os.environ.get("EROUTE_DEBUG"): log("    rrr %s: laid, pulled %s" % (W.netname[n], sorted({W.netname[snap[b]['net']] for b in bl})))
            if pw and not all(power_relay(W, m, meta, items, opt) for m, meta, items in pw):
                W.restore(snap); later.append(n); npw[0] += 1; continue     # a power join that cannot be laid again: the step is undone
            if pw and not guard_ok({p_[0] for p_ in pw}):
                W.restore(snap); later.append(n); npw[0] += 1; nguard[0] += 1; continue   # laid again, but a terminal lost its copper: undone
            npw[1] += len(pw)
            for m in nets:
                touched.add(m)
                if m not in queue: queue.append(m)       # laid again in this iteration, after the open nets
            if W.pieces(n)[2] > 1: queue.append(n)
        cur = sorted({m for m in touched if W.pieces(m)[2] > 1})
        oc = openc(cur)
        log("  rrr iter %d: present %.1f, %d routes pulled, %d nets open (%d connections) %s, %.0f s" % (it, W.pres, pulled, len(cur), oc,
            ", ".join(W.netname[m].split("/")[-1] for m in cur[:8]), time.time() - t0))
        if oc < best[0]: best = (oc, W.snapshot(), list(cur), it)
        if oc == 0: break
        # nothing loose stands in the open nets' way (a board whose copper is all given): more rounds find the same
        idle = idle + 1 if pulled == 0 and oc >= best[0] else 0
        if idle >= 2: log("  rrr: no loose route to pull in two rounds, stopping"); break
    if openc(cur) > best[0]:
        W.restore(best[1])
    W.pres, W.ghost_pins, W.ghost_power, W.soft_anchor = pres0, gp0, gw0, sa0
    broken = [(m, guard_broken(W, m, gpts[m], gbase[m])) for m in gnets]
    broken = [(m, b) for m, b in broken if b]
    if broken:          # never expected (every step is checked): fail loudly and hand back the board as it came in
        for m, b in broken:
            log("RRR GUARD FAIL %s: %s no longer joined by copper to %s; negotiation undone" % (W.netname[m], b[0][0], b[0][1]))
        W.restore(start)
    elif gnets:
        log("  rrr guard: %d pinned-join nets, %d points, all still joined (%d steps undone by the guard)" % (len(gnets), sum(len(v) for v in gpts.values()), nguard[0]))
    left = sorted({m for m in touched if W.pieces(m)[2] > 1})
    log("  rrr: done, best at iteration %d: %d nets open (%d connections), %.0f s; power joins laid again %d, refused %d" % (best[3], len(left), openc(left), time.time() - t0, npw[1], npw[0]))
    return left

def route_all(W, nets, opt, log=print):
    stats = dict(routed=0, rips=0, ripcount={})
    queue = list(nets); failed = []; t0 = time.time(); it = 0
    stopf = os.environ.get("EROUTE_STOPFILE")   # touch this file to end the pass early: what is routed so far is kept and written
    while queue:
        if stopf and os.path.exists(stopf):
            log("  stop file found: %d nets left in the queue, %d failed so far; no second-chance steps" % (len(queue), len(failed)))
            failed += [m for m in queue if m not in failed]; release_whole(W)
            return [m for m in failed if W.pieces(m)[2] > 1], stats
        n = queue.pop(0); it += 1
        ok, ripped = route_net(W, n, opt, stats, log)
        for m in ripped:
            if m not in queue: queue.insert(0, m)
            if m in failed: failed.remove(m)
        if not ok:
            if n not in failed: failed.append(n)
            log("  FAIL %s (%d pieces left)" % (W.netname[n], W.pieces(n)[2]))
        if it % 25 == 0: log("  .. %d nets done, %d in queue, %d routes, %d rips, %d failed, %.0f s" % (it, len(queue), stats["routed"], stats["rips"], len(failed), time.time() - t0))
    release_whole(W)                      # escape reservations of the nets that are whole now are not needed
    # second chance for failed nets (things have moved); from here on the flow prices (--flow in a routing pass) are
    # off: a closed board comes before the last milliwatts. The flat --softpen prices stay: taking them off here
    # left more nets open on the tight December board (the swaps and knots found worse orders).
    if failed and W.flow is not None:
        log("  %d nets failed with the flow prices on: trying them without" % len(failed)); W.price_off = True
    if failed and ((er.STAIR > 0 and W.stair_on) or W.allpen is not None or W.netpen or W.plan is not None):
        log("  %d nets failed: trying them without the stair, hot-loop, quiet and route plan prices" % len(failed)); W.look_off = True
    seen = set()
    for n in list(failed):
        ok, ripped = route_net(W, n, opt, stats, log)
        if ok: failed.remove(n)
        for m in ripped:
            ok2, r2 = route_net(W, m, opt, stats, log); seen.update(r2)
            if not ok2 and m not in failed: failed.append(m)
    # a net pulled while a pulled net was laid again is open too (it was dropped here before: KiCad then found it
    # open after a pass that reported nothing failed)
    for m in sorted(seen):
        if W.pieces(m)[2] > 1 and m not in failed: failed.append(m)
    for rnd in range(2):
        for n in list(failed):
            if swap(W, n, opt, log=log): failed.remove(n); log("  swap closed %s" % W.netname[n])
    for n in list(failed):
        if n not in failed or W.pieces(n)[2] < 2: continue
        left = knot(W, n, opt, log)
        if left is None: continue
        for m in set(failed) | set(left):
            if W.pieces(m)[2] < 2 and m in failed: failed.remove(m)
            elif W.pieces(m)[2] > 1 and m not in failed: failed.append(m)
    if failed and os.environ.get("EROUTE_RRR") == "1":
        release_whole(W)
        failed = negotiate(W, failed, opt, log)
        openc = lambda ns: sum(max(W.pieces(m)[2] - 1, 0) for m in ns)
        keep = lambda: (openc(failed), W.snapshot(), {m: list(v) for m, v in W.resv.items()}, list(failed))
        best = keep() if failed and _esc_on() else None
        for rnd in range(2 if _esc_on() else 0):
            if not failed: break
            again = escape_step(W, failed, opt, log, lay=rnd > 0 and os.environ.get("EROUTE_ESC_LAY", "1") == "1")
            if again is None: break
            failed = negotiate(W, again, opt, log)
            if openc(failed) < best[0]: best = keep()
        if best is not None and openc(failed) > best[0]:
            # the escape steps left more open than before them: back to the best state (reservations too)
            W.restore(best[1]); W.resv = {}; W.Rs = None
            for m, its in best[2].items(): W.reserve(m, its)
            failed = best[3]; log("  escapes: no gain, back to %d connections open" % best[0])
        if os.environ.get("EROUTE_RRR_KEEPHIST") != "1": W.hist = None
    W.price_off = False; W.look_off = False
    return failed, stats

if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]; O = dict(x[2:].split("=", 1) if "=" in x else (x[2:], "1") for x in sys.argv[1:] if x.startswith("--"))
    d, base, out = os.path.abspath(a[0]), a[1], a[2]
    dump = "%s/%s.e.json" % (d, base)
    if not os.path.exists(dump) or os.path.getmtime(dump) < os.path.getmtime("%s/%s.kicad_pcb" % (d, base)):
        import shutil; shutil.copy(HERE + "/edump.py", d)
        subprocess.run(["bash", os.path.join(HERE, "..", "kicad.sh"), d, "python3 edump.py %s.kicad_pcb %s.e.json 2>&1 | grep -v swig" % (base, base)])
    W = er.World(dump)
    if "softpen" in O:             # --softpen=NET:LAYER INDEX:PRICE[,NET:LAYER:PRICE ...]   e.g. PACK_P:2:1.0,GND:5:1.0
        for sp_ in O["softpen"].split(","):
            nm, L, wt = sp_.rsplit(":", 2)
            if nm not in W.netid: print("softpen: no net %s on this board, ignored" % nm, flush=True); continue
            W.set_softpen(W.netid[nm], er.layer_index(L), float(wt))
    hp = O.get("hotpen", os.environ.get("EROUTE_HOTPEN", "0")).split(":")
    if float(hp[0]) > 0 and os.environ.get("BOARD_CONSTRAINTS") and os.path.exists(os.environ["BOARD_CONSTRAINTS"]):
        set_hotpen(W, os.environ["BOARD_CONSTRAINTS"], float(hp[0]), float(hp[1]) if len(hp) > 1 else 0.3, lambda s: print(s, flush=True))
    qp = float(O.get("quietpen", os.environ.get("EROUTE_QUIETPEN", "0")))
    if qp > 0 and os.environ.get("QUIET_AGG") and os.environ.get("QUIET_NETS") and "quiet" not in O:
        set_quietpen(W, os.environ["QUIET_AGG"], os.environ["QUIET_NETS"], qp, lambda s: print(s, flush=True))
    if "flow" in O:                # --flow=FILE[:K[:CAP[:KVIA[:PAR]]]]   price by the planned current (er.World.set_flow)
        fa = O["flow"].split(":"); fp_ = fa[0] if os.path.isabs(fa[0]) else os.path.join(d, fa[0])
        if os.path.exists(fp_):
            kw = dict(zip(("k", "cap", "kvia", "par"), [float(v) for v in fa[1:]]))
            print("flow prices from %s for %d nets %s" % (os.path.basename(fp_), len(W.set_flow(fp_, **kw)), kw or ""), flush=True)
        else: print("no flow map %s: tracks across the planned current are not priced" % fp_, flush=True)
    if os.path.exists(d + "/route_plan.txt"):      # order and prices by hand (eplan.py); no file: the fixed order below
        import eplan; eplan.load(W, d + "/route_plan.txt", lambda s: print(s, flush=True))
    if "fills" in O:
        F = json.load(open(O["fills"])); W.fill_override = {}
        for n in W.net_items: W.net_items[n] = [it for it in W.net_items[n] if it[0] != "Z"]
        for z in F["zones"]:
            L = er.LAYERS.index(z["layer"])
            if z["net"] in er.SOFTNETS and ((0 < L < er.NL - 1) or z["prio"] == 0 or z["name"].startswith("plane_")):
                W.fill_override.setdefault(W.netid[z["net"]], []).append((L, z["fill"]))
            elif z["net"] in W.netid:
                W.net_items.setdefault(W.netid[z["net"]], []).append(("Z", L, z["fill"]))     # hard pours as KiCad really filled them
    if "routes" in O: print("loaded %d earlier routes" % load_routes(W, O["routes"], "pin" in O))
    if "reopen" in O and os.path.exists(O["reopen"]): reopen(W, O["reopen"], lambda s: print(s, flush=True))
    only = re.compile(O["only"]) if "only" in O else None; skip = re.compile(O["skip"]) if "skip" in O else None
    opt = dict(w=float(O.get("w", 0.2)), neck=float(O.get("neck", 0.15)), layers=er.layer_list(O["layers"]) if "layers" in O else er.ROUTE_LAYERS,
               rips=int(O.get("rips", 400)), maxrip=int(O.get("maxrip", 4)))
    nets = []
    for n, nm in W.netname.items():
        if (only and not only.search(nm)) or (skip and skip.search(nm)): continue
        if W.net_window(n) is None: continue
        k = W.pieces(n)[2]
        if k > 1: nets.append(n)
    def key(n):
        c = W.cls.get(n, "")
        rank = 0 if "Kelvin" in c else 1 if "GateDrive" in c else 3 if W.netname[n] in er.SOFTNETS else 2
        return (rank, net_span(W, n)) if W.plan is None else (W.plan.rank(n), rank, net_span(W, n))
    nets.sort(key=key)
    if "taps" in O:
        print("taps: %d laid, %d failed" % tap_pass(W, O["taps"], opt, lambda s: print(s, flush=True)), flush=True)
    if "alone" in O:               # --alone: after the taps and joins, test every net on its own; no routing
        t0 = time.time(); pw = set()
        if os.path.exists(d + "/terms.json"): pw = set(json.load(open(d + "/terms.json")))
        sig = [n for n in nets if W.netname[n] not in pw and W.netname[n] not in er.SOFTNETS]
        bad = alone_check(W, sig, opt)
        for n, k, why in bad:
            pads = sorted({"%s.%s" % (q["ref"], q["num"]) for q in W.D["pads"] if q.get("net") == W.netname[n]})
            print("  SHUT IN %s (%d pieces; pads %s): %s" % (W.netname[n], k, " ".join(pads[:8]) + (" ..." if len(pads) > 8 else ""),
                  "opens when lifted: " + "; ".join(why) if why else "no path even with every tap and join lifted: parts or planned power copper in the way (a later pass routes on the pours as KiCad fills them and may still close it; look at the spot)"), flush=True)
        print("alone: %d signal nets tested one at a time, %d shut in, %.0f s" % (len(sig), len(bad), time.time() - t0), flush=True)
        save_routes(W, "%s/%s.routes.json" % (d, out)); sys.exit(0)
    if "power" in O:
        T = json.load(open(O["power"] if O["power"] != "1" else d + "/terms.json"))
        dn, fl = power_pass(W, T, opt, lambda s: print(s, flush=True))
        print("power pass: %d joins, %d failed" % (dn, len(fl)), flush=True)
        if os.environ.get("EROUTE_POWER_VIAS") == "1":      # parallel vias for the wide joins, before the signals (evias.py)
            import evias; evias.multiply(W, [r_ for r_ in W.dyn.values() if r_["meta"].get("power")], log=lambda s_: print(s_, flush=True))
        nets = [n for n in nets if W.pieces(n)[2] > 1]
    if not any(k in O for k in ("quiet", "retree", "improve")):     # coupled pairs (pairs.py): after taps and power, before kept routes and signals
        import pairs
        if pairs.pair_pass(W, opt, lambda s: print(s, flush=True), O.get("pairs"))[0]:
            nets = [n for n in nets if W.pieces(n)[2] > 1]
    dropped = drop_nets(list(W.netname.values()), O["drop"]) if "drop" in O else ()
    if "keep" in O and os.path.exists(O["keep"]):
        keep_routes(W, O["keep"], lambda s: print(s, flush=True), onew=opt["w"] if abs(opt["w"] - opt["neck"]) < 1e-6 and opt["w"] < 0.2 else None, drop=dropped)
        nets = [n for n in nets if W.pieces(n)[2] > 1]
    if "quiet" in O:               # --quiet=AGGRESSORS;;QUIET: no routing; move quiet nets away from switching copper
        open0 = {n: W.pieces(n)[2] for n in nets}
        ag, qn = O["quiet"].split(";;", 1)
        quiet(W, opt, ag, qn, json.load(open(O["fills"])) if "fills" in O else None, lambda s: print(s, flush=True))
        worse = [W.netname[n] for n in W.netname if W.net_window(n) is not None and W.pieces(n)[2] > open0.get(n, 1)]
        print("quiet: nets more open than before: %s" % (worse or "none"))
        save_routes(W, "%s/%s.routes.json" % (d, out))
        if "noapply" not in O: subprocess.run(["bash", HERE + "/eapply.sh", d, base, "%s/%s.routes.json" % (d, out), out])
        sys.exit(0)
    W.stair_on = any(k in O for k in ("retree", "improve", "quiet")) or os.environ.get("EROUTE_STAIR_PASSES") == "1"
    W.exit_on = any(k in O for k in ("retree", "improve")) or os.environ.get("EROUTE_EXIT_PASSES") == "1"
    if "retree" in O:              # --retree: no routing; nets with several routes drawn again as one tree
        open0 = {n: W.pieces(n)[2] for n in nets}
        retree(W, opt, lambda s: print(s, flush=True))
        worse = [W.netname[n] for n in W.netname if W.net_window(n) is not None and W.pieces(n)[2] > open0.get(n, 1)]
        print("retree: nets more open than before: %s" % (worse or "none"))
        save_routes(W, "%s/%s.routes.json" % (d, out))
        if "noapply" not in O: subprocess.run(["bash", HERE + "/eapply.sh", d, base, "%s/%s.routes.json" % (d, out), out])
        sys.exit(0)
    if "improve" in O:             # --improve[=FLOOR]: no routing; re-lay the dearest routes under the sheet prices
        open0 = {n: W.pieces(n)[2] for n in nets}
        improve(W, opt, lambda s: print(s, flush=True), floor=float(O["improve"]) if O["improve"] != "1" else 40.0)
        worse = [W.netname[n] for n in W.netname if W.net_window(n) is not None and W.pieces(n)[2] > open0.get(n, 1)]
        print("improve: nets more open than before: %s" % (worse or "none"))
        save_routes(W, "%s/%s.routes.json" % (d, out))
        if "noapply" not in O: subprocess.run(["bash", HERE + "/eapply.sh", d, base, "%s/%s.routes.json" % (d, out), out])
        sys.exit(0)
    if os.path.exists(d + "/terms.json"):
        opt["terms"] = json.load(open(d + "/terms.json")); opt["power_nets"] = set(opt["terms"])
    if os.environ.get("BOARD_CONSTRAINTS") and os.path.exists(os.environ["BOARD_CONSTRAINTS"]):
        hl_ = json.load(open(os.environ["BOARD_CONSTRAINTS"])).get("hot_loops", {})
        opt["hotrefs"] = sorted({c for v in hl_.values() for c in v.get("caps", [])} | {t.split(".")[0] for v in hl_.values() for t in v.get("switch_pins", [])})
    if _esc_on():
        if W.resv: print("escapes: %d kept from the pass before" % len(W.resv), flush=True)
        elif os.environ.get("EROUTE_ESC_EARLY") == "1": reserve_escapes(W, opt, lambda s_: print(s_, flush=True))
    need = sum(W.pieces(n)[2] - 1 for n in nets)
    print("nets to route: %d, connections: %d" % (len(nets), need), flush=True)
    t0 = time.time()
    failed, stats = route_all(W, nets, opt, lambda s: print(s, flush=True))
    left = sum(W.pieces(n)[2] - 1 for n in failed)
    print("routed %d connections, %d rips, %d nets failed (%d connections open) in %.0f s" % (stats["routed"], stats["rips"], len(failed), left, time.time() - t0))
    for n in failed: print("  open: %s (%d pieces)" % (W.netname[n], W.pieces(n)[2]))
    save_routes(W, "%s/%s.routes.json" % (d, out))
    if "noapply" not in O:
        subprocess.run(["bash", HERE + "/eapply.sh", d, base, "%s/%s.routes.json" % (d, out), out])

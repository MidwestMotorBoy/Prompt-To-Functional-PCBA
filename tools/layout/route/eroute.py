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
  --layers=0,2,3,5  routing layers (0 F, 1 In1, 2 In2, 3 In3, 4 In4, 5 B)
  --improve[=FLOOR] with --routes and --flow / --softpen on a routed board: no routing; pull each loose route that pays
                    more than FLOOR (default 40) under the sheet prices, dearest first, and lay it again with the
                    prices on; keep the new one only when it pays clearly less, else put the old one back (improve)
  --pin             earlier routes are fixed
  --reopen=FILE     a KiCad DRC report (.drc.json) of the board those earlier routes made: where KiCad reports a
                    connection open on a net this router counts as whole, the routes ending there are pulled and
                    laid again
  --keep=FILE       after the taps and power joins: lay the loose routes of an earlier result (a routes.json) again wherever they are
                    still legal and still join two pieces of their net; the rest is routed as usual (keep_routes)
  --taps=FILE       first lay the Kelvin taps listed in FILE (see tap_pass); these stay pinned
  --alone           after the taps and joins, test every signal net on its own (alone_check), print the ones that
                    are shut in and stop: no routing, no KiCad (layout.sh joins)
  --power[=terms.json]  first join the power pieces (pads that carry current) with wide tracks; these stay pinned"""
import sys, os, re, json, time, subprocess, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import er

def load_routes(W, path, pin=False):
    J = json.load(open(path)); n = 0
    W.voids += [v for v in J.get("voids", []) if (v["x"], v["y"]) not in {(u["x"], u["y"]) for u in W.voids}]
    for r in J["routes"]:
        nid = W.netid[r["net"]]
        rid = W.add_route(nid, [tuple(it) for it in r["items"]], dict(r.get("meta", {}), pin=pin or r.get("meta", {}).get("pin", False)))
        n += 1
    return n

def keep_routes(W, path, log=print, onew=None):
    """--keep: lay the loose routes of an earlier result again where they still fit. A route is kept when every track
    and via of it is legal against the board as it stands now (parts, planned and hand copper, taps, power joins and
    the routes kept before it) and it still joins two pieces of its net; everything else is left to the router.
    Kept routes stay rip-able. Pinned routes of the file (taps, joins, power) are not taken: this pass lays its own."""
    J = json.load(open(path)); kept = tot = 0; cand = []; why = {}; rew = [0]
    for r in J["routes"]:
        m = r.get("meta", {})
        if m.get("pin") or m.get("tap") or m.get("join") or m.get("power") or not r.get("items"): continue
        tot += 1; n = W.netid.get(r["net"])
        if n is None or W.net_window(n) is None: why[r["net"]] = "net not on this board"; continue
        its = [tuple(it) for it in r["items"]]
        if onew:                              # one signal width: the two-width tracks of an older result come down to it
            nw = sum(1 for it in its if it[0] == "T" and onew + 0.004 < it[6] <= 0.2 + 0.004)
            if nw: rew[0] += nw; its = [it[:6] + (onew,) if it[0] == "T" and onew + 0.004 < it[6] <= 0.2 + 0.004 else it for it in its]
        cand.append((n, its, m))
    def legal(n, items):
        x0, y0, x1, y1 = W._items_bbox(items, 0.6)
        X0w, Y0w = W.X0 + x0 * er.G, W.Y0 + y0 * er.G
        os_ = np.minimum(W.As.other(n, y0, y1, x0, x1), W.Ad.other(n, y0, y1, x0, x1))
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
                if (os_.min(axis=0)[mk > 0] < er.CLR + it[4] / 2 - 0.004).any() or (hole[mk > 0] < 0.2 + it[5] / 2 - 0.004).any() or W.ko_via[y0:y1, x0:x1][mk > 0].any(): return False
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
        sup, ret = norm(hl["supply"]), norm(hl["ret"]); sw = hl["switch_pins"][0].split(".")[0]
        for q in by.get(sw, []):
            if q.get("net") in W.netid: free.add(W.netid[q["net"]])
        swp = [c for q in by.get(sw, []) if q.get("net") in (sup, ret) for shp in q["shapes"].values() for sh in shp for c in sh["ring"]]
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
    hotpay = lambda recs: sum(route_price(W, r, hot_only=True) for r in recs) if W.allpen is not None else 0.0
    cand = sorted(((shape([W.dyn[r] for r in rids]), n) for n, rids in by.items() if len(rids) >= 3 or steps([W.dyn[r] for r in rids]) >= 2 or hotpay([W.dyn[r] for r in rids]) > 20), reverse=True)
    h0 = sum(hotpay([W.dyn[r] for r in rids]) for rids in by.values())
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
                         or (hotpay(old) > 20 and hotpay(new) < 0.7 * hotpay(old) and mm(new) <= 1.5 * mm(old) + 2.0))   # out of a hot loop's area
        take = better and W.pieces(n)[2] <= k0 and sum(route_price(W, r2) for r2 in new) <= p0 + 5.0
        if os.environ.get("EROUTE_DEBUG"): log("  retree %-28s shape %6.1f -> %s%s" % (W.netname[n], sh0, "%6.1f" % shape(new) if ok else "no path", "" if take else " (old routes back)"))
        if take: kept += 1; s0 += sh0; s1 += shape(new)
        else: W.restore(snap)
    st1 = sum(steps([rec]) for rec in W.dyn.values() if not rec["meta"].get("pin") and W.netname[rec["net"]] not in er.SOFTNETS)
    log("retree: %d nets with stair steps or 3 or more routes drawn again, %d kept (shape %.0f -> %.0f), stair steps %d -> %d, paid in hot-loop areas %.0f -> %.0f, %.0f s" % (done, kept, s0, s1, st0, st1, h0, sum(hotpay([rec]) for rec in W.dyn.values() if not rec["meta"].get("pin") and W.netname[rec["net"]] not in er.SOFTNETS), time.time() - t0))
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
            w = 0.4 if I <= 1.0 else 0.8 if I <= 2.0 else 1.2
            res = None
            for neck in ([0.25] if w <= 0.4 else [0.4, 0.25, 0.2]):
                res = W.connect(n, src_piece=sp, w=w, neck=neck, layers=opt["layers"], win=win, only_target=[p for p in cur if p != sp],
                                lcost=(1.0, 9, 2.2, 2.2, 9, 1.0), via_cost=120.0, narrow_pen=4.0, pref=(0, 0, 0, 0, 0, 0))
                if res and res.get("items"): break
            ln = sum(math.hypot(it[4] - it[2], it[5] - it[3]) for it in res["items"] if it[0] == "T") if res and res.get("items") else 0
            if sp not in ser and ln > 4.0:
                bad.add((int(sizes[sp]), round(I, 2))); log("  power %s: a capacitor %.1f mm from its net's copper is left to the signal pass" % (net, ln)); continue
            if res and res.get("items"):
                W.add_route(n, res["items"], dict(pin=True, power=I)); done += 1
                log("  power %s: %.1f A piece joined, %.1f mm, %d vias, widths %s" % (net, I, ln, sum(1 for it in res["items"] if it[0] == "V"), sorted({it[6] for it in res["items"] if it[0] == "T"})))
            else:
                bad.add((int(sizes[sp]), round(I, 2))); failed.append((net, I)); log("  power %s: NO PATH for a %.1f A piece" % (net, I))
    return done, failed

def tap_pass(W, path, opt, log=print):
    """Kelvin taps (place/taps.txt): 'NET x,y REF.PAD [layers]' = a thin track of NET from pad REF.PAD to the tap via at
    x, y (a hand via at the inner edge of the shunt pad), arriving on an inner layer (default In3; '2,3' for In2 or In3)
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
        if "@" in nm: nm = os.environ.get("NET_AT_FMT", "/USB Port %s/%s") % (nm.split("@")[1], nm.split("@")[0])
        m = [x for x in W.netid if x == nm or x.endswith("/" + nm)]
        if len(m) != 1: log("  tap: net %s matches %s" % (a[0], m)); bad += 1; continue
        n = W.netid[m[0]]; tx, ty = xy(a[1])
        if join:
            # 'join NET x,y LAYERS W': the piece of NET that has copper at x, y is joined to the rest of the net on the
            # given layers only (5 = B.Cu), at width W; pinned. For a power pin that must leave on one layer.
            ls = tuple(int(v) for v in a[2].split(",")); wj = float(a[3])
            win, lab, k, cu, thr = W.pieces(n); x0, y0, x1, y1 = win; cx, cy = W.cell(tx, ty)
            sp = max(int(lab[L, cy - y0, cx - x0]) for L in range(er.NL))
            res = None
            if k < 2: log("  join %s at %s: already one piece" % (a[0], a[1])); ok += 1; continue
            for neck in (min(wj, 0.4), 0.25):
                res = W.connect(n, src_piece=sp, w=wj, neck=neck, layers=ls, win=win, narrow_pen=4.0, pref=(0,) * 6, lcost=(1.0,) * 6) if sp and k > 1 else None
                if res and res.get("items"): break
            if res and res.get("items"):
                W.add_route(n, res["items"], dict(pin=True, join=a[1], jl=list(ls), jw=wj)); ok += 1
                log("  join %s at %s: %.1f mm, widths %s" % (a[0], a[1], sum(math.hypot(it[4] - it[2], it[5] - it[3]) for it in res["items"] if it[0] == "T"), sorted({it[6] for it in res["items"] if it[0] == "T"})))
            else: bad += 1; log("  join %s at %s: NO PATH" % (a[0], a[1]))
            continue
        ref, num = a[2].split(".")
        tl = tuple(int(v) for v in a[3].split(",")) if len(a) > 3 else (3,)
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

def power_relay(W, m, meta, items, k0, opt):
    """Lay a pulled power-pass join of net m again (pinned, the width it had, the power pass's prices) until m is back
    to k0 pieces. False when it cannot be done."""
    w = max([it[6] for it in items if it[0] == "T"] or [0.4])
    ls, lc, necks = opt["layers"], (1.0, 9, 2.2, 2.2, 9, 1.0), ([0.25] if w <= 0.4 else [0.4, 0.25, 0.2])
    if meta.get("join"):                 # a routes.txt join: its own layers and width, as tap_pass lays it
        w = meta["jw"]; ls = tuple(meta["jl"]); lc = (1.0,) * 6; necks = (min(w, 0.4), 0.25)
    if W.pieces(m)[2] <= k0:
        # the net looks whole without it (joined through the planes): the join still carries current (a capacitor's
        # ground to its loop), and there is no piece to aim a new one at. Refused: the step that pulled it is undone
        return False
    for _ in range(4):
        win, lab, k, cu, thr = W.pieces(m)
        if k <= k0: return True
        sizes = np.bincount(lab.ravel(), minlength=k + 1); order = [int(i) for i in np.argsort(sizes) if i > 0 and sizes[i] > 0]
        res = None
        for sp in order[:max(1, k - 1)]:
            for neck in necks:
                res = W.connect(m, src_piece=sp, w=w, neck=neck, layers=ls, win=win, lcost=lc,
                                via_cost=120.0, narrow_pen=4.0, pref=(0, 0, 0, 0, 0, 0))
                if res and res.get("items"): break
            if res and res.get("items"): break
        if not (res and res.get("items")): return False
        W.add_route(m, res["items"], dict(meta, pin=True, rrr_relaid=True))
    return W.pieces(m)[2] <= k0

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
    relayable = lambda b: er.relayable(W.dyn[b]["meta"]) and gpow > 0
    if W.hist is None: W.hist = np.zeros((er.NL, W.NY, W.NX), np.float32)
    pres0, gp0, gw0 = W.pres, W.ghost_pins, W.ghost_power
    W.ghost_pins = True; W.ghost_power = gpow; sa0 = W.soft_anchor; W.soft_anchor = os.environ.get("EROUTE_RRR_ANCHOR", "1") == "1"
    openc = lambda ns: sum(max(W.pieces(m)[2] - 1, 0) for m in ns)
    touched = set(failed); cur = [m for m in failed if W.pieces(m)[2] > 1]
    best = (openc(cur), W.snapshot(), list(cur), -1)
    log("  rrr: start, %d nets open (%d connections)" % (len(cur), best[0]))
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
            pk0 = {m: W.pieces(m)[2] for m in {p_[0] for p_ in pw}}
            nets = sorted({W.dyn[b]["net"] for b in bl if not W.dyn[b]["meta"].get("pin")})
            W.rip(bl); pulled += len(bl)
            res = W.connect(n, src_piece=sp, w=opt["w"], neck=opt["neck"], layers=opt["layers"], win=win)
            if not (res and res.get("items")):
                if os.environ.get("EROUTE_DEBUG"): log("    rrr %s: no way after pulling %s" % (W.netname[n], sorted({W.netname[W.dyn[b]['net']] if b in W.dyn else '?' for b in bl} | {W.netname[snap[b]['net']] for b in bl if b in snap})))
                W.restore(snap); later.append(n); continue
            W.add_route(n, res["items"], dict(t=time.time(), rrr=it))
            if os.environ.get("EROUTE_DEBUG"): log("    rrr %s: laid, pulled %s" % (W.netname[n], sorted({W.netname[snap[b]['net']] for b in bl})))
            if pw and not all(power_relay(W, m, meta, items, pk0[m], opt) for m, meta, items in pw):
                W.restore(snap); later.append(n); npw[0] += 1; continue     # a power join that cannot be laid again: the step is undone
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
    if openc(cur) > best[0]:
        W.restore(best[1])
    W.pres, W.ghost_pins, W.ghost_power, W.soft_anchor = pres0, gp0, gw0, sa0
    left = sorted({m for m in touched if W.pieces(m)[2] > 1})
    log("  rrr: done, best at iteration %d: %d nets open (%d connections), %.0f s; power joins laid again %d, refused %d" % (best[3], len(left), openc(left), time.time() - t0, npw[1], npw[0]))
    return left

def route_all(W, nets, opt, log=print):
    stats = dict(routed=0, rips=0, ripcount={})
    queue = list(nets); failed = []; t0 = time.time(); it = 0
    while queue:
        n = queue.pop(0); it += 1
        ok, ripped = route_net(W, n, opt, stats, log)
        for m in ripped:
            if m not in queue: queue.insert(0, m)
            if m in failed: failed.remove(m)
        if not ok:
            if n not in failed: failed.append(n)
            log("  FAIL %s (%d pieces left)" % (W.netname[n], W.pieces(n)[2]))
        if it % 25 == 0: log("  .. %d nets done, %d in queue, %d routes, %d rips, %d failed, %.0f s" % (it, len(queue), stats["routed"], stats["rips"], len(failed), time.time() - t0))
    # second chance for failed nets (things have moved); from here on the flow prices (--flow in a routing pass) are
    # off: a closed board comes before the last milliwatts. The flat --softpen prices stay: taking them off here
    # left more nets open on the tight December board (the swaps and knots found worse orders).
    if failed and W.flow is not None:
        log("  %d nets failed with the flow prices on: trying them without" % len(failed)); W.price_off = True
    if failed and ((er.STAIR > 0 and W.stair_on) or W.allpen is not None or W.netpen):
        log("  %d nets failed: trying them without the stair, hot-loop and quiet prices" % len(failed)); W.look_off = True
    for n in list(failed):
        ok, ripped = route_net(W, n, opt, stats, log)
        if ok: failed.remove(n)
        for m in ripped:
            ok2, _ = route_net(W, m, opt, stats, log)
            if not ok2 and m not in failed: failed.append(m)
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
        failed = negotiate(W, failed, opt, log)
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
            nm, L, wt = sp_.rsplit(":", 2); W.set_softpen(W.netid[nm], int(L), float(wt))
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
    opt = dict(w=float(O.get("w", 0.2)), neck=float(O.get("neck", 0.15)), layers=tuple(int(v) for v in O.get("layers", "0,2,3,5").split(",")),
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
        return (rank, net_span(W, n))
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
        nets = [n for n in nets if W.pieces(n)[2] > 1]
    if "keep" in O and os.path.exists(O["keep"]):
        keep_routes(W, O["keep"], lambda s: print(s, flush=True), onew=opt["w"] if abs(opt["w"] - opt["neck"]) < 1e-6 and opt["w"] < 0.2 else None)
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

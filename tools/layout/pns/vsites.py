"""vsites.py <board.e.json> <board.drc.json> [--json=out.json] [--protect=nets.json] [--protect-classes=A,B]
             [--k=6] [--reach=2.0] [--nets=a,b]
Via sites for the open connections PNS cannot finish on one layer, with the kit router's own rules (route/er.py), no
KiCad. For every open signal connection KiCad's DRC lists (kicad-cli JSON) and every end of it that is an SMD pad:

  sites   escape paths pad -> short 0.15 mm stub -> via on the pad's layer (route/eroute.py escape_cands laid exact,
          as EROUTE_ESC lays them), out of each side of the pad; a via may not sit in another net's pour (hard pours),
          a hot-loop area (BOARD_CONSTRAINTS hot_loops, eroute.set_hotpen), a keep-out, or nearer than the rules to any
          copper; ranked by length, one per 0.3 mm spot, the best K kept;
  reach   for each of those sites: the stub and via laid as the net's copper, then the router's own search
          (World.connect, layers F, In2, In3, B, every other net's copper a wall) for the rest of the way: the layer it
          takes, the vias it needs and its length; when no single site gets through, the best site of each end
          together (a via at both ends).

A pad end with no site at all is a placement finding: 'NOSITE <ref.pad>: needs placement change near <REF>' (with
what blocks its sites, as `layout.sh sites` words it). Prints one block per connection; --json writes everything
pns_close.py needs for its via step (stub tracks, via, the router's path, the layer to finish on)."""
import sys, os, json, math, time, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "route")); sys.path.insert(0, os.path.join(HERE, "..", "place"))
import numpy as np

A = {kv[0].replace("-", "_"): kv[1] for kv in (x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)}
POS = [x for x in sys.argv[1:] if not x.startswith("--")]
K = int(A.get("k", "6")); REACH = float(A.get("reach", "2.0")); SIGW = float(A.get("w", "0.15"))
PROTECT = set(json.load(open(A["protect"]))) if A.get("protect") else set()
PCLS = set(A.get("protect_classes", "HighCurrent,Power,GND").split(","))
POURS = A.get("pours", os.environ.get("PNS_VIA_POURS", "0")) == "1"   # sites inside other nets' pours too (the refill gives way)
ONLY = set(A["nets"].split(",")) if A.get("nets") else None
SIG_LAYERS = tuple(int(x) for x in A.get("layers", "0,2,3,5").split(","))

import er, eroute
SOFT_OK = set(er.SOFTNETS)        # plane nets: a via through their sheet is every via's lot
from scipy import ndimage

def log(*a): print(*a, flush=True)

def parse_end(it):
    s = it["description"]; kind = s.split(" ", 1)[0].lower()
    on = s.split(" on ", 1)[1] if " on " in s else ""
    return dict(kind=kind, x=it["pos"]["x"], y=it["pos"]["y"], layer=on.split(" ")[0].rstrip(","), desc=s)

def open_conns(path):
    out = []
    for u in json.load(open(path)).get("unconnected_items", []):
        if len(u["items"]) != 2: continue
        a, b = (parse_end(i) for i in u["items"]); s = u["items"][0]["description"]
        out.append(dict(net=s[s.find("[") + 1:s.find("]")], a=a, b=b))
    return out

def main():
    t0 = time.time()
    D = json.load(open(POS[0]))
    D["zones"] = [z for z in D["zones"] if z["name"]]     # teardrops (unnamed zones KiCad adds): they hug their own pad or track
    W = er.World(D, verbose=False)            # pours give way (the router's own view); a site that cuts one is marked
    W.esc_lay = True                         # escapes off the grid, exact clearances (as EROUTE_ESC lays them)
    con = os.environ.get("BOARD_CONSTRAINTS")
    if con and os.path.exists(con):
        eroute.set_hotpen(W, con, log=lambda *a: None)
    hot = W.allpen[0] > 0 if W.allpen is not None else np.zeros((W.NY, W.NX), bool)
    Wb = [None]
    def bare():
        """the same board with the routed signal copper taken off (pads, pours and power copper stay): is a pin with
        no site boxed by the placement, or only by the routes laid round it?"""
        if Wb[0] is None:
            keep = lambda nm: nm in PROTECT or bool(set(D["netclass"].get(nm, "Default").split(",")) & PCLS) or nm in er.SOFTNETS
            Db = dict(D, tracks=[t for t in D["tracks"] if keep(t["net"])], vias=[v for v in D["vias"] if keep(v["net"])])
            Wb[0] = er.World(Db, verbose=False); Wb[0].esc_lay = True
            if con and os.path.exists(con): eroute.set_hotpen(Wb[0], con, log=lambda *a: None)
        return Wb[0]
    padsof = collections.defaultdict(list)
    for p in D["pads"]:
        if p["net"]: padsof[p["net"]].append(p)
    fpc = {f["ref"]: f for f in D["fps"]}
    out = []
    for c in open_conns(POS[1]):
        nm = c["net"]
        if ONLY is not None and nm not in ONLY: continue
        if not nm or nm in PROTECT or nm not in W.netid: continue
        if set(D["netclass"].get(nm, "Default").split(",")) & PCLS: continue
        if c["a"]["kind"] == "zone" or c["b"]["kind"] == "zone": continue
        n = W.netid[nm]; rec = dict(net=nm, a=c["a"], b=c["b"], ends=[])
        log("%s  (%s  |  %s)" % (nm, c["a"]["desc"][:60], c["b"]["desc"][:60]))
        for ei, e in enumerate((c["a"], c["b"])):
            er_ = dict(end="ab"[ei], kind=e["kind"], layer=e["layer"], x=e["x"], y=e["y"], sites=[])
            rec["ends"].append(er_)
            if e["kind"] not in ("pad", "teardrop"):
                log("  %s: %s on %s at %.2f,%.2f (not a pad: reached by the router's search)" % ("ab"[ei], e["kind"], e["layer"], e["x"], e["y"])); continue
            p = min(padsof[nm], key=lambda q: math.hypot(q["x"] - e["x"], q["y"] - e["y"]))
            if math.hypot(p["x"] - e["x"], p["y"] - e["y"]) > 1.5 or max(p["drill"]) > 0:
                log("  %s: %s (drilled or no pad there: on every layer)" % ("ab"[ei], e["desc"][:50])); er_["kind"] = "through"; continue
            er_.update(ref=p["ref"], pad=p["num"], px=p["x"], py=p["y"])
            allsites = pad_sites(W, n, p, fpc.get(p["ref"]), hot)
            sites = [s for s in allsites if not (set(s["pours"]) - SOFT_OK)] if not POURS else allsites
            er_["sites"] = sites; er_["n_sites"] = len(sites); er_["n_pour_sites"] = len(allsites) - len(sites)
            if not sites:
                pn_ = sorted({x for s in allsites for x in s["pours"]})
                why = blockers(W, n, p, D)
                Wbb = bare(); bs = [s for s in pad_sites(Wbb, n, p, fpc.get(p["ref"]), Wbb.allpen[0] > 0 if Wbb.allpen is not None else hot) if POURS or not (set(s["pours"]) - SOFT_OK)]
                if bs:
                    fence = fence_nets(D, nm, bs[:8])
                    er_["fenced"] = "FENCED %s.%s (%s) at %.2f,%.2f: no via site on the routed board, %d on the placement alone: the routes of %s take them (rip up and reroute those)" % (
                        p["ref"], p["num"], nm.split("/")[-1], p["x"], p["y"], len(bs), ", ".join(x.split("/")[-1] for x in fence[:6]) or "other nets")
                    log("  " + er_["fenced"]); continue
                er_["nosite"] = "NOSITE %s.%s (%s) at %.2f,%.2f: no legal via site within %.1f mm on %s (%s)%s: needs placement change near %s" % (
                    p["ref"], p["num"], nm.split("/")[-1], p["x"], p["y"], REACH, sorted(p["shapes"])[0], why,
                    ("; %d more only inside pours of %s (PNS_VIA_POURS=1 tries them)" % (len(allsites), ", ".join(x.split("/")[-1] for x in pn_))) if allsites else "", p["ref"])
                log("  " + er_["nosite"]); continue
            log("  %s: %s.%s on %s, %d via sites within %.1f mm (nearest %.2f mm)%s" % ("ab"[ei], p["ref"], p["num"], sorted(p["shapes"])[0], len(sites), REACH, sites[0]["dist"],
                ", %d more inside other nets' pours" % er_["n_pour_sites"] if er_["n_pour_sites"] else ""))
        # reach: the router's search from each site (best first), then a via at both ends
        tried = []
        for er_ in rec["ends"]:
            for s in er_["sites"][:K]:
                r = reach(W, n, [s]); s["reach"] = r; tried.append(r is not None)
                log("    via %.3f,%.3f (%.2f mm out%s): %s" % (s["via"][0], s["via"][1], s["dist"], (", in pours of " + ",".join(x.split("/")[-1] for x in s["pours"])) if s["pours"] else "", describe(r)))
        ea, eb = rec["ends"]
        if ea["sites"] and eb["sites"]:
            r = reach(W, n, [ea["sites"][0], eb["sites"][0]]); rec["both"] = r
            log("    vias at both ends %.2f,%.2f + %.2f,%.2f: %s" % (ea["sites"][0]["via"][0], ea["sites"][0]["via"][1], eb["sites"][0]["via"][0], eb["sites"][0]["via"][1], describe(r)))
        # with no via drop: the router's own search from the start (what it left open)
        rec["direct"] = reach(W, n, [])
        log("    no via drop (router's search as the board stands): %s" % describe(rec["direct"]))
        out.append(rec)
    log("VSITES %d connections | %.0f s" % (len(out), time.time() - t0))
    if A.get("json"): json.dump(out, open(A["json"], "w"), indent=1)

def describe(r):
    if r is None: return "no way through"
    if r.get("done"): return "already joined"
    ls = sorted({er.LAYERS[it[1]] for it in r["items"] if it[0] == "T"})
    return "reached on %s, %d more via, %.1f mm" % ("+".join(ls) or "-", sum(1 for it in r["items"] if it[0] == "V"), r["len"])

def pad_sites(W, n, p, f, hot):
    """legal stub + via escapes of pad p (every side), one per 0.3 mm spot, shortest first"""
    L = er.LAYERS.index(sorted(p["shapes"])[0]) if "F.Cu" not in p["shapes"] else 0
    b = p["box"]; P = (p["x"], p["y"]); allQ, allC = [], []
    for ax in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)):
        hl = (b[2] - b[0]) / 2 if ax[1] == 0 else (b[3] - b[1]) / 2
        pin = dict(n=n, p=p, L=L, ax=ax, P=P, E=(P[0] + ax[0] * hl, P[1] + ax[1] * hl), part_xy=(f["x"], f["y"]) if f else P, name="%s.%s" % (p["ref"], p["num"]))
        try: Q, C = eroute.escape_cands(W, pin, REACH)
        except Exception as ex:
            log("    escape search failed (%s)" % ex); continue
        if len(C): allQ.append(Q); allC.append(C)
    if not allQ: return []
    Q = np.concatenate(allQ); C = np.concatenate(allC)
    # length of the stub as the cost; vias in a hot-loop area are out (the net's own loop excepted)
    keep = []
    for i in np.argsort(C, kind="stable"):
        q = Q[i]; v = q[3]; cx, cy = W.cell(v[0], v[1])
        if n not in W.allpen_free and hot[min(max(cy, 0), W.NY - 1), min(max(cx, 0), W.NX - 1)]: continue
        if any(math.hypot(v[0] - k["via"][0], v[1] - k["via"][1]) < 0.3 for k in keep): continue
        pts = [tuple(map(float, q[0]))]
        for j in (1, 2, 3):
            if math.hypot(q[j][0] - pts[-1][0], q[j][1] - pts[-1][1]) > 1e-4: pts.append(tuple(map(float, q[j])))
        ln = sum(math.hypot(pts[j + 1][0] - pts[j][0], pts[j + 1][1] - pts[j][1]) for j in range(len(pts) - 1))
        pz = set()
        for L2 in range(er.NL):
            z = int(W.znet[L2, cy, cx]); pz |= {z} if z >= 0 and z != n else set()
        for j in range(len(pts) - 1):
            for t in np.linspace(0, 1, 12):
                qx, qy = W.cell(pts[j][0] + t * (pts[j + 1][0] - pts[j][0]), pts[j][1] + t * (pts[j + 1][1] - pts[j][1]))
                z = int(W.znet[L, qy, qx]); pz |= {z} if z >= 0 and z != n else set()
        keep.append(dict(pours=sorted(W.netname.get(z, "?") for z in pz), L=L, layer=er.LAYERS[L], pts=[[round(x, 4), round(y, 4)] for x, y in pts], via=[round(float(v[0]), 4), round(float(v[1]), 4)], dist=round(ln, 3), cost=round(float(C[i]), 3)))
        if len(keep) >= 60: break
    keep.sort(key=lambda k: (len(k["pours"]) > 0, k["dist"]))
    return keep

def stub_items(s, w=SIGW):
    its = [("T", s["L"], s["pts"][j][0], s["pts"][j][1], s["pts"][j + 1][0], s["pts"][j + 1][1], w) for j in range(len(s["pts"]) - 1)]
    return its + [("V", -1, s["via"][0], s["via"][1], er.VIA_D, er.VIA_DRILL)]

def reach(W, n, sites):
    """lay the stubs + vias as routed copper of n; the router's search from the first site's piece (from the net's
    smallest piece when no site): None or dict(items, len, layer)"""
    snap = W.snapshot()
    try:
        for s in sites: W.add_route(n, stub_items(s))
        win = W.net_window(n, 4.0)
        if win is None: return None
        src = None
        if sites:
            win, lab, k, cu, thr = W.pieces(n, win)
            if k < 2: return dict(done=True, items=[], len=0)
            cx, cy = W.cell(*sites[0]["via"]); cx -= win[0]; cy -= win[1]
            if 0 <= cy < lab.shape[1] and 0 <= cx < lab.shape[2]:
                v = [int(lab[L, cy, cx]) for L in range(er.NL) if lab[L, cy, cx] > 0]
                src = v[0] if v else None
        r = W.connect(n, src_piece=src, w=SIGW, neck=SIGW, layers=SIG_LAYERS, win=win)
        if r is None or r.get("done"): return r
        its = r["items"]
        ln = sum(math.hypot(it[4] - it[2], it[5] - it[3]) for it in its if it[0] == "T")
        tl = collections.Counter()
        for it in its:
            if it[0] == "T": tl[it[1]] += math.hypot(it[4] - it[2], it[5] - it[3])
        return dict(items=[list(it) for it in its], len=round(ln, 2), layer=er.LAYERS[tl.most_common(1)[0][0]] if tl else None)
    finally:
        W.restore(snap)

def fence_nets(D, nm, sites):
    """nets whose routed tracks and vias come within the rules of the stub or via of these (bare-board) sites"""
    from shapely.geometry import LineString, Point
    cnt = collections.Counter()
    for s in sites:
        g = LineString(s["pts"]).buffer(SIGW / 2 + er.CLR) if len(s["pts"]) > 1 else Point(s["pts"][0]).buffer(0.01)
        g = g.union(Point(s["via"]).buffer(er.VIA_D / 2 + er.CLR))
        hit = set()
        for t in D["tracks"]:
            if t["net"] == nm or t["net"] in hit: continue
            if t["layer"] == s["layer"] or False:
                if LineString([t["a"], t["b"]]).buffer(t["w"] / 2).intersects(g): hit.add(t["net"])
            elif LineString([t["a"], t["b"]]).buffer(t["w"] / 2).intersects(Point(s["via"]).buffer(er.VIA_D / 2 + er.CLR)): hit.add(t["net"])
        for v in D["vias"]:
            if v["net"] != nm and Point(v["x"], v["y"]).buffer(v["size"] / 2).intersects(g): hit.add(v["net"])
        cnt.update(hit)
    return [k for k, _ in cnt.most_common()]

def blockers(W, n, p, D):
    """what takes the via sites round pad p (parts by share of the cells within reach, the edge, keep-outs)"""
    G = er.G; cx, cy = W.cell(p["x"], p["y"]); r = int((REACH + 0.6) / G)
    x0, y0, x1, y1 = max(cx - r, 0), max(cy - r, 0), min(cx + r + 1, W.NX), min(cy + r + 1, W.NY)
    yy, xx = np.mgrid[y0:y1, x0:x1]; X = W.X0 + xx * G; Y = W.Y0 + yy * G
    reach_m = np.hypot(X - p["x"], Y - p["y"]) <= REACH
    need = er.CLR + er.VIA_D / 2 + er.TOL_O; cause = collections.Counter(); tot = int(reach_m.sum()); masks = {}
    for q in D["pads"]:
        if q["net"] == p["net"] or abs(q["x"] - p["x"]) > REACH + 3 or abs(q["y"] - p["y"]) > REACH + 3: continue
        bq = q["box"]; d = np.hypot(np.maximum(np.maximum(bq[0] - X, X - bq[2]), 0), np.maximum(np.maximum(bq[1] - Y, Y - bq[3]), 0))
        m = (d < need) & reach_m
        if m.any(): masks.setdefault("pads of " + q["ref"], np.zeros_like(m)).__ior__(m)
    for k_, m in masks.items(): cause[k_] = int(m.sum())
    padm = np.zeros_like(reach_m)
    for m in masks.values(): padm |= m
    os_ = W.As.other(n, y0, y1, x0, x1).min(axis=0)
    def segd(a, b_):
        ax, ay, bx, by = a[0], a[1], b_[0], b_[1]; dx, dy = bx - ax, by - ay; q = dx * dx + dy * dy
        u = 0 if q == 0 else max(0, min(1, ((p["x"] - ax) * dx + (p["y"] - ay) * dy) / q)); return math.hypot(ax + u * dx - p["x"], ay + u * dy - p["y"])
    near = sorted((segd(t["a"], t["b"]), t["net"]) for t in D["tracks"] if t["net"] != p["net"] and t["layer"] == sorted(p["shapes"])[0] and segd(t["a"], t["b"]) < 1.0)
    tn = []
    for _, x in near:
        if x.split("/")[-1] not in tn: tn.append(x.split("/")[-1])
    cause["tracks and vias of other nets" + (" (%s)" % ", ".join(tn[:4]) if tn else "")] = int(((os_ < need) & reach_m & ~padm).sum())
    zn = W.znet[:, y0:y1, x0:x1]; zo = ((zn >= 0) & (zn != n)).any(axis=0) & reach_m
    for z in np.unique(W.znet[:, y0:y1, x0:x1][:, zo]):
        if z >= 0 and z != n and W.netname.get(int(z)) not in SOFT_OK: cause["pour of " + W.netname.get(int(z), "?").split("/")[-1]] = int(((zn == z).any(axis=0) & reach_m).sum())
    if W.allpen is not None: cause["hot-loop area"] = int(((W.allpen[0, y0:y1, x0:x1] > 0) & reach_m).sum())
    cause["keep-out"] = int((W.ko_via[y0:y1, x0:x1] & reach_m).sum())
    top = [(k, v) for k, v in cause.most_common(6) if v > 0.08 * tot]
    return ", ".join("%s %d %%" % (k, min(100, round(100.0 * v / tot))) for k, v in top) or "nothing in particular: the stub cannot leave the pad"

if __name__ == "__main__":
    main()

"""eplan.py - optional route plan of a run (<run>/route_plan.txt, read by eroute.py): net order and prices by hand.

One line per net or bundle, first line = routed first; '#' starts a comment:
    NET|GLOB  [layer=F[,In2]]  [via=x,y[,x,y...]]  [avoid=x0,y0,x1,y1]  [avoid=...]
  layer=   preferred layer(s), names or indices; tracks on the other routing layers pay LAYER_PEN per cell.
           "Keep off the ground sheet on B" is said by naming the layers that remain: layer=F,In2
  via=     corridor waypoints in board mm, in order; tracks more than CORR_FREE mm away from the line through them (and
           from the straight way of each pad to it) pay up to CORR_PEN per cell
  avoid=   a box the net should stay out of: AVOID_PEN per cell, vias four times that
  keepaway=NETGLOB[|NETGLOB..]:MM[:PRICE]   (repeatable) keep MM away from the copper of the named nets: a track of
           this line's nets pays PRICE per cell (default KEEP_PEN) where it is within MM of their pads, plane and hard
           pours, planned tracks and vias, and their routes already laid when the net is searched (kept or earlier
           routes), on the same layer (vias and through pads: every layer); the price falls to 0 over KEEP_RAMP mm
           beyond MM. Vias pay four times the dearest layer. The net's own copper is left out. One distance map
           (scipy distance_transform_edt) per (nets, MM), cached. E.g. "XIN|XOUT keepaway=QSPI_SCLK|QSPI_SD*:0.8"
  price=K  every price of the line (layer, corridor, avoid, keepaway) times K
A net takes the first line that matches it (full name, or the part after the last '/'). A line '*' says where all other
nets go; without one they follow the listed nets in the router's own order.
Everything is a price or an order, never a block. A net that finds no way is tried again without these prices
(W.look_off, with the stair, hot-loop and quiet prices), so closing every net stays first. The power joins and taps
before the signals keep their own order. No file: nothing here acts.
Every line should name the fault it cures in a '#' comment; try a line with `layout.sh rtry <run> <plan>` (route/rtry.py),
which keeps it only when the measured board gets better."""
import fnmatch, math, os
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw
import er

LAYER_PEN, CORR_PEN, CORR_FREE, CORR_RAMP, AVOID_PEN = 2.0, 2.0, 1.0, 2.0, 6.0
KEEP_PEN, KEEP_RAMP = 4.0, 0.3


def parse(path):
    """-> list of dict(pat, layers, via, avoid, keep, k, line); keep: [(globs, mm, price)]; a bad word is an error that
    names its line"""
    out = []
    for i, raw in enumerate(open(path, encoding="utf-8"), 1):
        w = raw.split("#")[0].split()
        if not w: continue
        e = dict(pat=w[0], layers=None, via=[], avoid=[], keep=[], k=1.0, line=i)
        for t in w[1:]:
            k, _, v = t.partition("=")
            try:
                if k == "layer":
                    e["layers"] = er.layer_list(v)
                    if not set(e["layers"]) & set(er.ROUTE_LAYERS): raise ValueError("no routing layer in it")
                elif k in ("via", "avoid"):
                    q = [float(x) for x in v.split(",")]
                    if k == "via" and q and len(q) % 2 == 0: e["via"] += list(zip(q[::2], q[1::2]))
                    elif k == "avoid" and len(q) == 4: e["avoid"].append((min(q[0], q[2]), min(q[1], q[3]), max(q[0], q[2]), max(q[1], q[3])))
                    else: raise ValueError("wrong count of numbers")
                elif k == "keepaway":
                    q = v.split(":")
                    if len(q) not in (2, 3) or not q[0]: raise ValueError("want NETGLOB[|NETGLOB..]:MM[:PRICE]")
                    mm, pr = float(q[1]), float(q[2]) if len(q) == 3 else KEEP_PEN
                    if not (0 < mm <= 5) or pr < 0: raise ValueError("MM in (0, 5], PRICE >= 0")
                    e["keep"].append((tuple(g for g in q[0].split("|") if g), mm, pr))
                elif k == "price":
                    e["k"] = float(v)
                    if e["k"] < 0: raise ValueError("price below 0")
                else: raise ValueError("unknown word")
            except ValueError as err:
                raise SystemExit("route plan %s line %d: '%s': %s" % (path, i, t, err))
        out.append(e)
    return out


class Plan:
    def __init__(self, W, path):
        self.W = W; self.E = parse(path); self.of = {}; self.maps = {}; self.maps3 = {}; self.kd = {}
        for n, nm in W.netname.items():
            short = nm.split("/")[-1]
            for i, e in enumerate(self.E):
                if any(x == e["pat"] or fnmatch.fnmatchcase(x, e["pat"]) for x in (nm, short)):
                    self.of[n] = i; break
        self.miss = []              # keepaway globs that name no net of the board: (line, glob)
        for e in self.E:
            for globs, _, _ in e["keep"]:
                for g in globs:
                    if not self.nets_of((g,)): self.miss.append((e["line"], g))
        used = set(self.of.values())
        self.unused = [e for i, e in enumerate(self.E) if i not in used]

    def rank(self, n):
        return self.of.get(n, len(self.E))

    def waypoints(self, n):
        return self.E[self.of[n]]["via"] if n in self.of else []

    def _map(self, n):
        """price per cell that holds on every layer (corridor, avoid), [NY, NX], or None"""
        if n in self.maps: return self.maps[n]
        W = self.W; e = self.E[self.of[n]]; m = None
        if e["via"] or e["avoid"]:
            m = np.zeros((W.NY, W.NX), np.float32)
            xs = (W.X0 + np.arange(W.NX) * er.G).astype(np.float32)[None, :]; ys = (W.Y0 + np.arange(W.NY) * er.G).astype(np.float32)[:, None]
            if e["via"]:
                line = list(zip(e["via"][:-1], e["via"][1:])) or [(e["via"][0], e["via"][0])]
                def foot(p, s):
                    (ax, ay), (bx, by) = s; dx, dy = bx - ax, by - ay; q = dx * dx + dy * dy
                    t = min(1.0, max(0.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / q)) if q else 0.0
                    return (ax + t * dx, ay + t * dy)
                segs = list(line)
                for it in W.net_items.get(n, []):
                    if it[0] != "P": continue
                    p = (float(it[2].mean()), float(it[3].mean()))
                    segs.append((p, min((foot(p, s) for s in line), key=lambda f: math.dist(p, f))))
                best = np.full(m.shape, 1e9, np.float32)
                for (ax, ay), (bx, by) in segs:
                    dx, dy = bx - ax, by - ay; q = dx * dx + dy * dy
                    t = np.clip(((xs - ax) * dx + (ys - ay) * dy) / q, 0, 1) if q else 0.0
                    np.minimum(best, np.hypot(xs - (ax + t * dx), ys - (ay + t * dy)), out=best)
                m += CORR_PEN * np.clip((best - CORR_FREE) / CORR_RAMP, 0, 1)
            for x0, y0, x1, y1 in e["avoid"]:
                m += AVOID_PEN * ((xs >= x0) & (xs <= x1) & (ys >= y0) & (ys <= y1))
        self.maps[n] = m
        return m

    def nets_of(self, globs):
        """net ids whose full name, or the part after the last '/', fits one of the globs"""
        return frozenset(n for n, nm in self.W.netname.items()
                         if any(fnmatch.fnmatchcase(x, g) for g in globs for x in (nm, nm.split("/")[-1])))

    def _raster(self, nets):
        """[NL, NY, NX] bool: copper of these nets (pads, pours, planned tracks and vias, routes laid so far)"""
        W = self.W; NL = len(er.LAYERS); NY, NX = W.NY, W.NX
        ims = [Image.new("1", (NX, NY), 0) for _ in range(NL)]; drs = [ImageDraw.Draw(i) for i in ims]
        allL = Image.new("1", (NX, NY), 0); dra = ImageDraw.Draw(allL)
        def disc(dr, x, y, r):
            (px, py), rr = W.pix(x, y), r / er.G
            dr.ellipse([px - rr, py - rr, px + rr, py + rr], fill=1)
        def seg(dr, ax, ay, bx, by, w):
            disc(dr, ax, ay, w / 2); disc(dr, bx, by, w / 2)
            dr.line([W.pix(ax, ay), W.pix(bx, by)], fill=1, width=max(1, int(round(w / er.G))))
        def polys(dr, fill):
            for pl in fill:
                if len(pl["ring"]) >= 3: dr.polygon([W.pix(x, y) for x, y in pl["ring"]], fill=1)
                for hh in pl.get("holes", []):
                    if len(hh) >= 3: dr.polygon([W.pix(x, y) for x, y in hh], fill=0)
        items = []
        for n in nets:
            items += W.net_items.get(n, [])
            for L, fill in W.soft_fill.get(n, []): polys(drs[L], fill)
        items += [it for r in W.dyn.values() if r["net"] in nets for it in r["items"]]
        for it in items:
            if it[0] == "P": drs[it[1]].polygon([W.pix(x, y) for x, y in zip(it[2], it[3])], fill=1)
            elif it[0] == "Z": polys(drs[it[1]], it[2])
            elif it[0] == "T": seg(drs[it[1]], it[2], it[3], it[4], it[5], it[6])
            elif it[0] == "V": disc(dra, it[2], it[3], it[4] / 2)
            elif it[0] == "H": disc(dra, it[2], it[3], it[4] / 2 + 0.15)
        a = np.array(allL, dtype=bool)
        return np.stack([np.array(i, dtype=bool) | a for i in ims])

    def keep_dist(self, nets):
        """[NL, NY, NX] float32 mm from the nearest copper of these nets, same layer; cached per set of nets (the routes
        of those nets laid by the time of the first call are in it)"""
        if nets not in self.kd:
            m = self._raster(nets)
            self.kd[nets] = np.stack([ndimage.distance_transform_edt(~l).astype(np.float32) * er.G if l.any()
                                      else np.full(l.shape, 1e3, np.float32) for l in m])
        return self.kd[nets]

    def _keep_map(self, n):
        """[NL, NY, NX] keepaway price of net n's line, or None"""
        if n in self.maps3: return self.maps3[n]
        e = self.E[self.of[n]]; m = None
        for globs, mm, pr in e["keep"]:
            nets = self.nets_of(globs) - {n}
            if not nets or pr <= 0: continue
            d = self.keep_dist(nets)
            p = (pr * np.clip((mm + KEEP_RAMP - d) / KEEP_RAMP, 0, 1)).astype(np.float32)
            m = p if m is None else m + p
        if m is not None: m *= e["k"]
        self.maps3[n] = m
        return m

    def add(self, n, pen, vpen, win):
        """add net n's plan prices to the search window's price arrays (er.World.connect)"""
        if n not in self.of: return
        x0, y0, x1, y1 = win; e = self.E[self.of[n]]
        k = e["k"]
        if e["layers"]:
            for L in er.ROUTE_LAYERS:
                if L not in e["layers"]: pen[L] += k * LAYER_PEN
        m = self._map(n)
        if m is not None:
            s = k * m[y0:y1, x0:x1]; pen += s; vpen += 4.0 * s
        m = self._keep_map(n) if e["keep"] else None
        if m is not None:
            s = m[:, y0:y1, x0:x1]; pen += s; vpen += 4.0 * s.max(axis=0)


def load(W, path, log=print):
    W.plan = P = Plan(W, path)
    log("route plan %s: %d lines, %d nets named%s" % (os.path.basename(path), len(P.E), len(P.of),
        "; lines that match no net: " + ", ".join("%d (%s)" % (e["line"], e["pat"]) for e in P.unused) if P.unused else ""))
    for i, g in P.miss: log("route plan line %d: keepaway %s names no net of this board" % (i, g))
    return P

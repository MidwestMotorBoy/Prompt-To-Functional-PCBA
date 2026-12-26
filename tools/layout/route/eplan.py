"""eplan.py - optional route plan of a run (<run>/route_plan.txt, read by eroute.py): net order and prices by hand.

One line per net or bundle, first line = routed first; '#' starts a comment:
    NET|GLOB  [layer=F[,In2]]  [via=x,y[,x,y...]]  [avoid=x0,y0,x1,y1]  [avoid=...]
  layer=   preferred layer(s), names or indices; tracks on the other routing layers pay LAYER_PEN per cell.
           "Keep off the ground sheet on B" is said by naming the layers that remain: layer=F,In2
  via=     corridor waypoints in board mm, in order; tracks more than CORR_FREE mm away from the line through them (and
           from the straight way of each pad to it) pay up to CORR_PEN per cell
  avoid=   a box the net should stay out of: AVOID_PEN per cell, vias four times that
A net takes the first line that matches it (full name, or the part after the last '/'). A line '*' says where all other
nets go; without one they follow the listed nets in the router's own order.
Everything is a price or an order, never a block. A net that finds no way is tried again without these prices
(W.look_off, with the stair, hot-loop and quiet prices), so closing every net stays first. The power joins and taps
before the signals keep their own order. No file: nothing here acts."""
import fnmatch, math, os
import numpy as np
import er

LAYER_PEN, CORR_PEN, CORR_FREE, CORR_RAMP, AVOID_PEN = 2.0, 2.0, 1.0, 2.0, 6.0


def parse(path):
    """-> list of dict(pat, layers, via, avoid, line); a bad word is an error that names its line"""
    out = []
    for i, raw in enumerate(open(path, encoding="utf-8"), 1):
        w = raw.split("#")[0].split()
        if not w: continue
        e = dict(pat=w[0], layers=None, via=[], avoid=[], line=i)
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
                else: raise ValueError("unknown word")
            except ValueError as err:
                raise SystemExit("route plan %s line %d: '%s': %s" % (path, i, t, err))
        out.append(e)
    return out


class Plan:
    def __init__(self, W, path):
        self.W = W; self.E = parse(path); self.of = {}; self.maps = {}
        for n, nm in W.netname.items():
            short = nm.split("/")[-1]
            for i, e in enumerate(self.E):
                if any(x == e["pat"] or fnmatch.fnmatchcase(x, e["pat"]) for x in (nm, short)):
                    self.of[n] = i; break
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

    def add(self, n, pen, vpen, win):
        """add net n's plan prices to the search window's price arrays (er.World.connect)"""
        if n not in self.of: return
        x0, y0, x1, y1 = win; e = self.E[self.of[n]]
        if e["layers"]:
            for L in er.ROUTE_LAYERS:
                if L not in e["layers"]: pen[L] += LAYER_PEN
        m = self._map(n)
        if m is not None:
            s = m[y0:y1, x0:x1]; pen += s; vpen += 4.0 * s


def load(W, path, log=print):
    W.plan = P = Plan(W, path)
    log("route plan %s: %d lines, %d nets named%s" % (os.path.basename(path), len(P.E), len(P.of),
        "; lines that match no net: " + ", ".join("%d (%s)" % (e["line"], e["pat"]) for e in P.unused) if P.unused else ""))
    return P

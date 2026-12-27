"""How a track leaves a pad, as a person draws it: straight out over the middle of an edge, and out of the end of a long
pin, not its side. Used by the router (price(): cells round a pad that make a bad exit cost extra) and the grade
(exits(): the bad ones counted on the finished board).

kinds of bad exit, worst first:
  corner  the track's copper hangs over the corner of the pad where it crosses the outline (an acid trap)
  side    the track leaves a long pin (length at least 1.6 times its width) over its long side
  slant   the track crosses the edge more than 20 degrees off square
Not judged: round pads, tracks at least as wide as the edge they cross, a track that ends in a via that overlaps the
pad, and tracks inside a pour of their own net (the grade passes those nets in skip)."""
import math

LONG = 1.6               # a pad this much longer than wide has ends and sides
SQUARE = 20.0            # degrees off square that still read as square
TOL = 0.03               # mm a track may hang over the pad's corner (the pads have rounded corners, routers snap to a grid)


def frame(p):
    """pad -> functions between the board and the pad's own axes"""
    a = math.radians(p.get("rot", 0) or 0); c, s = math.cos(a), math.sin(a)
    # KiCad turns counter-clockwise on a page whose y axis points down
    to = lambda x, y: ((x - p["x"]) * c - (y - p["y"]) * s, (x - p["x"]) * s + (y - p["y"]) * c)
    return to


def judge(p, a, b, w):
    """Track centre line a-b (width w) and pad p (x, y, w, h, rot, shape). None when it does not leave the pad, else
    (kind or None, (x, y) where it crosses the outline)."""
    if p.get("shape") == "circle" or (p.get("shape") == "oval" and abs(p["w"] - p["h"]) < 0.01): return None
    hx, hy = p["w"] / 2, p["h"] / 2; to = frame(p); A, B = to(*a), to(*b)
    ins = lambda q: abs(q[0]) <= hx + 1e-6 and abs(q[1]) <= hy + 1e-6
    ia, ib = ins(A), ins(B)
    if ia == ib: return None                         # both ends in, or both out (a track that only passes)
    if ib: a, b, A, B = b, a, B, A
    dx, dy = B[0] - A[0], B[1] - A[1]
    tx = ((hx if dx > 0 else -hx) - A[0]) / dx if abs(dx) > 1e-9 else math.inf
    ty = ((hy if dy > 0 else -hy) - A[1]) / dy if abs(dy) > 1e-9 else math.inf
    t = max(0.0, min(tx, ty, 1.0)); X = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    over_x = tx <= ty                                # crosses an edge that faces +-x
    n, l = (abs(dx), abs(dy)) if over_x else (abs(dy), abs(dx))
    lat = abs(A[1] + dy * t) if over_x else abs(A[0] + dx * t); half = hy if over_x else hx
    off = math.degrees(math.atan2(l, n))
    if w >= 2 * half - 0.02 and lat < 0.05 and off <= SQUARE: return None, X
    if lat + w / 2 / max(math.cos(math.radians(off)), 0.5) > half + TOL: return "corner", X
    long_side = (over_x and p["h"] >= LONG * p["w"]) or (not over_x and p["w"] >= LONG * p["h"])
    if long_side and min(p["w"], p["h"]) <= 0.7: return "side", X
    if off > SQUARE: return "slant", X
    return None, X


def exits(pads, segs, vias=(), skip=()):
    """pads: dicts with net, layers (names or *.Cu), ref, num, x, y, w, h, rot, shape; segs: net, layer, x1, y1, x2, y2, w.
    -> (number of exits judged, [dict(net, ref, num, kind, x, y, layer)])"""
    by = {}
    for s in segs:
        if s["net"] not in skip: by.setdefault(s["net"], []).append(s)
    n = 0; bad = []
    for p in pads:
        if not p.get("net") or p["net"] not in by: continue
        r = math.hypot(p["w"], p["h"]) / 2
        near = [v for v in vias if v["net"] == p["net"] and math.hypot(v["x"] - p["x"], v["y"] - p["y"]) < r + v["size"] / 2]
        for s in by[p["net"]]:
            L = s["layer"]
            if L not in p["layers"] and "*.Cu" not in p["layers"]: continue
            if min(s["x1"], s["x2"]) > p["x"] + r or max(s["x1"], s["x2"]) < p["x"] - r or min(s["y1"], s["y2"]) > p["y"] + r or max(s["y1"], s["y2"]) < p["y"] - r: continue
            j = judge(p, (s["x1"], s["y1"]), (s["x2"], s["y2"]), s["w"])
            if j is None: continue
            kind, X = j
            if any(math.hypot(v["x"] - X[0], v["y"] - X[1]) < v["size"] / 2 for v in near): continue
            n += 1
            if kind: bad.append(dict(net=p["net"], ref=p.get("ref"), num=p.get("num"), kind=kind, x=round(X[0], 3), y=round(X[1], 3), layer=L))
    return n, bad


def price(pads, hw, G, X0, Y0, shape, k, ring=0.2):
    """Router prices for the pads of one net. pads: (layer index, x0, y0, x1, y1) boxes that stand square on the page;
    hw: half the track width. Within `ring` mm of a pad: cells beside an edge a track should not use, or too near a
    corner, cost k per cell; in the lane straight out of a good edge a step sideways costs k.
    -> pen [NL, h, w], side [2, NL, h, w] (extra price of a step in x and of a step in y)."""
    import numpy as np
    pen = np.zeros(shape, np.float32); side = np.zeros((2,) + tuple(shape), np.float32); m = ring + G
    inside = np.zeros(shape, bool)
    for L, x0, y0, x1, y1 in pads:
        i0 = max(int((x0 - m - X0) / G), 0); i1 = min(int((x1 + m - X0) / G) + 2, shape[2])
        j0 = max(int((y0 - m - Y0) / G), 0); j1 = min(int((y1 + m - Y0) / G) + 2, shape[1])
        if i1 <= i0 or j1 <= j0: continue
        X = X0 + np.arange(i0, i1) * G; Y = (Y0 + np.arange(j0, j1) * G)[:, None]
        w, h = x1 - x0, y1 - y0; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        inx = (X >= x0) & (X <= x1); iny = (Y >= y0) & (Y <= y1); ins = inx & iny
        rng = (X >= x0 - ring) & (X <= x1 + ring) & (Y >= y0 - ring) & (Y <= y1 + ring) & ~ins
        lane = lambda d, half: np.abs(d) <= max(half - hw, 0.03) + 1e-6
        fine = min(w, h) <= 0.7
        up = lane(X - cx, w / 2) & ~iny; lr = lane(Y - cy, h / 2) & ~inx        # over the top or bottom edge, over the left or right edge
        if fine and h >= LONG * w: lr = lr & False
        if fine and w >= LONG * h: up = up & False
        S = (L, slice(j0, j1), slice(i0, i1))
        pen[S] = np.maximum(pen[S], np.where(rng & ~(up | lr), k, 0))
        side[(0,) + S] = np.maximum(side[(0,) + S], np.where(rng & up, k, 0)); side[(1,) + S] = np.maximum(side[(1,) + S], np.where(rng & lr, k, 0))
        inside[S] |= ins
    pen[inside] = 0; side[:, inside] = 0             # pads that touch: no price inside a neighbour of the same net
    return pen, side

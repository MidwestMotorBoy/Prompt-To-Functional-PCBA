"""xsec.py - 2-D quasi-static cross-section field solver for PCB transmission lines (no KiCad, numpy + scipy).

Finite volumes on a non-uniform rectilinear grid: node potentials, permittivity per cell, every conductor edge and
dielectric interface on a grid line (so a height is never off by one cell). The capacitance matrix C is solved with
the dielectrics and C0 with air only; L = mu0 eps0 inv(C0). Results per line: Z0 and eeff; per pair of equal tracks:
Zodd, Zeven, Zdiff = 2 Zodd, Zcomm = Zeven / 2, eeff of each mode. Lossless, quasi-static (TEM), no dispersion.

Geometry (mm). y = 0 is the face of the signal copper that touches the inner dielectric; +y points away from it, to
the outer surface for an outer layer. A Section is:
  planes   (y_low, y_high): reference planes as the domain's bottom and top; None = open (air box far away)
  slabs    [(y0, y1, er)]  dielectric bands over the full width (air elsewhere)
  patches  [(x0, x1, y0, y1, er)] dielectric drawn over the slabs (solder mask over the tracks)
  tracks   [[(x0, x1, y0, y1), ...], ...] one list of rectangles per signal conductor (a trapezoid is a staircase)
  grounds  [(x0, x1, y0, y1)] grounded copper beside the tracks (coplanar ground)
The outer box is grounded too; it is placed far enough (WALL x the height to the nearest plane) that it moves Z by
well under 0.5 %, see tests/test_xsec.py.

Builders (all lengths mm, er relative):
  microstrip(w, h, t, er, s=None, mask_t=0, mask_er=3.8, w_top=None, cpw_gap=None)
  stripline(w, h1, h2, t, er, s=None, er2=None, w_top=None)   h1: dielectric below the track, h2: above its top
  solve(section) -> dict(Z0, eeff) or dict(Zodd, Zeven, Zdiff, Zcomm, eeff_odd, eeff_even)
  z_single(...), z_pair(...) shortcuts; Cache: (key, w, s) -> result, kept in memory and optionally in a json file.
Accuracy measured against closed forms: tests/test_xsec.py and README.md."""
import json, math, os
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

C0 = 299792458.0
EPS0 = 8.8541878128e-12

FINE = 20      # cells across the smallest feature (track width, gap, height to the plane, 2 x copper thickness)
RATIO = 1.10   # growth of the cell size away from copper edges
WALL = 50.0    # distance of the outer (grounded) box from the copper, in heights to the nearest plane


# ---------------------------------------------------------------- mesh
def _grid1d(keys, fine_keys, hmin, hmax, ratio):
    """nodes over [min(keys), max(keys)] with every key a node; size hmin at the fine keys, growing by `ratio`"""
    keys = np.unique(np.round(np.asarray(keys, float), 9))
    fk = np.asarray(sorted(set(np.round(fine_keys, 9))), float)
    def hloc(x):
        d = np.min(np.abs(fk - x)) if len(fk) else 1e9
        return min(hmax, hmin + (ratio - 1.0) * d)
    out = [keys[0]]
    for a, b in zip(keys[:-1], keys[1:]):
        L = b - a
        if L <= 1e-12: continue
        # march from a to b with the local size, then stretch so that b is met exactly
        xs = [a]; x = a
        while x < b:
            h = min(hloc(x), hloc(min(b, x + hloc(x))))
            x += h; xs.append(x)
        n = max(1, len(xs) - 1)
        if n > 1 and (xs[-1] - b) > 0.5 * (xs[-1] - xs[-2]): n -= 1
        p = np.asarray(xs[:n + 1]); p = a + (p - a) * (L / (p[-1] - a)) if p[-1] > a else np.linspace(a, b, n + 1)
        p[-1] = b
        out.extend(p[1:])
    return np.asarray(out)


class Section:
    def __init__(self, planes=(0.0, None), slabs=(), patches=(), tracks=(), grounds=()):
        self.planes = planes; self.slabs = list(slabs); self.patches = list(patches)
        self.tracks = [list(t) for t in tracks]; self.grounds = list(grounds)

    def key_lines(self):
        xs, ys, fx, fy = [], [], [], []
        for tr in self.tracks:
            for (x0, x1, y0, y1) in tr: xs += [x0, x1]; ys += [y0, y1]; fx += [x0, x1]; fy += [y0, y1]
        for (x0, x1, y0, y1) in self.grounds: xs += [x0, x1]; ys += [y0, y1]; fx += [x0, x1]; fy += [y0, y1]
        for (y0, y1, _) in self.slabs: ys += [y0, y1]
        for (x0, x1, y0, y1, _) in self.patches: xs += [x0, x1]; ys += [y0, y1]
        return xs, ys, fx, fy


def _mesh(sec, fine=FINE, ratio=RATIO, wall=WALL):
    xs, ys, fx, fy = sec.key_lines()
    ylo, yhi = sec.planes
    # smallest feature: track widths, gaps between conductors, the height to the nearest plane, copper thickness
    feats = []
    for tr in sec.tracks:
        x0 = min(r[0] for r in tr); x1 = max(r[1] for r in tr); feats.append(x1 - x0)
        th = max(r[3] for r in tr) - min(r[2] for r in tr)
        if th > 1e-9: feats.append(2 * th)
    cx = sorted([(min(r[0] for r in tr), max(r[1] for r in tr)) for tr in sec.tracks] + [(g[0], g[1]) for g in sec.grounds])
    for (a0, a1), (b0, b1) in zip(cx[:-1], cx[1:]):
        if b0 - a1 > 1e-9: feats.append(b0 - a1)
    ty0 = min(r[2] for tr in sec.tracks for r in tr); ty1 = max(r[3] for tr in sec.tracks for r in tr)
    hp = [d for d in ((ty0 - ylo) if ylo is not None else None, (yhi - ty1) if yhi is not None else None) if d is not None and d > 0]
    if not hp: raise ValueError("a section needs at least one reference plane")
    href = min(hp); feats.append(href)
    hmin = min(feats) / fine
    hmax = max(href, max(feats)) * 1.0
    span0 = min(xs); span1 = max(xs)
    X0 = span0 - wall * href - (span1 - span0); X1 = span1 + wall * href + (span1 - span0)
    ytop_d = max(ys); ybot_d = min(ys)
    Y0 = ylo if ylo is not None else ybot_d - wall * href
    Y1 = yhi if yhi is not None else ytop_d + wall * href
    gx = _grid1d(xs + [X0, X1], fx, hmin, hmax * 4, ratio)
    gy = _grid1d([y for y in ys if Y0 <= y <= Y1] + [Y0, Y1], fy, hmin, hmax * 4, ratio)
    return gx, gy


def _eps_cells(sec, gx, gy, air=False):
    cxm = 0.5 * (gx[1:] + gx[:-1]); cym = 0.5 * (gy[1:] + gy[:-1])
    eps = np.ones((len(cym), len(cxm)))
    if air: return eps
    for (y0, y1, er) in sec.slabs:
        m = (cym > y0) & (cym < y1); eps[m, :] = er
    for (x0, x1, y0, y1, er) in sec.patches:
        my = (cym > y0) & (cym < y1); mx = (cxm > x0) & (cxm < x1); eps[np.ix_(my, mx)] = er
    return eps


def _cap(gx, gy, eps, cond_masks, fixed):
    """Maxwell capacitance matrix (F/m) of the conductors in cond_masks (bool node masks); `fixed` = all fixed nodes"""
    nx, ny = len(gx), len(gy); N = nx * ny
    idx = np.arange(N).reshape(ny, nx)
    hx = np.diff(gx); hy = np.diff(gy)
    # x-edges between (j, i) and (j, i+1): cells below (j-1, i) and above (j, i)
    epad = np.zeros((ny + 1, nx + 1)); epad[1:-1, 1:-1] = eps     # zero outside the domain
    hyp = np.concatenate([[0.0], hy, [0.0]]); hxp = np.concatenate([[0.0], hx, [0.0]])
    wx = (epad[0:ny, 1:nx] * hyp[0:ny, None] / 2 + epad[1:ny + 1, 1:nx] * hyp[1:ny + 1, None] / 2) / hx[None, :]
    wy = (epad[1:ny, 0:nx] * hxp[None, 0:nx] / 2 + epad[1:ny, 1:nx + 1] * hxp[None, 1:nx + 1] / 2) / hy[:, None]
    a = np.concatenate([idx[:, :-1].ravel(), idx[:-1, :].ravel()])
    b = np.concatenate([idx[:, 1:].ravel(), idx[1:, :].ravel()])
    w = np.concatenate([wx.ravel(), wy.ravel()])
    diag = np.bincount(a, w, N) + np.bincount(b, w, N)
    A = sp.csr_matrix((np.concatenate([-w, -w, diag]), (np.concatenate([a, b, np.arange(N)]), np.concatenate([b, a, np.arange(N)]))), shape=(N, N))
    fr = ~fixed.ravel(); F = np.where(fr)[0]; D = np.where(~fr)[0]
    Aff = A[F][:, F].tocsc(); Afd = A[F][:, D]
    n = len(cond_masks)
    VD = np.zeros((len(D), n))
    pos = {d: k for k, d in enumerate(D)}
    Dk = np.zeros(N, int) - 1; Dk[D] = np.arange(len(D))
    for k, m in enumerate(cond_masks): VD[Dk[m.ravel()], k] = 1.0
    VF = spl.splu(Aff, permc_spec="COLAMD").solve(-(Afd @ VD))
    V = np.zeros((N, n)); V[F] = VF; V[D] = VD
    Q = A @ V
    C = np.array([[Q[m.ravel(), k].sum() for k in range(n)] for m in cond_masks]) * EPS0
    return C


def _node_mask(gx, gy, rects, tol=1e-9):
    m = np.zeros((len(gy), len(gx)), bool)
    for (x0, x1, y0, y1) in rects:
        mx = (gx >= x0 - tol) & (gx <= x1 + tol); my = (gy >= y0 - tol) & (gy <= y1 + tol)
        m[np.ix_(my, mx)] = True
    return m


def _caps(sec, fine, ratio, wall):
    gx, gy = _mesh(sec, fine, ratio, wall)
    masks = [_node_mask(gx, gy, tr) for tr in sec.tracks]
    fixed = np.zeros((len(gy), len(gx)), bool)
    fixed[0, :] = fixed[-1, :] = fixed[:, 0] = fixed[:, -1] = True      # grounded box (and the planes at its ends)
    if sec.grounds: fixed |= _node_mask(gx, gy, sec.grounds)
    for m in masks: fixed |= m
    C = _cap(gx, gy, _eps_cells(sec, gx, gy), masks, fixed)
    Ca = _cap(gx, gy, _eps_cells(sec, gx, gy, air=True), masks, fixed)
    return C, Ca, len(gx) * len(gy)


def solve(sec, fine=FINE, ratio=RATIO, wall=WALL, extrap=True):
    """extrap: solve at `fine` and 2 x `fine` and extrapolate C linearly in the cell size (Richardson, order 1: the
    error at a copper edge falls about as the cell size). Measured: cuts the error at fine 48 from -0.8 % to about
    -0.05 % on the exact zero-thickness stripline."""
    C, Ca, nn = _caps(sec, fine, ratio, wall)
    if extrap:
        C2, Ca2, n2 = _caps(sec, 2 * fine, ratio, wall)
        C, Ca, nn = 2 * C2 - C, 2 * Ca2 - Ca, n2
    masks = sec.tracks
    res = dict(nodes=int(nn))
    if len(masks) == 1:
        c, ca = C[0, 0], Ca[0, 0]
        res.update(Z0=1.0 / (C0 * math.sqrt(c * ca)), eeff=float(c / ca))
        return res
    # equal tracks: odd mode (1, -1), even mode (1, 1). For tracks that differ a little, average the two.
    codd = 0.5 * (C[0, 0] + C[1, 1]) - 0.5 * (C[0, 1] + C[1, 0]); codd0 = 0.5 * (Ca[0, 0] + Ca[1, 1]) - 0.5 * (Ca[0, 1] + Ca[1, 0])
    cev = 0.5 * (C[0, 0] + C[1, 1]) + 0.5 * (C[0, 1] + C[1, 0]); cev0 = 0.5 * (Ca[0, 0] + Ca[1, 1]) + 0.5 * (Ca[0, 1] + Ca[1, 0])
    zo = 1.0 / (C0 * math.sqrt(codd * codd0)); ze = 1.0 / (C0 * math.sqrt(cev * cev0))
    res.update(Zodd=zo, Zeven=ze, Zdiff=2 * zo, Zcomm=ze / 2, eeff_odd=float(codd / codd0), eeff_even=float(cev / cev0))
    return res


# ---------------------------------------------------------------- builders
def _track(xc, w, t, w_top=None, steps=3):
    """rectangles of a track centred at xc, base width w at y = 0, top width w_top at y = t (staircase)"""
    if w_top is None or abs(w_top - w) < 1e-9 or t <= 0: return [(xc - w / 2, xc + w / 2, 0.0, t)]
    out = []
    for k in range(steps):
        y0 = t * k / steps; y1 = t * (k + 1) / steps
        wk = w + (w_top - w) * (k + 0.5) / steps
        out.append((xc - wk / 2, xc + wk / 2, y0, y1))
    return out


def _centres(w, s):
    return [0.0] if s is None else [-(w + s) / 2, (w + s) / 2]


def build(w, t, down, up, s=None, around_er=1.0, mask=None, w_top=None, cpw_gap=None, cpw_w=None):
    """general section. down: [(d, er)] from the track's base face (y = 0) away from it, up: [(d, er)] from its top
    face (y = t) away from it; each list ends at a reference plane when its side's flag is set: down/up are
    (items, plane_at_end). around_er: permittivity beside the track (0 < y < t). mask: (thickness, er) of a conformal
    mask over the tracks and the laminate on the up side (an outer layer: up must then be open with no items)."""
    (dn, dplane), (un, uplane) = down, up
    slabs = []; y = 0.0
    for d, er in dn: slabs.append((y - d, y, er)); y -= d
    ylo = y if dplane else None
    if t > 0 and around_er != 1.0: slabs.append((0.0, t, around_er))
    y = t
    for d, er in un: slabs.append((y, y + d, er)); y += d
    yhi = y if uplane else None
    tracks = [_track(xc, w, t, w_top) for xc in _centres(w, s)]
    grounds = []
    if cpw_gap is not None:
        span = (w + s) / 2 + w / 2 if s is not None else w / 2
        href = min(abs(v) for v in (sum(d for d, _ in dn) if dplane else None, sum(d for d, _ in un) if uplane else None) if v is not None)
        gw = cpw_w if cpw_w else max(5 * href, 3 * w)
        grounds = [(-span - cpw_gap - gw, -span - cpw_gap, 0.0, t), (span + cpw_gap, span + cpw_gap + gw, 0.0, t)]
    patches = []
    if mask and mask[0] > 0:
        mt, mer = mask
        if un: raise ValueError("a conformal mask needs the track on the outer surface")
        slabs.append((0.0, mt, mer))                       # mask on the laminate between the tracks
        for r in [(min(q[0] for q in tr), max(q[1] for q in tr), max(q[3] for q in tr)) for tr in tracks] + [(g[0], g[1], g[3]) for g in grounds]:
            patches.append((r[0] - mt, r[1] + mt, 0.0, r[2] + mt, mer))
    return Section(planes=(ylo, yhi), slabs=slabs, patches=patches, tracks=tracks, grounds=grounds)


def outer_section(w, below, t, s=None, mask_t=0.0, mask_er=3.8, w_top=None, cpw_gap=None, cpw_w=None):
    """track on an outer surface. below: [(thickness, er), ...] from the track down to the reference plane."""
    return build(w, t, (below, True), ([], False), s=s, mask=(mask_t, mask_er) if mask_t > 0 else None, w_top=w_top, cpw_gap=cpw_gap, cpw_w=cpw_w)


def inner_section(w, below, above, t, s=None, around_er=None, w_top=None, top_open=False):
    """track between two dielectrics. below: [(d, er)] from the track face y = 0 down to the low plane; above:
    [(d, er)] from the track top (y = t) up to the high plane (or to the surface when top_open: then air above).
    around_er: permittivity beside the track (y in 0..t), default the er of the first dielectric above."""
    aer = around_er if around_er is not None else (above[0][1] if above else below[0][1])
    return build(w, t, (below, True), (above, not top_open), s=s, around_er=aer, w_top=w_top)


def microstrip(w, h, t, er, s=None, mask_t=0.0, mask_er=3.8, w_top=None, cpw_gap=None, **kw):
    return solve(outer_section(w, [(h, er)], t, s, mask_t, mask_er, w_top, cpw_gap), **kw)


def stripline(w, h1, h2, t, er, s=None, er2=None, w_top=None, **kw):
    """h1 below the track's base, h2 above its top (symmetric stripline: h1 = h2 = (b - t) / 2)"""
    return solve(inner_section(w, [(h1, er)], [(h2, er2 if er2 is not None else er)], t, s, around_er=er2 if er2 is not None else er, w_top=w_top), **kw)


# ---------------------------------------------------------------- cache
class Cache:
    """(key, w, s) -> result dict; key names the cross-section (layer and stack). Rounded to 0.1 um."""
    def __init__(self, path=None):
        self.path = path; self.d = {}
        if path and os.path.exists(path):
            try: self.d = json.load(open(path))
            except ValueError: self.d = {}

    @staticmethod
    def k(key, w, s):
        return "%s|%.4f|%s" % (key, w, "-" if s is None else "%.4f" % s)

    def get(self, key, w, s, fn):
        kk = self.k(key, w, s)
        if kk not in self.d: self.d[kk] = fn()
        return self.d[kk]

    def save(self):
        if self.path:
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            json.dump(self.d, open(self.path, "w"), indent=0, sort_keys=True)


if __name__ == "__main__":
    import time
    for args in [(0.30, None), (0.36, None), (0.20, 0.15), (0.25, 0.15)]:
        t0 = time.time(); r = microstrip(args[0], 0.2104, 0.035, 4.4, s=args[1])
        print("microstrip w %.2f s %s" % args, {k: round(v, 3) for k, v in r.items()}, "%.2f s" % (time.time() - t0))

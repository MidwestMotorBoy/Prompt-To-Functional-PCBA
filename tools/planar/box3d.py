"""box3d.py: 3-D finite-volume solver on a stretched box grid, used for two jobs that have the same equation.

Magnetics (static): flux B = mu (T - grad phi), where T is a vertical field that lives inside each copper layer and whose
curl is the layer's current. T is found per layer from its own sheet-current solve, so any flat winding works. Fringing
at the gap, at all four sides of the core and round the end turns is included.
Heat: conduction with a convection film on every outside face.

inductance(core, layers, gaps) -> matrix L[i][j] in henry for one ampere in each listed layer.
python3 box3d.py            checks the magnetic solve against the core maker's own AL values
"""
import json, os, sys
import numpy as np, scipy.sparse as sp, pyamg
from scipy.sparse.linalg import cg
MU0 = 4e-7 * np.pi
HERE = os.path.dirname(os.path.abspath(__file__))


def axis(marks, h, grow=1.35, hmax=4.0):
    """Cell edges through every mark; h(mid) gives the wanted size there. Outside the last marks cells grow."""
    e = [marks[0]]
    for a, b in zip(marks, marks[1:]):
        n = max(1, int(np.ceil((b - a) / h((a + b) / 2) - 1e-9))); e += list(np.linspace(a, b, n + 1)[1:])
    return np.array(e)


def grade(a, b, h0, hmax, grow=1.35):
    """edges from a towards b starting with h0"""
    out, h, s = [], h0, 1 if b > a else -1
    x = a
    while (b - x) * s > 1e-9: x = x + s * min(h, abs(b - x)); out.append(x); h = min(h * grow, hmax)
    return out


def matrix(g, k, film=None):
    """g: three edge arrays (m); k: cell coefficient or (kx, ky, kz). Returns (A, face conductances per axis)."""
    d = [np.diff(a) for a in g]; n = [len(a) for a in d]; idx = np.arange(np.prod(n)).reshape(n); ks = k if isinstance(k, tuple) else (k, k, k)
    r, c, v, G = [], [], [], []
    for ax in range(3):
        o = [i for i in range(3) if i != ax]; sh = [1, 1, 1]; sh[ax] = -1; h = d[ax].reshape(sh)
        A = np.ones([1, 1, 1])
        for i in o: s = [1, 1, 1]; s[i] = -1; A = A * d[i].reshape(s)
        R = h / 2 / ks[ax]; lo = [slice(None)] * 3; hi = [slice(None)] * 3; lo[ax] = slice(None, -1); hi[ax] = slice(1, None); lo, hi = tuple(lo), tuple(hi)
        gf = A / (np.broadcast_to(R, n)[lo] + np.broadcast_to(R, n)[hi]); G.append(gf)
        r.append(idx[lo].ravel()); c.append(idx[hi].ravel()); v.append(gf.ravel())
    r, c, v = map(np.concatenate, (r, c, v)); N = idx.size
    diag = np.bincount(r, v, N) + np.bincount(c, v, N)
    if film is not None: diag = diag + film.ravel()
    return sp.csr_matrix((np.r_[-v, -v, diag], (np.r_[r, c, np.arange(N)], np.r_[c, r, np.arange(N)])), (N, N)), G


def solve(A, bs, tol=1e-8, pin=False):
    if pin: A = A.copy(); i = 0; A[i, i] = A[i, i] * 2
    ml = pyamg.smoothed_aggregation_solver(A, symmetry="symmetric", strength=("symmetric", {"theta": 0.05}), max_coarse=500); M = ml.aspreconditioner(); out = []
    for b in bs:
        x, info = cg(A, b, rtol=tol, maxiter=600, M=M)
        if info: raise SystemExit("solver did not converge (%d)" % info)
        out.append(x)
    return out


def stream(mask_cu, inside, dx, dy):
    """Current function of one closed turn: 1 inside its hole, 0 outside, spread over the copper as a uniform sheet carries DC."""
    from scipy.sparse.linalg import spsolve
    n = mask_cu.shape; idx = np.arange(mask_cu.size).reshape(n); psi = np.where(inside, 1.0, 0.0).ravel(); free = mask_cu.ravel()
    gx = dy[None, :] / ((dx[:-1] + dx[1:]) / 2)[:, None]; gy = dx[:, None] / ((dy[:-1] + dy[1:]) / 2)[None, :]
    r = np.r_[idx[:-1].ravel(), idx[:, :-1].ravel()]; c = np.r_[idx[1:].ravel(), idx[:, 1:].ravel()]; v = np.r_[gx.ravel(), gy.ravel()]; N = idx.size
    A = sp.csr_matrix((np.r_[-v, -v, np.bincount(r, v, N) + np.bincount(c, v, N)], (np.r_[r, c, np.arange(N)], np.r_[c, r, np.arange(N)])), (N, N))
    f = np.where(free)[0]; k = np.where(~free)[0]; psi[f] = spsolve(A[f][:, f].tocsc(), -(A[f][:, k] @ psi[k])); return psi.reshape(n)


def inductance(c, layers, spacer=0.0, leg_gap=0.0, mur=3000.0, h=0.45, pad=22.0):
    """c: core record. layers: [(z_bottom, thickness, [rings])], z from the plate's face, mm; a ring is (x_in, x_out, y_in, y_out):
    a rectangular closed turn between two rectangles (half sizes). Several rings on a layer are turns in series.
    spacer: film under all three legs; leg_gap: air ground into the centre leg only. Returns (L matrix, peak info)."""
    a, b, o, D, wh, bk, pl = c["leg"] / 2, c["inner"] / 2, c["outer"] / 2, c["depth"] / 2, c["window_h"], c["back"], c["plate"]
    xs = sorted({0, a, b, o} | {v for l in layers for r in l[2] for v in r[:2]}); ys = sorted({0, D} | {v for l in layers for r in l[2] for v in r[2:]})
    X = axis(xs, lambda m: h); Y = axis(ys, lambda m: h * 1.3)
    X = np.r_[X, grade(X[-1], X[-1] + pad, h, 4)]; Y = np.r_[Y, grade(Y[-1], Y[-1] + pad, h, 4)]
    X = np.r_[-X[::-1], X[1:]]; Y = np.r_[-Y[::-1], Y[1:]]
    g0 = spacer; zs = {-pl, 0.0, g0 + wh, g0 + wh + bk} | {l[0] for l in layers} | {l[0] + l[1] for l in layers}
    if g0 + leg_gap > 0: zs |= {g0 + leg_gap}
    if g0: zs |= {g0}
    zs = sorted(zs); gt = g0 + leg_gap
    Z = axis(zs, lambda m: max(0.03, min(0.25, gt / 5 if gt else .25)) if -0.01 < m < gt + .01 else (0.3 if 0 < m < g0 + wh else 0.6))
    Z = np.r_[grade(Z[0], Z[0] - pad, .6, 4)[::-1], Z, grade(Z[-1], Z[-1] + pad, .6, 4)]
    m = [(q[1:] + q[:-1]) / 2 for q in (X, Y, Z)]; x, y, z = np.meshgrid(*m, indexing="ij", sparse=True)
    ax, ay = abs(x), abs(y); foot = (ax < o) & (ay < D)
    fe = foot & (((z > -pl) & (z < 0)) | ((z > g0 + wh) & (z < g0 + wh + bk)) | ((z > g0) & (z < g0 + wh) & ((ax > b) | ((ax < a) & (z > gt)))))
    mu = np.where(fe, mur, 1.0) * MU0; g = [q * 1e-3 for q in (X, Y, Z)]
    A, G = matrix(g, mu); dz = np.diff(g[2]); dx, dy = np.diff(X), np.diff(Y); T = []
    ax2, ay2 = np.meshgrid(abs(m[0]), abs(m[1]), indexing="ij")
    for zb, t, rings in layers:
        psi = np.zeros(ax2.shape)
        for xi, xo, yi, yo in rings:
            ins = (ax2 < xi) & (ay2 < yi); cu = (ax2 < xo) & (ay2 < yo) & ~ins; psi += stream(cu, ins, dx, dy)
        T.append((psi, (m[2] > zb) & (m[2] < zb + t), t * 1e-3))
    # mmf over each z face: half of the cell on either side
    F = []; bs = []
    for psi, lay, t in T:
        q = np.where(lay, dz / 2 / t, 0.0); f = (q[:-1] + q[1:])[None, None, :] * psi[:, :, None]; F.append(f); j = G[2] * f
        s = np.zeros(mu.shape); s[:, :, :-1] -= j; s[:, :, 1:] += j; bs.append(s.ravel())
    ph = solve(A, bs, pin=True); L = np.zeros((len(T), len(T))); leg = []
    for j in range(len(T)):
        p = ph[j].reshape(mu.shape); fz = G[2] * (F[j] + p[:, :, :-1] - p[:, :, 1:])
        for i in range(len(T)): L[i, j] = np.sum(fz * F[i])
        k = np.abs(Z[1:-1] - (g0 + wh * .75)).argmin(); leg.append(fz[:, :, k][(ax2 < a) & (ay2 < D)].sum())
    return (L + L.T) / 2, dict(cells=mu.size, leg_flux=leg)


if __name__ == "__main__":
    c = json.load(open(os.path.join(HERE, "cores.json")))["E22/PLT22-3C95"]
    ring = [(2.98, 7.8, 8.5, 13.5)]
    for gap, al, tol in c["maker_gapped"]:
        for h in ((0.45, 0.3) if gap == 0.4 else (0.45,)):
            L, i = inductance(c, [(2.0, 0.07, ring)], leg_gap=gap, mur=2300, h=h)
            print("centre-leg gap %.2f mm: model %.0f nH, maker %d nH +-%d %% (%+.1f %%), %d cells" % (gap, L[0, 0] * 1e9, al, tol, 100 * (L[0, 0] * 1e9 / al - 1), i["cells"]))

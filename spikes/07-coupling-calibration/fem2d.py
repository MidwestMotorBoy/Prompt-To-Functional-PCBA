"""Independent 2-D reference: finite elements (quadratic triangles, scikit-fem) on a cross-section, with mesh
lines on every conductor edge and geometric refinement towards the edges, so the answer converges to a few 0.1 %.
c2d(conds, agg, xw, zw, eps) -> {net: coupling capacitance per mm (F/mm)}, plus 'self'
  conds {net: [(x0, x1, z0, z1)]}  z positive down, 0 = top of F.Cu; z0 == z1 is a zero-thickness sheet
  xw, zw (lo, hi) walls (zero normal field, like the 3-D solver's box), eps(xc, zc) -> relative permittivity"""
import numpy as np
from skfem import MeshTri, Basis, ElementTriP2, BilinearForm, asm, condense, solve
from skfem.helpers import dot, grad
E0 = 8.854e-15  # F/mm
# the 3-D solver's stack: outer copper 0.07 mm thick, inner layers as sheets
ZTOP = (0.0, 0.07); ZIN = {'In1.Cu': 0.27, 'In2.Cu': 0.5875, 'In3.Cu': 0.995, 'In4.Cu': 1.3125}; ZBOT = (1.53, 1.60)


def zof(L):
    if L == 'F.Cu': return ZTOP
    if L == 'B.Cu': return ZBOT
    return (ZIN[L], ZIN[L])


def eps_stack(xc, zc):
    """the 3-D solver's dielectric model: air outside, eps 3.5 in the outer copper bands, 4.4 inside"""
    e = np.full_like(zc, 4.4)
    e[(zc < 0) | (zc > 1.60)] = 1.0
    e[((zc >= 0) & (zc < 0.07)) | ((zc > 1.53) & (zc <= 1.60))] = 3.5
    return e


def graded(lo, hi, marks, hmin, hmax, r=1.25):
    pts = set([lo, hi] + [m for m in marks if lo <= m <= hi])
    for m in marks:
        for sgn in (-1, 1):
            d, s = 0.0, hmin
            while True:
                d += s; x = m + sgn * d
                if x <= lo or x >= hi or s > hmax: break
                pts.add(x); s *= r
            x = m + sgn * d
            while lo < x < hi:
                pts.add(x); x += sgn * hmax
    a = np.array(sorted(pts)); keep = np.concatenate([[True], np.diff(a) > hmin * 0.3])
    return a[keep]


def c2d(conds, agg, xw, zw, eps=eps_stack, hmin=0.002, hmax=0.1, r=1.25):
    xm = []; zm = list(ZTOP) + list(ZIN.values()) + list(ZBOT)
    for items in conds.values():
        for x0, x1, z0, z1 in items: xm += [x0, x1]; zm += [z0, z1]
    xs = graded(xw[0], xw[1], xm, hmin, hmax, r); zs = graded(zw[0], zw[1], zm, hmin, hmax, r)
    m = MeshTri.init_tensor(xs, zs)
    ib = Basis(m, ElementTriP2())
    c = m.p[:, m.t].mean(axis=1)
    ep = eps(c[0], c[1])
    epf = np.repeat(ep[:, None], ib.X.shape[1], axis=1)
    K = asm(BilinearForm(lambda u, v, w: w['e'] * dot(grad(u), grad(v))), ib, e=epf)
    X, Z = ib.doflocs; tol = 1e-9
    owner = np.zeros(ib.N, dtype=int); names = list(conds)
    for k, n in enumerate(names, 1):
        for x0, x1, z0, z1 in conds[n]:
            inside = (X >= x0 - tol) & (X <= x1 + tol) & (Z >= z0 - tol) & (Z <= z1 + tol)
            owner[inside] = k
    D = np.nonzero(owner)[0]
    u = np.zeros(ib.N); ka = names.index(agg) + 1 if isinstance(agg, str) else None
    u[D] = (owner[D] == ka).astype(float)
    u = solve(*condense(K, x=u, D=D))
    q = K @ u
    out = {n: float(-q[owner == k].sum() * E0) for k, n in enumerate(names, 1) if n != agg}
    out['self'] = float(q[owner == ka].sum() * E0); out['dofs'] = ib.N
    return out

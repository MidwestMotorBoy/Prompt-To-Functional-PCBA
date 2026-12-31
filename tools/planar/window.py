"""window.py: 2-D finite-element solve of a PCB winding inside a gapped E + plate core.

One half of the core window is solved (the centre line is a flux line). Each turn carries the full winding current;
layers that share a turn share a voltage, so circulating current between them is found and not assumed. Gives the
inductance factor and the AC resistance per metre of the length inside the core, with skin, proximity and gap fringing.

python3 window.py            solves the default case and the "board against the gap" case, and checks a plain foil against theory
"""
import sys, json, os
import numpy as np, gmsh, skfem as sk
from skfem.helpers import grad, dot
MU0 = 4e-7 * np.pi
SIG = 5.8e7 / (1 + 0.00393 * 60)                     # copper at 80 C


def mesh(core, layers, xin, xout, hc, h0=0.35, gapped=True):
    """layers: list of (z_bottom, thickness), z measured from the plate's face, all mm. Core tags: 1 ferrite, 2 air, 10+ copper."""
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0); o = gmsh.model.occ
    W, H = max(22.0, 2 * core["outer"]), 16.0
    a, b, c, wh = core["leg"] / 2, core["inner"] / 2, core["outer"] / 2, core["window_h"]
    air = o.addRectangle(0, -H, 0, W, 2 * H + 3)
    if gapped and core.get("spacer"): fe = [o.addRectangle(0, -core["plate"], 0, c, core["plate"])]
    elif gapped:
        fe = [o.addRectangle(0, -core["plate"], 0, c, core["plate"]), o.addRectangle(0, wh, 0, c, core["back"]),
              o.addRectangle(b, 0, 0, c - b, wh), o.addRectangle(0, core["gap"], 0, a, wh - core["gap"])]
    else: fe = []
    layers = [(*l, xin, xout) if len(l) == 2 else l for l in layers]; sp = core.get("spacer", 0.0)
    if gapped and sp:                                    # film under all legs: lift the whole E half
        fe = [fe[0]] + [o.addRectangle(0, sp + wh, 0, c, core["back"]), o.addRectangle(b, sp, 0, c - b, wh), o.addRectangle(0, sp + core.get("gap", 0), 0, a, wh - core.get("gap", 0))]
    cu = [o.addRectangle(x0, z, 0, x1 - x0, t) for z, t, x0, x1 in layers]
    _, m = o.fragment([(2, air)], [(2, t) for t in fe + cu]); o.synchronize()
    cu_s = [{t for _, t in m[1 + len(fe) + i]} for i in range(len(cu))]
    fe_s = {t for i in range(len(fe)) for _, t in m[1 + i]}
    all_s = {t for _, t in gmsh.model.getEntities(2)}
    gmsh.model.addPhysicalGroup(2, sorted(all_s - fe_s - set().union(*cu_s)), 2)
    if fe_s: gmsh.model.addPhysicalGroup(2, sorted(fe_s), 1)
    for i, s in enumerate(cu_s): gmsh.model.addPhysicalGroup(2, sorted(s), 10 + i)
    ids = []
    for i, (z, t, x0, x1) in enumerate(layers):
        f = gmsh.model.mesh.field.add("Box"); ids.append(f); e = 2 * hc
        for k, v in dict(VIn=hc, VOut=h0 * 4, XMin=x0 - e, XMax=x1 + e, YMin=z - e, YMax=z + t + e, Thickness=6).items(): gmsh.model.mesh.field.setNumber(f, k, v)
    f = gmsh.model.mesh.field.add("Box"); ids.append(f)
    for k, v in dict(VIn=0.05, VOut=h0 * 4, XMin=a - .3, XMax=a + .3, YMin=-.05, YMax=core.get("gap", 0) + sp + .1, Thickness=6).items(): gmsh.model.mesh.field.setNumber(f, k, v)
    f = gmsh.model.mesh.field.add("Box"); ids.append(f)
    for k, v in dict(VIn=h0, VOut=h0 * 4, XMin=0, XMax=c, YMin=-1.5, YMax=wh + 1.5, Thickness=10).items(): gmsh.model.mesh.field.setNumber(f, k, v)
    f = gmsh.model.mesh.field.add("Min"); gmsh.model.mesh.field.setNumbers(f, "FieldsList", ids); gmsh.model.mesh.field.setAsBackgroundMesh(f)
    for k in ("MeshSizeExtendFromBoundary", "MeshSizeFromPoints", "MeshSizeFromCurvature"): gmsh.option.setNumber("Mesh." + k, 0)
    gmsh.model.mesh.generate(2)
    tag, xy, _ = gmsh.model.mesh.getNodes(); idx = {t: i for i, t in enumerate(tag)}; P = xy.reshape(-1, 3)[:, :2].T
    T, R = [], []
    for _, g in gmsh.model.getPhysicalGroups(2):
        for s in gmsh.model.getEntitiesForPhysicalGroup(2, g):
            _, _, en = gmsh.model.mesh.getElements(2, s); e = np.array([idx[n] for n in en[0]]).reshape(-1, 3); T.append(e); R += [g] * len(e)
    gmsh.finalize()
    T = np.vstack(T).T; used = np.unique(T); re = -np.ones(P.shape[1], int); re[used] = np.arange(len(used))
    return sk.MeshTri(P[:, used] * 1e-3, re[T]), np.array(R)


def solve(m, reg, turns, freq, mur=900.0, dirichlet_core=True):
    """turns: list of lists of layer numbers; layers in one list are in parallel. Returns (L per m, R per m, per-layer current)."""
    Y = admittance(m, reg, freq, mur); w = 2 * np.pi * freq; ncu = len(Y)
    # one unknown voltage per turn; 1 A per turn
    C = np.zeros((ncu, len(turns)))
    for k, t in enumerate(turns): C[t, k] = 1
    v = np.linalg.solve(C.T @ Y @ C, np.ones(len(turns))); I = Y @ C @ v; Z = v.sum()      # ohm per m of the half window
    return Z.imag / w, Z.real, I


def windings(Y, groups):
    """Impedance matrix per metre of several windings. groups[w] = list of turns, each a list of conductors in parallel;
    the turns of one winding are in series. A winding that carries no current is left open but its copper still has eddy currents."""
    t = [(w, c) for w, g in enumerate(groups) for c in g]; C = np.zeros((len(Y), len(t))); S = np.zeros((len(t), len(groups)))
    for k, (w, c) in enumerate(t): C[c, k] = 1; S[k, w] = 1
    Zt = np.linalg.inv(C.T @ Y @ C); return S.T @ Zt @ S


def admittance(m, reg, freq, mur=900.0):
    """Current in each conductor for one volt per metre on each other one."""
    ncu = int(reg.max()) - 9; w = 2 * np.pi * freq
    B = sk.Basis(m, sk.ElementTriP2()); D = B.with_element(sk.ElementTriP0())
    nu = np.where(reg == 1, 1 / (MU0 * mur), 1 / MU0); sg = np.where(reg >= 10, SIG, 0.0)
    K = sk.asm(sk.BilinearForm(lambda u, v, p: p["nu"] * dot(grad(u), grad(v))), B, nu=D.interpolate(nu))
    M = sk.asm(sk.BilinearForm(lambda u, v, p: p["s"] * u * v), B, s=D.interpolate(sg))
    F = [sk.asm(sk.LinearForm(lambda v, p: p["s"] * v), B, s=D.interpolate(np.where(reg == 10 + i, SIG, 0.0))) for i in range(ncu)]
    area = [np.sum(np.abs(np.linalg.det(np.stack([m.p[:, m.t[1]] - m.p[:, m.t[0]], m.p[:, m.t[2]] - m.p[:, m.t[0]]]).transpose(2, 0, 1)))[reg == 10 + i]) / 2 for i in range(ncu)]
    x, y = B.doflocs; fix = np.where((x < 1e-9) | (x > x.max() - 1e-9) | (y < y.min() + 1e-9) | (y > y.max() - 1e-9))[0]
    free = np.setdiff1d(np.arange(B.N), fix)
    from scipy.sparse.linalg import splu
    S = (K + 1j * w * M).tocsr()[free][:, free].tocsc()
    lu = splu(S); X = np.stack([lu.solve(f[free].astype(complex)) for f in F], 1)      # A for unit volt/m on each layer
    # current in layer i for unit voltage gradient on layer j: I = sigma*(V*area - jw * int A)
    return np.diag([SIG * a for a in area]).astype(complex) - 1j * w * np.stack([[f[free] @ X[:, j] for j in range(ncu)] for f in F])


def foil_check():
    """One wide foil alone in air with no core: compare against a finer mesh and DC."""
    core = dict(leg=3., inner=11., outer=14., window_h=2., gap=.3, back=1.5, plate=1.5)
    m, r = mesh(core, [(0.5, 0.07)], 1.95, 4.95, 0.02)
    _, R, _ = solve(m, r, [[0]], 100.0); return R * SIG * 3e-3 * 0.07e-3


def stack(z0, cu=(0.07, 0.035, 0.035, 0.07), total=1.6, prepreg=0.21):
    """Layer list bottom (nearest plate) to top. z0 = distance from the plate's face to the bottom copper."""
    b, i2, i1, t = cu[3], cu[2], cu[1], cu[0]
    z = [z0, z0 + b + prepreg]; top = z0 + total - t
    z += [top - prepreg - i1, top]
    return [(z[0], b), (z[1], i2), (z[2], i1), (z[3], t)]


if __name__ == "__main__":
    core = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cores.json")))["E14/PLT14-3F4-A100"]
    print("DC check of one foil (1.000 is exact): %.4f" % foil_check())
    turns = [[0], [1, 2], [3]]; f0 = 2.077e6
    for name, z0, xi, hc in (("board resting on the plate", 0.03, 1.95, .015), ("board lifted against the E half", 0.37, 1.95, .015), ("lifted, finer mesh", 0.37, 1.95, .010), ("lifted, copper 0.5 mm further from the leg", 0.37, 2.45, .015)):
        m, r = mesh(core, stack(z0), xi, 4.95, hc)
        Ld, Rd, _ = solve(m, r, turns, 1e3)
        out = []
        for h in (1, 2, 3): L, R, I = solve(m, r, turns, h * f0); out.append(R / Rd); I1 = I if h == 1 else I1
        L, R, _ = solve(m, r, turns, f0)
        print("%-42s AL %.1f nH  Rdc %.2f mohm/m  Rac/Rdc at 1,2,3 x f: %s  layer currents %s" % (name, 2 * L * 5e-3 * 1e9 / 9 , Rd * 1e3, ["%.1f" % x for x in out], np.round(abs(I1), 2)), len(r))

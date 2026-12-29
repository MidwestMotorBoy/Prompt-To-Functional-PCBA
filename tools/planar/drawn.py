"""drawn.py: inductance, resistance and turns of a board winding, from the copper as it stands on the finished board.

python3 drawn.py <items.json from copper_items.py> <job.json> [--f=200e3] [--temp=80] [--h=0.1] [--json=out.json]
job: {"core": key in cores.json, "spacer": mm of film under all legs, "leg_gap": mm ground into the centre leg, "cu": [mm per layer, top first],
      "dielectric": [mm between layers], "lift": mm between board and E half (or "rest": mm between board and plate), "part": "L1", "ports": {"L": ["1", "2"]}}
A port runs from one pad of the part to another; its first pad is the dotted end.
"expect": {"L": {"turns": 2, "L_uH": 1.81, "R_mohm": 2.63}} is optional: what the winding was designed for. Exit 1 if the board is off by more than
15 % in inductance or resistance, or 0.05 turn, or if a ring closes round a leg.

Nothing is taken from the drawing of the winding: pours, tracks, pads, barrels and turns are simply copper, on a grid of h.
1. Current. Every layer is a resistive sheet, joined by the plated holes. Each port is driven with 1 A. Then 1 V is induced round
   each leg of the core in turn: a sound winding lets no current flow, a bridged turn or a ring of plane does.
2. Field. Each of those current patterns goes into a 3-D magnetic solve with the core, fringing and end turns included (as box3d.py).
3. Circuit. The induced rings are closed on themselves at frequency f; what is left at the ports is the inductance and resistance.
Not in it: skin and proximity loss (window.py has that), and gaps or bridges narrower than about h (short_check.py has those)."""
import json, sys
import numpy as np, scipy.sparse as sp, shapely
from scipy.sparse.csgraph import connected_components
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely import make_valid
import box3d
from inductor import core
from winding6 import slots
MU0 = 4e-7 * np.pi


def load(items, ref):
    """copper per layer and pads of the part, in the core's own frame (mm, long axis along x)"""
    X, Y, a = items["at"][ref]; a = np.radians(a); ca, sa = np.cos(a), np.sin(a)
    tr = lambda p: [((x - X) * ca - (y - Y) * sa, (x - X) * sa + (y - Y) * ca) for x, y in p]
    lay, pads = {}, {}
    for l, k, n, r, ps in items["items"]:
        g = make_valid(unary_union([Polygon(tr(p[0]), [tr(q) for q in p[1:]]) for p in ps if len(p[0]) > 2]))
        if g.is_empty: continue
        lay.setdefault(l, []).append(g)
        if k == "pad" and r.split(".")[0] == ref: pads.setdefault(r.split(".")[1], []).append((g.area, l, g))
    order = sorted(lay, key=lambda l: 0 if l == "F.Cu" else 99 if l == "B.Cu" else int(l[2:-3]))      # top to bottom; KiCad's own numbering puts the bottom second
    return {l: unary_union(lay[l]) for l in order}, pads, [tr([q[:2]])[0] + (q[2],) for q in items["holes"]]


def sheets(cop, pads, holes, c, job, temp, h):
    """grid of conductors; returns the current patterns of the ports and of the induced rings"""
    names = list(cop); cu = job["cu"]; nl = len(names); rho = 1.724e-5 * (1 + .00393 * (temp - 20)); W = np.array([1.0, 1.0]) * 0
    b = unary_union([p[2] for q in pads.values() for p in q] + slots(c)).bounds; m = 3.0; x0, y0, x1, y1 = [np.floor(v / (4 * h)) * 4 * h for v in (b[0] - m, b[1] - m)] + [np.ceil(v / (4 * h)) * 4 * h for v in (b[2] + m, b[3] + m)]
    nx, ny = int(round((x1 - x0) / h)), int(round((y1 - y0) / h)); xs, ys = x0 + (np.arange(nx) + .5) * h, y0 + (np.arange(ny) + .5) * h; gx, gy = np.meshgrid(xs, ys, indexing="ij")
    M = np.stack([shapely.contains_xy(cop[n], gx, gy) for n in names]); idx = np.arange(nl * nx * ny).reshape(nl, nx, ny); R, C, G = [], [], []
    for k in range(nl):
        for a, d, e in ((idx[k][:-1], idx[k][1:], M[k][:-1] & M[k][1:]), (idx[k][:, :-1], idx[k][:, 1:], M[k][:, :-1] & M[k][:, 1:])): R.append(a[e]); C.append(d[e]); G.append(np.full(e.sum(), cu[k] / rho))
    dz = [job["dielectric"][k] + (cu[k] + cu[k + 1]) / 2 for k in range(nl - 1)]; vr, vc, vg = [], [], []
    for x, y, dr in holes:
        if not (x0 + 1 < x < x1 - 1 and y0 + 1 < y < y1 - 1): continue
        near = np.argwhere(np.hypot(gx - x, gy - y) <= dr / 2 + h / 2); area = np.pi * (dr + .018) * .018
        for i, j in near:
            for k in range(nl - 1): vr.append(idx[k, i, j]); vc.append(idx[k + 1, i, j]); vg.append(area / len(near) / rho / dz[k])
    nlat = [len(g) for g in R]; R, C, G = np.concatenate(R + [vr]).astype(int), np.concatenate(C + [vc]).astype(int), np.concatenate(G + [vg]); N = idx.size
    A = sp.coo_matrix((np.r_[G, G, -G, -G], (np.r_[R, C, R, C], np.r_[R, C, C, R])), (N, N)).tocsr(); deg = A.diagonal() > 0; live = np.where(deg)[0]; nc, lab = connected_components(A[live][:, live]); first = np.unique(lab, return_index=True)[1]
    Al = A[live][:, live].tolil(); Al.setdiag(Al.diagonal() + np.isin(np.arange(len(live)), first) * G.max()); Al = Al.tocsr(); full = np.full(N, -1); full[live] = lab
    def tip(num):
        _, l, g = max(pads[num], key=lambda p: p[0]); q = [p for p in pads[num] if p[0] > .9 * g.area]; bx = g.bounds; up = bx[1] + bx[3] > 0; row = box(bx[0], bx[3] - .4, bx[2], bx[3]) if up else box(bx[0], bx[1], bx[2], bx[1] + .4)
        s = np.stack([shapely.contains_xy(row, gx, gy) if n in [p[1] for p in q] else np.zeros(gx.shape, bool) for n in names]) & M; return s, row, names.index(l)
    rhs, back = [], []
    for p, (a, d) in job["ports"].items():
        (sa, ra, la), (sd, rd, _) = tip(a), tip(d); inj = (sa / sa.sum()).astype(float) - sd / sd.sum()
        if full[idx[sa][0]] != full[idx[sd][0]]: raise SystemExit("port %s: pads %s and %s are not joined by copper" % (p, a, d))
        rhs.append(inj.ravel()); strip = shapely.contains_xy(box(*unary_union([ra, rd]).bounds), gx, gy); back.append((strip, -inj.sum(0), la))
    emf = []
    for s in slots(c):
        q = s.representative_point() if not s.contains(s.centroid) else s.centroid; e = np.zeros((nx, ny - 1)); e[xs > q.x, int(round((q.y - y0) / h)) - 1] = 1.; ey = np.zeros(len(G)); o = 0
        for k in range(nl): o += nlat[2 * k]; ey[o:o + nlat[2 * k + 1]] = e[M[k][:, :-1] & M[k][:, 1:]]; o += nlat[2 * k + 1]
        emf.append(ey); rhs.append(np.bincount(C, G * ey, N) - np.bincount(R, G * ey, N))
    V = np.zeros((len(rhs), N)); V[:, live] = np.array(box3d.solve(Al, [r[live] for r in rhs], tol=1e-9)); I = [G * (v[R] - v[C]) for v in V]; np_ = len(back)
    for i, ey in enumerate(emf): I[np_ + i] += G * ey
    keep = [i for i in range(len(I)) if i < np_ or np.sum(I[i] ** 2 / G) > 1.0]        # a ring of less than 1 ohm counts
    out = []
    for i in keep:
        Ix, Iy, o = np.zeros((nl, nx + 1, ny)), np.zeros((nl, nx, ny + 1)), 0
        for k in range(nl):
            e = M[k][:-1] & M[k][1:]; Ix[k, 1:-1][e] = I[i][o:o + nlat[2 * k]]; o += nlat[2 * k]; e = M[k][:, :-1] & M[k][:, 1:]; Iy[k, :, 1:-1][e] = I[i][o:o + nlat[2 * k + 1]]; o += nlat[2 * k + 1]
        if i < np_:                                                                      # the outside world closes the port with a flat strip along the tab tips
            st, inj, l = back[i]; id2 = -np.ones(st.shape, int); id2[st] = np.arange(st.sum()); h1, h2 = st[:-1] & st[1:], st[:, :-1] & st[:, 1:]; r, d = np.r_[id2[:-1][h1], id2[:, :-1][h2]], np.r_[id2[1:][h1], id2[:, 1:][h2]]; n = st.sum(); w = np.ones(len(r))
            B = sp.coo_matrix((np.r_[w, w, -w, -w], (np.r_[r, d, r, d], np.r_[r, d, d, r])), (n, n)).tolil(); B[0, 0] += 1; v = sp.linalg.spsolve(B.tocsc(), inj[st]); f = v[r] - v[d]; Ix[l, 1:-1][h1] += f[:h1.sum()]; Iy[l, :, 1:-1][h2] += f[h1.sum():]
        out.append((Ix, Iy))
    Rm = np.array([[np.sum(I[i] * I[j] / G) for j in keep] for i in keep]); return out, Rm, np_, (x0, y0, nx, ny), [names, keep]


def field(pat, grid, c, job, h, hc=0.4, mur=3000., pad=22.):
    """energy matrix (henry) of the current patterns with the core"""
    x0, y0, nx, ny = grid; a, b, o, D, wh, bk, pl = c["leg"] / 2, c["inner"] / 2, c["outer"] / 2, c["depth"] / 2, c["window_h"], c["back"], c["plate"]; cu, d = job["cu"], job["dielectric"]; nl = len(cu); sg = job.get("spacer", 0); gt = sg + job.get("leg_gap", 0); H = sum(cu) + sum(d)
    top = sg + wh - job["lift"] if "lift" in job else job["rest"] + H; zl = []; z = top
    for k in range(nl): zl.append(z - cu[k] / 2); z -= cu[k] + (d[k] if k < nl - 1 else 0)
    def ax(lo, n, marks):
        e = box3d.axis(sorted({round(lo, 6), round(lo + n * h, 6)} | {round(v, 6) for v in marks}), lambda m: hc); return np.r_[box3d.grade(e[0], e[0] - pad, hc, 4)[::-1], e, box3d.grade(e[-1], e[-1] + pad, hc, 4)]
    X, Y = ax(x0, nx, (-o, -b, -a, 0, a, b, o)), ax(y0, ny, (-D, 0, D)); zs = sorted({-pl, 0., sg, gt, sg + wh, sg + wh + bk} | {round(v, 6) for v in zl}); Z = box3d.axis(zs, lambda m: max(.03, min(.25, gt / 5 if gt else .25)) if -.01 < m < gt + .01 else (.25 if 0 < m < sg + wh else .6)); Z = np.r_[box3d.grade(Z[0], Z[0] - pad, .6, 4)[::-1], Z, box3d.grade(Z[-1], Z[-1] + pad, .6, 4)]
    mx, my, mz = [(q[1:] + q[:-1]) / 2 for q in (X, Y, Z)]; x, y, z = np.meshgrid(abs(mx), abs(my), mz, indexing="ij", sparse=True); foot = (x < o) & (y < D)
    fe = foot & (((z > -pl) & (z < 0)) | ((z > sg + wh) & (z < sg + wh + bk)) | ((z > sg) & (z < sg + wh) & ((x > b) | ((x < a) & (z > gt))))); mu = np.where(fe, mur, 1.) * MU0; A, P = box3d.matrix([q * 1e-3 for q in (X, Y, Z)], mu)
    # fine currents gathered on the lines of the field grid: control volumes run from cell middle to cell middle
    def line(b_, lo, n):
        W = np.zeros((len(b_), n + 1)); q = (b_ - lo) / h
        for i, v in enumerate(q):
            if 0 <= v < n: k = int(v + 1e-9); f = v - k; W[i, k] += 1 - f; W[i, min(k + 1, n)] += f
        return sp.csr_matrix(W)
    def part(b_, lo, n): e = lo + np.arange(n + 1) * h; B = np.r_[-1e9, b_, 1e9]; return sp.csr_matrix(np.maximum(0, np.minimum(B[1:, None], e[None, 1:]) - np.maximum(B[:-1, None], e[None, :-1])) / h)
    Wx, Wy, Ax, Ay = line(mx, x0, nx), line(my, y0, ny), part(mx, x0, nx), part(my, y0, ny); pl_ = [int(np.argmin(abs(Z - v))) for v in zl]; ref = nl // 2; F, rhs, turns = [], [], []
    for Ix, Iy in pat:
        jx = np.stack([Wx @ (Ay @ q.T).T for q in Ix]); jy = np.stack([Ax @ (Wy @ q.T).T for q in Iy]); Sx, Sy = jx.sum(0), jy.sum(0); psi = np.cumsum(Sx, 1)[:, :-1]; err = np.abs(np.diff(psi, axis=0) + Sy[1:-1]).max()
        if err > 2e-3 * max(1e-9, np.abs(psi).max()): raise SystemExit("current pattern is not closed (%.2g of %.2g)" % (err, np.abs(psi).max()))
        fx, fy, fz = np.zeros(P[0].shape), np.zeros(P[1].shape), np.zeros(P[2].shape)
        for k in range(nl): r = 1. if k == ref else 0.; fx[:, :, pl_[k]:] += (jy[k] - r * Sy)[1:-1][:, :, None]; fy[:, :, pl_[k]:] -= (jx[k] - r * Sx)[:, 1:-1][:, :, None]
        fz[:, :, pl_[ref] - 1] = psi; F.append((fx, fy, fz)); s = np.zeros(mu.shape); w = [p * f for p, f in zip(P, F[-1])]
        s[:-1] -= w[0]; s[1:] += w[0]; s[:, :-1] -= w[1]; s[:, 1:] += w[1]; s[:, :, :-1] -= w[2]; s[:, :, 1:] += w[2]; rhs.append(s.ravel()); turns.append(float(psi[np.argmin(abs(mx)), np.argmin(abs(my))]))
    ph = box3d.solve(A, rhs, pin=True); n = len(pat); L = np.zeros((n, n))
    for i in range(n):
        p = ph[i].reshape(mu.shape); w = [P[0] * (F[i][0] + p[:-1] - p[1:]), P[1] * (F[i][1] + p[:, :-1] - p[:, 1:]), P[2] * (F[i][2] + p[:, :, :-1] - p[:, :, 1:])]
        for j in range(n): L[i, j] = sum(np.sum(u * v) for u, v in zip(w, F[j]))
    return (L + L.T) / 2, turns, mu.size


def run(items, job, f=200e3, temp=80., h=.1, hc=.4, mur=3000.):
    c = core(job["core"]); cop, pads, holes = load(items, job["part"]); pat, R, n, grid, (names, keep) = sheets(cop, pads, holes, c, job, temp, h)
    if len(names) != len(job["cu"]): raise SystemExit("the board has %d copper layers, the job %d" % (len(names), len(job["cu"])))
    L, turns, cells = field(pat, grid, c, job, h, hc, mur); w = 2 * np.pi * f; Zm = R + 1j * w * L; Z = Zm[:n, :n]
    if len(keep) > n: Z = Z - Zm[:n, n:] @ np.linalg.solve(Zm[n:, n:], Zm[n:, :n])
    p = list(job["ports"]); La = Z.imag / w; o = dict(part=job["part"], ports=p, turns=[round(t, 3) for t in turns[:n]], R_dc_mohm=[R[i, i] * 1e3 for i in range(n)], L_dc_uH=(L[:n, :n] * 1e6).tolist(), f_Hz=f, L_uH=(La * 1e6).tolist(), R_mohm=[Z[i, i].real * 1e3 for i in range(n)],
        rings=[dict(leg=("centre", "one side", "other side")[k - n], R_mohm=1e3 / R[i, i] ) for i, k in enumerate(keep) if k >= n])
    o["leakage_nH"] = {"%s, %s shorted" % (p[i], p[j]): (La[i, i] - La[i, j] ** 2 / La[j, j]) * 1e9 for i in range(n) for j in range(n) if i != j}; return o


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]; k = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--")); out = k.pop("json", None); jobs = json.load(open(a[1])); jobs = jobs if isinstance(jobs, list) else [jobs]; it = json.load(open(a[0])); res = []
    for j in jobs:
        r = run(it, j, **{q: float(v) for q, v in k.items()}); res.append(r); print("== %s, %.0f kHz" % (r["part"], r["f_Hz"] / 1e3))
        for i, p in enumerate(r["ports"]): print("%-4s %6.3f turns  %7.2f mohm DC  %8.4f uH at DC  %8.4f uH and %7.2f mohm with closed rings" % (p, r["turns"][i], r["R_dc_mohm"][i], r["L_dc_uH"][i][i], r["L_uH"][i][i], r["R_mohm"][i]))
        for q, v in r["leakage_nH"].items(): print("     leakage %s: %.1f nH" % (q, v))
        print("     rings round a leg:", "; ".join("%s leg %.2f mohm" % (q["leg"], q["R_mohm"]) for q in r["rings"]) or "none")
        got = dict(turns=[abs(t) for t in r["turns"]], L_uH=[r["L_uH"][i][i] for i in range(len(r["ports"]))], R_mohm=r["R_dc_mohm"]); say = ["a ring closes round the %s leg" % q["leg"] for q in r["rings"]]
        for p, e in j.get("expect", {}).items():
            for q, v in e.items():
                g = got[q][r["ports"].index(p)]
                if abs(g - v) > (.05 if q == "turns" else .15 * v): say.append("%s %s: %.3f on the board, %.3f designed" % (p, q, g, v))
        r["faults"] = say; [print("DRAWN COPPER:", q) for q in say]
    print("drawn copper:", "FAIL" if any(r["faults"] for r in res) else "pass" if any(j.get("expect") for j in jobs) else "nothing to compare with")
    if out: json.dump(res, open(out, "w"), indent=1)
    sys.exit(1 if any(r["faults"] for r in res) else 0)

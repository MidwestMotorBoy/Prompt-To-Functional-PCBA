"""mc.py: Monte Carlo of pin against block between square park tiles. mm, degrees. `python3 mc.py` (under a minute).
S = sourced, G = guess. Every 'lim' is taken as 3 sigma of a normal, unless 'flat' (equal chance inside the limit).
Frame per side: t along the side (right seen from outside), n outward, z up. Pin at +T of tile A meets the block at -T of tile B."""
import numpy as np, sys, time
from scipy.optimize import linprog
L0 = dict(
 face=.15,      # print: each face to the tile's middle (so width +/-0.21). G, good tuned printer; Hubs/Xometry limit for desktop FDM is +/-0.5
 bump=.15,      # print: bump or pocket along the side. G
 post=.15,      # print: each screw post, per axis. G
 play=.135,     # flat disc: (3.20 hole - about 2.93 M3 thread) / 2. hole from repo, S-ish
 hole=.075,     # JLC hole position. S
 zpost=.15,     # print: height of posts over the base, at a side. G
 rock=.25,      # base warp, table, height at a side with its tilt. G
 thick=.16,     # JLC 1.6 mm +/-10 %. S
 bow=.75,       # percent of the diagonal, IPC limit, cylindrical. S
 pin_t=.15, pin_n=.15,   # foot 2.0 x 0.5 in a 2.3 x 0.8 slot leaves +/-0.15 both ways (repo + data sheet)
 blk_t=.15, blk_n=.20,   # block by hand, no stop. G
 pin_len=.10, blk_len=.05,      # S; the block's 10 +/-0.1 is half at each end
 solder=.05, pin_pitch=1.5, pin_yaw=2.0, blk_yaw=1.5,  # G
 gap=.40,       # flat 0..gap, rest gap of closed faces (brief)
 p=.30,         # play of bump in pocket, each way. G; tol.py had .50
 shrink=.0, mixed=.0,    # percent: common to all tiles; extra on a random half of the tiles
 pinz=.80, blkw=3.0, blkh=2.0, edge=.20, bias=1.15)
TT = np.array([6., 16., 11.]); SIDES = [(1, 0), (0, 1), (-1, 0), (0, -1)]   # n of side 0..3; t = z x n
rng = np.random.default_rng(1)
g = lambda lim, *s: rng.normal(0, lim / 3, s) if lim else np.zeros(s)

def place(e, b, p, nx, ny):
    """Centres of tiles along x. Faces never overlap, bumps hold sideways slip inside +/-p, magnets close as many gaps as possible.
    Friction decides the rest: a random mix of two random solutions of least total gap. e[tile,side] face, b[tile,side] bump error."""
    n = nx * ny; I = lambda i, j: j * nx + i; A, B, c = [], [], np.zeros(n)
    for j in range(ny):
        for i in range(nx - 1):
            a, q = I(i, j), I(i + 1, j); r = np.zeros(n); r[a] = 1; r[q] = -1; A.append(r); B.append(-(e[a, 0] + e[q, 2])); c -= r
    for j in range(ny - 1):
        for i in range(nx):
            a, q = I(i, j), I(i, j + 1); r = np.zeros(n); r[a] = 1; r[q] = -1; k = b[a, 1] - b[q, 3]
            A.append(r); B.append(p - k); A.append(-r); B.append(p + k)
    out = []
    for _ in range(2):
        s = linprog(c + rng.normal(0, .02, n) - 0, A_ub=np.array(A), b_ub=np.array(B), bounds=[(-9, 9)] * n, method="highs"); out.append(s.x if s.status == 0 else None)
    if out[0] is None or out[1] is None: return None
    f = rng.uniform(); return f * out[0] + (1 - f) * out[1]

def run(M=250, R=40, nx=5, ny=4, drop=1, single=False, **kw):
    """M assemblies, each reused R times with fresh board, height and solder errors. Returns arrays [set, joint, direction, contact]."""
    L = {**L0, **kw}; n = nx * ny
    size = lambda *s: -50.8 * (L["shrink"] + L["mixed"] * rng.integers(0, 2, s)) / 100
    if single: nx, ny, n, drop = 2, 1, 2, 0
    Xs, Es, Ys, bad = [], [], [], 0
    N = M * R
    if single:
        e = g(L["face"], N, n, 4) + size(N, n)[..., None]; b = g(L["bump"], N, n, 4); X = np.zeros((N, n)); Y = np.zeros((N, n))
        X[:, 1] = e[:, 0, 0] + e[:, 1, 2]; Y[:, 1] = b[:, 0, 0] - b[:, 1, 2] + rng.uniform(-L["p"], L["p"], N)
    else:
        for _ in range(M):
            while True:
                e = g(L["face"], n, 4) + size(n)[:, None]; b = g(L["bump"], n, 4)
                x = place(e, b, L["p"], nx, ny)
                # the y axis is the same problem with the grid turned: sides 1/3 play 0/2, bumps of sides 0/2 play 1/3
                o = np.arange(n).reshape(ny, nx).T.ravel(); y = None if x is None else place(e[o][:, [1, 0, 3, 2]], b[o][:, [1, 0, 3, 2]], L["p"], ny, nx)
                if y is not None: break
                bad += 1
            yy = np.empty(n); yy[o] = y; Xs.append(x); Ys.append(yy); Es.append(e)
        X, Y, e = (np.repeat(np.array(q), R, 0) for q in (Xs, Ys, Es))
    # board in the tile
    a, r = rng.uniform(0, 2 * np.pi, (N, n)), L["play"] * np.sqrt(rng.uniform(0, 1, (N, n)))
    D = np.stack([r * np.cos(a), r * np.sin(a)], -1) + g(L["post"] / 2, N, n, 2) + g(L["hole"] / 2, N, n, 2)
    rot = g(np.hypot(L["post"], L["hole"]) / 2 / 37, N, n) + rng.uniform(-1, 1, (N, n)) * L["play"] / 52.3 * .7
    kap = g(8 * L["bow"] / 100 / 138, N, n); ax = rng.integers(0, 2, (N, n)); thick = g(L["thick"], N, n); tilt = g(L["rock"] / 50.8, N, n, 2)
    def side(q, k):
        m = np.array(SIDES[k]); t = np.array([-m[1], m[0]]); o = (q,)
        on = (ax[:, q] == (0 if k % 2 == 0 else 1)); z = np.where(on, 506, -624) * kap[:, q]; sl = np.where(on, 48.8, 0) * kap[:, q] + tilt[:, q] @ m
        z = z + tilt[:, q] @ m * 50.8 + thick[:, q] + g(L["zpost"], N); dt, dn, th = D[:, q] @ t, D[:, q] @ m, rot[:, q]
        py, pp, by = np.radians(g(L["pin_yaw"], N, 3)), np.radians(g(L["pin_pitch"], N, 3)), np.radians(g(L["blk_yaw"], N, 3))
        pin = (dt[:, None] + 48.8 * th[:, None] + g(L["pin_t"], N, 3) + g(L["hole"], N, 3) + 4.5 * (py + th[:, None] * .5),
               dn[:, None] - th[:, None] * TT + g(L["pin_n"], N, 3) + g(L["hole"], N, 3) + g(L["pin_len"], N, 3),
               z[:, None] + g(L["solder"], N, 3) + 3.35 * (pp + sl[:, None]), th[:, None] + py, sl[:, None] + pp)
        blk = (dt[:, None] + 48.8 * th[:, None] + g(L["blk_t"], N, 3) + 5 * by,
               dn[:, None] + th[:, None] * TT + g(L["blk_n"], N, 3) + g(L["blk_len"], N, 3),
               z[:, None] + np.abs(g(L["solder"], N, 3)) + 1.8 * sl[:, None], th[:, None] + by, sl[:, None])
        return pin, blk, e[:, q, k][:, None]
    J = [(j * nx + i, j * nx + i + 1, 0) for j in range(ny) for i in range(nx - 1)] + [(j * nx + i, j * nx + i + nx, 1) for j in range(ny - 1) for i in range(nx)]
    if drop: J = [q for q in J if n - 1 not in q[:2]]
    res = [[], [], [], [], [], []]
    for A_, B_, k in J:
        pa, ba, ea = side(A_, k); pb, bb, eb = side(B_, k + 2)
        cn, ct = (X, Y) if k == 0 else (Y, X); sg = 1 if k == 0 else -1          # t of side 0 is +y, of side 1 is -x
        sl = sg * (ct[:, A_] - ct[:, B_])[:, None]; open_ = (cn[:, B_] - cn[:, A_])[:, None] - ea - eb
        gp = open_ + rng.uniform(0, L["gap"], (N, 1)); wedge = g(.15, N, 1) / 101.6
        two = []
        for P, Q, s, ep, eq in ((pa, bb, sl, ea, eb), (pb, ba, sl, eb, ea)):     # swapping the pair turns t round, so the slip keeps its sign
            two.append((P[0] + Q[0] + s, P[2] - Q[2], L["bias"] + P[1] + Q[1] - ep - eq - gp, np.degrees(P[3] + Q[3] + wedge), np.degrees(P[4] + Q[4]), np.broadcast_to(open_, P[0].shape)))
        for h in range(6): res[h].append(np.stack([two[0][h], two[1][h]], 1))
    return [np.stack(q, 1) for q in res], L, bad

def judge(r, L, travel):
    x, z, c = r[:3]; z = z + L["pinz"]
    off = (abs(x) > L["blkw"] / 2 - L["edge"]) | (z > L["blkh"] - L["edge"]) | (z < 0)          # the crown's top misses the flat face
    hang = (abs(x) > L["blkw"] / 2 - .45) | (z > L["blkh"] - .45) | (z < .45)                     # part of the 0.9 mm tip is past the edge
    lost = off | (c <= 0); weak = lost | (c < .3); bot = ~off & (c > travel)
    f = lambda m: (m.mean(), m[..., :2].all(2).mean(), (m[..., :2].all(2).any(-1) | m[..., 2].any(-1)).mean(), (m[..., :2].all(2).any(-1) | m[..., 2].any(-1)).any(-1).mean())
    h = lambda m: (m.mean(), m[..., :2].all(2).mean(), m.any((-1, -2)).mean(), m.any((-1, -2, -3)).mean())
    return dict(lost=f(lost), weak=f(weak), bottoms=h(bot), hangs=h(hang), off=h(off))
pc = lambda v, q: np.percentile(abs(v), q)
def spread(r):
    m = np.median(r[2]); return " | ".join(f"{n} {pc(v, 95):.2f}/{pc(v, 99.7):.2f}" for n, v in (("x", r[0]), ("z", r[1]), ("depth about %.2f:" % m, r[2] - m), ("yaw", r[3]), ("pitch", r[4]), ("extra gap", r[5])))
def show(r, L, *tr):
    for t in tr:
        for k, v in judge(r, L, t).items():
            if k in ("lost", "weak", "hangs", "off") and t != tr[0]: continue
            print(f"    {k + (' at %.1f' % t if k == 'bottoms' else ''):15s}" + "  ".join(f"{n} {100 * q:.3g} %" for n, q in zip(("contact", "net pair", "joint", "19-set"), v)))
if __name__ == "__main__":
    t0 = time.time(); S = dict(M=1, R=200000, single=True)
    print("ONE JOINT, 95 % / 99.7 %"); r, L, _ = run(**S); print("  ", spread(r)); show(r, L, 2.0, 1.4); base = [np.var(v) for v in r]
    L_ = L0; s = lambda *k: 2 * sum(L_[q] for q in k); rad = np.radians
    print("  worst case: x %.2f  z %.2f  depth %.2f" % (s("post", "play", "hole", "hole", "bump") + L_["p"] + .30 + 48.8 * 2 * (.135 / 52.3) + 4.5 * rad(2) + 5 * rad(1.5),
          s("zpost", "rock", "thick") + .22 + .27 + .1 + 3.35 * rad(1.5 + 1.2 + .28), s("face", "post", "play", "hole") + .15 + .2 + .1 + .05 + .075 + .2))
    print("  share of variance removed when a cause is zero:")
    for n, kw in dict(bump_play=dict(p=0), bump_position=dict(bump=0), posts=dict(post=0), screw_play=dict(play=0), drill=dict(hole=0), hand_place=dict(pin_t=0, blk_t=0, pin_n=0, blk_n=0), hand_angle=dict(pin_yaw=0, pin_pitch=0, blk_yaw=0),
                      post_height=dict(zpost=0), rock_warp=dict(rock=0), thickness=dict(thick=0), bow=dict(bow=0), faces=dict(face=0), rest_gap=dict(gap=0), lengths=dict(pin_len=0, blk_len=0)).items():
        q = run(M=1, R=100000, single=True, **kw)[0]; d = [100 * (1 - np.var(a) / b) for a, b in zip(q, base)]; print(f"    {n:14s} x {d[0]:3.0f}  z {d[1]:3.0f}  depth {d[2]:3.0f}  yaw {d[3]:3.0f}  pitch {d[4]:3.0f}")
    print("GRID 4 x 5, one corner tile left out (19 tiles, 29 joints)")
    poor = dict(face=.35, bump=.35, post=.35, zpost=.25, rock=.5)
    G = dict(now={}, bump_play_05=dict(p=.5), half_PLA_half_PETG=dict(mixed=.3), same_tight_bumps=dict(mixed=.3, p=.15), poor_print=poor, poor_print_play_05=dict(poor, p=.5))
    for n, kw in G.items():
        r, L, bad = run(M=60, R=60, **kw); print(f"  {n}: {spread(r)}  | bumps could not fit: {bad} of {60 + bad}"); show(r, L, 2.0, 1.4)
    print(f"{time.time() - t0:.0f} s\nCHEAP CHANGES, one joint; good print, then poor print")
    V = dict(now={}, solder_jig=dict(pin_t=.05, pin_n=.05, blk_t=.05, blk_n=.07, pin_yaw=.7, pin_pitch=.7, blk_yaw=.5), rib_clamps_tab=dict(bow=.0), key_at_contacts=dict(post=.05, play=.07), oval_no_key=dict(play=.30),
             tight_bumps=dict(p=.15), pin_axis_1_0=dict(pinz=1.0), block_3_tall_2_wide=dict(blkh=3., blkw=2.), block_3_tall_3_wide_axis_1_5=dict(blkh=3., pinz=1.5), block_4_wide=dict(blkw=4.), recess_block_more_03=dict(bias=.85), gap_02=dict(gap=.2), thickness_same_batch=dict(thick=.05))
    V["jig+rib+key"] = {**V["solder_jig"], **V["rib_clamps_tab"], **V["key_at_contacts"]}; V["bias .85+axis 1.0"] = dict(bias=.85, pinz=1.0)
    for n, kw in V.items():
        o = f"  {n:30s}"
        for pr in ({}, poor):
            r, L, _ = run(M=1, R=100000, single=True, **{**pr, **kw}); a = judge(r, L, 1.4); o += f" x {pc(r[0], 99.7):.2f} z {pc(r[1], 99.7):.2f} d {pc(r[2] - np.median(r[2]), 99.7):.2f} lost {100 * a['lost'][0]:.3g}% hangs {100 * a['hangs'][0]:.3g}% bottoms1.4 {100 * a['bottoms'][0]:.3g}%  ||"
        print(o)
    print(f"{time.time() - t0:.0f} s")

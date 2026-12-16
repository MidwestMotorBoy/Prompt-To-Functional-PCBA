"""Electric-field coupling from switching copper to every other net: 3-D finite-difference Laplace solve on the real
copper of a box round the aggressor nets.  Aggressor group = 1 V, every other conductor = 0 V; the charge induced on a
net is its coupling capacitance to the group.  xy grid H (0.05 mm), graded z through the board's own stack (its
stack-up block, board.py) + air. Switch groups: tools/copper/boardpack.py switch_groups ($COUP_GROUPS, else one group
per switching net of BOARD_CONSTRAINTS with the QUIET_AGG nets tied to it).
PCB=<board> TAG=<tag> python coup.py [group indices]  ->  coup_<tag>.json
Checked against FastCap2 and a 2-D finite-element reference in spikes/07-coupling-calibration: with the default
COUP_RASTER=edge, coupling is within about 7 % on side-by-side and stacked copper and reads up to 13 % high on vias and
pad corners, at the default 0.05 mm cells.  Magnetic coupling is not modelled."""
import numpy as np, os, json, sys, time
import scipy.sparse as sp, pyamg
from PIL import Image, ImageDraw
from peec import Model, LAYERS, REF, FP, SEG, VIA, ZON, padpoly, padlayers
from board import STACKUP, BOARD_T
import boardpack

E0 = 8.854e-15            # F/mm
H = float(os.environ.get('H', '0.05'))
MARGIN = float(os.environ.get('MARGIN', '1.5'))
WALL = os.environ.get('COUP_WALL', 'mirror')     # box side walls: 'mirror' (no field leaves) or 'ground' (0 V)
# 'centre': a cell is copper when at least half of it is covered, for every kind of copper (spike 07: the loop solver's
# raster keeps every cell a via or track touches, which made a 0.6 mm via pad 0.65 mm wide and read vias ~20 % high).
# 'edge' (default): 'centre' plus the true distance from a free cell to the copper edge on every link that ends on
# copper (from the covered share of the two cells), so a gap is as wide as drawn, not one cell wider.
# 'peec' is the old behaviour (the loop solver's raster).
RASTER = os.environ.get('COUP_RASTER', 'edge')
TAG = os.environ['TAG']
allnets = sorted(set([p['net'] for fp in FP for p in fp['pads'] if p['net']] + [s['net'] for s in SEG if s['net']]
                     + [z['net'] for z in ZON if z['net']] + [v['net'] for v in VIA if v['net']]))
GROUPS = boardpack.switch_groups(FP)
# z levels (mm, 0 = top of F.Cu, positive down) and what sits on them, from the board's stack-up
# (Monolith: F 0, 0.035, 0.07; In1..In4 at 0.27, 0.5875, 0.995, 1.3125; B 1.53, 1.565, 1.60)
_FL, _BL = LAYERS[0], LAYERS[-1]
ZF = [0.0, STACKUP[_FL]['z'], round(STACKUP[_FL]['t'], 6)]
ZI = {L: STACKUP[L]['ztop'] for L in LAYERS[1:-1]}
ZB = [STACKUP[_BL]['ztop'], STACKUP[_BL]['z'], BOARD_T]
F_BOT, B_TOP = ZF[-1], ZB[0]
def between(a, b):
    g = b - a; n = max(2, int(round(g / 0.055)))
    return [a + g * i / n for i in range(1, n)]
levels = [(-z, None) for z in (1.6, 1.0, 0.6, 0.35, 0.2, 0.1, 0.05)]
levels += [(z, _FL) for z in ZF]
prev = F_BOT
for L in LAYERS[1:-1]:
    levels += [(z, 'via') for z in between(prev, ZI[L])]; levels.append((ZI[L], L)); prev = ZI[L]
levels += [(z, 'via') for z in between(prev, B_TOP)]
levels += [(z, _BL) for z in ZB]
levels += [(BOARD_T + z, None) for z in (0.05, 0.1, 0.2, 0.35, 0.6, 1.0, 1.6)]
ZREF = int(os.environ.get('COUP_ZREF', '1'))   # split every z interval into this many (spike 07 convergence check)
if ZREF > 1:
    _lv = [levels[0]]
    for (za, wa), (zb, wb) in zip(levels[:-1], levels[1:]):
        for i in range(1, ZREF):
            z = za + (zb - za) * i / ZREF
            w = wa if (wa == wb and wa in (_FL, _BL)) else ('via' if F_BOT < z < B_TOP else None)
            _lv.append((z, w))
        _lv.append((zb, wb))
    levels = _lv
ZS = np.array([z for z, _ in levels]); NZ = len(ZS); DZ = np.diff(ZS)
def eps_between(za, zb):
    zm = 0.5 * (za + zb)
    if zm < 0 or zm > BOARD_T: return 1.0
    if zm < F_BOT or zm > B_TOP: return 3.5      # solder mask between outer-layer copper
    return 4.4


def bbox(nets):
    xs = []; ys = []
    for s in SEG:
        if s['net'] in nets: r = s['w'] / 2; xs += [s['x1'] - r, s['x1'] + r, s['x2'] - r, s['x2'] + r]; ys += [s['y1'] - r, s['y1'] + r, s['y2'] - r, s['y2'] + r]
    for fp in FP:
        for p in fp['pads']:
            if p['net'] in nets: r = max(p['w'], p['h']) / 2; xs += [p['x'] - r, p['x'] + r]; ys += [p['y'] - r, p['y'] + r]
    for v in VIA:
        if v['net'] in nets: xs.append(v['x']); ys.append(v['y'])
    for z in ZON:
        if z['net'] in nets:
            for L, pts in z['fills']: xs += [q[0] for q in pts]; ys += [q[1] for q in pts]
    return (min(xs) - MARGIN, max(xs) + MARGIN, min(ys) - MARGIN, max(ys) + MARGIN)


def _circle(x, y, r, n=32):
    return [(x + r * np.cos(2 * np.pi * k / n), y + r * np.sin(2 * np.pi * k / n)) for k in range(n)]


def _stadium(s):
    x1, y1, x2, y2, r = s['x1'], s['y1'], s['x2'], s['y2'], s['w'] / 2
    a = np.arctan2(y2 - y1, x2 - x1); n = 12
    pts = [(x2 + r * np.cos(a - np.pi / 2 + np.pi * k / n), y2 + r * np.sin(a - np.pi / 2 + np.pi * k / n)) for k in range(n + 1)]
    pts += [(x1 + r * np.cos(a + np.pi / 2 + np.pi * k / n), y1 + r * np.sin(a + np.pi / 2 + np.pi * k / n)) for k in range(n + 1)]
    return pts


def raster_centre(m, L):
    """net label per cell on layer L ('via' = the barrels): copper where it covers at least half the cell; a track
    narrower than two cells also keeps the cells on its centre line so it never breaks up"""
    polys = {}; thin = []
    x0, x1, y0, y1 = m.box; pad = 1.0
    def near(xs, ys): return min(xs) < x1 + pad and max(xs) > x0 - pad and min(ys) < y1 + pad and max(ys) > y0 - pad
    if L == 'via':
        for v in VIA:
            if v['net'] in m.nid and near([v['x']], [v['y']]): polys.setdefault(v['net'], []).append(_circle(v['x'], v['y'], max(v['drill'] / 2, H / 2)))
        for fp in FP:
            for p in fp['pads']:
                if p['net'] in m.nid and p['drill'] is not None and '*.Cu' in p['layers'] and near([p['x']], [p['y']]):
                    try: dr = float(p['drill'][1])
                    except Exception: dr = 0.8
                    polys.setdefault(p['net'], []).append(_circle(p['x'], p['y'], dr / 2))
    else:
        for z in ZON:
            if z['keepout'] or z['net'] not in m.nid: continue
            for LL, pts in z['fills']:
                if LL == L and near([q[0] for q in pts], [q[1] for q in pts]): polys.setdefault(z['net'], []).append(pts)
        for sg in SEG:
            if sg['net'] in m.nid and sg['layer'] == L and near([sg['x1'], sg['x2']], [sg['y1'], sg['y2']]):
                polys.setdefault(sg['net'], []).append(_stadium(sg))
                if sg['w'] < 2 * H: thin.append(sg)
        for fp in FP:
            for p in fp['pads']:
                if p['net'] in m.nid and L in padlayers(p) and near([p['x']], [p['y']]):
                    polys.setdefault(p['net'], []).append(_circle(p['x'], p['y'], p['w'] / 2) if p['shape'] == 'circle' else padpoly(p))
        for v in VIA:
            if v['net'] in m.nid and near([v['x']], [v['y']]): polys.setdefault(v['net'], []).append(_circle(v['x'], v['y'], v['size'] / 2))
    a = np.zeros((m.H, m.W), dtype=np.int32); best = np.zeros((m.H, m.W))
    pn = np.zeros((m.H, m.W), dtype=np.int32); pc = np.zeros((m.H, m.W))      # largest partial (< half) cover of a free cell
    for net, ps in polys.items():
        cov = m._cover(ps); sel = (cov >= 0.5) & (cov > best); a[sel] = m.nid[net]; best[sel] = cov[sel]
        sp_ = (cov < 0.5) & (cov > pc); pn[sp_] = m.nid[net]; pc[sp_] = cov[sp_]
    if thin:
        im = Image.fromarray(a); d = ImageDraw.Draw(im)
        for sg in thin:
            p1 = m.P(sg['x1'], sg['y1']); p2 = m.P(sg['x2'], sg['y2'])
            d.line([(p1[0] - 0.5, p1[1] - 0.5), (p2[0] - 0.5, p2[1] - 0.5)], fill=int(m.nid[sg['net']]), width=1)
        a2 = np.array(im, dtype=np.int32); new = (a2 != a); best[new] = 0.5; a = a2
    pn[a > 0] = 0; pc[a > 0] = 0
    return a, best, pn, pc


def run(name, nets, vsw):
    t0 = time.time()
    box = bbox(set(nets)); m = Model(box, allnets, h=H); Hh, W = m.H, m.W
    # via / plated-hole barrels between the copper layers
    im = Image.new('I', (W, Hh), 0); d = ImageDraw.Draw(im)
    for v in VIA:
        if v['net'] in m.nid:
            c = m.P(v['x'], v['y']); r = max(v['drill'] / 2 / H, 0.5); d.ellipse([c[0]-r, c[1]-r, c[0]+r, c[1]+r], fill=m.nid[v['net']])
    for fp in FP:
        for p in fp['pads']:
            if p['net'] in m.nid and p['drill'] is not None and '*.Cu' in p['layers']:
                try: dr = float(p['drill'][1])
                except Exception: dr = 0.8
                c = m.P(p['x'], p['y']); r = dr / 2 / H; d.ellipse([c[0]-r, c[1]-r, c[0]+r, c[1]+r], fill=m.nid[p['net']])
    vial = np.array(im, dtype=np.int32)
    cvl = {}
    if RASTER in ('centre', 'edge'): vial, *cvl['via'] = raster_centre(m, 'via')
    craster = {}
    for L in LAYERS:
        if RASTER in ('centre', 'edge'): craster[L], *cvl[L] = raster_centre(m, L)
        else: craster[L] = np.asarray(m.lab[L], dtype=np.int32)
    lab = np.zeros((NZ, Hh, W), dtype=np.int32)
    for k, (z, what) in enumerate(levels):
        if what is None: continue
        lab[k] = vial if what == 'via' else craster[what]
    agg = np.zeros(len(m.nets) + 1, dtype=bool)
    for n in nets: agg[m.nid[n]] = True
    free = lab == 0
    idx = -np.ones(lab.shape, dtype=np.int64); nf = int(free.sum()); idx[free] = np.arange(nf)
    diag = np.zeros(nf); rhs = np.zeros(nf)
    rows = []; cols = []; vals = []
    cq_a = []; cq_n = []; cq_w = []            # free node a next to conductor net n with weight w
    direct = np.zeros(len(m.nets) + 1)
    # per-level lateral weight eps*dz (half of the interval above + half below)
    wl = np.zeros(NZ)
    for k in range(NZ):
        if k > 0: wl[k] += 0.5 * eps_between(ZS[k-1], ZS[k]) * DZ[k-1]
        if k < NZ - 1: wl[k] += 0.5 * eps_between(ZS[k], ZS[k+1]) * DZ[k]
    # part of each level's lateral weight that lies inside the copper's own thickness: only there does a copper edge
    # face the link as a wall (inner layers are sheets, so none; outer layers 0.07 mm; barrels the whole level)
    wl_in = np.zeros(NZ)
    ext = {_FL: (ZF[0], ZF[-1]), _BL: (ZB[0], ZB[-1]), 'via': (-1.0, 9.0)}
    for k in range(NZ):
        e = ext.get(levels[k][1])
        if e is None: continue
        if k > 0 and e[0] <= 0.5 * (ZS[k-1] + ZS[k]) <= e[1]: wl_in[k] += 0.5 * eps_between(ZS[k-1], ZS[k]) * DZ[k-1]
        if k < NZ - 1 and e[0] <= 0.5 * (ZS[k] + ZS[k+1]) <= e[1]: wl_in[k] += 0.5 * eps_between(ZS[k], ZS[k+1]) * DZ[k]
    def links(ia, ib, la, lb, w, cv=None, w_in=0.0):
        ia = ia.ravel(); ib = ib.ravel(); la = la.ravel(); lb = lb.ravel(); w = np.broadcast_to(w, la.shape) if np.ndim(w) else np.full(la.shape, w)
        w = np.asarray(w).ravel()
        ff = (ia >= 0) & (ib >= 0)
        rows.append(ia[ff].astype(np.int32)); cols.append(ib[ff].astype(np.int32)); vals.append(w[ff])
        np.add.at(diag, ia[ff], w[ff]); np.add.at(diag, ib[ff], w[ff])
        if cv is not None: cv = [x.ravel() for x in cv]       # cover a, cover b, partial net a, b, partial cover a, b
        for side, (a, b_lab) in enumerate(((ia, lb), (ib, la))):
            other = ib if a is ia else ia
            fc = (a >= 0) & (other < 0)
            wf = w[fc]
            if cv is not None:
                # the copper edge sits (1.5 - cover of the copper cell - same-net partial cover of the free cell) cells away
                co = cv[1 - side][fc]; pnf = cv[2 + side][fc]; pcf = cv[4 + side][fc]
                dd = 1.5 - co - np.where(pnf == b_lab[fc], pcf, 0.0)
                wf = wf - w_in + w_in / np.maximum(dd, 0.25)
            np.add.at(diag, a[fc], wf); np.add.at(rhs, a[fc], wf * agg[b_lab[fc]])
            cq_a.append(a[fc].astype(np.int32)); cq_n.append(b_lab[fc]); cq_w.append(wf)
        cc = (ia < 0) & (ib < 0) & (agg[la] != agg[lb])
        if cc.any():
            vict = np.where(agg[la[cc]], lb[cc], la[cc]); np.add.at(direct, vict, w[cc])
    for k in range(NZ):
        w = wl[k]; what = levels[k][1]
        cv = cvl.get(what) if RASTER == 'edge' else None
        cx = None if cv is None else (cv[0][:, :-1], cv[0][:, 1:], cv[1][:, :-1], cv[1][:, 1:], cv[2][:, :-1], cv[2][:, 1:])
        cy = None if cv is None else (cv[0][:-1, :], cv[0][1:, :], cv[1][:-1, :], cv[1][1:, :], cv[2][:-1, :], cv[2][1:, :])
        links(idx[k][:, :-1], idx[k][:, 1:], lab[k][:, :-1], lab[k][:, 1:], w, cx, wl_in[k])
        links(idx[k][:-1, :], idx[k][1:, :], lab[k][:-1, :], lab[k][1:, :], w, cy, wl_in[k])
        if k < NZ - 1:
            links(idx[k], idx[k+1], lab[k], lab[k+1], eps_between(ZS[k], ZS[k+1]) * H * H / DZ[k])
    if WALL == 'ground':
        # side walls of the box held at 0 V (half a cell outside the last cells) instead of the default mirror
        for k in range(NZ):
            for sl in (idx[k][0, :], idx[k][-1, :], idx[k][:, 0], idx[k][:, -1]):
                f = sl[sl >= 0]; np.add.at(diag, f, 2 * wl[k])
    r = np.concatenate(rows); c = np.concatenate(cols); v = np.concatenate(vals); del rows, cols, vals
    A = sp.coo_matrix((np.concatenate([-v, -v, diag]), (np.concatenate([r, c, np.arange(nf, dtype=np.int32)]),
                                                         np.concatenate([c, r, np.arange(nf, dtype=np.int32)]))), shape=(nf, nf)).tocsr()
    del r, c, v
    t1 = time.time()
    ml = pyamg.smoothed_aggregation_solver(A, max_coarse=2000)
    res = []
    x = ml.solve(rhs, tol=1e-8, accel='cg', maxiter=200, residuals=res)
    a = np.concatenate(cq_a); n = np.concatenate(cq_n); w = np.concatenate(cq_w)
    q = np.bincount(n, weights=w * x[a], minlength=len(m.nets) + 1) + direct          # victims: induced charge per volt
    qself = float((w * (1 - x[a]))[agg[n]].sum())
    C = {m.nets[i-1]: float(q[i] * E0) for i in range(1, len(m.nets) + 1) if not agg[i] and q[i] * E0 > 0.2e-15}
    if os.environ.get('WHERE'):                 # where on each listed victim the charge sits: 0.5 mm bins, top few
        kk, ii, jj = np.nonzero(free); B5 = int(round(0.5 / H))
        for vn in os.environ['WHERE'].split(','):
            ids = [i for i in range(1, len(m.nets) + 1) if m.nets[i-1].endswith(vn)]
            for vi in ids:
                sel = n == vi
                if not sel.any(): continue
                qq = w[sel] * x[a[sel]] * E0 * 1e15; ka = kk[a[sel]]; ia = ii[a[sel]] // B5; ja = jj[a[sel]] // B5
                tot = {}; lay = {}
                for q1, k1, i1, j1 in zip(qq, ka, ia, ja):
                    tot[(i1, j1)] = tot.get((i1, j1), 0) + q1; z = ZS[k1]
                    L = min(LAYERS, key=lambda q: abs(STACKUP[q]['z'] - z)).replace('.Cu', '')
                    lay[(i1, j1, L)] = lay.get((i1, j1, L), 0) + q1
                print(f"   WHERE {m.nets[vi-1]} from {name}: {qq.sum():.1f} fF", flush=True)
                for (i1, j1), q1 in sorted(tot.items(), key=lambda kv: -kv[1])[:10]:
                    ls = ', '.join(f"{L} {v:.1f}" for (i2, j2, L), v in sorted(lay.items(), key=lambda kv: -kv[1]) if (i2, j2) == (i1, j1) and v > 0.05 * q1)
                    print(f"      x {box[0] + (j1 + 0.5) * 0.5:.2f} y {box[2] + (i1 + 0.5) * 0.5:.2f}: {q1:5.1f} fF  ({ls})", flush=True)
    out = dict(name=name, nets=nets, vsw=vsw, box=box, h=H, unknowns=nf, iters=len(res), C_self_pF=qself * E0 * 1e12, C=C,
               t=time.time() - t0)
    top = sorted(C.items(), key=lambda kv: -kv[1])
    print(f"{name}: box {tuple(round(b,1) for b in box)} N={nf/1e6:.1f}M it={len(res)} build {t1-t0:.0f}s total {time.time()-t0:.0f}s  C_self {qself*E0*1e12:.1f} pF", flush=True)
    print('   ' + ', '.join(f"{k.split('/')[-1]} {v*1e15:.0f}" for k, v in top[:28]) + ' fF', flush=True)
    return out


if __name__ == '__main__':
    only = sys.argv[1:]
    fn = f'coup_{TAG}.json'
    res = json.load(open(fn)) if os.path.exists(fn) else {}
    if not GROUPS: print('no switch groups: the constraints declare no switching net (kind "switching") and the pack no COUP_GROUPS', flush=True)
    for k, (name, nets, vsw) in enumerate(GROUPS):
        if only and str(k) not in only: continue
        res[name] = run(name, nets, vsw)
        json.dump(res, open(fn, 'w'), indent=1)

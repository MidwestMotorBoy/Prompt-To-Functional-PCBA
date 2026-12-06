"""Long parallel conductors: the 3-D solver's per-mm coupling, (C(L2) - C(L1)) / (L2 - L1) so the ends cancel,
against the 2-D finite-element reference on the same cross-section (same walls) and, where one exists, a closed form.
  python3 cases2d.py [case-name-prefix ...]   -> results2d.json (cached per case and cell size)"""
import sys, json, os, time
from fd_run import fd
from fem2d import c2d, zof, eps_stack
from analytic import coplanar_strips
L1, L2 = 6.0, 12.0
OUT = os.environ.get('OUT', 'results2d.json')


def track(L, x0, x1, ln, as_track):
    z = zof(L)
    if as_track: return ('T', L, (x0 + x1) / 2, 0, (x0 + x1) / 2, ln, x1 - x0), (x0, x1, z[0], z[1])
    return ('R', L, x0, 0, x1, ln), (x0, x1, z[0], z[1])


def case(name, parts, agg, victim, eps=None, closed=None, plane_layers=()):
    """parts: [(net, layer, x0, x1, as_track)]; planes: GND rect on each plane layer spanning the box"""
    return dict(name=name, parts=parts, agg=agg, victim=victim, eps=eps, closed=closed, planes=plane_layers)


CASES = []
z3 = 'In3.Cu'
for w, s, tr in ((0.3, 0.2, False), (1.0, 0.15, False), (0.2, 0.6, False), (0.3, 0.2, True), (1.0, 0.15, True)):
    CASES.append(case(f'A coplanar w{w} s{s} {"track" if tr else "zone"}', [('A', z3, -s/2 - w, -s/2, tr), ('B', z3, s/2, s/2 + w, tr)],
                      'A', 'B', eps=4.4, closed=coplanar_strips(w, s, 4.4)))
for g in (0.15, 0.3, 0.6, 1.2):
    CASES.append(case(f'S1 microstrip side gap{g}', [('SW', 'F.Cu', -1.0, 0.0, True), ('V', 'F.Cu', g, g + 0.2, True)], 'SW', 'V', plane_layers=('In1.Cu',)))
    CASES.append(case(f'S2 stripline side gap{g}', [('SW', 'In2.Cu', -1.0, 0.0, True), ('V', 'In2.Cu', g, g + 0.2, True)], 'SW', 'V', plane_layers=('In1.Cu', 'In3.Cu')))
for off in (0.0, 1.0, 2.0):
    CASES.append(case(f'S3 pour over In2 trace, no plane, offset{off}', [('SW', 'F.Cu', -1.5, 1.5, False), ('V', 'In2.Cu', off - 0.1, off + 0.1, True)], 'SW', 'V', plane_layers=('In4.Cu',)))
    CASES.append(case(f'S4 pour over In2 trace, In1 plane between, offset{off}', [('SW', 'F.Cu', -1.5, 1.5, False), ('V', 'In2.Cu', off - 0.1, off + 0.1, True)], 'SW', 'V', plane_layers=('In1.Cu',)))
    CASES.append(case(f'S5 pour to B.Cu trace, no planes, offset{off}', [('SW', 'F.Cu', -1.5, 1.5, False), ('V', 'B.Cu', off - 0.1, off + 0.1, True)], 'SW', 'V'))


def conds3d(c, ln):
    xs = [p[2] for p in c['parts'] if p[0] == c['agg']] + [p[3] for p in c['parts'] if p[0] == c['agg']]
    d = {}
    for net, L, x0, x1, tr in c['parts']: d.setdefault(net, []).append(track(L, x0, x1, ln, tr)[0])
    for L in c['planes']: d.setdefault('GND', []).append(('R', L, min(xs) - 5, -5, max(xs) + 5, ln + 5))
    return d


def conds2d(c, xw):
    d = {}
    for net, L, x0, x1, tr in c['parts']: d.setdefault(net, []).append(track(L, x0, x1, 1, tr)[1])
    for L in c['planes']: z = zof(L); d.setdefault('GND', []).append((xw[0], xw[1], z[0], z[1]))
    return d


def run_case(c, Hs=(0.1, 0.05, 0.025), res=None):
    r = res.setdefault(c['name'], {})
    xs = [p[2] for p in c['parts'] if p[0] == c['agg']] + [p[3] for p in c['parts'] if p[0] == c['agg']]
    xw = (min(xs) - 1.5, max(xs) + 1.5)          # the 3-D solver's box: aggressor extent + 1.5 mm margin
    epsf = (lambda x, z: c['eps'] + 0 * z) if c['eps'] else eps_stack
    if 'fem_same_walls' not in r:
        r['fem_same_walls'] = c2d(conds2d(c, xw), c['agg'], xw, (-1.6, 3.2), eps=epsf)[c['victim']]
        big = (xw[0] - 20, xw[1] + 20)
        r['fem_open'] = c2d(conds2d(c, big), c['agg'], big, (-20, 21.6), eps=epsf, hmax=1.0)[c['victim']]
        if c['closed']: r['closed'] = c['closed']
    suf = '' if os.environ.get('COUP_RASTER', 'peec') == 'peec' else '_' + os.environ['COUP_RASTER']
    for H in Hs:
        k = f'fd_{H}' + suf
        if k in r: continue
        a = fd(conds3d(c, L1), c['agg'], H=H, eps=c['eps']); b = fd(conds3d(c, L2), c['agg'], H=H, eps=c['eps'])
        r[k] = (b['C'].get(c['victim'], 0) - a['C'].get(c['victim'], 0)) / (L2 - L1)
        r[k + '_t'] = a['t'] + b['t']
    return r


if __name__ == '__main__':
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}
    pre = sys.argv[1:]
    for c in CASES:
        if pre and not any(c['name'].startswith(p) for p in pre): continue
        t = time.time(); r = run_case(c, res=res); json.dump(res, open(OUT, 'w'), indent=1)
        ref = r['fem_same_walls']
        print(f"{c['name']:48s} ref {ref*1e15:8.3f} fF/mm  open {r['fem_open']*1e15:8.3f}" + (f"  closed {r['closed']*1e15:8.3f}" if 'closed' in r else '') +
              ''.join(f"  {k[3:]} {(r[k]/ref-1)*100:+6.1f}%" for k in r if k.startswith('fd_') and not k.endswith('_t')) + f"  ({time.time()-t:.0f}s)", flush=True)

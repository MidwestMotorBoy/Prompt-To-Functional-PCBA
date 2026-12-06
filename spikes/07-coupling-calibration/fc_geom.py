"""3-D test cases for an outside check against FastCap2 (on Logan's PC).  Each case is written twice from one
description: as a tiny KiCad board for the coupling solver and as FastCap panel files, so both see the same copper.
The cases are in one uniform dielectric (er 4.4 everywhere; FastCap runs in vacuum and is scaled by 4.4), so they
test the 3-D discretisation (vias, pads, corners, ends, plane holes), not the stack; the 2-D cases test the stack.
  python3 fc_geom.py write <dir> <level>   # <dir>/<case>_<level>.qui + <dir>/<case>.kicad_pcb  (level 0, 1, 2: finer panels)
  python3 fc_geom.py fd [H ...]            # coupling solver on every case -> results3d.json
  python3 fc_geom.py compare <dir>         # reads <dir>/fastcap_results.json from the PC side
Shapes: ('box', net, layer, x0, y0, x1, y1, holes)  copper on a layer, holes = [(x0, y0, x1, y1)] (inner layers only)
        ('via', net, x, y, size, drill)             through via: pad of `size` on every layer, barrel of `drill`"""
import sys, os, json, math
LAYERS = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu']
ZIN = {'In1.Cu': 0.27, 'In2.Cu': 0.5875, 'In3.Cu': 0.995, 'In4.Cu': 1.3125}


def zof(L):                            # the coupling solver's stack: outer copper 0.07 mm thick, inner layers as sheets
    return (0.0, 0.07) if L == 'F.Cu' else (1.53, 1.60) if L == 'B.Cu' else (ZIN[L], ZIN[L])

ER = 4.4


def gnd_with_holes(L, x0, y0, x1, y1, holes):
    return ('box', 'GND', L, x0, y0, x1, y1, holes)


def cases():
    C = {}
    # plates: two 10 x 10 sheets on In2 and In3, no plane (Palmer's closed form as a sanity check)
    C['T1_plates'] = dict(agg='A', victim='B', shapes=[('box', 'A', 'In2.Cu', 0, 0, 10, 10, []), ('box', 'B', 'In3.Cu', 0, 0, 10, 10, [])])
    # victim via 0.3 mm from the edge of a 3 x 3 mm switch pour on F.Cu, GND plane on In1 with a 1.0 mm square antipad
    agg = ('box', 'SW', 'F.Cu', 0, 0, 3, 3, [])
    vx, vy = 3 + 0.3 + 0.3, 1.5
    C['T2_via_by_pour'] = dict(agg='SW', victim='V', shapes=[agg, ('via', 'V', vx, vy, 0.6, 0.3),
                               gnd_with_holes('In1.Cu', -1.5, -1.5, 4.5, 4.5, [(vx - 0.5, vy - 0.5, vx + 0.5, vy + 0.5)])])
    # small victim pad (0.6 x 0.6, F.Cu) 0.25 mm off the corner of the pour, GND plane on In1
    C['T3_pad_at_corner'] = dict(agg='SW', victim='P', shapes=[agg, ('box', 'P', 'F.Cu', 3.25, 3.25, 3.85, 3.85, []),
                                 ('box', 'GND', 'In1.Cu', -1.5, -1.5, 4.5, 4.5, [])])
    # 0.2 mm victim track ending 0.3 mm from the pour edge (end-on), 3 mm long, GND plane on In1
    C['T4_track_end_on'] = dict(agg='SW', victim='T', shapes=[agg, ('box', 'T', 'F.Cu', 3.3, 1.4, 6.3, 1.6, []),
                                ('box', 'GND', 'In1.Cu', -1.5, -1.5, 4.5, 4.5, [])])
    # victim track on In2 crossing under the pour at right angles, no plane between (In4 plane below)
    C['T5_track_crossing_under'] = dict(agg='SW', victim='T', shapes=[agg, ('box', 'T', 'In2.Cu', 1.4, -1.5, 1.6, 4.5, []),
                                        ('box', 'GND', 'In4.Cu', -1.5, -1.5, 4.5, 4.5, [])])
    # long side-by-side traces on F.Cu over an In1 plane (1.0 mm switch track, 0.2 mm victim, gap 0.15 / 0.3 mm),
    # 6 and 12 mm long: the difference is the per-mm coupling, to tie FastCap to the 2-D finite-element reference
    for g in (0.15, 0.3):
        for ln in (6, 12):
            C[f'X_side_gap{g}_L{ln}'] = dict(agg='SW', victim='V', shapes=[('box', 'SW', 'F.Cu', -1.0, 0, 0.0, ln, []),
                                         ('box', 'V', 'F.Cu', g, 0, g + 0.2, ln, []), ('box', 'GND', 'In1.Cu', -2.5, -1.5, 1.5, ln + 1.5, [])])
    return C


# ---------- KiCad side
def kicad(case):
    o = ['(kicad_pcb (version 20240108) (generator "coupling_calibration_3d")']
    for s in case['shapes']:
        if s[0] == 'box':
            _, net, L, x0, y0, x1, y1, holes = s
            for i, (a0, b0, a1, b1) in enumerate(split_holes(x0, y0, x1, y1, holes)):
                pts = " ".join(f"(xy {x} {y})" for x, y in ((a0, b0), (a1, b0), (a1, b1), (a0, b1)))
                o.append(f'(zone (net "{net}") (layer "{L}") (name "{net}{i}") (polygon (pts {pts})) (filled_polygon (layer "{L}") (pts {pts})))')
        else:
            _, net, x, y, size, drill = s
            o.append(f'(via (at {x} {y}) (size {size}) (drill {drill}) (layers "F.Cu" "B.Cu") (net "{net}"))')
    return "\n".join(o) + "\n)\n"


def split_holes(x0, y0, x1, y1, holes):
    """rect minus rect holes -> non-overlapping rects (grid of all edges)"""
    xs = sorted(set([x0, x1] + [h[0] for h in holes] + [h[2] for h in holes])); ys = sorted(set([y0, y1] + [h[1] for h in holes] + [h[3] for h in holes]))
    out = []
    for a0, a1 in zip(xs[:-1], xs[1:]):
        for b0, b1 in zip(ys[:-1], ys[1:]):
            cx, cy = (a0 + a1) / 2, (b0 + b1) / 2
            if any(h[0] < cx < h[2] and h[1] < cy < h[3] for h in holes): continue
            out.append((a0, b0, a1, b1))
    return out


# ---------- FastCap side
def graded_1d(a, b, marks, hmin, hmax, r=1.5):
    pts = {a, b}
    for m in marks:
        if not (a <= m <= b): continue
        pts.add(m)
        for sg in (-1, 1):
            d, s = 0, hmin
            while True:
                d += s; x = m + sg * d
                if not (a < x < b): break
                pts.add(x); s = min(s * r, hmax)
    p = sorted(pts); q = [p[0]]
    for x in p[1:]:
        if x - q[-1] > hmin * 0.4: q.append(x)
    q[-1] = b
    return q


def panels_box(net, L, x0, y0, x1, y1, holes, hmin, hmax, nwall=2):
    z0, z1 = zof(L); P = []
    xs = graded_1d(x0, x1, [x0, x1] + [h[0] for h in holes] + [h[2] for h in holes], hmin, hmax)
    ys = graded_1d(y0, y1, [y0, y1] + [h[1] for h in holes] + [h[3] for h in holes], hmin, hmax)
    def inhole(cx, cy): return any(h[0] < cx < h[2] and h[1] < cy < h[3] for h in holes)
    faces = [z0] if z0 == z1 else [z0, z1]
    for z in faces:
        for a0, a1 in zip(xs[:-1], xs[1:]):
            for b0, b1 in zip(ys[:-1], ys[1:]):
                if inhole((a0 + a1) / 2, (b0 + b1) / 2): continue
                P.append((net, [(a0, b0, z), (a1, b0, z), (a1, b1, z), (a0, b1, z)]))
    if z1 > z0:                       # side walls of thick copper (outer layers), nwall panels high
        zz = [z0 + (z1 - z0) * i / nwall for i in range(nwall + 1)]
        for za, zb in zip(zz[:-1], zz[1:]):
            for a0, a1 in zip(xs[:-1], xs[1:]):
                P.append((net, [(a0, y0, za), (a1, y0, za), (a1, y0, zb), (a0, y0, zb)]))
                P.append((net, [(a0, y1, za), (a1, y1, za), (a1, y1, zb), (a0, y1, zb)]))
            for b0, b1 in zip(ys[:-1], ys[1:]):
                P.append((net, [(x0, b0, za), (x0, b1, za), (x0, b1, zb), (x0, b0, zb)]))
                P.append((net, [(x1, b0, za), (x1, b1, za), (x1, b1, zb), (x1, b0, zb)]))
    return P


def panels_via(net, x, y, size, drill, nseg, nrad=1, nwall=1):
    P = []; R = size / 2; r = drill / 2
    ang = [2 * math.pi * k / nseg for k in range(nseg + 1)]
    # radial rings, finer towards the outer edge where the charge crowds
    rs = [r + (R - r) * (1 - (1 - i / nrad) ** 2) for i in range(nrad + 1)]
    for L in LAYERS:                   # annular pads (polygon, outer radius at the vertices' mean)
        z0, z1 = zof(L)
        for z in ([z0] if z0 == z1 else [z0, z1]):
            for ra, rb in zip(rs[:-1], rs[1:]):
                for a, b in zip(ang[:-1], ang[1:]):
                    P.append((net, [(x + ra * math.cos(a), y + ra * math.sin(a), z), (x + rb * math.cos(a), y + rb * math.sin(a), z),
                                    (x + rb * math.cos(b), y + rb * math.sin(b), z), (x + ra * math.cos(b), y + ra * math.sin(b), z)]))
        if z1 > z0:
            zz = [z0 + (z1 - z0) * i / nwall for i in range(nwall + 1)]
            for za, zc in zip(zz[:-1], zz[1:]):
                for a, b in zip(ang[:-1], ang[1:]):
                    P.append((net, [(x + R * math.cos(a), y + R * math.sin(a), za), (x + R * math.cos(b), y + R * math.sin(b), za),
                                    (x + R * math.cos(b), y + R * math.sin(b), zc), (x + R * math.cos(a), y + R * math.sin(a), zc)]))
    zs = [0.0, 0.07] + [zof(L)[0] for L in LAYERS[1:5]] + [1.53, 1.60]
    zb = []                            # barrel: cylinder through the board, split at every layer and every 0.1 mm
    for za, zc in zip(zs[:-1], zs[1:]):
        n = max(1, int(math.ceil((zc - za) / 0.1)))
        zb += [za + (zc - za) * i / n for i in range(n)]
    zb.append(1.60)
    for za, zc in zip(zb[:-1], zb[1:]):
        for a, b in zip(ang[:-1], ang[1:]):
            P.append((net, [(x + r * math.cos(a), y + r * math.sin(a), za), (x + r * math.cos(b), y + r * math.sin(b), za),
                            (x + r * math.cos(b), y + r * math.sin(b), zc), (x + r * math.cos(a), y + r * math.sin(a), zc)]))
    return P


# hmin, hmax mm, via sides, panels up a 0.07 mm copper wall, via pad rings, via pad wall panels
LEVELS = {0: (0.05, 0.4, 12, 2, 1, 1), 1: (0.02, 0.25, 16, 2, 1, 1), 2: (0.008, 0.15, 24, 2, 1, 1),
          3: (0.005, 0.1, 32, 6, 4, 4), 4: (0.0025, 0.07, 48, 10, 6, 6)}


def qui(case, level):
    hmin, hmax, nseg, nwall, nrad, nvw = LEVELS[level]; P = []
    for s in case['shapes']:
        if s[0] == 'box': P += panels_box(*s[1:], hmin, hmax, nwall)
        else: P += panels_via(*s[1:], nseg, nrad, nvw)
    o = [f"0 coupling calibration level {level}, units mm (capacitance comes out x 1e-3)"]
    for net, q in P:
        o.append("Q " + net + " " + " ".join(f"{c:.6f}" for pt in q for c in (pt[0], pt[1], -pt[2])))
    return "\n".join(o) + "\n", len(P)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'write':
        d = sys.argv[2]; os.makedirs(d, exist_ok=True); levels = [int(x) for x in sys.argv[3:]] or [0, 1, 2]
        for name, c in cases().items():
            open(f'{d}/{name}.kicad_pcb', 'w').write(kicad(c))
            for lv in levels:
                txt, n = qui(c, lv); open(f'{d}/{name}_{lv}.qui', 'w').write(txt); print(name, lv, n, 'panels')
    elif cmd == 'fd':
        from fd_run import fd as _fd
        import subprocess, tempfile
        Hs = [float(h) for h in sys.argv[2:]] or [0.1, 0.05, 0.025]
        MGS = [float(m) for m in os.environ.get('MARGINS', '1.5,3.0').split(',')]; WALL = os.environ.get('COUP_WALL', 'mirror')
        res = json.load(open('results3d.json')) if os.path.exists('results3d.json') else {}
        only = [x for x in os.environ.get('CASES', '').split(',') if x]
        RAST = os.environ.get('COUP_RASTER', 'peec'); ZR = os.environ.get('COUP_ZREF', '1')
        for name, c in cases().items():
            if only and not any(name.startswith(o) for o in only): continue
            r = res.setdefault(name, {})
            for H in Hs:
                for mg in MGS:
                    k = f'fd_{H}_m{mg}' + ('' if WALL == 'mirror' else '_' + WALL) + ('' if RAST == 'peec' else '_' + RAST) + ('' if ZR == '1' else '_z' + ZR)
                    if k in r: continue
                    import fd_run
                    work = tempfile.mkdtemp(prefix='coup3_'); open(f'{work}/t.kicad_pcb', 'w').write(kicad(c))
                    env = dict(os.environ, PCB=f'{work}/t.kicad_pcb', TAG='cal', H=str(H), MARGIN=str(mg), COMPARE=fd_run.COMPARE, WORK=work,
                               AGG=json.dumps([c['agg']]), EPS=str(ER))
                    p = subprocess.run([sys.executable, '-c', fd_run.SNIP], env=env, capture_output=True, text=True)
                    out = [json.loads(l[4:]) for l in p.stdout.splitlines() if l.startswith('JSON')]
                    if not out: print(name, H, p.stderr[-800:]); continue
                    r[k] = out[0]['C'].get(c['victim'], 0); r[k + '_self'] = out[0]['C_self']; r[k + '_t'] = out[0]['t']
                    json.dump(res, open('results3d.json', 'w'), indent=1)
                    print(f"{name:26s} H {H} margin {mg} {WALL} {RAST} z{ZR}: {r[k]*1e15:9.2f} fF  ({out[0]['t']:.0f}s)", flush=True)

"""Every test case at one cell size, for each solver variant (raster x vertical refinement), against its reference.
  python3 matrix.py [H] [variant ...]     variant = <raster>:<zref>, e.g. peec:1 edge:2   -> matrix.json (merged)
References: FastCap2 level 4 (fastcap_converged.json) for T2-T5 and X; 2-D finite elements (results2d.json) for A and S."""
import sys, os, json, fcntl
import fc_geom, cases2d
from fd_run import fd
H = float(sys.argv[1]) if len(sys.argv) > 1 else 0.05
VARS = sys.argv[2:] or ['peec:1', 'peec:2', 'edge:1', 'edge:2', 'centre:2']
OUT = 'matrix.json'
FC = json.load(open('fastcap_converged.json')); R2 = json.load(open('results2d.json'))


def save(key, case, val, ref):
    with open(OUT + '.lock', 'w') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        d = json.load(open(OUT)) if os.path.exists(OUT) else {}
        d.setdefault(case, {'ref': ref})[key] = val
        json.dump(d, open(OUT, 'w'), indent=1)


def done(key, case):
    d = json.load(open(OUT)) if os.path.exists(OUT) else {}
    return key in d.get(case, {})


def kicad_fd(c, rast, zr):
    import tempfile, subprocess, fd_run
    work = tempfile.mkdtemp(prefix='mx_'); open(f'{work}/t.kicad_pcb', 'w').write(fc_geom.kicad(c))
    env = dict(os.environ, PCB=f'{work}/t.kicad_pcb', TAG='cal', H=str(H), MARGIN='3.0', COMPARE=fd_run.COMPARE, WORK=work,
               AGG=json.dumps([c['agg']]), EPS='4.4', COUP_RASTER=rast, COUP_ZREF=zr)
    p = subprocess.run([sys.executable, '-c', fd_run.SNIP], env=env, capture_output=True, text=True)
    return [json.loads(l[4:]) for l in p.stdout.splitlines() if l.startswith('JSON')][0]['C'].get(c['victim'], 0) * 1e15


C3 = fc_geom.cases()
for v in VARS:
    rast, zr = v.split(':'); key = f'{rast}_z{zr}_H{H}'
    os.environ['COUP_RASTER'] = rast; os.environ['COUP_ZREF'] = zr
    for name in ('T2_via_by_pour', 'T3_pad_at_corner', 'T4_track_end_on', 'T5_track_crossing_under'):
        if done(key, name): continue
        val = kicad_fd(C3[name], rast, zr); save(key, name, val, FC[name]['level4_fF'])
        print(f'{key:18s} {name:28s} {val:9.2f}  ref {FC[name]["level4_fF"]:9.2f}  {(val/FC[name]["level4_fF"]-1)*100:+6.1f}%', flush=True)
    for g in ('0.15', '0.3'):
        name = f'X_side_gap{g}'
        if done(key, name): continue
        a = kicad_fd(C3[name + '_L6'], rast, zr); b = kicad_fd(C3[name + '_L12'], rast, zr)
        ref = (FC[name + '_L12']['level4_fF'] - FC[name + '_L6']['level4_fF']) / 6; val = (b - a) / 6
        save(key, name, val, ref); print(f'{key:18s} {name:28s} {val:9.2f}  ref {ref:9.2f}  ' + (f'{(val/ref-1)*100:+6.1f}%' if ref > 1e-3 else 'abs') + '  (fF/mm)', flush=True)
    for c in cases2d.CASES:
        name = c['name']
        if name not in R2 or done(key, name): continue
        ref = R2[name]['fem_same_walls'] * 1e15
        a = fd(cases2d.conds3d(c, cases2d.L1), c['agg'], H=H, eps=c['eps']); b = fd(cases2d.conds3d(c, cases2d.L2), c['agg'], H=H, eps=c['eps'])
        val = (b['C'].get(c['victim'], 0) - a['C'].get(c['victim'], 0)) / (cases2d.L2 - cases2d.L1) * 1e15
        save(key, name, val, ref); print(f'{key:18s} {name:28s} {val:9.2f}  ref {ref:9.2f}  ' + (f'{(val/ref-1)*100:+6.1f}%' if ref > 1e-3 else 'abs') + '  (fF/mm)', flush=True)

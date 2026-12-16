"""PCB=<board> PYTHONPATH=<compare dir> python3 place_proxy.py [pairs.json]
Placement proxies to read next to place.png. They do not give the placement points; the grader does, from the render
(skills/layout-verify-and-grade/references/placement-checklist.md). They make the by-eye judgement repeatable:
  pairs    for each power-path pair (buck to its connector, buck to its PD chip, inductor to its switch, ...):
           closest pad-to-pad distance in mm, and FLAG when over the pair's limit (stranded part)
  mirror   repeated blocks (refs 4xx vs 5xx vs ...): for each block after the first, RMS position error against the
           first after the best mirror about a vertical axis and after the best translation; the smaller one is the
           symmetry error. Listed per part for the power-path parts so the odd one out is visible. Boards with fewer
           than two "ports" have no mirror lines.
pairs.json (the board pack's grade_pairs.json, GRADE_PAIRS): {"pairs": [[refA, refB, limit_mm, why], ...],
"ports": ["4", "5"], "mirror_parts": [...]}, every key optional. "{p}" in a ref is replaced by each port digit.
Without a file: no pair lines, no mirror lines."""
import os, sys, json, math, re
import board as B
cfg = json.load(open(sys.argv[1])) if len(sys.argv) > 1 and os.path.exists(sys.argv[1]) else {}
cfg.setdefault('pairs', []); cfg.setdefault('ports', []); cfg.setdefault('mirror_parts', [])
if not cfg['pairs']: print('no placement-proxy pairs for this board (board pack grade_pairs.json)')
REF = B.REF
def gap(a, b):
    pa = [(p['x'], p['y']) for p in REF[a]['pads']]; pb = [(p['x'], p['y']) for p in REF[b]['pads']]
    return min(math.dist(x, y) for x in pa for y in pb)
print('Placement proxies (read next to place.png; the points come from the render)')
print(f"{'pair':16s} {'pad gap mm':>10s} {'limit':>6s}  why")
flags = []
for a, b, lim, why in cfg['pairs']:
    for p in (cfg['ports'] if '{p}' in a + b else ['']) or ['']:
        A, Bb = a.replace('{p}', p), b.replace('{p}', p)
        if A not in REF or Bb not in REF: print(f'{A}-{Bb:10s} {"missing":>10s}'); continue
        g = gap(A, Bb); fl = g > lim
        if fl: flags.append(f'{A}-{Bb} {g:.1f} mm > {lim}')
        print(f"{A + '-' + Bb:16s} {g:10.1f} {lim:6.0f}  {why}{'   <-- FLAG' if fl else ''}")
# mirror / translation symmetry of the port blocks: each port after the first against the first
def fit(sel):
    if not sel: return None
    P = [(REF[a]['x'], REF[a]['y']) for a, b in sel]; Q = [(REF[b]['x'], REF[b]['y']) for a, b in sel]
    x0 = sum((p[0] + q[0]) / 2 for p, q in zip(P, Q)) / len(P)
    em = [math.dist((2 * x0 - p[0], p[1]), q) for p, q in zip(P, Q)]
    dx = sum(q[0] - p[0] for p, q in zip(P, Q)) / len(P); dy = sum(q[1] - p[1] for p, q in zip(P, Q)) / len(P)
    et = [math.dist((p[0] + dx, p[1] + dy), q) for p, q in zip(P, Q)]
    rms = lambda e: math.sqrt(sum(x * x for x in e) / len(e))
    return dict(n=len(sel), mirror_axis_x=round(x0, 2), mirror_rms=round(rms(em), 2), shift=(round(dx, 2), round(dy, 2)), shift_rms=round(rms(et), 2),
                per=sorted(((a, b, round(m, 1), round(t, 1)) for (a, b), m, t in zip(sel, em, et)), key=lambda r: -min(r[2], r[3])))
allf = pw = None; mirrors = []
ports = list(cfg['ports'])
for p2 in ports[1:]:
    p1 = ports[0]
    rx = re.compile(r'^([A-Z]+)' + p1 + r'(\d\d)$')
    pairs = [(r, rx.sub(lambda m: m.group(1) + p2 + m.group(2), r)) for r in REF if r and rx.match(r)]
    pairs = [(a, b) for a, b in pairs if b in REF]
    allf = fit(pairs); pw = fit([(a, b) for a, b in pairs if a in cfg['mirror_parts']]); mirrors.append(dict(ports=[p1, p2], all=allf, power=pw))
    print()
    for name, f in (('all port parts', allf), ('power-path parts', pw)):
        if not f: continue
        best = 'mirror' if f['mirror_rms'] <= f['shift_rms'] else 'translation'
        print(f"Port {p1}xx vs {p2}xx, {name} (n={f['n']}): mirror about x={f['mirror_axis_x']} RMS {f['mirror_rms']} mm; "
              f"translation {f['shift']} RMS {f['shift_rms']} mm; best = {best}, error {min(f['mirror_rms'], f['shift_rms'])} mm, "
              f"worst part {max(r[2] if best == 'mirror' else r[3] for r in f['per'])} mm; "
              f"worst part by its better transform {max(min(r[2], r[3]) for r in f['per'])} mm")
    if pw:
        print('  power-path parts, error after mirror / after translation (mm), worst first.')
        print('  (one block may be mirrored and another translated: read the smaller number of each row;')
        print('   over about 8 mm means that part breaks the symmetry)')
        for a, b, m, t in pw['per']: print(f'    {a:6s}<->{b:6s} {m:6.1f} {t:6.1f}')
print()
print('FLAGS: ' + ('; '.join(flags) if flags else 'none'))
json.dump(dict(flags=flags, mirror_all=allf, mirror_power=pw, mirrors=mirrors), open('proxies.json', 'w'), indent=1)

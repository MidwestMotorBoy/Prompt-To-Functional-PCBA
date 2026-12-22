"""packet.py: a blind pair packet for a judge (build(run A, run B, out); used by plan.py).
<out>/: README.md (the design), constraints.md (its limits), A_parts.png / B_parts.png (parts, coloured by job), A_nets.png /
B_nets.png (connections as straight lines, coloured by class), facts.md (numbers side by side). Same window, size and scale
for both. No run names, paths, scores, rule verdicts or methods inside."""
import os, shutil
import measure as M
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon as MP
COL = dict(gate='#d6336c', switch='#e8590c', sense='#1098ad', feedback='#7048e8', analog='#0ca678', pair='#1971c2', data='#adb5bd', supply='#c92a2a')
def frame(B):
    x0, y0, x1, y1 = B.box; W, H = x1-x0+2, y1-y0+2; k = 15.0/max(W, H)
    f, ax = plt.subplots(figsize=(W*k+.5, H*k+.7)); ax.set_xlim(x0-1, x1+1); ax.set_ylim(y1+1, y0-1); ax.set_aspect('equal'); ax.tick_params(labelsize=7)
    for r in B.outline: ax.add_patch(MP(r, fill=False, ec='k', lw=1))
    return f, ax
def job(s, r):
    con = s.con; hot = {c for h in con.get('hot_loops', {}).values() for c in h['caps']}; pw = set(s.rules.get('power_parts', []))
    return '#69db7c' if r in hot else '#ffa94d' if r in pw else '#74c0fc' if r[0] == 'U' else '#ced4da' if r[0] in 'JH' else '#eebefa' if r in con.get('serves', {}) else '#f1f3f5'
def parts(s, p, tag, nets=False):
    B = s.B; f, ax = frame(B)
    for r in B.fp:
        c = B.court(r); w, h = c[2]-c[0], c[3]-c[1]
        ax.add_patch(Rectangle((c[0], c[1]), w, h, fc=job(s, r) if not nets else '#f8f9fa', ec='#495057', lw=.5, ls='-' if B.side(r) == 'F' else ':', zorder=1))
        for q in B.pads(r):
            b = q['box']; ax.add_patch(Rectangle((b[0], b[1]), b[2]-b[0], b[3]-b[1], fc='#868e96', ec='none', alpha=.55, zorder=2))
        fs = min(11, max(5, 1.9*min(max(w, h)*1.5, min(w, h)*2.4))); ax.text((c[0]+c[2])/2, (c[1]+c[3])/2, r, fontsize=fs, rotation=90 if h > w*1.3 else 0, ha='center', va='center', zorder=6, clip_on=True)
    if nets:
        done = set()
        for n, P in s.nets.items():
            c = s.cls[n]
            if c == 'ground' or len(P) < 2: continue
            for d, i, j in M.mst(P)[1]:
                ax.plot([P[i]['x'], P[j]['x']], [P[i]['y'], P[j]['y']], color=COL[c], lw=.5 if c == 'data' else 1.0 if c == 'supply' else 2.0, alpha=.6 if c in ('data', 'supply') else .9, zorder=3 if c in ('data', 'supply') else 4)
            done.add(c)
        for c in M.CLASSES:
            if c in done: ax.plot([], [], color=COL[c], lw=2, label=c)
        ax.legend(loc='upper center', bbox_to_anchor=(.5, -.03), ncol=8, fontsize=9, frameon=False)
    else:
        for c, t in (('#69db7c', 'hot-loop capacitor'), ('#ffa94d', 'power path'), ('#74c0fc', 'chip'), ('#eebefa', 'serves a pin'), ('#f1f3f5', 'other'), ('#ced4da', 'fixed')): ax.add_patch(Rectangle((0, 0), 0, 0, fc=c, ec='#495057', label=t))
        ax.legend(loc='upper center', bbox_to_anchor=(.5, -.03), ncol=6, fontsize=9, frameon=False)
    ax.set_title(tag); f.tight_layout(); f.savefig(p, dpi=100); plt.close(f)
def facts(a, b):
    R = []; add = lambda k, x, y: R.append(f'| {k} | {x} | {y} |')
    names = dict(gate='gate drive', switch='switch node', sense='current sense', feedback='feedback', analog='analog', pair='clocks and pairs', data='other signals', supply='supplies')
    for c in M.CLASSES:
        x, y = a['len'][c], b['len'][c]
        if x['nets']: add(f"{names[c]}: length sum, mm", x['sum'], y['sum']); add(f"{names[c]}: longest net", f"{x['worst_net']} {x['worst']}", f"{y['worst_net']} {y['worst']}")
    for h in a['hot_loop']: add(f'loop {h}: gaps between its parts, mm (enclosed mm2)', *(f"{m['hot_loop'][h]['gap_mm']} ({m['hot_loop'][h]['area_mm2']})" for m in (a, b)))
    add('power path, mm', a['power_mm'], b['power_mm']); add('power path, A x mm', a['power_A_mm'], b['power_A_mm'])
    pn = {x['net']: x['mm'] for x in b['power_nets']}
    for x in a['power_nets'][:6]: add(f"power net {x['net']} ({x['amps']:g} A), mm", x['mm'], pn.get(x['net']))
    for k, t in (('decap', 'capacitors to the pin they serve'), ('serve', 'other parts to the pin they serve')): add(t + ': mean mm', a[k]['mean'], b[k]['mean']); add(t + ': the farthest', '; '.join(a[k]['top']), '; '.join(b[k]['top']))
    if a.get('quiet'): add('quiet pad nearest to a switch-node pad, mm', '; '.join(a['quiet']), '; '.join(b['quiet']))
    add('straight-line crossings between signals', a['crossings'], b['crossings'])
    return '# Measured numbers (placement lengths are shortest straight-line trees, pad centre to pad centre)\n\n| | A | B |\n|---|---|---|\n' + '\n'.join(R) + '\n'
def limits(s):
    c = s.con; o = ['# Limits of the design', '', 'Operating point: ' + str(s.bud.get('operating_point', '-')), '', '## Nets with a current or a declared kind']
    for n, v in c.get('nets', {}).items():
        if v.get('current_a') or v.get('kind'): o.append(f"- {n}: " + ', '.join(f'{k} {v[k]}' for k in ('kind', 'current_a', 'max_v', 'swing_v', 'edge_ns') if k in v))
    o += ['', '## Hot loops'] + [f"- {k}: capacitors {', '.join(v['caps'])}; path {' > '.join(v['switch_pins'])}; {s.bud.get('loops', {}).get(k, {}).get('nH_max', '-')} nH at most" for k, v in c.get('hot_loops', {}).items()]
    o += ['', '## Kelvin sense'] + [f"- {k}: {v}" for k, v in c.get('kelvin', {}).items()]
    o += ['', '## Parts and the pin each one serves'] + [f'- {k} ({s.B.value(k)}): {v}' for k, v in c.get('serves', {}).items() if k in s.B.fp]
    o += ['', '## Distance rules of the design'] + ['- ' + r['kind'] + ' ' + ', '.join(f'{k}={v}' for k, v in r.items() if k not in ('kind', 'why')) for r in s.bud.get('rules', [])]
    return '\n'.join(o) + '\n'
RUN, PIC = {}, {}
def run(d):                      # a run is read and measured once per process
    if d not in RUN: s = M.Run(d); RUN[d] = (s, M.measure(s))
    return RUN[d]
def picture(d, tag, nets, path): # and each of its pictures drawn once
    if (d, tag, nets) not in PIC: parts(run(d)[0], path, tag + (': shortest connections by class' if nets else ''), nets); PIC[d, tag, nets] = open(path, 'rb').read()
    else: open(path, 'wb').write(PIC[d, tag, nets])
def build(ra, rb, out):
    os.makedirs(out); (a, ma), (b, mb) = run(ra), run(rb)
    readme = os.path.dirname(os.path.dirname(os.environ['BOARD_CONSTRAINTS'])) + '/README.md'
    if os.path.exists(readme): shutil.copyfile(readme, out + '/README.md')
    else: open(out + '/README.md', 'w').write('No description of this design; see constraints.md.\n')
    open(out + '/constraints.md', 'w').write(limits(a)); open(out + '/facts.md', 'w').write(facts(ma, mb))
    for d, t in ((ra, 'A'), (rb, 'B')): picture(d, t, False, f'{out}/{t}_parts.png'); picture(d, t, True, f'{out}/{t}_nets.png')

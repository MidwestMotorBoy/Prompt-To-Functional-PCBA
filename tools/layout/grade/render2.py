"""PCB=<board> TAG=<tag> OUT=<dir> PYTHONPATH=<compare dir> python3 render2.py
POWER_PARTS="U401,L401,..." overrides the power-path list (default: the Monolith list below).
place_<tag>.png : parts (pads + body box) top and bottom, power-path parts coloured and labelled
tracks_<tag>.png: tracks only, one panel per layer, coloured by width (to see width changes, angles, wiggles)"""
import os, math, collections
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
import board as B
TAG = os.environ['TAG']; OUT = os.environ.get('OUT', '.')
POWER = {'U401', 'U501', 'U403', 'U503', 'J401', 'J501', 'L401', 'L501', 'Q401', 'Q402', 'Q403', 'Q404', 'Q501', 'Q502', 'Q503', 'Q504',
         'R424', 'R427', 'R524', 'R527', 'U404', 'U504', 'L402', 'L502', 'U201', 'U204', 'L201', 'Q101', 'Q102', 'RS101', 'J113', 'F102', 'U101'}
if os.environ.get('POWER_PARTS'): POWER = set(os.environ['POWER_PARTS'].replace(' ', '').split(','))
def outline():
    segs = []
    from sx import find, get
    for g in find(B.t, 'gr_line'):
        if get(g, 'layer')[1] == 'Edge.Cuts':
            s = get(g, 'start'); e = get(g, 'end'); segs.append(((float(s[1]), float(s[2])), (float(e[1]), float(e[2]))))
    return segs
EDGE = outline()
xs = [p[0] for s in EDGE for p in s] or [p['x'] for fp in B.FP for p in fp['pads']]
ys = [p[1] for s in EDGE for p in s] or [p['y'] for fp in B.FP for p in fp['pads']]
X0, X1, Y0, Y1 = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
def padpoly(p):
    w, h = p['w'], p['h']; a = math.radians(-p['rot']); c, s = math.cos(a), math.sin(a)
    return [(p['x'] + dx * c - dy * s, p['y'] + dx * s + dy * c) for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2))]
def frame(ax, title):
    for (a, b) in EDGE: ax.plot([a[0], b[0]], [a[1], b[1]], 'k-', lw=0.8)
    ax.set_xlim(X0, X1); ax.set_ylim(Y1, Y0); ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([]); ax.set_title(title, fontsize=9)
fig, axs = plt.subplots(1, 2, figsize=(11, 9.5))
for ax, side in zip(axs, ('F.Cu', 'B.Cu')):
    frame(ax, f'{TAG}: parts on {side[0]} side (power path in colour)')
    for fp in B.FP:
        if fp['layer'] != side: continue
        ref = fp['ref'] or ''; pw = ref in POWER
        col = '#d9480f' if ref.startswith(('U', 'J')) and pw else '#1971c2' if pw else '#adb5bd'
        allp = [q for p in fp['pads'] for q in padpoly(p)]
        if not allp: continue
        for p in fp['pads']: ax.add_patch(MP(padpoly(p), closed=True, fc=col, ec='none', alpha=0.85 if pw else 0.6))
        if pw or ref.startswith(('U', 'J')):
            ax.text(fp['x'], fp['y'], ref, fontsize=5.5, ha='center', va='center', color='k', weight='bold' if pw else 'normal')
fig.tight_layout(); fig.savefig(f'{OUT}/place_{TAG}.png', dpi=140); plt.close(fig)
cmap = {}
pal = ['#1c7ed6', '#37b24d', '#f59f00', '#e8590c', '#ae3ec9', '#0ca678', '#f03e3e', '#495057', '#74c0fc', '#8ce99a', '#ffd43b', '#ff8787']
for i, w in enumerate(sorted({s['w'] for s in B.SEG})): cmap[w] = pal[i % len(pal)]
fig, axs = plt.subplots(2, 3, figsize=(15, 16))
for ax, L in zip(axs.flat, ('F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu')):
    frame(ax, f'{TAG}: tracks on {L} (colour = width)')
    for s in B.SEG:
        if s['layer'] == L: ax.plot([s['x1'], s['x2']], [s['y1'], s['y2']], '-', color=cmap[s['w']], lw=max(0.3, s['w'] * 2.2), solid_capstyle='round')
    for v in B.VIA: ax.plot(v['x'], v['y'], 'o', ms=1.2, color='#212529')
hand = [plt.Line2D([], [], color=c, lw=2, label=f'{w} mm') for w, c in sorted(cmap.items())][:12]
axs.flat[0].legend(handles=hand, fontsize=6, loc='lower left')
fig.tight_layout(); fig.savefig(f'{OUT}/tracks_{TAG}.png', dpi=110); plt.close(fig)
print('ok', TAG)

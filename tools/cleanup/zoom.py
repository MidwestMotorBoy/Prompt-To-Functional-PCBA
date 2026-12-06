"""zoom.py <before.kicad_pcb> <after.kicad_pcb> <out.png> x0 y0 x1 y1 [layer]  : tracks of one window, before and after, side by side"""
import sys, re, math
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
COL = {'F.Cu': '#c83232', 'In2.Cu': '#c8a000', 'In3.Cu': '#2a9d8f', 'B.Cu': '#3264c8', 'In1.Cu': '#999', 'In4.Cu': '#777'}
SEG = re.compile(r'\(segment\n\t\t\(start ([-\d.]+) ([-\d.]+)\)\n\t\t\(end ([-\d.]+) ([-\d.]+)\)\n\t\t\(width ([\d.]+)\)\n\t\t\(layer "([^"]+)"\)')
VIA = re.compile(r'\(via\n\t\t\(at ([-\d.]+) ([-\d.]+)\)\n\t\t\(size ([\d.]+)\)')
x0, y0, x1, y1 = map(float, sys.argv[4:8]); only = sys.argv[8] if len(sys.argv) > 8 else None
fig, axs = plt.subplots(1, 2, figsize=(16, 8 * (y1 - y0) / (x1 - x0) + 0.6))
for ax, fn, title in zip(axs, sys.argv[1:3], ('before', 'after')):
    txt = open(fn).read()
    for m in SEG.finditer(txt):
        xa, ya, xb, yb, w = map(float, m.groups()[:5]); L = m.group(6)
        if only and L != only: continue
        if max(xa, xb) < x0 or min(xa, xb) > x1 or max(ya, yb) < y0 or min(ya, yb) > y1: continue
        lw = w * 72 * 8 / (x1 - x0) / 25.4 * 2.2
        ax.plot([xa, xb], [ya, yb], color=COL.get(L, 'k'), lw=max(lw, 0.6), solid_capstyle='round', alpha=0.8)
    for m in VIA.finditer(txt):
        x, y, s = map(float, m.groups())
        if x0 <= x <= x1 and y0 <= y <= y1: ax.add_patch(plt.Circle((x, y), s / 2, color='k', fill=False, lw=0.6))
    ax.set_xlim(x0, x1); ax.set_ylim(y1, y0); ax.set_aspect('equal'); ax.set_title(title); ax.set_xticks([]); ax.set_yticks([])
plt.tight_layout(); plt.savefig(sys.argv[3], dpi=110)

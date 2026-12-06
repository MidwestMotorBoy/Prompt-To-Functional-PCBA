"""matrix.json -> markdown table of solver error against the references, one column per variant."""
import json, sys
d = json.load(open('matrix.json'))
keys = sys.argv[1:] or ['peec_z1_H0.05', 'peec_z2_H0.05', 'edge_z1_H0.05', 'edge_z2_H0.05']
LABEL = {'T2_via_by_pour': 'via 0.3 mm from a pour edge (FastCap)', 'T3_pad_at_corner': '0.6 mm pad 0.25 mm off a pour corner (FastCap)',
         'T4_track_end_on': 'track ending 0.3 mm from a pour (FastCap)', 'T5_track_crossing_under': 'In2 track crossing under a pour (FastCap)',
         'X_side_gap0.15': 'side by side, F.Cu, gap 0.15, uniform er (FastCap)', 'X_side_gap0.3': 'side by side, F.Cu, gap 0.3, uniform er (FastCap)'}
import re
def label(n):
    if n in LABEL: return LABEL[n]
    m = re.match(r'A coplanar w([\d.]+) s([\d.]+) (\w+)', n)
    if m: return f"two {m.group(1)} mm {'tracks' if m.group(3) == 'track' else 'strips'} on In3, gap {m.group(2)}, uniform er (2-D FEM in the same box)"
    m = re.match(r'S([12]) \w+ side gap([\d.]+)', n)
    if m: return (f"1.0 mm switch track and 0.2 mm victim side by side on F.Cu over In1, gap {m.group(2)}" if m.group(1) == '1' else
                  f"same on In2 between In1 and In3 planes, gap {m.group(2)}") + ' (2-D FEM)'
    m = re.match(r'S3 .*offset([\d.]+)', n)
    if m: return f"3 mm F.Cu pour over a 0.2 mm In2 track, no plane between, track offset {m.group(1)} mm (2-D FEM)"
    m = re.match(r'S4 .*offset([\d.]+)', n)
    if m: return f"same with an In1 plane between, offset {m.group(1)} mm (2-D FEM; full-width plane shields completely)"
    m = re.match(r'S5 .*offset([\d.]+)', n)
    if m: return f"3 mm F.Cu pour to a 0.2 mm B.Cu track, no planes, offset {m.group(1)} mm (2-D FEM)"
    return n
print('| case | reference | ' + ' | '.join(k.replace('_H0.05', '').replace('_z', ', z x') for k in keys) + ' |')
print('|---|---|' + '---|' * len(keys))
worst = {k: 0 for k in keys}
for name, r in d.items():
    ref = r['ref']; unit = 'fF/mm' if not name.startswith('T') else 'fF'
    cells = []
    for k in keys:
        if k not in r: cells.append(''); continue
        if ref < 1e-3: cells.append(f"{r[k]:.2f} {unit}"); continue
        e = (r[k] / ref - 1) * 100; worst[k] = max(worst[k], abs(e)); cells.append(f"{e:+.1f} %")
    print(f"| {label(name)} | {ref:.2f} {unit} | " + ' | '.join(cells) + ' |')
print('| **worst** | | ' + ' | '.join(f"**{worst[k]:.1f} %**" for k in keys) + ' |')

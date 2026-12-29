"""fields.py: AC resistance of board windings in each core window, solved once and kept in fields.npz.

For each core, layer stack, conductors per layer and gap the 2-D field solve (window.py) gives the full conductor admittance matrix at
six frequencies. Any way of joining those conductors into turns and windings is then plain algebra (window.py windings()).

python3 fields.py [workers]     about 4 minutes on 4 cores; skips what is already solved
"""
import sys, os, json, time, itertools
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
from multiprocessing import Pool
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H))
CORES = {k: v for k, v in json.load(open(H + "/cores_sweep.json")).items() if k[0] == "E"}
OZ = 0.035; FREQ = [1e3, 1.5e5, 4e5, 1e6, 2.5e6, 7e6]
STACKS = {"4L": [2, 1, 1, 2], "6L": [2, 2, 2, 2, 2, 2]}      # oz, top to bottom
GAPS = {"E14": [0.05, 0.2, 0.5, "g0.3"]}; SPACE = 0.2


def copper(c):                                                # the strip of board the winding may use, half window, mm
    return c["cutout"]["centre"][0] / 2 + .35, c["cutout"]["inner_max"] / 2 - .3


def zlayers(c, stack, sp):
    """Bottom layer first. Board pushed against the E half, away from the film gap."""
    cu = [o * OZ for o in STACKS[stack]][::-1]; z = sp + c["window_h"] - 1.6 - .05; d = (1.6 - sum(cu)) / (len(cu) - 1); out = []
    for t in cu: out.append((z, t)); z += t + d
    return out


def conductors(c, stack, per, sp):
    """per: turns side by side on each layer (int, or one per layer from the bottom)."""
    x0, x1 = copper(c); zl = zlayers(c, stack, sp); per = [per] * len(zl) if isinstance(per, int) else per; out = []
    for (z, t), n in zip(zl, per):
        w = (x1 - x0 - (n - 1) * SPACE) / n
        out += [(z, t, x0 + i * (w + SPACE), x0 + i * (w + SPACE) + w) for i in range(n)]
    return out


def job(a):
    name, stack, per, gap = a; from window import mesh, admittance
    c = {k: v for k, v in CORES[name].items() if k != "mat"}
    if isinstance(gap, str): c["gap"] = float(gap[1:]); sp = 0.0
    else: c["spacer"] = sp = gap
    m, r = mesh(c, conductors(c, stack, per, sp), None, None, .03, h0=.5)
    return key(*a), np.stack([admittance(m, r, f) for f in FREQ])


def key(name, stack, per, gap): return "%s|%s|%s|%s" % (name, stack, per if isinstance(per, int) else "".join(map(str, per)), gap)


def jobs():
    J = [(n, s, p, g) for n in CORES for s in STACKS for p in (1, 2, 3) for g in GAPS.get(n, [0.05, 0.2, 0.6])]
    # transformers: 6 layers, primary and secondary on alternate layers, film 0.05
    J += [(n, "6L", [p, s] * 3, 0.05) for n in ("E18", "E22", "E32") for p, s in ((1, 1), (2, 1), (3, 1), (4, 1), (4, 2))]
    return J


if __name__ == "__main__":
    out = H + "/fields.npz"; have = dict(np.load(out)) if os.path.exists(out) else {}; t = time.time()
    todo = sorted((j for j in jobs() if key(*j) not in have), key=lambda j: j[0], reverse=True)
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 4) as p:
        for i, (k, y) in enumerate(p.imap_unordered(job, todo)): have[k] = y; print(i + 1, len(todo), k, y.shape, "%.0f s" % (time.time() - t), flush=True)
    np.savez_compressed(out, **have)

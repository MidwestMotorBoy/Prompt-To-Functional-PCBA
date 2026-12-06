"""Staircases in routed copper: runs of short segments whose direction flips back and forth between two headings.
A run is >= 3 consecutive segments of one chain (segments between pads, vias and junctions), each shorter than
STEP mm, alternating between exactly two directions (a, b, a, ...). That is what a grid router leaves where a straight
or one 45 degree run would do. Returns per board: runs, mm in runs, segments in runs, and the worst nets."""
import math, collections
STEP = 1.0
def heading(a, b): return round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) / 5) * 5 % 360
def chains(ss, R=lambda p: (round(p[0], 3), round(p[1], 3))):
    """ss: list of dict(x1,y1,x2,y2,layer). yields lists of (a, b) points in walking order"""
    by = collections.defaultdict(list)
    for s in ss: by[s['layer']].append(s)
    for L, lst in by.items():
        adj = collections.defaultdict(list); E = []
        for s in lst:
            a, b = R((s['x1'], s['y1'])), R((s['x2'], s['y2']))
            if a == b: continue
            E.append((a, b)); adj[a].append(len(E) - 1); adj[b].append(len(E) - 1)
        used = [False] * len(E)
        def walk(p, i):
            out = []
            while True:
                used[i] = True; a, b = E[i]; q = b if a == p else a; out.append((p, q)); p = q
                if len(adj[p]) != 2: break
                j = [k for k in adj[p] if not used[k]]
                if not j: break
                i = j[0]
            return out
        for p in list(adj):
            if len(adj[p]) != 2:
                for i in adj[p]:
                    if not used[i]: yield walk(p, i)
        for i in range(len(E)):
            if not used[i]: yield walk(E[i][0], i)
def runs(chain):
    """staircase runs in one chain: list of lists of segments"""
    out = []; cur = []
    def flush():
        if len(cur) >= 3: out.append(list(cur))
    for seg in chain:
        L = math.dist(*seg); h = heading(*seg)
        if L >= STEP: flush(); cur = []; continue
        if len(cur) >= 2:
            h0, h1 = heading(*cur[-2]), heading(*cur[-1])
            if h0 != h1 and h == h0: cur.append(seg); continue
            flush(); cur = [cur[-1], seg] if h != heading(*cur[-1]) else [seg]; continue
        if len(cur) == 1 and h == heading(*cur[0]): cur = [seg]; continue
        cur.append(seg)
    flush()
    return out
def measure(segs_by_net, skip=()):
    tot = dict(stair_runs=0, stair_mm=0.0, stair_segs=0); worst = collections.Counter()
    for net, ss in segs_by_net.items():
        if net in skip: continue
        for ch in chains(ss):
            for r in runs(ch):
                tot['stair_runs'] += 1; tot['stair_segs'] += len(r); m = sum(math.dist(*s) for s in r); tot['stair_mm'] += m; worst[net] += 1
    tot['stair_mm'] = round(tot['stair_mm'], 1); tot['worst_stair_nets'] = worst.most_common(8)
    return tot

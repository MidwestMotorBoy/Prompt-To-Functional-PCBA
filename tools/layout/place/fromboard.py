"""fromboard.py <template base.json> <board dump.json> <out placement.json>
The placement of a placed or routed board, relative to the template: for every part, the turn and side under which
the template's pads land on the board's pads (to 0.01 mm). Parts that match no turn are reported and left out."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plib
T = plib.Board(sys.argv[1]); D = json.load(open(sys.argv[2]))
F = {f["ref"]: f for f in D["fps"]}; pads = {}
for p in D["pads"]: pads.setdefault(p["ref"], []).append((str(p["num"]), p["x"], p["y"]))
out = {}; bad = []
for r, f in F.items():
    if r not in T.fp: bad.append(r); continue
    keep = list(T.P[r])
    want = sorted(pads.get(r, [])); hit = None
    for s in (f["layer"][0],):
        for q in (0, 90, 180, 270):
            T.P[r] = [f["x"], f["y"], q, s]
            got = sorted((p["num"], p["x"], p["y"]) for p in T.pads(r))
            if len(got) == len(want) and all(a[0] == b[0] and abs(a[1] - b[1]) < 0.01 and abs(a[2] - b[2]) < 0.01 for a, b in zip(sorted(got), want)):
                hit = (q, s); break
            # pads with one number at several spots: compare as sets per number
            if len(got) == len(want):
                g = {}; w = {}
                for n, x, y in got: g.setdefault(n, []).append((round(x, 2), round(y, 2)))
                for n, x, y in want: w.setdefault(n, []).append((round(x, 2), round(y, 2)))
                if all(sorted(g[n]) == sorted(w.get(n, [])) for n in g): hit = (q, s); break
        if hit: break
    if not hit: bad.append(r); T.P[r] = keep; continue
    T.P[r] = [f["x"], f["y"], hit[0], hit[1]]
P = T.changed(); json.dump(P, open(sys.argv[3], "w"), indent=0)
print("%s: %d parts differ from the template%s" % (sys.argv[3], len(P), (", no match for " + " ".join(bad)) if bad else ""))

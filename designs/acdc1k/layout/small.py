"""small.py: every part that floor.py does not name, placed one at a time at the pin it serves. usage: small.py dump.json placement.json picture.png
Keeps: courtyards apart, 8 mm between live and output pads, the spacing.json gap (2.5 / 0.63 mm) round high-voltage pads, a free ring round fine-pitch chips."""
import json, sys, numpy as np
import floor as F
D = ".." if False else __file__.rsplit("/", 2)[0] if "/" in __file__ else ".."
db = F.DB(sys.argv[1]); N = json.load(open(D + "/out/netlist.json")); C = json.load(open(D + "/out/constraints.json")); S = json.load(open(D + "/spacing.json"))
comp = N["comps"]; HV = {n: (.7 if d["name"] == "MAINS" else 2.5) for d in S["domains"] if d["name"] != "CT" for n in d["nets"]}
LIVE_B = {"AC Input", "Power Factor Stage", "Isolated Bridge", "Primary Control"}; OUT_N = {"GND", "15VS", "5VS", "3V3", "VOUT", "RECT_N", "DEMAND", "DEMAND_F", "OVP_TRIP", "RUN_S", "BUS_OK_S"}
USB_N = {n for n in N["nets"] if n.startswith("USB") or n in ("UGND", "U_TXD", "U_RXD")}
side = {}
for n, nodes in N["nets"].items():
    side[n] = "pe" if n == "PE" else "usb" if n in USB_N else "out" if n in OUT_N or any(comp[r]["block"] not in LIVE_B for r, _ in nodes) or n in ("SEC_1", "SEC_2", "SEC_MID") else "live"
json.dump(side, open(sys.argv[2].replace("placement", "sides"), "w"), indent=0)
PLANE = {"PGND", "GND", "UGND", "PE", "5VS", "3V3", "15VS", "15VP", "5VP"}
P = {r: v for r, v in F.PUT.items()}; padpos = {}
def boxes(r, p): return db.box(r, *p)
RING = {"U701": 1.8, "U401": 1.6, "U704": 1.0, "U601": .8, "U404": .8, "J704": .5}
occ = {}; occ0 = {}; pads = []                                       # pads: (x0,y0,x1,y1,net,ref)
def add(r, p):
    P[r] = p; b = boxes(r, p); g = RING.get(r, .15); occ[r] = (b[0] - g, b[1] - g, b[2] + g, b[3] + g); occ0[r] = (b[0] - .15, b[1] - .15, b[2] + .15, b[3] + .15)
    if r == "T302": occ.pop(r); occ0.pop(r)
    for n, net, x, y, w, h in db.pads(r, *p): pads.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2, net, r)); padpos.setdefault((r, n), (x, y))
for r, p in list(P.items()): add(r, p)
occ.update(F.RESERVE); occ["HS1"] = (34, 0, 160, 10.2); occ["HS2"] = (246, 205.2, 301, 217)   # heatsinks stand against these two edges: nothing beside or behind the transistors
for h, (x, y) in F.HOLES.items(): occ[h] = (x - 5.5, y - 5.5, x + 5.5, y + 5.5)
for k in list(occ): occ0.setdefault(k, occ[k])
def decap(r): return r[0] == "C" and r in sv and sv[r].split(".")[0] in P and all(p[1] in PLANE or "REF" in p[1] for p in db.p[r])   # supply capacitors go first and may stand inside a chip's free ring
pinpads = C["pin_pads"]
def pin(t):
    r, p = t.split(".", 1); ids = pinpads.get(t, [p]); q = [padpos[(r, i)] for i in ids if (r, i) in padpos]
    if not q: 
        n = {n for n, nodes in N["nets"].items() for rr, pp in nodes if rr == r and str(pp) == p}; q = [v for (rr, i), v in padpos.items() if rr == r and any(net in n for nn, net, *_ in db.p[r] if nn == i)]
    return q
ALLOW = {"live": [(1, 1, 161, 216)], "out": [(243, 1, 344, 216), (168, 133, 236, 168), (227, 184, 243, 216)]}
todo = [r for r in comp if r not in P]; sv = C["serves"]
def cost_targets(r):
    T = []
    for n, net, u, v, w, h in db.p[r]:
        t = [((a[0] + a[2]) / 2, (a[1] + a[3]) / 2) for a in pads if a[4] == net]
        if t and net not in PLANE: T.append((u, v, np.array(t), 1.0))
    if r in sv:
        q = pin(sv[r]); rr = sv[r].split(".")[0]
        if q:
            nets = {a[4] for a in pads if a[5] == rr and any(abs((a[0] + a[2]) / 2 - x) + abs((a[1] + a[3]) / 2 - y) < .1 for x, y in q)}
            for n, net, u, v, w, h in db.p[r]:
                if net in nets: T.append((u, v, np.array(q), 4.0))
    return T
def place(r, step=.5):
    T = cost_targets(r); b = comp[r]["block"]; reg = ALLOW["live" if b in LIVE_B and not any(side[p[1]] == "out" for p in db.p[r] if p[1] in side) else "out"]
    Z = {z[0]: z[1:5] for z in F.ZONES}; home = {"Output Control": (275, 65), "Controller and USB": (300, 40), "Primary Control": (125, 130), "AC Input": (40, 160), "Power Factor Stage": (50, 105), "Isolated Bridge": (150, 60)}.get(b, (250, 150))
    best = None
    c0 = np.mean([t.mean(0) for *_, t, w in T], axis=0) if T else np.array(home)
    for x0, y0, x1, y1 in reg:
        xs, ys = np.meshgrid(np.arange(max(x0, c0[0] - 45), min(x1, c0[0] + 45), step), np.arange(max(y0, c0[1] - 45), min(y1, c0[1] + 45), step)); xs, ys = xs.ravel(), ys.ravel()
        if not len(xs): continue
        for a in (0, 90, 180, 270):
            bx = db.box(r, 0, 0, a); ok = (xs + bx[0] > x0) & (xs + bx[2] < x1) & (ys + bx[1] > y0) & (ys + bx[3] < y1)
            for o in (occ0 if decap(r) else occ).values(): ok &= ~((xs + bx[2] > o[0]) & (xs + bx[0] < o[2]) & (ys + bx[3] > o[1]) & (ys + bx[1] < o[3]))
            xs_, ys_ = xs, ys; xs, ys = xs[ok], ys[ok]; ok = np.ones(len(xs), bool)
            if not len(xs): xs, ys = xs_, ys_; continue
            for n, net, u, v, w, h in db.pads(r, 0, 0, a):
                lx0, lx1, ly0, ly1 = xs.min() + u - 9, xs.max() + u + 9, ys.min() + v - 9, ys.max() + v + 9
                for q in pads:
                    if q[4] == net or q[2] < lx0 or q[0] > lx1 or q[3] < ly0 or q[1] > ly1: continue
                    sa, sb = side.get(net), side.get(q[4]); g = 8.0 if sa and sb and sa != sb and "pe" not in (sa, sb) else max(HV.get(net, 0), HV.get(q[4], 0))
                    if g and "PE" in (net, q[4]) and max(HV.get(net, 0), HV.get(q[4], 0)): g = 4.0
                    if g:
                        dx = np.maximum(np.maximum(q[0] - (xs + u + w / 2), (xs + u - w / 2) - q[2]), 0); dy = np.maximum(np.maximum(q[1] - (ys + v + h / 2), (ys + v - h / 2) - q[3]), 0); ok &= dx * dx + dy * dy >= g * g
            X, Y = xs[ok], ys[ok]; xs, ys = xs_, ys_
            if not len(X): continue
            s = np.zeros(len(X)) + .02 * (abs(X - home[0]) + abs(Y - home[1])) * (0 if T else 50)
            for u, v, t, w in T:
                du, dv = F.rot(u, v, a); s += w * np.min(abs(X[:, None] + du - t[:, 0]) + abs(Y[:, None] + dv - t[:, 1]), axis=1)
            i = int(s.argmin())
            if best is None or s[i] < best[0]: best = (float(s[i]), (float(X[i]), float(Y[i]), a))
    return best
def prio(r):
    s = sv.get(r); known = s is not None and s.split(".")[0] in P; T = sum(p[1] not in PLANE and any(q[4] == p[1] for q in pads) for p in db.p[r])
    big = (occ_area(r)); return (-1 if decap(r) else 0 if len(db.p[r]) > 2 and T else 1 if known and comp[r]["footprint"].split(":")[1][0] in "CR" and r in sv else 2 if T else 3, -T, -big)
def occ_area(r): c = db.c[r]; return (c[2] - c[0]) * (c[3] - c[1])
fail = []
while todo:
    todo.sort(key=prio); r = todo.pop(0); b = place(r)
    if b is None: fail.append(r); continue
    add(r, b[1])
json.dump({r: [round(v, 3) for v in p] for r, p in P.items()}, open(sys.argv[2], "w"), indent=0)
print(len(P), "placed, not placed:", fail); far = []
for r, t in sv.items():
    q = pin(t); 
    if not q or r not in P: continue
    d = min(abs(x - a) + abs(y - b_) for a, b_ in q for n, net, x, y, w, h in db.pads(r, *P[r])); far.append((round(d, 1), r, t))
print("far from their pin:", sorted(far, reverse=True)[:25]); bad = F.check(db, {k: v for k, v in P.items() if k != "T302"}); print(len(bad), "overlaps", bad[:12])
near = []
for i, a in enumerate(pads):
    for b_ in pads[:i]:
        sa, sb = side.get(a[4]), side.get(b_[4])
        if a[5] != b_[5] and sa and sb and sa != sb and "pe" not in (sa, sb):
            dx = max(a[0] - b_[2], b_[0] - a[2], 0); dy = max(a[1] - b_[3], b_[1] - a[3], 0); g = (dx * dx + dy * dy) ** .5
            if g < 8: near.append((round(g, 2), a[5], b_[5]))
print("under 8 mm across a barrier:", sorted(near)[:12]); F.draw(db, P, sys.argv[3], "Main board, first placement")

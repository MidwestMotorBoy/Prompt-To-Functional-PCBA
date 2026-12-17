"""evias.py <base.e.json> <routes.json> <out.routes.json> [--min-w=1.4] [--amps-per-via=1.5] [--max=8]
Parallel vias for the power pass's joins. eroute.py's power pass changes layer with ONE 0.45/0.3 via whatever the
current (a 2.0 mm, 6 A join through a single via). For every via of a route with meta 'power' whose tracks on both
layers are at least --min-w wide where they meet, this adds vias inside the copper the two tracks share (the via's
annulus stays inside both tracks), each tested with the router's own via rules against every other net (clearance on
all layers, hole to hole, keep-outs), until the join has ceil(amps / --amps-per-via) vias or --max. A join that necks
at its via (the narrow track is the limit there) is listed and left alone. The added vias go into the same route, so
they stay pinned with it. Prints one line per join it could not bring to its count.
EROUTE_POWER_VIAS=1 makes eroute.py call multiply() right after its power pass, before any signal is routed (the
signals then see the extra vias); run this file on the result afterwards for joins the rip-up loop laid again."""
import sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import er


def seg_d(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; LL = dx * dx + dy * dy
    t = 0.0 if LL == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / LL))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def multiply(W, recs, minw=1.4, apv=1.5, vmax=8, log=print):
    """recs: route records of W.dyn (dict net=<id>, items, meta); vias are added to W and to rec['items']."""
    VD, VH = er.VIA_D, er.VIA_DRILL; added = short = necked = 0
    for rec in recs:
        I = rec.get("meta", {}).get("power")
        if not I: continue
        n = rec["net"]; T = [it for it in rec["items"] if it[0] == "T"]; nm = W.netname[n]
        for v in [it for it in rec["items"] if it[0] == "V"]:
            x, y = v[2], v[3]; want = min(vmax, int(math.ceil(I / apv)))
            byl = {}
            for t in T:
                if min(math.hypot(t[2] - x, t[3] - y), math.hypot(t[4] - x, t[5] - y)) < 0.12: byl[t[1]] = max(byl.get(t[1], 0), t[6])
            if len(byl) < 2 or min(byl.values()) < minw - 1e-6:
                if want > 1 and len(byl) >= 2: necked += 1; log("  %s: via at %.2f,%.2f joins %s mm tracks, %.1f A through one via (neck)" % (nm, x, y, "/".join("%.2f" % w for w in sorted(byl.values())), I))
                continue
            got = [(it[2], it[3]) for it in rec["items"] if it[0] == "V" and math.hypot(it[2] - x, it[3] - y) < max(byl.values())]
            if len(got) >= want: continue
            reach = max(byl.values()) / 2 + 0.2; cand = []
            k = int(reach / 0.1)
            for iy in range(-k, k + 1):
                for ix in range(-k, k + 1):
                    px, py = x + ix * 0.1, y + iy * 0.1
                    if math.hypot(px - x, py - y) < VD + 0.15: continue
                    if all(min(seg_d(px, py, t[2], t[3], t[4], t[5]) - t[6] / 2 for t in T if t[1] == L) <= -(VD / 2 + 0.02) for L in byl):
                        cand.append((math.hypot(px - x, py - y), round(px, 3), round(py, 3)))
            cand.sort()
            for _, px, py in cand:
                if len(got) >= want: break
                if any(math.hypot(px - gx, py - gy) < VD + 0.15 for gx, gy in got): continue
                cx, cy = W.cell(px, py)
                vs = W.masks(n, (cx - 1, cy - 1, cx + 2, cy + 2), 0.075)[2]
                if not vs[1, 1]: continue
                rec["items"].append(W._ins_via(n, px, py, VD, VH)); got.append((px, py)); added += 1
            if len(got) < want: short += 1; log("  %s: via at %.2f,%.2f has %d of %d vias for %.1f A (no room for more)" % (nm, x, y, len(got), want, I))
    log("evias: %d vias added; %d joins short of their count, %d joins neck at a via" % (added, short, necked))
    return added


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]; O = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    W = er.World(a[0]); J = json.load(open(a[1])); rids = []
    for r in J["routes"]:
        rids.append(W.add_route(W.netid[r["net"]], [tuple(it) for it in r["items"]], dict(r.get("meta", {}))))
    multiply(W, [W.dyn[i] for i in rids], float(O.get("min-w", 1.4)), float(O.get("amps-per-via", 1.5)), int(O.get("max", 8)))
    for r, i in zip(J["routes"], rids): r["items"] = [list(it) for it in W.dyn[i]["items"]]
    json.dump(J, open(a[2], "w"))


if __name__ == "__main__":
    main()

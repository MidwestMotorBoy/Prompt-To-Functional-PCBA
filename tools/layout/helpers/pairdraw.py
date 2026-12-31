"""pairdraw.py <run dir> <spec file> [--write] [--tune]
A differential pair drawn from its centre line: the agent says where the pair goes, the tool writes both lines.

Spec file, one pair per line ('#' comments):
    pair P N from=REF.p/REF.n to=REF.p/REF.n [w=0.25] [gap=0.15] LAYER x,y x,y ... [LAYER x,y ...]
P and N are the two nets (short names as in copper.txt), from/to the P and N pads at each end. The points are the
pair's centre line; a layer name switches layer at the last point before it (a via pair there: one via of each line
side by side across the run, a ground via beside them). The width and gap default to the pair's net class
(diff_pair_width / diff_pair_gap of the board's .kicad_pro). Corners of 60 degrees or more in the centre line are cut by a 45 degree piece
chamfer=0.6 mm along each side (chamfer=0 keeps them). stitch=0 leaves out the ground vias (a row of pairs
packed side by side has no room for them).

What it writes (copper.txt `track` / `via` lines, printed, or with --write put into <run>/copper.txt between
`# pairdraw P/N` marker lines, replacing that pair's earlier block):
  - the two lines, offset from the centre line by half the pitch, P on the side its start pad is of N's;
  - at each end, each line to its pad: a track when the end is on the pad's layer; when it is not, a via of its own
    beside the line end (in line with its pad when the pads stand 0.8 mm wider apart than the lines, else splayed 0.2 mm)
    and a track on the pad's layer that leaves the pad straight and turns 45 degrees. When the lines arrive in the other order
    than the pads (a hub whose pins mirror its connectors), the end MUST be on the other layer: the two splayed vias
    then make the crossover (one breakout crosses the other line on the other layer), as a person draws it;
  - a ground via (board.sh SOFTNETS, first net; default GND) beside each via pair and each end's via pair.
It reports each line's length pad to pad, the skew, the vias per line, and with --tune adds square bumps (0.1-0.6 mm
high, 2 track widths apart) on the shorter line's longest straight stretches, on the side away from its partner,
when the skew is over 0.2 mm, until it is under 0.1 mm. It does not check clearances: run `layout.sh hcheck <run>` after --write, then
`layout.sh place` to rebuild, and grade with `layout.sh rules`. The router leaves pairs drawn by hand alone."""
import json, math, os, re, sys
from shapely.geometry import LineString

VIA_D, VIA_DRILL, CLR = 0.45, 0.3, 0.15


def pads_of(run):
    d = json.load(open(os.path.join(run, "cu.e.json")))
    out = {}
    for p in d["pads"]:
        out["%s.%s" % (p["ref"], p["num"])] = dict(x=p["x"], y=p["y"], net=p["net"], layers=sorted(p.get("shapes", {}).keys()))
    return out, d


def classes(run, d, net):
    for nm in ("cu", "bare", "base"):
        f = os.path.join(run, nm + ".kicad_pro")
        if os.path.exists(f):
            P = json.load(open(f)); cls = (d.get("netclass") or {}).get(net, "Default")
            for c in P.get("net_settings", {}).get("classes", []):
                if c["name"] == cls and c.get("diff_pair_width"): return float(c["diff_pair_width"]), float(c["diff_pair_gap"])
    return 0.25, 0.15


def offset(pts, dist):
    o = LineString(pts).offset_curve(dist, join_style="mitre", mitre_limit=4.0)
    cs = [(round(x, 4), round(y, 4)) for x, y in o.coords]
    if math.hypot(cs[0][0] - pts[0][0], cs[0][1] - pts[0][1]) > math.hypot(cs[-1][0] - pts[0][0], cs[-1][1] - pts[0][1]): cs = cs[::-1]
    return cs


def chamfer(pts, c):
    """each corner of 60 degrees or more cut by a 45 degree piece c mm along both sides (as a person draws it)"""
    if c <= 0 or len(pts) < 3: return pts
    out = [pts[0]]
    for a, b, d in zip(pts, pts[1:], pts[2:]):
        u, v = unit((b[0] - a[0], b[1] - a[1])), unit((d[0] - b[0], d[1] - b[1]))
        if u[0] * v[0] + u[1] * v[1] > 0.5: out.append(b); continue
        k = min(c, math.hypot(b[0] - a[0], b[1] - a[1]) / 3, math.hypot(d[0] - b[0], d[1] - b[1]) / 3)
        out += [(round(b[0] - u[0] * k, 4), round(b[1] - u[1] * k, 4)), (round(b[0] + v[0] * k, 4), round(b[1] + v[1] * k, 4))]
    out.append(pts[-1])
    return out


def side(pp, pn, a, b):
    """+1 if pad pp lies left of pad pn seen along a->b (shapely's positive offset side), -1 right"""
    v = (b[0] - a[0]) * (pp["y"] - pn["y"]) - (b[1] - a[1]) * (pp["x"] - pn["x"])
    return 1 if v > 0 else -1


def length(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


def unit(v):
    l = math.hypot(*v) or 1.0
    return (v[0] / l, v[1] / l)


def parse(line):
    t = line.split("#")[0].split()
    if not t or t[0] != "pair": return None
    r = dict(P=t[1], N=t[2], w=None, gap=None, stitch=True, chamfer=0.6, stretches=[])
    L = None
    for tok in t[3:]:
        if "=" in tok:
            k, v = tok.split("=", 1)
            if k in ("w", "gap", "chamfer"): r[k] = float(v)
            elif k in ("from", "to"): r[k] = v.split("/")
            elif k == "stitch": r[k] = v not in ("0", "no", "off")
            continue
        if re.match(r"^[A-Za-z]", tok):
            L = tok
            if r["stretches"]: r["stretches"].append([L, [r["stretches"][-1][1][-1]]])
            else: r["stretches"].append([L, []])
            continue
        x, y = map(float, tok.split(","))
        r["stretches"][-1][1].append((x, y))
    return r


def octo(a, b):
    """a to b in 45/90 degree pieces: straight along the longer axis first, then the 45 degree leg"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if abs(abs(dx) - abs(dy)) < 1e-3 or abs(dx) < 1e-3 or abs(dy) < 1e-3: return [a, b]
    k = abs(abs(dx) - abs(dy))
    m = (a[0] + math.copysign(k, dx), a[1]) if abs(dx) > abs(dy) else (a[0], a[1] + math.copysign(k, dy))
    return [a, (round(m[0], 4), round(m[1], 4)), b]


def end_links(pad, line_end, d_in, out_dir, L, pad_layers, w, net, wide):
    """items joining a line end to its pad, and the via point if any. Off the pad's layer the via goes beside the
    line end, in line with the pad when the pads stand wider apart than the lines (as a person lines vias up under
    the pins), else splayed 0.2 mm out; the pad-layer piece leaves the pad straight, then turns 45 degrees."""
    items = []; via = None; pc = (pad["x"], pad["y"])
    if L in pad_layers:
        items.append(("track", L, octo(pc, line_end)[::-1]))
    else:
        lat = (pc[0] - line_end[0]) * out_dir[0] + (pc[1] - line_end[1]) * out_dir[1]
        o = lat if wide and lat >= 0.2 else 0.2
        v = (round(line_end[0] + d_in[0] * 0.2 + out_dir[0] * o, 4), round(line_end[1] + d_in[1] * 0.2 + out_dir[1] * o, 4))
        items.append(("track", L, [line_end, v] if o <= 0.2 else octo(line_end, v))); items.append(("via", None, [v])); via = v
        items.append(("track", pad_layers[0], octo(pc, v)[::-1]))
    return items, via


def bumps(pts, need, w, other):
    """square bumps on the longest straight stretches of pts, standing out away from `other`; returns new pts, added"""
    space = 2 * w; added = 0.0; pts = list(pts)
    order = sorted(range(len(pts) - 1), key=lambda i: -math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
    ol = LineString(other)
    new_segs = {}
    for i in order:
        if need - added <= 0.1: break
        a, b = pts[i], pts[i + 1]; ln = math.hypot(b[0] - a[0], b[1] - a[1]); nb_max = int((ln - 2 * space) // (2 * space))
        if nb_max < 1: continue
        f = unit((b[0] - a[0], b[1] - a[1])); n = (-f[1], f[0]); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        from shapely.geometry import Point
        o = n if ol.distance(Point(m[0] + n[0] * 0.5, m[1] + n[1] * 0.5)) > ol.distance(Point(m[0] - n[0] * 0.5, m[1] - n[1] * 0.5)) else (-n[0], -n[1])
        rest = need - added; nb = min(nb_max, max(1, math.ceil(rest / (2 * 0.6)))); h = max(0.1, min(0.6, rest / (2 * nb)))
        span = nb * 2 * space - space; t0 = (ln - span) / 2; seg = [a]
        for k in range(nb):
            s0 = t0 + k * 2 * space; s1 = s0 + space
            p0 = (a[0] + f[0] * s0, a[1] + f[1] * s0); p1 = (a[0] + f[0] * s1, a[1] + f[1] * s1)
            seg += [p0, (p0[0] + o[0] * h, p0[1] + o[1] * h), (p1[0] + o[0] * h, p1[1] + o[1] * h), p1]
        new_segs[i] = [(round(x, 4), round(y, 4)) for x, y in seg[1:]]; added += 2 * h * nb
    out = [pts[0]]
    for i in range(len(pts) - 1):
        out += new_segs.get(i, []); out.append(pts[i + 1])
    return out, added


def draw(r, pads, d, run, tune, gnd):
    P, N = r["P"], r["N"]
    fp, fn = (pads[x] for x in r["from"]); tp, tn = (pads[x] for x in r["to"])
    w0, g0 = classes(run, d, fp["net"]); w = r["w"] or w0; g = r["gap"] if r["gap"] is not None else g0
    s = (w + g) / 2; sv = max(s, (VIA_D + CLR) / 2 + 0.005, (VIA_DRILL + 0.2) / 2 + 0.005)
    st = [(L, chamfer(pts, r["chamfer"])) for L, pts in r["stretches"] if len(pts) >= 2]
    a0, a1 = st[0][1][0], st[0][1][1]
    sg = side(fp, fn, a0, a1)              # P on the side its start pad is of N's
    lines = {P: [], N: []}; vias = {P: [], N: []}; gvias = []; report = []
    for si, (L, pts) in enumerate(st):
        lp, ln = offset(pts, sg * s), offset(pts, -sg * s)
        if si > 0:                     # a via pair at pts[0]: jog both lines out to +-sv there
            u = unit((pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])); n = (-u[1], u[0])
            vP = (round(pts[0][0] + n[0] * sg * sv, 4), round(pts[0][1] + n[1] * sg * sv, 4)); vN = (round(pts[0][0] - n[0] * sg * sv, 4), round(pts[0][1] - n[1] * sg * sv, 4))
            lp = [vP] + lp; ln = [vN] + ln
            prevP, prevN = lines[P][-1], lines[N][-1]
            prevP[1].append(vP); prevN[1].append(vN)
            vias[P].append(vP); vias[N].append(vN)
            gvias.append((round(pts[0][0] + n[0] * sg * (sv + VIA_D + CLR + 0.02), 4), round(pts[0][1] + n[1] * sg * (sv + VIA_D + CLR + 0.02), 4)))
        lines[P].append([L, lp]); lines[N].append([L, ln])
    # ends
    Lb, last = st[-1]; b0, b1 = last[-2], last[-1]
    sb = side(tp, tn, b0, b1)
    swap = sb != sg
    extra = {P: [], N: []}
    for which, (pp, pn, L, idx, d_in_pts) in (("from", (fp, fn, st[0][0], 0, (st[0][1][1], st[0][1][0]))), ("to", (tp, tn, Lb, -1, (b0, b1)))):
        d_in = unit((d_in_pts[1][0] - d_in_pts[0][0], d_in_pts[1][1] - d_in_pts[0][1]))
        eP = lines[P][idx][1][idx]; eN = lines[N][idx][1][idx]
        if which == "to" and swap and L in pp["layers"]:
            sys.exit("pairdraw %s/%s: the lines arrive in the other order than the pads at %s: end the centre line on the other layer, a little past the pins, for a crossover" % (P, N, "/".join(r["to"])))
        oP = unit((eP[0] - eN[0], eP[1] - eN[1])); oN = (-oP[0], -oP[1])
        vv = []
        if which == "to" and swap:
            # crossover: N vias first, splayed out on its own side; its breakout on the pad layer crosses P's line.
            # P runs on past N's via, jogs across to N's side and vias there; its breakout goes on to its pad.
            sp = VIA_D / 2 + CLR + w / 2 + 0.03 - s     # N's via out from its line: clear of P's line
            sp = max(sp, 0.2); st_ = VIA_D + CLR + w / 2 + 0.05
            vN = (round(eN[0] + d_in[0] * 0.3 + oN[0] * sp, 4), round(eN[1] + d_in[1] * 0.3 + oN[1] * sp, 4))
            aP = (round(eP[0] + d_in[0] * (0.3 + st_), 4), round(eP[1] + d_in[1] * (0.3 + st_), 4))
            vP = (round(vN[0] + d_in[0] * st_, 4), round(vN[1] + d_in[1] * st_, 4))
            pl = pn["layers"][0]
            extra[N] += [("track", L, [eN, vN]), ("track", pl, octo((pn["x"], pn["y"]), vN)[::-1])]
            extra[P] += [("track", L, [eP, aP, vP]), ("track", pp["layers"][0], octo((pp["x"], pp["y"]), vP)[::-1])]
            vias[N].append(vN); vias[P].append(vP); vv = [vN, vP]
            gv = (round(vN[0] + oN[0] * (VIA_D + CLR + 0.05), 4), round(vN[1] + oN[1] * (VIA_D + CLR + 0.05), 4))
            gvias.append(gv); continue
        wide = abs((pp["x"] - pn["x"]) * oP[0] + (pp["y"] - pn["y"]) * oP[1]) >= 2 * s + 0.8
        for net, pad, e, o in ((P, pp, eP, oP), (N, pn, eN, oN)):
            its, v = end_links(pad, e, d_in, o, L, pad["layers"], w, net, wide)
            extra[net] += its
            if v: vias[net].append(v); vv.append(v)
        if len(vv) == 2:     # ground via beside the outer side of the via pair
            o = oP if which == "from" else oN
            gvias.append((round(vv[1 if o is oN else 0][0] + o[0] * (VIA_D + CLR + 0.05), 4), round(vv[1 if o is oN else 0][1] + o[1] * (VIA_D + CLR + 0.05), 4)))
    # lengths, skew, bumps
    def total(net):
        return sum(length(p) for _, p in lines[net]) + sum(length(p) for k, _, p in extra[net] if k == "track")
    lP, lN = total(P), total(N); added = 0.0
    if tune and abs(lP - lN) > 0.2:
        short = N if lP > lN else P; other = P if short == N else N
        k = max(range(len(lines[short])), key=lambda i: length(lines[short][i][1]))
        lines[short][k][1], added = bumps(lines[short][k][1], abs(lP - lN), w, lines[other][k][1])
        lP, lN = total(P), total(N)
    out = ["# pairdraw %s/%s" % (P, N)]
    for net in (P, N):
        for L, p in lines[net]: out.append("track %s %s %.3f %s" % (net, L, w, " ".join("%.4f,%.4f" % q for q in p)))
        for k, L, p in extra[net]:
            if k == "track": out.append("track %s %s %.3f %s" % (net, L, w, " ".join("%.4f,%.4f" % q for q in p)))
        if vias[net]: out.append("via %s %s" % (net, " ".join("%.4f,%.4f" % q for q in vias[net])))
    if not r["stitch"]: gvias = []
    if gvias: out.append("via %s %s" % (gnd, " ".join("%.4f,%.4f" % q for q in gvias)))
    out.append("# end pairdraw %s/%s" % (P, N))
    report.append("pair %s/%s: w %.3f gap %.3f; %s %.2f mm, %s %.2f mm, skew %.2f mm%s; vias %d and %d; %d ground vias%s" % (
        P, N, w, g, P, lP, N, lN, abs(lP - lN), " (bumps +%.2f mm)" % added if added else "", len(vias[P]), len(vias[N]), len(gvias), "; crossover at the far end" if swap else ""))
    return out, report


def main(argv):
    if len(argv) < 3: sys.exit(__doc__)
    run, spec = argv[1], argv[2]; write = "--write" in argv; tune = "--tune" in argv
    gnd = (os.environ.get("SOFTNETS") or os.environ.get("LAYOUT_SOFTNETS") or "GND").split(",")[0].split()[0] or "GND"
    pads, d = pads_of(run)
    blocks = []
    for line in open(spec):
        r = parse(line)
        if not r: continue
        for k in ("from", "to"):
            if not r.get(k) or any(x not in pads for x in r[k]): sys.exit("pairdraw: %s needs %s=REF.p/REF.n naming pads of the board" % (r["P"], k))
        out, rep = draw(r, pads, d, run, tune, gnd)
        blocks.append((r["P"], r["N"], out)); print("\n".join(rep))
    if not write:
        for _, _, out in blocks: print("\n".join(out))
        return
    cf = os.path.join(run, "copper.txt"); old = open(cf).read().splitlines() if os.path.exists(cf) else []
    for P, N, out in blocks:
        keep, skip = [], False
        for l in old:
            if l.strip() == "# pairdraw %s/%s" % (P, N): skip = True; continue
            if skip and l.strip() == "# end pairdraw %s/%s" % (P, N): skip = False; continue
            if not skip: keep.append(l)
        old = keep + out
    open(cf, "w").write("\n".join(old) + "\n")
    print("pairdraw: %d pair(s) written to %s; next: layout.sh hcheck %s, then layout.sh place" % (len(blocks), cf, run))


if __name__ == "__main__":
    main(sys.argv)

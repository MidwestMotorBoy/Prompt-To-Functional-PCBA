"""flow.py <base dump.json> [placement.json] [--png=out.png] [--json=out.json] [--txt=out.txt] [--min_a=0.5] [--quiet]
The macro view of a placement (seconds, no KiCad): where each schematic section sits, how power flows between them and
how much data crosses between blocks. Use it before detail placement (sections parked as rough clusters are enough)
and again after: power should run one way across the board, from where it enters (cell wires, USB ports) to where it
leaves, without doubling back, crossing another power path or running through a block that has nothing to do with it.
Repeated circuits (Port 1 / Port 2) should keep the same arrangement, moved or mirrored, not necessarily side by side.

Per power net (current >= --min_a; when no declared power net reaches 0.5 A, every declared power net; plane nets left out): the pads grouped by section, one anchor per section (mean of
its pads), and the shortest tree over those anchors. A*mm = current x tree length is the macro cost of the net.
WARN CROSS    two power trees of different nets (both 1 A+) cross: one of them has to change layer or go round
NOTE THROUGH  a power tree runs more than 3 mm through the area of a section that has no pad on that net
NOTE REPEAT   a repeated section (twin rule) sits more than 4 mm away from where Port 1's arrangement puts it, after
              the best shift or mirror of the whole port
On 16 finished bench boards (2026-12-13): A*mm follows the graded loss (rank correlation 0.44) and crossings follow a
lower total score (-0.51); THROUGH and REPEAT showed no link to the scores, so they are notes for the picture, not
things to fix by themselves.
Picture: sections as shaded areas with labels, power trees as lines as thick as their current, data links between
blocks (2+ signal nets) as thin dashed lines with their count.
--txt writes the same view as text: a character map of the board (one letter per section, '#' connectors, '+' fixed
parts, '.' free board, ' ' off the board), the legend with each section's centre and part count, then every power
tree edge (net, current, from section -> to section, length) and the data links between blocks.
Last line: 'FLOW power <A*mm> A*mm | cross <n> | through <m> | repeat <k> of <j> sections off (<transform>)'."""
import sys, os, json, re, math, collections, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import plib
from shapely.geometry import LineString, box as sbox
from shapely.ops import unary_union


def short(block, section):
    b = plib.block_short(block)
    s = re.sub(r"\(.*?\)|[:,.]", " ", section).split()
    return b + " " + " ".join(s[:3])


def mst(pts):
    n = len(pts); seen = {0}; edges = []
    if n < 2: return edges
    d = lambda i, j: math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
    while len(seen) < n:
        i, j = min(((i, j) for i in seen for j in range(n) if j not in seen), key=lambda e: d(*e))
        seen.add(j); edges.append((i, j))
    return edges


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    B = plib.Board(a[0], constraints=os.environ.get("BOARD_CONSTRAINTS"), netlist=os.environ.get("BOARD_NETLIST"))
    if len(a) > 1 and os.path.exists(a[1]): B.set(json.load(open(a[1])))
    R = B.rules; con = B.con; U = set(B.unplaced())
    comps = B.net.get("comps", {})
    plane = set(R.get("plane_nets", [n for n in os.environ.get("LAYOUT_SOFTNETS", "GND").split(",") if n]))
    cur = {plib.norm_net(k): float(v["current_a"]) for k, v in con.get("nets", {}).items() if v.get("current_a")}
    min_a = float(opt.get("min_a", 0.5))
    power = {plib.norm_net(k) for k, v in con.get("nets", {}).items() if v.get("kind") == "power"} - plane
    low = "min_a" not in opt and bool(power & set(cur)) and not any(cur.get(n, 0) >= min_a for n in power)
    if low: min_a = min(cur[n] for n in power & set(cur))      # a low-current board: draw every declared power net
    sec_of = {r: (comps[r]["block"], comps[r]["section"]) for r in B.fp if r in comps and r not in U}
    # ---- sections: area and centre
    secs = collections.defaultdict(list)
    for r, s in sec_of.items(): secs[s].append(r)
    area, cen = {}, {}
    for s, rs in secs.items():
        polys = [sbox(*B.court(r)) for r in rs]
        mov = [sbox(*B.court(r)) for r in rs if not B.fixed(r)]
        if mov: area[s] = unary_union([g.buffer(0.6) for g in mov]).buffer(-0.3)   # the parts themselves, gaps under 0.6 mm closed
        w = np.array([g.area for g in polys]); c = np.array([[g.centroid.x, g.centroid.y] for g in polys])
        cen[s] = tuple((c * w[:, None]).sum(0) / w.sum())
    # ---- power trees
    # pads that carry the net's current: big pads, and every pad of the power parts (stage parts, hot-loop and stage
    # capacitors, sense resistors, connectors, copper terminals); small signal pins on a power net (sense, filter) do not
    pw = set(R.get("power_parts", [])) | {c for h in con.get("hot_loops", {}).values() for c in h["caps"]}
    for k, d in con.get("draw", {}).items():
        pw.add(k)
        for f in ("inductor", "q_out", "rin", "rout"):
            if d.get(f): pw.add(d[f])
        pw |= set(d.get("cin", [])) | set(d.get("cout", []))
    pw |= {k["resistor"] for k in (con.get("kelvin") or {}).values() if k.get("resistor")}
    pw |= {r for r in B.fp if re.match(r"J\d", r)}
    def carries(p):
        b = p["box"]
        return p["ref"] in pw or (b[2] - b[0]) * (b[3] - b[1]) >= 0.5
    nets = B.nets(); trees = {}; amm = {}
    for n, plist in nets.items():
        nn = plib.norm_net(n)
        if nn in plane or cur.get(nn, 0) < min_a: continue
        grp = collections.defaultdict(list)
        for p in plist:
            if p["ref"] in sec_of and carries(p): grp[sec_of[p["ref"]]].append((p["x"], p["y"]))
        if len(grp) < 2: continue
        ss = sorted(grp); pts = [tuple(np.mean(grp[s], axis=0)) for s in ss]
        segs = [(pts[i], pts[j], ss[i], ss[j]) for i, j in mst(pts)]
        trees[n] = dict(cur=cur[nn], segs=segs, secs=set(ss))
        amm[n] = cur[nn] * sum(math.hypot(p[0] - q[0], p[1] - q[1]) for p, q, _, _ in segs)
    warns = []
    # ---- CROSS
    big = [n for n in trees if trees[n]["cur"] >= 1.0]
    for n1, n2 in itertools.combinations(sorted(big), 2):
        for p, q, s1, s2 in trees[n1]["segs"]:
            for p2, q2, t1, t2 in trees[n2]["segs"]:
                l1, l2 = LineString([p, q]), LineString([p2, q2])
                if not l1.crosses(l2): continue
                x = l1.intersection(l2)
                if not hasattr(x, "x"): continue
                ends = [p, q, p2, q2]
                if min(math.hypot(x.x - e[0], x.y - e[1]) for e in ends) < 1.5: continue   # meeting at a shared spot
                warns.append(("CROSS", "%s (%.0f A, %s -> %s) crosses %s (%.0f A, %s -> %s) at (%.1f, %.1f)" % (
                    plib.norm_net(n1), trees[n1]["cur"], short(*s1), short(*s2), plib.norm_net(n2), trees[n2]["cur"], short(*t1), short(*t2), x.x, x.y), [n1, n2]))
    # ---- THROUGH
    for n, t in sorted(trees.items()):
        for p, q, s1, s2 in t["segs"]:
            l = LineString([p, q])
            for s, g in area.items():
                if s in t["secs"] or any(p["ref"] in secs[s] for p in nets[n]): continue
                L = l.intersection(g).length
                if L > 3.0:
                    warns.append(("THROUGH", "%s (%.3g A, %s -> %s) runs %.1f mm through %s, which has no pad on it" % (
                        plib.norm_net(n), t["cur"], short(*s1), short(*s2), L, short(*s)), [n]))
    # ---- REPEAT
    tw = R.get("twin") or {}; rep = []; tname = ""
    if tw:
        own = lambda d: collections.Counter(sec_of[r][0] for r in sec_of if re.match(r"[A-Z]+%s\d\d$" % d, r)).most_common(1)
        b1 = [o[0][0] for o in [own(tw["from"])] if o]; b2 = [o[0][0] for o in [own(tw["to"])] if o]
        if b1 and b2:
            pairs = [((b1[0], s), (b2[0], s)) for (b, s) in cen if b == b1[0] and (b2[0], s) in cen]
            if len(pairs) >= 2:
                A1 = np.array([cen[x] for x, _ in pairs]); A2 = np.array([cen[y] for _, y in pairs])
                best = None
                for name, sx in (("shifted", 1), ("mirrored left-right", -1), ):
                    for sy, yn in ((1, ""), (-1, " and top-bottom")):
                        M = A1 * [sx, sy]; off = (A2 - M).mean(0); res = np.hypot(*(A2 - (M + off)).T)
                        if best is None or res.mean() < best[0]: best = (res.mean(), name + yn, res, M + off)
                _, tname, res, pred = best
                for (x, y), d, pr in zip(pairs, res, pred):
                    rep.append(dict(section=short(*y), off=round(float(d), 2)))
                    if d > 4.0:
                        warns.append(("REPEAT", "%s sits %.1f mm from where %s's arrangement (%s) puts it, (%.1f, %.1f)" % (short(*y), d, b1[0], tname, pr[0], pr[1]), [short(*y)]))
    # ---- data links between blocks
    links = collections.Counter()
    for n, plist in nets.items():
        nn = plib.norm_net(n)
        if nn in plane or cur.get(nn, 0) >= min_a or n.startswith("unconnected-"): continue
        ss = sorted({sec_of[p["ref"]] for p in plist if p["ref"] in sec_of})
        for x, y in itertools.combinations(ss, 2):
            if x[0] != y[0]: links[(x, y)] += 1
    cnt = collections.Counter(k for k, _, _ in warns)
    if "quiet" not in opt:
        for k, s, _ in warns: print("%s %-7s %s" % ("WARN" if k == "CROSS" else "NOTE", k, s))
        for n in sorted(amm, key=lambda n: -amm[n])[:8]:
            print("power %-22s %5.3g A  %6.*f A*mm over %d sections" % (plib.norm_net(n), trees[n]["cur"], 1 if low else 0, amm[n], len(trees[n]["secs"])))
    nrep = sum(1 for r in rep if r["off"] > 4.0)
    summ = "FLOW power %s A*mm%s | cross %d | through %d | repeat %d of %d sections off (%s)" % (
        "%.1f" % sum(amm.values()) if low else "%.0f" % sum(amm.values()), " (low-current board: every declared power net, %g A and up)" % min_a if low else "", cnt["CROSS"], cnt["THROUGH"], nrep, len(rep), tname or "no twin")
    print(summ)
    if opt.get("json"):
        json.dump(dict(warn=[dict(kind=k, what=s, refs=p) for k, s, p in warns], amm={plib.norm_net(n): round(v, 1) for n, v in amm.items()},
                       repeat=rep, summary=summ), open(opt["json"], "w"), indent=1)
    if opt.get("txt"):
        open(opt["txt"], "w").write(textmap(B, secs, area, cen, trees, links, warns, summ, float(opt.get("cell", 1.5))))
    if opt.get("png"):
        draw(B, opt["png"], secs, area, cen, trees, links, warns, opt.get("title", ""))


def textmap(B, secs, area, cen, trees, links, warns, summ, cell):
    from shapely.geometry import Point
    order = sorted(area, key=lambda s: (cen[s][1], cen[s][0]))
    sym = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    key = {s: sym[i % len(sym)] for i, s in enumerate(order)}
    outline = B.outline_poly()
    X0, Y0, X1, Y1 = B.box
    nx, ny = int((X1 - X0) / cell) + 1, int((Y1 - Y0) / cell) + 1
    U = set(B.unplaced())
    conn = [B.court(r) for r in B.fp if re.match(r"J\d", r) and r not in U]
    fixed = [B.court(r) for r in B.fp if B.fixed(r) and r[0] != "J" and r not in U]
    inb = lambda c, x, y: c[0] <= x <= c[2] and c[1] <= y <= c[3]
    rows = []
    for j in range(ny):
        y = Y0 + (j + 0.5) * cell; row = ""
        for i in range(nx):
            x = X0 + (i + 0.5) * cell; pt = Point(x, y)
            if not outline.contains(pt): row += " "; continue
            if any(inb(c, x, y) for c in conn): row += "#"; continue
            hit = [s for s in order if area[s].contains(pt)]
            if hit: row += key[min(hit, key=lambda s: area[s].area)]; continue
            row += "+" if any(inb(c, x, y) for c in fixed) else "."
        rows.append(row)
    out = ["# macro map, %.1f mm per character, x %.0f..%.0f left to right, y %.0f..%.0f top to bottom" % (cell, X0, X1, Y0, Y1)]
    out += ["%5.1f |%s|" % (Y0 + j * cell, r) for j, r in enumerate(rows)]
    out.append("")
    out.append("# sections (letter, block / section, centre x y, parts placed)")
    for s in order:
        out.append("%s  %-60s %6.1f %6.1f  %d" % (key[s], (s[0] + " / " + s[1])[:60], cen[s][0], cen[s][1], len(secs[s])))
    out.append("")
    out.append("# power trees (net, A, from -> to, mm)")
    for n, t in sorted(trees.items(), key=lambda kv: -kv[1]["cur"]):
        for p, q, a, b in t["segs"]:
            ka = key.get(a, "?"); kb = key.get(b, "?")
            out.append("%-24s %5.3g  %s -> %s  %5.1f" % (plib.norm_net(n), t["cur"], ka, kb, math.hypot(p[0] - q[0], p[1] - q[1])))
    out.append("")
    out.append("# data links between blocks (signal nets shared, 2 or more)")
    for (a, b), k in sorted(links.items(), key=lambda kv: -kv[1]):
        if k >= 2: out.append("%s <-> %s  %d nets  %.1f mm" % (key.get(a, "?"), key.get(b, "?"), k, math.hypot(cen[a][0] - cen[b][0], cen[a][1] - cen[b][1])))
    out.append("")
    out += ["%s %s %s" % ("WARN" if k == "CROSS" else "NOTE", k, w) for k, w, _ in warns]
    out.append(summ)
    return "\n".join(out) + "\n"


def draw(B, out, secs, area, cen, trees, links, warns, title):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    X0, Y0, X1, Y1 = B.box[0] - 1, B.box[1] - 1, B.box[2] + 1, B.box[3] + 1
    fig, ax = plt.subplots(figsize=(10.0 * (X1 - X0) / (Y1 - Y0) + 0.6, 10.6))
    for ring in B.outline:
        xs = [p[0] for p in ring] + [ring[0][0]]; ys = [p[1] for p in ring] + [ring[0][1]]; ax.plot(xs, ys, "k-", lw=0.8)
    blocks = sorted({s[0] for s in area}); bcol = {b: plib.PALETTE[i % len(plib.PALETTE)] for i, b in enumerate(blocks)}   # one colour per schematic block
    for s, g in area.items():
        gs = getattr(g, "geoms", [g])
        for gg in gs:
            ax.add_patch(Polygon(list(gg.exterior.coords), fc=bcol.get(s[0], "#ced4da"), ec="#495057", lw=0.4, alpha=0.25, zorder=1))
        ax.text(cen[s][0], cen[s][1], short(*s).replace(" ", "\n", 1), fontsize=5.5, ha="center", va="center", zorder=5,
                bbox=dict(fc="white", ec="none", alpha=0.6, pad=0.5))
    for r in B.fp:                                         # connectors: where power and data enter and leave
        if re.match(r"J\d", r) and r not in B.unplaced():
            c = B.court(r); ax.add_patch(Polygon([(c[0], c[1]), (c[2], c[1]), (c[2], c[3]), (c[0], c[3])], fc="#d9480f", ec="none", alpha=0.5, zorder=2))
            ax.text((c[0] + c[2]) / 2, (c[1] + c[3]) / 2, r, fontsize=5, ha="center", va="center", zorder=6)
    pal = ["#e03131", "#f76707", "#ae3ec9", "#1971c2", "#0c8599", "#2f9e44", "#5c940d", "#c2255c", "#862e9c", "#364fc7"]
    for i, (n, t) in enumerate(sorted(trees.items(), key=lambda kv: -kv[1]["cur"])):
        col = pal[i % len(pal)]
        for p, q, _, _ in t["segs"]:
            ax.plot([p[0], q[0]], [p[1], q[1]], "-", color=col, lw=0.6 + 0.45 * t["cur"], alpha=0.75, zorder=3, solid_capstyle="round")
        p, q = t["segs"][0][0], t["segs"][0][1]
        ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, plib.norm_net(n).split("/")[-1], fontsize=5, color=col, zorder=6, weight="bold")
    for (x, y), k in links.items():
        if k < 2: continue
        p, q = cen[x], cen[y]
        ax.plot([p[0], q[0]], [p[1], q[1]], "--", color="#868e96", lw=0.3 + 0.1 * k, alpha=0.45, zorder=2.5)
        ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, str(k), fontsize=5, color="#495057", zorder=6)
    ax.set_xlim(X0, X1); ax.set_ylim(Y1, Y0); ax.set_aspect("equal"); ax.tick_params(labelsize=6)
    ax.set_title("%s flow: sections by block, power trees (width = current), dashed = data nets between blocks" % title, fontsize=8)
    fig.tight_layout(); fig.savefig(out, dpi=140); plt.close(fig)
    print("picture:", os.path.abspath(out), "(look at it)")


if __name__ == "__main__":
    main()

"""rules_si.py - signal-integrity rule kinds for rules_check.py (registered there in a few lines).

  impedance  nets [P, N] with zdiff_ohm, or nets [A, ...] with z0_ohm: every track segment of the nets is solved with
             the 2-D field solver (tools/layout/si) from its width, its layer and the board's stack; for a pair also
             the copper gap to the nearest track of the partner on the same layer, sampled every 0.1 mm (a gap over
             1 mm, or no partner on the layer, counts as two uncoupled lines: Zdiff = 2 Z0). Checks: share of the
             length within tol_pct of the target (share_min, default 0.8), worst Z and where, length-weighted mean.
             Keys: nets, zdiff_ohm | z0_ohm, tol_pct (default 10), share_min, layers (only these layers), refs
             (reference plane layers; default as tools/layout/si/lines.py: the inner layers typed power or mixed).
"""
import math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "si"))

KEYS = {"nets", "zdiff_ohm", "z0_ohm", "tol_pct", "share_min", "layers", "refs"}
NEED = ("nets",)
TOL_PCT = 10.0
SHARE_MIN = 0.8
STEP = 0.1                    # mm between gap samples along a track
FAR_MM = 1.0                  # copper gap above which a pair counts as two uncoupled lines
GAPS = (0.05, 0.075, 0.1, 0.125, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.7, 1.0)   # gap table for the pair solves (mm)


def _lines(B, r, ctx):
    import lines as _L
    refs = r.get("refs"); key = ("_si_lines", B.path, tuple(refs) if refs else None)
    if key not in ctx: ctx[key] = _L.Lines.from_board(B.path, refs=refs)
    return ctx[key]


def _zdiff(m, layer, w, s):
    """Zdiff at gap s: from the gap table, linear in log(gap); exact solve under the table's first gap"""
    w = round(w, 3)
    if s >= FAR_MM: return 2 * m.z_single(layer, w)["Z0"]
    if s <= GAPS[0]: return m.z_pair(layer, w, max(0.01, round(s, 3)))["Zdiff"]
    i = max(k for k in range(len(GAPS) - 1) if GAPS[k] <= s)
    a, b = GAPS[i], GAPS[i + 1]
    za, zb = m.z_pair(layer, w, a)["Zdiff"], m.z_pair(layer, w, b)["Zdiff"]
    f = (math.log(s) - math.log(a)) / (math.log(b) - math.log(a))
    return za + f * (zb - za)


def _pieces(sg):
    (x1, y1), (x2, y2) = sg["a"], sg["b"]; L = math.hypot(x2 - x1, y2 - y1); n = max(1, int(round(L / STEP)))
    for k in range(n):
        t = (k + 0.5) / n; yield x1 + t * (x2 - x1), y1 + t * (y2 - y1), L / n


def _dist_seg(px, py, sg):
    (x1, y1), (x2, y2) = sg["a"], sg["b"]; dx, dy = x2 - x1, y2 - y1; L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)


def k_impedance(B, r, ctx, chk, W, err):
    nets = r["nets"] if isinstance(r["nets"], list) else [r["nets"]]
    pair = "zdiff_ohm" in r
    if pair == ("z0_ohm" in r): err("impedance needs zdiff_ohm (a pair) or z0_ohm (single-ended), not both")
    if pair and len(nets) != 2: err("impedance with zdiff_ohm needs nets [P, N]")
    target = float(r["zdiff_ohm"] if pair else r["z0_ohm"]); tol = float(r.get("tol_pct", TOL_PCT)); smin = float(r.get("share_min", SHARE_MIN))
    names = [B.net(n) for n in nets] if hasattr(B, "net") else nets
    segs = {n: [s for s in B.segs if s["net"] == n and (not r.get("layers") or s["layer"] in r["layers"])] for n in names}
    for n, q in segs.items():
        if not q: err("net %s has no track%s" % (n, " on " + ",".join(r["layers"]) if r.get("layers") else ""))
    m = _lines(B, r, ctx)
    tot = inside = zsum = 0.0; worst = None; per_layer = {}; bad_layers = set(); uncoupled = 0.0
    for n in names:
        other = names[1 - names.index(n)] if pair else None
        for sg in segs[n]:
            L = sg["layer"]
            try: m.section_args(L)
            except ValueError: bad_layers.add(L); continue
            if not pair:
                z = m.z_single(L, round(sg["w"], 3))["Z0"]; pts = [(sg["a"][0] / 2 + sg["b"][0] / 2, sg["a"][1] / 2 + sg["b"][1] / 2, math.hypot(sg["b"][0] - sg["a"][0], sg["b"][1] - sg["a"][1]), z, None)]
            else:
                mates = [s for s in segs[other] if s["layer"] == L]; pts = []
                for x, y, dl in _pieces(sg):
                    gap, wm = None, sg["w"]
                    if mates:
                        d, k = min((_dist_seg(x, y, s), k) for k, s in enumerate(mates)); mt = mates[k]
                        gap = d - (sg["w"] + mt["w"]) / 2; wm = mt["w"]
                    if gap is None or gap >= FAR_MM: uncoupled += dl; z = _zdiff(m, L, sg["w"], FAR_MM)
                    else: z = _zdiff(m, L, (sg["w"] + wm) / 2, max(gap, 0.01))
                    pts.append((x, y, dl, z, gap))
            for x, y, dl, z, gap in pts:
                dev = (z - target) / target * 100
                tot += dl; zsum += z * dl; pl = per_layer.setdefault(L, [0.0, 0.0]); pl[0] += dl
                if abs(dev) <= tol + 1e-9: inside += dl; pl[1] += dl
                if worst is None or abs(dev) > abs(worst[0]): worst = (dev, z, x, y, L, sg["w"], gap, n)
    if bad_layers: err("no reference plane for layer(s) %s (references: %s)" % (", ".join(sorted(bad_layers)), ", ".join(m.refs)))
    if tot <= 0: err("no track length to judge")
    share = inside / tot
    at = W(worst[2], worst[3], worst[4])
    lay = ", ".join("%s %.1f mm (%.0f %% in)" % (k, v[0], 100 * v[1] / v[0]) for k, v in sorted(per_layer.items()))
    stack = "board stack" if m.source == "board" else m.source
    cs = [chk("share", round(share, 3), smin, share >= smin - 1e-9, unit="", lower=False, where=at,
              show="%.0f %% of %.1f mm within %g %% of %g ohm (min %.0f %%)" % (100 * share, tot, tol, target, 100 * smin),
              text="%s; %s" % (lay, stack) + ("; %.1f mm uncoupled (no partner within %g mm)" % (uncoupled, FAR_MM) if pair and uncoupled > 0.05 else "")),
          chk("worst", round(worst[1], 2), target, None, unit="ohm", where=at,
              show="%.1f ohm (%+.1f %%)" % (worst[1], worst[0]),
              text="%s w %.3f%s on %s" % (worst[7], worst[5], "" if not pair else " gap %.3f" % worst[6] if worst[6] is not None and worst[6] < FAR_MM else " uncoupled", worst[4])),
          chk("mean", round(zsum / tot, 2), target, None, unit="ohm", where=None, show="%.1f ohm" % (zsum / tot))]
    m.cache.save()
    return cs

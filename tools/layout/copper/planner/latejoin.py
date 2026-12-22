"""latejoin.py: rule 6 of planner P (--latejoin=1). Pads of a power net that are not pour terminals but must not be
left to the router's power pass either: the supply pins of a fine-pitch IC and their decoupling capacitors (the PD
chip's PP5V pin 34 with its capacitor, its second VBUS pin 32). Named per net in the planner constraints:

    "copper": {"late": {"USB Port 1/PP5V": ["U401.34", "C407.1"], "USB Port 1/VBUS": ["U401.32"]}}

After the return step (every pour, corridor and ground via is in place) each named pad gets a track to the net's
planned copper: a shortest path over the top layer, the free inner signal layer and the bottom layer with a price per
via, kept clear of other nets' pads, copper, tracks, vias and the reserved signal escapes; signal pads keep their
escape room except within 1 mm of the path's own ends. A pin narrower than the track leaves the package straight out
at its own width first (the pins' own spacing). The path is drawn as 0/45/90 pieces and every piece is checked on
exact shapes; a pad with no path, or only a winding one, is reported and left to the router as before.

Why: the router's power pass joined these pads on F.Cu straight through the CC and SBU channels beside the PD chip
(nets left open in the first routes of the fourth and fifth bench runs), and every bench agent redrew them by hand."""
import math, heapq, os
import numpy as np
from scipy import ndimage
from shapely.geometry import Point, LineString, Polygon
from shapely.ops import unary_union
import plan_copper as pc

VIA_COST = 30.0        # cells: a via pair costs what 6 mm of track costs, so short joins stay on the pad's layer
LAYER_COST = {0: 1.0}  # top 1.0; inner 1.15; bottom 1.4 (the bottom carries the ground return fill)
FRONT_MM, FRONT_COST = 2.5, 8.0   # see _lj_front
WIND = 3.0             # a path longer than WIND x straight + 6 mm is not drawn


def _dijk3(cost, viaok, start, goal):
    """cost[l, i, j] (inf = blocked), viaok[i, j], start/goal [l, i, j] bool. Returns [(l, i, j), ...] or None."""
    NL, H, W = cost.shape; dist = np.full(cost.shape, np.inf); prev = {}
    hp = []
    for l, i, j in np.argwhere(start):
        if cost[l, i, j] < np.inf: dist[l, i, j] = 0.0; hp.append((0.0, int(l), int(i), int(j)))
    heapq.heapify(hp)
    nb = ((-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0), (-1, -1, 1.4142), (-1, 1, 1.4142), (1, -1, 1.4142), (1, 1, 1.4142))
    end = None
    while hp:
        d, l, i, j = heapq.heappop(hp)
        if d > dist[l, i, j]: continue
        if goal[l, i, j]: end = (l, i, j); break
        c0 = cost[l, i, j]
        for di, dj, dl in nb:
            a, b = i + di, j + dj
            if a < 0 or b < 0 or a >= H or b >= W: continue
            c = cost[l, a, b]
            if c == np.inf: continue
            nd = d + dl * 0.5 * (c + c0)
            if nd < dist[l, a, b]: dist[l, a, b] = nd; prev[(l, a, b)] = (l, i, j); heapq.heappush(hp, (nd, l, a, b))
        if viaok[i, j]:
            for l2 in range(NL):
                if l2 == l or cost[l2, i, j] == np.inf: continue
                nd = d + VIA_COST
                if nd < dist[l2, i, j]: dist[l2, i, j] = nd; prev[(l2, i, j)] = (l, i, j); heapq.heappush(hp, (nd, l2, i, j))
    if end is None: return None
    out = [end]
    while out[-1] in prev: out.append(prev[out[-1]])
    return out[::-1]


class LateJoin:
    """Mixin for PlannerP: late_joins() after the return step."""

    def _lj_layers(self):
        """Top, the inner layers that are not planes (a bus sheet there is soft: tracks cross it, at a price by the
        sheet's current), bottom."""
        inner = [l for l in self.layers[1:-1] if l not in self.planes]
        self._lj_cost = {self.outer[0]: 1.0, self.outer[1]: 1.4}
        for l in inner:
            amps = max([self.d.current(n) for (n, L2) in self.zones if L2 == l and n in self.d.power] or [0])
            self._lj_cost[l] = 1.15 + min(0.6, 0.06 * amps)
        return [self.outer[0]] + inner + [self.outer[1]]

    def _lj_front(self, net, L):
        """Raster of the room in front of the signal pins of fine-pitch ICs on an outer layer (a strip FRONT_MM straight
        out of the package): a join that runs through it walls those pins in, so it costs FRONT_COST per cell and a
        via to an inner layer wins where one fits."""
        gs = []
        for ref, ps in self.d.by_ref.items():
            if not ref.startswith("U") or len(ps) < 8: continue
            pp = [(p, self.d.pad_poly(p, L)) for p in ps if L in p["shapes"] and not p.get("drill")]
            if len(pp) < 8: continue
            x0, y0, x1, y1 = unary_union([g for _, g in pp]).bounds
            for p, g in pp:
                if p["net"] == net or self.d.role(p["net"]) != "signal" or self._short_side(g) > 0.45: continue
                a0, b0, a1, b1 = g.bounds; cx, cy = (a0 + a1) / 2, (b0 + b1) / 2; e = FRONT_MM; h = self._short_side(g) / 2 + 0.15
                if a0 - x0 < 0.3: gs.append(Polygon([(a0 - e, cy - h), (a0, cy - h), (a0, cy + h), (a0 - e, cy + h)]))
                elif x1 - a1 < 0.3: gs.append(Polygon([(a1, cy - h), (a1 + e, cy - h), (a1 + e, cy + h), (a1, cy + h)]))
                elif b0 - y0 < 0.3: gs.append(Polygon([(cx - h, b0 - e), (cx + h, b0 - e), (cx + h, b0), (cx - h, b0)]))
                elif y1 - b1 < 0.3: gs.append(Polygon([(cx - h, b1), (cx + h, b1), (cx + h, b1 + e), (cx - h, b1 + e)]))
        return self.raster(unary_union(gs)) if gs else np.zeros((self.H, self.W), bool)

    def _lj_other(self, net, L):
        """Raster of everything on L that copper of net keeps the clearance from, tracks included."""
        nid = self.netid[net]; pn = self.padnet[L]
        m = ((pn >= 0) & (pn != nid)) | self.block[L] | ((self.cu[L] >= 0) & (self.cu[L] != nid)) | ((self.viamap >= 0) & (self.viamap != nid))
        if L in self.reserve: m = m | ((self.reserve[L] >= 0) & (self.reserve[L] != nid))
        tr = [LineString([t["a"], t["b"]]).buffer(t["w"] / 2 + 0.02, 4) for t in self.tracks if t["layer"] == L and t["net"] != net]
        if tr: m = m | self.raster(unary_union(tr))
        wd = self.wide(net, L)
        if wd is not None: m = m | wd
        return m

    def _lj_exact(self, net, L, a, b, w, clr=None):
        if L in self.outer: obs = self.obstacles(net, L)
        else:
            g = [self.far(net, p["net"], pg, True) for p, pg in self.padpoly.get(L, []) if p["net"] != net and pg is not None]
            g += [self.far(net, v["net"], Point(v["x"], v["y"]).buffer(pc.VIA_D / 2, 8)) for v in self.vias if v["net"] != net]
            g += [self.far(net, t["net"], LineString([t["a"], t["b"]]).buffer(t["w"] / 2, 4)) for t in self.tracks if t["layer"] == L and t["net"] != net]
            g += list(self.npth); obs = unary_union(g)
        keep = [self.far(net, n, k) for n, k in self.gate_keep.get(L, []) if n != net]
        if keep: obs = unary_union([obs] + keep)
        return LineString([a, b]).buffer(w / 2, 4).distance(obs) >= (self.clr if clr is None else clr) - 1e-4

    def _lj_exit(self, net, L, p, w, force=False):
        """A pin narrower than the track: the straight strip out of the package at pin width. Returns (end point,
        width, clearance) or None."""
        pg = self.d.pad_poly(p, L); s = self._short_side(pg)
        if (s >= w - 1e-6 and not force) or len(self.d.by_ref[p["ref"]]) < 8: return None
        allp = unary_union([self.d.pad_poly(q, L) for q in self.d.by_ref[p["ref"]] if L in q["shapes"]])
        x0, y0, x1, y1 = allp.bounds; a0, b0, a1, b1 = pg.bounds; cx, cy = (a0 + a1) / 2, (b0 + b1) / 2
        d = None
        if a0 - x0 < 0.3: d = (-1, 0, a0, cy)
        elif x1 - a1 < 0.3: d = (1, 0, a1, cy)
        elif b0 - y0 < 0.3: d = (0, -1, cx, b0)
        elif y1 - b1 < 0.3: d = (0, 1, cx, b1)
        if d is None: return None
        dx, dy, ex, ey = d; obs = self.obstacles(net, L); gap = max(pc.MIN_CLR, min(self.clr, obs.distance(pg)))
        best = None
        for ln in (0.3, 0.5, 0.7, 0.9, 1.1):
            e = (ex + dx * ln, ey + dy * ln)
            if not self._lj_exact(net, L, (cx, cy), e, s, clr=gap): break
            best = (e, s, gap)
        return best and ((cx, cy),) + best

    def _lj_segments(self, net, L, pts, w):
        """Grid cells of one layer -> 0/45/90 pieces, each checked exactly. Greedy: from a point, the farthest later
        point a straight piece or a two-piece dogleg reaches clear; falls back to the cell-to-cell line."""
        xy = [self.xy(i, j) for i, j in pts]; out = []; i = 0
        def legs(a, b):
            dx, dy = b[0] - a[0], b[1] - a[1]; ax, ay = abs(dx), abs(dy)
            if ax < 1e-6 or ay < 1e-6 or abs(ax - ay) < 1e-6: return [[(a, b)]]
            k = min(ax, ay); sx, sy = math.copysign(1, dx), math.copysign(1, dy)
            m1 = (a[0] + sx * k, a[1] + sy * k)                       # diagonal first
            m2 = (b[0] - sx * k, b[1] - sy * k)                       # straight first
            return [[(a, m1), (m1, b)], [(a, m2), (m2, b)]]
        while i < len(xy) - 1:
            hit = None
            for j in range(min(len(xy) - 1, i + 80), i, -1):
                for cand in legs(xy[i], xy[j]):
                    if all(self._lj_exact(net, L, a, b, w) for a, b in cand): hit = (j, cand); break
                if hit: break
            if hit is None: return None
            out += hit[1]; i = hit[0]
        return out

    def late_joins(self, w0=0.4):
        late = self.d.C.get("copper", {}).get("late", {})
        rep = self.report.setdefault("late", {}); RES = pc.RES; r = pc.VIA_D / 2
        Ls = self._lj_layers()
        for cname, keys in late.items():
            try: net = self.d.board(cname)
            except KeyError: continue
            if net is None or net not in self.netid: continue
            nid = self.netid[net]; todo = [p for p in self.d.pads if p["net"] == net and p["key"] in keys and not p.get("drill")]
            # what counts as joined: the net's planned copper on the outer layers (the piece that holds its terminals)
            seedpads = [p for g in self.d.terminals(net) for p in g["pads"]]
            tree = {}
            for L in self.outer:
                sp = [self.d.pad_poly(p, L) for p in seedpads if L in p["shapes"]]
                m = self.cu[L] == nid
                if sp: tree[L] = self.component(net, L, self.raster(unary_union(sp)) & m) if m.any() else np.zeros((self.H, self.W), bool)
                else:      # the copy on the other side: pieces stitched by a via of the net
                    lab, _ = ndimage.label(m); ids = {lab[int((v["y"] - self.y0) / RES), int((v["x"] - self.x0) / RES)] for v in self.vias if v["net"] == net} - {0}
                    tree[L] = np.isin(lab, list(ids)) if ids else np.zeros((self.H, self.W), bool)
            extra = {L: np.zeros((self.H, self.W), bool) for L in Ls}      # tracks this step drew
            if not any(t.any() for t in tree.values()): rep[net] = ["no planned copper: " + ", ".join(sorted(keys))]; continue
            def dist(p):
                tc = np.argwhere(tree[self.outer[0]] | tree[self.outer[1]])[::7]
                return float(np.min(np.abs(tc - np.array([(p["y"] - self.y0) / RES, (p["x"] - self.x0) / RES])).sum(-1)))
            out = []; front = {L: self._lj_front(net, L) for L in self.outer}
            for p in sorted(todo, key=dist):
                L0 = next((L for L in self.outer if L in p["shapes"]), None)
                if L0 is None: continue
                pg = self.d.pad_poly(p, L0); padm = self.raster(pg)
                if (ndimage.binary_dilation(padm) & (tree[L0] | extra[L0])).any() and pg.buffer(0.02).intersects(self.zones.get((net, L0), {}).get("geom", Polygon()).buffer(-0.1)):
                    out.append(p["key"] + " (in the pour)"); continue
                for w, force in dict.fromkeys(((w0, False), (min(w0, 0.25), False), (min(w0, 0.2), False), (min(w0, 0.2), True))):
                    ex = self._lj_exit(net, L0, p, w, force)
                    if force and not ex: continue
                    if ex: startxy = ex[1]; start2 = self.disk(startxy[0], startxy[1], RES * 0.8)
                    else: start2 = ndimage.binary_erosion(padm) if ndimage.binary_erosion(padm).any() else padm
                    # window
                    goal2 = {L: (tree.get(L, np.zeros((self.H, self.W), bool)) if L in self.outer else np.zeros((self.H, self.W), bool)) | extra[L] for L in Ls}
                    gall = np.zeros((self.H, self.W), bool)
                    for L in Ls: gall |= goal2[L]
                    si, sj = np.argwhere(start2).mean(0); gc = np.argwhere(gall); k = np.argmin(np.abs(gc - [si, sj]).sum(-1)); gi, gj = gc[k]
                    straight = math.hypot(gi - si, gj - sj) * RES; mg = int((6 + straight * 0.5) / RES)
                    i0, i1 = int(max(0, min(si, gi) - mg)), int(min(self.H, max(si, gi) + mg)); j0, j1 = int(max(0, min(sj, gj) - mg)), int(min(self.W, max(sj, gj) + mg))
                    sl = (slice(i0, i1), slice(j0, j1))
                    near = ndimage.binary_dilation(start2 | padm, iterations=int(pc.NEAR_TERM_MM / RES))[sl]
                    cost = np.full((len(Ls), i1 - i0, j1 - j0), np.inf); viaok = ~self.novia[sl]
                    for li, L in enumerate(Ls):
                        oth = self._lj_other(net, L)[sl]
                        room = ndimage.distance_transform_edt(~oth) * RES - self.clr
                        if L in self.outer and self.escape > 0:
                            pn = self.padnet[L][sl]; sig = (pn >= 0) & (pn != nid) & self.signal[np.maximum(pn, 0)]
                            rs = ndimage.distance_transform_edt(~sig) * RES - self.clr - self.escape
                            room = np.where(near | ndimage.binary_dilation(goal2[L][sl], iterations=int(pc.NEAR_TERM_MM / RES)), room, np.minimum(room, rs))
                        lc = self._lj_cost[L]
                        cost[li] = np.where(room >= w / 2 + 0.05, lc * (np.where(front[L][sl], FRONT_COST, 1.0) if L in front else 1.0), np.inf)
                        own = goal2[L][sl] | (start2[sl] if L == L0 else False)
                        cost[li][own] = np.minimum(cost[li][own], lc)
                        viaok &= (room >= r + pc.RAST_MM) | (goal2[L][sl] & (ndimage.distance_transform_edt(~oth) * RES - self.clr >= r + pc.RAST_MM))
                    gapf = lambda d: pc.PAD_HOLE_GAP if d >= 0.5 else pc.HOLE_GAP
                    for a, b, d in [(v["x"], v["y"], pc.VIA_DRILL) for v in self.vias] + self.drilled:
                        if not (self.x0 + j0 * RES - 2 < a < self.x0 + j1 * RES + 2 and self.y0 + i0 * RES - 2 < b < self.y0 + i1 * RES + 2): continue
                        viaok &= ~self.disk(a, b, max(pc.VIA_PITCH, (d + pc.VIA_DRILL) / 2 + gapf(d)) + RES)[sl]
                    st = np.zeros(cost.shape, bool); st[Ls.index(L0)] = start2[sl]
                    gl = np.stack([goal2[L][sl] for L in Ls])
                    gl &= ~ndimage.binary_dilation(st, iterations=2)
                    pth = _dijk3(cost, viaok, st, gl)
                    if os.environ.get("LJ_DEBUG"):
                        lab = [ndimage.label(np.isfinite(c))[0] for c in cost]
                        print("LJ", p["key"], "w", w, "exit", bool(ex), "start finite", [int((np.isfinite(cost[li]) & st[li]).sum()) for li in range(len(Ls))],
                              "viaok within 2 mm", int((viaok & ndimage.binary_dilation(st.any(0), iterations=20)).sum()),
                              "reach cells per layer", [int((lab[li] == l0).sum()) if (l0 := int(np.max(lab[li][st[li]])) if st[li].any() else 0) else 0 for li in range(len(Ls))],
                              "goal cells", [int(g.sum()) for g in gl], "viaok&goal", int((viaok & gl.any(0)).sum()))
                    if pth is None: why = " (no path: boxed in by the parts beside it, left to the router)"; continue
                    plen = sum(math.hypot(a[1] - b[1], a[2] - b[2]) for a, b in zip(pth, pth[1:])) * RES
                    if plen > WIND * straight + 6.0: why = f" (path winds, {plen:.0f} mm for {straight:.0f} mm: left to the router)"; break
                    # split by layer; vias where the layer changes
                    runs = []; cur = [pth[0]]
                    for q in pth[1:]:
                        if q[0] != cur[-1][0]: runs.append(cur); cur = [q]
                        else: cur.append(q)
                    runs.append(cur)
                    segs = []; vias = []; ok = True
                    for k, run in enumerate(runs):
                        L = Ls[run[0][0]]; pts = [(i0 + i, j0 + j) for _, i, j in run]
                        if k > 0: vias.append(self.xy(*pts[0]))
                        if len(pts) > 1:
                            sg = self._lj_segments(net, L, pts, w)
                            if sg is None: ok = False; break
                            # past the first via the pins' spacing no longer sets the width: as wide as fits, up to w0
                            for a, b in sg:
                                ww = next((x for x in (max(w0, 0.5), w0) if x > w and k > 0 and self._lj_exact(net, L, a, b, x)), w)
                                segs.append((L, a, b, ww))
                    if not ok: why = " (path fails the exact check: left to the router)"; continue
                    if ex: segs.insert(0, (L0, ex[0], ex[1], ex[2])); first = self.xy(i0 + pth[0][1], j0 + pth[0][2]); segs.insert(1, (L0, ex[1], first, ex[2]))
                    else:
                        c = pg.centroid; first = self.xy(i0 + pth[0][1], j0 + pth[0][2])
                        if math.hypot(c.x - first[0], c.y - first[1]) > 0.05: segs.insert(0, (L0, (c.x, c.y), first, min(w, self._short_side(pg))))
                    for L, a, b, ww in segs:
                        if math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-3: continue
                        self._draw_track(net, L, a, b, ww, "late_join")
                        extra[L] |= self.raster(LineString([a, b]).buffer(ww / 2, 4))
                    for x, y in vias:
                        v = dict(net=net, x=round(x, 3), y=round(y, 3), size=pc.VIA_D, drill=pc.VIA_DRILL)
                        self.vias.append(v); self.viamap[self.disk(x, y, r) & (self.viamap < 0)] = nid
                        for L in Ls: extra[L] |= self.disk(x, y, r)
                    why = f" ({plen:.1f} mm at {w} mm, {len(vias)} vias, {'+'.join(dict.fromkeys(Ls[q[0]] for q in pth))})"; break
                out.append(p["key"] + why)
            rep[net] = out

"""pcheck.py <base dump.json> [placement.json] [--json=out.json] [--quiet] [--strict] [--refs=U401,U501]
Placement check without KiCad (seconds). Rules: the board pack's place_rules.json (env PLACE_RULES); hot loops, served pins
and pin names: BOARD_CONSTRAINTS; values: BOARD_NETLIST.

FAIL lines (hard; fix before routing):
  OVERLAP    courtyards of two parts on one side overlap by more than 0.06 mm both ways, at least one part moved
             (pairs the template already had are counted as 'template overlaps', not failed)
  OFFBOARD   a moved part's courtyard leaves the board outline;  KEEPOUT: it sits in a no-footprint keep-out
  FIXED      a fixed part (rules fixed / fixed_prefix) moved
  BOTTOM     (rules top_only) a part that is not on the fixed list sits on the bottom side: every movable part goes
             on top; layout.sh place plans no copper until the line is gone
  UNPLACED   (clean start) movable parts still parked beside the board; every other check skips them, and
             layout.sh place plans no copper until the line is gone
  HOLE       a moved part's pad closer than hole_clear_mm (0.2) to a drilled pad of another part on another net:
             a tooling hole or a wire pad outside that part's courtyard
  SPACING    two pads of different nets closer than the clearance their net classes ask for (the template's .kicad_pro
             / .kicad_dru, read as KiCad reads them by tools/copper/clearance.py), copper to copper, at least one part
             moved. KiCad's DRC reports the same pair as a clearance error after layout.sh place
  EDGE       a moved part's pad on a net with its own edge_clearance rule (high-voltage classes, tools/spacing) closer
             to the board edge than that rule asks
  HOTCAP     first capacitor of a hot loop: its supply pad or its return pad more than hot_cap_mm (1.5) from the
             switch's supply / return pads (pad edge to pad edge), or on the other side of the board. A switch of
             several parts (switch_pins a path, e.g. high-side FET, low-side FET, shunt): supply pad to the first
             pin (high-side drain) as above; return pad to the last pin (the shunt's ground end) only a WARN beyond
             hot_cap_ret_mm (6) when the return net is a plane net (the loop closes through the plane by vias)
  HOTVIA     (warn) the return pins of a hot loop's switch (the last part of a switch path), or the return pad of its first capacitor, have no spot
             for a through via in the pad or within 0.3 mm of it (a pad of another net on any layer is in the way,
             often a fixed back-side part). The loop then closes the long way round: about 0.2 nH per loop.
  HOTFIT     (warn) the first capacitor of a converter IC's hot loop (supply and return pins side by side on one
             package edge) is not centred on that pin pair with its pads facing the pins, or sits further out than
             the courtyards need; the line gives the move that puts it there
  FIXBLOCK   (warn) the HOTFIT spot of a converter's first capacitor is covered by a fixed part (a test point, a
             hole): move or turn the converter so that edge is free, or ask the owner whether the fixed part may move
  FAR        a power-path part further from its partner than the rules' 'near' list allows (courtyard gaps):
             PD chip under its connector, each 5 V buck beside its connector / PD chip, FETs at the inductor, shunts
WARN lines (soft; each costs routing later):
  NOVIA      a fine-pitch pin whose net leaves the chip (or a GND / 3V3 pin not tied to an exposed pad) has no free
             via spot of its own within via.search_mm of its pad: not in another part's courtyard, clear of every
             pad (via d + clearance), out of the 0.7 mm access strip of every other pin; one spot per pin
  WALLED     a fine-pitch pin (not tied to the exposed pad, not a power-pour net) cannot run a 0.2 mm track 1.0 mm
             straight out past the pads of other nets (0.15 clearance)
  FRONT      a two-pad part stands within 1 mm in front of a fine-pitch pin row and none of its pads is on the nets of
             the pins it faces (it walls them)
  DECAP      a decoupling capacitor (serves a pin, constraints 'serves', and its other pad is on a plane or
             hot-loop return net; not a filter capacitor on a net declared 'sensitive') further than serve_mm from that pin (pad edge to edge)
  SERVE      any other part that serves a pin (gate or pull resistor; flying, filter or timing capacitor) further
             than serve_other_mm (3) from it
INFO: twins (Port 2 parts at their Port 1 twin's spot + the port offset, same turn and side); 'bottom n' in the
summary counts movable parts on the bottom side (0 when the rules say top_only).
Last line: 'PLACECHECK fail <n> warn <m> | ...'. Exit 1 with --strict when any FAIL."""
import sys, os, json, math, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import plib
from plib import box_gap, box_overlap, corner_tie

NORM = {"N": (0, -1), "S": (0, 1), "W": (-1, 0), "E": (1, 0)}

def cap_uF(v):
    t = (v or "").split()[0] if v else ""
    m = re.fullmatch(r"([\d.]+)([pnuµm]?)(\d*)F?", t)
    if not m: return None
    a, u, b = m.groups(); x = float(a + ("." + b if b else ""))
    return x * {"p": 1e-6, "n": 1e-3, "u": 1, "µ": 1, "m": 1e3, "": 1e6}[u]

def pad_side(B, r, pads):
    """N/E/S/W per pin pad (team D pinmap rule), 'C' for exposed pads (area > 1 mm2 or near the centre)"""
    c = B.court(r); cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2; w, h = c[2] - c[0], c[3] - c[1]; out = {}
    area = lambda b: (b[2] - b[0]) * (b[3] - b[1])
    big = {p["num"] for p in pads if area(p["box"]) > 1.0} if len(pads) >= 5 else set()
    for i, p in enumerate(pads):
        dx, dy = (p["x"] - cx) / (w / 2), (p["y"] - cy) / (h / 2)
        if p["num"] in big or (len(pads) >= 5 and max(abs(dx), abs(dy)) < 0.2): out[i] = "C"
        elif corner_tie(p, dx, dy): out[i] = corner_tie(p, dx, dy)
        elif abs(dx) > abs(dy): out[i] = "E" if dx > 0 else "W"
        else: out[i] = "S" if dy > 0 else "N"
    return out

SUPPLY_PIN = re.compile(r"VDD|VCC|VIN|VOUT|VREG|VBAT|VSYS")

def clearances(B, dump):
    """the pair clearances of the board pack's template (tools/copper/clearance.py), None when it has no .kicad_pro"""
    if not os.environ.get("BOARD_TEMPLATE_DIR"): return None
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "copper"))
    import clearance
    return clearance.of_board(None, sorted({p["raw"] for f in B.fp.values() for p in f["pads"]}), json.load(open(dump)).get("netclass"))

def fine_chips(B, pitch, prefixes=("U",)):
    out = []
    for r in B.fp:
        if not r.startswith(tuple(prefixes)) or B.fixed(r): continue
        ps = [p for p in B.pads(r) if (p["box"][2] - p["box"][0]) * (p["box"][3] - p["box"][1]) <= 1.0]
        if len(ps) < 8: continue
        nn = []
        for i, p in enumerate(ps):
            d = min(math.hypot(p["x"] - q["x"], p["y"] - q["y"]) for j, q in enumerate(ps) if j != i)
            nn.append(d)
        if sorted(nn)[len(nn) // 2] <= pitch + 1e-6: out.append(r)
    return sorted(out)

def dist_pt_boxes(px, py, boxes):
    """distance from each grid point (arrays) to the nearest box; boxes (k,4)"""
    if len(boxes) == 0: return np.full(px.shape, 1e9)
    b = np.asarray(boxes)
    dx = np.maximum(np.maximum(b[None, :, 0] - px[:, None], px[:, None] - b[None, :, 2]), 0)
    dy = np.maximum(np.maximum(b[None, :, 1] - py[:, None], py[:, None] - b[None, :, 3]), 0)
    return np.sqrt(dx * dx + dy * dy).min(axis=1)

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    B = plib.Board(a[0], constraints=os.environ.get("BOARD_CONSTRAINTS"), netlist=os.environ.get("BOARD_NETLIST"))
    if len(a) > 1 and os.path.exists(a[1]): B.set(json.load(open(a[1])))
    R = B.rules; con = B.con
    fails, warns, info = [], [], []
    parts = {}
    def F(k, s, ps=()): fails.append((k, s)); parts[len(fails) - 1, "f"] = list(ps)
    def W(k, s, ps=()): warns.append((k, s)); parts[len(warns) - 1, "w"] = list(ps)
    # ---- legality
    tmpl = 0
    U = set(B.unplaced())          # parked beside the board (clean start): one FAIL line, and no other check on them
    if U:
        ul = sorted(U, key=lambda r: (re.match(r"[A-Z]+", r).group(), int(re.search(r"\d+", r).group())))
        F("UNPLACED", "%d parts still beside the board: %s%s" % (len(U), " ".join(ul[:40]), " ..." if len(U) > 40 else ""), ())
    bottom = sorted(r for r in B.fp if B.side(r) == "B" and not B.fixed(r))
    if R.get("top_only") and bottom:
        F("BOTTOM", "%d movable parts on the bottom side (top side only): %s%s" % (len(bottom), " ".join(bottom[:40]), " ..." if len(bottom) > 40 else ""), tuple(bottom))
    for x, y, ox, oy in B.overlaps(only_moved=False):
        if x in U and y in U: continue
        if x in B.moved or y in B.moved: F("OVERLAP", "%s %s by %.2f x %.2f mm" % (x, y, ox, oy), (x, y))
        else: tmpl += 1
    for r in sorted(B.moved):
        if B.fixed(r): F("FIXED", "%s moved (fixed part)" % r, (r,))
        if r in U: continue
        if B.off_board(r): F("OFFBOARD", "%s courtyard %s" % (r, [round(v, 2) for v in B.court(r)]), (r,))
        for k in B.keepout_hits(r): F("KEEPOUT", "%s in %s" % (r, k), (r,))
    # ---- drilled pads of other parts (tooling holes and wire pads can sit outside their part's courtyard)
    hc = R.get("hole_clear_mm", 0.2)
    TH = [q for r2 in B.fp for q in B.pads(r2) if q["th"]]
    for r in sorted(B.moved):
        if r in U or B.fixed(r): continue
        for p in B.pads(r):
            for q in TH:
                if q["ref"] == r or (q["net"] and q["net"] == p["net"]): continue
                g = box_gap(p["box"], q["box"])
                if g < hc:
                    F("HOLE", "%s pad %s is %.2f mm from the drilled pad %s%s (%s): under %.2f mm" % (r, p["num"], max(g, 0.0), q["ref"], "." + q["num"] if q["num"] else " (hole)", q["net"].split("/")[-1] or "no net", hc), (r,))
                    break
            else: continue
            break
    # ---- spacing by net class, pad to pad
    C = clearances(B, a[0])
    if C:
        PP = {}
        def pads_of(r):
            if r not in PP: PP[r] = list(zip(B.pads(r), B.pad_polys(r)))
            return PP[r]
        rs = sorted(r for r in B.fp if r not in U and B.fp[r]["pads"]); box = {}
        for r in rs:
            bs = [p["box"] for p in B.pads(r)]; box[r] = [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)]
        for i, x in enumerate(rs):
            for y in rs[i + 1:]:
                if (x not in B.moved and y not in B.moved) or box_gap(box[x], box[y]) >= C.max: continue
                worst = None
                for p, pg in pads_of(x):
                    for q, qg in pads_of(y):
                        if p["net"] == q["net"]: continue
                        ls = set(p["layers"]) & set(q["layers"])
                        if not ls or box_gap(p["box"], q["box"]) >= C.clr(p["raw"], q["raw"], True, True) - 1e-3: continue
                        for l in ls:            # per layer: a high-voltage board asks less on the inner layers
                            need = C.clr(p["raw"], q["raw"], True, True, l)
                            g = pg[l].distance(qg[l]) if l in pg and l in qg else box_gap(p["box"], q["box"])
                            if g < need - 1e-3 and (worst is None or g - need < worst[0] - worst[1]): worst = (g, need, p, q)
                if worst:
                    g, need, p, q = worst; nm = lambda t: "%s.%s (%s)" % (t["ref"], t["num"], t["net"].split("/")[-1] or "no net")
                    F("SPACING", "%s to %s: %.2f mm between pads, their net classes ask for %.2f" % (nm(p), nm(q), g, need), (x, y))
        # pads of a net with its own edge_clearance rule (a high-voltage class) to the board edge
        P = B.outline_poly()
        if P:
            Pb = P.boundary
            for r in rs:
                if r not in B.moved: continue
                worst = None
                for p, pg in pads_of(r):
                    for l, g0 in pg.items():
                        need = C.edge(p["raw"], True, l)
                        if need is None: continue
                        g = g0.distance(Pb) if P.contains(g0.centroid) else 0.0
                        if g < need - 1e-3 and (worst is None or g - need < worst[0] - worst[1]): worst = (g, need, p)
                if worst:
                    g, need, p = worst
                    F("EDGE", "%s.%s (%s): %.2f mm from the board edge, its net's edge rule asks for %.2f" % (p["ref"], p["num"], p["net"].split("/")[-1], g, need), (r,))
    # ---- hot loops: first capacitor pad to pad
    lim = R.get("hot_cap_mm", 1.5); lim_ret = R.get("hot_cap_ret_mm", 6.0)
    planes_hc = set(R.get("plane_nets", [n for n in os.environ.get("LAYOUT_SOFTNETS", "GND").split(",") if n]))
    for name, hl in sorted(con.get("hot_loops", {}).items()):
        cap = hl["caps"][0]; sup, ret = plib.norm_net(hl["supply"]), plib.norm_net(hl["ret"])
        sw = hl["switch_pins"]; swr = sw[0].split(".")[0]; rr = sw[-1].split(".")[0]      # rr: the part the loop leaves the switch path by
        if cap not in B.fp or swr not in B.fp or rr not in B.fp or cap in U or swr in U or rr in U: continue
        cp = B.pads(cap)
        s_pads = [p for p in B.pads(swr) if p["num"] in B.pin_pads(sw[0])]; r_pads = [p for p in B.pads(rr) if p["num"] in B.pin_pads(sw[-1])]
        c_s = [p for p in cp if p["net"] == sup]; c_r = [p for p in cp if p["net"] == ret]
        if not (s_pads and r_pads and c_s and c_r): info.append("hot loop %s: pads not found" % name); continue
        ds = min(box_gap(p["box"], q["box"]) for p in c_s for q in s_pads); dr = min(box_gap(p["box"], q["box"]) for p in c_r for q in r_pads)
        if rr != swr and ret.split("/")[-1] in planes_hc:
            # a switch of several parts (discrete half bridge: high-side drain ... shunt to ground): the supply pad sits at the
            # high-side drain (hot_cap_mm); the return closes through the plane right under the parts, by vias at the
            # capacitor and at the last part's return pad, so that side only warns beyond hot_cap_ret_mm
            line = "%s %s: supply %.2f mm from %s (limit %.1f), return %.2f mm from %s (plane return, warn over %.1f)" % (name, cap, ds, sw[0], lim, dr, sw[-1], lim_ret)
            if B.side(cap) != B.side(swr): F("HOTCAP", line + ", other side of the board", (cap, swr))
            elif ds > lim: F("HOTCAP", line, (cap, swr))
            elif dr > lim_ret: W("HOTCAP", line, (cap, rr))
            else: info.append("hot " + line)
            continue
        line = "%s %s: supply %.2f mm, return %.2f mm (limit %.1f)" % (name, cap, ds, dr, lim)
        if B.side(cap) != B.side(swr): F("HOTCAP", line + ", other side of the board", (cap, swr))
        elif ds > lim or dr > lim: F("HOTCAP", line, (cap, swr))
        else: info.append("hot " + line)
    # ---- hot loops: where the first capacitor of a converter IC's loop sits best. Measured on a bench board (5 V
    # bucks, 2026-12-10): loop totals 0.88 and 0.74 nH with one capacitor pad level with its pin; 0.76 and 0.68 nH with
    # the capacitor centred on the supply / return pin pair, courtyards touching. Centred but 0.12 mm out: 0.83 nH.
    # On a second board, already centred, 0.09 mm closer changed nothing (+0.03 nH): centring is the rule, the last
    # tenth of a millimetre is not.
    # Only for a switch whose supply and return pins are neighbours on one package edge (not the FET loops: centring
    # the capacitor on a FET measured worse).
    fit_tol = R.get("hot_fit_mm", 0.15)
    for name, hl in sorted(con.get("hot_loops", {}).items()):
        cap = hl["caps"][0]; sup, ret = plib.norm_net(hl["supply"]), plib.norm_net(hl["ret"])
        sw = hl["switch_pins"]; swr = sw[0].split(".")[0]
        if cap not in B.fp or swr not in B.fp or cap in U or swr in U or B.fixed(cap) or B.side(cap) != B.side(swr): continue
        if sw[-1].split(".")[0] != swr or all(re.fullmatch(r"[DS]\d*", t.split(".", 1)[1]) for t in sw): continue     # FET switches and switches of several parts: no centring rule
        sp = B.pads(swr); s_pads = [p for p in sp if p["num"] in B.pin_pads(sw[0])]; r_pads = [p for p in sp if p["num"] in B.pin_pads(sw[1])]
        if not (s_pads and r_pads): continue
        d, s, r = min(((math.hypot(p["x"] - q["x"], p["y"] - q["y"]), p, q) for p in s_pads for q in r_pads), key=lambda t: t[0])
        if d > 1.2 or d < 0.05: continue
        ax, ay = (r["x"] - s["x"]) / d, (r["y"] - s["y"]) / d; mx, my = (s["x"] + r["x"]) / 2, (s["y"] + r["y"]) / 2
        if abs(ax) > 0.01 and abs(ay) > 0.01: continue                      # pins on a diagonal: no rule
        T = B.court(swr); tcx, tcy = (T[0] + T[2]) / 2, (T[1] + T[3]) / 2
        nx, ny = (0.0, 1.0 if my > tcy else -1.0) if abs(ax) > abs(ay) else (1.0 if mx > tcx else -1.0, 0.0)
        keep = list(B.P[cap]); best = None
        def mids():
            cp = B.pads(cap); cs = [p for p in cp if p["net"] == sup]; cr = [p for p in cp if p["net"] == ret]
            if not (cs and cr): return None
            sx, sy = sum(p["x"] for p in cs) / len(cs), sum(p["y"] for p in cs) / len(cs); rx, ry = sum(p["x"] for p in cr) / len(cr), sum(p["y"] for p in cr) / len(cr)
            return sx, sy, rx, ry
        now = mids()
        if now is None: continue
        for q in (0, 90, 180, 270):
            B.P[cap] = [0.0, 0.0, q, keep[3]]; m = mids(); c = B.court(cap)
            L = math.hypot(m[2] - m[0], m[3] - m[1]) or 1.0; dot = ((m[2] - m[0]) * ax + (m[3] - m[1]) * ay) / L
            pmx, pmy = (m[0] + m[2]) / 2, (m[1] + m[3]) / 2
            if nx > 0: ox, oy = T[2] + 0.01 - c[0], my - pmy
            elif nx < 0: ox, oy = T[0] - 0.01 - c[2], my - pmy
            elif ny > 0: ox, oy = mx - pmx, T[3] + 0.01 - c[1]
            else: ox, oy = mx - pmx, T[1] - 0.01 - c[3]
            if best is None or dot > best[0] + 1e-6: best = (dot, q, ox, oy, ox + pmx, oy + pmy)
        _, q, ox, oy, imx, imy = best
        B.P[cap] = [ox, oy, q, keep[3]]; cb = B.court(cap)
        inway = sorted(r2 for r2 in B.fp if r2 not in (cap, swr) and r2 not in U and B.side(r2) == keep[3]
                       and min(box_overlap(cb, B.court(r2))) > 0.06)
        B.P[cap] = keep
        fixed_inway = [r2 for r2 in inway if B.fixed(r2)]
        if fixed_inway:
            W("FIXBLOCK", "%s: the best spot of %s (%s %.2f %.2f r%d) is covered by fixed part%s %s. Move %s or turn it so that "
              "edge is free; if it cannot, ask the owner whether %s may move (eighth bench board: TP113 here cost about 0.25 nH)"
              % (name, cap, cap, ox, oy, q, "s" if len(fixed_inway) > 1 else "", ", ".join(fixed_inway), swr, ", ".join(fixed_inway)), (swr,) + tuple(fixed_inway))
        cmx, cmy = (now[0] + now[2]) / 2, (now[1] + now[3]) / 2
        Ln = math.hypot(now[2] - now[0], now[3] - now[1]) or 1.0
        turned = ((now[2] - now[0]) * ax + (now[3] - now[1]) * ay) / Ln > 0.9
        off = abs((cmx - mx) * ax + (cmy - my) * ay); out = (cmx - imx) * nx + (cmy - imy) * ny
        if turned and off <= fit_tol and out <= 2 * fit_tol: info.append("hot fit %s %s: %.2f mm off the pin pair's centre, %.2f mm out" % (name, cap, off, out)); continue
        what = ("%.2f mm off the centre of %s's %s / %s pin pair, %.2f mm further out than the courtyards need" % (off, swr, sw[0].split(".")[1], sw[1].split(".")[1], max(out, 0.0))) if turned else "its pads do not face the %s / %s pins of %s" % (sw[0].split(".")[1], sw[1].split(".")[1], swr)
        if inway and not fixed_inway: what += "; in the way there: " + ", ".join(inway[:4])
        W("HOTFIT", "%s: %s is %s. Best spot if it is free: `%s %.2f %.2f r%d`; then solve it (layout.sh hot) and keep the move if the loop drops (bench board: 0.88 to 0.76 and 0.74 to 0.68 nH)" % (name, cap, what, cap, ox, oy, q), (cap,))
    # ---- hot loops: a via site for the return pins. The loop closes through the plane under the parts: on the
    # bench boards a switch whose return pins stood over a back-side pad of another net (no via possible) solved
    # 0.2 nH higher per loop than the same block 1.4 mm away with vias in those pins.
    hv = R.get("via", {}); hvr = hv.get("d", 0.45) / 2; hvc = hv.get("clr", 0.15)
    ALLP = [q for r2 in B.fp if r2 not in U for q in B.pads(r2)]
    def via_sites(pads, net, reach=0.3):
        n = 0
        for p in pads:
            b = p["box"]; gx = np.arange(b[0] - reach, b[2] + reach + 1e-9, 0.05); gy = np.arange(b[1] - reach, b[3] + reach + 1e-9, 0.05)
            X, Y = np.meshgrid(gx, gy); X = X.ravel(); Y = Y.ravel()
            foreign = [q["box"] for q in ALLP if q["net"] != net and abs(q["x"] - p["x"]) < 6 and abs(q["y"] - p["y"]) < 6]
            n += int((dist_pt_boxes(X, Y, foreign) >= hvr + hvc).sum())
        return n
    for name, hl in sorted(con.get("hot_loops", {}).items()):
        cap = hl["caps"][0]; ret = plib.norm_net(hl["ret"]); sw = hl["switch_pins"]; swr = sw[-1].split(".")[0]     # the part whose return pins close the loop
        if cap not in B.fp or swr not in B.fp or cap in U or swr in U: continue
        r_pads = [p for p in B.pads(swr) if p["num"] in B.pin_pads(sw[-1])]; c_r = [p for p in B.pads(cap) if p["net"] == ret]
        if r_pads and via_sites(r_pads, r_pads[0]["net"]) == 0:
            blk = sorted({q["ref"] + "." + q["num"] for q in ALLP if q["ref"] != swr and q["net"] != r_pads[0]["net"] and any(box_gap(q["box"], p["box"]) < hvr + hvc for p in r_pads)})
            W("HOTVIA", "%s: no via fits in or beside the return pins of %s (%s); in the way: %s. Move the block until one fits" % (name, swr, sw[-1].split(".")[1], ", ".join(blk[:4]) or "pads of other nets"), (swr,))
        if c_r and via_sites(c_r, ret) == 0:
            W("HOTVIA", "%s: no via fits in or beside the return pad of %s" % (name, cap), (cap,))
    # ---- power parts near their partners
    nears = []
    for n in R.get("near", []):
        if n["a"] not in B.fp or n["a"] in U or not [b for b in n["b"] if b in B.fp and b not in U]: continue
        g = min((box_gap(B.court(n["a"]), B.court(b)), b) for b in n["b"] if b in B.fp and b not in U)
        nears.append(dict(a=n["a"], b=g[1], gap=round(g[0], 2), max=n["max"], ok=g[0] <= n["max"]))
        if g[0] > n["max"]: F("FAR", "%s %.1f mm from %s (max %.1f): %s" % (n["a"], g[0], g[1], n["max"], n["why"]), (n["a"], g[1]))
    # ---- decoupling distances
    sm = R.get("serve_mm", [[1.0, 2.0], [10.0, 4.0], [1e9, 10.0]]); waive = R.get("waive_serves", {}); serve_other = R.get("serve_other_mm", 3.0)
    decap_ret = {plib.norm_net(n) for n in R.get("plane_nets", [n for n in os.environ.get("LAYOUT_SOFTNETS", "GND").split(",") if n])} | {plib.norm_net(h["ret"]) for h in con.get("hot_loops", {}).values()}
    comps = B.net.get("comps", {})
    sensitive = {plib.norm_net(k) for k, v in con.get("nets", {}).items() if v.get("kind") == "sensitive"}
    for cap, pin in sorted(con.get("serves", {}).items()):
        if cap not in B.fp or cap in waive or cap in U: continue
        r = pin.split(".")[0]
        if r not in B.fp or r in U: continue
        tp = [p for p in B.pads(r) if p["num"] in B.pin_pads(pin)]
        if not tp: continue
        cp = [p for p in B.pads(cap) if p["net"] == tp[0]["net"]]
        if not cp: continue
        d = min(box_gap(p["box"], q["box"]) for p in cp for q in tp)
        # decoupling: a capacitor from the served pin's net to a plane / return net. Any other served part (a gate or
        # pull resistor, a flying, filter or timing capacitor) is checked against serve_other_mm as SERVE
        lib = comps.get(cap, {}).get("lib", ""); is_cap = bool(re.search(r":C(P)?(_[A-Za-z]+)*$", lib)) if lib else cap_uF(B.value(cap)) is not None
        others = {p["net"] for p in B.pads(cap)} - {tp[0]["net"]}
        # a capacitor on a net the constraints call sensitive is a filter, unless the pin is a supply pin (ADC_AVDD)
        filt = tp[0]["net"] in sensitive and not SUPPLY_PIN.search(pin.split(".", 1)[1] + " " + tp[0]["net"].split("/")[-1])
        if is_cap and others and others <= decap_ret and not filt:
            uf = cap_uF(comps.get(cap, {}).get("value") or B.value(cap)) or 0.1
            L = next(m for u, m in sm if uf <= u)
            if d > L: W("DECAP", "%s (%s) %.1f mm from %s (max %.0f)" % (cap, comps.get(cap, {}).get("value", "?"), d, pin, L), (cap,))
        elif d > serve_other:
            W("SERVE", "%s (%s) %.1f mm from %s (max %.0f; not a decoupling capacitor: a part that serves the pin)" % (cap, comps.get(cap, {}).get("value", "?"), d, pin, serve_other), (cap,))
    # ---- fine-pitch pins: walled, front parts, via spots
    via = R.get("via", {}); vr = via.get("d", 0.45) / 2; vc = via.get("clr", 0.15); srch = via.get("search_mm", 1.6)
    plane = set(R.get("plane_nets", [n for n in os.environ.get("LAYOUT_SOFTNETS", "GND").split(",") if n])); pournets = set(R.get("pour_nets", []))
    powernets = {plib.norm_net(k) for k, v in con.get("nets", {}).items() if v.get("kind") == "power"} - plane
    nets = B.nets(); allpads = [p for r in B.fp for p in B.pads(r)]
    courts = {r: B.court(r) for r in B.fp}
    chips = B.refs(opt["refs"]) if opt.get("refs") else fine_chips(B, R.get("fine_pitch_mm", 0.65), R.get("fine_pitch_prefix", ["U"]))
    vias_ok = vias_need = 0
    for chip in chips:
        if chip in U: continue
        cps = B.pads(chip); sides = pad_side(B, chip, cps); lay = B.layer(chip); cc = courts[chip]
        ep_nets = {p["net"] for i, p in enumerate(cps) if sides[i] == "C" and p["net"]}
        near = [p for p in allpads if p["ref"] != chip and box_gap(p["box"], cc) < srch + 1.5]
        near_parts = [r for r in B.fp if r != chip and box_gap(courts[r], cc) < srch + 1.5]
        strips = []      # access strip of every pin: pad width x 0.7 mm outward
        for i, p in enumerate(cps):
            s = sides[i]
            if s == "C" or not p["net"]: continue
            b = p["box"]; nx, ny = NORM[s]
            strips.append((p["net"], [b[0] if nx == 0 else (b[2] if nx > 0 else b[0] - 0.7), b[1] if ny == 0 else (b[3] if ny > 0 else b[1] - 0.7),
                                      b[2] if nx == 0 else (b[2] + 0.7 if nx > 0 else b[0]), b[3] if ny == 0 else (b[3] + 0.7 if ny > 0 else b[1])]))
        # FRONT: two-pad parts in the 1 mm band in front of each row
        for s in "NESW":
            row = [p for i, p in enumerate(cps) if sides[i] == s]
            if not row: continue
            nx, ny = NORM[s]; xs0 = min(p["box"][0] for p in row); xs1 = max(p["box"][2] for p in row)
            ys0 = min(p["box"][1] for p in row); ys1 = max(p["box"][3] for p in row)
            if ny: band = [xs0, ys1, xs1, ys1 + 1.0] if ny > 0 else [xs0, ys0 - 1.0, xs1, ys0]
            else: band = [xs1, ys0, xs1 + 1.0, ys1] if nx > 0 else [xs0 - 1.0, ys0, xs0, ys1]
            for r in near_parts:
                if len(B.fp[r]["pads"]) != 2 or B.side(r) != B.side(chip): continue
                c = courts[r]; ox, oy = box_overlap(c, band)
                if ox <= 0.05 or oy <= 0.05: continue
                faced = [p for p in row if (min(p["box"][2], c[2]) - max(p["box"][0], c[0]) > -0.05 if ny else min(p["box"][3], c[3]) - max(p["box"][1], c[1]) > -0.05)]
                fn = {p["net"] for p in faced if p["net"] and not p["net"].startswith("unconnected-")}; mine = {p["net"] for p in B.pads(r)}
                sig = [p for p in faced if p["net"] in fn and p["net"] not in plane]
                if sig and not (fn & mine):
                    W("FRONT", "%s side %s: %s faces pins %s (%s)" % (chip, s, r, ",".join(p["num"] for p in faced),
                                                                   ",".join(sorted(n.split("/")[-1] for n in fn))), (r,))
        # WALLED + NOVIA
        cand = {}
        for i, p in enumerate(cps):
            s = sides[i]; net = p["net"]
            if s == "C" or not net or net.startswith("unconnected-"): continue
            b = p["box"]; nx, ny = NORM[s]
            hw = 0.25
            if ny: st = [p["x"] - hw, b[3], p["x"] + hw, b[3] + 1.0] if ny > 0 else [p["x"] - hw, b[1] - 1.0, p["x"] + hw, b[1]]
            else: st = [b[2], p["y"] - hw, b[2] + 1.0, p["y"] + hw] if nx > 0 else [b[0] - 1.0, p["y"] - hw, b[0], p["y"] + hw]
            blk = [q["ref"] + "." + q["num"] for q in near if q["net"] != net and lay in q["layers"] and min(box_overlap(q["box"], st)) > 0]
            if net in ep_nets or net in pournets or net in powernets: continue
            if blk: W("WALLED", "%s.%s (%s) side %s by %s" % (chip, p["num"], net.split("/")[-1], s, ",".join(sorted(set(blk))[:4])), sorted({x.split(".")[0] for x in blk}))
            if net in ep_nets or net in pournets or net in powernets: continue
            far = max((math.hypot(q["x"] - p["x"], q["y"] - p["y"]) for q in nets.get(net, []) if q["ref"] != chip), default=0)
            if net not in plane and far <= 3.0: continue
            vias_need += 1
            # candidate via centres: beyond the pad's outer edge, within srch of the pad
            g = np.arange(-srch - 0.4, srch + 0.4 + 1e-9, 0.05)
            X, Y = np.meshgrid(p["x"] + g, p["y"] + g); X = X.ravel(); Y = Y.ravel()
            out_c = (X - p["x"]) * nx + (Y - p["y"]) * ny
            edge = (b[2] - p["x"]) if nx > 0 else (p["x"] - b[0]) if nx < 0 else (b[3] - p["y"]) if ny > 0 else (p["y"] - b[1])
            m = (out_c >= edge + vr * 0.5) & (dist_pt_boxes(X, Y, [p["box"]]) <= srch)
            X, Y = X[m], Y[m]
            if len(X):
                foreign = [q["box"] for q in near if q["net"] != net] + [q["box"] for j, q in enumerate(cps) if j != i and sides[j] != "C" and q["net"] != net]
                own = [q["box"] for q in near if q["net"] == net] + [q["box"] for j, q in enumerate(cps) if q["net"] == net]
                ok = (dist_pt_boxes(X, Y, foreign) >= vr + vc) & (dist_pt_boxes(X, Y, own) >= vr + 0.05)
                ok &= dist_pt_boxes(X, Y, [c for c in [courts[r] for r in near_parts if B.side(r) == B.side(chip)]]) > 0.0
                ok &= dist_pt_boxes(X, Y, [sb for n2, sb in strips if n2 != net]) >= vr
                X, Y = X[ok], Y[ok]
            d = np.hypot(X - p["x"], Y - p["y"]) if len(X) else np.array([])
            o = np.argsort(d); cand[(chip, p["num"], net)] = list(zip(X[o], Y[o]))
        taken = []
        for k in sorted(cand, key=lambda k: len(cand[k])):
            spot = next(((x, y) for x, y in cand[k] if all(math.hypot(x - tx, y - ty) >= 2 * vr + vc for tx, ty in taken)), None)
            if spot is None: W("NOVIA", "%s.%s (%s): no free via spot within %.1f mm" % (k[0], k[1], k[2].split("/")[-1], srch), (k[0],))
            else: taken.append(spot); vias_ok += 1
    # ---- info: twins, bottom side
    tw = R.get("twin"); ntw = npair = 0
    if tw:
        off = tw.get("offset", [0, 0])
        for r in B.fp:
            m = re.match(r"([A-Z]+)(\d)(\d*)$", r)
            if not m or m.group(2) != str(tw["from"]) or B.fixed(r) or r in U: continue
            t = m.group(1) + str(tw["to"]) + m.group(3)
            if t not in B.fp: continue
            npair += 1; P1, P2 = B.P[r], B.P[t]
            if abs(P2[0] - P1[0] - off[0]) < 0.02 and abs(P2[1] - P1[1] - off[1]) < 0.02 and P1[2:] == P2[2:]: ntw += 1
    cnt = collections.Counter(k for k, _ in fails + warns)
    if "--quiet" not in opt:
        for k, s in fails: print("FAIL %-8s %s" % (k, s))
        for k, s in warns: print("WARN %-8s %s" % (k, s))
        for s in info: print("info", s)
    summ = ("PLACECHECK fail %d warn %d | %s | template overlaps %d | via spots %d of %d | twins %d of %d | bottom %d | moved %d"
            % (len(fails), len(warns), " ".join("%s %d" % kv for kv in sorted(cnt.items())) or "clean", tmpl, vias_ok, vias_need, ntw, npair, len(bottom), len(B.moved)))
    print(summ)
    if opt.get("json"):
        json.dump(dict(fail=[dict(kind=k, what=s, parts=parts[i, "f"]) for i, (k, s) in enumerate(fails)],
                       warn=[dict(kind=k, what=s, parts=parts[i, "w"]) for i, (k, s) in enumerate(warns)], info=info,
                       near=nears, counts=dict(cnt), template_overlaps=tmpl, via_spots=[vias_ok, vias_need], twins=[ntw, npair],
                       bottom=bottom, moved=len(B.moved), unplaced=sorted(U), summary=summ), open(opt["json"], "w"), indent=1)
    sys.exit(1 if fails and "strict" in opt else 0)

if __name__ == "__main__":
    main()

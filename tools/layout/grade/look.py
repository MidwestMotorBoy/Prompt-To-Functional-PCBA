"""look.py render <board.kicad_pcb> <outdir> [--prev=look.json] [--title=T]
look.py render --placement <base dump.json> <placement.json> <outdir>      (placement only: parts.png)
look.py check <outdir> [findings.json] [--board=<board.kicad_pcb>]
look.py kinds                                                               (the finding kinds and what each sends the layout agent to do)

Picture review of a board: the step that catches what the scores miss (power parts scattered, blob-shaped pours,
stair steps). `render` draws the pictures a reviewer needs and writes the packet (packet.md: what to look at, the
questions, the findings format). A reviewer that did not lay the board out looks at the pictures and writes
findings.json. `check` tests every finding against the board (place inside the board, parts and nets exist and are
where the finding says, and for the kinds a machine can measure, whether the thing is there), cuts a marked crop
per finding, and writes look.json (verdict, open findings) and todo.md (what the layout agent does about each).
The grade reads look.json: an open "reject" finding fails the gate line picture_review.

Pictures (mm grid printed on every picture, same coordinates as the board file and layout.sh view):
  parts.png          parts coloured by schematic block; the power paths drawn as lines from part to part with their
                     length in mm (a long line is a power part away from its partner)
  copper_<layer>.png every copper layer: pours filled per net with their outline drawn, tracks, pads, vias
  tracks.png         signal tracks only, coloured by layer (angles, stair steps, wandering tracks, width changes)
  tracks_a.png, tracks_b.png   the same, upper and lower half of the board at higher zoom
Needs numpy, matplotlib, pillow. No KiCad."""
import sys, os, json, math, re, hashlib, collections

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get("REPO") or os.path.abspath(os.path.join(HERE, "..", "..", ".."))
COMPARE = os.environ.get("GRADE_COMPARE") or os.path.join(REPO, "tools", "battery-bank", "groundup", "compare")
CU_LAYERS = ("F.Cu", "B.Cu")   # replaced by the board's own copper layers when a board is loaded (load_board)
SCALE = 20          # px per mm for whole-board pictures
MARGIN = 2.5        # mm round the board
BUS_PARTS = 4       # a power net with this many series parts is a bus (drawn dashed: it lives on a sheet, not a chain)

# kind -> (group, what the reviewer saw, what the layout agent does). The one table the packet, todo.md and the
# skills all use.
KINDS = collections.OrderedDict([
    ("STRANDED", ("placement", "a power-path part far from the part it feeds or is fed by (long line in parts.png)",
                  "move the part against its partner in moves.txt (`beside` / `row`), then `layout.sh moves`; the whole stage moves together, not one part")),
    ("CHAIN_ORDER", ("placement", "a power path that doubles back, crosses another block or does not run connector -> switch -> stage -> pack in order",
                     "re-order the block in moves.txt so the current runs one way through it; `layout.sh moves` and look at parts.png again")),
    ("BLOCK_MIXED", ("placement", "parts of one schematic block scattered inside another block, or a block with no clear outline",
                     "pull the block's passives back round their chip (`layout.sh parts <section>` lists them); keep each block's colour in one patch")),
    ("ASYMMETRIC", ("placement", "two copies of the same circuit (the two ports) laid out differently",
                    "place the second copy with `twin` in moves.txt from the first, or mirror it; do not place the copies separately")),
    ("LOOSE_STAGE", ("placement", "a switching stage that is not tight: inductor away from its switch, hot-loop capacitor not against its FET",
                     "move the capacitor or inductor against the switch pin (`layout.sh pads REF`), then `layout.sh hot` after the copper is planned")),
    ("POUR_BLOB", ("copper", "a pour with an odd outline: fingers, tentacles, notches, a shape nobody would draw",
                   "check the plan ran with the outline step (ORTHO not 0; `ortho.py --why` says why an outline was kept); replace a planner pour that stays odd by a hand rectangle or polygon in copper.txt")),
    ("POUR_NECK", ("copper", "a pour that narrows to a thin neck or sliver on the way to a pad",
                   "widen the neck (move the part or via that pinches it) or carry the current on a hand track in copper.txt; check `connection_width` warnings in the grade")),
    ("POUR_DETOUR", ("copper", "power copper that goes the long way round, or dives to another layer and back for no reason",
                     "the placement is usually the cause: bring the two parts together; if they are close, add a direct hand pour or track in copper.txt")),
    ("PLANE_CUT", ("copper", "a ground or supply sheet cut into strips or slotted by tracks",
                   "move the tracks to another layer or bundle them (routes.txt), then `layout.sh route --keep`; the improve step re-lays tracks that cut loaded sheets")),
    ("SWITCH_BIG", ("copper", "switch-node copper larger than the pads it joins, on the far side of the board, or running under quiet parts",
                    "shrink the switch pour to the pads and the inductor pad (copper.txt), keep it on the parts' side")),
    ("ISLAND", ("copper", "a patch of copper joined to nothing useful, or a pour piece cut off from the rest",
                "remove it or give it a via; `layout.sh pieces <run> NET` lists a net's pieces")),
    ("ODD_ANGLE", ("tracks", "a track or pour edge that is not on 0, 45 or 90 degrees",
                   "re-lay the net (`layout.sh route --keep` after deleting it from the kept routes) or `layout.sh clean`; a hand track in copper.txt must end on 45/90 too")),
    ("STAIRS", ("tracks", "a stair-step run: many short jogs where one diagonal or one bend would do",
                "`layout.sh clean` first; a stair that stays is a track squeezed past pads: free the lane (move a via or part) and re-lay the net")),
    ("SQUIGGLE", ("tracks", "a track that wanders, loops back or takes a long detour",
                  "find what blocks the straight way (`layout.sh view` on the window), move it, re-lay the net with `route --keep`")),
    ("WIDTH_STEP", ("tracks", "a track that changes width along its run, or neighbours of one class at different widths",
                    "route with one signal width (EROUTE_OPTS `--w=0.15 --neck=0.15`); `route --keep` narrows older tracks")),
    ("VIA_CLUTTER", ("tracks", "more vias than the track needs, a via pair a short track apart, vias scattered in a power pour",
                     "re-lay the net on one layer; move stitching vias into rows")),
    ("BUS_MESSY", ("tracks", "signals that belong together (a bus, a pair, a Kelvin pair) taking different ways or crossing each other",
                   "route them as a bundle in routes.txt (same layer, side by side); Kelvin pairs leave the resistor together")),
    ("OTHER", ("other", "anything else a person would stop at", "say what to do in the finding's `action`")),
])
SEVERITY = ("reject", "fix", "note")     # reject: the board is not acceptable with this; fix: should be fixed; note: seen, no action needed
STATUS = ("open", "fixed", "waived", "wrong")

QUESTIONS = [
    ("P1", "parts.png", "Power paths. Follow each thick line from the connector (or the pack) through the switch, the stage and the inductor. "
     "Is every power part next to the part it feeds? Any black line much longer than the others in its path or than the same link in the other copy of the circuit, "
     "or a path that doubles back or crosses another block? Grey dashed lines are a supply bus shared by many parts and carried on a sheet: judge only whether its parts sit in a sensible order, not its length. (STRANDED, CHAIN_ORDER)"),
    ("P2", "parts.png", "Blocks. Does each colour (one schematic block) sit in one patch with its small parts round its chip? "
     "Are copies of the same circuit (Port 1, Port 2) laid out the same way, as a mirror or a shifted copy? (BLOCK_MIXED, ASYMMETRIC)"),
    ("P3", "parts.png, copper_F.png", "Switching stages. Is each inductor at its switch, each FET pair side by side, each stage's input capacitors against its FETs? (LOOSE_STAGE)"),
    ("C1", "copper_F.png, copper_B.png, inner layers", "Pour shapes. Would a person have drawn each pour outline? Look for fingers, tentacles, notches, thin necks and slivers, pieces cut off. (POUR_BLOB, POUR_NECK, ISLAND)"),
    ("C2", "copper_*.png", "Power copper. Does each power pour go straight from part to part on the parts' side? Any long way round, or a trip through another layer that a closer placement would not need? Is the switch-node copper small? (POUR_DETOUR, SWITCH_BIG)"),
    ("C3", "copper_In*.png", "Sheets. Are the ground and supply sheets whole, or cut into strips and slots by tracks? (PLANE_CUT)"),
    ("T1", "tracks_a.png, tracks_b.png", "Angles. Is every track on 0, 45 or 90 degrees? (ODD_ANGLE)"),
    ("T2", "tracks_a.png, tracks_b.png", "Stair steps and wandering. Any run of short jogs, any track that loops, backs up or takes a detour a person would not draw? (STAIRS, SQUIGGLE)"),
    ("T3", "tracks.png, tracks_a.png, tracks_b.png", "Widths, vias, bundles. Does a track change width along its run? Needless vias? Do signals that belong together run together? (WIDTH_STEP, VIA_CLUTTER, BUS_MESSY)"),
    ("O1", "all", "Overall. Would an experienced layout engineer take this for a board drawn by a careful person? Answer accept, rework or reject and say in one sentence what decides it."),
]

def opts(argv):
    a = [x for x in argv if not x.startswith("--")]
    o = dict((x[2:].split("=", 1) + [""])[:2] for x in argv if x.startswith("--"))
    return a, o

# ------------------------------------------------------------------ board model
class Model:
    """parts: ref -> dict(x, y, side, value, pads=[dict(num, net, x, y, poly, area, layers)]); segs, vias, zones; box"""
    def __init__(self):
        self.parts = {}; self.segs = []; self.vias = []; self.zones = []; self.edge = []; self.box = None; self.src = ""; self.sha = ""

def nn(n): return (n or "").lstrip("/")

def load_board(path):
    os.environ["PCB"] = path
    sys.path.insert(0, COMPARE)
    import board as B
    from sx import find, get
    global CU_LAYERS
    CU_LAYERS = tuple(B.CU_LAYERS)      # the board's layer table (tools/copper/stack.py through board.py)
    M = Model(); M.src = os.path.abspath(path); M.sha = hashlib.sha1(open(path, "rb").read()).hexdigest()
    for fp in B.FP:
        if not fp["ref"]: continue
        pads = []
        for p in fp["pads"]:
            ls = [l for l in p["layers"] if l.endswith(".Cu")]
            if not ls: continue
            w, h = p["w"], p["h"]; a = math.radians(-p["rot"]); c, s = math.cos(a), math.sin(a)
            poly = [(p["x"] + dx * c - dy * s, p["y"] + dx * s + dy * c) for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2))]
            if "*.Cu" in ls: ls = list(CU_LAYERS)
            pads.append(dict(num=p["num"], net=nn(p["net"]), x=p["x"], y=p["y"], poly=poly, area=w * h, layers=ls))
        M.parts[fp["ref"]] = dict(x=fp["x"], y=fp["y"], side=fp["layer"][0], value=fp["val"] or "", pads=pads)
    M.segs = [dict(s, net=nn(s["net"])) for s in B.SEG]
    M.vias = [dict(v, net=nn(v["net"])) for v in B.VIA]
    for z in B.ZON:
        if z["keepout"]: continue
        for L, pts in z["fills"]: M.zones.append(dict(net=nn(z["net"]), layer=L, pts=pts))
    for g in find(B.t, "gr_line"):
        if get(g, "layer")[1] == "Edge.Cuts":
            s = get(g, "start"); e = get(g, "end"); M.edge.append(((float(s[1]), float(s[2])), (float(e[1]), float(e[2]))))
    xs = [p[0] for s in M.edge for p in s]; ys = [p[1] for s in M.edge for p in s]
    if not xs:
        xs = [q[0] for f in M.parts.values() for p in f["pads"] for q in p["poly"]]; ys = [q[1] for f in M.parts.values() for p in f["pads"] for q in p["poly"]]
    M.box = [min(xs), min(ys), max(xs), max(ys)]
    return M

def load_placement(base, placement):
    sys.path.insert(0, os.path.join(HERE, "..", "place"))
    import plib
    B = plib.Board(base); B.set(json.load(open(placement)))
    M = Model(); M.src = os.path.abspath(placement); M.sha = hashlib.sha1(open(placement, "rb").read()).hexdigest()
    for r in B.fp:
        pads = []
        for p in B.pads(r):
            b = p["box"]
            pads.append(dict(num=p["num"], net=nn(p["net"]), x=p["x"], y=p["y"], poly=[(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])],
                             area=(b[2] - b[0]) * (b[3] - b[1]), layers=[l for l in p["layers"] if l.endswith(".Cu")]))
        c = B.centre(r); M.parts[r] = dict(x=c[0], y=c[1], side=B.side(r), value=B.value(r), pads=pads)
    for ring in B.outline:
        for i in range(len(ring)): M.edge.append((tuple(ring[i]), tuple(ring[(i + 1) % len(ring)])))
    M.box = list(B.box)
    return M

# ------------------------------------------------------------------ power paths (the lines in parts.png)
def value_ohms(v):
    m = re.match(r"\s*([0-9.]+)\s*(m|k|M|R|u)?", v or "")
    if not m: return None
    try: x = float(m.group(1))
    except ValueError: return None
    return x * {"m": 1e-3, "k": 1e3, "M": 1e6, "u": 1e-6}.get(m.group(2), 1.0)

def power_paths(M, con, min_a=1.0):
    """[(net, amps, [(refA, refB, (x, y), (x, y), mm)])]: for every net of min_a or more, the parts in series with its
    current (connector, inductor, fuse, transistor, shunt, a chip's big pads) joined by the shortest tree, pad to pad."""
    cur = {nn(n): v.get("current_a", 0) for n, v in con.get("nets", {}).items() if v.get("current_a", 0) >= min_a}
    out = []
    for net, amps in sorted(cur.items()):
        groups = {}
        for ref, f in M.parts.items():
            mine = [p for p in f["pads"] if p["net"] == net]
            if not mine: continue
            pre = re.match(r"[A-Z]*", ref).group(0)
            if pre in ("J", "L", "F", "Q", "SW", "K"): ok = True
            elif pre in ("R", "RS"):
                v = value_ohms(f["value"]); ok = v is not None and v <= 0.1
            elif pre in ("U", "IC"):
                areas = sorted(p["area"] for p in f["pads"]); med = areas[len(areas) // 2]
                ok = max(p["area"] for p in mine) >= 3 * med and max(p["area"] for p in mine) >= 0.3 or len(mine) >= 3
            else: ok = False
            if ok: groups[ref] = mine
        refs = sorted(groups)
        if len(refs) < 2: continue
        def gap(a, b):
            best = None
            for p in groups[a]:
                for q in groups[b]:
                    d = math.hypot(p["x"] - q["x"], p["y"] - q["y"])
                    if best is None or d < best[0]: best = (d, (p["x"], p["y"]), (q["x"], q["y"]))
            return best
        done = {refs[0]}; edges = []
        while len(done) < len(refs):
            best = None
            for a in done:
                for b in refs:
                    if b in done: continue
                    g = gap(a, b)
                    if best is None or g[0] < best[2][0]: best = (a, b, g)
            a, b, g = best; done.add(b); edges.append((a, b, g[1], g[2], round(g[0], 1)))
        out.append((net, amps, edges, len(refs) >= BUS_PARTS))
    return out

# ------------------------------------------------------------------ drawing
PAL = ["#74c0fc", "#8ce99a", "#ffd43b", "#ffa8a8", "#d0bfff", "#63e6be", "#ffc078", "#a5d8ff", "#c0eb75", "#fcc2d7", "#b197fc", "#96f2d7",
       "#e599f7", "#ffe066", "#99e9f2", "#ff8787"]
def netcol(net):
    if net == "GND": return "#ced4da"
    return PAL[int(hashlib.md5(net.encode()).hexdigest(), 16) % len(PAL)]
BLOCKPAL = ["#1c7ed6", "#e8590c", "#2f9e44", "#ae3ec9", "#f08c00", "#0c8599", "#c2255c", "#5f3dc4", "#74b816", "#495057"]

def canvas(M, win=None, scale=SCALE):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x0, y0, x1, y1 = win or (M.box[0] - MARGIN, M.box[1] - MARGIN, M.box[2] + MARGIN, M.box[3] + MARGIN)
    dpi = 100; fig = plt.figure(figsize=((x1 - x0) * scale / dpi, (y1 - y0) * scale / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(x0, x1); ax.set_ylim(y1, y0); ax.axis("off")
    for gx in range(int(math.ceil(x0 / 5) * 5), int(x1) + 1, 5):
        ax.plot([gx, gx], [y0, y1], color="#e9ecef", lw=0.6, zorder=0); ax.text(gx, y0 + 0.2, str(gx), fontsize=6, color="#868e96", ha="center", va="top", zorder=9)
    for gy in range(int(math.ceil(y0 / 5) * 5), int(y1) + 1, 5):
        ax.plot([x0, x1], [gy, gy], color="#e9ecef", lw=0.6, zorder=0); ax.text(x0 + 0.2, gy, str(gy), fontsize=6, color="#868e96", ha="left", va="center", zorder=9)
    for a, b in M.edge: ax.plot([a[0], b[0]], [a[1], b[1]], "k-", lw=1.0, zorder=8)
    return fig, ax, dict(x0=x0, y0=y0, scale=scale, w=int(round((x1 - x0) * scale)), h=int(round((y1 - y0) * scale)))

def save(fig, out, title, ax, geo):
    import matplotlib.pyplot as plt
    ax.text(geo["x0"] + 1.2, geo["y0"] + 1.0, title, fontsize=8, color="#212529", va="top", zorder=10, bbox=dict(fc="white", ec="none", alpha=0.8, pad=1))
    fig.savefig(out, dpi=100); plt.close(fig)

def lw_mm(w, scale): return max(0.5, w * scale * 72 / 100)     # line width in points for a width in mm

def body(f):
    xs = [q[0] for p in f["pads"] for q in p["poly"]]; ys = [q[1] for p in f["pads"] for q in p["poly"]]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None

def draw_parts(M, out, con, comps, title):
    from matplotlib.patches import Polygon as MP, Rectangle
    fig, ax, geo = canvas(M)
    blocks = sorted({comps[r]["block"] for r in M.parts if r in comps}) if comps else []
    def block(r):
        if r in comps: return comps[r]["block"]
        m = re.search(r"\d", r); return ("block " + m.group(0) + "xx") if m and len(re.sub(r"\D", "", r)) >= 3 else "other"
    if not blocks: blocks = sorted({block(r) for r in M.parts})
    bcol = {b: BLOCKPAL[i % len(BLOCKPAL)] for i, b in enumerate(blocks)}
    paths = power_paths(M, con)
    inpath = {r for _, _, es, _ in paths for e in es for r in e[:2]}
    for r, f in M.parts.items():
        b = body(f)
        if not b: continue
        col = bcol.get(block(r), "#adb5bd"); bottom = f["side"] == "B"
        ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc=col, ec=col, alpha=0.10 if bottom else 0.28, lw=0.8, ls="--" if bottom else "-", zorder=2))
        for p in f["pads"]: ax.add_patch(MP(p["poly"], closed=True, fc=col, ec="none", alpha=0.25 if bottom else 0.75, zorder=3))
        big = (b[2] - b[0]) * (b[3] - b[1]) > 6
        if r in inpath or big or r[0] in "UJ":
            ax.text((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, r + (" (bottom)" if bottom else ""), fontsize=6.5 if r in inpath else 5.5, ha="center", va="center",
                    weight="bold" if r in inpath else "normal", color="#212529", zorder=7)
    for net, amps, es, bus in paths:
        for a, b, pa, pb, mm in es:
            if bus:
                ax.plot([pa[0], pb[0]], [pa[1], pb[1]], "--", color="#868e96", lw=1.2, alpha=0.9, zorder=5)
                if mm >= 8: ax.text((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, "%s bus" % net.split("/")[-1], fontsize=6, color="#868e96", ha="center", va="center", zorder=6,
                                    bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.5))
                continue
            ax.plot([pa[0], pb[0]], [pa[1], pb[1]], "-", color="#212529", lw=1.0 + amps * 0.35, alpha=0.8, solid_capstyle="round", zorder=5)
            if mm >= 3:
                ax.text((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, "%s  %.0f mm" % (net.split("/")[-1].replace("_", " "), mm), fontsize=7, family="monospace", color="#c92a2a", ha="center", va="center", zorder=6,
                        bbox=dict(fc="white", ec="none", alpha=0.8, pad=0.5))
    hand = [Rectangle((0, 0), 1, 1, fc=c, alpha=0.6, label=b) for b, c in bcol.items()]
    ax.legend(handles=hand, fontsize=6, loc="lower left", framealpha=0.9, title="colour = schematic block\nblack line = power path, part to part\n(thicker = more amps)\ngrey dashed = supply bus shared by\nmany parts (carried on a sheet)", title_fontsize=6)
    save(fig, out, title + ": parts by block, power paths", ax, geo)
    return geo, paths

def draw_copper(M, out, layer, title, win=None, scale=SCALE):
    from matplotlib.patches import Polygon as MP
    fig, ax, geo = canvas(M, win, scale)
    big = []; edges = []
    for z in M.zones:
        if z["layer"] != layer or len(z["pts"]) < 3: continue
        c = netcol(z["net"])
        ax.add_patch(MP(z["pts"], closed=True, fc=c, ec="none", alpha=0.75, zorder=2))
        pts = z["pts"]; cnt = collections.Counter(); es = []
        for i in range(len(pts)):        # KiCad joins a hole to the outline by a slit drawn there and back: not a real edge
            a_ = (round(pts[i][0], 3), round(pts[i][1], 3)); b_ = (round(pts[(i + 1) % len(pts)][0], 3), round(pts[(i + 1) % len(pts)][1], 3))
            k = (a_, b_) if a_ <= b_ else (b_, a_); cnt[k] += 1; es.append(k)
        edges += [k for k in es if cnt[k] == 1]
        xs = [p[0] for p in z["pts"]]; ys = [p[1] for p in z["pts"]]
        ar = abs(sum(z["pts"][i][0] * z["pts"][(i + 1) % len(z["pts"])][1] - z["pts"][(i + 1) % len(z["pts"])][0] * z["pts"][i][1] for i in range(len(z["pts"])))) / 2
        if ar > 12: big.append((ar, sum(xs) / len(xs), sum(ys) / len(ys), z["net"]))
    from matplotlib.collections import LineCollection
    ax.add_collection(LineCollection(edges, colors="#495057", linewidths=0.6, zorder=3))
    for s in M.segs:
        if s["layer"] == layer:
            ax.plot([s["x1"], s["x2"]], [s["y1"], s["y2"]], "-", color="#c92a2a" if s["w"] < 0.4 else "#862e9c", lw=lw_mm(s["w"], geo["scale"]), solid_capstyle="round", zorder=4)
    side = layer[0] if layer in ("F.Cu", "B.Cu") else None
    for r, f in M.parts.items():
        for p in f["pads"]:
            if layer in p["layers"]: ax.add_patch(MP(p["poly"], closed=True, fc="#495057", ec="none", alpha=0.85, zorder=5))
        b = body(f)
        if b and side and f["side"] == side and ((b[2] - b[0]) * (b[3] - b[1]) > 6 or r[0] in "UJLQ"):
            ax.text((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, r, fontsize=5.5, ha="center", va="center", color="white", weight="bold", zorder=7,
                    bbox=dict(fc="#212529", ec="none", alpha=0.55, pad=0.4))
    for v in M.vias:
        ax.plot(v["x"], v["y"], "o", ms=max(1.5, v["size"] * geo["scale"] * 72 / 100 * 0.8), color="#f59f00", mec="#212529", mew=0.3, zorder=6)
    for ar, x, y, net in sorted(big, reverse=True)[:25]:
        ax.text(x, y, net.split("/")[-1], fontsize=6, color="#0b7285", ha="center", va="center", style="italic", zorder=7)
    save(fig, out, "%s: copper on %s (pours by net with outline, tracks red, wide tracks purple, vias yellow)" % (title, layer), ax, geo)
    return geo

LAYCOL = {"F.Cu": "#c92a2a", "In1.Cu": "#2f9e44", "In2.Cu": "#1971c2", "In3.Cu": "#e67700", "In4.Cu": "#9c36b5", "B.Cu": "#0b7285"}
def draw_tracks(M, out, title, win=None, scale=SCALE, maxw=0.45):
    from matplotlib.patches import Rectangle
    fig, ax, geo = canvas(M, win, scale)
    for r, f in M.parts.items():
        b = body(f)
        if b: ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc="#f1f3f5", ec="#ced4da", lw=0.4, zorder=1))
        if b and (b[2] - b[0]) * (b[3] - b[1]) > 8: ax.text((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, r, fontsize=6, color="#adb5bd", ha="center", va="center", zorder=2)
    for s in M.segs:
        if s["w"] <= maxw:
            ax.plot([s["x1"], s["x2"]], [s["y1"], s["y2"]], "-", color=LAYCOL.get(s["layer"], "#495057"), lw=lw_mm(s["w"], geo["scale"]), solid_capstyle="round", zorder=4, alpha=0.9)
    for v in M.vias: ax.plot(v["x"], v["y"], "o", ms=max(1.5, v["size"] * geo["scale"] * 72 / 100 * 0.7), mfc="white", mec="#212529", mew=0.5, zorder=5)
    import matplotlib.pyplot as plt
    used = [l for l in CU_LAYERS if any(s["layer"] == l and s["w"] <= maxw for s in M.segs)]
    ax.legend(handles=[plt.Line2D([], [], color=LAYCOL.get(l, "#495057"), lw=2, label=l) for l in used], fontsize=6, loc="lower right", framealpha=0.9, title="signal tracks, drawn at true width", title_fontsize=6)
    save(fig, out, title + ": signal tracks by layer", ax, geo)
    return geo

# ------------------------------------------------------------------ render
def pack():
    con = {}; comps = {}
    c = os.environ.get("BOARD_CONSTRAINTS") or ""; n = os.environ.get("BOARD_NETLIST") or ""   # the board pack's (env.sh)
    if c and os.path.exists(c): con = json.load(open(c))
    if n and os.path.exists(n): comps = json.load(open(n)).get("comps", {})
    return con, comps

def render(argv):
    a, o = opts(argv)
    placement = "placement" in o
    if placement: M = load_placement(a[0], a[1]); out = a[2]
    else: M = load_board(a[0]); out = a[1]
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if re.match(r"(parts|copper_.*|tracks.*|f_.*)\.png$|(look\.json|todo\.md|pics\.json|packet\.md)$", f): os.remove(os.path.join(out, f))
    title = o.get("title") or os.path.basename(os.path.dirname(M.src)) + "/" + os.path.basename(M.src)
    con, comps = pack(); pics = {}
    geo, paths = draw_parts(M, os.path.join(out, "parts.png"), con, comps, title); pics["parts.png"] = geo
    if not placement:
        for L in CU_LAYERS:
            if any(z["layer"] == L for z in M.zones) or any(s["layer"] == L for s in M.segs):
                pics["copper_%s.png" % L.split(".")[0]] = draw_copper(M, os.path.join(out, "copper_%s.png" % L.split(".")[0]), L, title)
        pics["tracks.png"] = draw_tracks(M, os.path.join(out, "tracks.png"), title)
        x0, y0, x1, y1 = M.box[0] - MARGIN, M.box[1] - MARGIN, M.box[2] + MARGIN, M.box[3] + MARGIN
        ym = (y0 + y1) / 2; ov = 3; z = max(SCALE, min(36, int(1560 / max(x1 - x0, ym + ov - y0))))
        pics["tracks_a.png"] = draw_tracks(M, os.path.join(out, "tracks_a.png"), title + " (upper half)", (x0, y0, x1, ym + ov), z)
        pics["tracks_b.png"] = draw_tracks(M, os.path.join(out, "tracks_b.png"), title + " (lower half)", (x0, ym - ov, x1, y1), z)
    json.dump(dict(board=M.src, sha1=M.sha, stage="placement" if placement else "board", box=M.box, pics=pics,
                   power_paths=[dict(net=n, amps=a_, bus=bus, edges=[dict(a=e[0], b=e[1], mm=e[4]) for e in es]) for n, a_, es, bus in paths]),
              open(os.path.join(out, "pics.json"), "w"), indent=1)
    prev = []
    if o.get("prev") and os.path.exists(o["prev"]):
        prev = [f for f in json.load(open(o["prev"])).get("findings", []) if f.get("severity") in ("reject", "fix")]
    open(os.path.join(out, "packet.md"), "w").write(packet(M, pics, placement, prev))
    print("look: %d pictures and packet.md in %s" % (len(pics), out))
    print("next: a reviewer that did not lay this board out reads packet.md, looks at every picture and writes %s/findings.json; then `look --check`" % out)

def packet(M, pics, placement, prev):
    qs = [q for q in QUESTIONS if not placement or q[0][0] in "PO"]
    L = ["# Picture review packet", "",
         "Board: `%s` (%s). Coordinates are mm, the grid printed on every picture; x grows to the right, y grows downward." % (M.src, "placement only, no copper yet" if placement else "full board"),
         "", "You are reviewing this board by eye. You did not lay it out and you do not get its scores: the scores already",
         "passed, and the point of this step is what they miss. Look at every picture below at full size before answering.",
         "Judge it as an experienced layout engineer would judge a colleague's board.", "", "## Pictures", ""]
    desc = {"parts.png": "parts coloured by schematic block; black lines are the power paths from part to part, labelled with net and length in mm (bottom-side parts dashed and pale)",
            "tracks.png": "signal tracks only, all layers, coloured by layer, at true width",
            "tracks_a.png": "signal tracks, upper half, zoomed", "tracks_b.png": "signal tracks, lower half, zoomed"}
    for p in pics: L.append("- `%s`: %s" % (p, desc.get(p, "all copper on this layer: pours filled per net with their outline, tracks, pads, vias")))
    L += ["", "## Questions (answer every one)", ""]
    have = ", ".join("`%s`" % p for p in pics)
    for q, pic, text in qs: L.append("- **%s**: %s" % (q, text))
    L += ["", "Pictures in this packet: %s. A layer with no picture has no copper." % have]
    L += ["", "## Finding kinds", "", "| Kind | What it is |", "|---|---|"]
    for k, (g, what, _) in KINDS.items():
        if not placement or g in ("placement", "other"): L.append("| %s | %s |" % (k, what))
    L += ["", "## Severity", "",
          "The owner of these boards cares most that the board works: parts in the right place, power paths short and direct. Once that holds he is much less picky. Grade to that.", "",
          "- `reject`: the placement makes a power path sprawl, so no routing can save the board. Use it only for: a power part whose black line is longer than about 20 mm, "
          "or more than three times the same link in the other copy of the circuit; a connector's switch chip that is not next to its connector; "
          "a black power line that runs through another block; a switching stage pulled apart (inductor or input capacitors away from the FETs). "
          "Copper and track findings are `reject` only when the board plainly is not finished (no routing, a power net with no copper).",
          "- `fix`: worth one more pass, the board works as it is: a pour with fingers or arms, a sheet cut by tracks, a power pour taking the long way round, "
          "a link 10 to 20 mm long that its twin does in half, a stair-step run, a wandering track, a width change, an odd angle.",
          "- `note`: seen, no action needed.", "",
          "Rules:", "",
          "- Report what you see, not what you expect. Every finding needs a place (x, y in mm read off the grid) on a named picture, and the parts or nets it is about when they are labelled.",
          "- At most 8 findings, the ones that matter most, most important first. One finding per pattern, with `count` and the clearest place; do not list every instance.",
          "- A dense board is not a finding. Tracks crossing on different layers, many vias under a chip, and small pours round pads are normal on a six-layer board.",
          "- Thin power tracks drawn purple are hand-laid joins; judge their route, not their existence.",
          "- If a picture shows nothing wrong for a question, the verdict is `ok` and there is no finding. A clean board gets no findings.", ""]
    if prev:
        L += ["## Earlier findings to check again", "", "The last review of this design found these. For each, say in `rechecked` whether it is gone (`fixed`) or still there (`open`).", ""]
        for f in prev: L.append("- `%s` %s %s at (%.0f, %.0f): %s" % (f.get("id"), f.get("severity"), f.get("kind"), f.get("x", 0), f.get("y", 0), f.get("what", "")))
        L.append("")
    L += ["## Write findings.json (in this folder)", "", "```json", json.dumps(dict(
        reviewer="<model or person>", overall="accept | rework | reject", overall_why="one sentence",
        answers={q[0]: dict(verdict="ok | minor | major", note="one sentence") for q in qs},
        findings=[dict(id="F1", question="P1", kind="STRANDED", severity="reject", picture="parts.png", x=101.0, y=88.0, refs=["U501", "J501"], nets=["VBUS"],
                       what="what you see, one or two sentences", action="what should change, one sentence", count=1)],
        rechecked={"<earlier id>": "fixed | open"}), indent=1), "```", "",
        "`overall`: `reject` if any finding is `reject`; `rework` if there are `fix` findings; `accept` otherwise.", ""]
    return "\n".join(L)

# ------------------------------------------------------------------ check
def off45(s):
    dx = abs(s["x2"] - s["x1"]); dy = abs(s["y2"] - s["y1"])
    if math.hypot(dx, dy) < 0.25: return False
    a = math.degrees(math.atan2(dy, dx)) % 45
    return min(a, 45 - a) > 3

def seen(M, f, R=4.0):
    """True / False when a machine can tell whether the finding's thing is at its place, None when it cannot; + a note."""
    x, y, k = f["x"], f["y"], f["kind"]
    near = [s for s in M.segs if min(math.hypot(s["x1"] - x, s["y1"] - y), math.hypot(s["x2"] - x, s["y2"] - y), math.hypot((s["x1"] + s["x2"]) / 2 - x, (s["y1"] + s["y2"]) / 2 - y)) <= R]
    if k == "ODD_ANGLE":
        n = sum(1 for s in near if off45(s))
        if n: return True, "%d off-45 track pieces within %.0f mm" % (n, R)
        return None, "no off-45 track within %.0f mm (a pour edge is not measured)" % R
    if k == "WIDTH_STEP":
        by = collections.defaultdict(set)
        for s in near:
            if s["w"] <= 0.45: by[s["net"]].add(round(s["w"], 3))
        two = [n for n, w in by.items() if len(w) > 1]
        allw = {w for ws in by.values() for w in ws}
        if two: return True, "net %s has %d widths here" % (two[0].split("/")[-1], len(by[two[0]]))
        if len(allw) > 1: return True, "signal widths here: %s mm" % ", ".join("%.2f" % w for w in sorted(allw))
        return False, "one signal width (%s mm) within %.0f mm" % (", ".join("%.2f" % w for w in sorted(allw)) or "no tracks", R)
    if k in ("STAIRS", "SQUIGGLE"):
        by = collections.defaultdict(list)
        for s in near:
            if s["w"] <= 0.45: by[(s["net"], s["layer"])].append(s)
        best = 0
        for ss in by.values():
            short = sum(1 for s in ss if math.hypot(s["x2"] - s["x1"], s["y2"] - s["y1"]) < 1.2)
            best = max(best, short if k == "STAIRS" else len(ss))
        if not near: return False, "no tracks within %.0f mm" % R
        if k == "STAIRS": return (True if best >= 4 else None), "most short pieces of one net on one layer here: %d" % best
        return (True if best >= 6 else None), "most pieces of one net on one layer here: %d" % best
    if k in ("STRANDED", "LOOSE_STAGE", "CHAIN_ORDER"):
        rs = [r for r in f.get("refs", []) if r in M.parts]
        if len(rs) >= 2:
            a, b = M.parts[rs[0]], M.parts[rs[1]]
            d = min((math.hypot(p["x"] - q["x"], p["y"] - q["y"]) for p in a["pads"] for q in b["pads"]), default=None)
            if d is not None: return (True if d >= 8 else None), "%s to %s: %.1f mm pad to pad" % (rs[0], rs[1], d)
        return None, ""
    if k in ("POUR_BLOB", "POUR_NECK", "POUR_DETOUR", "PLANE_CUT", "SWITCH_BIG", "ISLAND"):
        lay = None; m = re.match(r"copper_(\w+)\.png", f.get("picture", ""))
        if m: lay = m.group(1) + ".Cu"
        hit = [z for z in M.zones if (lay is None or z["layer"] == lay) and min(math.hypot(p[0] - x, p[1] - y) for p in z["pts"]) <= R]
        if not hit: return False, "no pour within %.0f mm%s" % (R, " on " + lay if lay else "")
        return None, "pours here: " + ", ".join(sorted({z["net"].split("/")[-1] for z in hit})[:5])
    return None, ""

def check(argv):
    a, o = opts(argv)
    out = a[0]; fj = a[1] if len(a) > 1 else os.path.join(out, "findings.json")
    P = json.load(open(os.path.join(out, "pics.json")))
    if not os.path.exists(fj): sys.exit("no %s: the reviewer has not written its findings yet (see %s/packet.md)" % (fj, out))
    try: F = json.load(open(fj))
    except ValueError as e: sys.exit("findings.json is not valid JSON: %s" % e)
    placement = P["stage"] == "placement"
    board = o.get("board") or P["board"]
    M = None
    if not placement and os.path.exists(board):
        M = load_board(board)
        if M.sha != P["sha1"]: print("WARNING: the board changed since the pictures were drawn; render again before trusting this review")
    errs = []; warn = []
    need = [q[0] for q in QUESTIONS if not placement or q[0][0] in "PO"]
    ans = F.get("answers", {})
    for q in need:
        if q not in ans or ans[q].get("verdict") not in ("ok", "minor", "major", "accept", "rework", "reject"): errs.append("question %s has no verdict" % q)
    if F.get("overall") not in ("accept", "rework", "reject"): errs.append("overall must be accept, rework or reject")
    x0, y0, x1, y1 = P["box"]; ids = set(); fs = F.get("findings", [])
    netnames = {s["net"].split("/")[-1] for s in M.segs} | {p["net"].split("/")[-1] for f in M.parts.values() for p in f["pads"]} if M else None
    from PIL import Image, ImageDraw
    for i, f in enumerate(fs):
        fid = f.get("id") or "F%d" % (i + 1); f["id"] = fid; pre = "finding %s: " % fid
        if fid in ids: errs.append(pre + "id used twice")
        ids.add(fid)
        if f.get("kind") not in KINDS: errs.append(pre + "kind %r is not in the list" % f.get("kind")); continue
        if f.get("severity") not in SEVERITY: errs.append(pre + "severity must be reject, fix or note"); continue
        if not isinstance(f.get("x"), (int, float)) or not isinstance(f.get("y"), (int, float)): errs.append(pre + "no x, y"); continue
        if not (x0 - 3 <= f["x"] <= x1 + 3 and y0 - 3 <= f["y"] <= y1 + 3): errs.append(pre + "(%.0f, %.0f) is off the board (%.0f..%.0f, %.0f..%.0f)" % (f["x"], f["y"], x0, x1, y0, y1)); continue
        if not f.get("what"): errs.append(pre + "no `what`")
        if f.get("picture") not in P["pics"]: errs.append(pre + "picture %r is not in the packet" % f.get("picture")); continue
        f.setdefault("status", "open")
        if f["status"] not in STATUS: errs.append(pre + "status must be one of " + ", ".join(STATUS))
        if f["status"] in ("waived", "wrong") and not f.get("status_note"): errs.append(pre + "status %s needs a status_note saying why and who decided" % f["status"])
        f["evidence"] = dict(seen=None, note="")
        if M:
            bad = [r for r in f.get("refs", []) if r not in M.parts]
            if bad: warn.append(pre + "no such part: " + " ".join(bad))
            far = []
            for r in f.get("refs", []):
                if r in M.parts:
                    b = body(M.parts[r])
                    if b and max(b[0] - f["x"], f["x"] - b[2], b[1] - f["y"], f["y"] - b[3], 0) > 15: far.append(r)
            if f["kind"] not in ("STRANDED", "CHAIN_ORDER", "ASYMMETRIC", "BLOCK_MIXED") and far and len(far) == len([r for r in f.get("refs", []) if r in M.parts]): warn.append(pre + "none of its parts (%s) is within 15 mm of its place" % " ".join(far))
            badn = [n for n in f.get("nets", []) if n.split("/")[-1] not in netnames]
            if badn: warn.append(pre + "no such net: " + " ".join(badn))
            s, note = seen(M, f); f["evidence"] = dict(seen=s, note=note)
            if bad or badn: f["evidence"]["bad_names"] = bad + badn
            if s is False: warn.append(pre + "%s not found at its place: %s" % (f["kind"], note))
        g = P["pics"][f["picture"]]; im = Image.open(os.path.join(out, f["picture"])).convert("RGB")
        px = (f["x"] - g["x0"]) * g["scale"]; py = (f["y"] - g["y0"]) * g["scale"]; r = 9 * g["scale"]
        if not (0 <= px <= im.width and 0 <= py <= im.height): warn.append(pre + "its place is outside %s" % f["picture"]); continue
        d = ImageDraw.Draw(im); rr = 2.5 * g["scale"]
        d.ellipse([px - rr, py - rr, px + rr, py + rr], outline=(230, 0, 0), width=3)
        crop = im.crop((int(max(0, px - r)), int(max(0, py - r)), int(min(im.width, px + r)), int(min(im.height, py + r))))
        if crop.width < 600: crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
        f["crop"] = "f_%s.png" % re.sub(r"\W", "_", fid); crop.save(os.path.join(out, f["crop"]))
    openf = [f for f in fs if f.get("status", "open") == "open" and f.get("severity") in SEVERITY]
    cnt = {s: sum(1 for f in openf if f["severity"] == s) for s in SEVERITY}
    unseen = [f["id"] for f in openf if f.get("evidence", {}).get("seen") is False]
    verdict = "invalid" if errs else "reject" if cnt["reject"] else "rework" if cnt["fix"] else "accept"
    res = dict(board=P["board"], sha1=P["sha1"], stage=P["stage"], reviewer=F.get("reviewer"), verdict=verdict, reviewer_overall=F.get("overall"),
               overall_why=F.get("overall_why"), open=cnt, open_reject=[f["id"] for f in openf if f["severity"] == "reject"], not_found_at_place=unseen,
               errors=errs, warnings=warn, answers=ans, findings=fs, rechecked=F.get("rechecked", {}))
    # reviewer_fresh: the findings came from a reviewer that `layout.sh review` started in a jail (review.json holds
    # the sha1 of the findings it collected); anything else (written by hand, or by the layout agent) is false
    rv = os.path.join(out, "review.json"); sha = hashlib.sha1(open(fj, "rb").read()).hexdigest()
    res["reviewer_fresh"] = bool(os.path.exists(rv) and json.load(open(rv)).get("findings_sha1") == sha)
    if not res["reviewer_fresh"]: print("WARN REVIEWER not started by `layout.sh review` (or findings.json changed since): reviewer_fresh false")
    json.dump(res, open(os.path.join(out, "look.json"), "w"), indent=1)
    T = ["# Picture review: %s" % verdict, "", "Board `%s`, reviewer %s. Open: %d reject, %d fix, %d note." % (P["board"], F.get("reviewer"), cnt["reject"], cnt["fix"], cnt["note"]), ""]
    if F.get("overall_why"): T += ["Reviewer: " + F["overall_why"], ""]
    for sev in SEVERITY:
        for f in openf:
            if f["severity"] != sev: continue
            ev = f.get("evidence", {}); mark = {True: "measured: ", False: "NOT FOUND BY MEASUREMENT: ", None: ""}[ev.get("seen")]
            T += ["## %s  %s  %s at (%.1f, %.1f)%s" % (f["id"], sev, f["kind"], f["x"], f["y"], "  " + " ".join(f.get("refs", [])) if f.get("refs") else ""),
                  "", f.get("what", ""), "",
                  "- Reviewer's fix: " + (f.get("action") or "-"), "- Kit: " + KINDS[f["kind"]][2],
                  "- Look: `%s` (crop of `%s`)" % (f.get("crop", "-"), f["picture"])]
            if ev.get("note"): T.append("- Check: " + mark + ev["note"])
            T.append("")
    T += ["For each finding: fix it and review again, or set its `status` in findings.json to `waived` (a person decided) or `wrong`",
          "(the thing is not on the board; say what you measured) with a `status_note`, then run the check again.", ""]
    open(os.path.join(out, "todo.md"), "w").write("\n".join(T))
    for e in errs: print("ERROR " + e)
    for w in warn: print("WARN  " + w)
    print("LOOK %s: %d reject, %d fix, %d note open%s -> %s/look.json, todo.md" % (verdict, cnt["reject"], cnt["fix"], cnt["note"], ("; not found at their place: " + " ".join(unseen)) if unseen else "", out))
    sys.exit(2 if errs else 1 if cnt["reject"] else 0)

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("render", "check", "kinds"): sys.exit(__doc__)
    if sys.argv[1] == "render": render(sys.argv[2:])
    elif sys.argv[1] == "check": check(sys.argv[2:])
    else:
        for k, (g, what, act) in KINDS.items(): print("%-12s %-9s %s\n%24s-> %s" % (k, g, what, "", act))

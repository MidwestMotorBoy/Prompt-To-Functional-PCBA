#!/usr/bin/env python3
"""usecheck.py <board.kicad_pcb> [--design designs/<b>] [--json out.json]
The "can a person plug it in, read it, probe it and build it" check: faults that ERC, DRC, the intent gate and the layout grade
do not look for. Every rule was paid for by a design review (2026-12-27, seven boards; skills/design-review).

  gender    a board connector whose footprint text says "Plug": a cable end, not a socket                         FAIL
  edge      the footprint's PCB-edge line (or the edge in mating.json) is not on the board outline                FAIL > 2 mm, warn > 0.3
  pitch     two cable connectors on one edge closer than their plugs are wide (mating.json)                       FAIL
  screw     copper of a net that is not GND under a screw head                                                    FAIL
  label     connector, switch, jumper or LED with no printed function beside it (a reference is not a function)   FAIL connector, warn rest
  refs      reference designators printed on another part, or on each other                                       warn
  probe     a power net or a net the bring-up plan measures with no test point and no through-hole pin            warn
  epvia     exposed ground pad with fewer than 3 ground vias in it                                                warn
  relief    hand-soldered (through-hole) ground pins joined solidly to a pour                                     warn
  names     a copper layer named after a net that is not the main net on it                                       warn
  fiducial  fine-pitch parts and no fiducial                                                                      note

It cannot tell whether a printed text is right, only that one is there. Waive with a reason in <design>/usecheck.json:
  {"waive": {"pitch J501 J502": "slim plugs, owner agreed 2027-01-05"}}      (key: rule and subject as printed)
Exit 1 when a FAIL is not waived. Runs itself in kicad/kicad:10.0 when this python has no pcbnew (KICAD_PY_IMAGE to change)."""
import sys, os, json, re, math, collections

def opt(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a else default

def in_docker():
    import subprocess, tempfile, shutil
    here = os.path.dirname(os.path.abspath(__file__)); W = tempfile.mkdtemp(prefix="usecheck_")
    try:
        shutil.copy(sys.argv[1], f"{W}/b.kicad_pcb"); shutil.copy(__file__, f"{W}/usecheck.py"); shutil.copy(f"{here}/mating.json", W)
        pro = sys.argv[1][:-4] + "_pro" if sys.argv[1].endswith("_pcb") else ""
        if os.path.exists(pro): shutil.copy(pro, f"{W}/b.kicad_pro")
        d = opt("--design")
        if d:
            os.makedirs(f"{W}/d")
            for s, t in (("out/constraints.json", "constraints.json"), ("bringup/plan.json", "plan.json"), ("usecheck.json", "usecheck.json")):
                if os.path.exists(f"{d}/{s}"): shutil.copy(f"{d}/{s}", f"{W}/d/{t}")
        cmd = f"python3 usecheck.py b.kicad_pcb --json o.json {'--flat d' if d else ''} 2>&1 | grep -v -i swig; chmod -R a+rwX /w"
        out = subprocess.run(["docker", "run", "--rm", "-u", "0", "-v", f"{W}:/w", "-w", "/w", os.environ.get("KICAD_PY_IMAGE", "kicad/kicad:10.0"), "sh", "-c", cmd],
                             capture_output=True, text=True)
        print(out.stdout, end="")
        if not os.path.exists(f"{W}/o.json"): print("usecheck DID NOT RUN:", out.stderr[-400:]); return 2
        r = json.load(open(f"{W}/o.json"))
        if opt("--json"): shutil.copy(f"{W}/o.json", opt("--json"))
        return 1 if any(x["level"] == "FAIL" and not x.get("waived") for x in r["findings"]) else 0
    finally: shutil.rmtree(W, ignore_errors=True)

# ---- pure rules (tested without KiCad) ----
def plug_of(fpname, table):
    return next((p for p in table["plugs"] if re.search(p["match"], fpname)), None)
def pitch_faults(conns, table):
    """conns: (ref, footprint name, x, y, side) with side the board edge it opens to; neighbours on one edge only"""
    out = []; by = collections.defaultdict(list)
    for ref, name, x, y, side in conns:
        p = plug_of(name, table)
        if p and side: by[side].append((x if side in "TB" else y, ref, p))
    for side, L in by.items():
        L.sort(key=lambda t: t[0])
        for (a, ra, pa), (b, rb, pb) in zip(L, L[1:]):
            need = (pa["plug_w"] + pb["plug_w"]) / 2
            if b - a < need: out.append((ra, rb, b - a, need, pa, pb))
    return out
def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)
def local(pos, deg, x, y):
    """a point in a footprint's own frame, on the board (KiCad: y down, positive angle turns counter-clockwise)"""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); return (pos[0] + x * c + y * s, pos[1] - x * s + y * c)
SCREW = [(2.0, 1.9), (2.45, 2.25), (2.95, 2.75), (3.7, 3.25), (4.8, 4.25)]     # hole up to d mm -> head radius (pan head, no washer; from memory)
def head_r(d): return next((r for lim, r in SCREW if d <= lim), d * 0.95)

def main():
    import pcbnew
    mm = pcbnew.ToMM; B = pcbnew.LoadBoard(sys.argv[1]); here = os.path.dirname(os.path.abspath(__file__)); table = json.load(open(f"{here}/mating.json"))
    flat = opt("--flat"); D = opt("--design")
    def load(a, b):
        f = f"{flat}/{b}" if flat else f"{D}/{a}" if D else ""
        return json.load(open(f)) if f and os.path.exists(f) else {}
    con, plan, wv = load("out/constraints.json", "constraints.json"), load("bringup/plan.json", "plan.json"), load("usecheck.json", "usecheck.json").get("waive", {})
    F = []
    def add(level, rule, who, text, at=None):
        k = f"{rule} {who}".strip(); F.append(dict(level=level, rule=rule, who=who, text=text, at=[round(v, 2) for v in at] if at else None, waived=wv.get(k)))
    P = lambda v: (mm(v.x), mm(v.y))
    edge = pcbnew.SHAPE_POLY_SET(); B.GetBoardPolygonOutlines(edge, True); segs = []
    for i in range(edge.OutlineCount()):
        o = edge.Outline(i); pts = [P(o.CPoint(k)) for k in range(o.PointCount())]; segs += list(zip(pts, pts[1:] + pts[:1]))
    ex = [p[0] for s in segs for p in s]; ey = [p[1] for s in segs for p in s]; X0, X1, Y0, Y1 = min(ex), max(ex), min(ey), max(ey)
    to_edge = lambda p: min(seg_dist(p, a, b) for a, b in segs)
    fps = list(B.GetFootprints()); silk = (pcbnew.F_SilkS, pcbnew.B_SilkS)
    def box(bb): return [mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())]
    def body(f):
        c = f.GetCourtyard(f.GetLayer()); return box(c.BBox()) if c.OutlineCount() else box(f.GetBoundingBox(False))
    def gap(a, b): return math.hypot(max(0, b[0] - a[2], a[0] - b[2]), max(0, b[1] - a[3], a[1] - b[3]))
    BX = {f.GetReference(): body(f) for f in fps}
    def fab(f):      # the part itself, from its F.Fab outline: a courtyard is wider than what the eye sees
        bb = [box(s.GetBoundingBox()) for s in f.GraphicalItems() if s.GetClass() in ("PCB_SHAPE", "FP_SHAPE") and s.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab)] + [box(p.GetBoundingBox()) for p in f.Pads()]
        return [min(b[0] for b in bb), min(b[1] for b in bb), max(b[2] for b in bb), max(b[3] for b in bb)] if bb else BX[f.GetReference()]
    FB = {f.GetReference(): fab(f) for f in fps}
    # printed words that are not references or values
    words = [(t.GetText(), box(t.GetBoundingBox())) for t in B.GetDrawings() if t.GetClass() == "PCB_TEXT" and t.GetLayer() in silk]
    for f in fps:
        for t in f.GraphicalItems():
            if t.GetClass() in ("PCB_TEXT", "FP_TEXT") and t.GetLayer() in silk and "${" not in t.GetText() and t.IsVisible(): words.append((t.GetText(), box(t.GetBoundingBox())))
    words = [(w, b) for w, b in words if re.search(r"[A-Za-z0-9+]", w)]
    # connectors, their edge line and the side they open to
    conns = []
    for f in fps:
        ref = f.GetReference(); name = str(f.GetFPID().GetLibItemName()); desc = f.GetLibDescription()
        if not re.match(r"(J|P|CN|X)\d", ref): continue
        if re.search(r"\bplug\b", desc, re.I) and not re.search(r"receptacle|socket|jack", desc, re.I):
            add("FAIL", "gender", ref, f"footprint {name} is described as a plug: \"{desc[:70]}\". A cable needs a receptacle on the board", P(f.GetPosition()))
        line = None
        if any(t.GetClass() in ("PCB_TEXT", "FP_TEXT") and re.search(r"pcb\s*edge", t.GetText(), re.I) for t in f.GraphicalItems()):
            L = [s for s in f.GraphicalItems() if s.GetClass() in ("PCB_SHAPE", "FP_SHAPE") and s.GetLayer() == pcbnew.Dwgs_User and s.GetShape() == pcbnew.SHAPE_T_SEGMENT]
            if L: s = max(L, key=lambda s: s.GetLength()); a, b = P(s.GetStart()), P(s.GetEnd()); line = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); src = "the footprint's own PCB edge line"
        if line is None:
            e = next((e for e in table["edges"] if re.search(e["match"], name)), None)
            if e:
                line = local(P(f.GetPosition()), f.GetOrientationDegrees(), 0, e["axis_y"]); src = "mating.json: " + e["source"]
        if line:
            d = to_edge(line)
            if d > 0.3: add("FAIL" if d > 2 else "warn", "edge", ref, f"the board edge should be at ({line[0]:.2f}, {line[1]:.2f}) and is {d:.2f} mm away ({src})", line)
        b = BX[ref]; dist = {"L": b[0] - X0, "R": X1 - b[2], "T": b[1] - Y0, "B": Y1 - b[3]}; side = min(dist, key=dist.get)
        conns.append((ref, name, *P(f.GetPosition()), side if dist[side] < 3 else ""))
    for ra, rb, d, need, pa, pb in pitch_faults(conns, table):
        add("FAIL", "pitch", f"{ra} {rb}", f"{d:.1f} mm apart; {pa['name']} and {pb['name']} plugs need {need:.1f} mm and a gap ({pa['source']})")
    # labels
    for f in fps:
        ref = f.GetReference(); isled = ref[0] == "D" and re.search("LED", str(f.GetFPIDAsString()) + f.GetValue(), re.I)
        if not (re.match(r"(J|P|CN|SW|JP)\d", ref) or isled): continue
        if not any(gap(BX[ref], b) < 3.0 and w != ref for w, b in words):
            add("FAIL" if re.match(r"(J|P|CN)\d", ref) else "warn", "label", ref, f"{f.GetValue()}: no printed function, polarity or pin name within 3 mm", P(f.GetPosition()))
    # references on other parts and on each other
    R = [(f.GetReference(), box(f.Reference().GetBoundingBox()), f.GetLayer()) for f in fps if f.Reference().IsVisible() and f.Reference().GetLayer() in silk]
    wrong = []
    for ref, b, ly in R:
        c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2); hit = lambda q: q[0] <= c[0] <= q[2] and q[1] <= c[1] <= q[3]
        if hit(FB[ref]): continue
        on = [g.GetReference() for g in fps if g.GetReference() != ref and g.GetLayer() == ly and hit(FB[g.GetReference()]) and not g.GetReference().startswith("H")]
        if on: wrong.append(f"{ref} on {on[0]}")
    pairs = sum(1 for i in range(len(R)) for j in range(i) if R[i][2] == R[j][2] and min(R[i][1][2], R[j][1][2]) - max(R[i][1][0], R[j][1][0]) > 0.1 and min(R[i][1][3], R[j][1][3]) - max(R[i][1][1], R[j][1][1]) > 0.1)
    if wrong or pairs: add("warn", "refs", "", f"{len(wrong)} references printed on another part ({', '.join(wrong[:12])}{' ...' if len(wrong) > 12 else ''}); {pairs} pairs of references overlap")
    # screws
    zones = [z for z in B.Zones() if not z.GetIsRuleArea()]; cu = list(B.GetEnabledLayers().CuStack()); outer = (pcbnew.F_Cu, pcbnew.B_Cu)
    for f in fps:
        if not re.match(r"(H|MH)\d", f.GetReference()): continue
        for p in f.Pads():
            d = mm(p.GetDrillSize().x)
            if d < 1.5: continue
            c = P(p.GetPosition()); r = head_r(d); bad = {}
            for t in B.GetTracks():
                if t.GetNetname() in ("GND", "") or (t.GetClass() != "PCB_VIA" and t.GetLayer() not in outer): continue
                g = seg_dist(c, P(t.GetStart()), P(t.GetEnd())) - mm(t.GetWidth(pcbnew.F_Cu) if t.GetClass() == "PCB_VIA" else t.GetWidth()) / 2
                if g < r: bad[t.GetNetname()] = min(g, bad.get(t.GetNetname(), 9))
            for z in zones:
                for l in outer:
                    if z.GetNetname() in ("GND", "") or not z.IsOnLayer(l): continue
                    pol = z.GetFilledPolysList(l)
                    if pol.OutlineCount() and pol.Collide(p.GetPosition(), pcbnew.FromMM(r)): bad[z.GetNetname()] = min(bad.get(z.GetNetname(), 9), math.sqrt(pol.SquaredDistance(p.GetPosition())) / 1e6)
            if bad: add("FAIL", "screw", f.GetReference(), f"screw head (radius {r} mm) covers " + ", ".join(f"{n} from {g:.2f} mm" for n, g in bad.items()) + ": only solder mask insulates it", c)
    # probing
    have = {p.GetNetname() for f in fps for p in f.Pads() if f.GetReference().startswith("TP") or (p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and re.match(r"(J|JP|P|TP)\d", f.GetReference()))}
    want = {n for n, v in con.get("nets", {}).items() if v.get("kind") == "power"}
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("net", "node") and isinstance(v, str): yield v
                else: yield from walk(v)
        elif isinstance(o, list):
            for v in o: yield from walk(v)
    nets = {n.GetNetname() for f in fps for n in f.Pads()}; want |= set(walk(plan)); want = sorted((want & nets) - have - {"GND"})
    ntp = sum(f.GetReference().startswith("TP") for f in fps)
    if want: add("warn", "probe", "", f"{ntp} test points; no test point or through-hole pin on {len(want)} nets a person must measure: {', '.join(want[:20])}")
    if con and "GND" not in have: add("warn", "probe", "GND", "no ground point to clip a probe to")
    # exposed pads, relief
    vias = [(P(t.GetPosition()), t.GetNetname()) for t in B.GetTracks() if t.GetClass() == "PCB_VIA"]; solid = collections.Counter()
    for f in fps:
        ref = f.GetReference(); pads = list(f.Pads()); gp = [p for p in pads if p.GetNetname() == "GND"]
        if ref[0] == "U" and len(pads) > 5 and gp:
            area = lambda p: mm(p.GetSize().x) * mm(p.GetSize().y); big = max(gp, key=area)
            if area(big) > 1.5 and area(big) > 4 * sorted(area(p) for p in pads)[len(pads) // 2]:
                n = sum(1 for c, nn in vias if nn == "GND" and big.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(c[0]), pcbnew.FromMM(c[1]))))
                n += sum(1 for p in gp if p is not big and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and big.HitTest(p.GetPosition()))
                only = len({p.GetNumber() for p in gp}) == 1
                if n < 3: add("warn", "epvia", ref, f"exposed pad has {n} ground via(s) in it" + ("; it is the chip's only ground pin" if only else ""), P(big.GetPosition()))
        if re.match(r"(J|P|CN|SW|JP)\d", ref):
            for p in gp:
                if p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH: continue
                lay = [z for z in zones if z.GetNetname() == "GND" for l in cu if z.IsOnLayer(l) and z.Outline().Contains(p.GetPosition())
                       and (p.GetLocalZoneConnection() if p.GetLocalZoneConnection() != pcbnew.ZONE_CONNECTION_INHERITED else z.GetPadConnection()) == pcbnew.ZONE_CONNECTION_FULL]
                if lay: solid[ref] += 1
    if solid: add("warn", "relief", "", "ground pins joined solidly to a pour, hard to solder by hand: " + ", ".join(f"{r} ({n})" for r, n in sorted(solid.items())))
    # layer names
    allnets = {z.GetNetname() for z in zones}
    for l in cu:
        nm = B.GetLayerName(l); area = collections.Counter()
        for z in zones:
            if z.IsOnLayer(l): area[z.GetNetname()] += z.GetFilledPolysList(l).Area() / 1e12
        named = {n for n in allnets if n and re.search(r"(?<![A-Za-z0-9])" + re.escape(n) + r"(?![A-Za-z0-9])", nm)}
        if named and area and area.most_common(1)[0][0] not in named: add("warn", "names", pcbnew.BOARD.GetStandardLayerName(l), f"named \"{nm}\" but its largest pour is {area.most_common(1)[0][0]}")
    if not any("fiducial" in str(f.GetFPIDAsString()).lower() for f in fps):
        fine = [f.GetReference() for f in fps if f.GetReference()[0] == "U" and len(f.Pads()) > 15]
        if fine: add("note", "fiducial", "", f"no fiducials; many-pin parts {', '.join(fine[:6])}. Ask the owner which assembly service")
    order = {"FAIL": 0, "warn": 1, "note": 2}; F.sort(key=lambda x: (order[x["level"]], x["rule"], x["who"]))
    for x in F: print(f"{'waived' if x['waived'] else x['level']:6} {x['rule']} {x['who']}".rstrip() + f": {x['text']}" + (f" at ({x['at'][0]}, {x['at'][1]})" if x["at"] else "") + (f" [{x['waived']}]" if x["waived"] else ""))
    n = sum(x["level"] == "FAIL" and not x["waived"] for x in F)
    print(f"usecheck: {'FAIL' if n else 'pass'}, {n} fail, {sum(x['level'] == 'warn' and not x['waived'] for x in F)} warn" + ("" if con else " (no --design: probe rule not run)"))
    if opt("--json"): json.dump(dict(board=sys.argv[1], findings=F), open(opt("--json"), "w"), indent=1)
    return 1 if n else 0

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"): print(__doc__); sys.exit(2)
    try: import pcbnew; have = True
    except ImportError: have = False
    sys.exit(main() if have else in_docker())
